#!/usr/bin/env python3
"""Embed corpus questions into the local SQLite vector store."""

from __future__ import annotations

import argparse
import asyncio
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.llm import get_llm  # noqa: E402
from core.vectors import upsert_questions  # noqa: E402
import config  # noqa: E402


def purge(tickers: set[str]) -> int:
    """Drop existing rows for the tickers being re-indexed so stale ids die."""
    if not config.VECTOR_DB_PATH.exists():
        return 0
    conn = sqlite3.connect(str(config.VECTOR_DB_PATH))
    try:
        qmarks = ",".join("?" * len(tickers))
        cur = conn.execute(
            f"DELETE FROM embeddings WHERE ticker IN ({qmarks})", sorted(tickers)
        )
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


async def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch", type=int, default=64)
    p.add_argument(
        "--allow-fixture",
        action="store_true",
        help="Permit indexing with the fixture embedder. Fixture TF-IDF vectors are "
        "batch-relative and unusable for live retrieval; only for isolated test DBs.",
    )
    args = p.parse_args()

    client = get_llm()
    if client.fixture_mode and not args.allow_fixture:
        sys.exit(
            "Refusing to index with the fixture embedder: its vectors are relative to "
            "each batch's vocabulary and can never match live query embeddings.\n"
            "Set OPENAI_API_KEY (FIXTURE_MODE=0) or pass --allow-fixture for test DBs."
        )

    path = config.QUESTIONS_DIR / "corpus.jsonl"
    recs = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    dropped = purge({r["company"].upper() for r in recs})
    if dropped:
        print(f"purged {dropped} existing vectors for re-index")

    n = 0
    dim = None
    for i in range(0, len(recs), args.batch):
        batch = recs[i : i + args.batch]
        vecs = await client.embed([r["question_text"] for r in batch])
        dim = int(vecs.shape[1])
        rows = []
        for rec, vec in zip(batch, vecs):
            rows.append((rec["id"], rec["company"], rec["analyst_id"], rec["question_text"], vec))
        n += upsert_questions(rows)
        print(f"indexed {n}/{len(recs)}")
    mode = "fixture" if client.fixture_mode else config.MODEL_EMBED
    print(f"done: {n} vectors (dim={dim}, embedder={mode}) → {config.VECTOR_DB_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
