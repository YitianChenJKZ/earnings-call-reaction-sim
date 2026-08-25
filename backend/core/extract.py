"""Extract analyst Q&A turns from earnings-call transcripts.

Operator hand-offs ("Your next question comes from X of Y") are the ground
truth for name + firm. Follow-ups on the same turn are concatenated.
Malformed records are dropped with a logged reason, never silently.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

log = logging.getLogger("extract")

MGMT_HINTS = (
    "jensen", "huang", "colette", "kress", "toshiya", "hari", "stewart",
    "stecker", "elon", "musk", "vaibhav", "taneja", "travis", "axelrod",
    "ashok", "elluswamy", "lars", "moravy", "franz", "von holzhausen",
    "operator", "unidentified", "mike snyder", "simona",
)
IR_FIRST_NAMES = {"sarah", "krista", "simona"}

HANDOFF = re.compile(
    r"(?:(?:your|the)\s+)?(?:first|next|final)\s+question(?:s)?(?:\s+\w+){0,8}\s+"
    r"(?:comes?|coming|will come|will be coming)\s+from(?:\s+the line of)?\s+"
    r"(?P<name>[A-Z][A-Za-z.\-']+(?: [A-Z][A-Za-z.\-']+){0,3})\s+"
    r"(?:with|of|at|from)\s+(?P<firm>[A-Z][A-Za-z0-9&.,' \-]+?)"
    r"(?:\.|,| Your line| please|$)",
    re.I,
)
TESLA_LIVE = re.compile(
    r"(?:question(?:s)?(?:\s+\w+){0,8}\s+(?:comes?|coming) from|move on to|"
    r"going to come from|will (?:be )?coming from|will come from)\s+"
    r"(?P<name>[A-Z][A-Za-z.\-']+(?: [A-Z][A-Za-z.\-']+){0,3})\s+"
    r"(?:from|at|of|with|,)\s+(?P<firm>[A-Z][A-Za-z0-9&.,' \-]+?)"
    r"(?:\.|,| please|$)",
    re.I,
)
COLON_SPEAKER = re.compile(
    r"^(?P<name>[A-Z][A-Za-z.\-']+(?: [A-Z][A-Za-z.\-']+){0,5})"
    r"(?:,\s*(?P<role>[^:,]{2,50}))?"
    r"(?:,\s*(?P<firm>[^:]{2,60}))?"
    r":\s*(?P<body>.*)$"
)
GLUED_SPEAKER = re.compile(
    r"^(?P<name>[A-Z][A-Za-z.\-']+(?: [A-Z][A-Za-z.\-']+)*?)"
    r"(?P<title>Analyst|CEO|CFO|President|Chief Financial Officer|"
    r"Chief Executive Officer|Company Representative|Head of Investor Relations)$"
)
INITIALS = re.compile(r"^[A-Z]{1,3}$")
DASH_SPEAKER = re.compile(
    r"^(?P<name>[A-Z][A-Za-z.\-']+(?: [A-Z][A-Za-z.\-']+){0,4})"
    r"\s+[—–-]{1,2}\s+(?P<role>.+)$"
)
BODY_START = re.compile(
    r"(?:^|\n)#{0,3}\s*(?:Prepared Remarks|Presentation|Original transcript|"
    r"Full Conference Call Transcript)\s*:?\s*\n",
    re.I,
)
QA_HINT = re.compile(
    r"(?:open(?:ing)? (?:up |the )?call for questions|would you please poll|"
    r"poll for questions|moving to analyst questions|"
    r"we will now (?:go to|move on to) (?:investor |analyst )?questions|"
    r"^#{1,3}\s*Questions?\s*(?:and|&)\s*Answers?)",
    re.I | re.M,
)
CHROME_END = re.compile(
    r"\n(?:All earnings call transcripts|## Read Next|## Premium Investing|"
    r"### Stocks Mentioned|Motley Fool Stock Advisor)\b",
    re.I,
)


@dataclass
class RawTurn:
    analyst: str
    firm: str
    question_text: str


@dataclass
class ExtractResult:
    prepared_remarks: str
    turns: list[RawTurn] = field(default_factory=list)
    dropped: list[tuple[str, str]] = field(default_factory=list)


def clean_page(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\u00a0", " ")
    m = CHROME_END.search(text)
    if m:
        text = text[: m.start()]
    return text.strip()


def _is_mgmt(name: str) -> bool:
    n = name.lower().strip()
    if n in IR_FIRST_NAMES:
        return True
    return any(h in n for h in MGMT_HINTS)


def _norm_name(name: str) -> str:
    name = re.sub(r"\s+", " ", name).strip(" .,-")
    name = re.sub(r"\s+[—–-]+\s+.*$", "", name)
    name = re.sub(r"^(?:the line of|line of)\s+", "", name, flags=re.I)
    return name.strip()


def _norm_firm(firm: str) -> str:
    firm = re.sub(r"\s+", " ", firm).strip(" .,-")
    firm = re.sub(
        r"\s+(?:Your line.*|Please go ahead.*|Please unmute.*|Emmanuel.*|Adam.*)$",
        "",
        firm,
        flags=re.I,
    )
    firm = re.sub(r"^(?:Analyst,?\s*)", "", firm, flags=re.I).strip()
    firm = re.sub(r"\s+[—–-]+\s+Analyst.*$", "", firm, flags=re.I).strip()
    firm = re.sub(r"\d+$", "", firm).strip()
    aliases = {
        "J.P. Morgan": "JPMorgan",
        "JP Morgan": "JPMorgan",
        "JPMorgan Chase and Company": "JPMorgan",
        "Bank Of America Securities": "Bank of America",
        "Bank of America Securities": "Bank of America",
        "BofA": "Bank of America",
        "Goldman Sachs Group": "Goldman Sachs",
        "Morgan Stanley Research": "Morgan Stanley",
        "Bernstein Research": "Bernstein",
        "Wells Fargo Securities": "Wells Fargo",
        "Wells Fargo Securities LLC": "Wells Fargo",
        "Cantor Fitzgerald & Co": "Cantor Fitzgerald",
        "Cantor Fitzgerald & Co.": "Cantor Fitzgerald",
        "Wolfe Research": "Wolfe",
        "Melius Research": "Melius",
        "America Securities": "Bank of America",
        "Bank of America Merrill Lynch": "Bank of America",
        "Piper Alex": "Piper Sandler",
        "AllianceBernstein": "Bernstein",
        "TD Cowen": "Cowen",
        "Cowen and Company": "Cowen",
        "New Street Research": "New Street",
        "Oppenheimer and Company": "Oppenheimer",
        "Canaccord Genuity": "Canaccord",
        "Deutsche Bank": "Deutsche Bank",
    }
    return aliases.get(firm, firm)


_SPEAKER_CHROME = re.compile(
    r"(?ix)"
    r"(?:your\s+line\s+is\s+open\.?\s*)?"
    r"(?:[A-Z][A-Za-z.\-']+(?:\s+[A-Z][A-Za-z.\-']+){0,4}"
    r"\s+[—–-]{1,2}\s+"
    r"(?:[^?\n]{0,80}?[—–-]{1,2}\s+)?"
    r"(?:Analyst|CEO|CFO)\.?\s*)+"
)
_GREETING = re.compile(
    r"(?i)^(yeah[,.]?\s*)?(hi|hey|hello|good (?:morning|afternoon|evening))"
    r"(?:,?\s+(?:guys|everyone|there))?\.?\s*"
    r"(?:thanks?(?:\s+very\s+much)?(?:\s+for\s+taking\s+(?:the|my)\s+questions?)?\.?\s*)?"
)


def strip_speaker_chrome(text: str) -> str:
    """Drop Fool/FactSet speaker labels glued onto the start of a turn."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    t = _SPEAKER_CHROME.sub("", t).strip()
    t = re.sub(r"(?i)^your line is open\.?\s*", "", t)
    return t.strip(" -:.")


