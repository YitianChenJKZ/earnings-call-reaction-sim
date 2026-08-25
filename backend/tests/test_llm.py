from core.llm import _fixture_questions


def _prompt(name: str, firm: str) -> str:
    return (
        f"Name: {name}\n"
        f"Firm: {firm}\n"
        "Coverage focus: inference / data center\n"
        "Question style: numeric\n\n"
        "Prepared remarks:\n"
        "Gross margin expanded. Guidance raised. Hyperscaler capex remains strong.\n"
    )


def test_fixture_questions_are_deterministic():
    a = _fixture_questions(_prompt("C.J. Muse", "Cantor Fitzgerald"), 0.2)
    b = _fixture_questions(_prompt("C.J. Muse", "Cantor Fitzgerald"), 0.2)
    assert a["questions"] == b["questions"]


def test_fixture_questions_differ_across_personas_with_same_focus():
    desk = [
        ("C.J. Muse", "Cantor Fitzgerald"),
        ("Joe Moore", "Morgan Stanley"),
        ("Vivek Arya", "Bank of America"),
        ("Timothy Arcuri", "UBS"),
        ("Toshiya Hari", "Goldman Sachs"),
        ("Aaron Rakers", "Wells Fargo"),
        ("Matt Ramsay", "Cowen"),
        ("Ben Reitzes", "Melius"),
    ]
    triples = [
        tuple(_fixture_questions(_prompt(name, firm), 0.2)["questions"]) for name, firm in desk
    ]
    assert len(set(triples)) == len(triples)
