export const BACKEND_URL =
  process.env.BACKEND_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

export type Tone = "neutral" | "skeptical" | "positive" | "pressing";

export type Persona = {
  name: string;
  firm: string;
  coverage_focus: string;
  question_style: string;
  recurring_concerns: string[];
  example_questions: string[];
  last_seen: string;
  slug?: string | null;
  ticker?: string | null;
};

export type CanonicalQuestion = {
  text: string;
  rationale: string;
  tone: Tone;
  confidence: number;
  cluster_size: number;
  variants: string[];
};

export type AnalystResult = {
  slug: string;
  persona: Persona;
  questions: CanonicalQuestion[];
  error?: string | null;
  tokens_used?: number;
};

export type RunResult = {
  run_id: string;
  ticker: string;
  status: string;
  analysts: AnalystResult[];
  tokens_used: number;
  fixture_mode?: boolean;
  error?: string | null;
  created_at?: string | null;
};

export type TickerInfo = {
  ticker: string;
  n_personas: number;
  n_transcripts: number;
  dates: string[];
};

export type MatchPair = {
  simulated: string;
  real: string;
  score: number;
  simulated_asker: string;
  real_asker: string;
  attribution_hit: boolean;
};

export type EvalMetrics = {
  threshold: number;
  coverage: number;
  precision: number;
  attribution: number;
  n_real: number;
  n_simulated: number;
  n_matched_real: number;
  n_matched_sim: number;
  n_attribution_hits: number;
  matches: MatchPair[];
};

export type PredictedItem = {
  asker: string;
  firm: string;
  slug: string;
  text: string;
  tone: Tone;
  confidence: number;
};

export type EvalReport = {
  ticker: string;
  call_date: string;
  quarter: string;
  model_cutoff: string;
  method: string;
  persona: EvalMetrics;
  generic: EvalMetrics | null;
  single_shot: EvalMetrics | null;
  sweep: Record<string, { coverage: number; precision: number; attribution: number }>;
  predicted: PredictedItem[];
  real_qa: { analyst_name: string; firm: string; question: string; mgmt_answer: string }[];
  prepared_remarks: string;
  personas: Persona[];
};

export type ApiError = {
  detail?: { code?: string; error?: string; detail?: string } | string;
};

export function parseApiError(payload: ApiError, fallback = "Request failed"): {
  code: string;
  error: string;
  detail: string;
} {
  const d = payload.detail;
  if (d && typeof d === "object") {
    return {
      code: d.code || "error",
      error: d.error || fallback,
      detail: d.detail || fallback,
    };
  }
  return { code: "error", error: fallback, detail: typeof d === "string" ? d : fallback };
}
