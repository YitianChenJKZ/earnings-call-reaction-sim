#!/usr/bin/env python3
"""Copy fetched transcripts into data/raw, extract Q&A, split corpus vs holdout.

Sources are Motley Fool when the URL resolved; otherwise other free full-text
pages (FactSet/CallStreet, Alphastreet, GoodMoat). Seeking Alpha is never used.
"""

from __future__ import annotations

import json
import logging
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.extract import extract_offline, merge_followups, validate_record  # noqa: E402
from core.schemas import QuestionRecord, Transcript, QATurn  # noqa: E402
from core.storage import save_transcript  # noqa: E402
import config  # noqa: E402

log = logging.getLogger("import_corpus")

AGENT = Path(
    "/Users/chenyitian/.cursor/projects/"
    "Users-chenyitian-Documents-GitHub-earnings-call-reaction-sim/agent-tools"
)

# call_date is the earnings-call date (not the Motley Fool publish date).
CATALOG: list[dict] = [
    # NVIDIA corpus (call_date < 2026-02-16)
    {
        "ticker": "NVDA",
        "call_date": "2024-05-22",
        "quarter": "Q1 FY2025",
        "url": "https://www.fool.com/earnings/call-transcripts/2024/05/29/nvidia-nvda-q1-2025-earnings-call-transcript/",
        "src": "0daa748a-5489-47e7-9053-c5982714b91d.txt",
        "split": "corpus",
    },
    {
        "ticker": "NVDA",
        "call_date": "2024-08-28",
        "quarter": "Q2 FY2025",
        "url": "https://www.fool.com/earnings/call-transcripts/2024/08/28/nvidia-nvda-q2-2025-earnings-call-transcript/",
        "src": "b670c609-8c78-47d1-84c3-aea6c4cc862a.txt",
        "split": "corpus",
    },
    {
        "ticker": "NVDA",
        "call_date": "2024-11-20",
        "quarter": "Q3 FY2025",
        "url": "https://www.fool.com/earnings/call-transcripts/2024/11/20/nvidia-nvda-q3-2025-earnings-call-transcript/",
        "src": "b80d11af-c96d-4bf7-afed-977238059da0.txt",
        "split": "corpus",
    },
    {
        "ticker": "NVDA",
        "call_date": "2025-02-26",
        "quarter": "Q4 FY2025",
        "url": "https://www.fool.com/earnings/call-transcripts/2025/02/26/nvidia-nvda-q4-2025-earnings-call-transcript/",
        "src": "3549330e-29df-4419-be32-c495cfbb7581.txt",
        "split": "corpus",
    },
    {
        "ticker": "NVDA",
        "call_date": "2025-05-28",
        "quarter": "Q1 FY2026",
        "url": "https://www.statwonk.com/earnings/NVDA/nvda-ir-q1-2026/",
        "src": "704b0a6c-6e67-4dd6-a99e-feb81f111c83.txt",
        "split": "corpus",
    },
    {
        "ticker": "NVDA",
        "call_date": "2025-08-27",
        "quarter": "Q2 FY2026",
        "url": "https://news.alphastreet.com/nvidia-corporation-nvda-q2-2026-earnings-call-transcript/",
        "src": "9898f856-1a2d-42b0-bfc4-33bc0c153e88.txt",
        "split": "corpus",
    },
    {
        "ticker": "NVDA",
        "call_date": "2025-11-19",
        "quarter": "Q3 FY2026",
        "url": "https://www.fool.com/earnings/call-transcripts/2025/11/19/nvidia-nvda-q3-2026-earnings-call-transcript/",
        "src": "134e5c8b-ccaf-4500-92fa-bafdfead4fea.txt",
        "split": "corpus",
    },
    {
        "ticker": "NVDA",
        "call_date": "2023-02-22",
        "quarter": "Q4 FY2023",
        "url": "https://www.fool.com/earnings/call-transcripts/2023/02/22/nvidia-nvda-q4-2023-earnings-call-transcript/",
        "src": "886b34e7-2aff-44e8-8e7c-08a837cb8fed.txt",
        "split": "corpus",
    },
    # NVIDIA holdout
    {
        "ticker": "NVDA",
        "call_date": "2026-02-25",
        "quarter": "Q4 FY2026",
        "url": "https://www.fool.com/earnings/call-transcripts/2026/02/25/nvidia-nvda-q4-2026-earnings-call-transcript/",
        "src": "8dadad71-6da4-4efa-9034-e0200d1c2cf1.txt",
        "split": "holdout",
    },
    {
        "ticker": "NVDA",
        "call_date": "2026-05-20",
        "quarter": "Q1 FY2027",
        "url": "https://www.fool.com/earnings/call-transcripts/2026/05/20/nvidia-nvda-q1-2027-earnings-transcript/",
        "src": "82349be3-9f3c-4d49-bf12-5952124ef73a.txt",
        "split": "holdout",
    },
    # Tesla corpus
    {
        "ticker": "TSLA",
        "call_date": "2024-04-23",
        "quarter": "Q1 2024",
        "url": "https://www.fool.com/earnings/call-transcripts/2024/04/23/tesla-tsla-q1-2024-earnings-call-transcript/",
        "src": "6596feb3-cd4f-4a89-8a45-1bfefcc8b14f.txt",
        "split": "corpus",
    },
    {
        "ticker": "TSLA",
        "call_date": "2024-07-23",
        "quarter": "Q2 2024",
        "url": "https://goodmoat.com/stocks/tsla/transcripts/2024-year/2-quarter",
        "src": "d8fb6224-525f-4e56-b2a5-3d5faacc9cef.txt",
        "split": "corpus",
    },
    {
        "ticker": "TSLA",
        "call_date": "2024-10-23",
        "quarter": "Q3 2024",
        "url": "https://www.fool.com/earnings/call-transcripts/2024/10/23/tesla-tsla-q3-2024-earnings-call-transcript/",
        "src": "94e23f98-372c-455a-8b89-431b778a961c.txt",
        "split": "corpus",
    },
    {
        "ticker": "TSLA",
        "call_date": "2025-01-29",
        "quarter": "Q4 2024",
        "url": "https://www.fool.com/earnings/call-transcripts/2025/01/29/tesla-tsla-q4-2024-earnings-call-transcript/",
        "src": "857d823b-af39-4b01-af33-f7a0b67a9688.txt",
        "split": "corpus",
    },
    {
        "ticker": "TSLA",
        "call_date": "2025-04-22",
        "quarter": "Q1 2025",
        "url": "https://goodmoat.com/stocks/tsla/transcripts/2025-year/1-quarter",
        "src": "2f596c1d-36d8-4c35-8cf9-e99ebbe30b19.txt",
        "split": "corpus",
    },
    {
        "ticker": "TSLA",
        "call_date": "2025-07-23",
        "quarter": "Q2 2025",
        "url": "https://www.fool.com/earnings/call-transcripts/2025/07/23/tesla-tsla-q2-2025-earnings-call-transcript/",
        "src": "4607074e-4929-43c6-a7af-f0ece6b38898.txt",
        "split": "corpus",
    },
    {
        "ticker": "TSLA",
        "call_date": "2025-10-22",
        "quarter": "Q3 2025",
        "url": "https://www.fool.com/earnings/call-transcripts/2025/10/22/tesla-tsla-q3-2025-earnings-call-transcript/",
        "src": "0e6ea1b3-1635-457a-9e90-e8b576dfaebc.txt",
        "split": "corpus",
    },
    {
        "ticker": "TSLA",
        "call_date": "2026-01-28",
        "quarter": "Q4 2025",
        "url": "https://www.fool.com/earnings/call-transcripts/2026/01/28/tesla-tsla-q4-2025-earnings-call-transcript/",
        "src": "1dac811a-4034-45bd-a93b-aff27c4d1eb1.txt",
        "split": "corpus",
    },
    # Tesla holdout
    {
        "ticker": "TSLA",
        "call_date": "2026-04-22",
        "quarter": "Q1 2026",
        "url": "https://au.investing.com/news/stock-market-news/earnings-call-transcript-tesla-beats-q1-2026-eps-forecasts-stock-rises-93CH-4378749",
        "src": "6fcf7546-f124-4473-b403-17ab9acee249.txt",
        "split": "holdout",
    },
    {
        "ticker": "TSLA",
        "call_date": "2026-07-22",
        "quarter": "Q2 2026",
        "url": "https://www.fool.com/earnings/call-transcripts/2026/08/05/tesla-tsla-q2-2026-earnings-call-transcript/",
        "src": "4d2551be-a076-4dcc-8ae1-a5cf861eff67.txt",
        "split": "holdout",
    },
]


