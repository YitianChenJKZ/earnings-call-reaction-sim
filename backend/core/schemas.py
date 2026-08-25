"""Pydantic v2 schemas for transcripts, questions, personas, runs, and eval."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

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


class QuestionRecord(BaseModel):
    id: str
    analyst: str
    firm: str
    question_text: str
    company: str
    quarter: str
    call_date: date
    source_url: str
    analyst_id: str

    @field_validator("company")
    @classmethod
    def company_upper(cls, v: str) -> str:
        return v.strip().upper()


class PersonaStyle(BaseModel):
    typical_length_words: int
    question_type_mix: dict[str, float] = Field(default_factory=dict)


class TerrainTraits(BaseModel):
    """Population-normalized analyst traits for the 3D terrain map."""

    focus: float  # normalized 0-10 (0 numbers ↔ 10 narrative)
    edge: float  # normalized 0-10 (0 softball ↔ 10 grilling)
    raw_focus: float
    raw_edge: float
    n_scored: int


class PersonaCard(BaseModel):
    name: str
    firm: str
    slug: str
    ticker: str
    question_ids: list[str] = Field(default_factory=list)
    coverage_themes: list[str] = Field(default_factory=list)
    style: PersonaStyle = Field(
        default_factory=lambda: PersonaStyle(typical_length_words=0, question_type_mix={})
    )
    persona_card: str = ""
    last_seen: date
    coverage_focus: str = ""
    question_style: str = ""
    recurring_concerns: list[str] = Field(default_factory=list)
    example_questions: list[str] = Field(default_factory=list)
    archetype: bool = False
    terrain: TerrainTraits | None = None


class SimulatedQuestion(BaseModel):
    text: str
    seed: int | None = None


class AnalystGeneration(BaseModel):
    questions: list[str] = Field(min_length=1, max_length=3)
    sentiment: float = Field(ge=0.0, le=10.0)
    adjectives: list[str] = Field(min_length=3, max_length=3)

    @field_validator("adjectives")
    @classmethod
    def three_adjectives(cls, v: list[str]) -> list[str]:
        cleaned = [a.strip() for a in v if a.strip()]
        if len(cleaned) != 3:
            raise ValueError("exactly 3 adjectives required")
        return cleaned[:3]


class AnalystResult(BaseModel):
    slug: str
    persona: PersonaCard
    questions: list[str] = Field(default_factory=list)
    sentiment: float | None = None
    adjectives: list[str] = Field(default_factory=list)
    retrieved_ids: list[str] = Field(default_factory=list)
    error: str | None = None
    tokens_used: int = 0


class RunResult(BaseModel):
    run_id: str
    ticker: str
    status: RunStatus
    analysts: list[AnalystResult] = Field(default_factory=list)
    temperature: float | None = None
    tokens_used: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    fixture_mode: bool = False
    fixture: bool = False
    cached: bool = False
    created_at: datetime | None = None
    error: str | None = None
    estimated_cost_usd: float | None = None


class RunCreate(BaseModel):
    ticker: str
    prepared_remarks: str
    grounded: bool = True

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
    sentiment: float | None = None


class EvalReport(BaseModel):
    ticker: str
    call_date: date
    quarter: str
    model_cutoff: date
    method: str
    threshold: float
    grounded: EvalMetrics
    ungrounded: EvalMetrics | None = None
    per_analyst: dict[str, float] = Field(default_factory=dict)
    predicted: list[PredictedItem] = Field(default_factory=list)
    # aliases used by older notebook helpers
    persona: EvalMetrics | None = None
    generic: EvalMetrics | None = None
    single_shot: EvalMetrics | None = None
    sweep: dict[str, dict[str, float]] = Field(default_factory=dict)