def _looks_like_question(text: str) -> bool:
    t = strip_speaker_chrome(text)
    if len(t) < 40:
        return False
    if re.search(r"(?i)--\s*analyst\s*$", t) and "?" not in t:
        return False
    rest = _GREETING.sub("", t).strip()
    if len(rest) < 32:
        return False
    low = t.lower()
    if low in {"great. thank you so much. can you hear me?", "thanks."}:
        return False
    return True


def _same_person(a: str, b: str) -> bool:
    al, bl = a.lower().split(), b.lower().split()
    if not al or not bl:
        return False
    if al[-1] == bl[-1]:
        return True
    if len(al) == 1 and al[0] in bl:
        return True
    if len(bl) == 1 and bl[0] in al:
        return True
    return False


def _parse_handoff(text: str) -> tuple[str, str] | None:
    found: list[re.Match[str]] = list(HANDOFF.finditer(text)) + list(TESLA_LIVE.finditer(text))
    if not found:
        return None
    m = max(found, key=lambda x: x.start())
    return _norm_name(m.group("name")), _norm_firm(m.group("firm"))


def _dialogue_blocks(text: str) -> list[tuple[str, str, str]]:
    """Parse `Name: body` dialogue. Returns (name, body, firm_hint)."""
    blocks: list[tuple[str, str, str]] = []
    current_name = ""
    current_firm = ""
    buf: list[str] = []

    def flush() -> None:
        nonlocal current_name, current_firm, buf
        if current_name:
            body = " ".join(x.strip() for x in buf if x.strip())
            body = re.sub(r"\s+", " ", body).strip()
            blocks.append((current_name, body, current_firm))
        current_name, current_firm, buf = "", "", []

    for line in text.splitlines():
        raw = line.strip()
        if INITIALS.match(raw):
            continue
        colon = COLON_SPEAKER.match(raw)
        dash = DASH_SPEAKER.match(raw.replace("—", "--").replace("–", "--"))
        glued = GLUED_SPEAKER.match(raw)
        if colon:
            flush()
            current_name = _norm_name(colon.group("name"))
            role = (colon.groupdict().get("role") or "").strip()
            firm = (colon.groupdict().get("firm") or "").strip()
            if firm:
                current_firm = _norm_firm(firm)
            elif _looks_like_firm(role):
                current_firm = _norm_firm(role)
            else:
                current_firm = ""
            buf = [colon.group("body")]
        elif glued:
            flush()
            current_name = _norm_name(glued.group("name"))
            title = glued.group("title") or ""
            current_firm = "" if "analyst" in title.lower() else _norm_firm(title)
            buf = []
        elif dash and (
            "analyst" in (dash.group("role") or "").lower()
            or _is_mgmt(dash.group("name"))
            or _looks_like_firm(dash.group("role") or "")
        ):
            flush()
            current_name = _norm_name(dash.group("name"))
            role = dash.group("role") or ""
            current_firm = _norm_firm(role) if _looks_like_firm(role) else ""
            buf = []
        elif current_name:
            buf.append(raw)
        else:
            # Lead-in before the first labelled speaker (often the first handoff).
            current_name = "Operator"
            current_firm = ""
            buf = [raw]
    flush()
    return blocks


