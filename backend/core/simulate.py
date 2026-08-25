"""Per-persona generation: retrieved history → 1–3 questions, sentiment, adjectives."""

from __future__ import annotations

import asyncio
import re
import sys
from collections.abc import Awaitable, Callable
from typing import Any

from core.document import topic_chunks
from core.llm import LLMClient, QuotaExceeded, RunBudget, get_llm
from core.schemas import AnalystGeneration, AnalystResult, PersonaCard
from core.vectors import embed_topics, retrieve_for_persona
import config

ProgressCallback = Callable[[dict[str, Any]], Awaitable[None]]


def estimated_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    rates = config.COST_PER_MTOK.get(model, {"input": 1.0, "output": 5.0})
    return prompt_tokens / 1e6 * rates["input"] + completion_tokens / 1e6 * rates["output"]


def _generation_prompt(
    persona: PersonaCard,
    prepared_remarks: str,
    retrieved: list[tuple[str, str, float]],
    grounded: bool,
) -> list[dict[str, str]]:
    history = "\n".join(f"- [{qid}] {text}" for qid, text, _ in retrieved) or "- (none retrieved)"
    examples = "\n".join(f"- {q}" for q in persona.example_questions[:4]) or "- (none)"
    grounding = (
        "Use ONLY the retrieved historical questions as style evidence. "
        "Do not copy them verbatim; ask what THIS person would ask about THESE remarks."
        if grounded
        else "You have a name and firm only. Do not use historical questions. Ask as a generic covering analyst."
    )
    return [
        {
            "role": "system",
            "content": (
                "You are a sell-side equity analyst on an earnings Q&A. Stay in character. "
                f"{grounding} Return JSON only. Temperature is low; be specific."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Name: {persona.name}\n"
                f"Firm: {persona.firm}\n"
                f"Coverage focus: {persona.coverage_focus}\n"
                f"Question style: {persona.question_style}\n"
                f"Persona card: {persona.persona_card}\n"
                f"Example questions:\n{examples}\n"
                f"Retrieved historical questions:\n{history}\n\n"
                f"Prepared remarks:\n{prepared_remarks[:12000]}\n\n"
                "JSON schema:\n"
                '{"questions":["...","..."],"sentiment":0-10,'
                '"adjectives":["word","word","word"]}\n'
                "questions: 1-3 items in their voice. Never copy transcript speaker labels "
                "or greetings. sentiment: 0=hostile to the print, "
                "10=celebratory. adjectives: exactly 3. Do not answer the questions."
            ),
        },
    ]


_SPEAKER_LEAK = re.compile(
    r"(?ix)"
    r"(?:your\s+line\s+is\s+open\.?\s*)?"
    r"[A-Z][A-Za-z.\-']+(?:\s+[A-Z][A-Za-z.\-']+){0,4}"
    r"\s+[—–-]{1,2}\s+"
    r"(?:[^?]{0,80}?[—–-]{1,2}\s+)?"
    r"(?:Analyst|CEO|CFO)"
)


