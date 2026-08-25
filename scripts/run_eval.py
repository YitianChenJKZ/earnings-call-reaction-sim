#!/usr/bin/env python3
"""Run grounded vs ungrounded eval on holdout calls. Writes docs/eval.md."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.evaluate import evaluate_ticker, headline_sentence, reports_to_markdown  # noqa: E402
from core.personas import select_personas  # noqa: E402
from core.storage import load_holdout  # noqa: E402
import config  # noqa: E402


async def _run(ticker: str | None, write: Path | None, baselines: bool) -> str:
    tickers = [ticker.upper()] if ticker else ["NVDA", "TSLA"]
    reports = []
    for t in tickers:
        reports.extend(await evaluate_ticker(t, include_baselines=baselines))
    for r in reports:
        transcript = load_holdout(r.ticker, r.call_date)
        payload = r.model_dump(mode="json")
        payload["real_qa"] = [q.model_dump(mode="json") for q in transcript.qa]
        payload["headline"] = headline_sentence([r])
        payload["personas"] = [p.model_dump(mode="json") for p in select_personas(r.ticker)]
        cache = config.DATA_DIR / "eval" / r.ticker / f"{r.call_date.isoformat()}.json"
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"cached {cache}", file=sys.stderr)
    md = reports_to_markdown(reports)
    if reports:
        md = f"> {headline_sentence(reports)}\n\n" + md
    if write:
        write.parent.mkdir(parents=True, exist_ok=True)
        write.write_text(md, encoding="utf-8")
        print(f"Wrote {write}", file=sys.stderr)
    return md


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ticker", default=None)
    p.add_argument("--write", type=Path, default=ROOT / "docs" / "eval.md")
    p.add_argument("--no-baselines", action="store_true")
    args = p.parse_args()
    md = asyncio.run(_run(args.ticker, args.write, not args.no_baselines))
    print(md)


if __name__ == "__main__":
    main()
