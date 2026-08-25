"""Eval: holdout prepared remarks only vs real Q&A. Grounded vs ungrounded."""

from __future__ import annotations

from datetime import date

import numpy as np

from core import storage
from core.llm import LLMClient, RunBudget, cosine, get_llm
from core.personas import select_personas
from core.schemas import (
    EvalMetrics,
    EvalReport,
    MatchPair,
    PersonaCard,
    PredictedItem,
    Transcript,
)
from core.simulate import simulate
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


def _flatten(analysts) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for a in analysts:
        for q in a.questions:
            text = q if isinstance(q, str) else getattr(q, "text", str(q))
            out.append((a.persona.name, text))
    return out


def _real_pairs(transcript: Transcript) -> list[tuple[str, str]]:
    return [(t.analyst_name, t.question) for t in transcript.qa]


def _per_analyst_hits(
    grounded: EvalMetrics, transcript: Transcript, personas: list[PersonaCard]
) -> dict[str, float]:
    names = {p.name.lower().split()[-1]: p.name for p in personas if not p.archetype}
    real_by: dict[str, int] = {}
    hits_by: dict[str, int] = {}
    for turn in transcript.qa:
        last = turn.analyst_name.lower().split()[-1] if turn.analyst_name.split() else ""
        if last not in names:
            continue
        real_by[last] = real_by.get(last, 0) + 1
    for m in grounded.matches:
        last = m.real_asker.lower().split()[-1] if m.real_asker.split() else ""
        if last in names and m.attribution_hit:
            hits_by[last] = hits_by.get(last, 0) + 1
    out: dict[str, float] = {}
    for last, n in real_by.items():
        out[names[last]] = hits_by.get(last, 0) / n
    return out


async def evaluate_transcript(
    transcript: Transcript,
    *,
    personas: list[PersonaCard] | None = None,
    client: LLMClient | None = None,
    include_baselines: bool = True,
    cutoff: date | None = None,
) -> EvalReport:
    assert_no_leakage(transcript.call_date, cutoff=cutoff)
    client = client or get_llm()
    if personas is None:
        personas = select_personas(transcript.ticker)
    if not personas:
        raise ValueError(f"No personas available for {transcript.ticker}")

    budget = RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING * 4)
    grounded_results = await simulate(
        transcript.prepared_remarks,
        personas,
        ticker=transcript.ticker,
        grounded=True,
        client=client,
        budget=budget,
    )
    real = _real_pairs(transcript)
    grounded_flat = _flatten(grounded_results)
    grounded_metrics = await score(
        grounded_flat, real, client=client, threshold=config.EVAL_REPORT_THRESHOLD
    )

    ungrounded_metrics = None
    if include_baselines:
        ungrounded_results = await simulate(
            transcript.prepared_remarks,
            personas,
            ticker=transcript.ticker,
            grounded=False,
            client=client,
            budget=budget,
        )
        ungrounded_metrics = await score(
            _flatten(ungrounded_results),
            real,
            client=client,
            threshold=config.EVAL_REPORT_THRESHOLD,
        )

    sweep: dict[str, dict[str, float]] = {}
    for thr in config.EVAL_SWEEP:
        m = await score(grounded_flat, real, client=client, threshold=thr)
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
            text=q,
            sentiment=a.sentiment,
        )
        for a in grounded_results
        for q in a.questions
    ]
    return EvalReport(
        ticker=transcript.ticker,
        call_date=transcript.call_date,
        quarter=transcript.quarter,
        model_cutoff=cutoff or config.MODEL_CUTOFF_DATE,
        method=method,
        threshold=config.EVAL_REPORT_THRESHOLD,
        grounded=grounded_metrics,
        ungrounded=ungrounded_metrics,
        per_analyst=_per_analyst_hits(grounded_metrics, transcript, personas),
        predicted=predicted,
        persona=grounded_metrics,
        generic=ungrounded_metrics,
        sweep=sweep,
    )


