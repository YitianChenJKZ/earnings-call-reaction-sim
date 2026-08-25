"""Pure logic for terrain traits (focus, edge). No LLM calls live here.

Per-question scores come from an LLM classification (or the fixture heuristic);
this module owns the prompt, the response validation, the per-analyst
aggregation over persona.question_ids, and the population normalization.
"""

from __future__ import annotations

import statistics

from core.schemas import PersonaCard, QuestionRecord, TerrainTraits

# Distinctive marker string — FixtureLLM keys its deterministic heuristic off it.
TRAIT_MARKER = "Classify one sell-side analyst question"

# Strict JSON schema the model must return, verbatim in the system prompt.
QUESTION_SCORE_SCHEMA = (
    '{"question_id": "<id>", "focus_class": "mechanical" | "strategic", '
    '"edge_score": <number 0-10>, "rationale": "<under 20 words>"}'
)

_SYSTEM_PROMPT = f"""{TRAIT_MARKER} from an earnings call along two axes. Respond with strict JSON only — no prose, no markdown fences.

Axes:
- focus_class: "mechanical" — numbers questions (margins, guidance cadence, opex, segment mix, buybacks, unit economics) — or "strategic" — narrative questions (competition, product roadmap, market structure, long-term vision).
- edge_score: 0-10. 0-3 accepts management's framing (softball, congratulatory, housekeeping). 4-6 probes neutrally for clarification or detail. 7-10 challenges: presses on contradictions, competitor comparisons, or past-guidance misses.

Output schema:
{QUESTION_SCORE_SCHEMA}

Examples:
Q: "Congrats on a great quarter. Could you just remind us of the buyback cadence and the opex guide for next quarter?"
-> {{"question_id": "ex-1", "focus_class": "mechanical", "edge_score": 2, "rationale": "congratulatory numbers housekeeping"}}
Q: "Your largest customer is publicly sampling a competitor's silicon — why should we believe your share holds when the last roadmap slipped two quarters?"
-> {{"question_id": "ex-2", "focus_class": "strategic", "edge_score": 9, "rationale": "presses competitor threat and past roadmap slip"}}
Q: "How are you thinking about the product roadmap for the data center business into next year?"
-> {{"question_id": "ex-3", "focus_class": "strategic", "edge_score": 5, "rationale": "neutral roadmap probe"}}
"""


def classification_messages(record: QuestionRecord) -> list[dict]:
    """System + user messages asking for one strict-JSON question score."""
    user = f"question_id: {record.id}\nquestion_text: {record.question_text}"
    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


def parse_score(raw: dict, question_id: str) -> dict | None:
    """Validate one model response; return a canonical score dict or None."""
    if not isinstance(raw, dict):
        return None
    focus_class = raw.get("focus_class")
    if focus_class not in {"mechanical", "strategic"}:
        return None
    try:
        edge = float(raw.get("edge_score"))
    except (TypeError, ValueError):
        return None
    if edge != edge:  # NaN
        return None
    edge = max(0.0, min(10.0, edge))
    rationale = str(raw.get("rationale") or "").strip()[:120]
    return {
        "question_id": question_id,
        "focus_class": focus_class,
        "edge_score": edge,
        "rationale": rationale,
    }


def aggregate_personas(
    scores_by_qid: dict[str, dict],
    personas: list[PersonaCard],
    min_questions: int = 4,
) -> dict[tuple[str, str], dict]:
    """Raw per-analyst traits over persona.question_ids (NOT corpus analyst_id).

    Keyed by (ticker, slug): slugs are firm+name with no ticker component, so a
    firm desk or dual-coverage analyst would collide across tickers on slug
    alone. Personas with fewer than min_questions scored questions are excluded
    (no entry). Focus per question: mechanical=0, strategic=10.
    """
    out: dict[tuple[str, str], dict] = {}
    for persona in personas:
        scores = [scores_by_qid[q] for q in persona.question_ids if q in scores_by_qid]
        if len(scores) < min_questions:
            continue
        focus_vals = [0.0 if s["focus_class"] == "mechanical" else 10.0 for s in scores]
        edge_vals = [float(s["edge_score"]) for s in scores]
        out[(persona.ticker, persona.slug)] = {
            "raw_focus": sum(focus_vals) / len(focus_vals),
            "raw_edge": sum(edge_vals) / len(edge_vals),
            "n_scored": len(scores),
        }
    return out


def normalize_population(raw_by_slug: dict) -> dict:
    """Z-score each trait across the whole mapped population, mapped to 0-10.

    Key-agnostic: works for any hashable key (slug or (ticker, slug)).
    z is clamped to +-2.5 and mapped via 5 + z * (5 / 2.5). A trait with zero
    population stddev (or a population of one) maps everyone to 5.0.
    """
    slugs = list(raw_by_slug)

    def _normalize(key: str) -> dict[str, float]:
        vals = [float(raw_by_slug[s][key]) for s in slugs]
        if len(vals) < 2:
            return {s: 5.0 for s in slugs}
        mean = statistics.fmean(vals)
        std = statistics.pstdev(vals)
        if std == 0:
            return {s: 5.0 for s in slugs}
        normed: dict[str, float] = {}
        for s in slugs:
            z = (float(raw_by_slug[s][key]) - mean) / std
            z = max(-2.5, min(2.5, z))
            normed[s] = 5.0 + z * (5.0 / 2.5)
        return normed

    focus = _normalize("raw_focus")
    edge = _normalize("raw_edge")
    return {
        s: TerrainTraits(
            focus=round(focus[s], 2),
            edge=round(edge[s], 2),
            raw_focus=round(float(raw_by_slug[s]["raw_focus"]), 2),
            raw_edge=round(float(raw_by_slug[s]["raw_edge"]), 2),
            n_scored=int(raw_by_slug[s]["n_scored"]),
        )
        for s in slugs
    }