def _extract_from_blocks(
    blocks: list[tuple[str, str, str]],
) -> tuple[list[RawTurn], list[tuple[str, str]]]:
    turns: list[RawTurn] = []
    dropped: list[tuple[str, str]] = []
    pending: tuple[str, str] | None = None
    current: RawTurn | None = None

    def flush() -> None:
        nonlocal current
        if current is None:
            return
        if not _looks_like_question(current.question_text):
            dropped.append((current.analyst, f"question too short: {current.question_text[:70]!r}"))
        elif not current.firm or current.firm.lower() in {"unknown", "n/a"}:
            dropped.append((current.analyst, "missing firm"))
        else:
            turns.append(current)
        current = None

    for name, body, firm_hint in blocks:
        handoff = _parse_handoff(body)
        if _is_mgmt(name):
            if handoff:
                flush()
                pending = handoff
                after = re.split(r"your line is open\.?", body, flags=re.I)
                if len(after) > 1 and _looks_like_question(after[-1]):
                    current = RawTurn(
                        analyst=handoff[0], firm=handoff[1], question_text=after[-1].strip()
                    )
                    pending = None
            # Management answers must not close the turn — follow-ups stay attached.
            continue
        if pending and _same_person(name, pending[0]):
            flush()
            current = RawTurn(analyst=pending[0], firm=pending[1], question_text=body)
            pending = None
            continue
        if current and _same_person(name, current.analyst):
            current.question_text = (current.question_text + " Follow-up: " + body).strip()
            continue
        if not _is_mgmt(name) and body:
            flush()
            firm = firm_hint if firm_hint and firm_hint.lower() not in {"analyst", ""} else "Unknown"
            current = RawTurn(analyst=name, firm=firm, question_text=body)
    flush()
    return turns, dropped


