from core.cache import document_key


def _key(**overrides):
    base = dict(
        ticker="NVDA",
        remarks="Data center revenue was thirty-five billion.",
        grounded=True,
        model="gpt-5.6-sol",
        persona_slugs=["cantor-fitzgerald-muse", "jpmorgan-moore"],
        fixture=False,
    )
    base.update(overrides)
    return document_key(
        base["ticker"],
        base["remarks"],
        grounded=base["grounded"],
        model=base["model"],
        persona_slugs=base["persona_slugs"],
        fixture=base["fixture"],
    )


def test_document_key_includes_fixture_mode():
    live = _key(fixture=False)
    canned = _key(fixture=True)
    assert live != canned
    assert len(live) == 64


def test_document_key_stable_for_same_inputs():
    assert _key() == _key()


def test_document_key_changes_with_remarks():
    assert _key(remarks="A") != _key(remarks="B")