def scrub_question(text: str) -> str:
    """Strip transcript speaker labels if the model copied retrieval chrome."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    t = _SPEAKER_LEAK.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip(" ?")
    if t and not t.endswith("?"):
        t = t + "?"
    return t


def _parse_generation(raw: dict[str, Any]) -> AnalystGeneration:
    questions = raw.get("questions") or []
    cleaned: list[str] = []
    for item in questions:
        if isinstance(item, str):
            text = item.strip()
        else:
            text = str(item.get("text") or item.get("question") or "").strip()
        text = scrub_question(text) if text else ""
        if text:
            cleaned.append(text)
        if len(cleaned) == 3:
            break
    if not cleaned:
        cleaned = ["What is the most important number in these remarks that we should underwrite?"]
    adjectives = raw.get("adjectives") or ["direct", "numeric", "skeptical"]
    if not isinstance(adjectives, list):
        adjectives = [str(adjectives)]
    adjectives = [str(a).strip() for a in adjectives if str(a).strip()][:3]
    while len(adjectives) < 3:
        adjectives.append("direct")
    try:
        sentiment = float(raw.get("sentiment", 5.0))
    except (TypeError, ValueError):
        sentiment = 5.0
    sentiment = max(0.0, min(10.0, sentiment))
    return AnalystGeneration(questions=cleaned[:3], sentiment=sentiment, adjectives=adjectives[:3])


async def simulate_analyst(
    persona: PersonaCard,
    prepared_remarks: str,
    *,
    retrieved: list[tuple[str, str, float]] | None = None,
    grounded: bool = True,
    client: LLMClient | None = None,
    budget: RunBudget | None = None,
) -> AnalystResult:
    client = client or get_llm()
    budget = budget or RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING)
    slug = persona.slug or f"{persona.firm}-{persona.name}"
    start_tokens = budget.usage.total_tokens
    retrieved = retrieved or []
    try:
        raw = await client.chat_json(
            _generation_prompt(persona, prepared_remarks, retrieved, grounded),
            model=config.GENERATION_MODEL,
            temperature=0.2,
            budget=budget,
            max_tokens=config.MAX_OUTPUT_TOKENS_PER_PERSONA,
        )
        gen = _parse_generation(raw)
        return AnalystResult(
            slug=slug,
            persona=persona,
            questions=gen.questions,
            sentiment=gen.sentiment,
            adjectives=gen.adjectives,
            retrieved_ids=[qid for qid, _, _ in retrieved],
            tokens_used=budget.usage.total_tokens - start_tokens,
        )
    except QuotaExceeded:
        raise
    except Exception as exc:  # noqa: BLE001 — degrade per-analyst
        return AnalystResult(
            slug=slug,
            persona=persona,
            questions=[],
            error=str(exc),
            retrieved_ids=[qid for qid, _, _ in retrieved],
            tokens_used=budget.usage.total_tokens - start_tokens,
        )


async def simulate(
    prepared_remarks: str,
    personas: list[PersonaCard],
    *,
    ticker: str = "",
    grounded: bool = True,
    client: LLMClient | None = None,
    budget: RunBudget | None = None,
    on_progress: ProgressCallback | None = None,
) -> list[AnalystResult]:
    client = client or get_llm()
    budget = budget or RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING)
    personas = personas[: config.MAX_PERSONAS_PER_RUN]
    retrieved_map: dict[str, list[tuple[str, str, float]]] = {p.slug: [] for p in personas}

    if grounded and ticker:
        chunks = topic_chunks(prepared_remarks)
        try:
            topic_vecs = await embed_topics(chunks, client)
            for p in personas:
                retrieved_map[p.slug] = await retrieve_for_persona(
                    ticker,
                    f"{ticker.lower()}-{p.slug}",
                    topic_vecs,
                    k=config.RETRIEVE_K,
                    question_ids=p.question_ids,
                )
        except Exception as exc:  # noqa: BLE001 — generate without retrieval rather than fail the run
            print(
                f"[simulate] retrieval failed for {ticker}; generating ungrounded: "
                f"{type(exc).__name__}: {exc}",
                file=sys.stderr,
                flush=True,
            )
        else:
            if not any(retrieved_map.values()):
                print(
                    f"[simulate] retrieval returned 0 questions for all {len(personas)} "
                    f"personas ({ticker}) — is the embeddings index built with the same "
                    "embedder as this run?",
                    file=sys.stderr,
                    flush=True,
                )

    if on_progress:
        await on_progress(
            {"event": "roster", "analysts": [p.model_dump(mode="json") for p in personas]}
        )

    gate = asyncio.Semaphore(config.MAX_CONCURRENCY)
    results: list[AnalystResult] = []

    async def _run_one(persona: PersonaCard) -> AnalystResult:
        async with gate:
            return await simulate_analyst(
                persona,
                prepared_remarks,
                retrieved=retrieved_map.get(persona.slug) or [],
                grounded=grounded,
                client=client,
                budget=budget,
            )

    tasks = [asyncio.create_task(_run_one(p)) for p in personas]
    for task in asyncio.as_completed(tasks):
        result = await task
        results.append(result)
        if on_progress:
            await on_progress(
                {
                    "event": "analyst_done" if not result.error else "analyst_error",
                    "analyst_slug": result.slug,
                    "questions": result.questions,
                    "sentiment": result.sentiment,
                    "adjectives": result.adjectives,
                    "retrieved_ids": result.retrieved_ids,
                    "error": result.error,
                    "tokens_used": result.tokens_used,
                }
            )
    order = {p.slug: i for i, p in enumerate(personas)}
    results.sort(key=lambda r: order.get(r.slug, 999))
    return results
