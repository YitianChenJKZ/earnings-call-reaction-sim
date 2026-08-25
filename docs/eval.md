> On NVDA Q1 FY2027 (2026-05-20), grounded personas anticipated 0 of 6 actual question topics (cosine 0.55).

# Eval results

Coverage / precision at cosine **0.55**. Sweep is 0.45, 0.55, 0.65. Thresholds are not selected after seeing scores.

Model cutoff: `2026-02-16`. Corpus calls are strictly before this date; holdout is strictly after. Eval feeds **prepared remarks only**.

Embedder: `fixture-lexical-embeddings`.

## Headline table (grounded vs ungrounded)

| Call | Method | Coverage | Precision | Attribution | n real | n sim |
|---|---|---:|---:|---:|---:|---:|
| NVDA 2026-02-25 (Q4 FY2026) | grounded | 0% | 0% | 0% | 6 | 33 |
| NVDA 2026-02-25 (Q4 FY2026) | ungrounded | 0% | 0% | 0% | 6 | 33 |
| NVDA 2026-05-20 (Q1 FY2027) | grounded | 0% | 0% | 0% | 6 | 33 |
| NVDA 2026-05-20 (Q1 FY2027) | ungrounded | 0% | 0% | 0% | 6 | 33 |
| TSLA 2026-04-22 (Q1 2026) | grounded | 0% | 0% | 0% | 6 | 30 |
| TSLA 2026-04-22 (Q1 2026) | ungrounded | 0% | 0% | 0% | 6 | 30 |
| TSLA 2026-07-22 (Q2 2026) | grounded | 0% | 0% | 0% | 1 | 30 |
| TSLA 2026-07-22 (Q2 2026) | ungrounded | 0% | 0% | 0% | 1 | 30 |

## Grounded minus ungrounded (the architecture argument)

| Call | Δ coverage | Δ precision | Δ attribution |
|---|---:|---:|---:|
| NVDA 2026-02-25 | +0% | +0% | +0% |
| NVDA 2026-05-20 | +0% | +0% | +0% |
| TSLA 2026-04-22 | +0% | +0% | +0% |
| TSLA 2026-07-22 | +0% | +0% | +0% |

## Per-analyst hit rate (real analyst asked on the holdout call)

- NVDA 2026-02-25:
  - Atif Malik: 0%
  - Ben Reitzes: 0%
  - Aaron Rakers: 0%
  - Jim Schneider: 0%
- NVDA 2026-05-20:
  - Joe Moore: 0%
  - Ben Reitzes: 0%
  - C.J. Muse: 0%
  - Timothy Arcuri: 0%
  - Stacy Rasgon: 0%
  - Jim Schneider: 0%
- TSLA 2026-04-22:
  - Dan Levy: 0%
  - William Stein: 0%
  - Pierre Ferragu: 0%
  - Mark Delaney: 0%
- TSLA 2026-07-22: none of the first-class personas asked on this call.

## Limitations

- Fixture-mode numbers use batch TF-IDF embeddings, not `text-embedding-3-large`. Lexical cosine rarely reaches the OpenAI-embedding threshold, so fixture coverage often prints 0% — that is the threshold working. Re-run with `OPENAI_API_KEY` and `FIXTURE_MODE=0` for the published-quality table.
- Small n (two tickers, a handful of holdout calls). Do not over-generalize.
- Matching is greedy 1-1 at a fixed threshold.
- Tesla sell-side turns are sparser than NVIDIA; some Tesla personas are firm desks.

## Three honest misses (NVDA Q1 FY2027, 2026-05-20)

These are real holdout questions this pass did not match. They are the bar a live Sol + `text-embedding-3-large` run has to clear.

1. **Segmentation philosophy** (Joe Moore). Actual: why the reporting split changed, and how competition looks across the two segments plus the CPU print. Predicted: a generic “how durable is the pricing print” from C.J. Muse — same industry, wrong object.
2. **Grow faster than hyperscaler capex** (Ben Reitzes). Actual: data-center ex-China +120%, hyperscaler capex ~90–100% — does NVIDIA still endorse growing faster than that? Predicted: an inference-mix template. The live persona *has* asked growth/capex questions in corpus; the fixture LLM does not use them.
3. **Vera Rubin and inference share** (C.J. Muse). Actual: how Rubin co-engineering changes inference share into late 2026–27. Predicted questions never mentioned Rubin. That is a post-cutoff product name — exactly what this eval is for.

