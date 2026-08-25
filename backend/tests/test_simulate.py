from datetime import date

from core.llm import FixtureLLM, RunBudget
from core.schemas import PersonaCard
from core.simulate import scrub_question, simulate, simulate_analyst


def _persona() -> PersonaCard:
    return PersonaCard(
        name="C.J. Muse",
        firm="Cantor Fitzgerald",
        coverage_focus="data center mix",
        question_style="numeric",
        recurring_concerns=["inference vs training"],
        example_questions=["How should we think about inference dedicated clusters?"],
        last_seen=date(2025, 11, 19),
        slug="cantor-fitzgerald-muse",
        ticker="NVDA",
        question_ids=["nvda-q1"],
        persona_card="C.J. Muse repeatedly asks about inference mix [nvda-q1].",
    )


def test_scrub_question_drops_speaker_labels():
    raw = (
        "What would cause you to miss the software setup you laid out, "
        "particularly around Matt Ramsay -- Cowen and Company -- Analyst?"
    )
    cleaned = scrub_question(raw)
    assert "Matt Ramsay" not in cleaned
    assert "Cowen" not in cleaned
    assert cleaned.endswith("?")


async def test_simulate_analyst_returns_questions_sentiment_adjectives(fixture_llm):
    result = await simulate_analyst(
        _persona(),
        "Data center revenue was $39 billion. Gross margin was 75%.",
        client=fixture_llm,
        budget=RunBudget(ceiling=50_000),
    )
    assert result.error is None
    assert 1 <= len(result.questions) <= 3
    assert result.sentiment is not None and 0 <= result.sentiment <= 10
    assert len(result.adjectives) == 3


async def test_simulate_roster_order(fixture_llm):
    a = _persona()
    b = _persona()
    b.name = "Joe Moore"
    b.firm = "JPMorgan"
    b.slug = "jpmorgan-moore"
    results = await simulate(
        "Revenue beat. Margins compressed 80 bps.",
        [a, b],
        ticker="NVDA",
        grounded=False,
        client=fixture_llm,
        budget=RunBudget(ceiling=80_000),
    )
    assert [r.slug for r in results] == ["cantor-fitzgerald-muse", "jpmorgan-moore"]
    assert results[0].questions != results[1].questions
