"""JSON transcript / persona loaders. No logic duplicated in notebooks."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from core.schemas import PersonaCard, Transcript
import config


def _read_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def transcript_path(ticker: str, call_date: date | str) -> Path:
    ticker = ticker.upper()
    day = call_date if isinstance(call_date, str) else call_date.isoformat()
    return config.TRANSCRIPTS_DIR / ticker / f"{day}.json"


def load_transcript(ticker: str, call_date: date | str) -> Transcript:
    path = transcript_path(ticker, call_date)
    if not path.exists():
        raise FileNotFoundError(f"No transcript for {ticker} {call_date}")
    return Transcript.model_validate(_read_json(path))


def save_transcript(transcript: Transcript) -> Path:
    path = transcript_path(transcript.ticker, transcript.call_date)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(transcript.model_dump_json(indent=2), encoding="utf-8")
    return path


def list_tickers() -> list[str]:
    if not config.TRANSCRIPTS_DIR.exists():
        return []
    return sorted(p.name for p in config.TRANSCRIPTS_DIR.iterdir() if p.is_dir())


def list_transcript_dates(ticker: str) -> list[date]:
    folder = config.TRANSCRIPTS_DIR / ticker.upper()
    if not folder.exists():
        return []
    dates: list[date] = []
    for path in folder.glob("*.json"):
        try:
            dates.append(date.fromisoformat(path.stem))
        except ValueError:
            continue
    return sorted(dates)


def load_transcripts(ticker: str, before: date | None = None, after: date | None = None) -> list[Transcript]:
    out: list[Transcript] = []
    for day in list_transcript_dates(ticker):
        if before is not None and day >= before:
            continue
        if after is not None and day <= after:
            continue
        out.append(load_transcript(ticker, day))
    return out


def persona_dir(ticker: str) -> Path:
    return config.PERSONAS_DIR / ticker.upper()


def load_personas(ticker: str) -> list[PersonaCard]:
    folder = persona_dir(ticker)
    if not folder.exists():
        return []
    cards: list[PersonaCard] = []
    for path in sorted(folder.glob("*.json")):
        card = PersonaCard.model_validate(_read_json(path))
        if not card.slug:
            card.slug = path.stem
        if not card.ticker:
            card.ticker = ticker.upper()
        cards.append(card)
    return cards


def save_persona(ticker: str, card: PersonaCard) -> Path:
    folder = persona_dir(ticker)
    folder.mkdir(parents=True, exist_ok=True)
    slug = card.slug or slugify_persona(card.firm, card.name)
    card.slug = slug
    card.ticker = ticker.upper()
    path = folder / f"{slug}.json"
    path.write_text(card.model_dump_json(indent=2), encoding="utf-8")
    return path


def slugify_persona(firm: str, name: str) -> str:
    last = name.strip().split()[-1] if name.strip() else "unknown"

    def _slug(value: str) -> str:
        out = []
        prev_dash = False
        for ch in value.lower():
            if ch.isalnum():
                out.append(ch)
                prev_dash = False
            elif not prev_dash:
                out.append("-")
                prev_dash = True
        return "".join(out).strip("-")

    return f"{_slug(firm)}-{_slug(last)}"


def load_holdout(ticker: str, call_date: date | str) -> Transcript:
    ticker = ticker.upper()
    day = call_date if isinstance(call_date, str) else call_date.isoformat()
    path = config.HOLDOUT_DIR / ticker / f"{day}.json"
    if not path.exists():
        raise FileNotFoundError(f"No holdout transcript for {ticker} {day}")
    return Transcript.model_validate(_read_json(path))


def load_holdouts(ticker: str) -> list[Transcript]:
    folder = config.HOLDOUT_DIR / ticker.upper()
    if not folder.exists():
        return []
    out: list[Transcript] = []
    for path in sorted(folder.glob("*.json")):
        out.append(Transcript.model_validate(_read_json(path)))
    return out


def sample_transcript(ticker: str | None = None) -> Transcript:
    """Public sample = latest NVIDIA holdout remarks (post-cutoff), else bundled sample."""
    wanted = (ticker or "NVDA").upper()
    sample_path = config.SAMPLES_DIR / "nvda-2026-05-20.json"
    if wanted == "NVDA" and sample_path.exists():
        return Transcript.model_validate(_read_json(sample_path))
    holdouts = load_holdouts(wanted)
    if holdouts:
        return holdouts[-1]
    tickers = [wanted] if ticker else list_tickers()
    if not tickers:
        raise FileNotFoundError("No bundled transcripts")
    dates = list_transcript_dates(tickers[0])
    if not dates:
        raise FileNotFoundError(f"No transcripts for {tickers[0]}")
    return load_transcript(tickers[0], dates[-1])
