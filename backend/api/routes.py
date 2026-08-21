"""Access, quotas, runs (SSE), eval, and catalog routes."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request
from sse_starlette.sse import EventSourceResponse
from itsdangerous import BadSignature, URLSafeSerializer
from pydantic import BaseModel, Field
from sqlalchemy import func, select

import config
from core import storage
from core.evaluate import LeakageError, assert_no_leakage, evaluate_transcript
from core.llm import QuotaExceeded, RunBudget, get_llm
from core.schemas import PersonaCard, RunCreate
from core.simulate import simulate
from db import InviteCode, Run, SessionLocal, daily_runs_for_code, monthly_tokens_used

router = APIRouter()
signer = URLSafeSerializer(config.INVITE_SIGNING_SECRET, salt="rehearsal-invite")

# In-process SSE queues and task refs for live runs.
_LIVE: dict[str, asyncio.Queue] = {}
_TASKS: set[asyncio.Task] = set()


class AccessBody(BaseModel):
    code: str = Field(min_length=3, max_length=64)


def _serialize_cookie(code: str) -> str:
    return signer.dumps({"code": code})


def verify_signed_code(token: str) -> str | None:
    try:
        data = signer.loads(token)
    except BadSignature:
        return None
    return str(data.get("code") or "") or None


def _require_invite(code: str | None) -> InviteCode:
    if not code:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "invite_required",
                "error": "Invite required",
                "detail": "Open /access?code=YOUR-CODE to start a run.",
            },
        )
    with SessionLocal() as session:
        row = session.get(InviteCode, code.strip().upper())
        if row is None:
            # allow original casing
            row = session.get(InviteCode, code.strip())
        if row is None:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "invite_invalid",
                    "error": "Unknown invite code",
                    "detail": "That code is not on the list.",
                },
            )
        used = daily_runs_for_code(session, row.code)
        if used >= row.daily_run_cap:
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "daily_cap",
                    "error": "Daily run cap reached",
                    "detail": f"This invite is limited to {row.daily_run_cap} runs/day.",
                },
            )
        month = monthly_tokens_used(session)
        if month >= config.GLOBAL_MONTHLY_TOKEN_BUDGET:
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "monthly_budget",
                    "error": "Monthly token budget exhausted",
                    "detail": (
                        f"Global budget {config.GLOBAL_MONTHLY_TOKEN_BUDGET:,} tokens "
                        "is spent for this month."
                    ),
                },
            )
        return row


@router.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "fixture_mode": config.FIXTURE_MODE,
        "model_sim": config.MODEL_SIM,
        "model_cutoff": config.MODEL_CUTOFF_DATE.isoformat(),
    }


@router.post("/api/access/verify")
def verify_access(body: AccessBody) -> dict[str, Any]:
    code = body.code.strip()
    with SessionLocal() as session:
        row = session.get(InviteCode, code) or session.get(InviteCode, code.upper())
        if row is None:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "invite_invalid",
                    "error": "Unknown invite code",
                    "detail": "That code is not on the list.",
                },
            )
        remaining = max(0, row.daily_run_cap - daily_runs_for_code(session, row.code))
        return {
            "ok": True,
            "token": _serialize_cookie(row.code),
            "email_label": row.email_label,
            "daily_remaining": remaining,
            "code": row.code,
        }


@router.get("/api/tickers")
def tickers() -> dict[str, Any]:
    out = []
    for t in storage.list_tickers():
        personas = storage.load_personas(t)
        if not personas:
            continue
        dates = [d.isoformat() for d in storage.list_transcript_dates(t)]
        out.append(
            {
                "ticker": t,
                "n_personas": len(personas),
                "n_transcripts": len(dates),
                "dates": dates,
            }
        )
    return {
        "tickers": out,
        "model_cutoff": config.MODEL_CUTOFF_DATE.isoformat(),
        "fixture_mode": config.FIXTURE_MODE,
    }


@router.get("/api/sample")
def sample(ticker: str | None = None) -> dict[str, Any]:
    t = storage.sample_transcript(ticker)
    return {
        "ticker": t.ticker,
        "call_date": t.call_date.isoformat(),
        "quarter": t.quarter,
        "prepared_remarks": t.prepared_remarks,
    }


@router.get("/api/personas/{ticker}")
def personas(ticker: str) -> dict[str, Any]:
    cards = storage.load_personas(ticker)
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
            "fixture_mode": config.FIXTURE_MODE,
        }
    )
    return payload


@router.post("/api/runs")
async def create_run(
    body: RunCreate,
    x_invite_code: str | None = Header(default=None, alias="X-Invite-Code"),
    x_invite_token: str | None = Header(default=None, alias="X-Invite-Token"),
) -> dict[str, Any]:
    code = body.invite_code or x_invite_code
    if not code and x_invite_token:
        code = verify_signed_code(x_invite_token)
    invite = _require_invite(code)
    personas = storage.load_personas(body.ticker)
    if not personas:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "no_personas",
                "error": "No personas for ticker",
                "detail": f"{body.ticker} has no persona cards. Build them first.",
            },
        )
    run_id = str(uuid.uuid4())
    with SessionLocal() as session:
        session.add(
            Run(
                id=run_id,
                ticker=body.ticker,
                status="queued",
                invite_code=invite.code,
                prepared_remarks=body.prepared_remarks,
                result_json=json.dumps(
                    {
                        "run_id": run_id,
                        "ticker": body.ticker,
                        "status": "queued",
                        "analysts": [
                            {
                                "slug": p.slug,
                                "persona": p.model_dump(mode="json"),
                                "questions": [],
                            }
                            for p in personas
                        ],
                    }
                ),
            )
        )
        session.commit()
    queue: asyncio.Queue = asyncio.Queue()
    _LIVE[run_id] = queue
    task = asyncio.create_task(
        _execute_run(run_id, body.ticker, body.prepared_remarks, body.seeds, personas)
    )
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    return {"run_id": run_id, "status": "queued", "n_analysts": len(personas)}


async def _publish(run_id: str, event: str, data: dict[str, Any]) -> None:
    q = _LIVE.get(run_id)
    if q is not None:
        await q.put({"event": event, "data": json.dumps(data)})


async def _execute_run(
    run_id: str,
    ticker: str,
    remarks: str,
    seeds: int,
    personas: list[PersonaCard],
) -> None:
    client = get_llm()
    budget = RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING)
    analysts_payload: list[dict[str, Any]] = [
        {"slug": p.slug, "persona": p.model_dump(mode="json"), "questions": [], "error": None}
        for p in personas
    ]

    def persist(status: str, error: str | None = None) -> None:
        with SessionLocal() as session:
            row = session.get(Run, run_id)
            if row is None:
                return
            row.status = status
            row.tokens_used = budget.usage.total_tokens
            row.prompt_tokens = budget.usage.prompt_tokens
            row.completion_tokens = budget.usage.completion_tokens
            row.error = error
            row.result_json = json.dumps(
                {
                    "run_id": run_id,
                    "ticker": ticker,
                    "status": status,
                    "analysts": analysts_payload,
                    "tokens_used": budget.usage.total_tokens,
                    "fixture_mode": client.fixture_mode,
                    "error": error,
                }
            )
            if status in {"completed", "partial", "failed"}:
                row.completed_at = datetime.now(timezone.utc)
            session.commit()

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
                    row["error"] = msg.get("error")
                    break
            persist("running")
        await _publish(run_id, event, msg)

    error: str | None = None
    status = "completed"
    try:
        results = await simulate(
            remarks,
            personas,
            seeds=seeds,
            client=client,
            budget=budget,
            on_progress=on_progress,
        )
        analysts_payload = [
            {
                "slug": r.slug,
                "persona": r.persona.model_dump(mode="json"),
                "questions": [q.model_dump(mode="json") for q in r.questions],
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
    persist(status, error)
    await _publish(
        run_id,
        "done" if status != "failed" else "error",
        {
            "run_id": run_id,
            "status": status,
            "tokens_used": budget.usage.total_tokens,
            "error": error,
            "analysts": analysts_payload,
        },
    )
    q = _LIVE.get(run_id)
    if q is not None:
        await q.put(None)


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
        already_done = row.status in {"completed", "partial", "failed"}

    async def gen():
        # Always emit current snapshot first so a late subscriber still renders.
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
                break
            try:
                item = await asyncio.wait_for(q.get(), timeout=20.0)
            except asyncio.TimeoutError:
                yield {"event": "ping", "data": "{}"}
                continue
            if item is None:
                break
            yield item

    return EventSourceResponse(gen(), ping=15)


@router.get("/api/eval/{ticker}/{call_date}")
async def get_eval(
    ticker: str, call_date: str, baselines: bool = True, fresh: bool = False
) -> dict[str, Any]:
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
        transcript = storage.load_transcript(ticker, call_date)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    try:
        report = await evaluate_transcript(
            transcript,
            personas=storage.load_personas(ticker),
            include_baselines=baselines,
        )
    except LeakageError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "eval_leakage", "error": "Eval leakage", "detail": str(exc)},
        ) from exc
    payload = report.model_dump(mode="json")
    payload["real_qa"] = [t.model_dump(mode="json") for t in transcript.qa]
    payload["prepared_remarks"] = transcript.prepared_remarks
    payload["personas"] = [p.model_dump(mode="json") for p in storage.load_personas(ticker)]
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


@router.get("/api/stats/spend")
def spend() -> dict[str, Any]:
    with SessionLocal() as session:
        total = session.scalar(select(func.coalesce(func.sum(Run.tokens_used), 0)))
        month = monthly_tokens_used(session)
        n = session.scalar(select(func.count(Run.id)))
    return {
        "tokens_all_time": int(total or 0),
        "tokens_this_month": int(month or 0),
        "monthly_budget": config.GLOBAL_MONTHLY_TOKEN_BUDGET,
        "n_runs": int(n or 0),
        "sql": "SELECT SUM(tokens_used) FROM runs;",
    }
