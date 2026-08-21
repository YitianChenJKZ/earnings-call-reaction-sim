# Earnings-call reaction sim — predict the sell-side analyst Q&A before the call happens.

![Predicted Q&A for ACME in mock mode](docs/screenshots/03-output.png)

_Live demo:_ not deployed yet — [run it in 60 seconds](#quickstart). If you later host the Next.js app, drop the URL here.

## The idea

Listed companies rehearse earnings calls blind. Management knows the prepared remarks; they do not know which questions the covering sell-side will ask, or how those remarks will land. This repo simulates a panel of sell-side analyst personas — different banks, coverage angles, and question styles — reacting to the prepared remarks and emitting the questions they would actually ask.

IR can paste remarks, get a predicted Q&A roster, then (in eval mode) score that roster against the real transcript once the call has happened. The accuracy table is the product; the UI is how you look at it.

This is the same brief → society → simulation workflow as audience simulation, pointed at investor relations: the “society” is a small, coverage-specific analyst panel rather than a consumer population.

The UI is branded **Rehearsal**. The bundled demo ticker is fictional **ACME** (Acme Automation). Analyst names are stock characters, not live coverage.

## Quickstart

Verified on macOS with **Python 3.13.3** and **Node v25.5.0**. Python 3.11+ should work.

Mock mode is the default. No API key is required.

```bash
git clone https://github.com/YitianChenJKZ/earnings-call-reaction-sim.git
cd earnings-call-reaction-sim
python3 -m venv .venv && source .venv/bin/activate
cp .env.example .env                          # FIXTURE_MODE=1, empty OPENAI_API_KEY
cp frontend/.env.local.example frontend/.env.local
make install                                  # pip + npm + Playwright Chromium
make dev                                      # API http://127.0.0.1:8000 + UI :3000
```

Open [http://127.0.0.1:3000/access?code=DEMO-2026](http://127.0.0.1:3000/access?code=DEMO-2026). The yellow **MOCK MODE** banner means the fixture LLM is answering — no OpenAI calls.

Seeded invite codes (5 runs/day each): `DEMO-2026`, `FOUNDERS`, `PRESS-KIT`. Eval routes are ungated.

```bash
make test-backend     # 29 pytest, fixture LLM only
make capture          # writes docs/screenshots/*.png (starts servers if needed)
```

Optional live path: put an OpenAI key in `.env`, set `FIXTURE_MODE=0`, restart. Models live in [`backend/config.py`](backend/config.py) (`MODEL_SIM=gpt-5.6-terra`, cutoff `2026-02-16`). Never put the key in `NEXT_PUBLIC_*`; the frontend env is `BACKEND_URL` only.

## How it works

1. **Transcripts** live as JSON under [`data/transcripts/{TICKER}/{YYYY-MM-DD}.json`](data/transcripts/ACME/). [`scripts/ingest_transcript.py`](scripts/ingest_transcript.py) calls [`backend/core/ingest.py`](backend/core/ingest.py) to split raw text into prepared remarks vs `qa[]`.
2. **Personas** are built from that history. [`scripts/build_personas.py`](scripts/build_personas.py) → [`backend/core/personas.py`](backend/core/personas.py) groups Q&A by `(analyst_name, firm)` and writes cards (coverage focus, style, recurring concerns, example questions) to [`data/personas/`](data/personas/ACME/).
3. **A run** (`POST /api/runs`, [`backend/api/routes.py`](backend/api/routes.py)) loads those cards, then [`backend/core/simulate.py`](backend/core/simulate.py) asks each persona for 3 questions × `seeds` (default 3). Each seed is a JSON chat completion; GPT-5.x diversity is prompt-variation because the API ignores custom temperature.
4. **Aggregation** ([`backend/core/aggregate.py`](backend/core/aggregate.py)) embeds the seeded questions, greedily clusters by cosine similarity, and ranks by cluster frequency. Confidence = cluster size / seeds.
5. **Eval** ([`backend/core/evaluate.py`](backend/core/evaluate.py)) is leakage-gated: `call_date` must be after `MODEL_CUTOFF_DATE`. It feeds **only** prepared remarks, then matches simulated vs real `qa[]` at cosine 0.80 (coverage, precision, attribution). Baselines: generic agents with no persona card, and a single 15-question shot. Cached reports: [`data/eval/`](data/eval/ACME/), table in [`notebooks/results.md`](notebooks/results.md).
6. **LLM routing** ([`backend/core/llm.py`](backend/core/llm.py)): OpenAI if a key is set and `FIXTURE_MODE=0`; otherwise a deterministic fixture client plus hashed TF-IDF-ish embeddings. The UI labels this **MOCK MODE**.

Core generation step (persona-grounded, then clustered):

```157:162:backend/core/simulate.py
        batches = await asyncio.gather(
            *[_one_seed(messages, seed, client, budget) for seed in range(seeds)]
        )
        flat = [q for batch in batches for q in batch]
        canonical = await aggregate_questions(flat, seeds, client=client)
```

`messages` is `_persona_prompt(...)` unless the generic baseline is on. One analyst failing does not fail the run.

## Example output

Input (excerpt of ACME sample remarks, loaded via “Use sample remarks”):

> Q3 revenue $548 million. Adjusted operating margin 17.1%. Ohio production cells are qualifying; Hyperscaler three is in backlog.

Mock-mode predicted questions (fixture LLM, ACME Q3 2026 remarks):

| Persona | Bank | Question |
| --- | --- | --- |
| Sarah Chen | Goldman Sachs | The 180 bps of margin compression — how much is Suzhou under-absorption versus mix versus price, and when does Suzhou absorb again? |
| David Okonkwo | Bank of America | If a 301 expansion hits before Ohio is qualified, do you surcharge or eat it? |
| Elena Rossi | Barclays | How much of ARR is actually recurring versus first-year license, and what is net retention? |
| James Whitfield | Citi | Are you over-ordering into inventory to protect Q4? |

Screenshots: [input](docs/screenshots/01-input.png) · [running](docs/screenshots/02-running.png) · [output](docs/screenshots/03-output.png) · [eval](docs/screenshots/04-eval.png).

## Honest limitations

Personas are built from this repo’s bundled ACME transcripts, not from scraping live sell-side coverage; the names and firms are stock characters on a fictional company. Fixture-mode embeddings are lexical hashes, so the checked-in coverage/precision numbers in [`notebooks/results.md`](notebooks/results.md) are **not** an OpenAI-embedding claim — re-run `make eval` with a real key before quoting them. A proper validation protocol is exactly what [`backend/core/evaluate.py`](backend/core/evaluate.py) already implements: freeze personas on pre-cutoff history, hold out post-cutoff calls, feed remarks only, report coverage / precision / attribution against real Q&A plus the two baselines. What is missing is scale (n = 1 ticker, greedy 1–1 matching) and live-embedding numbers in the committed table.

## Relation to my other work

The network-diffusion counterpart of the same brief→society→simulation workflow is [society-simulation-demo](https://github.com/YitianChenJKZ/society-simulation-demo).

## Author

Yitian Chen — Engineering, Trinity College Cambridge — built as a proof-of-work for an a growth engineer intern application.

## Stack and layout

- Frontend: Next.js 14 App Router, TypeScript, Tailwind (no component library)
- Backend: Python FastAPI, Pydantic v2, SQLAlchemy + SQLite (`data/rehearsal.db`)
- LLM: OpenAI, server-side only; mock path needs no key

```
/backend     FastAPI — core/{personas,simulate,evaluate,aggregate,llm}
/frontend    Next.js 14
/data        transcripts, personas, eval JSON
/notebooks   01_eval.ipynb + results.md
/scripts     ingest, personas, seed, eval, capture-screenshots.ts
```

## Deploy (optional)

Frontend is Vercel-ready (`frontend/vercel.json`). Do not put secrets in the frontend. Set `BACKEND_URL` to a public FastAPI origin (Render/Fly via `Dockerfile` + `render.yaml`, with `FIXTURE_MODE=1` if you want a zero-key demo).

```bash
cd frontend
npx vercel          # preview
npx vercel --prod   # production
```
