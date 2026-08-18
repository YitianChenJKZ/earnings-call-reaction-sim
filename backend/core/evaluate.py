"""Eval protocol: prepared-remarks-only simulation vs. real Q&A.

Leakage rule (hard): refuse if call_date <= model_cutoff. The LLM must not
have seen the eval call in training. Persona cards may still use earlier
transcripts; that is deliberate grounding, not leakage.
"""

from __future__ import annotations

from datetime import date

import numpy as np

from core import storage
from core.llm import LLMClient, RunBudget, cosine, get_llm
from core.personas import build_personas
from core.schemas import (
    CanonicalQuestion,
    EvalMetrics,
    EvalReport,
    MatchPair,
    PersonaCard,
    PredictedItem,
    Transcript,
)
from core.simulate import simulate, simulate_single_shot
import config


class LeakageError(ValueError):
    """Raised when an eval transcript is at or before the model training cutoff."""


def assert_no_leakage(call_date: date, cutoff: date | None = None) -> None:
    cutoff = cutoff or config.MODEL_CUTOFF_DATE
    if call_date <= cutoff:
        raise LeakageError(
            f"Eval leakage: call_date {call_date.isoformat()} is on or before "
            f"model_cutoff {cutoff.isoformat()}. Use a post-cutoff transcript."
        )


def _best_matches(
    sim_vecs: np.ndarray,
    real_vecs: np.ndarray,
    threshold: float,
) -> tuple[list[int], list[int], list[tuple[int, int, float]]]:
    """Greedy 1-1 matching above threshold. Returns (matched_sim, matched_real, pairs)."""
    pairs: list[tuple[int, int, float]] = []
    if len(sim_vecs) == 0 or len(real_vecs) == 0:
        return [], [], pairs
    scores = np.zeros((len(sim_vecs), len(real_vecs)), dtype=np.float64)
    for i in range(len(sim_vecs)):
        for j in range(len(real_vecs)):
            scores[i, j] = cosine(sim_vecs[i], real_vecs[j])
    used_s: set[int] = set()
    used_r: set[int] = set()
    flat = [
        (float(scores[i, j]), i, j)
        for i in range(scores.shape[0])
        for j in range(scores.shape[1])
    ]
    flat.sort(reverse=True)
    for score, i, j in flat:
        if score < threshold:
            break
        if i in used_s or j in used_r:
            continue
        used_s.add(i)
        used_r.add(j)
        pairs.append((i, j, score))
    return list(used_s), list(used_r), pairs


async def score(
    simulated: list[tuple[str, str]],
    real: list[tuple[str, str]],
    *,
    client: LLMClient | None = None,
    threshold: float = config.EVAL_REPORT_THRESHOLD,
) -> EvalMetrics:
    """simulated/real are (asker, question_text) pairs."""
    client = client or get_llm()
    sim_texts = [t for _, t in simulated]
    real_texts = [t for _, t in real]
    if not sim_texts or not real_texts:
        return EvalMetrics(
            threshold=threshold,
            coverage=0.0,
            precision=0.0,
            attribution=0.0,
            n_real=len(real_texts),
            n_simulated=len(sim_texts),
            n_matched_real=0,
            n_matched_sim=0,
            n_attribution_hits=0,
            matches=[],
        )
    vecs = await client.embed(sim_texts + real_texts)
    sim_vecs = vecs[: len(sim_texts)]
    real_vecs = vecs[len(sim_texts) :]
    matched_s, matched_r, pairs = _best_matches(sim_vecs, real_vecs, threshold)
    attr_hits = 0
    match_models: list[MatchPair] = []
    for i, j, sc in pairs:
        sim_asker, real_asker = simulated[i][0], real[j][0]
        hit = _asker_match(sim_asker, real_asker)
        if hit:
            attr_hits += 1
        match_models.append(
            MatchPair(
                simulated=sim_texts[i],
                real=real_texts[j],
                score=sc,
                simulated_asker=sim_asker,
                real_asker=real_asker,
                attribution_hit=hit,
            )
        )
    n_real = len(real_texts)
    n_sim = len(sim_texts)
    coverage = len(matched_r) / n_real if n_real else 0.0
    precision = len(matched_s) / n_sim if n_sim else 0.0
    attribution = attr_hits / len(pairs) if pairs else 0.0
    return EvalMetrics(
        threshold=threshold,
        coverage=coverage,
        precision=precision,
        attribution=attribution,
        n_real=n_real,
        n_simulated=n_sim,
        n_matched_real=len(matched_r),
        n_matched_sim=len(matched_s),
        n_attribution_hits=attr_hits,
        matches=match_models,
    )