def split_remarks_qa(text: str) -> tuple[str, str]:
    text = clean_page(text)
    body_m = list(BODY_START.finditer(text))
    body = text[body_m[-1].end() :] if body_m else text
    qa_m = QA_HINT.search(body)
    if qa_m:
        remarks, qa = body[: qa_m.start()], body[qa_m.start() :]
    else:
        remarks, qa = body, body
        log.warning("no Q&A cue found; scanning whole body for handoffs")
    remarks = re.sub(r"^(?:Operator|Operator:)\s*", "", remarks.strip(), flags=re.I)
    return remarks.strip(), qa.strip()


_STRICT_HANDOFF = re.compile(
    r"(?:(?:your|the)\s+)?(?:first|next|final)\s+question(?:s)?(?:\s+\w+){0,8}\s+"
    r"(?:comes?|coming|will come|will be coming)\s+from(?:\s+the line of)?\s+"
    r"(?P<name>[A-Z][A-Za-z.\-']+(?: [A-Z][A-Za-z.\-']+){0,3})\s+"
    r"(?:with|of|at|from)\s+(?P<firm>[A-Z][A-Za-z0-9&.,' \-]+?)"
    r"(?:\.|,| Your line| please|$)",
    re.I,
)
BOGUS_NAMES = {
    "duration", "disclaimer", "analyst", "contents", "risk disclosure",
    "operator", "the line", "line", "the",
}
NAME_ALIASES = {
    ("christopher muse", "cantor"): "C.J. Muse",
    ("c. j. muse", "cantor"): "C.J. Muse",
    ("c j muse", "cantor"): "C.J. Muse",
    ("joseph moore", "morgan"): "Joe Moore",
    ("joseph moore", "jpmorgan"): "Joe Moore",
    ("benjamin reitzes", "melius"): "Ben Reitzes",
    ("tim arcuri", "ubs"): "Timothy Arcuri",
    ("adam", "morgan"): "Adam Jonas",
    ("mark", "goldman"): "Mark Delaney",
    ("dan", "barclays"): "Dan Levy",
    ("emmanuel", "wolfe"): "Emmanuel Rosner",
    ("pierre", "new"): "Pierre Ferragu",
    ("george", "canaccord"): "George Gianarikas",
    ("walt", "lightshed"): "Walter Piecyk",
    ("colin", "oppenheimer"): "Colin Rusch",
    ("colin", "wells"): "Colin Langan",
    ("will", "truist"): "William Stein",
    ("andrew", "morgan"): "Andrew Percoco",
    ("edison", "deutsche"): "Edison Yu",
}


def _split_trailing_firm(name: str, firm: str) -> tuple[str, str]:
    """Rescue 'Vivek Arya with Bank' when the handoff split ate the firm."""
    n, f = name.strip(), firm.strip()
    for sep in (" with ", " of ", " at "):
        if sep in n:
            left, right = n.split(sep, 1)
            if len(left.split()) >= 2 and right:
                n = left.strip()
                if not f or f.lower() in {"unknown", "bank", "n/a"}:
                    f = right.strip()
                break
    if f.lower() in {"bank", "of america", "bank of"}:
        f = "Bank of America"
    if "deutsche" in f.lower() and "bank" not in f.lower():
        f = "Deutsche Bank"
    return n, _norm_firm(f)


def canonicalize_analyst(name: str, firm: str) -> str:
    name, firm = _split_trailing_firm(name, firm)
    key = (name.lower().strip(), firm.lower().split()[0] if firm else "")
    if key in NAME_ALIASES:
        return NAME_ALIASES[key]
    for (n, f), canon in NAME_ALIASES.items():
        if name.lower().startswith(n) and f in firm.lower():
            return canon
    aliases = {
        "edison": "Edison Yu",
        "vivek arya with bank": "Vivek Arya",
        "vivek arya of bank": "Vivek Arya",
    }
    return aliases.get(name.lower(), name)


def _strict_handoff(text: str) -> tuple[str, str] | None:
    m = _STRICT_HANDOFF.search(text)
    if not m:
        return None
    return _norm_name(m.group("name")), _norm_firm(m.group("firm"))


