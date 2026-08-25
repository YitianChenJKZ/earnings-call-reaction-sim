"""Runs (SSE), sample, eval, catalog. No invite/quota UI."""

from __future__ import annotations

import asyncio
import hashlib
import html
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from sse_starlette.sse import EventSourceResponse

import config
from core import cache, storage
from core.document import extract_document
from core.evaluate import LeakageError, assert_no_leakage, evaluate_transcript, headline_sentence
from core.llm import LLMClient, QuotaExceeded, RunBudget, get_llm
from core.personas import select_personas
from core.schemas import PersonaCard, RunCreate
from core.simulate import estimated_cost_usd, simulate
from db import Run, SessionLocal

router = APIRouter()
_LIVE: dict[str, asyncio.Queue] = {}
_TASKS: set[asyncio.Task] = set()


@router.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "live": bool(config.OPENAI_API_KEY) and not config.FIXTURE_MODE,
        "generation_model": config.GENERATION_MODEL,
        "model_cutoff": config.MODEL_CUTOFF_DATE.isoformat(),
    }


@router.get("/api/meta")
def meta() -> dict[str, Any]:
    headline = "Eval has not been run yet."
    eval_dir = config.DATA_DIR / "eval"
    reports = []
    if eval_dir.exists():
        from core.schemas import EvalReport

        for path in sorted(eval_dir.glob("*/*.json")):
            try:
                reports.append(EvalReport.model_validate_json(path.read_text(encoding="utf-8")))
            except Exception:
                continue
        if reports:
            headline = headline_sentence(reports)
    return {
        "headline": headline,
        "disclaimer": "AI-simulated questions — not statements made by the real individuals.",
        "model_cutoff": config.MODEL_CUTOFF_DATE.isoformat(),
        "max_personas": config.MAX_PERSONAS_PER_RUN,
    }


@router.get("/api/tickers")
def tickers() -> dict[str, Any]:
    out = []
    seen = set(storage.list_tickers())
    if config.PERSONAS_DIR.exists():
        seen |= {p.name for p in config.PERSONAS_DIR.iterdir() if p.is_dir()}
    for t in sorted(seen):
        personas = storage.load_personas(t)
        if not personas:
            continue
        dates = [d.isoformat() for d in storage.list_transcript_dates(t)]
        holdouts = [h.call_date.isoformat() for h in storage.load_holdouts(t)]
        out.append(
            {
                "ticker": t,
                "n_personas": len(personas),
                "n_transcripts": len(dates),
                "dates": dates,
                "holdouts": holdouts,
            }
        )
    return {"tickers": out, "model_cutoff": config.MODEL_CUTOFF_DATE.isoformat()}


@router.get("/api/sample")
def sample(ticker: str | None = None) -> dict[str, Any]:
    t = storage.sample_transcript(ticker)
    return {
        "ticker": t.ticker,
        "call_date": t.call_date.isoformat() if hasattr(t.call_date, "isoformat") else str(t.call_date),
        "quarter": t.quarter,
        "prepared_remarks": t.prepared_remarks,
    }


@router.get("/api/personas/{ticker}")
def personas(ticker: str) -> dict[str, Any]:
    cards = select_personas(ticker)
    return {"ticker": ticker.upper(), "personas": [c.model_dump(mode="json") for c in cards]}


def _run_to_result(row: Run) -> dict[str, Any]:
    try:
        payload = json.loads(row.result_json or "{}")
    except json.JSONDecodeError:
        payload = {}
    payload.update(
        {
            "run_id": row.id,
            "ticker": row.ticker,
            "status": row.status,
            "tokens_used": row.tokens_used,
            "prompt_tokens": row.prompt_tokens,
            "completion_tokens": row.completion_tokens,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "error": row.error,
        }
    )
    return payload


def _temperature(analysts: list[dict[str, Any]]) -> float | None:
    vals = [a.get("sentiment") for a in analysts if a.get("sentiment") is not None]
    if not vals:
        return None
    return round(sum(float(v) for v in vals) / len(vals), 2)


