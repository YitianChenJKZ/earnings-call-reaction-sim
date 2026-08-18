from datetime import date

import pytest

from core.llm import FixtureLLM
from core.personas import build_persona_for_analyst, collect_analyst_questions
from core.schemas import QATurn, Transcript


@pytest.mark.asyncio
async def test_build_persona_from_history(fixture_llm):
    history = [
        (date(2025, 7, 30), QATurn(analyst_name="Sarah Chen", firm="Goldman Sachs", question="How much of margin is mix?")),
        (date(2025, 10, 29), QATurn(analyst_name="Sarah Chen", firm="Goldman Sachs", question="Is China pricing structural?")),
    ]
    card = await build_persona_for_analyst("ACME", "Sarah Chen", "Goldman Sachs", history, client=fixture_llm)
    assert card.slug == "goldman-sachs-chen"
    assert card.name
    assert card.coverage_focus
    assert card.last_seen == date(2025, 10, 29)


def test_collect_requires_name():
    t = Transcript(
        ticker="ACME",
        call_date=date(2026, 1, 1),
        quarter="Q4",
        prepared_remarks="x",
        qa=[QATurn(analyst_name="  ", firm="X", question="Q")],
    )
    grouped = collect_analyst_questions([t])
    assert grouped == {}
