"""Offline (regex) transcript segmentation. LLM path lives in the ingest CLI."""

from __future__ import annotations

import re


def parse_offline(
    raw: str,
    ticker: str,
    call_date: str,
    quarter: str,
    source_url: str | None = None,
) -> dict:
    parts = re.split(r"\nQuestion-and-Answer Session\n", raw, maxsplit=1, flags=re.I)
    if len(parts) == 2:
        remarks_block, qa_block = parts
    else:
        remarks_block, qa_block = raw, ""
    remarks_block = re.sub(
        r"^.*\nPrepared Remarks\n", "", remarks_block, count=1, flags=re.I | re.S
    )
    qa: list[dict] = []
    chunks = re.split(r"\n(?=Q:)", qa_block)
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk.startswith("Q:"):
            continue
        header, _, rest = chunk.partition("\n")
        header = header[2:].strip()
        name, firm = (header.split(",", 1) + ["Unknown"])[:2]
        answer = ""
        question = rest
        if "\nA:" in rest:
            question, _, ans = rest.partition("\nA:")
            answer = ans.split("\nQ:")[0].strip()
            if "\n" in answer:
                answer = answer.split("\n", 1)[-1].strip()
        qa.append(
            {
                "analyst_name": name.strip(),
                "firm": firm.strip(),
                "question": question.strip(),
                "mgmt_answer": answer.strip(),
            }
        )
    return {
        "ticker": ticker.upper(),
        "call_date": call_date,
        "quarter": quarter,
        "prepared_remarks": remarks_block.strip(),
        "qa": qa,
        "source": "manual-paste",
        "source_url": source_url,
    }
