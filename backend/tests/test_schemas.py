from datetime import date

import pytest

from core.schemas import PersonaCard, QATurn, Transcript
from core.storage import slugify_persona


def test_transcript_requires_remarks():
    with pytest.raises(Exception):
        Transcript(
            ticker="ACME",
            call_date=date(2026, 7, 29),
            quarter="Q2 2026",
            prepared_remarks="   ",
        )


def test_transcript_uppercases_ticker():
    t = Transcript(
        ticker="acme",
        call_date="2026-07-29",
        quarter="Q2 2026",
        prepared_remarks="Hello.",
        qa=[QATurn(analyst_name="A B", firm="X", question="Why?")],
    )
    assert t.ticker == "ACME"
    assert t.call_date == date(2026, 7, 29)


def test_persona_slug_is_firm_lastname():
    assert slugify_persona("Goldman Sachs", "Sarah Chen") == "goldman-sachs-chen"
    assert slugify_persona("Bank of America", "David Okonkwo") == "bank-of-america-okonkwo"


def test_persona_card_roundtrip():
    card = PersonaCard(
        name="Sarah Chen",
        firm="Goldman Sachs",
        coverage_focus="margins",
        question_style="numeric",
        recurring_concerns=["mix"],
        example_questions=["How much is mix?"],
        last_seen=date(2026, 7, 29),
        slug="goldman-sachs-chen",
        ticker="ACME",
    )
    data = card.model_dump()
    assert PersonaCard.model_validate(data).slug == "goldman-sachs-chen"
