import numpy as np
import pytest

from core.aggregate import _greedy_clusters, aggregate_questions
from core.llm import FixtureLLM
from core.schemas import SimulatedQuestion


class VectorLLM:
    fixture_mode = True

    def __init__(self, mapping: dict[str, np.ndarray]):
        self.mapping = mapping

    async def chat_json(self, *args, **kwargs):
        raise AssertionError("chat should not be called")

    async def embed(self, texts: list[str]) -> np.ndarray:
        return np.stack([self.mapping[t] for t in texts])


@pytest.mark.asyncio
async def test_similar_questions_cluster_together():
    a = np.array([1.0, 0.0, 0.0])
    b = np.array([0.99, 0.1, 0.0])
    b = b / np.linalg.norm(b)
    c = np.array([0.0, 0.0, 1.0])
    texts = {
        "How durable is gross margin?": a,
        "Is the gross margin improvement durable?": b,
        "What is the China tariff residual?": c,
    }
    qs = [
        SimulatedQuestion(text=t, rationale="r", tone="neutral", seed=i)
        for i, t in enumerate(texts)
    ]
    out = await aggregate_questions(qs, seeds=3, client=VectorLLM(texts), threshold=0.82, top_k=3)
    assert len(out) == 2
    # Larger cluster first.
    assert out[0].cluster_size == 2
    assert out[0].confidence == pytest.approx(2 / 3)
    assert out[1].cluster_size == 1
    assert out[1].confidence == pytest.approx(1 / 3)


def test_greedy_clusters_respect_threshold():
    vecs = np.array(
        [
            [1.0, 0.0],
            [1.0, 0.0],
            [0.0, 1.0],
        ],
        dtype=np.float64,
    )
    clusters = _greedy_clusters(vecs, threshold=0.82)
    assert sorted(len(c) for c in clusters) == [1, 2]


@pytest.mark.asyncio
async def test_aggregate_empty():
    assert await aggregate_questions([], seeds=3, client=FixtureLLM()) == []
