#!/usr/bin/env python3
"""Run the eval suite and optionally write notebooks/results.md plus JSON caches."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.evaluate import evaluate_ticker, reports_to_markdown  # noqa: E402
from core.storage import list_tickers, load_personas, load_transcript  # noqa: E402
import config  # noqa: E402


async def _run(
    ticker: str | None, write: Path | None, baselines: bool, min_date: date | None
) -> str:
    tickers = [ticker.upper()] if ticker else list_tickers()
    reports = []
    for t in tickers:
        reports.extend(
            await evaluate_ticker(t, include_baselines=baselines, min_date=min_date)
        )
    for r in reports:
        transcript = load_transcript(r.ticker, r.call_date)
        payload = r.model_dump(mode="json")
        payload["real_qa"] = [q.model_dump(mode="json") for q in transcript.qa]
        payload["prepared_remarks"] = transcript.prepared_remarks
        payload["personas"] = [p.model_dump(mode="json") for p in load_personas(r.ticker)]
        cache = config.DATA_DIR / "eval" / r.ticker / f"{r.call_date.isoformat()}.json"
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"cached {cache}", file=sys.stderr)
    md = reports_to_markdown(reports)
    if write:
        write.parent.mkdir(parents=True, exist_ok=True)
        write.write_text(md, encoding="utf-8")
        print(f"Wrote {write}", file=sys.stderr)
    return md


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ticker", default=None)
    p.add_argument("--write", type=Path, default=None)
    p.add_argument("--no-baselines", action="store_true")
    p.add_argument(
        "--min-date",
        default="2026-02-17",
        help="Only eval calls on/after this date (must be after MODEL_CUTOFF_DATE).",
    )
    args = p.parse_args()
    min_date = date.fromisoformat(args.min_date) if args.min_date else None
    md = asyncio.run(_run(args.ticker, args.write, not args.no_baselines, min_date))
    print(md)


if __name__ == "__main__":
    main()
