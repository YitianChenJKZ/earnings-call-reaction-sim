# Call temperature — simulated sell-side Q&A, grounded in real transcripts

Watch covering analysts light up across a 3-D terrain of the analyst community as they ask the questions this print will actually draw.

![Analyst terrain](docs/screenshots/03-terrain-desktop.png)

**The terrain, in four sentences.** Each analyst sits at a fixed spot on the ground plane computed from their real historical questions: X is **Focus** (0 numbers ↔ 10 narrative, the share of strategic vs financial-mechanical questions they ask) and Z is **Edge** (0 softball ↔ 10 grilling, how hard each question presses, scored 0–10 per question). Both traits are classified per corpus question by the extraction model at temperature 0, averaged per analyst (only analysts with ≥4 scored questions get positions), then z-scored across the analyst population and clamped at ±2.5σ onto a 0–10 scale so the map doesn't collapse to the middle. Elevation and color are the live **Stance** — the 0–10 sentiment each persona expresses about *this* document — interpolated with a Gaussian kernel so peaks are enthusiasm and valleys are skepticism. Ten audited scoring examples with rationales: [`docs/trait-scoring-samples.md`](docs/trait-scoring-samples.md); positions are derived from each analyst's public questioning history and re-running the scorer costs zero LLM calls on an unchanged corpus.

![Share card](docs/screenshots/08-share-card.png)

_Live demo:_ not deployed yet — [run it locally](#quickstart).

**On NVDA Q1 FY2027 (2026-05-20), grounded personas anticipated 0 of 6 actual question topics (cosine 0.55, fixture-lexical embeddings).** That 0% is the threshold working, not a silent pass. Re-run with a live key for the published-quality table in [`docs/eval.md`](docs/eval.md).

## The idea

Companies rehearse earnings calls blind. This app loads **real sell-side analysts** (C.J. Muse, Joe Moore, Adam Jonas, …), retrieves **their own historical questions**, and has them react to prepared remarks: 1–3 questions in their voice, a 0–10 sentiment, three adjectives. The wait is the show — the terrain starts at sea level and rises as each persona's stance streams in over SSE. A "map view" toggle gives a flat 2-D contour rendering of the same data (also the automatic fallback when WebGL is unavailable).

Every persona card is labelled: **AI-simulated questions — not statements made by the real individuals.**

## Quickstart

Verified on macOS, Python 3.13, Node 25. Python 3.11+ should work.

**Live (default):** put an OpenAI key in `.env`, keep `FIXTURE_MODE=0`.

```bash
git clone https://github.com/YitianChenJKZ/earnings-call-reaction-sim.git
cd earnings-call-reaction-sim
python3 -m venv .venv && source .venv/bin/activate
cp .env.example .env                       # add OPENAI_API_KEY
make install
make dev                                   # API :8000 + UI :3000
```

The question embeddings and terrain coordinates ship in the repo, so a fresh
clone runs as-is. Regenerate them only after changing the corpus (both are
idempotent; `compute_traits` re-scores nothing that is already cached):

```bash
PYTHONPATH=backend python scripts/index_embeddings.py
```

```bash
PYTHONPATH=backend python scripts/compute_traits.py
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000) and tap **Try the sample earnings call**. That runs NVIDIA’s post-cutoff Q1 FY2027 prepared remarks through the live pipeline. Repeat taps are cached.

**Keyless / CI:** `FIXTURE_MODE=1` in `.env`. The header shows an **offline demo mode** badge. Generation is a deterministic stand-in; eval coverage will print 0% at the OpenAI cosine threshold.

```bash
make test-backend     # pytest, fixture LLM
make capture          # docs/screenshots (starts servers if needed)
```

Never put the key in `VITE_*` or client bundles. It stays in server `.env`.

## How it works

1. **Corpus** — 8 pre-cutoff quarters each for NVDA and TSLA (`call_date < 2026-02-16`). Sources and robots.txt notes: [`data/raw/MANIFEST.md`](data/raw/MANIFEST.md). Extractor: [`backend/core/extract.py`](backend/core/extract.py).
2. **Holdout** — post-cutoff calls in [`data/holdout/`](data/holdout/), used only for eval. Sample button = NVDA 2026-05-20 remarks.
3. **Personas** — ≥2 corpus questions → named card with cited question IDs; leftovers can fold into a firm desk. [`scripts/build_personas.py`](scripts/build_personas.py).
4. **Retrieval** — SQLite + numpy ([`backend/core/vectors.py`](backend/core/vectors.py)). Each persona retrieves only *their* `question_ids`.
5. **Generation** — `GENERATION_MODEL` (default `gpt-5.6-sol`) returns 1–3 questions, sentiment 0–10, exactly 3 adjectives. SSE from [`backend/api/routes.py`](backend/api/routes.py).
6. **Terrain traits** — `scripts/compute_traits.py` classifies every corpus question (focus class + edge score) with `EXTRACTION_MODEL`, caches scores in `data/traits/question_scores.jsonl`, and writes normalized `terrain` coordinates into each persona card. Rendering: three.js contour mesh in [`frontend/src/components/TerrainView.tsx`](frontend/src/components/TerrainView.tsx) with a d3-contour 2-D fallback ("map view", auto-selected if WebGL fails).
7. **Eval** — prepared remarks only vs real Q&A; grounded vs ungrounded ablation. [`docs/eval.md`](docs/eval.md).

## Limitations

- Persona grounding is only as deep as the extracted Q&A. Tesla named turns are sparser than NVIDIA; some Tesla nodes are firm desks.
- No guarantee the real analyst would ask these questions. The disclaimer is on every card.
- Eval n is small (two tickers, four holdout calls). Fixture-lexical numbers are not the live-embedding numbers.
- Knowledge cutoff used: **2026-02-16**.

## Architecture

| Piece | Path |
|---|---|
| Config / models / cutoff | [`backend/config.py`](backend/config.py) |
| Extract | [`backend/core/extract.py`](backend/core/extract.py) |
| Personas | [`backend/core/personas.py`](backend/core/personas.py) |
| Simulate | [`backend/core/simulate.py`](backend/core/simulate.py) |
| Eval | [`backend/core/evaluate.py`](backend/core/evaluate.py) |
| API | [`backend/api/routes.py`](backend/api/routes.py) |
| Terrain traits | [`backend/core/traits.py`](backend/core/traits.py), [`scripts/compute_traits.py`](scripts/compute_traits.py) |
| UI | [`frontend/src/App.tsx`](frontend/src/App.tsx), [`frontend/src/components/TerrainView.tsx`](frontend/src/components/TerrainView.tsx), [`frontend/src/components/TerrainMap2D.tsx`](frontend/src/components/TerrainMap2D.tsx) |
| Decisions | [`docs/decisions.md`](docs/decisions.md) |
| Design thesis | [`docs/design-notes.md`](docs/design-notes.md) |

## License

Private proof-of-work unless otherwise noted.