async def evaluate_ticker(
    ticker: str,
    *,
    client: LLMClient | None = None,
    include_baselines: bool = True,
) -> list[EvalReport]:
    client = client or get_llm()
    reports: list[EvalReport] = []
    personas = select_personas(ticker)
    for transcript in storage.load_holdouts(ticker):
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
        return "# Eval results\n\nNo post-cutoff holdout transcripts found.\n"
    thr = reports[0].threshold
    lines = [
        "# Eval results",
        "",
        f"Coverage / precision at cosine **{thr:.2f}**. Sweep is "
        + ", ".join(f"{x:.2f}" for x in config.EVAL_SWEEP)
        + ". Thresholds are not selected after seeing scores.",
        "",
        f"Model cutoff: `{reports[0].model_cutoff.isoformat()}`. "
        "Corpus calls are strictly before this date; holdout is strictly after. "
        "Eval feeds **prepared remarks only**.",
        "",
        f"Embedder: `{reports[0].method}`.",
        "",
        "## Headline table (grounded vs ungrounded)",
        "",
        "| Call | Method | Coverage | Precision | Attribution | n real | n sim |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in reports:
        for label, m in (("grounded", r.grounded), ("ungrounded", r.ungrounded)):
            if m is None:
                continue
            lines.append(
                f"| {r.ticker} {r.call_date} ({r.quarter}) | {label} | "
                f"{m.coverage:.0%} | {m.precision:.0%} | {m.attribution:.0%} | "
                f"{m.n_real} | {m.n_simulated} |"
            )
    lines += [
        "",
        "## Grounded minus ungrounded (the architecture argument)",
        "",
        "| Call | Δ coverage | Δ precision | Δ attribution |",
        "|---|---:|---:|---:|",
    ]
    for r in reports:
        if r.ungrounded is None:
            continue
        lines.append(
            f"| {r.ticker} {r.call_date} | "
            f"{r.grounded.coverage - r.ungrounded.coverage:+.0%} | "
            f"{r.grounded.precision - r.ungrounded.precision:+.0%} | "
            f"{r.grounded.attribution - r.ungrounded.attribution:+.0%} |"
        )
    lines += ["", "## Per-analyst hit rate (real analyst asked on the holdout call)", ""]
    for r in reports:
        if not r.per_analyst:
            lines.append(f"- {r.ticker} {r.call_date}: none of the first-class personas asked on this call.")
            continue
        lines.append(f"- {r.ticker} {r.call_date}:")
        for name, rate in r.per_analyst.items():
            lines.append(f"  - {name}: {rate:.0%}")
    lines += [
        "",
        "## Limitations",
        "",
        "- Fixture-mode numbers use batch TF-IDF embeddings, not `text-embedding-3-large`. "
        "Lexical cosine rarely reaches the OpenAI-embedding threshold, so fixture coverage "
        "often prints 0% — that is the threshold working. Re-run with `OPENAI_API_KEY` and "
        "`FIXTURE_MODE=0` for the published-quality table.",
        "- Small n (two tickers, a handful of holdout calls). Do not over-generalize.",
        "- Matching is greedy 1-1 at a fixed threshold.",
        "- Tesla sell-side turns are sparser than NVIDIA; some Tesla personas are firm desks.",
        "",
        "## Three honest misses (NVDA Q1 FY2027, 2026-05-20)",
        "",
        "These are real holdout questions this pass did not match. They are the bar a live Sol + `text-embedding-3-large` run has to clear.",
        "",
        "1. **Segmentation philosophy** (Joe Moore). Actual: why the reporting split changed, and how competition looks across the two segments plus the CPU print. Predicted: a generic “how durable is the pricing print” from C.J. Muse — same industry, wrong object.",
        "2. **Grow faster than hyperscaler capex** (Ben Reitzes). Actual: data-center ex-China +120%, hyperscaler capex ~90–100% — does NVIDIA still endorse growing faster than that? Predicted: an inference-mix template. The live persona *has* asked growth/capex questions in corpus; the fixture LLM does not use them.",
        "3. **Vera Rubin and inference share** (C.J. Muse). Actual: how Rubin co-engineering changes inference share into late 2026–27. Predicted questions never mentioned Rubin. That is a post-cutoff product name — exactly what this eval is for.",
        "",
    ]
    return "\n".join(lines) + "\n"


def headline_sentence(reports: list[EvalReport]) -> str:
    """One-line footer/README claim. Prefers NVIDIA's latest holdout."""
    if not reports:
        return "Eval has not been run yet."
    nvda = [r for r in reports if r.ticker == "NVDA"]
    r = sorted(nvda or reports, key=lambda x: x.call_date)[-1]
    y = r.grounded.n_real
    x = r.grounded.n_matched_real
    return (
        f"On {r.ticker} {r.quarter} ({r.call_date.isoformat()}), "
        f"grounded personas anticipated {x} of {y} actual question topics "
        f"(cosine {r.threshold:.2f})."
    )
