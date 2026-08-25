"""Extract analyst Q&A from Motley Fool-style transcripts."""

from core.extract import extract_offline, merge_followups, strip_speaker_chrome, validate_record


FOOL_QA = """
## Prepared Remarks:
Operator
Welcome to NVIDIA's call.
Colette Kress -- Chief Financial Officer
Revenue was $39 billion.

## Questions & Answers:
Operator
Your first question comes from C.J. Muse with Cantor Fitzgerald. Please go ahead.

C.J. Muse -- Analyst

Can you talk about inference dedicated clusters versus training clusters and what that means for NVIDIA?

Jensen Huang -- President and Chief Executive Officer

There are multiple scaling laws.

Operator
Your next question comes from the line of Joe Moore with JPMorgan. Please go ahead.

Joe Moore -- JPMorgan Chase and Company -- Analyst

Morgan Stanley, actually. Where are you on the GB200 ramp?

Jensen Huang -- President and Chief Executive Officer

We've shipped a lot more.
"""

GOODMOAT = """
## Prepared Remarks:
Revenue grew.

We'll now transition to analyst questions. The first question comes from Pierre at New Street. Pierre, please unmute yourself.

Pierre FerraguAnalyst

That's great. I'm super excited. Looking at the Model 3 and Model Y today, they still appear superior to other cars, yet they’ve only captured about 15% of their total addressable market—why do you think that is?

Elon MuskCEO

The reality is that, in the future, most people will not own cars.

Operator

The next question comes from Adam Jonas at Morgan Stanley. Go ahead, Adam.

Adam JonasAnalyst

Are we seeing those tariff repercussions unfold yet if these announced tariffs persist?
"""

INVESTING = """
## Prepared Remarks:
Robotaxi is expanding.

Travis Axelrod, Head of Investor Relations, Tesla: Now we’re going to move on to analyst questions. The first question is going to come from Will Stein at Truist. Will, please feel free to unmute yourself when you’re ready.

Will Stein, Analyst, Truist: Hi, can you hear me? Considering the various parties involved in the Terafab project, I’m hoping you can provide some details for investors about which party is going to take responsibility for each aspect of that project.

Elon Musk, CEO, Tesla: Yeah. We’re still working out the details of the Terafab deployment.
"""


def test_fool_operator_handoffs():
    r = extract_offline(FOOL_QA)
    turns = merge_followups(r.turns)
    names = [t.analyst for t in turns]
    assert "C.J. Muse" in names
    assert any(t.firm == "Cantor Fitzgerald" for t in turns if t.analyst == "C.J. Muse")
    assert any("inference" in t.question_text.lower() for t in turns)
    assert all(
        validate_record({"analyst": t.analyst, "firm": t.firm, "question_text": t.question_text})
        is None
        for t in turns
    )


def test_drops_short_and_mgmt():
    r = extract_offline(FOOL_QA)
    assert r.prepared_remarks
    assert "Revenue was $39 billion" in r.prepared_remarks


def test_goodmoat_glued_speakers():
    r = extract_offline(GOODMOAT)
    names = [t.analyst for t in r.turns]
    assert "Pierre Ferragu" in names or any("Pierre" in n for n in names)
    assert any("Adam" in t.analyst for t in r.turns)
    assert all(t.firm and t.firm.lower() != "unknown" for t in r.turns)


def test_strip_speaker_chrome_and_label_only():
    q = strip_speaker_chrome(
        "Your line is open. Vivek Arya -- Analyst Thanks for taking my question. How durable is inference mix?"
    )
    assert "Vivek Arya" not in q
    assert "inference mix" in q.lower()
    rec = {
        "analyst": "Srini Pajjuri",
        "firm": "Raymond James",
        "question_text": "Srini Pajjuri -- Raymond James -- Analyst",
    }
    assert validate_record(rec) == "question too short"


def test_investing_comma_speakers():
    r = extract_offline(INVESTING)
    assert any("Stein" in t.analyst or t.analyst == "William Stein" for t in r.turns)
    assert any("Terafab" in t.question_text for t in r.turns)
