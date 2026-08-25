"""Identical-document run cache. Repeat sample demos are free after the first."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import config


def document_key(
    ticker: str,
    remarks: str,
    *,
    grounded: bool,
    model: str,
    persona_slugs: list[str],
    fixture: bool,
) -> str:
    payload = json.dumps(
        {
            "v": 4,  # v4: persona entries carry content fingerprints, so persona
            # rebuilds (traits, cards) invalidate cached runs
            "ticker": ticker.upper(),
            "remarks": remarks.strip(),
            "grounded": grounded,
            "model": model,
            "fixture": fixture,
            "personas": sorted(persona_slugs),
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or config.CACHE_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS run_cache (
            cache_key TEXT PRIMARY KEY,
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    return conn


def get(cache_key: str, path: Path | None = None) -> dict[str, Any] | None:
    conn = _connect(path)
    try:
        row = conn.execute(
            "SELECT result_json FROM run_cache WHERE cache_key = ?", (cache_key,)
        ).fetchone()
        if not row:
            return None
        return json.loads(row[0])
    finally:
        conn.close()


def put(cache_key: str, payload: dict[str, Any], path: Path | None = None) -> None:
    conn = _connect(path)
    try:
        conn.execute(
            "INSERT OR REPLACE INTO run_cache (cache_key, result_json, created_at) VALUES (?, ?, ?)",
            (
                cache_key,
                json.dumps(payload),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
