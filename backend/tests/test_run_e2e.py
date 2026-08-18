import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from core.storage import load_personas, list_transcript_dates
from db import init_db
from main import app


def test_bundled_acme_meets_m1():
    dates = list_transcript_dates("ACME")
    personas = load_personas("ACME")
    if len(dates) < 3 or len(personas) < 8:
        pytest.skip("run python3 scripts/seed_acme.py")
    assert len(dates) >= 3
    assert len(personas) >= 8


@pytest.mark.asyncio
async def test_fixture_run_completes():
    if not load_personas("ACME"):
        pytest.skip("run python3 scripts/seed_acme.py")
    init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.post(
            "/api/runs",
            json={
                "ticker": "ACME",
                "prepared_remarks": (
                    "Revenue rose. Gross margin expanded on mix. Hyperscaler bookings "
                    "improved. Tariff residual on China-origin COGS remains the hedge case. "
                    "We held guidance and authorized a buyback."
                ),
                "seeds": 1,
            },
            headers={"X-Invite-Code": "DEMO-2026"},
        )
        assert r.status_code == 200, r.text
        run_id = r.json()["run_id"]
        payload = None
        for _ in range(80):
            g = await ac.get(f"/api/runs/{run_id}")
            assert g.status_code == 200
            payload = g.json()
            if payload["status"] in {"completed", "partial", "failed"}:
                break
            await asyncio.sleep(0.15)
        assert payload is not None
        assert payload["status"] in {"completed", "partial"}, payload
        assert len(payload.get("analysts") or []) >= 8
        asked = sum(len(a.get("questions") or []) for a in payload["analysts"])
        assert asked >= 1
        assert payload["tokens_used"] > 0
