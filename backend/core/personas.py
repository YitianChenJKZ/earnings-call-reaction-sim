"""Build grounded persona cards from extracted question records."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from core import storage
from core.llm import LLMClient, RunBudget, get_llm
from core.schemas import PersonaCard, PersonaStyle, QATurn, QuestionRecord, Transcript
import config

THEME_KEYWORDS = {
    "inference / data center": ("inference", "data center", "gpu", "cluster", "training", "gb200", "blackwell", "hopper"),
    "margins / mix": ("margin", "mix", "asp", "pricing", "gross"),
    "supply / manufacturing": ("supply", "wafer", "foundry", "tsmc", "capacity", "ramp", "lead time"),
    "guidance / outlook": ("guide", "outlook", "visibility", "backlog", "book"),
    "competition": ("compet", "amd", "custom silicon", "asic", "in-house"),
    "China / export": ("china", "export", "huawei", "license"),
    "FSD / autonomy": ("fsd", "autopilot", "unsupervised", "robotaxi", "autonom"),
    "energy / storage": ("energy", "megapack", "storage", "solar"),
    "robotics / optimus": ("optimus", "humanoid", "robot"),
    "demand / volume": ("delivery", "volume", "demand", "production", "inventory"),
    "capex / cash": ("capex", "cash", "buyback", "free cash"),
    "regulation": ("nhtsa", "regulat", "approv", "europe"),
}


def _strip_citations(text: str) -> str:
    """Drop [question-id] citations from short display fields."""
    return re.sub(r"\s*\[[^\[\]]{1,80}\]", "", text).strip()


def _classify_type(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ("how much", "what percent", "%", "quantify", "bps", "million", "billion")):
        return "numeric"
    if any(k in t for k in ("outlook", "guide", "next quarter", "this year", "when will")):
        return "forward"
    if any(k in t for k in ("compet", "versus", "vs.", "relative to")):
        return "competitive"
    if t.strip().endswith("?"):
        return "open"
    return "open"


def _themes(texts: list[str], limit: int = 5) -> list[str]:
    scores: dict[str, int] = defaultdict(int)
    blob = " ".join(texts).lower()
    for theme, keys in THEME_KEYWORDS.items():
        for k in keys:
            if k in blob:
                scores[theme] += blob.count(k)
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    return [t for t, n in ranked if n > 0][:limit] or ["general coverage"]


def collect_analyst_questions(
    transcripts: list[Transcript],
) -> dict[tuple[str, str], list[tuple[date, QATurn]]]:
    grouped: dict[tuple[str, str], list[tuple[date, QATurn]]] = defaultdict(list)
    for t in transcripts:
        for turn in t.qa:
            key = (turn.analyst_name.strip(), turn.firm.strip())
            if not key[0]:
                continue
            grouped[key].append((t.call_date, turn))
    return grouped


def load_question_records(path: Path | None = None) -> list[QuestionRecord]:
    path = path or (config.QUESTIONS_DIR / "corpus.jsonl")
    if not path.exists():
        return []
    out: list[QuestionRecord] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        out.append(QuestionRecord.model_validate(json.loads(line)))
    return out


def _style(texts: list[str]) -> PersonaStyle:
    words = [len(re.findall(r"\w+", t)) for t in texts]
    mix: dict[str, int] = defaultdict(int)
    for t in texts:
        mix[_classify_type(t)] += 1
    total = max(1, len(texts))
    return PersonaStyle(
        typical_length_words=int(sum(words) / max(1, len(words))),
        question_type_mix={k: round(v / total, 3) for k, v in mix.items()},
    )


def _heuristic_card(name: str, firm: str, recs: list[QuestionRecord]) -> str:
    ids = ", ".join(f"[{r.id}]" for r in recs[:6])
    themes = ", ".join(_themes([r.question_text for r in recs]))
    return (
        f"{name} ({firm}) asked {len(recs)} corpus questions, typically about {themes}. "
        f"Claims here are limited to those questions ({ids})."
    )


async def _llm_card(
    ticker: str,
    name: str,
    firm: str,
    recs: list[QuestionRecord],
    client: LLMClient,
    budget: RunBudget | None,
) -> str:
    numbered = "\n".join(f"[{r.id}] {r.call_date}: {r.question_text[:500]}" for r in recs)
    messages = [
        {
            "role": "system",
            "content": (
                "Write a short sell-side persona card. Every claim MUST cite a "
                "question ID in square brackets. Do not invent questions. JSON only."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Ticker: {ticker}\nName: {name}\nFirm: {firm}\n\n"
                f"Questions:\n{numbered}\n\n"
                'Return {"persona_card": "...2-4 sentences with [id] citations...",'
                ' "coverage_focus": "short phrase", "question_style": "one sentence",'
                ' "recurring_concerns": ["..."]}'
            ),
        },
    ]
    raw = await client.chat_json(
        messages, model=config.EXTRACTION_MODEL, temperature=0.2, budget=budget
    )
    return str(raw.get("persona_card") or _heuristic_card(name, firm, recs)), raw


def _card_from_records(
    ticker: str,
    name: str,
    firm: str,
    recs: list[QuestionRecord],
    *,
    archetype: bool,
    prose: str,
    focus: str,
    style_s: str,
    concerns: list[str],
) -> PersonaCard:
    recs = sorted(recs, key=lambda r: r.call_date)
    slug = storage.slugify_persona(firm, name if not archetype else "desk")
    if archetype:
        slug = f"{storage.slugify_persona(firm, 'desk')}"
    return PersonaCard(
        name=name,
        firm=firm,
        slug=slug,
        ticker=ticker.upper(),
        question_ids=[r.id for r in recs],
        coverage_themes=_themes([r.question_text for r in recs]),
        style=_style([r.question_text for r in recs]),
        persona_card=prose,
        last_seen=recs[-1].call_date,
        coverage_focus=focus or (_themes([r.question_text for r in recs])[0]),
        question_style=style_s or "direct, numbers-first follow-ups",
        recurring_concerns=concerns or _themes([r.question_text for r in recs]),
        example_questions=[r.question_text for r in recs[:4]],
        archetype=archetype,
    )


async def build_personas_from_questions(
    ticker: str,
    *,
    records: list[QuestionRecord] | None = None,
    client: LLMClient | None = None,
    persist: bool = True,
    min_questions: int = 2,
) -> list[PersonaCard]:
    ticker = ticker.upper()
    records = records or [r for r in load_question_records() if r.company == ticker]
    by_person: dict[str, list[QuestionRecord]] = defaultdict(list)
    latest_firm: dict[str, tuple[date, str]] = {}
    display_name: dict[str, str] = {}
    for r in records:
        key = r.analyst.lower().strip()
        by_person[key].append(r)
        display_name[key] = r.analyst
        prev = latest_firm.get(key)
        if prev is None or r.call_date >= prev[0]:
            latest_firm[key] = (r.call_date, r.firm)

    client = client or get_llm()
    budget = RunBudget(ceiling=config.PER_RUN_TOKEN_CEILING * 2)
    first: list[tuple[str, str, list[QuestionRecord]]] = []
    rest: list[tuple[str, str, list[QuestionRecord]]] = []
    for key, recs in sorted(by_person.items(), key=lambda kv: -len(kv[1])):
        name = display_name[key]
        firm = latest_firm[key][1]
        if len(recs) >= min_questions:
            first.append((name, firm, recs))
        else:
            rest.append((name, firm, recs))

    by_firm: dict[str, list[QuestionRecord]] = defaultdict(list)
    for name, firm, recs in rest:
        by_firm[firm].extend(recs)

    cards: list[PersonaCard] = []
    # Rebuilds must not silently wipe terrain: carry it forward when the
    # persona's question set is unchanged, warn when it is stale.
    previous = {c.slug: c for c in storage.load_personas(ticker)} if persist else {}
    terrain_stale: list[str] = []

    async def fill(name: str, firm: str, recs: list[QuestionRecord], archetype: bool) -> PersonaCard:
        prose = _heuristic_card(name, firm, recs)
        focus = _themes([r.question_text for r in recs])[0]
        style_s = "direct, historically grounded in their own Q&A"
        concerns = _themes([r.question_text for r in recs])
        if not client.fixture_mode:
            try:
                prose, raw = await _llm_card(ticker, name, firm, recs, client, budget)
                # citations belong in the persona card prose, not the short fields
                focus = _strip_citations(str(raw.get("coverage_focus") or focus))
                style_s = _strip_citations(str(raw.get("question_style") or style_s))
                if isinstance(raw.get("recurring_concerns"), list):
                    concerns = [_strip_citations(str(x)) for x in raw["recurring_concerns"][:6]]
            except Exception:  # noqa: BLE001 — keep heuristic card
                pass
        return _card_from_records(
            ticker, name, firm, recs, archetype=archetype,
            prose=prose, focus=focus, style_s=style_s, concerns=concerns,
        )

    def _persist(card: PersonaCard) -> None:
        old = previous.get(card.slug)
        if old is not None and old.terrain is not None:
            if old.question_ids == card.question_ids:
                card.terrain = old.terrain
            else:
                terrain_stale.append(card.slug)
        storage.save_persona(ticker, card)

    for name, firm, recs in first:
        card = await fill(name, firm, recs, False)
        if persist:
            _persist(card)
        cards.append(card)

    for firm, recs in sorted(by_firm.items(), key=lambda kv: -len(kv[1])):
        if len(recs) < min_questions:
            continue
        card = await fill(f"{firm} desk", firm, recs, True)
        if persist:
            _persist(card)
        cards.append(card)

    if terrain_stale:
        print(
            f"note: question sets changed for {', '.join(terrain_stale)} — terrain "
            "dropped; re-run scripts/compute_traits.py (cached scores make it cheap).",
            file=sys.stderr,
        )
    return cards


async def build_personas(
    ticker: str,
    *,
    before: date | None = None,
    client: LLMClient | None = None,
    persist: bool = True,
) -> list[PersonaCard]:
    """Compatibility wrapper: prefer question JSONL, else historical transcripts."""
    recs = [r for r in load_question_records() if r.company == ticker.upper()]
    if before:
        recs = [r for r in recs if r.call_date < before]
    if recs:
        return await build_personas_from_questions(
            ticker, records=recs, client=client, persist=persist
        )
    transcripts = storage.load_transcripts(ticker, before=before)
    if len(transcripts) < 2:
        raise ValueError(
            f"Need ≥2 historical transcripts for {ticker} to build personas "
            f"(found {len(transcripts)})."
        )
    grouped = collect_analyst_questions(transcripts)
    synth: list[QuestionRecord] = []
    for (name, firm), history in grouped.items():
        slug = storage.slugify_persona(firm, name)
        for i, (day, turn) in enumerate(history):
            synth.append(
                QuestionRecord(
                    id=f"{ticker.lower()}-{day.isoformat()}-{slug}-{i}",
                    analyst=name,
                    firm=firm,
                    question_text=turn.question,
                    company=ticker,
                    quarter="",
                    call_date=day,
                    source_url="",
                    analyst_id=f"{ticker.lower()}-{slug}",
                )
            )
    return await build_personas_from_questions(
        ticker, records=synth, client=client, persist=persist
    )


def select_personas(ticker: str, limit: int | None = None) -> list[PersonaCard]:
    limit = limit or config.MAX_PERSONAS_PER_RUN
    cards = storage.load_personas(ticker)
    cards.sort(key=lambda c: (c.archetype, -len(c.question_ids), c.name))
    return cards[:limit]
