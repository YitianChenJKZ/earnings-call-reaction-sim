from datetime import datetime, timezone

import db as dbmod
from db import InviteCode, Run
import config


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert "model_cutoff" in r.json()


def test_invite_verify_and_reject(client):
    ok = client.post("/api/access/verify", json={"code": "DEMO-2026"})
    assert ok.status_code == 200
    assert ok.json()["ok"] is True
    assert ok.json()["token"]
    bad = client.post("/api/access/verify", json={"code": "NOPE"})
    assert bad.status_code == 403


def test_create_run_requires_invite(client):
    r = client.post("/api/runs", json={"ticker": "ACME", "prepared_remarks": "hello world"})
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "invite_required"


def test_daily_cap_returns_designed_error(client):
    with dbmod.SessionLocal() as session:
        invite = session.get(InviteCode, "DEMO-2026")
        invite.daily_run_cap = 1
        session.add(
            Run(
                id="already",
                ticker="ACME",
                status="completed",
                invite_code="DEMO-2026",
                tokens_used=10,
                created_at=datetime.now(timezone.utc),
            )
        )
        session.commit()
    r = client.post(
        "/api/runs",
        json={"ticker": "ACME", "prepared_remarks": "hello world this is remarks"},
        headers={"X-Invite-Code": "DEMO-2026"},
    )
    assert r.status_code == 429
    assert r.json()["detail"]["code"] == "daily_cap"


def test_monthly_budget_returns_designed_error(client, monkeypatch):
    monkeypatch.setattr(config, "GLOBAL_MONTHLY_TOKEN_BUDGET", 100)
    with dbmod.SessionLocal() as session:
        session.add(
            Run(
                id="fat",
                ticker="ACME",
                status="completed",
                invite_code="FOUNDERS",
                tokens_used=500,
                created_at=datetime.now(timezone.utc),
            )
        )
        session.commit()
        assert dbmod.monthly_tokens_used(session) >= 500
    r = client.post(
        "/api/runs",
        json={"ticker": "ACME", "prepared_remarks": "hello world this is remarks"},
        headers={"X-Invite-Code": "FOUNDERS"},
    )
    assert r.status_code == 429
    assert r.json()["detail"]["code"] == "monthly_budget"


def test_spend_query(client):
    r = client.get("/api/stats/spend")
    assert r.status_code == 200
    assert r.json()["sql"] == "SELECT SUM(tokens_used) FROM runs;"
    assert "tokens_all_time" in r.json()


def test_eval_leakage_http(client, tmp_path, monkeypatch):
    from datetime import date

    from core.schemas import Transcript
    from core.storage import save_transcript
    import config as cfg

    monkeypatch.setattr(cfg, "TRANSCRIPTS_DIR", tmp_path / "t")
    monkeypatch.setattr(cfg, "PERSONAS_DIR", tmp_path / "p")
    monkeypatch.setattr(cfg, "MODEL_CUTOFF_DATE", date(2023, 10, 1))
    save_transcript(
        Transcript(
            ticker="ACME",
            call_date=date(2020, 1, 15),
            quarter="Q4 2019",
            prepared_remarks="Old call.",
        )
    )
    r = client.get("/api/eval/ACME/2020-01-15")
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "eval_leakage"


def test_eval_refuses_acme_q4_2025_under_terra_cutoff(client):
    r = client.get("/api/eval/ACME/2026-01-28")
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "eval_leakage"
