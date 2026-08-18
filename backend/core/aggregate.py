"""Cluster per-analyst seeded questions by embedding cosine similarity."""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from core.llm import LLMClient, cosine, get_llm
from core.schemas import CanonicalQuestion, SimulatedQuestion
import config


async def aggregate_questions(
    questions: list[SimulatedQuestion],
    seeds: int,
    *,
    client: LLMClient | None = None,
    threshold: float | None = None,
    top_k: int = 3,
) -> list[CanonicalQuestion]:
    """Cluster questions, rank by frequency, emit top_k canonical questions.

    Confidence = cluster_size / seeds. A question that appeared in every seed
    therefore has confidence 1.0 even if seeds produced extra variants.
    """
    if not questions:
        return []
    client = client or get_llm()
    threshold = config.AGGREGATE_SIMILARITY_THRESHOLD if threshold is None else threshold
    texts = [q.text for q in questions]
    embeddings = await client.embed(texts)
    clusters = _greedy_clusters(embeddings, threshold)

    ranked: list[tuple[int, CanonicalQuestion]] = []
    for members in clusters:
        cluster_qs = [questions[i] for i in members]
        centroid = embeddings[members].mean(axis=0)
        # Canonical = closest to centroid.
        best_i = members[int(np.argmax([cosine(embeddings[i], centroid) for i in members]))]
        canonical = questions[best_i]
        tone_votes: dict[str, int] = defaultdict(int)
        for q in cluster_qs:
            tone_votes[q.tone] += 1
        tone = max(tone_votes.items(), key=lambda kv: kv[1])[0]
        rationale = canonical.rationale
        ranked.append(
            (
                len(members),
                CanonicalQuestion(
                    text=canonical.text,
                    rationale=rationale,
                    tone=tone,  # type: ignore[arg-type]
                    confidence=min(1.0, len(members) / max(seeds, 1)),
                    cluster_size=len(members),
                    variants=[q.text for q in cluster_qs if q.text != canonical.text],
                ),
            )
        )
    ranked.sort(key=lambda pair: (-pair[0], -pair[1].confidence, pair[1].text))
    return [card for _, card in ranked[:top_k]]


def _greedy_clusters(embeddings: np.ndarray, threshold: float) -> list[list[int]]:
    """Assign each vector to the first cluster whose centroid cosine ≥ threshold."""
    clusters: list[list[int]] = []
    centroids: list[np.ndarray] = []
    for i in range(len(embeddings)):
        placed = False
        for c_idx, centroid in enumerate(centroids):
            if cosine(embeddings[i], centroid) >= threshold:
                clusters[c_idx].append(i)
                centroids[c_idx] = embeddings[clusters[c_idx]].mean(axis=0)
                placed = True
                break
        if not placed:
            clusters.append([i])
            centroids.append(embeddings[i].copy())
    return clusters
