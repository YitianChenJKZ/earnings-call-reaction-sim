from datetime import date
import time

from core.schemas import PersonaCard, Transcript
from core.storage import save_persona, save_transcript


def _seed():
    save_transcript(
        Transcript(
            ticker="NVDA",
            call_date=date(2025, 11, 19),
            quarter="Q3 FY2026",
            prepared_remarks="Data center revenue $35B. Gross margin 73%.",
        )
    )
    save_persona(
        "NVDA",
        PersonaCard(
            name="C.J. Muse",
            firm="Cantor Fitzgerald",
            coverage_focus="data center",
            question_style="numeric",
            last_seen=date(2025, 11, 19),
            slug="cantor-fitzgerald-muse",
            ticker="NVDA",
            persona_card="Mix questions [q1].",
            question_ids=["q1"],
            example_questions=["How much is inference mix?"],
        ),
    )


def _wait_run(client, run_id: str, timeout: float = 8.0) -> dict:
    deadline = time.time() + timeout
    body: dict | None = None
    while time.time() < deadline:
        body = client.get(f"/api/runs/{run_id}").json()
        if body.get("status") in {"completed", "partial", "failed"}:
            return body
        time.sleep(0.05)
    raise AssertionError(f"run {run_id} did not finish: {body}")


def test_run_e2e_fixture(client):
    _seed()
    created = client.post(
        "/api/runs",
        json={
            "ticker": "NVDA",
            "prepared_remarks": "Data center revenue $39 billion. Gross margin 75 percent. Blackwell ramping.",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run_id"]
    got = client.get(f"/api/runs/{run_id}")
    assert got.status_code == 200
    body = got.json()
    assert body["ticker"] == "NVDA"
    assert body["status"] in {"queued", "running", "completed", "partial"}
    assert body["analysts"]


def test_run_records_fixture_and_cache_hit(client):
    _seed()
    remarks = "Data center revenue $39 billion. Gross margin 75 percent. Blackwell ramping."
    first = client.post("/api/runs", json={"ticker": "NVDA", "prepared_remarks": remarks})
    assert first.status_code == 200
    assert first.json()["cached"] is False
    body = _wait_run(client, first.json()["run_id"])
    assert body["status"] == "completed"
    assert body["fixture"] is True
    assert body["estimated_cost_usd"] == 0.0
    assert body["analysts"][0]["questions"]

    second = client.post("/api/runs", json={"ticker": "NVDA", "prepared_remarks": remarks})
    assert second.json()["cached"] is True
    cached = _wait_run(client, second.json()["run_id"])
    assert cached["fixture"] is True
    assert cached["cached"] is True
    assert cached["analysts"][0]["questions"] == body["analysts"][0]["questions"]

