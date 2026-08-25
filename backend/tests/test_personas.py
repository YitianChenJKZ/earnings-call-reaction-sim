from datetime import date

from core.llm import FixtureLLM
from core.personas import build_personas_from_questions, collect_analyst_questions
from core.schemas import QATurn, QuestionRecord, Transcript
from core.storage import save_transcript
import config


def test_collect_groups_by_analyst(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    for day in ("2025-05-28", "2025-08-27"):
        save_transcript(
            Transcript(
                ticker="NVDA",
                call_date=date.fromisoformat(day),
                quarter="FY2026",
                prepared_remarks="Data center revenue grew.",
                qa=[
                    QATurn(
                        analyst_name="C.J. Muse",
                        firm="Cantor Fitzgerald",
                        question="How much of the margin is mix versus absorption in the data center?",
                    )
                ],
            )
        )
    from core.storage import load_transcripts

    grouped = collect_analyst_questions(load_transcripts("NVDA"))
    assert len(grouped[("C.J. Muse", "Cantor Fitzgerald")]) == 2


async def test_build_personas_min_four_questions(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PERSONAS_DIR", tmp_path / "personas")
    recs = [
        QuestionRecord(
            id=f"nvda-{i}",
            analyst="C.J. Muse",
            firm="Cantor Fitzgerald",
            question_text=f"Can you quantify inference versus training mix this quarter number {i} given the GB200 ramp?",
            company="NVDA",
            quarter="Q1",
            call_date=date(2025, 5, 28),
            source_url="https://example.com",
            analyst_id="nvda-cantor-fitzgerald-muse",
        )
        for i in range(4)
    ]
    recs.append(
        QuestionRecord(
            id="nvda-once",
            analyst="One Hit",
            firm="Tiny Broker",
            question_text="Is China still a meaningful export-license swing factor this year for you?",
            company="NVDA",
            quarter="Q1",
            call_date=date(2025, 5, 28),
            source_url="https://example.com",
            analyst_id="nvda-tiny-broker-hit",
        )
    )
    cards = await build_personas_from_questions(
        "NVDA", records=recs, client=FixtureLLM(), persist=True, min_questions=4
    )
    named = [c for c in cards if not c.archetype]
    assert any(c.name == "C.J. Muse" for c in named)
    assert all("[nvda-" in c.persona_card or "nvda-" in c.persona_card for c in named)
    assert not any(c.name == "One Hit" for c in cards)