@router.post("/api/runs")
async def create_run(body: RunCreate) -> dict[str, Any]:
    personas = select_personas(body.ticker)
    if not personas:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "no_personas",
                "error": "No personas for ticker",
                "detail": f"{body.ticker} has no persona cards. Build them first.",
            },
        )
    client = get_llm()
    key = cache.document_key(
        body.ticker,
        body.prepared_remarks,
        grounded=body.grounded,
        model=config.GENERATION_MODEL,
        # slug + content hash: a persona rebuild (cards, terrain) misses the old cache
        persona_slugs=[
            f"{p.slug}:{hashlib.sha256(p.model_dump_json().encode()).hexdigest()[:12]}"
            for p in personas
        ],
        fixture=client.fixture_mode,
    )
    cached = cache.get(key)
    run_id = str(uuid.uuid4())
    if cached:
        cached = dict(cached)
        cached["run_id"] = run_id
        cached["cached"] = True
        cached["status"] = "completed"
        cached["fixture"] = cached.get("fixture", client.fixture_mode)
        with SessionLocal() as session:
            session.add(
                Run(
                    id=run_id,
                    ticker=body.ticker,
                    status="completed",
                    prepared_remarks=body.prepared_remarks,
                    result_json=json.dumps(cached),
                    completed_at=datetime.now(timezone.utc),
                )
            )
            session.commit()
        queue: asyncio.Queue = asyncio.Queue()
        _LIVE[run_id] = queue
        task = asyncio.create_task(_replay_cached(run_id, cached))
        _TASKS.add(task)
        task.add_done_callback(_TASKS.discard)
        return {"run_id": run_id, "status": "queued", "n_analysts": len(personas), "cached": True}

    with SessionLocal() as session:
        session.add(
            Run(
                id=run_id,
                ticker=body.ticker,
                status="queued",
                prepared_remarks=body.prepared_remarks,
                result_json=json.dumps(
                    {
                        "run_id": run_id,
                        "ticker": body.ticker,
                        "status": "queued",
                        "analysts": [
                            {"slug": p.slug, "persona": p.model_dump(mode="json"), "questions": []}
                            for p in personas
                        ],
                    }
                ),
            )
        )
        session.commit()
    queue = asyncio.Queue()
    _LIVE[run_id] = queue
    task = asyncio.create_task(
        _execute_run(
            run_id, body.ticker, body.prepared_remarks, personas, body.grounded, key, client
        )
    )
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    return {"run_id": run_id, "status": "queued", "n_analysts": len(personas), "cached": False}


