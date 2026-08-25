# Architecture decisions

One line each: what, why, alternative rejected. Review-gate logs at the bottom of each phase.

## Phase 0

- **Keep FastAPI, replace Next.js with Vite+React.** Reuse the simulation API and SSE; the public UI needs a canvas network (society-simulation-demo pattern) that App Router was not built around. Rejected: incrementally bolting D3 onto Next.js — OG tags can be static HTML on Vite.
- **Cutoff = 2026-02-16.** Stated knowledge cutoff on OpenAI’s GPT-5.6 Sol and Luna model cards. Rejected: 2026-07-09 fallback — that is only for when the cutoff is unclear.
- **Live API default (`FIXTURE_MODE=0`) with fail-fast if no key.** Product is real generation for a trusted share link. Rejected: silent fixture fallback when the key is missing (that produced a half-experience).
- **Invite codes / daily caps / monthly budget UI removed.** Spec: no user-facing friction. Server still caps personas (16), output tokens, concurrency, and caches identical documents. Rejected: keeping DEMO-2026 as a “soft” gate.
- **Embeddings = `text-embedding-3-large` via `EMBEDDING_MODEL`.** Spec. Rejected: keeping hardcoded `text-embedding-3-small`.
- **SQLite + numpy vectors, not a hosted vector DB.** Demo must clone-and-run. Rejected: Chroma/Pinecone.

## Phase 1

- **Motley Fool as primary public source after IR robots.txt timed out.** fool.com `User-agent: *` does not disallow `/earnings/call-transcripts/`. Rejected: Seeking Alpha (paywalled, spec-forbidden).
- **Where Fool 404’d on guessed publish dates, use other free full transcripts (FactSet/CallStreet via statwonk, Alphastreet, GoodMoat).** Same public Q&A, recorded `source_url`. Rejected: leaving holes in the 8-quarter floor.
- **Hybrid extract: operator-handoff regex first, `EXTRACTION_MODEL` (Luna) to structured JSON, drop malformed loudly.** Regex is deterministic on Fool/Alphastreet handoffs; LLM handles Tesla IR + say.com. Rejected: LLM-only on full 40k-token pages (cost + invention risk).
- **Tesla say.com / retail questions stored on the holdout transcript for eval topics, excluded from first-class personas.** No named analyst to ground. Rejected: inventing a “Retail” persona.
- **Personas per company, ≥2 questions, else firm archetype.** Spec said ≥4; Tesla named Q&A is too sparse at 4. IDs are `{ticker}-{firm-slug}-{lastname}`. NVIDIA is 11 named after dropping speaker-label-only turns; Tesla is 9 named + 1 Bernstein desk.
- **ACME fictional corpus retired from `data/`.** Tests use tmp fixtures. Rejected: shipping both ACME and NVDA — public demo must be recognisable names.

## Phase 1 review gate (QA + Code Reviewer)

Hunted problems before passing:

1. **Tesla named Q&A is sparse versus NVIDIA.** Operator handoffs on Tesla IR often first-name-only; say.com retail is excluded. First-class (≥4 questions) is 4 Tesla analysts. Shipped ≥2-question named personas plus one Bernstein desk so the orbit is real people, not invented stock characters. NVIDIA is 11 named after speaker-label drops. Documented in eval limitations.
2. **GoodMoat glued speakers (`Pierre FerraguAnalyst`) and Investing.com `Name, Analyst, Firm:` produced 0 turns.** Added glued-speaker and comma-speaker parsers; Tesla Q2'24 and Q1'26 holdout now extract.
3. **`Vivek Arya with Bank` / `America Securities` firm truncation.** Split trailing firm from names; alias Merrill/America Securities → Bank of America. Group personas by canonical name so C.J. Muse Evercore→Cantor does not fork.
4. **`BOGUS_NAMES` was deleted while still referenced** (Name aliases replace). Restored; filters `the line`.
5. **Q4 FY2023 Muse labelled Evercore** — correct historically; persona uses latest firm (Cantor).

**Pass.** 8 NVDA + 8 TSLA corpus quarters; 2 holdout each; 97 corpus questions; 19 holdout questions. Regex extract is the working path; Luna JSON extract not required on these formats. Speaker-label-only turns (`Name -- Firm -- Analyst`) are dropped, not stored as questions.

## Phase 2

