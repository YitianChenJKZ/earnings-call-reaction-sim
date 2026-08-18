"""Runtime configuration. Model names live here, not at call sites."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env")
load_dotenv(Path(__file__).resolve().parent / ".env")

DATA_DIR = REPO_ROOT / "data"
TRANSCRIPTS_DIR = DATA_DIR / "transcripts"
PERSONAS_DIR = DATA_DIR / "personas"
DB_PATH = DATA_DIR / "rehearsal.db"

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

# DECISION: gpt-4o-mini for sim + ingest to keep demo spend predictable.
# Swap via env without touching call sites.
MODEL_SIM = os.getenv("MODEL_SIM", "gpt-4o-mini")
MODEL_INGEST = os.getenv("MODEL_INGEST", "gpt-4o-mini")
MODEL_EMBED = "text-embedding-3-small"

# Training-data cutoff for the configured sim model. Eval refuses older calls.
MODEL_CUTOFF_DATE = date.fromisoformat(os.getenv("MODEL_CUTOFF_DATE", "2023-10-01"))

GLOBAL_MONTHLY_TOKEN_BUDGET = int(os.getenv("GLOBAL_MONTHLY_TOKEN_BUDGET", "2000000"))
INVITE_SIGNING_SECRET = os.getenv("INVITE_SIGNING_SECRET", "change-me-in-production")
DAILY_RUN_CAP = int(os.getenv("DAILY_RUN_CAP", "5"))
PER_RUN_TOKEN_CEILING = int(os.getenv("PER_RUN_TOKEN_CEILING", "60000"))

MAX_CONCURRENCY = 5
AGGREGATE_SIMILARITY_THRESHOLD = 0.82
EVAL_REPORT_THRESHOLD = 0.80
EVAL_SWEEP = (0.75, 0.80, 0.85)
DEFAULT_SEEDS = 3
QUESTIONS_PER_SEED = 3

# Fixture mode: no live OpenAI. Also auto-enabled when the key is missing.
_FIXTURE_FLAG = os.getenv("FIXTURE_MODE", "0").strip().lower() in {"1", "true", "yes"}
FIXTURE_MODE = _FIXTURE_FLAG or not OPENAI_API_KEY

SEED_INVITE_CODES = (
    ("DEMO-2026", "demo@local", DAILY_RUN_CAP),
    ("FOUNDERS", "founders@local", DAILY_RUN_CAP),
    ("PRESS-KIT", "press@local", DAILY_RUN_CAP),
)