def extract_classic(qa: str) -> tuple[list[RawTurn], list[tuple[str, str]]]:
    """Operator-handoff pages (older Motley Fool / Alphastreet / FactSet)."""
    turns: list[RawTurn] = []
    dropped: list[tuple[str, str]] = []
    current: RawTurn | None = None
    mode = "idle"
    buf: list[str] = []

    def flush() -> None:
        nonlocal current, buf, mode
        if current is None:
            buf = []
            return
        body = re.sub(r"\s+", " ", " ".join(x.strip() for x in buf if x.strip())).strip()
        current.question_text = body
        if current.analyst.lower() in BOGUS_NAMES or _is_mgmt(current.analyst):
            dropped.append((current.analyst, "not an analyst"))
        elif not current.firm or current.firm.lower() in {"unknown", "n/a"}:
            dropped.append((current.analyst, "missing firm"))
        elif not _looks_like_question(body):
            dropped.append((current.analyst, f"question too short: {body[:70]!r}"))
        else:
            turns.append(current)
        current = None
        buf = []
        mode = "idle"

    for raw in _unwrap_lines(qa):
        if raw.lower() in {"operator", "operator:"} or INITIALS.match(raw):
            continue
        glued = GLUED_SPEAKER.match(raw)
        h = _strict_handoff(raw) or _parse_handoff(raw)
        if h and (_is_mgmt(raw.split(":")[0] if ":" in raw else "operator") or "question" in raw.lower()):
            flush()
            current = RawTurn(analyst=h[0], firm=h[1], question_text="")
            mode = "analyst"
            after = re.split(
                r"(?:please go ahead|your line is open|please unmute|feel free to unmute)\.?",
                raw,
                flags=re.I,
            )
            if len(after) > 1 and _looks_like_question(after[-1]):
                buf.append(after[-1])
            continue
        colon = COLON_SPEAKER.match(raw)
        dash = DASH_SPEAKER.match(raw.replace("—", "--").replace("–", "--"))
        name = role = rest = ""
        if colon:
            name, rest = _norm_name(colon.group("name")), colon.group("body")
            role = (colon.groupdict().get("role") or "").strip()
            firm_g = (colon.groupdict().get("firm") or "").strip()
            if firm_g:
                role = firm_g
            if _is_mgmt(name) or _is_mgmt(role):
                h2 = _strict_handoff(rest) or _parse_handoff(rest)
                if h2:
                    flush()
                    current = RawTurn(analyst=h2[0], firm=h2[1], question_text="")
                    mode = "analyst"
                    continue
                mode = "mgmt"
                continue
        elif glued:
            name = _norm_name(glued.group("name"))
            role = glued.group("title") or ""
        elif dash:
            name, role = _norm_name(dash.group("name")), dash.group("role") or ""
        if name:
            if _is_mgmt(name) or _is_mgmt(role):
                mode = "mgmt"
                continue
            if current and _same_person(current.analyst, name):
                mode = "analyst"
                if rest:
                    buf.append(rest)
                if _looks_like_firm(role):
                    firm = _norm_firm(role)
                    if firm and firm.lower() not in {"analyst", "unknown"}:
                        current.firm = firm
                continue
            if _looks_like_firm(role):
                flush()
                firm = _norm_firm(role)
                if firm.lower() in {"analyst", ""}:
                    firm = "Unknown"
                current = RawTurn(analyst=name, firm=firm, question_text="")
                mode = "analyst"
                if rest:
                    buf.append(rest)
                continue
        if mode == "analyst" and current is not None:
            buf.append(raw)
    flush()
    return turns, dropped


def _unwrap_lines(qa: str) -> list[str]:
    """Join wrapped FactSet lines; keep speaker / operator boundaries."""
    out: list[str] = []
    buf = ""
    for line in qa.splitlines():
        s = line.strip()
        if not s:
            if buf:
                out.append(buf)
                buf = ""
            continue
        boundary = (
            s.lower() in {"operator", "operator:"}
            or INITIALS.match(s)
            or COLON_SPEAKER.match(s)
            or GLUED_SPEAKER.match(s)
            or DASH_SPEAKER.match(s.replace("—", "--").replace("–", "--"))
            or _STRICT_HANDOFF.search(s)
            or bool(_parse_handoff(s) and "question" in s.lower())
        )
        if boundary:
            if buf:
                out.append(buf)
            buf = s
        else:
            buf = f"{buf} {s}".strip() if buf else s
    if buf:
        out.append(buf)
    return out


