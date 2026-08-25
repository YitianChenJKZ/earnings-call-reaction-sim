#!/usr/bin/env python3
"""Score corpus questions on focus/edge and write terrain traits onto persona cards.

Per-question scores are cached in data/traits/question_scores.jsonl; re-running
on an unchanged corpus makes zero LLM calls. Aggregation goes through
persona.question_ids (analysts span firms), and normalization is z-scored
across the whole mapped population (all tickers together).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.llm import get_llm  # noqa: E402
from core.schemas import QuestionRecord  # noqa: E402
from core.storage import load_personas, save_persona  # noqa: E402
from core.traits import (  # noqa: E402
    aggregate_personas,
    classification_messages,
    normalize_population,
    parse_score,
)
import config  # noqa: E402

SAMPLES_DOC = ROOT / "docs" / "trait-scoring-samples.md"


def cache_path() -> Path:
    return config.DATA_DIR / "traits" / "question_scores.jsonl"


def load_cache(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    scores: dict[str, dict] = {}
    corrupt = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            # e.g. a run killed mid-append left a truncated final line
            corrupt += 1
            continue
        scores[row["question_id"]] = row
    if corrupt:
        print(
            f"warning: dropped {corrupt} corrupt line(s) from {path}; rewriting",
            file=sys.stderr,
        )
        # rewrite so a truncated tail can't glue itself onto the next append
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            for row in scores.values():
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    return scores


def append_cache(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


async def score_question(client, sem: asyncio.Semaphore, record: QuestionRecord) -> dict | None:
    """Score one question; retry once on parse failure, warn and skip on second."""
    async with sem:
        for attempt in (1, 2):
            try:
                raw = await client.chat_json(
                    classification_messages(record),
                    model=config.EXTRACTION_MODEL,
                    temperature=0.0,
                    max_tokens=200,
                )
            except Exception as exc:  # noqa: BLE001 — keep the batch alive
                if attempt == 2:
                    print(f"warning: {record.id}: call failed after retry: {exc}", file=sys.stderr)
                    return None
                continue
            parsed = parse_score(raw, record.id)
            if parsed is not None:
                return parsed
        print(f"warning: {record.id}: unusable response after retry, skipping", file=sys.stderr)
        return None


def _truncate(text: str, limit: int) -> str:
    flat = " ".join(text.split()).replace("|", "\\|")
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def write_samples_doc(scores: dict[str, dict], records_by_id: dict[str, QuestionRecord], model_label: str) -> None:
    rows = sorted(
        (s for s in scores.values() if s["question_id"] in records_by_id),
        key=lambda s: (float(s["edge_score"]), s["question_id"]),
    )
    if not rows:
        return
    n = len(rows)
    if n <= 10:
        picked = rows
    else:
        idxs = sorted({round(i * (n - 1) / 9) for i in range(10)})
        picked = [rows[i] for i in idxs]
    lines = [
        "# Trait scoring audit samples",
        "",
        "Each real analyst question is scored on two axes by the extraction model:",
        "`focus_class` — mechanical (margins, guidance, opex, buybacks, unit economics)",
        "vs strategic (competition, roadmap, market structure, long-term vision) — and",
        "`edge_score` 0-10 (0-3 accepts management framing, 4-6 probes neutrally,",
        "7-10 presses on contradictions, competitors, or past-guidance misses).",
        "The rows below are deterministic audit samples spread evenly across the edge range.",
        "",
        "| question id | question (truncated) | focus_class | edge | rationale |",
        "|---|---|---|---|---|",
    ]
    for s in picked:
        rec = records_by_id[s["question_id"]]
        lines.append(
            f"| {s['question_id']} | {_truncate(rec.question_text, 110)} | "
            f"{s['focus_class']} | {float(s['edge_score']):g} | {_truncate(s.get('rationale', ''), 120)} |"
        )
    lines += ["", f"Total questions scored: {len(scores)}. Model: {model_label}.", ""]
    SAMPLES_DOC.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {SAMPLES_DOC.relative_to(ROOT)} ({len(picked)} sample rows)")


async def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--allow-fixture",
        action="store_true",
        help="Permit scoring with the fixture LLM. Fixture scores are a keyword "
        "heuristic, not real classifications; only for isolated test data.",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview without writing or spending: unscored questions are "
        "counted, not scored (no LLM calls, no cache, no persona updates, "
        "no docs).",
    )
    args = p.parse_args()

    client = get_llm()
    if client.fixture_mode and not args.allow_fixture:
        sys.exit(
            "Refusing to score with the fixture LLM: its keyword-heuristic scores are "
            "deterministic stand-ins, not real classifications.\n"
            "Set OPENAI_API_KEY (FIXTURE_MODE=0) or pass --allow-fixture for test data."
        )

    corpus_path = config.QUESTIONS_DIR / "corpus.jsonl"
    records = [
        QuestionRecord.model_validate(json.loads(line))
        for line in corpus_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    records_by_id = {r.id: r for r in records}

    model_label = "fixture" if client.fixture_mode else config.EXTRACTION_MODEL
    cache_file = cache_path()
    # Only rows scored by the current model count as cached: a --allow-fixture
    # run must never satisfy a later live run (and vice versa), and a model
    # change re-scores. Mismatched rows stay in the file but are superseded on
    # append (load_cache lets later lines win by question_id).
    all_rows = load_cache(cache_file)
    scores = {qid: r for qid, r in all_rows.items() if r.get("model") == model_label}
    cached_hits = sum(1 for r in records if r.id in scores)
    todo = [r for r in records if r.id not in scores]

    sem = asyncio.Semaphore(config.MAX_CONCURRENCY)
    new_rows: list[dict] = []
    if todo and not args.dry_run:
        results = await asyncio.gather(*(score_question(client, sem, r) for r in todo))
        new_rows = [row for row in results if row is not None]
        for row in new_rows:
            row["model"] = model_label
            scores[row["question_id"]] = row
        print(
            f"scores: {cached_hits} cached, {len(new_rows)} newly scored, "
            f"{len(todo) - len(new_rows)} failed"
        )
    elif todo:
        print(f"dry-run: {cached_hits} cached; {len(todo)} questions would be scored (no LLM calls made)")
    else:
        print(f"scores: {cached_hits} cached, 0 newly scored, 0 failed")

    if new_rows and not args.dry_run:
        append_cache(cache_file, new_rows)
        print(f"appended {len(new_rows)} rows to {cache_file}")

    # Aggregate over every ticker that has a persona dir.
    tickers = (
        sorted(d.name for d in config.PERSONAS_DIR.iterdir() if d.is_dir())
        if config.PERSONAS_DIR.exists()
        else []
    )
    personas = []  # (ticker, card)
    for ticker in tickers:
        personas.extend((ticker, card) for card in load_personas(ticker))
    cards = [card for _t, card in personas]
    raw = aggregate_personas(scores, cards, min_questions=4)
    normalized = normalize_population(raw)

    for ticker, card in personas:
        # keyed by (ticker, slug); None clears any stale value
        card.terrain = normalized.get((card.ticker, card.slug))
        if not args.dry_run:
            save_persona(ticker, card)
    if not args.dry_run:
        print(f"updated {len(personas)} persona cards ({len(normalized)} with terrain)")

    if not args.dry_run:
        write_samples_doc(scores, records_by_id, model_label)

    print(f"\n{'slug':<28} {'ticker':<6} {'n':>3} {'raw_f':>6} {'raw_e':>6} {'focus':>6} {'edge':>6}")
    for ticker, card in personas:
        t = normalized.get((card.ticker, card.slug))
        if t is None:
            continue
        print(
            f"{card.slug:<28} {ticker:<6} {t.n_scored:>3} "
            f"{t.raw_focus:>6.2f} {t.raw_edge:>6.2f} {t.focus:>6.2f} {t.edge:>6.2f}"
        )
    excluded = [
        (ticker, card, sum(1 for q in card.question_ids if q in scores))
        for ticker, card in personas
        if (card.ticker, card.slug) not in normalized
    ]
    if excluded:
        print("\nexcluded (fewer than 4 scored questions):")
        for ticker, card, k in excluded:
            print(f"  {card.slug} ({ticker}): {k} scored")
    if args.dry_run:
        print("\ndry-run: nothing was written")


if __name__ == "__main__":
    asyncio.run(main())
