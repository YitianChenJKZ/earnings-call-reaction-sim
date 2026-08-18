from datetime import date

import pytest

from core.evaluate import LeakageError, _asker_match, assert_no_leakage, score
from core.llm import FixtureLLM
import config


def test_leakage_guard_raises_on_or_before_cutoff():
    cutoff = date(2023, 10, 1)
    with pytest.raises(LeakageError, match="leakage"):
        assert_no_leakage(date(2023, 10, 1), cutoff=cutoff)
    with pytest.raises(LeakageError):
        assert_no_leakage(date(2022, 1, 1), cutoff=cutoff)


def test_terra_cutoff_refuses_pre_cutoff_acme_call():
    cutoff = date(2026, 2, 16)
    with pytest.raises(LeakageError):
        assert_no_leakage(date(2026, 1, 28), cutoff=cutoff)
    with pytest.raises(LeakageError):
        assert_no_leakage(date(2026, 2, 16), cutoff=cutoff)
    assert assert_no_leakage(date(2026, 4, 29), cutoff=cutoff) is None


def test_asker_match_last_name():
    assert _asker_match("Sarah Chen", "Chen")
    assert _asker_match("Sarah Chen, Goldman", "Sarah Chen")
    assert not _asker_match("Sarah Chen", "Marcus Webb")


@pytest.mark.asyncio
async def test_score_perfect_overlap():
    client = FixtureLLM()
    sim = [("Sarah Chen", "How durable is the margin print?")]
    real = [("Sarah Chen", "How durable is the margin print?")]
    m = await score(sim, real, client=client, threshold=0.80)
    assert m.coverage == 1.0
    assert m.precision == 1.0
    assert m.attribution == 1.0


@pytest.mark.asyncio
async def test_score_no_overlap_is_honest_zero():
    client = FixtureLLM()
    sim = [("A", "zzz-unique-token-alpha-bridge-zzzz")]
    real = [("B", "qqq-unique-token-omega-plank-qqqq")]
    m = await score(sim, real, client=client, threshold=0.99)
    assert m.coverage == 0.0
    assert m.precision == 0.0
