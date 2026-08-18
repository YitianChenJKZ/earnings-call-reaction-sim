#!/usr/bin/env python3
"""Rebuild persona cards for a ticker from historical transcripts."""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.personas import build_personas  # noqa: E402


async def _run(ticker: str, before: date | None) -> None:
    cards = await build_personas(ticker, before=before, persist=True)
    for c in cards:
        print(f"{c.slug:28} {c.name:22} {c.firm:22} last={c.last_seen}  {c.coverage_focus}")
    print(f"\nWrote {len(cards)} persona cards for {ticker.upper()}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ticker")
    p.add_argument("--before", default=None, help="Only use transcripts strictly before YYYY-MM-DD")
    args = p.parse_args()
    before = date.fromisoformat(args.before) if args.before else None
    asyncio.run(_run(args.ticker, before))


if __name__ == "__main__":
    main()