def _asker_match(a: str, b: str) -> bool:
    def norm(s: str) -> str:
        return " ".join(s.lower().replace(",", " ").split())

    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    shorter, longer = (na, nb) if len(na) <= len(nb) else (nb, na)
    if " " in shorter and shorter in longer:
        return True
    la, lb = na.split()[-1], nb.split()[-1]
    return len(la) > 2 and la == lb


def _flatten_persona_questions(
    analysts: list,  # AnalystResult
) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for a in analysts:
        asker = a.persona.name
        for q in a.questions:
            out.append((asker, q.text))
    return out


def _flatten_canonical(
    questions: list[CanonicalQuestion], asker: str = "generic"
) -> list[tuple[str, str]]:
    return [(asker, q.text) for q in questions]


def _real_pairs(transcript: Transcript) -> list[tuple[str, str]]:
    return [(t.analyst_name, t.question) for t in transcript.qa]


async def evaluate_transcript(
    transcript: Transcript,
    *,
    personas: list[PersonaCard] | None = None,
    client: LLMClient | None = None,
    seeds: int = config.DEFAULT_SEEDS,
    include_baselines: bool = True,
    cutoff: date | None = None,
) -> EvalReport:
    assert_no_leakage(transcript.call_date, cutoff=cutoff)
    client = client or get_llm()
    if personas is None:
        # Ground personas on strictly earlier calls to avoid using this call's Q&A.
        try:
            personas = await build_personas(
                transcript.ticker,
                before=transcript.call_date,
                client=client,
                persist=False,
            )
        except ValueError:
            personas = storage.load_personas(transcript.ticker)
    if not personas:
        raise ValueError(f"No personas available for {transcript.ticker}")

    budget = RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING * 4)
    persona_results = await simulate(
        transcript.prepared_remarks,
        personas,
        seeds=seeds,
        client=client,
        budget=budget,
    )
    real = _real_pairs(transcript)
    persona_flat = _flatten_persona_questions(persona_results)
    persona_metrics = await score(
        persona_flat, real, client=client, threshold=config.EVAL_REPORT_THRESHOLD
    )

    generic_metrics = None
    single_metrics = None
    if include_baselines:
        generic_results = await simulate(
            transcript.prepared_remarks,
            personas,
            seeds=seeds,
            client=client,
            budget=budget,
            generic=True,
        )
        generic_metrics = await score(
            _flatten_persona_questions(generic_results),
            real,
            client=client,
            threshold=config.EVAL_REPORT_THRESHOLD,
        )
        single = await simulate_single_shot(
            transcript.prepared_remarks, client=client, budget=budget
        )
        single_metrics = await score(
            _flatten_canonical(single, asker="single-shot"),
            real,
            client=client,
            threshold=config.EVAL_REPORT_THRESHOLD,
        )

    sweep: dict[str, dict[str, float]] = {}
    for thr in config.EVAL_SWEEP:
        m = await score(persona_flat, real, client=client, threshold=thr)
        sweep[f"{thr:.2f}"] = {
            "coverage": round(m.coverage, 4),
            "precision": round(m.precision, 4),
            "attribution": round(m.attribution, 4),
        }

    method = "openai-embeddings" if not client.fixture_mode else "fixture-lexical-embeddings"
    predicted = [
        PredictedItem(
            asker=a.persona.name,
            firm=a.persona.firm,
            slug=a.slug,
            text=q.text,
            tone=q.tone,
            confidence=q.confidence,
        )
        for a in persona_results
        for q in a.questions
    ]
    return EvalReport(
        ticker=transcript.ticker,
        call_date=transcript.call_date,
        quarter=transcript.quarter,
        model_cutoff=cutoff or config.MODEL_CUTOFF_DATE,
        method=method,
        persona=persona_metrics,
        generic=generic_metrics,
        single_shot=single_metrics,
        sweep=sweep,
        predicted=predicted,
    )


