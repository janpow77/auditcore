"""Regression zu den Befunden der Paketprüfung 0.1.0."""

import pytest

from auditcore_company_branch_research import (
    Branch,
    Evidence,
    Identity,
    assess,
    identity,
    matches_term,
    structured_identity,
)


def source(text: str) -> Evidence:
    return Evidence("https://example.org", "HTML", text)


@pytest.mark.parametrize("key", ["terms", "exclusions", "codes"])
def test_sequences(key: str) -> None:
    with pytest.raises(TypeError):
        Branch(**{"terms": ("x",), key: "Bio"})  # type: ignore[arg-type]


def test_shared_imprint() -> None:
    evidence = source(
        "Muster Holding GmbH, Sitz München. Tochtergesellschaft: Beispiel AG, Darmstadt."
    )
    assert identity("Muster Holding GmbH", "Darmstadt", evidence).ambiguous
    assert identity("Muster", "München", evidence).ambiguous
    assert identity("Muster GmbH", "Muehltal", source("Muster GmbH Mühltal")) == Identity(
        True, True
    )


@pytest.mark.parametrize(
    "text,term,hit",
    [
        ("RNA_Seq", "RNA", True),
        ("international", "internat", False),
        ("Mühltal", "Muehltal", True),
        ("Die STRASSE der BIOTECHNOLOGIE", "Straße", True),
        ("a ß mRNA:ße", "mRNA", True),
    ],
)
def test_wording(text: str, term: str, hit: bool) -> None:
    assert matches_term(term, text) == hit
    result = assess(Branch((term,)), "test", [source(text)])
    assert bool(result.matches) == hit
    if hit:
        assert result.passages[0][3] == text


def test_long_text() -> None:
    text = "ß " * 200 + "Straße" + " m" * 200
    assert assess(Branch(("strasse",)), "test", [source(text)]).passages[0][3] == text[200:-200]


@pytest.mark.parametrize("region", ["DE7*", "de7", "DE7 "])
def test_region(region: str) -> None:
    assert assess(Branch(("x",), region=region), "test", [], region=" de712 ").region_match


def test_graph() -> None:
    a = {"name": "A", "legalName": "A GmbH", "address": [{"addressLocality": "X"}]}
    b = {"name": "B", "address": {"addressLocality": "Y"}}
    for graph in [[a, b], {"@graph": [b, a]}]:
        assert structured_identity("A", "X", graph) == Identity(True, True)
        assert structured_identity("A", "Y", graph) == Identity(True, False)


@pytest.mark.parametrize(
    "code,version,status",
    [
        ("", "2008", "missing_code"),
        ("", "", "missing_version"),
        ("72", "2025", "different_version"),
        ("7xx", "2008", "invalid_code"),
        ("73", "2008", "unknown_code"),
        (" 72.11", "wz2008", "missing_section"),
    ],
)
def test_status(code: str, version: str, status: str) -> None:
    profile = Branch((), codes=(" m ",), version="WZ 2008")
    cat = frozenset({"M", "7211"})
    assert (
        assess(profile, "test", [], code=code, version=version, catalogue=cat).code_status == status
    )


def test_catalogue() -> None:
    profile = Branch((), codes=(" m ",), version="WZ 2008")
    assert assess(profile, "test", []).code_status == "missing_catalogue"
    with pytest.raises(ValueError):
        assess(profile, "test", [], catalogue=frozenset({"A"}))
    assert assess(
        profile, "test", [], version="2008", code=" m ", catalogue=frozenset({"M"})
    ).code_match
