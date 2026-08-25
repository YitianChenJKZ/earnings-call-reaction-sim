#!/usr/bin/env python3
"""Rebuild persona cards for a ticker from corpus question records."""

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
    first = sum(1 for c in cards if not c.archetype)
    desks = sum(1 for c in cards if c.archetype)
    for c in cards:
        kind = "desk" if c.archetype else "named"
        print(
            f"{c.slug:32} {kind:5} {c.name:28} {c.firm:22} "
            f"n={len(c.question_ids):2} last={c.last_seen}  {c.coverage_focus}"
        )
    print(f"\nWrote {len(cards)} cards for {ticker.upper()} ({first} named, {desks} firm desks)")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ticker")
    p.add_argument("--before", default=None, help="Only use questions strictly before YYYY-MM-DD")
    args = p.parse_args()
    before = date.fromisoformat(args.before) if args.before else None
    asyncio.run(_run(args.ticker, before))


if __name__ == "__main__":
    main()
