from datetime import date

import pytest

from core.evaluate import LeakageError, _asker_match, assert_no_leakage, score
from core.llm import FixtureLLM


def test_leakage_guard_raises_on_or_before_cutoff():
    cutoff = date(2026, 2, 16)
    with pytest.raises(LeakageError, match="leakage"):
        assert_no_leakage(date(2026, 2, 16), cutoff=cutoff)
    with pytest.raises(LeakageError):
        assert_no_leakage(date(2026, 1, 28), cutoff=cutoff)
    assert assert_no_leakage(date(2026, 5, 20), cutoff=cutoff) is None


def test_asker_match_last_name():
    assert _asker_match("C.J. Muse", "Muse")
    assert _asker_match("C.J. Muse, Cantor", "C.J. Muse")
    assert not _asker_match("C.J. Muse", "Joe Moore")


async def test_score_perfect_overlap():
    client = FixtureLLM()
    sim = [("C.J. Muse", "How durable is the margin print?")]
    real = [("C.J. Muse", "How durable is the margin print?")]
    m = await score(sim, real, client=client, threshold=0.55)
    assert m.coverage == 1.0
    assert m.precision == 1.0
    assert m.attribution == 1.0
