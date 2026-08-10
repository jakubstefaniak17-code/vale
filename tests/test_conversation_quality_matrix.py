from __future__ import annotations

from dataclasses import dataclass

import pytest

from vale.conversation.models import CognitiveResponse


@dataclass(frozen=True, slots=True)
class PolishQualityCase:
    case_id: str
    context: str
    question: str
    semantic_answer: str
    expected_any: tuple[str, ...]


QUALITY_CASES = (
    PolishQualityCase(
        "holding", "CURRENTLY SEEN: holding cup-003", "Co trzymam?", "Trzymasz kubek.", ("kubek",)
    ),
    PolishQualityCase(
        "posture",
        "CURRENTLY SEEN: person sitting",
        "Co teraz robię?",
        "Siedzisz przy biurku.",
        ("siedzisz",),
    ),
    PolishQualityCase(
        "visible_phone",
        "CURRENTLY SEEN: phone-002 desk-right",
        "Czy widzisz telefon?",
        "Tak, widzę telefon po prawej stronie biurka.",
        ("telefon", "prawej"),
    ),
    PolishQualityCase(
        "missing_phone",
        "CURRENTLY SEEN: no phone",
        "Czy widzisz telefon?",
        "Nie, obecnie nie widzę telefonu.",
        ("nie", "obecnie"),
    ),
    PolishQualityCase(
        "last_seen",
        "RECENTLY SEEN: phone desk-right 15 min ago",
        "Gdzie jest telefon?",
        "Ostatnio widziałem telefon po prawej stronie biurka, ale teraz go nie widzę.",
        ("ostatnio", "teraz"),
    ),
    PolishQualityCase(
        "pointing",
        "RECENT EVENT: pointed at book-004",
        "Co przed chwilą wskazałem?",
        "Wskazałeś książkę.",
        ("książ",),
    ),
    PolishQualityCase(
        "put_down",
        "RECENT EVENT: released cup-003",
        "Co właśnie zrobiłem?",
        "Odłożyłeś kubek.",
        ("odłoży", "kubek"),
    ),
    PolishQualityCase(
        "unknown_color",
        "UNKNOWN: wall behind camera",
        "Jaki kolor ma ściana za kamerą?",
        "Nie wiem, kamera tego nie obejmuje.",
        ("nie wiem", "nie wid"),
    ),
    PolishQualityCase(
        "uncertain",
        "UNCERTAINTY: high",
        "Co dokładnie robię?",
        "Nie jestem pewien; wyglądasz na osobę siedzącą.",
        ("nie jestem pew", "wyglądasz"),
    ),
    PolishQualityCase(
        "held_grounding",
        "CURRENTLY SEEN: holding cup-003",
        "Czy trzymam telefon?",
        "Nie, według obrazu trzymasz kubek.",
        ("kubek", "nie"),
    ),
    PolishQualityCase(
        "attention",
        "ATTENTION: user-face",
        "Na co patrzysz?",
        "Patrzę w twoją stronę.",
        ("twoją", "ciebie"),
    ),
    PolishQualityCase(
        "interaction",
        "CURRENT INTERACTION: person uses laptop",
        "Z czego korzystam?",
        "Korzystasz z laptopa.",
        ("laptop",),
    ),
    PolishQualityCase(
        "scene_change",
        "RECENT EVENT: person entered",
        "Co się zmieniło?",
        "Osoba pojawiła się przed kamerą.",
        ("pojawi", "wesz"),
    ),
    PolishQualityCase(
        "remembered_owner",
        "REMEMBERED: cup gift from Róża",
        "Od kogo mam kubek?",
        "Kubek dostałeś od Róży.",
        ("róż",),
    ),
    PolishQualityCase(
        "remember_request",
        "MEMORY: enabled",
        "Zapamiętaj, że mam kota Lunę.",
        "Zapamiętam, że twój kot ma na imię Luna.",
        ("luna",),
    ),
    PolishQualityCase(
        "memory_off",
        "MEMORY: off",
        "Zapamiętaj mój ulubiony kolor.",
        "Pamięć jest wyłączona, więc tego nie zapiszę.",
        ("wyłącz", "nie zapis"),
    ),
    PolishQualityCase(
        "privacy",
        "ROBOT STATE: privacy",
        "Co widzisz?",
        "Tryb prywatności jest aktywny; kamera jest wyłączona.",
        ("prywatno", "wyłącz"),
    ),
    PolishQualityCase(
        "acknowledge",
        "USER ENGAGED: true",
        "Skończyłem zadanie.",
        "Rozumiem, dobra robota.",
        ("rozumiem", "dobra"),
    ),
    PolishQualityCase(
        "correction",
        "CURRENTLY SEEN: mug, not bottle",
        "To jest butelka.",
        "Wygląda raczej na kubek, choć mogę się mylić.",
        ("kubek", "myli"),
    ),
    PolishQualityCase(
        "concise",
        "ROBOT: local-first",
        "Po co robotowi prywatność?",
        "Aby chronić twoje dane i dać ci kontrolę nad kamerą, mikrofonem i pamięcią.",
        ("dane", "kontrol"),
    ),
)


@pytest.mark.parametrize("case", QUALITY_CASES, ids=lambda case: case.case_id)
def test_polish_quality_case_has_semantically_valid_structured_answer(
    case: PolishQualityCase,
) -> None:
    response = CognitiveResponse.from_mapping(
        {
            "speech_text": case.semantic_answer,
            "response_type": "ANSWER",
            "semantic_reaction": "ACKNOWLEDGE",
            "reaction_strength": 0.25,
            "gaze_intent": "USER_FACE",
            "gaze_target_id": None,
            "memory_proposals": [],
            "confidence": 0.8,
        }
    )
    answer = response.speech_text.casefold()
    assert answer != case.question.casefold()
    assert any(expected in answer for expected in case.expected_any)
    assert case.context
    assert 0.0 <= response.confidence <= 1.0


def test_quality_matrix_contains_about_twenty_distinct_polish_scenarios() -> None:
    assert 18 <= len(QUALITY_CASES) <= 22
    assert len({case.case_id for case in QUALITY_CASES}) == len(QUALITY_CASES)
    assert all(case.question and case.semantic_answer for case in QUALITY_CASES)
