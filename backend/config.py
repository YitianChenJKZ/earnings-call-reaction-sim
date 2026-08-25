"""Runtime configuration. Model names live here, not at call sites."""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env")
load_dotenv(Path(__file__).resolve().parent / ".env")


def _path_from_env(var: str, default: Path) -> Path:
    raw = os.getenv(var, "").strip()
    if not raw:
        return default
    path = Path(raw)
    return path if path.is_absolute() else REPO_ROOT / path


_default_data = REPO_ROOT / "data"
if not _default_data.exists() and (Path(__file__).resolve().parent / "data").exists():
    # bundled layout: Vercel builds the backend service from backend/, and the
    # build command copies data/ into the service root
    _default_data = Path(__file__).resolve().parent / "data"
DATA_DIR = _path_from_env("DATA_DIR", _default_data)
TRANSCRIPTS_DIR = DATA_DIR / "transcripts"
HOLDOUT_DIR = DATA_DIR / "holdout"
PERSONAS_DIR = DATA_DIR / "personas"
QUESTIONS_DIR = DATA_DIR / "questions"
SAMPLES_DIR = DATA_DIR / "samples"
# Serverless filesystems are read-only outside /tmp; Vercel sets VERCEL=1.
_WRITABLE = Path("/tmp/call-temperature") if os.getenv("VERCEL") else DATA_DIR
SHARE_CARDS_DIR = _path_from_env("SHARE_CARDS_DIR", _WRITABLE / "share_cards")
DB_PATH = _path_from_env("DB_PATH", _WRITABLE / "rehearsal.db")
VECTOR_DB_PATH = _path_from_env("VECTOR_DB_PATH", DATA_DIR / "embeddings.sqlite")
CACHE_DB_PATH = _path_from_env("CACHE_DB_PATH", _WRITABLE / "run_cache.sqlite")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

GENERATION_MODEL = os.getenv("GENERATION_MODEL", "gpt-5.6-sol")
EXTRACTION_MODEL = os.getenv("EXTRACTION_MODEL", "gpt-5.6-luna")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-large")
# Back-compat aliases used by older call sites.
MODEL_SIM = os.getenv("MODEL_SIM", GENERATION_MODEL)
MODEL_INGEST = os.getenv("MODEL_INGEST", EXTRACTION_MODEL)
MODEL_EMBED = os.getenv("EMBEDDING_MODEL", EMBEDDING_MODEL)
MODEL_REASONING_EFFORT = os.getenv("MODEL_REASONING_EFFORT", "low")

# GPT-5.6 Sol/Luna/Terra knowledge cutoff per OpenAI model cards (fetched 2026-08-25).
MODEL_CUTOFF_DATE = date.fromisoformat(os.getenv("MODEL_CUTOFF_DATE", "2026-02-16"))

PER_RUN_TOKEN_CEILING = int(os.getenv("PER_RUN_TOKEN_CEILING", "80000"))
MAX_PERSONAS_PER_RUN = int(os.getenv("MAX_PERSONAS_PER_RUN", "16"))
MAX_OUTPUT_TOKENS_PER_PERSONA = int(os.getenv("MAX_OUTPUT_TOKENS_PER_PERSONA", "400"))
RETRIEVE_K = int(os.getenv("RETRIEVE_K", "5"))
MAX_CONCURRENCY = int(os.getenv("MAX_CONCURRENCY", "4"))

EVAL_REPORT_THRESHOLD = float(os.getenv("EVAL_REPORT_THRESHOLD", "0.55"))
EVAL_SWEEP = (0.45, 0.55, 0.65)

# Live API is the default. Fixture is an explicit opt-in for CI / keyless dev.
_FIXTURE_FLAG = os.getenv("FIXTURE_MODE", "0").strip().lower() in {"1", "true", "yes"}
FIXTURE_MODE = _FIXTURE_FLAG

# Rough USD / 1M tokens for console cost logs (not billed invoices).
COST_PER_MTOK = {
    "gpt-5.6-sol": {"input": 4.00, "output": 20.00},
    "gpt-5.6-luna": {"input": 0.20, "output": 1.20},
    "gpt-5.6-terra": {"input": 2.00, "output": 12.00},
    "text-embedding-3-large": {"input": 0.13, "output": 0.0},
    "text-embedding-3-small": {"input": 0.02, "output": 0.0},
}


def require_live_or_fixture() -> None:
    if FIXTURE_MODE:
        print("FIXTURE_MODE=1 — using deterministic fixture LLM (no OpenAI calls).", file=sys.stderr)
        return
    if not OPENAI_API_KEY:
        print(
            "OPENAI_API_KEY is missing. Live generation is the default.\n"
            "Add a key to .env, or set FIXTURE_MODE=1 for keyless local/CI.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    print(f"Live mode: model={GENERATION_MODEL}", file=sys.stderr)
