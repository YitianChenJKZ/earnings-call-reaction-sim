"""Deterministic document → text and topic chunks (no LLM)."""

from __future__ import annotations

import io
import re


def extract_document(filename: str, data: bytes) -> str:
    name = (filename or "upload.txt").lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        pages = [(p.extract_text() or "") for p in reader.pages]
        text = "\n\n".join(pages)
    else:
        text = data.decode("utf-8", errors="replace")
    text = text.replace("\x00", " ").replace("\r\n", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 80:
        raise ValueError("Document is too short to simulate a call from.")
    return text


def topic_chunks(text: str, target: int = 900, max_chunks: int = 12) -> list[str]:
    """Split prepared remarks into roughly target-sized topic blocks."""
    paras = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    if not paras:
        paras = [text.strip()]
    chunks: list[str] = []
    buf = ""
    for p in paras:
        if buf and len(buf) + len(p) > target:
            chunks.append(buf.strip())
            buf = p
        else:
            buf = f"{buf}\n\n{p}".strip() if buf else p
    if buf:
        chunks.append(buf.strip())
    if len(chunks) > max_chunks:
        # Merge overflow into the last kept chunk rather than silently drop.
        head, tail = chunks[: max_chunks - 1], chunks[max_chunks - 1 :]
        chunks = head + ["\n\n".join(tail)]
    return chunks
