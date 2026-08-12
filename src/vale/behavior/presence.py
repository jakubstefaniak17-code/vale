from __future__ import annotations

import time
from dataclasses import replace

from vale.control_room.models import (
    ArmPose,
    BehaviorPlan,
    BodyPose,
    DecisionStep,
    DecisionTrace,
    EmbodimentState,
    FaceState,
    GazeTarget,
    GazeTargetType,
    InternalState,
    MotionStyle,
    Observation,
    SocialContext,
    SocialIntent,
    SpeechAction,
)
from vale.conversation.models import ConversationSnapshot, ConversationState
from vale.personality.presence import PresenceProfile


class PresenceEngine:
    """Deterministic social policy and observer trace for the realtime runtime."""

    def __init__(self, profile: PresenceProfile | None = None) -> None:
        self.profile = profile or PresenceProfile()
        self.internal = InternalState(
            curiosity=self.profile.curiosity,
            playfulness=self.profile.playfulness,
            motion_activity=self.profile.motion_activity,
        )
        self._last_update = time.monotonic()
        self._absence_since: float | None = None

    def set_profile(self, profile: PresenceProfile) -> None:
        self.profile = profile.validate()
        self.internal = replace(
            self.internal,
            curiosity=profile.curiosity,
            playfulness=profile.playfulness,
            motion_activity=profile.motion_activity,
        )

    def evaluate(
        self,
        observation: Observation,
        conversation: ConversationSnapshot,
        privacy: bool = False,
        forced_event: str | None = None,
    ) -> tuple[InternalState, SocialContext, BehaviorPlan, EmbodimentState, DecisionTrace]:
        started = time.perf_counter()
        now = time.monotonic()
        dt = max(0.0, min(2.0, now - self._last_update))
        self._last_update = now
        present = observation.person_present
        active = conversation.state not in {ConversationState.IDLE, ConversationState.PRIVACY}
        if present or active:
            self._absence_since = None
        elif self._absence_since is None:
            self._absence_since = now
        idle_elapsed = 0.0 if self._absence_since is None else now - self._absence_since
        engagement_target = 0.82 if present else 0.20
        if active:
            engagement_target = 0.92
        social_energy_target = 0.62 if active else 0.72
        uncertainty_target = 1.0 - observation.confidence if present else 0.22
        alpha = min(1.0, 0.35 * dt)
        self.internal = replace(
            self.internal,
            engagement=_approach(self.internal.engagement, engagement_target, alpha),
            social_energy=_approach(self.internal.social_energy, social_energy_target, alpha),
            uncertainty=_approach(self.internal.uncertainty, uncertainty_target, alpha),
            seriousness=_approach(
                self.internal.seriousness,
                0.60 if conversation.state is ConversationState.THINKING else 0.42,
                alpha,
            ),
        )
        context = SocialContext(
            user_available=present,
            user_busy=False,
            conversation_active=active,
            interpretation=(
                "Użytkownik rozmawia z VALE"
                if active
                else "Użytkownik jest dostępny"
                if present
                else "Brak osoby w polu widzenia"
            ),
            confidence=observation.confidence,
        )
        steps: list[DecisionStep] = []
        if privacy:
            intent = SocialIntent.WAIT
            steps.append(DecisionStep(now, "privacy_gate", "Percepcja i inicjatywa wyłączone"))
        elif forced_event == "USER_LEAVES":
            intent = SocialIntent.RETURN_TO_IDLE
            steps.append(DecisionStep(now, "presence_lost", "Scenariusz utraty użytkownika"))
        elif forced_event == "NO_ACTIVITY":
            intent = SocialIntent.NO_RESPONSE
            steps.append(
                DecisionStep(now, "response_candidate_rejected", "Brak powodu do przerwania ciszy")
            )
        elif forced_event == "VALE_ERROR":
            intent = SocialIntent.ERROR_RECOVERY
            steps.append(DecisionStep(now, "safety_gate", "Błąd runtime wymaga stabilnego powrotu"))
        elif forced_event == "USER_LOOKS_AWAY":
            intent = SocialIntent.LOOK_ASIDE
            steps.append(DecisionStep(now, "attention_shift", "Użytkownik odwrócił wzrok"))
        elif forced_event == "LOUD_SOUND":
            intent = SocialIntent.ASK
            steps.append(DecisionStep(now, "novel_stimulus", "Nowy dźwięk wzbudził ciekawość"))
        elif forced_event == "VALE_INITIATES":
            intent = SocialIntent.ASK
            steps.append(
                DecisionStep(
                    now,
                    "initiative_value_gate",
                    "Wartość kontaktu przekroczyła koszt przerwania; "
                    "budżet i cooldown zaakceptowane",
                )
            )
        elif forced_event == "SECOND_PERSON_ENTERS":
            intent = SocialIntent.ACKNOWLEDGE
            steps.append(DecisionStep(now, "group_changed", "Pojawiła się druga osoba"))
        elif forced_event in {"USER_ENTERS_ROOM", "USER_LOOKS_AT_VALE"}:
            intent = SocialIntent.ATTEND_USER
            steps.append(DecisionStep(now, "presence_acquired", "Nowa obecność otrzymała uwagę"))
        elif conversation.state is ConversationState.LISTENING:
            intent = SocialIntent.LISTEN
            steps.append(DecisionStep(now, "turn_state", "Mikrofon aktywny; priorytet słuchania"))
        elif conversation.state is ConversationState.THINKING and conversation.streaming_text:
            intent = SocialIntent.ANSWER
            steps.append(
                DecisionStep(now, "first_token", "Pierwsze słowa odpowiedzi są już dostępne")
            )
        elif conversation.state in {ConversationState.THINKING, ConversationState.TRANSCRIBING}:
            intent = SocialIntent.WAIT
            steps.append(DecisionStep(now, "turn_state", "Trwa interpretacja wypowiedzi"))
        elif conversation.state is ConversationState.SPEAKING:
            intent = SocialIntent.ANSWER
            steps.append(DecisionStep(now, "turn_state", "Odpowiedź została wybrana"))
        elif conversation.state is ConversationState.ERROR:
            intent = SocialIntent.ERROR_RECOVERY
            steps.append(DecisionStep(now, "provider_error", conversation.error or "Błąd rozmowy"))
        elif idle_elapsed > 24.0 and (idle_elapsed - 24.0) % 38.0 < 3.5:
            intent = SocialIntent.LOOK_ASIDE
            steps.append(
                DecisionStep(
                    now,
                    "idle_posture_shift",
                    "Rzadka, krótka zmiana postawy podczas dłuższej ciszy",
                )
            )
        elif present:
            intent = SocialIntent.ATTEND_USER
            steps.append(DecisionStep(now, "attention_selected", "Stabilny cel obecności"))
        else:
            intent = SocialIntent.OBSERVE
            steps.append(DecisionStep(now, "presence_absent", "Spokojna obserwacja otoczenia"))

        plan = self._plan(intent, observation, conversation)
        embodiment = EmbodimentState(
            body_pose=plan.body_pose,
            arm_pose=_arm_pose(plan.body_pose, plan.gaze),
            face_state=plan.face_state,
            gaze=plan.gaze,
            motion_style=plan.motion_style,
        )
        steps.append(
            DecisionStep(
                now,
                "behavior_plan",
                f"{intent.value} → {plan.body_pose.value} / {plan.face_state.value}",
            )
        )
        trace = DecisionTrace(
            intent,
            plan.reason,
            tuple(steps[-6:]),
        )
        _ = (time.perf_counter() - started) * 1000.0
        return self.internal, context, plan, embodiment, trace

    def _plan(
        self,
        intent: SocialIntent,
        observation: Observation,
        conversation: ConversationSnapshot,
    ) -> BehaviorPlan:
        gaze = GazeTarget()
        if observation.person_present and observation.center is not None:
            gaze = GazeTarget(
                GazeTargetType.USER,
                observation.track_id,
                observation.center[0],
                observation.center[1],
            )
        mapping = {
            SocialIntent.OBSERVE: (BodyPose.IDLE, FaceState.REST, MotionStyle.CALM),
            SocialIntent.ATTEND_USER: (
                BodyPose.ATTEND_USER,
                FaceState.INTERESTED,
                MotionStyle.ATTENTIVE,
            ),
            SocialIntent.LISTEN: (BodyPose.LISTEN, FaceState.LISTENING, MotionStyle.STILL),
            SocialIntent.WAIT: (BodyPose.THINK, FaceState.THINKING, MotionStyle.STILL),
            SocialIntent.ANSWER: (BodyPose.SPEAK, FaceState.SPEAKING, MotionStyle.ATTENTIVE),
            SocialIntent.ASK: (BodyPose.CURIOUS, FaceState.INTERESTED, MotionStyle.ATTENTIVE),
            SocialIntent.ACKNOWLEDGE: (
                BodyPose.LEAN_IN,
                FaceState.INTERESTED,
                MotionStyle.ATTENTIVE,
            ),
            SocialIntent.JOKE: (BodyPose.AMUSED, FaceState.AMUSED, MotionStyle.PLAYFUL),
            SocialIntent.LOOK_ASIDE: (
                BodyPose.LOOK_ASIDE,
                FaceState.NEUTRAL,
                MotionStyle.CALM,
            ),
            SocialIntent.RETURN_TO_IDLE: (BodyPose.REST, FaceState.REST, MotionStyle.CALM),
            SocialIntent.NO_RESPONSE: (BodyPose.IDLE, FaceState.NEUTRAL, MotionStyle.STILL),
            SocialIntent.ERROR_RECOVERY: (BodyPose.ERROR, FaceState.ERROR, MotionStyle.CAUTIOUS),
        }
        body, face, style = mapping.get(
            intent, (BodyPose.IDLE, FaceState.NEUTRAL, MotionStyle.CALM)
        )
        response_text = ""
        if conversation.response is not None:
            response_text = conversation.response.speech_text
        return BehaviorPlan(
            intent=intent,
            body_pose=body,
            face_state=face,
            gaze=gaze,
            motion_style=style,
            speech=SpeechAction(response_text, intent is SocialIntent.ANSWER),
            duration_ms=650,
            reason={
                SocialIntent.OBSERVE: "VALE obserwuje bez niepotrzebnej inicjatywy",
                SocialIntent.ATTEND_USER: "Obecność użytkownika otrzymała priorytet uwagi",
                SocialIntent.LISTEN: "Aktywna tura użytkownika",
                SocialIntent.WAIT: "Przetwarzanie trwa bez udawania odpowiedzi",
                SocialIntent.ANSWER: "Gotowa odpowiedź i zsynchronizowana ekspresja",
                SocialIntent.ASK: "Nowy bodziec wzbudził kontrolowaną ciekawość",
                SocialIntent.ACKNOWLEDGE: "Zmiana sytuacji została zauważona",
                SocialIntent.JOKE: "Lekka, proporcjonalna reakcja społeczna",
                SocialIntent.LOOK_ASIDE: "Naturalne przeniesienie uwagi bez utraty obecności",
                SocialIntent.NO_RESPONSE: "Cisza jest właściwą reakcją",
                SocialIntent.RETURN_TO_IDLE: "Cel zniknął; spokojny powrót do spoczynku",
                SocialIntent.ERROR_RECOVERY: "Tryb bezpiecznej degradacji",
            }.get(intent, "Jawna reguła polityki obecności"),
        )


