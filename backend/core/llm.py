"""OpenAI chat + embeddings with bounded concurrency, backoff, token accounting.

When OPENAI_API_KEY is missing (or FIXTURE_MODE=1), a deterministic fixture
client is used so the demo, tests, and eval notebook run without a live key.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import random
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np

import config


class QuotaExceeded(RuntimeError):
    pass


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, prompt: int, completion: int) -> None:
        self.prompt_tokens += int(prompt or 0)
        self.completion_tokens += int(completion or 0)


@dataclass
class RunBudget:
    ceiling: int
    usage: TokenUsage = field(default_factory=TokenUsage)

    def remaining(self) -> int:
        return self.ceiling - self.usage.total_tokens

    def charge(self, prompt: int, completion: int) -> None:
        self.usage.add(prompt, completion)
        if self.usage.total_tokens > self.ceiling:
            raise QuotaExceeded(
                f"Per-run token ceiling ({self.ceiling}) exceeded "
                f"({self.usage.total_tokens} used)."
            )


class LLMClient(Protocol):
    fixture_mode: bool

    async def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        model: str,
        temperature: float,
        budget: RunBudget | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        ...

    async def embed(self, texts: list[str]) -> np.ndarray:
        ...


def _hash_vec(text: str, dim: int = 64) -> np.ndarray:
    """Deterministic lexical-ish vector for tests and fixture mode.

    Not a substitute for OpenAI embeddings in published eval — results.md
    labels the embedder when fixture mode is on.
    """
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    vec = np.zeros(dim, dtype=np.float64)
    for tok in tokens:
        digest = hashlib.sha256(tok.encode()).digest()
        idx = int.from_bytes(digest[:2], "little") % dim
        sign = 1.0 if digest[2] % 2 == 0 else -1.0
        vec[idx] += sign
    # Mix in a few character-ngrams so paraphrases share mass.
    compact = "".join(tokens)
    for i in range(0, max(0, len(compact) - 2), 3):
        gram = compact[i : i + 3]
        digest = hashlib.md5(gram.encode()).digest()
        idx = int.from_bytes(digest[:2], "little") % dim
        vec[idx] += 0.35
    norm = np.linalg.norm(vec)
    if norm == 0:
        return vec
    return vec / norm


_STOP = {
    "the", "and", "for", "that", "with", "this", "from", "what", "how", "should",
    "would", "about", "your", "you", "are", "was", "were", "have", "has", "had",
    "not", "but", "our", "their", "them", "they", "into", "over", "than", "then",
    "just", "like", "can", "could", "will", "versus", "vs", "into",
}


def _tfidf_matrix(texts: list[str]) -> np.ndarray:
    """Batch TF-IDF so fixture eval measures lexical overlap, not hash collisions."""
    docs = [[t for t in re.findall(r"[a-z0-9]+", x.lower()) if t not in _STOP and len(t) > 2] for x in texts]
    vocab: dict[str, int] = {}
    for doc in docs:
        for tok in doc:
            if tok not in vocab:
                vocab[tok] = len(vocab)
    if not vocab:
        return np.zeros((len(texts), 8), dtype=np.float64)
    n, v = len(texts), len(vocab)
    tf = np.zeros((n, v), dtype=np.float64)
    for i, doc in enumerate(docs):
        for tok in doc:
            tf[i, vocab[tok]] += 1
        if doc:
            tf[i] /= len(doc)
    df = (tf > 0).sum(axis=0)
    idf = np.log((1 + n) / (1 + df)) + 1.0
    mat = tf * idf
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)


class FixtureLLM:
    """Offline stand-in used by tests and local demo when no API key is set."""

    fixture_mode = True

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    async def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        model: str,
        temperature: float,
        budget: RunBudget | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        prompt = "\n".join(m.get("content", "") for m in messages)
        # Cheap token estimate so quotas still exercise.
        est = max(1, len(prompt) // 4)
        completion_est = min(400, max_tokens or 400)
        if budget is not None:
            budget.charge(est, completion_est)

        lowered = prompt.lower()
        if "classify one sell-side analyst question" in lowered:
            user = next(
                (m.get("content", "") for m in reversed(messages) if m.get("role") == "user"),
                prompt,
            )
            return _fixture_trait_score(user)
        if "produce a persona card" in lowered:
            return _fixture_persona(prompt)
        if "segment" in lowered and "prepared_remarks" in lowered:
            return _fixture_segment(prompt)
        if "list 15 likely questions" in lowered or "list fifteen" in lowered:
            return _fixture_single_shot(prompt)
        return _fixture_questions(prompt, temperature)

    async def embed(self, texts: list[str]) -> np.ndarray:
        return _tfidf_matrix(texts)


def _extract(prompt: str, label: str) -> str:
    marker = f"{label}:"
    idx = prompt.lower().find(marker.lower())
    if idx < 0:
        return ""
    rest = prompt[idx + len(marker) :]
    return rest.split("\n", 1)[0].strip().strip('"')


def _rotate(items: list[str], n: int) -> list[str]:
    if not items:
        return items
    k = n % len(items)
    return items[k:] + items[:k]


def _fixture_questions(prompt: str, temperature: float) -> dict[str, Any]:
    name = _extract(prompt, "Name") or _extract(prompt, "Analyst") or "Analyst"
    firm = _extract(prompt, "Firm") or "Sell-side"
    focus = _extract(prompt, "Coverage focus") or _extract(prompt, "coverage_focus")
    style = _extract(prompt, "Question style") or "direct"
    # Coverage focus only — never splice retrieved history. Those lines often
    # still carry "Name -- Firm -- Analyst" chrome from the source transcript.
    concerns = [c.strip() for c in focus.split(",") if len(c.strip()) > 3] if focus else []
    if not concerns:
        concerns = [
            "gross margin trajectory",
            "competitive pricing",
            "forward guidance credibility",
        ]
    remarks_idx = prompt.lower().rfind("prepared remarks")
    remarks = prompt[remarks_idx:] if remarks_idx >= 0 else prompt[-1200:]
    keywords = re.findall(
        r"\b(margin|guidance|tariff|china|hyperscaler|software|inventory|utilization|capex|booking|backlog|pricing|mix|attach|buyback)\b",
        remarks.lower(),
    )
    keywords = list(dict.fromkeys(keywords)) or ["margin"]
    tones = ["skeptical", "neutral", "pressing", "positive"]
    offset = int.from_bytes(hashlib.sha256(f"{name}|{firm}|{temperature}".encode()).digest()[:8], "big")
    templates = _rotate(
        [
            "How should we think about {c} as {k} develops over the next two quarters?",
            "What would cause you to miss the {k} setup you laid out, particularly around {c}?",
            "Can you quantify the {k} impact on {c} versus what was in the prepared remarks?",
            "Is the {k} print on {c} a run-rate you would underwrite, or a one-quarter mix effect?",
            "Walk us from this {k} number to what it implies for {c} into year-end.",
            "What is the sensitivity of {c} if {k} comes in 200 bps lighter than this quarter?",
        ],
        offset,
    )
    leads = _rotate(
        [
            "On {focus}, how durable is the {k} print you just posted?",
            "On {focus}, what has to go right for this {k} setup to hold?",
            "On {focus}, where is the {k} beat coming from versus last quarter?",
            "On {focus}, how much of the {k} print is mix versus price?",
            "On {focus}, can you bridge the {k} number to the guide you just gave?",
            "On {focus}, what would make you less confident in this {k} trajectory?",
            "On {focus}, is this {k} print the new baseline or an over-earn?",
            "On {focus}, how should we haircut the {k} result for seasonality?",
        ],
        offset >> 8,
    )
    concerns = _rotate(concerns, offset >> 16)
    keywords = _rotate(keywords, offset >> 24)
    questions = []
    while len(questions) < 3:
        i = len(questions)
        c = concerns[i % len(concerns)]
        k = keywords[i % len(keywords)]
        if focus and i == 0:
            text = leads[0].format(focus=focus.split(",")[0].strip(), k=k)
        else:
            text = templates[i % len(templates)].format(c=c, k=k)
        questions.append(
            {
                "text": text,
                "rationale": f"{name} ({firm}) historically hammers {c}; style is {style or 'direct'}.",
                "tone": tones[(i + offset) % len(tones)],
            }
        )
    adjectives = ["numeric", "skeptical", "direct"]
    sentiment = float(4 + (offset % 5))
    return {
        "questions": [q["text"] for q in questions[:3]],
        "sentiment": sentiment,
        "adjectives": adjectives,
    }


def _fixture_single_shot(prompt: str) -> dict[str, Any]:
    topics = [
        "gross margin",
        "organic growth",
        "China exposure",
        "tariff pass-through",
        "data-center robotics demand",
        "software attach rate",
        "inventory days",
        "capex intensity",
        "competitive wins versus incumbents",
        "guidance conservatism",
        "free cash flow conversion",
        "pricing versus volume",
        "lead times",
        "services mix",
        "utilization of manufacturing",
    ]
    return {
        "questions": [
            {
                "text": f"What is the outlook for {t} relative to the prepared remarks?",
                "rationale": "Generic single-shot prompt.",
                "tone": "neutral",
            }
            for t in topics
        ]
    }


def _fixture_trait_score(user_prompt: str) -> dict[str, Any]:
    """Deterministic keyword heuristic for trait classification (fixture mode)."""
    qid_match = re.search(r"question_id:\s*(\S+)", user_prompt)
    qid = qid_match.group(1) if qid_match else "unknown"
    text_idx = user_prompt.find("question_text:")
    text = user_prompt[text_idx + len("question_text:") :] if text_idx >= 0 else user_prompt
    lowered = text.lower().strip()
    mechanical_kw = ("margin", "guide", "guidance", "opex", "buyback", "gross", "segment mix")
    focus_class = "mechanical" if any(k in lowered for k in mechanical_kw) else "strategic"
    challenge_kw = ("why should we believe", "versus", " vs ", "competitor", "missed", "contradict")
    if any(k in lowered for k in challenge_kw):
        edge = 7.0
    elif lowered.startswith(("thanks", "thank you", "congrat")) or "congrat" in lowered[:120]:
        edge = 2.0
    elif "?" in lowered:
        edge = 4.0
    else:
        edge = 5.0
    return {
        "question_id": qid,
        "focus_class": focus_class,
        "edge_score": edge,
        "rationale": "fixture keyword heuristic",
    }


def _fixture_persona(prompt: str) -> dict[str, Any]:
    name = _extract(prompt, "Name") or "Analyst"
    firm = _extract(prompt, "Firm") or "Firm"
    questions = re.findall(r"Q\d+:\s*(.+)", prompt)
    concerns = []
    for q in questions[:4]:
        words = [w for w in re.findall(r"[A-Za-z]{4,}", q) if w.lower() not in {"what", "about", "from", "that", "this", "have", "with"}]
        if words:
            concerns.append(" ".join(words[:6]).lower())
    if not concerns:
        concerns = ["margins", "guidance", "competition"]
    return {
        "name": name,
        "firm": firm,
        "coverage_focus": ", ".join(concerns[:3]),
        "question_style": "direct, numbers-first, follows up on misses",
        "recurring_concerns": concerns[:5],
        "example_questions": questions[:3] or [
            "Can you unpack the margin bridge?",
            "How much of guidance is mix versus price?",
        ],
        "persona_card": (
            f"{name} at {firm} focuses on {', '.join(concerns[:2]) or 'coverage'}. "
            "Claims are limited to the listed historical questions."
        ),
    }


def _fixture_segment(prompt: str) -> dict[str, Any]:
    # Used only when ingest is run without a key; scripts also have a regex parser.
    return {
        "ticker": "ACME",
        "call_date": "2026-07-29",
        "quarter": "Q2 2026",
        "prepared_remarks": "Prepared remarks were not fully recovered in fixture mode.",
        "qa": [],
        "source": "manual-paste",
        "source_url": None,
    }


class OpenAILLM:
    fixture_mode = False

    def __init__(self) -> None:
        from openai import AsyncOpenAI

        self._client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)
        self._sem = asyncio.Semaphore(config.MAX_CONCURRENCY)

    async def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        model: str,
        temperature: float,
        budget: RunBudget | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        delay = 1.0
        last_err: Exception | None = None
        for _attempt in range(6):
            try:
                kwargs: dict[str, Any] = {
                    "model": model,
                    "messages": messages,
                    "response_format": {"type": "json_object"},
                }
                if max_tokens:
                    if str(model).startswith("gpt-5"):
                        kwargs["max_completion_tokens"] = max_tokens
                    else:
                        kwargs["max_tokens"] = max_tokens
                # GPT-5.6 reasoning models reject non-default temperature; vary via prompt seed instead.
                if str(model).startswith("gpt-5"):
                    kwargs["reasoning_effort"] = config.MODEL_REASONING_EFFORT
                else:
                    kwargs["temperature"] = temperature
                try:
                    async with self._sem:
                        resp = await self._client.chat.completions.create(**kwargs)
                except TypeError:
                    effort = kwargs.pop("reasoning_effort", None)
                    if effort:
                        kwargs["extra_body"] = {"reasoning_effort": effort}
                    async with self._sem:
                        resp = await self._client.chat.completions.create(**kwargs)
                usage = resp.usage
                prompt_toks = int(getattr(usage, "prompt_tokens", 0) or 0)
                completion_toks = int(getattr(usage, "completion_tokens", 0) or 0)
                if budget is not None:
                    budget.charge(prompt_toks, completion_toks)
                content = resp.choices[0].message.content or "{}"
                return json.loads(content)
            except Exception as exc:  # noqa: BLE001 — inspect status then re-raise
                last_err = exc
                status = getattr(exc, "status_code", None) or getattr(
                    getattr(exc, "response", None), "status_code", None
                )
                if status == 429 or "rate" in type(exc).__name__.lower():
                    await asyncio.sleep(delay + random.random() * 0.25)
                    delay *= 2
                    continue
                raise
        raise RuntimeError(f"OpenAI chat failed after retries: {last_err}")

    async def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, 1536), dtype=np.float64)
        delay = 1.0
        last_err: Exception | None = None
        for _attempt in range(6):
            try:
                async with self._sem:
                    resp = await self._client.embeddings.create(
                        model=config.MODEL_EMBED, input=texts
                    )
                vecs = [np.array(item.embedding, dtype=np.float64) for item in resp.data]
                return np.stack(vecs, axis=0)
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                status = getattr(exc, "status_code", None)
                if status == 429:
                    await asyncio.sleep(delay)
                    delay *= 2
                    continue
                raise
        raise RuntimeError(f"OpenAI embeddings failed after retries: {last_err}")


def get_llm() -> LLMClient:
    if config.FIXTURE_MODE:
        return FixtureLLM()
    if not config.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY missing and FIXTURE_MODE is off")
    return OpenAILLM()
