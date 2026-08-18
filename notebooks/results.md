# Eval results

Coverage / precision reported at cosine **0.80**. Sweep is 0.75–0.85. Thresholds are not selected after seeing scores — the headline number is always 0.80.

Model cutoff: `2026-02-16`. Any call on or before that date is refused (leakage guard).

Embedder: `fixture-lexical-embeddings`.

## Headline table (threshold = 0.80)

| Call | Method | Coverage | Precision | Attribution | n real | n sim |
|---|---|---:|---:|---:|---:|---:|
| ACME 2026-04-29 (Q1 2026) | persona | 12% | 4% | 100% | 8 | 24 |
| ACME 2026-04-29 (Q1 2026) | generic (no persona) | 0% | 0% | 0% | 8 | 24 |
| ACME 2026-04-29 (Q1 2026) | single-shot 15 | 0% | 0% | 0% | 8 | 15 |
| ACME 2026-07-29 (Q2 2026) | persona | 0% | 0% | 0% | 8 | 24 |
| ACME 2026-07-29 (Q2 2026) | generic (no persona) | 0% | 0% | 0% | 8 | 24 |
| ACME 2026-07-29 (Q2 2026) | single-shot 15 | 0% | 0% | 0% | 8 | 15 |
| ACME 2026-10-28 (Q3 2026) | persona | 0% | 0% | 0% | 8 | 24 |
| ACME 2026-10-28 (Q3 2026) | generic (no persona) | 0% | 0% | 0% | 8 | 24 |
| ACME 2026-10-28 (Q3 2026) | single-shot 15 | 0% | 0% | 0% | 8 | 15 |

## Persona vs. baselines (delta at 0.80)

| Call | Δ coverage vs generic | Δ coverage vs single-shot | Δ precision vs generic |
|---|---:|---:|---:|
| ACME 2026-04-29 | +12% | +12% | +4% |
| ACME 2026-07-29 | +0% | +0% | +0% |
| ACME 2026-10-28 | +0% | +0% | +0% |

## Similarity sweep (persona method only)

| Call | 0.75 cov | 0.80 cov | 0.85 cov | 0.75 prec | 0.80 prec | 0.85 prec |
|---|---:|---:|---:|---:|---:|---:|
| ACME 2026-04-29 | 12% | 12% | 12% | 4% | 4% | 4% |
| ACME 2026-07-29 | 0% | 0% | 0% | 0% | 0% | 0% |
| ACME 2026-10-28 | 0% | 0% | 0% | 0% | 0% | 0% |

## Limitations

- Fixture-mode numbers use batch TF-IDF embeddings, not `text-embedding-3-small`. Lexical cosine rarely reaches the 0.80 OpenAI-embedding threshold, so fixture coverage often prints 0% — that is the threshold working, not a silent pass. Re-run `make eval` with `OPENAI_API_KEY` for the published-quality table.
- Persona cards are built from historical questions; they do not include the eval call's Q&A when `before=` is used, but checked-in cards may include later calls. See README.
- Small n (one ticker, a handful of analysts). Do not over-generalize.
- Matching is greedy 1-1 at a fixed threshold; we do not shop for the prettiest cutoff.

