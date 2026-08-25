export const DISCLAIMER =
  'AI-simulated questions — not statements made by the real individuals.';

export interface PersonaCard {
  name: string;
  firm: string;
  slug: string;
  ticker: string;
  coverage_focus: string;
  question_style: string;
  persona_card: string;
  adjectives?: string[];
  archetype?: boolean;
  example_questions?: string[];
  terrain?: {
    focus: number;
    edge: number;
    raw_focus?: number;
    raw_edge?: number;
    n_scored?: number;
  };
}

export interface AnalystResult {
  slug: string;
  persona: PersonaCard;
  questions: string[];
  sentiment: number | null;
  adjectives: string[];
  retrieved_ids?: string[];
  error?: string | null;
}

export interface RunResult {
  run_id: string;
  ticker: string;
  status: string;
  analysts: AnalystResult[];
  temperature: number | null;
  cached?: boolean;
  fixture?: boolean;
  error?: string | null;
}

export interface SampleDoc {
  ticker: string;
  call_date: string;
  quarter: string;
  prepared_remarks: string;
}

export interface Meta {
  headline: string;
  disclaimer: string;
  model_cutoff: string;
}
