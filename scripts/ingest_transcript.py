#!/usr/bin/env python3
"""Manual-first transcript ingestion.

Takes a raw pasted transcript file, segments prepared remarks vs Q&A
(one LLM call, or --offline regex), prints the result for human review,
and writes JSON under /data/transcripts unless --dry-run.

The LLM segmenter will confidently invent analyst names on messy input.
Always read the printed segmentation before passing --yes.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.ingest import parse_offline  # noqa: E402
from core.llm import get_llm  # noqa: E402
from core.schemas import Transcript  # noqa: E402
from core.storage import save_transcript  # noqa: E402
import config  # noqa: E402


async def parse_llm(raw: str, ticker: str, call_date: str, quarter: str, source_url: str | None) -> dict:
    client = get_llm()
    messages = [
        {
            "role": "system",
            "content": (
                "You segment an earnings-call transcript into JSON. "
                "Do NOT invent analyst names or firms. If a speaker is unclear, "
                "use 'Unknown' / 'Unknown'. Copy questions verbatim. Return JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Ticker hint: {ticker}\nDate hint: {call_date}\nQuarter hint: {quarter}\n"
                f"source_url: {source_url}\n\n"
                "Schema: {ticker, call_date (YYYY-MM-DD), quarter, prepared_remarks, "
                "qa: [{analyst_name, firm, question, mgmt_answer}], source, source_url}\n"
                "Split prepared remarks from Q&A. source is 'manual-paste'.\n\n"
                f"TRANSCRIPT:\n{raw}"
            ),
        },
    ]
    data = await client.chat_json(messages, model=config.MODEL_INGEST, temperature=0.0)
    data.setdefault("ticker", ticker)
    data.setdefault("call_date", call_date)
    data.setdefault("quarter", quarter)
    data.setdefault("source", "manual-paste")
    data.setdefault("source_url", source_url)
    return data


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path, help="Raw pasted transcript (.txt)")
    p.add_argument("--ticker", required=True)
    p.add_argument("--date", required=True, help="YYYY-MM-DD")
    p.add_argument("--quarter", required=True, help='e.g. "Q2 2026"')
    p.add_argument("--source-url", default=None)
    p.add_argument("--offline", action="store_true", help="Regex parser, no LLM")
    p.add_argument("--yes", action="store_true", help="Save without interactive confirm")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    raw = args.file.read_text(encoding="utf-8")
    date.fromisoformat(args.date)  # validate
    if args.offline or config.FIXTURE_MODE:
        data = parse_offline(raw, args.ticker, args.date, args.quarter, args.source_url)
    else:
        data = asyncio.run(
            parse_llm(raw, args.ticker, args.date, args.quarter, args.source_url)
        )
    transcript = Transcript.model_validate(data)
    print(transcript.model_dump_json(indent=2))
    print(
        f"\n# review: {len(transcript.qa)} Q&A turns, "
        f"{len(transcript.prepared_remarks.split())} words of remarks",
        file=sys.stderr,
    )
    if args.dry_run:
        return
    if not args.yes:
        confirm = input("Save this segmentation? [y/N] ").strip().lower()
        if confirm not in {"y", "yes"}:
            print("Aborted.", file=sys.stderr)
            return
    path = save_transcript(transcript)
    print(f"Wrote {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