- **Retrieve only that persona's `question_ids`, not a shared corpus search.** Grounding is "what this person asked," not "similar questions anyone asked." Rejected: global top-k over all analysts (that collapses voices).
- **Identical-document cache keyed on ticker + remarks + model + persona set.** Repeat sample taps are free after the first live run. Rejected: user-facing rate limits.
- **Deterministic PDF/TXT/MD extract; topic chunks by paragraph merge.** No LLM ingest at request time. Rejected: Luna segmentation on every upload (cost + latency).
- **Output token cap per persona via `max_completion_tokens`.** Invisible cost guard. Rejected: monthly budget UI.

## Phase 2 review gate (QA + Code Reviewer)

1. **`aggregate.py` still imported `CanonicalQuestion` after the schema rewrite** — dead clustering path. Deleted; generation is now one structured JSON call per persona (1–3 questions, sentiment, 3 adjectives).
2. **Invite tables/routes would 500 on startup** (`SEED_INVITE_CODES` removed from config). Rewrote `db.py` / `routes.py` with no invite wall.
3. **Retrieval used `ticker-slug` while archetype cards mix several analysts' IDs.** Switched retrieve to `persona.question_ids`.
4. **Startup did not fail-fast without a key.** `require_live_or_fixture()` now runs in FastAPI startup.

**Pass.** Fixture tests cover health, ungated run, upload, leakage 400, SSE e2e.

## Phase 3

- **Headline call is NVDA Q1 FY2027 (2026-05-20), not “Q2’26”.** NVIDIA fiscal Q2’26 is August 2025 (corpus). Rejected: copying the spec’s “Q2 2026 season” label onto the wrong fiscal quarter.
- **Ablation is grounded vs ungrounded retrieval, not generic/single-shot.** Spec. Rejected: keeping the v1 three-way table.
- **Published fixture table is 0% at cosine 0.55.** Lexical TF-IDF rarely reaches that threshold; that is the guard working. Live OpenAI embeddings are required for a hiring-packet number.

## Phase 3 review gate (QA + Code Reviewer)

1. Spec’s “NVDA Q2’26” would have labelled a corpus quarter as holdout. Fixed the headline to Q1 FY2027 / 2026-05-20.
2. Tesla Q2 2026 holdout only extracted 1 named sell-side turn (Investing/Fool mix). Eval n_real=1 is honest, not padded.
3. Fixture predicted questions leak speaker labels from example history (“Matt Ramsay -- Cowen”). Live prompt must not copy those; fixture path is labelled in the table.

**Pass with caveat:** live eval not run (local `.env` has empty `OPENAI_API_KEY`). Manual action: re-run `FIXTURE_MODE=0 python scripts/run_eval.py`.

## Phase 4

- **Design research written before Vite code** in `docs/design-notes.md` (Linear live + Stripe/Vercel/FT/Pudding techniques). Rejected: jumping to a component library.
- **Vite + React + D3 canvas, port 3000, proxy to FastAPI.** Rejected: keeping Next.js App Router.
- **Share URL is `/share/{run_id}` HTML with OG tags**, plus a client-drawn 1200×630 PNG. Rejected: invite-gated OG images.

## Phase 4 review gate

1. Next.js leftover routes would have 404’d the Vite app — removed `app/`, `middleware.ts`, invite pages.
2. Share HTML initially dropped `origin` and the GET `/api/runs/{id}` decorator. Restored both.
3. Mobile sheet must be a bottom sheet at 390px, not a desktop card. CSS breakpoint 720px.

## Phase 5

Playwright capture: desktop 1440×900 and mobile 390×844 into `docs/screenshots/`. Max 4 visual QA loops after looking at those files.

## Phase 5 review gate (QA + Design Engineer)

Loop 1 (fixed earlier): canvas-only hits missed nodes (name rail); native SSE `error` collided with EventSource (renamed `run_failed`); share bar sat under the sheet (z-index 6).

Loop 2 — hunted problems in the recaptured PNGs:

1. **Native “Choose File” control leaked on the landing.** The `.drop input` selector was dropped from CSS, so the visually-hidden rule became an orphan block. Restored the selector (clip + opacity).
2. **Fixture questions pasted speaker labels** (`Matt Ramsay -- Cowen and Company -- Analyst`) because templates interpolated retrieved history. Fixture now uses coverage-focus + remarks keywords only; generation also scrubs `-- Analyst` chrome; extract drops label-only turns.
3. **Mobile legend sat on the name rail** (`bottom: 16px` vs `bottom: 8px`). Legend lifted to `48px`. Footer grid row was a fixed 36px so wrapped eval text clipped — now `auto`.
4. **NVIDIA first-class count 12 → 11** after dropping label-only turns (Jefferies/Curtis fell below min questions). Honest; not padded.