@router.post("/api/runs/upload")
async def upload_run(
    ticker: str = Form(...),
    grounded: bool = Form(True),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    data = await file.read()
    try:
        text = extract_document(file.filename or "upload.txt", data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await create_run(RunCreate(ticker=ticker, prepared_remarks=text, grounded=grounded))


async def _publish(run_id: str, event: str, data: dict[str, Any]) -> None:
    q = _LIVE.get(run_id)
    if q is not None:
        await q.put({"event": event, "data": json.dumps(data)})


def _expire_live(run_id: str, delay: float = 900.0) -> None:
    """Reap a queue no stream ever consumed (client never connected)."""

    async def _reap() -> None:
        await asyncio.sleep(delay)
        _LIVE.pop(run_id, None)

    task = asyncio.create_task(_reap())
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)


async def _replay_cached(run_id: str, payload: dict[str, Any]) -> None:
    analysts = payload.get("analysts") or []
    await _publish(run_id, "roster", {"analysts": [a.get("persona") for a in analysts], "run_id": run_id, "cached": True})
    for a in analysts:
        await asyncio.sleep(0.08)
        await _publish(
            run_id,
            "analyst_done",
            {
                "analyst_slug": a.get("slug"),
                "questions": a.get("questions") or [],
                "sentiment": a.get("sentiment"),
                "adjectives": a.get("adjectives") or [],
                "retrieved_ids": a.get("retrieved_ids") or [],
                "error": a.get("error"),
            },
        )
        await _publish(run_id, "temperature", {"value": _temperature(analysts)})
    await _publish(run_id, "done", payload)
    q = _LIVE.get(run_id)
    if q is not None:
        await q.put(None)
    _expire_live(run_id)


async def _execute_run(
    run_id: str,
    ticker: str,
    remarks: str,
    personas: list[PersonaCard],
    grounded: bool,
    cache_key: str,
    client: LLMClient,
) -> None:
    budget = RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING)
    analysts_payload: list[dict[str, Any]] = [
        {
            "slug": p.slug,
            "persona": p.model_dump(mode="json"),
            "questions": [],
            "sentiment": None,
            "adjectives": [],
            "error": None,
        }
        for p in personas
    ]

    def persist(status: str, error: str | None = None) -> dict[str, Any]:
        payload = {
            "run_id": run_id,
            "ticker": ticker,
            "status": status,
            "analysts": analysts_payload,
            "temperature": _temperature(analysts_payload),
            "tokens_used": budget.usage.total_tokens,
            "prompt_tokens": budget.usage.prompt_tokens,
            "completion_tokens": budget.usage.completion_tokens,
            "estimated_cost_usd": (
                0.0
                if client.fixture_mode
                else estimated_cost_usd(
                    config.GENERATION_MODEL,
                    budget.usage.prompt_tokens,
                    budget.usage.completion_tokens,
                )
            ),
            "cached": False,
            "fixture": client.fixture_mode,
            "fixture_mode": client.fixture_mode,
            "error": error,
        }
        with SessionLocal() as session:
            row = session.get(Run, run_id)
            if row is None:
                return payload
            row.status = status
            row.tokens_used = budget.usage.total_tokens
            row.prompt_tokens = budget.usage.prompt_tokens
            row.completion_tokens = budget.usage.completion_tokens
            row.error = error
            row.result_json = json.dumps(payload)
            if status in {"completed", "partial", "failed"}:
                row.completed_at = datetime.now(timezone.utc)
            session.commit()
        return payload

    persist("running")
    await _publish(
        run_id,
        "roster",
        {"analysts": [p.model_dump(mode="json") for p in personas], "run_id": run_id},
    )

    async def on_progress(msg: dict[str, Any]) -> None:
        event = msg.get("event") or "message"
        slug = msg.get("analyst_slug")
        if slug:
            for row in analysts_payload:
                if row["slug"] == slug:
                    row["questions"] = msg.get("questions") or []
                    row["sentiment"] = msg.get("sentiment")
                    row["adjectives"] = msg.get("adjectives") or []
                    row["retrieved_ids"] = msg.get("retrieved_ids") or []
                    row["error"] = msg.get("error")
                    break
            persist("running")
            await _publish(run_id, "temperature", {"value": _temperature(analysts_payload)})
        await _publish(run_id, event, msg)

    error: str | None = None
    status = "completed"
    try:
        results = await simulate(
            remarks,
            personas,
            ticker=ticker,
            grounded=grounded,
            client=client,
            budget=budget,
            on_progress=on_progress,
        )
        analysts_payload = [
            {
                "slug": r.slug,
                "persona": r.persona.model_dump(mode="json"),
                "questions": r.questions,
                "sentiment": r.sentiment,
                "adjectives": r.adjectives,
                "retrieved_ids": r.retrieved_ids,
                "error": r.error,
                "tokens_used": r.tokens_used,
            }
            for r in results
        ]
        if any(r.error for r in results):
            status = "partial"
    except QuotaExceeded as exc:
        status = "partial"
        error = str(exc)
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        error = str(exc)
    payload = persist(status, error)
    if status in {"completed", "partial"}:
        cache.put(cache_key, payload)
    print(
        f"[run {run_id[:8]}] {status} {ticker} tokens={budget.usage.total_tokens} "
        f"est=${payload.get('estimated_cost_usd') or 0:.4f} grounded={grounded}",
        flush=True,
    )
    await _publish(run_id, "done" if status != "failed" else "run_failed", payload)
    q = _LIVE.get(run_id)
    if q is not None:
        await q.put(None)
    _expire_live(run_id)


_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_MAX_CARD_BYTES = 1_500_000


def _card_path(run_id: str) -> Path:
    config.SHARE_CARDS_DIR.mkdir(parents=True, exist_ok=True)
    return config.SHARE_CARDS_DIR / f"{run_id}.png"


def _og_image_url(origin: str, run_id: str) -> str:
    if _card_path(run_id).exists():
        return f"{origin}/share/{run_id}/og.png"
    return f"{origin}/og.png"


@router.post("/api/runs/{run_id}/card")
async def upload_share_card(run_id: str, file: UploadFile = File(...)) -> dict[str, str]:
    with SessionLocal() as session:
        if session.get(Run, run_id) is None:
            raise HTTPException(status_code=404, detail="Run not found")
    blob = await file.read()
    if len(blob) > _MAX_CARD_BYTES or not blob.startswith(_PNG_MAGIC):
        raise HTTPException(status_code=400, detail="PNG card required")
    _card_path(run_id).write_bytes(blob)
    return {"ok": "uploaded"}


@router.get("/share/{run_id}/og.png")
def share_og_png(run_id: str) -> FileResponse:
    path = _card_path(run_id)
    if not path.exists():
        fallback = config.REPO_ROOT / "frontend" / "public" / "og.png"
        if fallback.exists():
            return FileResponse(fallback, media_type="image/png")
        raise HTTPException(status_code=404, detail="No share card")
    return FileResponse(path, media_type="image/png")


