from datetime import date

from core.schemas import PersonaCard, Transcript
from core.storage import save_persona, save_transcript


def test_run_e2e_fixture(client):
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
