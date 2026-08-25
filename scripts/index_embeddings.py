#!/usr/bin/env python3
"""Embed corpus questions into the local SQLite vector store."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.llm import get_llm  # noqa: E402
from core.vectors import upsert_questions  # noqa: E402
import config  # noqa: E402


async def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch", type=int, default=64)
    args = p.parse_args()
    path = config.QUESTIONS_DIR / "corpus.jsonl"
    recs = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    client = get_llm()
    n = 0
    for i in range(0, len(recs), args.batch):
        batch = recs[i : i + args.batch]
        vecs = await client.embed([r["question_text"] for r in batch])
        rows = []
        for rec, vec in zip(batch, vecs):
            rows.append((rec["id"], rec["company"], rec["analyst_id"], rec["question_text"], vec))
        n += upsert_questions(rows)
        print(f"indexed {n}/{len(recs)}")
    print(f"done: {n} vectors → {config.VECTOR_DB_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
