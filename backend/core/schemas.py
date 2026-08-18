"""Pydantic v2 schemas for transcripts, personas, runs, and eval."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Tone = Literal["neutral", "skeptical", "positive", "pressing"]
RunStatus = Literal["queued", "running", "completed", "partial", "failed"]


class QATurn(BaseModel):
    analyst_name: str
    firm: str
    question: str
    mgmt_answer: str = ""


class Transcript(BaseModel):
    ticker: str
    call_date: date
    quarter: str
    prepared_remarks: str
    qa: list[QATurn] = Field(default_factory=list)
    source: str = "manual-paste"
    source_url: str | None = None

    @field_validator("ticker")
    @classmethod
    def ticker_upper(cls, v: str) -> str:
        v = v.strip().upper()
        if not v:
            raise ValueError("ticker is required")
        return v

    @field_validator("prepared_remarks")
    @classmethod
    def remarks_nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("prepared_remarks is required")
        return v


class PersonaCard(BaseModel):
    name: str
    firm: str
    coverage_focus: str
    question_style: str
    recurring_concerns: list[str] = Field(default_factory=list)
    example_questions: list[str] = Field(default_factory=list)
    last_seen: date
    slug: str | None = None
    ticker: str | None = None


class SimulatedQuestion(BaseModel):
    text: str
    rationale: str
    tone: Tone
    seed: int | None = None


class CanonicalQuestion(BaseModel):
    text: str
    rationale: str
    tone: Tone
    confidence: float = Field(ge=0.0, le=1.0)
    cluster_size: int
    variants: list[str] = Field(default_factory=list)


class AnalystResult(BaseModel):
    slug: str
    persona: PersonaCard
    questions: list[CanonicalQuestion] = Field(default_factory=list)
    error: str | None = None
    tokens_used: int = 0


class RunResult(BaseModel):
    run_id: str
    ticker: str
    status: RunStatus
    analysts: list[AnalystResult] = Field(default_factory=list)
    tokens_used: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    fixture_mode: bool = False
    created_at: datetime | None = None
    error: str | None = None


class RunCreate(BaseModel):
    ticker: str
    prepared_remarks: str
    seeds: int = 3
    invite_code: str | None = None

    @field_validator("ticker")
    @classmethod
    def ticker_upper(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("prepared_remarks")
    @classmethod
    def remarks_nonempty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("prepared_remarks is required")
        return v

    @field_validator("seeds")
    @classmethod
    def seeds_range(cls, v: int) -> int:
        if v < 1 or v > 8:
            raise ValueError("seeds must be between 1 and 8")
        return v


class MatchPair(BaseModel):
    simulated: str
    real: str
    score: float
    simulated_asker: str
    real_asker: str
    attribution_hit: bool


class EvalMetrics(BaseModel):
    threshold: float
    coverage: float
    precision: float
    attribution: float
    n_real: int
    n_simulated: int
    n_matched_real: int
    n_matched_sim: int
    n_attribution_hits: int
    matches: list[MatchPair] = Field(default_factory=list)


class PredictedItem(BaseModel):
    asker: str
    firm: str
    slug: str
    text: str
    tone: Tone
    confidence: float


class EvalReport(BaseModel):
    ticker: str
    call_date: date
    quarter: str
    model_cutoff: date
    method: str
    persona: EvalMetrics
    generic: EvalMetrics | None = None
    single_shot: EvalMetrics | None = None
    sweep: dict[str, dict[str, float]] = Field(default_factory=dict)
    predicted: list[PredictedItem] = Field(default_factory=list)