def extract_offline(text: str) -> ExtractResult:
    remarks, qa = split_remarks_qa(text)
    result = ExtractResult(prepared_remarks=remarks)
    if not qa:
        log.warning("empty Q&A block")
        return result
    colon_n = len(re.findall(r"^[A-Z][A-Za-z.\-'][^:\n]{1,80}:", qa, re.M))
    glued_n = len(GLUED_SPEAKER.findall(qa))
    if colon_n >= 6:
        turns, dropped = _extract_from_blocks(_dialogue_blocks(qa))
    else:
        turns, dropped = extract_classic(qa)
        if glued_n >= 4 and len(turns) < 3:
            t2, d2 = _extract_from_blocks(_dialogue_blocks(qa))
            if len(t2) > len(turns):
                turns, dropped = t2, d2
    result.turns = [
        t
        for t in turns
        if t.analyst.lower() not in BOGUS_NAMES
        and not _is_mgmt(t.analyst)
        and t.analyst.lower() not in {"the line", "line"}
        and not t.analyst.lower().startswith("the line")
    ]
    cleaned: list[RawTurn] = []
    for t in result.turns:
        t.analyst, t.firm = _split_trailing_firm(t.analyst, t.firm)
        t.analyst = canonicalize_analyst(t.analyst, t.firm)
        t.question_text = strip_speaker_chrome(t.question_text)
        if not _looks_like_question(t.question_text):
            dropped.append((t.analyst, f"question too short: {t.question_text[:70]!r}"))
            continue
        cleaned.append(t)
    result.turns = cleaned
    result.dropped = dropped
    for t in result.turns:
        log.info("kept %s / %s (%d chars)", t.analyst, t.firm, len(t.question_text))
    for who, why in dropped:
        log.warning("DROP %s — %s", who, why)
    return result


def _classic_to_colon(qa: str) -> str:
    """Turn 'Name -- Role' pages into Name: body so the dialogue parser can run."""
    out: list[str] = []
    speaker = "Operator"
    for line in qa.splitlines():
        raw = line.strip()
        if not raw:
            continue
        if raw.lower() in {"operator", "operator:"}:
            speaker = "Operator"
            continue
        dash = DASH_SPEAKER.match(raw.replace("—", "--").replace("–", "--"))
        if dash:
            speaker = _norm_name(dash.group("name"))
            role = dash.group("role") or ""
            if _looks_like_firm(role) and "analyst" in role.lower():
                out.append(f"{speaker}: ")
            else:
                out.append(f"{speaker}: ")
            continue
        handoff = _parse_handoff(raw)
        if handoff and speaker.lower() in {"operator", *IR_FIRST_NAMES}:
            out.append(f"{speaker}: {raw}")
            continue
        out.append(f"{speaker}: {raw}" if not COLON_SPEAKER.match(raw) else raw)
    return "\n".join(out)


def _looks_like_firm(role: str) -> bool:
    r = role.lower()
    if any(k in r for k in ("chief", "president", "officer", "director", "operator")):
        return False
    return any(
        k in r
        for k in (
            "morgan", "goldman", "ubs", "barclays", "bernstein", "wells", "cantor",
            "jpmorgan", "jp morgan", "bank of america", "citi", "deutsche", "wolfe",
            "melius", "piper", "oppenheimer", "new street", "lightshed", "canaccord",
            "truist", "wedbush", "evercore", "jefferies", "baird", "rbc", "hsbc",
            "credit suisse",
        )
    )


def validate_record(rec: dict) -> str | None:
    analyst = str(rec.get("analyst") or "").strip()
    firm = str(rec.get("firm") or "").strip()
    q = str(rec.get("question_text") or "").strip()
    if not analyst or analyst.lower() in {"unknown", "n/a", "retail"}:
        return "missing analyst"
    if _is_mgmt(analyst):
        return "speaker is management"
    if not firm or firm.lower() in {"unknown", "n/a"}:
        return "missing firm"
    if not _looks_like_question(q):
        return "question too short"
    return None


def merge_followups(turns: list[RawTurn]) -> list[RawTurn]:
    if not turns:
        return []
    out: list[RawTurn] = [turns[0]]
    for t in turns[1:]:
        prev = out[-1]
        if _same_person(prev.analyst, t.analyst) and prev.firm.lower() == t.firm.lower():
            prev.question_text = prev.question_text.rstrip() + " Follow-up: " + t.question_text
        else:
            out.append(t)
    return out
