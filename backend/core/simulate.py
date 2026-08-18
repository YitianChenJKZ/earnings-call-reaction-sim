"""Per-analyst question simulation with structured output and graceful degradation."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from core.aggregate import aggregate_questions
from core.llm import LLMClient, QuotaExceeded, RunBudget, get_llm
from core.schemas import (
    AnalystResult,
    CanonicalQuestion,
    PersonaCard,
    SimulatedQuestion,
)
import config

ProgressCallback = Callable[[dict[str, Any]], Awaitable[None]]


def _persona_prompt(persona: PersonaCard, prepared_remarks: str) -> list[dict[str, str]]:
    concerns = "\n".join(f"- {c}" for c in persona.recurring_concerns) or "- (none listed)"
    examples = "\n".join(f"- {q}" for q in persona.example_questions) or "- (none listed)"
    return [
        {
            "role": "system",
            "content": (
                "You are a sell-side equity analyst on an earnings Q&A. Stay in character. "
                "Ask the questions THIS person would actually ask after hearing the prepared "
                "remarks — not generic questions. Return JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Name: {persona.name}\n"
                f"Firm: {persona.firm}\n"
                f"Coverage focus: {persona.coverage_focus}\n"
                f"Question style: {persona.question_style}\n"
                f"Recurring concerns:\n{concerns}\n"
                f"Example questions they have asked before:\n{examples}\n\n"
                f"Prepared remarks:\n{prepared_remarks}\n\n"
                "Produce your top 3 most likely questions. JSON schema:\n"
                '{"questions":[{"text":"...","rationale":"one line","tone":'
                '"neutral|skeptical|positive|pressing"}]}\n'
                "Tone must be one of those four labels. Do not answer the questions."
            ),
        },
    ]


def _generic_prompt(prepared_remarks: str) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": (
                "You are a generic sell-side analyst. You have no persona card and no "
                "history. Return JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Prepared remarks:\n{prepared_remarks}\n\n"
                "Produce your top 3 most likely questions. JSON schema:\n"
                '{"questions":[{"text":"...","rationale":"one line","tone":'
                '"neutral|skeptical|positive|pressing"}]}'
            ),
        },
    ]


def _single_shot_prompt(prepared_remarks: str) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": "You list likely earnings-call questions. Return JSON only.",
        },
        {
            "role": "user",
            "content": (
                f"Prepared remarks:\n{prepared_remarks}\n\n"
                "List 15 likely questions sell-side analysts will ask. JSON schema:\n"
                '{"questions":[{"text":"...","rationale":"one line","tone":'
                '"neutral|skeptical|positive|pressing"}]}'
            ),
        },
    ]


def _parse_questions(raw: dict[str, Any], seed: int) -> list[SimulatedQuestion]:
    items = raw.get("questions") or raw.get("items") or []
    out: list[SimulatedQuestion] = []
    allowed = {"neutral", "skeptical", "positive", "pressing"}
    for item in items:
        if isinstance(item, str):
            text, rationale, tone = item, "", "neutral"
        else:
            text = str(item.get("text") or item.get("question") or "").strip()
            rationale = str(item.get("rationale") or "").strip()
            tone = str(item.get("tone") or "neutral").lower().strip()
            if tone not in allowed:
                tone = "neutral"
        if not text:
            continue
        out.append(
            SimulatedQuestion(
                text=text, rationale=rationale or "—", tone=tone, seed=seed  # type: ignore[arg-type]
            )
        )
    return out


async def _one_seed(
    messages: list[dict[str, str]],
    seed: int,
    client: LLMClient,
    budget: RunBudget,
) -> list[SimulatedQuestion]:
    seeded = list(messages)
    if messages:
        last = dict(messages[-1])
        last["content"] = (
            f"{last.get('content', '')}\n\nVariation {seed + 1}: rephrase; "
            "do not copy wording from another sample."
        )
        seeded = list(messages[:-1]) + [last]
    raw = await client.chat_json(
        seeded,
        model=config.MODEL_SIM,
        temperature=0.8,
        budget=budget,
    )
    qs = _parse_questions(raw, seed)[: config.QUESTIONS_PER_SEED]
    return qs


async def simulate_analyst(
    persona: PersonaCard,
    prepared_remarks: str,
    *,
    seeds: int = config.DEFAULT_SEEDS,
    client: LLMClient | None = None,
    budget: RunBudget | None = None,
    generic: bool = False,
) -> AnalystResult:
    client = client or get_llm()
    budget = budget or RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING)
    slug = persona.slug or f"{persona.firm}-{persona.name}"
    start_tokens = budget.usage.total_tokens
    messages = (
        _generic_prompt(prepared_remarks)
        if generic
        else _persona_prompt(persona, prepared_remarks)
    )
    try:
        batches = await asyncio.gather(
            *[_one_seed(messages, seed, client, budget) for seed in range(seeds)]
        )
        flat = [q for batch in batches for q in batch]
        canonical = await aggregate_questions(flat, seeds, client=client)
        return AnalystResult(
            slug=slug,
            persona=persona,
            questions=canonical,
            tokens_used=budget.usage.total_tokens - start_tokens,
        )
    except QuotaExceeded:
        raise
    except Exception as exc:  # noqa: BLE001 — degrade per-analyst, do not kill the run
        return AnalystResult(
            slug=slug,
            persona=persona,
            questions=[],
            error=str(exc),
            tokens_used=budget.usage.total_tokens - start_tokens,
        )


async def simulate(
    prepared_remarks: str,
    personas: list[PersonaCard],
    *,
    seeds: int = config.DEFAULT_SEEDS,
    client: LLMClient | None = None,
    budget: RunBudget | None = None,
    on_progress: ProgressCallback | None = None,
    generic: bool = False,
) -> list[AnalystResult]:
    client = client or get_llm()
    budget = budget or RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING)
    results: list[AnalystResult] = []

    if on_progress:
        await on_progress(
            {
                "event": "roster",
                "analysts": [p.model_dump(mode="json") for p in personas],
            }
        )

    # Bound analyst-level concurrency; inner client also has a semaphore of 5.
    gate = asyncio.Semaphore(config.MAX_CONCURRENCY)

    async def _run_one(persona: PersonaCard) -> AnalystResult:
        async with gate:
            return await simulate_analyst(
                persona,
                prepared_remarks,
                seeds=seeds,
                client=client,
                budget=budget,
                generic=generic,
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
                    "questions": [q.model_dump(mode="json") for q in result.questions],
                    "error": result.error,
                    "tokens_used": result.tokens_used,
                }
            )
    # Restore roster order.
    order = {p.slug: i for i, p in enumerate(personas)}
    results.sort(key=lambda r: order.get(r.slug, 999))
    return results


async def simulate_single_shot(
    prepared_remarks: str,
    *,
    client: LLMClient | None = None,
    budget: RunBudget | None = None,
) -> list[CanonicalQuestion]:
    """Baseline (b): one LLM call asking for 15 likely questions."""
    client = client or get_llm()
    budget = budget or RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING)
    raw = await client.chat_json(
        _single_shot_prompt(prepared_remarks),
        model=config.MODEL_SIM,
        temperature=0.4,
        budget=budget,
    )
    qs = _parse_questions(raw, seed=0)
    # Single-shot: no clustering; confidence is uniform.
    return [
        CanonicalQuestion(
            text=q.text,
            rationale=q.rationale,
            tone=q.tone,
            confidence=1.0,
            cluster_size=1,
        )
        for q in qs[:15]
    ]
