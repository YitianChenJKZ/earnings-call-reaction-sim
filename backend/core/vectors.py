"""SQLite + numpy vector store for historical analyst questions."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np

import config
from core.llm import LLMClient, cosine


def _connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or config.VECTOR_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS embeddings (
            id TEXT PRIMARY KEY,
            ticker TEXT NOT NULL,
            analyst_id TEXT NOT NULL,
            text TEXT NOT NULL,
            dim INTEGER NOT NULL,
            vec BLOB NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_emb_ticker ON embeddings(ticker)")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_emb_analyst ON embeddings(ticker, analyst_id)"
    )
    return conn


def _to_blob(vec: np.ndarray) -> bytes:
    return np.asarray(vec, dtype=np.float32).tobytes()


def _from_blob(blob: bytes, dim: int) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32).reshape(dim).astype(np.float64)


def upsert_questions(
    rows: list[tuple[str, str, str, str, np.ndarray]],
    path: Path | None = None,
) -> int:
    """rows: (id, ticker, analyst_id, text, vec)."""
    conn = _connect(path)
    try:
        conn.executemany(
            """
            INSERT OR REPLACE INTO embeddings (id, ticker, analyst_id, text, dim, vec)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (qid, ticker, analyst_id, text, int(vec.shape[0]), _to_blob(vec))
                for qid, ticker, analyst_id, text, vec in rows
            ],
        )
        conn.commit()
        return len(rows)
    finally:
        conn.close()


def load_analyst_questions(
    ticker: str, analyst_id: str, path: Path | None = None
) -> list[tuple[str, str, np.ndarray]]:
    conn = _connect(path)
    try:
        cur = conn.execute(
            "SELECT id, text, dim, vec FROM embeddings WHERE ticker = ? AND analyst_id = ?",
            (ticker.upper(), analyst_id),
        )
        out: list[tuple[str, str, np.ndarray]] = []
        for qid, text, dim, blob in cur.fetchall():
            out.append((qid, text, _from_blob(blob, int(dim))))
        return out
    finally:
        conn.close()


def load_by_ids(
    ids: list[str], path: Path | None = None
) -> list[tuple[str, str, np.ndarray]]:
    if not ids:
        return []
    conn = _connect(path)
    try:
        qmarks = ",".join("?" * len(ids))
        cur = conn.execute(
            f"SELECT id, text, dim, vec FROM embeddings WHERE id IN ({qmarks})",
            ids,
        )
        out: list[tuple[str, str, np.ndarray]] = []
        for qid, text, dim, blob in cur.fetchall():
            out.append((qid, text, _from_blob(blob, int(dim))))
        return out
    finally:
        conn.close()


def count_embeddings(path: Path | None = None) -> int:
    conn = _connect(path)
    try:
        row = conn.execute("SELECT COUNT(*) FROM embeddings").fetchone()
        return int(row[0] if row else 0)
    finally:
        conn.close()


async def retrieve_for_persona(
    ticker: str,
    analyst_id: str,
    topic_vecs: np.ndarray,
    *,
    k: int | None = None,
    path: Path | None = None,
    question_ids: list[str] | None = None,
) -> list[tuple[str, str, float]]:
    """Return top-k (question_id, text, score) for this analyst vs topic chunks."""
    k = k or config.RETRIEVE_K
    stored = (
        load_by_ids(question_ids, path=path)
        if question_ids
        else load_analyst_questions(ticker, analyst_id, path=path)
    )
    if not stored or topic_vecs.size == 0:
        return []
    query_dim = int(topic_vecs.shape[1])
    usable = [(qid, text, vec) for qid, text, vec in stored if vec.shape[0] == query_dim]
    if len(usable) < len(stored):
        print(
            f"[vectors] {analyst_id}: skipped {len(stored) - len(usable)}/{len(stored)} "
            f"stored vectors with dim != {query_dim} — the index was built with a "
            "different embedder; re-run scripts/index_embeddings.py",
            file=sys.stderr,
            flush=True,
        )
    scored: list[tuple[str, str, float]] = []
    for qid, text, vec in usable:
        best = max(cosine(vec, topic_vecs[i]) for i in range(topic_vecs.shape[0]))
        scored.append((qid, text, best))
    scored.sort(key=lambda x: x[2], reverse=True)
    return scored[:k]


async def embed_topics(texts: list[str], client: LLMClient) -> np.ndarray:
    if not texts:
        return np.zeros((0, 1), dtype=np.float64)
    return await client.embed(texts)