async def evaluate_ticker(
    ticker: str,
    *,
    client: LLMClient | None = None,
    include_baselines: bool = True,
    min_date: date | None = None,
) -> list[EvalReport]:
    client = client or get_llm()
    cutoff = config.MODEL_CUTOFF_DATE
    reports: list[EvalReport] = []
    stored_personas = storage.load_personas(ticker)
    for transcript in storage.load_transcripts(ticker):
        if transcript.call_date <= cutoff:
            continue
        if min_date and transcript.call_date < min_date:
            continue
        personas = stored_personas
        reports.append(
            await evaluate_transcript(
                transcript,
                personas=personas,
                client=client,
                include_baselines=include_baselines,
            )
        )
    return reports


def reports_to_markdown(reports: list[EvalReport]) -> str:
    if not reports:
        return "# Eval results\n\nNo post-cutoff transcripts found.\n"
    lines = [
        "# Eval results",
        "",
        "Coverage / precision reported at cosine **0.80**. Sweep is 0.75–0.85. "
        "Thresholds are not selected after seeing scores — the headline number is always 0.80.",
        "",
        f"Model cutoff: `{reports[0].model_cutoff.isoformat()}`. "
        "Any call on or before that date is refused (leakage guard).",
        "",
        f"Embedder: `{reports[0].method}`.",
        "",
        "## Headline table (threshold = 0.80)",
        "",
        "| Call | Method | Coverage | Precision | Attribution | n real | n sim |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in reports:
        for label, m in (
            ("persona", r.persona),
            ("generic (no persona)", r.generic),
            ("single-shot 15", r.single_shot),
        ):
            if m is None:
                continue
            lines.append(
                f"| {r.ticker} {r.call_date} ({r.quarter}) | {label} | "
                f"{m.coverage:.0%} | {m.precision:.0%} | {m.attribution:.0%} | "
                f"{m.n_real} | {m.n_simulated} |"
            )
    lines += [
        "",
        "## Persona vs. baselines (delta at 0.80)",
        "",
        "| Call | Δ coverage vs generic | Δ coverage vs single-shot | Δ precision vs generic |",
        "|---|---:|---:|---:|",
    ]
    for r in reports:
        d_g = (r.persona.coverage - r.generic.coverage) if r.generic else float("nan")
        d_s = (r.persona.coverage - r.single_shot.coverage) if r.single_shot else float("nan")
        d_pg = (r.persona.precision - r.generic.precision) if r.generic else float("nan")
        lines.append(
            f"| {r.ticker} {r.call_date} | {d_g:+.0%} | {d_s:+.0%} | {d_pg:+.0%} |"
        )
    lines += ["", "## Similarity sweep (persona method only)", "", "| Call | 0.75 cov | 0.80 cov | 0.85 cov | 0.75 prec | 0.80 prec | 0.85 prec |", "|---|---:|---:|---:|---:|---:|---:|"]
    for r in reports:
        s = r.sweep
        lines.append(
            f"| {r.ticker} {r.call_date} | "
            f"{s.get('0.75', {}).get('coverage', 0):.0%} | "
            f"{s.get('0.80', {}).get('coverage', 0):.0%} | "
            f"{s.get('0.85', {}).get('coverage', 0):.0%} | "
            f"{s.get('0.75', {}).get('precision', 0):.0%} | "
            f"{s.get('0.80', {}).get('precision', 0):.0%} | "
            f"{s.get('0.85', {}).get('precision', 0):.0%} |"
        )
    lines += [
        "",
        "## Limitations",
        "",
        "- Fixture-mode numbers use batch TF-IDF embeddings, not `text-embedding-3-small`. "
        "Lexical cosine rarely reaches the 0.80 OpenAI-embedding threshold, so fixture coverage "
        "often prints 0% — that is the threshold working, not a silent pass. "
        "Re-run `make eval` with `OPENAI_API_KEY` for the published-quality table.",
        "- Persona cards are built from historical questions; they do not include the eval call's Q&A when `before=` is used, but checked-in cards may include later calls. See README.",
        "- Small n (one ticker, a handful of analysts). Do not over-generalize.",
        "- Matching is greedy 1-1 at a fixed threshold; we do not shop for the prettiest cutoff.",
        "",
    ]
    return "\n".join(lines) + "\n"