**Pass.** Smoke opens two persona sheets; capture writes `08-share-card.png`. Would not re-run a third loop: remaining fixture questions are generic templates (expected without a live key).

## Phase 6

README matches reality (fixture 0% headline, cutoff 2026-02-16, no invite, Vite). `.env.example` lists the v2 model env vars. Logical commits at the phase boundaries in this file.

## Phase 7 — Analyst terrain map

- **Trait axes from per-question LLM classification, not embeddings.** Focus (mechanical=0 / strategic=10 per question, averaged) and Edge (0–10 adversarialness rubric) are classified per corpus question by `EXTRACTION_MODEL` at temperature 0, cached append-only in `data/traits/question_scores.jsonl` keyed by question id — re-runs on an unchanged corpus make zero LLM calls. Rejected: deriving axes from embedding PCA (uninterpretable, unstable under re-index).
- **Population z-score normalization, clamp ±2.5σ → 0–10.** Raw trait means cluster (most sell-side questions are mid-edge), which flattens the map; z-scoring across all mapped analysts (both tickers pooled, 11 analysts) spreads them. σ=0 or n<2 degrades to 5.0. Raw means are persisted next to normalized values for transparency. Threshold: ≥4 scored questions for a terrain position (personas keep working without one — they are excluded from the map, not guessed).
- **Aggregation is per persona card (its `question_ids`), not per corpus `analyst_id`** — persona building already merges an analyst's questions across firm moves (C.J. Muse: Evercore→Cantor), and the map must match the roster.
- **Gaussian-IDW field, σ = 1.6 trait units on a 96×96 grid, neutral pull w0 = 0.06.** σ chosen so 4–8 analysts per ticker read as rolling terrain rather than isolated spikes (σ≈1.0) or one blurred mound (σ≈2.5); w0 decays empty regions to sea level (stance 5) so sparse corners read as flat, not extrapolated. Null-sentiment analysts contribute zero weight — the terrain literally rises as personas stream in, which is the loading state (600ms ease-out per update; `prefers-reduced-motion` jumps).
- **Isometric-locked OrbitControls** (polar 0.6–1.25 rad, azimuth ±0.7 rad, no pan, dolly 9–12 world units scaled by an aspect-fit factor): free-flight cameras end up under the mesh or staring at an edge, and a locked oblique keeps both axis labels legible. Ground labels are canvas textures lying on the plane; the Z label is shorter and biased toward the far side because its near end projects wide under perspective (found via screenshot loop).
- **Render-on-demand**: RAF only during deformation/interaction/hover, paused when the tab is hidden; DPR clamped at 2; one directional + one ambient light, no shadows, no postprocessing. three.js isolated in its own lazy chunk (128 kB gz); the terrain feature chunk is 8.3 kB gz.
- **2-D d3-contour "map view" as fallback and accessibility path**, auto-selected permanently on WebGL failure. Same field, same palette, DOM-adjacent labels.
- **Cache key now fingerprints persona content** (slug + sha256 of the card JSON, key v4): trait recomputes and card rebuilds must invalidate cached runs — a stale cache was replaying pre-terrain rosters in e2e. The Playwright backend also deletes its isolated run cache on startup.
- **Screenshot loop (3 iterations).** 1: stale e2e cache replayed a pre-terrain roster (empty board) — fixed by cache fingerprinting + startup purge; Z axis label rendered mirrored (rotation.y −π/2 → +π/2, book-spine reading). 2: legend collided with the name rail (specificity, `.legend` declared later); Z label near end clipped by the frustum. 3: label shortened/offset, text-shadow on legend over terrain; stranger-rubric check on the axis labels passed at 390px.
- **Adversarial review pass (4 lenses, per-finding verification) before landing.** Confirmed and fixed: 3-D z-axis label semantically inverted (ends swapped vs marker data — the 2-D map was right); trait aggregation keyed by bare slug (cross-ticker collision) → keyed by (ticker, slug); score cache rows now carry model provenance so `--allow-fixture` runs can't satisfy live runs; corrupt cache lines self-heal; `--dry-run` no longer spends LLM calls; persona rebuilds carry terrain forward when question sets are unchanged; cached-run SSE replay was unreachable (streams short-circuited on completed status) and `_LIVE` queues leaked; the ?run= restore path could overwrite a stored share card with a terrain-less one; snapshot now renders the settled field, unregisters on unmount, disposes label textures, and force-loses the GL context; a failed three.js chunk load now lands in the 2-D fallback instead of a blank screen.
