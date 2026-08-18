from datetime import date
from pathlib import Path

import pytest

from core.llm import FixtureLLM, RunBudget
from core.personas import collect_analyst_questions
from core.schemas import PersonaCard, QATurn, Transcript
from core.simulate import simulate, simulate_analyst, simulate_single_shot
from core.storage import save_transcript
import config


def _transcript(tmp_path, monkeypatch, n_calls=2):
    tdir = tmp_path / "transcripts"
    pdir = tmp_path / "personas"
    monkeypatch.setattr(config, "TRANSCRIPTS_DIR", tdir)
    monkeypatch.setattr(config, "PERSONAS_DIR", pdir)
    for i, day in enumerate(["2025-07-30", "2025-10-29"][:n_calls]):
        save_transcript(
            Transcript(
                ticker="ACME",
                call_date=date.fromisoformat(day),
                quarter=f"Q{i+2} 2025",
                prepared_remarks="Margins improved. Hyperscaler demand rose. Tariffs remain a risk.",
                qa=[
                    QATurn(
                        analyst_name="Sarah Chen",
                        firm="Goldman Sachs",
                        question="How much of the margin is mix versus absorption?",
                    ),
                    QATurn(
                        analyst_name="David Okonkwo",
                        firm="Bank of America",
                        question="What is residual China tariff exposure?",
                    ),
                ],
            )
        )


def test_collect_groups_by_analyst(tmp_path, monkeypatch):
    _transcript(tmp_path, monkeypatch)
    from core.storage import load_transcripts

    grouped = collect_analyst_questions(load_transcripts("ACME"))
    assert len(grouped[("Sarah Chen", "Goldman Sachs")]) == 2


@pytest.mark.asyncio
async def test_simulate_analyst_returns_top3(fixture_llm):
    persona = PersonaCard(
        name="Sarah Chen",
        firm="Goldman Sachs",
        coverage_focus="margins",
        question_style="numeric",
        recurring_concerns=["gross margin trajectory", "mix"],
        example_questions=["How much is mix?"],
        last_seen=date(2026, 7, 29),
        slug="goldman-sachs-chen",
    )
    result = await simulate_analyst(
        persona,
        "Gross margin expanded. Guidance held. Hyperscaler bookings rose.",
        seeds=2,
        client=fixture_llm,
        budget=RunBudget(ceiling=60_000),
    )
    assert result.error is None
    assert 1 <= len(result.questions) <= 3
    assert all(q.confidence >= 0 for q in result.questions)
    assert result.tokens_used > 0


@pytest.mark.asyncio
async def test_simulate_degrades_per_analyst():
    class Boom:
        fixture_mode = True

        async def chat_json(self, *args, **kwargs):
            raise RuntimeError("LLM down")

        async def embed(self, texts):
            import numpy as np

            return np.ones((len(texts), 8))

    persona = PersonaCard(
        name="X",
        firm="Y",
        coverage_focus="z",
        question_style="s",
        last_seen=date(2026, 1, 1),
        slug="y-x",
    )
    results = await simulate("remarks", [persona], seeds=1, client=Boom(), budget=RunBudget(60_000))
    assert results[0].error is not None
    assert results[0].questions == []


@pytest.mark.asyncio
async def test_single_shot_returns_questions(fixture_llm):
    qs = await simulate_single_shot(
        "Prepared remarks about margins and tariffs.",
        client=fixture_llm,
        budget=RunBudget(60_000),
    )
    assert len(qs) == 15
