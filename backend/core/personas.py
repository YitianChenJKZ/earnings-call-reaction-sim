"""Build persona cards from historical transcripts."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from core import storage
from core.llm import LLMClient, RunBudget, get_llm
from core.schemas import PersonaCard, QATurn, Transcript
import config


def collect_analyst_questions(
    transcripts: list[Transcript],
) -> dict[tuple[str, str], list[tuple[date, QATurn]]]:
    """Group Q&A turns by (analyst_name, firm)."""
    grouped: dict[tuple[str, str], list[tuple[date, QATurn]]] = defaultdict(list)
    for t in transcripts:
        for turn in t.qa:
            key = (turn.analyst_name.strip(), turn.firm.strip())
            if not key[0]:
                continue
            grouped[key].append((t.call_date, turn))
    return grouped


async def build_persona_for_analyst(
    ticker: str,
    name: str,
    firm: str,
    history: list[tuple[date, QATurn]],
    client: LLMClient | None = None,
    budget: RunBudget | None = None,
) -> PersonaCard:
    client = client or get_llm()
    history = sorted(history, key=lambda x: x[0])
    last_seen = history[-1][0]
    numbered = "\n".join(
        f"{d.isoformat()} Q{i+1}: {turn.question}"
        for i, (d, turn) in enumerate(history)
    )
    messages = [
        {
            "role": "system",
            "content": (
                "You build sell-side analyst persona cards from their historical "
                "earnings-call questions. Return JSON only. Do not invent questions "
                "they did not ask. Infer style from evidence."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Ticker: {ticker}\nName: {name}\nFirm: {firm}\n"
                f"Last seen: {last_seen.isoformat()}\n\n"
                f"Historical questions:\n{numbered}\n\n"
                "Produce a persona card JSON with keys: name, firm, coverage_focus "
                "(short phrase), question_style (one sentence), recurring_concerns "
                "(array of short strings), example_questions (array, copy 2-4 "
                "verbatim from the history)."
            ),
        },
    ]
    raw = await client.chat_json(
        messages, model=config.MODEL_INGEST, temperature=0.2, budget=budget
    )
    card = PersonaCard(
        name=raw.get("name") or name,
        firm=raw.get("firm") or firm,
        coverage_focus=raw.get("coverage_focus") or "general coverage",
        question_style=raw.get("question_style") or "direct",
        recurring_concerns=list(raw.get("recurring_concerns") or []),
        example_questions=list(raw.get("example_questions") or [h[1].question for h in history[:3]]),
        last_seen=last_seen,
        slug=storage.slugify_persona(firm, name),
        ticker=ticker.upper(),
    )
    return card


async def build_personas(
    ticker: str,
    *,
    before: date | None = None,
    client: LLMClient | None = None,
    persist: bool = True,
) -> list[PersonaCard]:
    transcripts = storage.load_transcripts(ticker, before=before)
    if len(transcripts) < 2:
        raise ValueError(
            f"Need ≥2 historical transcripts for {ticker} to build personas "
            f"(found {len(transcripts)})."
        )
    grouped = collect_analyst_questions(transcripts)
    client = client or get_llm()
    cards: list[PersonaCard] = []
    for (name, firm), history in sorted(grouped.items(), key=lambda kv: kv[0][0]):
        card = await build_persona_for_analyst(
            ticker, name, firm, history, client=client
        )
        if persist:
            storage.save_persona(ticker, card)
        cards.append(card)
    return cards
