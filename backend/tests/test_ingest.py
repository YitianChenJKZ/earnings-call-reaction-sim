from core.ingest import parse_offline
from core.schemas import Transcript

SAMPLE = """Acme Automation (ACME) Q2 2026 Earnings Call
2026-07-29

Operator: Welcome.

Prepared Remarks

CEO Jane Holt: Revenue was up. Margins expanded.

Question-and-Answer Session

Q: Sarah Chen, Goldman Sachs
How durable is the margin print?

A: Jane Holt
Mix was most of it.

Q: Marcus Webb, Morgan Stanley
Is the hyperscaler a run-rate?

A: Jane Holt
Not yet.
"""


def test_offline_parser_splits_remarks_and_qa():
    data = parse_offline(SAMPLE, "acme", "2026-07-29", "Q2 2026", None)
    t = Transcript.model_validate(data)
    assert t.ticker == "ACME"
    assert "Revenue was up" in t.prepared_remarks
    assert "Question-and-Answer" not in t.prepared_remarks
    assert len(t.qa) == 2
    assert t.qa[0].analyst_name == "Sarah Chen"
    assert t.qa[0].firm == "Goldman Sachs"
    assert "durable" in t.qa[0].question
    assert "Mix" in t.qa[0].mgmt_answer
    assert t.qa[1].analyst_name == "Marcus Webb"