def _qid(ticker: str, call_date: str, slug: str, idx: int) -> str:
    return f"{ticker.lower()}-{call_date}-{slug}-{idx}"


def _slug(firm: str, name: str) -> str:
    from core.storage import slugify_persona

    return slugify_persona(firm, name)


def import_one(item: dict) -> tuple[Transcript, list[QuestionRecord], list[tuple[str, str]]]:
    raw_dir = config.DATA_DIR / "raw" / item["ticker"]
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest = raw_dir / f"{item['call_date']}.txt"
    src = AGENT / item["src"]
    if src.exists():
        shutil.copyfile(src, dest)
    elif not dest.exists():
        raise FileNotFoundError(
            f"missing transcript for {item['ticker']} {item['call_date']}: "
            f"neither {src} nor {dest}"
        )
    text = dest.read_text(encoding="utf-8", errors="replace")
    extracted = extract_offline(text)
    turns = merge_followups(extracted.turns)
    qa: list[QATurn] = []
    records: list[QuestionRecord] = []
    dropped = list(extracted.dropped)
    for i, t in enumerate(turns):
        rec = {
            "analyst": t.analyst,
            "firm": t.firm,
            "question_text": t.question_text,
            "company": item["ticker"],
            "quarter": item["quarter"],
            "call_date": item["call_date"],
            "source_url": item["url"],
        }
        reason = validate_record(rec)
        if reason:
            dropped.append((t.analyst, reason))
            log.warning("DROP %s %s %s — %s", item["ticker"], item["call_date"], t.analyst, reason)
            continue
        slug = _slug(t.firm, t.analyst)
        qid = _qid(item["ticker"], item["call_date"], slug, i)
        qa.append(QATurn(analyst_name=t.analyst, firm=t.firm, question=t.question_text))
        records.append(
            QuestionRecord(
                id=qid,
                analyst=t.analyst,
                firm=t.firm,
                question_text=t.question_text,
                company=item["ticker"],
                quarter=item["quarter"],
                call_date=date.fromisoformat(item["call_date"]),
                source_url=item["url"],
                analyst_id=f"{item['ticker'].lower()}-{slug}",
            )
        )
    if not extracted.prepared_remarks.strip():
        raise ValueError(f"empty prepared remarks for {item['ticker']} {item['call_date']}")
    transcript = Transcript(
        ticker=item["ticker"],
        call_date=item["call_date"],
        quarter=item["quarter"],
        prepared_remarks=extracted.prepared_remarks,
        qa=qa,
        source=item["url"],
        source_url=item["url"],
    )
    return transcript, records, dropped


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    cutoff = config.MODEL_CUTOFF_DATE
    questions_path = config.DATA_DIR / "questions"
    questions_path.mkdir(parents=True, exist_ok=True)
    corpus_recs: list[dict] = []
    holdout_recs: list[dict] = []
    summary: list[str] = []
    for item in CATALOG:
        call = date.fromisoformat(item["call_date"])
        expected = "holdout" if call > cutoff else "corpus"
        if item["split"] != expected:
            log.error(
                "split mismatch %s %s catalog=%s cutoff-implied=%s",
                item["ticker"],
                item["call_date"],
                item["split"],
                expected,
            )
        transcript, records, dropped = import_one(item)
        if item["split"] == "holdout":
            out = config.DATA_DIR / "holdout" / item["ticker"]
            out.mkdir(parents=True, exist_ok=True)
            path = out / f"{item['call_date']}.json"
            path.write_text(transcript.model_dump_json(indent=2), encoding="utf-8")
            holdout_recs.extend(r.model_dump(mode="json") for r in records)
        else:
            save_transcript(transcript)
            corpus_recs.extend(r.model_dump(mode="json") for r in records)
        summary.append(
            f"{item['split']:7} {item['ticker']} {item['call_date']} {item['quarter']:12} "
            f"qa={len(records):2} dropped={len(dropped):2} remarks={len(transcript.prepared_remarks)}c"
        )
        print(summary[-1])
        for who, why in dropped[:8]:
            print(f"         DROP {who}: {why}")

    (questions_path / "corpus.jsonl").write_text(
        "\n".join(json.dumps(r) for r in corpus_recs) + "\n", encoding="utf-8"
    )
    (questions_path / "holdout.jsonl").write_text(
        "\n".join(json.dumps(r) for r in holdout_recs) + "\n", encoding="utf-8"
    )
    # Public sample = latest NVIDIA holdout remarks.
    for item in CATALOG:
        if item["ticker"] == "NVDA" and item["split"] == "holdout" and item["call_date"] == "2026-05-20":
            sample_src = config.DATA_DIR / "holdout" / "NVDA" / "2026-05-20.json"
            if sample_src.exists():
                config.SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
                dest = config.SAMPLES_DIR / "nvda-2026-05-20.json"
                dest.write_text(sample_src.read_text(encoding="utf-8"), encoding="utf-8")
                print(f"sample → {dest}")
            break
    print(f"\ncorpus questions: {len(corpus_recs)}")
    print(f"holdout questions: {len(holdout_recs)}")


if __name__ == "__main__":
    main()