@router.get("/share/{run_id}", response_class=HTMLResponse)
def share_page(run_id: str, request: Request) -> str:
    with SessionLocal() as session:
        row = session.get(Run, run_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Run not found")
        payload = _run_to_result(row)
    ticker = html.escape(str(payload.get("ticker") or "NVDA"))
    temp = payload.get("temperature")
    temp_s = f"{temp:.1f}" if isinstance(temp, (int, float)) else "—"
    qs: list[str] = []
    for a in payload.get("analysts") or []:
        for q in a.get("questions") or []:
            qs.append(str(q))
    spicy = html.escape(" / ".join(qs[:3])[:180] or "Simulated sell-side Q&A")
    origin = str(request.base_url).rstrip("/")
    desc = html.escape(f"Call temperature {temp_s}/10. {spicy}")
    image = _og_image_url(origin, run_id)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>{ticker} call temperature {temp_s} · simulated analyst Q&A</title>
<meta name="description" content="{desc}"/>
<meta property="og:title" content="{ticker} · call temperature {temp_s}/10"/>
<meta property="og:description" content="{desc}"/>
<meta property="og:type" content="website"/>
<meta property="og:url" content="{origin}/share/{run_id}"/>
<meta property="og:image" content="{image}"/>
<meta property="og:image:width" content="1200"/>
<meta property="og:image:height" content="630"/>
<meta name="twitter:card" content="summary_large_image"/>
<meta name="twitter:title" content="{ticker} · call temperature {temp_s}/10"/>
<meta name="twitter:description" content="{desc}"/>
<meta name="twitter:image" content="{image}"/>
<meta http-equiv="refresh" content="0;url=/?run={run_id}"/>
</head>
<body>
<p>Opening simulation… <a href="/?run={run_id}">continue</a></p>
<p>AI-simulated questions — not statements made by the real individuals.</p>
</body>
</html>"""


@router.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    with SessionLocal() as session:
        row = session.get(Run, run_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Run not found")
        return _run_to_result(row)


@router.get("/api/runs/{run_id}/stream")
async def stream_run(run_id: str, request: Request) -> EventSourceResponse:
    with SessionLocal() as session:
        row = session.get(Run, run_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Run not found")
        snapshot = _run_to_result(row)
        # a live queue means a replay/execute task is still publishing —
        # consume it (cached runs stage their events so the terrain animates)
        already_done = (
            row.status in {"completed", "partial", "failed"} and run_id not in _LIVE
        )

    async def gen():
        yield {"event": "snapshot", "data": json.dumps(snapshot)}
        if already_done:
            yield {"event": "done", "data": json.dumps(snapshot)}
            return
        q = _LIVE.get(run_id)
        if q is None:
            yield {"event": "done", "data": json.dumps(snapshot)}
            return
        while True:
            if await request.is_disconnected():
                # leave the queue: the producer may still be publishing and a
                # reconnect re-attaches; _expire_live reaps abandoned queues
                break
            try:
                item = await asyncio.wait_for(q.get(), timeout=20.0)
            except asyncio.TimeoutError:
                yield {"event": "ping", "data": "{}"}
                continue
            if item is None:
                _LIVE.pop(run_id, None)
                break
            yield item

    return EventSourceResponse(gen(), ping=15)


@router.get("/api/eval/{ticker}/{call_date}")
async def get_eval(ticker: str, call_date: str, fresh: bool = False) -> dict[str, Any]:
    from datetime import date as date_cls

    try:
        day = date_cls.fromisoformat(call_date)
        assert_no_leakage(day)
    except LeakageError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "eval_leakage", "error": "Eval leakage", "detail": str(exc)},
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="call_date must be YYYY-MM-DD") from exc

    cache_path = config.DATA_DIR / "eval" / ticker.upper() / f"{call_date}.json"
    if not fresh and cache_path.exists():
        return json.loads(cache_path.read_text(encoding="utf-8"))
    try:
        transcript = storage.load_holdout(ticker, call_date)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        report = await evaluate_transcript(
            transcript,
            personas=select_personas(ticker),
        )
    except LeakageError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "eval_leakage", "error": "Eval leakage", "detail": str(exc)},
        ) from exc
    payload = report.model_dump(mode="json")
    payload["real_qa"] = [t.model_dump(mode="json") for t in transcript.qa]
    payload["headline"] = headline_sentence([report])
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