def _approach(current: float, target: float, alpha: float) -> float:
    return max(0.0, min(1.0, current + (target - current) * alpha))


def _arm_pose(body: BodyPose, gaze: GazeTarget) -> ArmPose:
    base = max(-30.0, min(30.0, gaze.x * 25.0))
    poses = {
        BodyPose.REST: (12.0, 48.0, 0.0),
        BodyPose.IDLE: (18.0, 42.0, 0.0),
        BodyPose.ATTEND_USER: (25.0, 34.0, -4.0),
        BodyPose.LISTEN: (28.0, 30.0, -7.0),
        BodyPose.THINK: (20.0, 38.0, 7.0),
        BodyPose.SPEAK: (24.0, 32.0, -2.0),
        BodyPose.CURIOUS: (31.0, 27.0, -9.0),
        BodyPose.AMUSED: (23.0, 35.0, 4.0),
        BodyPose.UNCERTAIN: (16.0, 44.0, 8.0),
        BodyPose.LEAN_IN: (32.0, 25.0, -11.0),
        BodyPose.LEAN_BACK: (8.0, 54.0, 5.0),
        BodyPose.LOOK_ASIDE: (18.0, 39.0, -5.0),
        BodyPose.SLEEP: (7.0, 59.0, 0.0),
        BodyPose.ERROR: (10.0, 52.0, 0.0),
    }
    shoulder, elbow, wrist = poses.get(body, poses[BodyPose.IDLE])
    return ArmPose(base, shoulder, elbow, wrist, -gaze.y * 12.0)
