# Call temperature — simulated sell-side Q&A, grounded in real transcripts

Watch covering analysts light up around NVIDIA or Tesla as they ask the questions this print will actually draw.

![Landing](docs/screenshots/01-landing-desktop.png)

![Share card](docs/screenshots/08-share-card.png)

_Live demo:_ not deployed yet — [run it locally](#quickstart).

**On NVDA Q1 FY2027 (2026-05-20), grounded personas anticipated 0 of 6 actual question topics (cosine 0.55, fixture-lexical embeddings).** That 0% is the threshold working, not a silent pass. Re-run with a live key for the published-quality table in [`docs/eval.md`](docs/eval.md).

## The idea

Companies rehearse earnings calls blind. This app loads **real sell-side analysts** (C.J. Muse, Joe Moore, Adam Jonas, …), retrieves **their own historical questions**, and has them react to prepared remarks: 1–3 questions in their voice, a 0–10 sentiment, three adjectives. The wait is the show — a D3 canvas orbit fills in over SSE.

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
PYTHONPATH=backend python scripts/index_embeddings.py   # once, with the key
make dev                                   # API :8000 + UI :3000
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
6. **Eval** — prepared remarks only vs real Q&A; grounded vs ungrounded ablation. [`docs/eval.md`](docs/eval.md).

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
| UI | [`frontend/src/App.tsx`](frontend/src/App.tsx), [`frontend/src/components/NetworkCanvas.tsx`](frontend/src/components/NetworkCanvas.tsx) |
| Decisions | [`docs/decisions.md`](docs/decisions.md) |
| Design thesis | [`docs/design-notes.md`](docs/design-notes.md) |

## License

Private proof-of-work unless otherwise noted.
