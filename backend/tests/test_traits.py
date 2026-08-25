"""Unit tests for core.traits — pure logic, no LLM calls."""

from datetime import date

from core.schemas import PersonaCard, TerrainTraits
from core.traits import aggregate_personas, normalize_population, parse_score


def _persona(slug: str, qids: list[str], ticker: str = "NVDA") -> PersonaCard:
    return PersonaCard(
        name="Test Analyst",
        firm="Test Firm",
        slug=slug,
        ticker=ticker,
        question_ids=qids,
        last_seen=date(2025, 5, 28),
    )


def _score(qid: str, focus_class: str = "mechanical", edge: float = 5.0) -> dict:
    return {
        "question_id": qid,
        "focus_class": focus_class,
        "edge_score": edge,
        "rationale": "test",
    }


def _raw(focus: float, edge: float, n: int = 5) -> dict:
    return {"raw_focus": focus, "raw_edge": edge, "n_scored": n}


# --- normalize_population -------------------------------------------------


def test_normalize_symmetric_around_five():
    out = normalize_population({"a": _raw(2.0, 3.0), "b": _raw(8.0, 7.0)})
    assert out["a"].focus + out["b"].focus == 10.0
    assert out["a"].edge + out["b"].edge == 10.0
    # mean 5, pstdev 3 -> z = +-1 -> 5 +- 2
    assert out["a"].focus == 3.0
    assert out["b"].focus == 7.0


def test_normalize_outlier_clamps_to_bounds():
    raw = {f"s{i}": _raw(0.0, 10.0) for i in range(9)}
    raw["outlier"] = _raw(10.0, 0.0)  # z = 3 on focus, -3 on edge
    out = normalize_population(raw)
    assert out["outlier"].focus == 10.0
    assert out["outlier"].edge == 0.0


def test_normalize_constant_trait_maps_to_five():
    out = normalize_population({"a": _raw(4.0, 2.0), "b": _raw(4.0, 8.0)})
    assert out["a"].focus == 5.0
    assert out["b"].focus == 5.0
    # non-constant trait still spreads
    assert out["a"].edge != out["b"].edge


def test_normalize_population_of_one_maps_to_five():
    out = normalize_population({"solo": _raw(9.0, 1.0, n=6)})
    assert out["solo"].focus == 5.0
    assert out["solo"].edge == 5.0
    assert out["solo"].raw_focus == 9.0
    assert out["solo"].n_scored == 6


# --- aggregate_personas ---------------------------------------------------


def test_aggregate_excludes_below_min_questions():
    scores = {f"q{i}": _score(f"q{i}") for i in range(3)}
    out = aggregate_personas(scores, [_persona("thin", ["q0", "q1", "q2"])], min_questions=4)
    assert ("NVDA", "thin") not in out


def test_aggregate_mixed_focus_mean():
    scores = {
        "q0": _score("q0", "mechanical", 2.0),
        "q1": _score("q1", "mechanical", 4.0),
        "q2": _score("q2", "strategic", 6.0),
        "q3": _score("q3", "strategic", 8.0),
    }
    out = aggregate_personas(scores, [_persona("mix", ["q0", "q1", "q2", "q3"])])
    assert out[("NVDA", "mix")]["raw_focus"] == 5.0  # 2 mech (0) + 2 strat (10)
    assert out[("NVDA", "mix")]["raw_edge"] == 5.0  # mean of 2,4,6,8
    assert out[("NVDA", "mix")]["n_scored"] == 4


def test_aggregate_missing_qids_do_not_count():
    scores = {f"q{i}": _score(f"q{i}", "strategic", 6.0) for i in range(4)}
    out = aggregate_personas(
        scores, [_persona("gaps", ["q0", "q1", "q2", "q3", "q-missing"])]
    )
    assert out[("NVDA", "gaps")]["n_scored"] == 4
    assert out[("NVDA", "gaps")]["raw_focus"] == 10.0


def test_aggregate_same_slug_across_tickers_does_not_collide():
    scores = {f"n{i}": _score(f"n{i}", "mechanical", 2.0) for i in range(4)}
    scores |= {f"t{i}": _score(f"t{i}", "strategic", 8.0) for i in range(4)}
    out = aggregate_personas(
        scores,
        [
            _persona("bernstein-desk", ["n0", "n1", "n2", "n3"], ticker="NVDA"),
            _persona("bernstein-desk", ["t0", "t1", "t2", "t3"], ticker="TSLA"),
        ],
    )
    assert out[("NVDA", "bernstein-desk")]["raw_focus"] == 0.0
    assert out[("TSLA", "bernstein-desk")]["raw_focus"] == 10.0


# --- parse_score ----------------------------------------------------------


def test_parse_score_clamps_edge():
    parsed = parse_score(
        {"focus_class": "mechanical", "edge_score": 14, "rationale": "x"}, "q1"
    )
    assert parsed is not None
    assert parsed["edge_score"] == 10.0
    assert parsed["question_id"] == "q1"


def test_parse_score_rejects_bad_focus_class():
    assert parse_score({"focus_class": "vibes", "edge_score": 5}, "q1") is None


def test_parse_score_rejects_missing_fields():
    assert parse_score({"edge_score": 5}, "q1") is None
    assert parse_score({"focus_class": "strategic"}, "q1") is None
    assert parse_score({}, "q1") is None


# --- TerrainTraits round-trip ---------------------------------------------


def test_terrain_round_trip_through_persona_card():
    card = _persona("rt", ["q0"])
    card.terrain = TerrainTraits(
        focus=7.25, edge=3.5, raw_focus=8.0, raw_edge=2.75, n_scored=5
    )
    revived = PersonaCard.model_validate_json(card.model_dump_json())
    assert revived.terrain is not None
    assert revived.terrain.focus == 7.25
    assert revived.terrain.n_scored == 5


def test_persona_card_without_terrain_still_validates():
    # Back-compat with existing on-disk cards that lack the field entirely.
    payload = _persona("legacy", []).model_dump(exclude={"terrain"})
    card = PersonaCard.model_validate(payload)
    assert card.terrain is None
