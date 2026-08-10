from __future__ import annotations

import contextlib
import textwrap
import tkinter as tk
import unicodedata
from dataclasses import dataclass

import cv2
import numpy as np

from vale.common.config import MotionConfig
from vale.conversation.models import ConversationSnapshot, ConversationState
from vale.conversation.nonverbal import NonverbalPlan
from vale.motion.models import MotionState, TrackingMode
from vale.perception.models import ProviderMetrics
from vale.scene.local_ai_runtime import LocalAIStatus
from vale.scene.models import SceneSnapshot
from vale.understanding.models import (
    HumanUnderstandingState,
    SemanticHumanEvent,
    UnderstandingMetrics,
)


def _ascii_ui(text: str) -> str:
    """Transliterate text only for the OpenCV documentation preview."""
    polish = str.maketrans({"ł": "l", "Ł": "L"})
    return (
        unicodedata.normalize("NFKD", text.translate(polish))
        .encode("ascii", "ignore")
        .decode("ascii")
    )


@dataclass(frozen=True, slots=True)
class LiveTuning:
    deadzone_x: float
    deadzone_y: float
    gain_pan: float
    gain_tilt: float
    smoothing: float
    max_velocity: float
    max_acceleration: float
    neutral_delay: float


class MotionLabWindow:
    """Conversation-first VALE interface; engineering controls stay outside the main view."""

    NAME = "VALE"
    _BG = "#0b0d12"
    _CARD = "#141821"
    _CARD_ALT = "#1b2130"
    _TEXT = "#f3f5f7"
    _MUTED = "#939cab"
    _ACCENT = "#71e6b1"
    _USER = "#24324b"

    def __init__(self, config: MotionConfig) -> None:
        self._defaults = config
        self.emergency_clicked = False
        self.stop_speaking_clicked = False
        self.microphone_clicked = False
        self.conversation_input_active = True
        self.conversation_text = ""
        self._submitted_text = ""
        self._pending_key = -1
        self._last_user = ""
        self._last_response = ""
        self._last_error = ""
        self._last_signature: tuple[object, ...] | None = None
        self._runtime_frame = np.zeros((1, 1, 3), dtype=np.uint8)

        self._root = tk.Tk()
        self._root.title(self.NAME)
        self._root.configure(bg=self._BG)
        self._root.geometry("1080x760")
        self._root.minsize(880, 620)
        self._root.protocol("WM_DELETE_WINDOW", self._request_close)
        self._root.bind("<Escape>", self._request_stop)
        self._root.bind("<Control-m>", self._request_microphone)
        self._root.bind("<F12>", self._request_emergency)
        self._build_interface()

    def _build_interface(self) -> None:
        header = tk.Frame(self._root, bg=self._BG, padx=28, pady=18)
        header.pack(fill="x")
        brand = tk.Label(
            header,
            text="VALE",
            bg=self._BG,
            fg=self._TEXT,
            font=("Segoe UI Semibold", 22),
        )
        brand.pack(side="left")
        subtitle = tk.Label(
            header,
            text="  lokalny rozmówca",
            bg=self._BG,
            fg=self._MUTED,
            font=("Segoe UI", 11),
        )
        subtitle.pack(side="left", pady=(8, 0))
        self._status_var = tk.StringVar(value="Uruchamianie modelu…")
        self._status_label = tk.Label(
            header,
            textvariable=self._status_var,
            bg=self._BG,
            fg=self._MUTED,
            font=("Segoe UI", 10),
        )
        self._status_label.pack(side="right", pady=(8, 0))

        content = tk.Frame(self._root, bg=self._BG, padx=28, pady=4)
        content.pack(fill="both", expand=True)
        content.grid_columnconfigure(1, weight=1)
        content.grid_rowconfigure(0, weight=1)

        avatar_card = tk.Frame(content, bg=self._CARD, width=260)
        avatar_card.grid(row=0, column=0, sticky="ns", padx=(0, 18))
        avatar_card.grid_propagate(False)
        self._avatar = tk.Canvas(
            avatar_card,
            width=220,
            height=190,
            bg=self._CARD,
            highlightthickness=0,
        )
        self._avatar.pack(padx=20, pady=(42, 12))
        self._left_eye = self._avatar.create_oval(32, 70, 94, 122, fill="#f7fafc", outline="")
        self._right_eye = self._avatar.create_oval(126, 70, 188, 122, fill="#f7fafc", outline="")
        self._left_pupil = self._avatar.create_oval(56, 87, 72, 105, fill="#111722", outline="")
        self._right_pupil = self._avatar.create_oval(150, 87, 166, 105, fill="#111722", outline="")
        self._left_brow = self._avatar.create_line(34, 52, 92, 48, fill="#91a0b4", width=4)
        self._right_brow = self._avatar.create_line(128, 48, 186, 52, fill="#91a0b4", width=4)
        self._state_var = tk.StringVar(value="Ładowanie")
        tk.Label(
            avatar_card,
            textvariable=self._state_var,
            bg=self._CARD,
            fg=self._ACCENT,
            font=("Segoe UI Semibold", 13),
        ).pack()
        self._model_var = tk.StringVar(value="Model lokalny")
        tk.Label(
            avatar_card,
            textvariable=self._model_var,
            bg=self._CARD,
            fg=self._MUTED,
            font=("Segoe UI", 9),
            wraplength=210,
            justify="center",
        ).pack(padx=20, pady=(7, 0))
        self._voice_var = tk.StringVar(value="Mikrofon wyłączony")
        tk.Label(
            avatar_card,
            textvariable=self._voice_var,
            bg=self._CARD,
            fg=self._MUTED,
            font=("Segoe UI", 9),
            wraplength=210,
            justify="center",
        ).pack(padx=20, pady=(16, 0))

        chat_card = tk.Frame(content, bg=self._CARD)
        chat_card.grid(row=0, column=1, sticky="nsew")
        chat_card.grid_columnconfigure(0, weight=1)
        chat_card.grid_rowconfigure(1, weight=1)
        tk.Label(
            chat_card,
            text="Rozmowa",
            bg=self._CARD,
            fg=self._TEXT,
            font=("Segoe UI Semibold", 15),
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="ew", padx=22, pady=(18, 10))

        self._chat = tk.Text(
            chat_card,
            bg=self._CARD,
            fg=self._TEXT,
            insertbackground=self._TEXT,
            relief="flat",
            borderwidth=0,
            wrap="word",
            font=("Segoe UI", 11),
            padx=22,
            pady=10,
            spacing1=2,
            spacing3=8,
            cursor="arrow",
        )
        self._chat.grid(row=1, column=0, sticky="nsew")
        scroll = tk.Scrollbar(
            chat_card,
            command=self._chat.yview,
            bg=self._CARD,
            troughcolor=self._CARD,
            activebackground=self._MUTED,
            relief="flat",
            borderwidth=0,
        )
        scroll.grid(row=1, column=1, sticky="ns", pady=8)
        self._chat.configure(yscrollcommand=scroll.set)
        self._chat.tag_configure("user_label", foreground="#8fb7ff", font=("Segoe UI Semibold", 9))
        self._chat.tag_configure(
            "vale_label", foreground=self._ACCENT, font=("Segoe UI Semibold", 9)
        )
        self._chat.tag_configure("message", foreground=self._TEXT, lmargin1=2, lmargin2=2)
        self._chat.tag_configure("system", foreground=self._MUTED, font=("Segoe UI", 9))
        self._chat.insert("end", "VALE\n", "vale_label")
        self._chat.insert(
            "end",
            "Cześć. Napisz do mnie normalnie — nie musisz używać żadnych komend.\n\n",
            "message",
        )
        self._chat.configure(state="disabled")

        self._stream_var = tk.StringVar(value="")
        self._stream_label = tk.Label(
            chat_card,
            textvariable=self._stream_var,
            bg=self._CARD,
            fg=self._MUTED,
            font=("Segoe UI", 9, "italic"),
            anchor="w",
        )
        self._stream_label.grid(
            row=2,
            column=0,
            columnspan=2,
            sticky="ew",
            padx=22,
            pady=(0, 6),
        )

        composer = tk.Frame(chat_card, bg=self._CARD_ALT, padx=12, pady=10)
        composer.grid(row=3, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 18))
        composer.grid_columnconfigure(0, weight=1)
        self._input = tk.Text(
            composer,
            height=2,
            bg=self._CARD_ALT,
            fg=self._TEXT,
            insertbackground=self._TEXT,
            relief="flat",
            borderwidth=0,
            wrap="word",
            font=("Segoe UI", 11),
            undo=True,
        )
        self._input.grid(row=0, column=0, sticky="ew", padx=(2, 12))
        self._input.bind("<Return>", self._submit_key)
        send = tk.Button(
            composer,
            text="Wyślij",
            command=self._submit_from_ui,
            bg="#3cbf8a",
            activebackground="#58d6a2",
            fg="#07120d",
            activeforeground="#07120d",
            relief="flat",
            borderwidth=0,
            padx=18,
            pady=9,
            font=("Segoe UI Semibold", 10),
            cursor="hand2",
        )
        send.grid(row=0, column=1, rowspan=2)

        footer = tk.Frame(self._root, bg=self._BG, padx=28, pady=16)
        footer.pack(fill="x")
        self._mic_button = tk.Button(
            footer,
            text="Włącz mikrofon",
            command=self._request_microphone,
            bg=self._CARD_ALT,
            activebackground="#293247",
            fg=self._TEXT,
            activeforeground=self._TEXT,
            relief="flat",
            borderwidth=0,
            padx=16,
            pady=8,
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        self._mic_button.pack(side="left")
        tk.Button(
            footer,
            text="Przerwij odpowiedź",
            command=self._request_stop,
            bg=self._BG,
            activebackground=self._CARD,
            fg=self._MUTED,
            activeforeground=self._TEXT,
            relief="flat",
            borderwidth=0,
            padx=14,
            pady=8,
            font=("Segoe UI", 9),
            cursor="hand2",
        ).pack(side="left", padx=8)
        tk.Label(
            footer,
            text="Enter — wyślij   •   Shift+Enter — nowa linia",
            bg=self._BG,
            fg="#626b7a",
            font=("Segoe UI", 8),
        ).pack(side="right")
        self._input.focus_set()

    def tuning(self) -> LiveTuning:
        config = self._defaults
        return LiveTuning(
            config.dead_zone_x,
            config.dead_zone_y,
            config.pan.proportional_gain,
            config.tilt.proportional_gain,
            config.smoothing_alpha,
            config.maximum_speed_deg_per_second,
            config.maximum_acceleration_deg_per_second2,
            config.neutral_return_delay_seconds,
        )

    def reset_defaults(self) -> None:
        return None

    def draw(
        self,
        camera: np.ndarray,
        twin: np.ndarray,
        motion: MotionState,
        mode: TrackingMode,
        system_state: str,
        attention_state: str,
        target_xy: tuple[float, float] | None,
        recording: bool,
        camera_active: bool,
        emergency: bool,
        human_activity: str = "UNKNOWN",
        gesture: str = "NONE",
        attention_target: str = "NONE",
        provider_metrics: ProviderMetrics | None = None,
        provider_status: str = "POSE OFF",
        understanding: HumanUnderstandingState | None = None,
        understanding_events: tuple[SemanticHumanEvent, ...] = (),
        understanding_metrics: UnderstandingMetrics | None = None,
        scene: SceneSnapshot | None = None,
        local_ai: LocalAIStatus | None = None,
        motion_enabled: bool = True,
        actuator_health: dict[str, object] | None = None,
        attention_reason: str = "",
        conversation: ConversationSnapshot | None = None,
        nonverbal: NonverbalPlan | None = None,
    ) -> np.ndarray:
        del (
            camera,
            twin,
            motion,
            mode,
            system_state,
            attention_state,
            target_xy,
            recording,
            camera_active,
            human_activity,
            gesture,
            attention_target,
            provider_metrics,
            provider_status,
            understanding,
            understanding_events,
            understanding_metrics,
            scene,
            local_ai,
            motion_enabled,
            actuator_health,
            attention_reason,
        )
        snapshot = conversation or ConversationSnapshot()
        if hasattr(self, "_root"):
            self._sync_conversation(snapshot, emergency)
            return self._runtime_frame
        return self._render_preview(snapshot, nonverbal, emergency)

    def _sync_conversation(self, snapshot: ConversationSnapshot, emergency: bool) -> None:
        response_text = "" if snapshot.response is None else snapshot.response.speech_text
        signature = (
            snapshot.state,
            snapshot.user_text,
            response_text,
            snapshot.streaming_text,
            snapshot.error,
            snapshot.model_health,
            snapshot.stt_status,
            snapshot.tts_status,
            snapshot.microphone_active,
            snapshot.llm_metrics.total_latency_ms,
            emergency,
        )
        if signature == self._last_signature:
            return
        self._last_signature = signature
        labels = {
            ConversationState.IDLE: "Gotowy",
            ConversationState.LISTENING: "Słucham…",
            ConversationState.TRANSCRIBING: "Rozpoznaję głos…",
            ConversationState.THINKING: "Myślę…",
            ConversationState.SPEAKING: "Odpowiadam…",
            ConversationState.INTERRUPTED: "Przerwano",
            ConversationState.PRIVACY: "Prywatność",
            ConversationState.ERROR: "Błąd",
        }
        state_label = "Awaryjne zatrzymanie" if emergency else labels[snapshot.state]
        self._state_var.set(state_label)
        ready = snapshot.model_health.ready
        latency = snapshot.llm_metrics.total_latency_ms
        model = snapshot.model_health.name.replace(".gguf", "")
        detail = model if ready else "Model rozmowy niedostępny"
        if latency > 0:
            detail += f"  •  {latency / 1000.0:.1f} s"
        self._model_var.set(detail)
        listening = snapshot.state in {
            ConversationState.LISTENING,
            ConversationState.TRANSCRIBING,
        }
        if snapshot.stt_status == "MISSING":
            voice = "Tryb tekstowy — mikrofon niedostępny"
        elif listening:
            voice = "Mikrofon aktywny"
        elif snapshot.microphone_active:
            voice = "Mikrofon chwilowo wyciszony podczas odpowiedzi"
        else:
            voice = f"Mikrofon wyłączony • głos: {snapshot.tts_status.lower()}"
        self._voice_var.set(voice)
        self._mic_button.configure(
            text="Wyłącz mikrofon" if snapshot.microphone_active else "Włącz mikrofon"
        )
        self._status_var.set("Lokalnie • bez chmury" if ready else snapshot.model_health.detail)
        self._update_avatar(snapshot.state)

        if snapshot.user_text and snapshot.user_text != self._last_user:
            self._append_message("TY", snapshot.user_text, "user_label")
            self._last_user = snapshot.user_text
        if response_text and response_text != self._last_response:
            self._append_message("VALE", response_text, "vale_label")
            self._last_response = response_text
        if snapshot.error and snapshot.error != self._last_error:
            self._append_system(f"Problem: {snapshot.error}")
            self._last_error = snapshot.error
        if snapshot.state is ConversationState.THINKING:
            partial = snapshot.streaming_text.strip()
            self._stream_var.set(partial if partial else "VALE układa odpowiedź…")
        else:
            self._stream_var.set("")

    def _update_avatar(self, state: ConversationState) -> None:
        thinking = state in {ConversationState.THINKING, ConversationState.TRANSCRIBING}
        listening = state is ConversationState.LISTENING
        offset_x = 7 if thinking else 0
        offset_y = -5 if thinking else 0
        self._avatar.coords(
            self._left_pupil, 56 + offset_x, 87 + offset_y, 72 + offset_x, 105 + offset_y
        )
        self._avatar.coords(
            self._right_pupil,
            150 + offset_x,
            87 + offset_y,
            166 + offset_x,
            105 + offset_y,
        )
        brow_shift = -5 if listening else -2 if thinking else 0
        self._avatar.coords(self._left_brow, 34, 52 + brow_shift, 92, 48 + brow_shift)
        self._avatar.coords(self._right_brow, 128, 48 + brow_shift, 186, 52 + brow_shift)

    def _append_message(self, author: str, text: str, tag: str) -> None:
        self._chat.configure(state="normal")
        self._chat.insert("end", f"{author}\n", tag)
        self._chat.insert("end", f"{text.strip()}\n\n", "message")
        self._chat.configure(state="disabled")
        self._chat.see("end")

    def _append_system(self, text: str) -> None:
        self._chat.configure(state="normal")
        self._chat.insert("end", f"{text}\n\n", "system")
        self._chat.configure(state="disabled")
        self._chat.see("end")

    def _submit_key(self, event: tk.Event[tk.Misc]) -> str | None:
        if int(event.state) & 0x0001:
            return None
        self._submit_from_ui()
        return "break"

    def _submit_from_ui(self) -> None:
        entered = self._input.get("1.0", "end-1c").strip()
        if not entered:
            return
        self._submitted_text = entered
        self._input.delete("1.0", "end")
        self._append_message("TY", entered, "user_label")
        self._last_user = entered
        self._stream_var.set("Wysyłam do VALE…")

    def _request_stop(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        self.stop_speaking_clicked = True
        return "break"

    def _request_microphone(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        self.microphone_clicked = True
        return "break"

    def _request_emergency(self, _event: tk.Event[tk.Misc] | None = None) -> str:
        self.emergency_clicked = True
        return "break"

    def _request_close(self) -> None:
        self._pending_key = ord("q")

    def show(self, canvas: np.ndarray) -> int:
        del canvas
        try:
            self._root.update_idletasks()
            self._root.update()
        except tk.TclError:
            return ord("q")
        key = self._pending_key
        self._pending_key = -1
        return key

    def close(self) -> None:
        with contextlib.suppress(tk.TclError):
            self._root.destroy()

    def consume_conversation_key(self, key: int) -> bool:
        if key < 0:
            return False
        if key in {13, 10}:
            self._submitted_text = self.conversation_text.strip()
            self.conversation_text = ""
        elif key in {8, 127}:
            self.conversation_text = self.conversation_text[:-1]
        elif key == 27:
            self.stop_speaking_clicked = True
        elif 32 <= key <= 126 and len(self.conversation_text) < 600:
            self.conversation_text += chr(key)
        else:
            return False
        return True

    def take_submitted_text(self) -> str:
        text = self._submitted_text
        self._submitted_text = ""
        return text

    @staticmethod
    def _render_preview(
        conversation: ConversationSnapshot,
        nonverbal: NonverbalPlan | None,
        emergency: bool,
    ) -> np.ndarray:
        del nonverbal
        canvas = np.zeros((760, 1180, 3), dtype=np.uint8)
        canvas[:] = (18, 14, 11)
        cv2.putText(canvas, "VALE", (42, 54), 0, 1.0, (245, 245, 245), 2, cv2.LINE_AA)
        cv2.putText(
            canvas,
            "LOKALNIE - BEZ CHMURY",
            (145, 52),
            0,
            0.42,
            (150, 145, 135),
            1,
            cv2.LINE_AA,
        )
        cv2.rectangle(canvas, (34, 84), (324, 710), (34, 29, 24), -1)
        cv2.rectangle(canvas, (346, 84), (1146, 710), (34, 29, 24), -1)
        cv2.ellipse(canvas, (126, 250), (44, 34), 0, 0, 360, (245, 245, 245), -1)
        cv2.ellipse(canvas, (232, 250), (44, 34), 0, 0, 360, (245, 245, 245), -1)
        cv2.circle(canvas, (131, 245), 11, (30, 25, 20), -1)
        cv2.circle(canvas, (237, 245), 11, (30, 25, 20), -1)
        cv2.line(canvas, (84, 205), (164, 199), (155, 145, 130), 5, cv2.LINE_AA)
        cv2.line(canvas, (194, 199), (274, 205), (155, 145, 130), 5, cv2.LINE_AA)
        state = "EMERGENCY STOP" if emergency else conversation.state.value
        cv2.putText(canvas, state, (80, 340), 0, 0.62, (177, 230, 113), 2, cv2.LINE_AA)
        health = "MODEL READY" if conversation.model_health.ready else "MODEL MISSING"
        cv2.putText(canvas, health, (82, 375), 0, 0.42, (160, 155, 145), 1, cv2.LINE_AA)
        cv2.putText(canvas, "ROZMOWA", (376, 126), 0, 0.65, (245, 245, 245), 2, cv2.LINE_AA)

        user = _ascii_ui(conversation.user_text or "Napisz do mnie normalnie.")
        response = _ascii_ui(
            conversation.streaming_text
            or ("" if conversation.response is None else conversation.response.speech_text)
            or "Czesc. Jestem gotowy do rozmowy."
        )
        cv2.rectangle(canvas, (650, 158), (1112, 254), (75, 50, 36), -1)
        cv2.putText(canvas, "TY", (672, 185), 0, 0.4, (255, 190, 145), 1, cv2.LINE_AA)
        MotionLabWindow._preview_lines(canvas, user, 672, 214, 53, (245, 245, 245))
        cv2.rectangle(canvas, (378, 282), (926, 430), (43, 39, 31), -1)
        cv2.putText(canvas, "VALE", (400, 313), 0, 0.4, (177, 230, 113), 1, cv2.LINE_AA)
        MotionLabWindow._preview_lines(canvas, response, 400, 345, 63, (245, 245, 245))
        cv2.rectangle(canvas, (378, 622), (1112, 680), (45, 39, 32), -1)
        cv2.putText(
            canvas,
            "Napisz wiadomosc...",
            (400, 657),
            0,
            0.48,
            (155, 150, 140),
            1,
            cv2.LINE_AA,
        )
        cv2.rectangle(canvas, (1010, 630), (1098, 672), (138, 190, 60), -1)
        cv2.putText(canvas, "WYSLIJ", (1018, 656), 0, 0.4, (20, 25, 18), 1, cv2.LINE_AA)
        return canvas

    @staticmethod
    def _preview_lines(
        canvas: np.ndarray,
        text: str,
        x: int,
        y: int,
        width: int,
        color: tuple[int, int, int],
    ) -> None:
        for index, line in enumerate(textwrap.wrap(text, width=width)[:4]):
            cv2.putText(canvas, line, (x, y + index * 24), 0, 0.48, color, 1, cv2.LINE_AA)
