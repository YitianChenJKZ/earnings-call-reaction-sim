from datetime import date

from core.schemas import AnalystGeneration, PersonaCard, QATurn, Transcript
from core.storage import slugify_persona


def test_transcript_requires_remarks():
    import pytest

    with pytest.raises(Exception):
        Transcript(
            ticker="NVDA",
            call_date=date(2026, 5, 20),
            quarter="Q1 FY2027",
            prepared_remarks="   ",
        )


def test_transcript_uppercases_ticker():
    t = Transcript(
        ticker="nvda",
        call_date="2026-05-20",
        quarter="Q1 FY2027",
        prepared_remarks="Hello.",
        qa=[QATurn(analyst_name="C.J. Muse", firm="Cantor Fitzgerald", question="Why?")],
    )
    assert t.ticker == "NVDA"
    assert t.call_date == date(2026, 5, 20)


def test_persona_slug_is_firm_lastname():
    assert slugify_persona("Cantor Fitzgerald", "C.J. Muse") == "cantor-fitzgerald-muse"
    assert slugify_persona("JPMorgan", "Joe Moore") == "jpmorgan-moore"


def test_generation_requires_three_adjectives():
    g = AnalystGeneration(questions=["How is inference mix?"], sentiment=6.2, adjectives=["a", "b", "c"])
    assert g.adjectives == ["a", "b", "c"]


def test_persona_card_roundtrip():
    card = PersonaCard(
        name="C.J. Muse",
        firm="Cantor Fitzgerald",
        coverage_focus="data center",
        question_style="numeric",
        recurring_concerns=["inference mix"],
        example_questions=["How much is inference?"],
        last_seen=date(2025, 11, 19),
        slug="cantor-fitzgerald-muse",
        ticker="NVDA",
        question_ids=["nvda-1"],
        persona_card="C.J. Muse asks about mix [nvda-1].",
    )
    data = card.model_dump()
    assert PersonaCard.model_validate(data).slug == "cantor-fitzgerald-muse"
