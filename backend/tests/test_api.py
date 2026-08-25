from datetime import date

from core.schemas import PersonaCard, Transcript
from core.storage import save_persona, save_transcript
import config


def _seed_nvda():
    save_transcript(
        Transcript(
            ticker="NVDA",
            call_date=date(2025, 11, 19),
            quarter="Q3 FY2026",
            prepared_remarks="Data center revenue was thirty-five billion. Gross margin held.",
        )
    )
    save_persona(
        "NVDA",
        PersonaCard(
            name="C.J. Muse",
            firm="Cantor Fitzgerald",
            coverage_focus="data center",
            question_style="numeric",
            recurring_concerns=["inference mix"],
            example_questions=["How much is inference?"],
            last_seen=date(2025, 11, 19),
            slug="cantor-fitzgerald-muse",
            ticker="NVDA",
            question_ids=["q1"],
            persona_card="Asks about mix [q1].",
        ),
    )


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert "model_cutoff" in r.json()
    assert "live" in r.json()


def test_create_run_no_invite_required(client, monkeypatch):
    _seed_nvda()
    r = client.post(
        "/api/runs",
        json={
            "ticker": "NVDA",
            "prepared_remarks": "Revenue was $39 billion. Data center growth continued.",
        },
    )
    assert r.status_code == 200
    assert r.json()["run_id"]
    assert r.json()["n_analysts"] == 1


def test_health_does_not_mention_invite(client):
    r = client.get("/health").json()
    blob = str(r).lower()
    assert "invite" not in blob
    assert "quota" not in blob


def test_upload_txt(client):
    _seed_nvda()
    r = client.post(
        "/api/runs/upload",
        data={"ticker": "NVDA"},
        files={"file": ("remarks.txt", b"Prepared remarks. Data center revenue grew to thirty billion dollars this quarter with strong inference demand.", "text/plain")},
    )
    assert r.status_code == 200
    assert r.json()["run_id"]


def test_eval_leakage_refused(client):
    r = client.get("/api/eval/NVDA/2025-11-19")
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "eval_leakage"


PNG_1X1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082"
)


def test_share_card_upload_and_og(client):
    _seed_nvda()
    created = client.post(
        "/api/runs",
        json={"ticker": "NVDA", "prepared_remarks": "Revenue was $39 billion this quarter."},
    )
    run_id = created.json()["run_id"]
    missing = client.post("/api/runs/not-a-run/card", files={"file": ("og.png", PNG_1X1, "image/png")})
    assert missing.status_code == 404
    bad = client.post(f"/api/runs/{run_id}/card", files={"file": ("og.png", b"not-png", "image/png")})
    assert bad.status_code == 400
    ok = client.post(f"/api/runs/{run_id}/card", files={"file": ("og.png", PNG_1X1, "image/png")})
    assert ok.status_code == 200
    png = client.get(f"/share/{run_id}/og.png")
    assert png.status_code == 200
    assert png.content.startswith(b"\x89PNG")
    page = client.get(f"/share/{run_id}")
    assert page.status_code == 200
    assert f"/share/{run_id}/og.png" in page.text
    assert 'twitter:card' in page.text
