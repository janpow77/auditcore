import pytest

from auditcore_company_branch_research import (
    Branch,
    Evidence,
    Identity,
    assess,
    identity,
    structured_identity,
)


def test_location_and_legal_name() -> None:
    source = Evidence("https://example.org/imprint", "DOM", "Test-GmbH · Gießen")
    assert identity("TEST GmbH", "GIESSEN", source) == Identity(True, True)
    assert identity("Test", "Essen", source) == Identity(True, False)
    assert not identity("", "", source).name
    assert len(source.digest) == 64


def test_structured_evidence() -> None:
    adr = {"addressLocality": "A"}
    company = {"name": "Muster", "address": adr}
    assert structured_identity("Muster", "A", {"mainEntity": company}) == Identity(True, True)
    assert structured_identity("Muster", "B", company) == Identity(True, False)
    for partial in [[], {}, {"mainEntity": []}, {"address": adr}, {"name": "Muster"}]:
        assert structured_identity("Muster", "A", partial) is None


def test_separate_fields_never_suppress_a_row() -> None:
    profile = Branch(("RNA", "Genom"), ("Labor",), region="DE7")
    evidence = Evidence("https://example.org/a", "HTML", "Labor ohne eigene RNA-Entwicklung")
    record = assess(profile, "abc", [evidence], region="DE71")
    assert record.region_match and record.matches == ("RNA",) and record.warnings == ("Labor",)
    assert "ohne" in record.passages[0][3]
    assert assess(profile, "abc", []).profile_id == "abc"
    assert not assess(profile, "abc", [Evidence("https://example.org", "DOM", "internat")]).matches


def test_vintage_and_prefix() -> None:
    profile = Branch((), version="WZ 2008", codes=("72.11",))

    def match(raw: str, version: str) -> bool | None:
        return assess(
            profile,
            "id",
            [],
            code=raw,
            version=version,
            catalogue=frozenset({"7211", "72110", "7219"}),
        ).code_match

    assert match("72.11.0", "WZ 2008") is True
    assert match("7219", "WZ 2008") is False
    assert match("7211", "WZ 2025") is None
    assert match("7211X", "WZ 2008") is None
    assert match("72113", "WZ 2008") is None


def test_validation() -> None:
    with pytest.raises(ValueError):
        Evidence("file:///tmp/x", "HTML", "")
    with pytest.raises(ValueError):
        Branch(())
    with pytest.raises(ValueError):
        Branch(("x",), codes=("72",))
    with pytest.raises(ValueError):
        Branch(("x",), version="WZ 2008", codes=("72x",))
    with pytest.raises(ValueError):
        assess(Branch(("x",)), "", [])


def test_conflict_and_repeated_methods() -> None:
    branch = Branch(("RNA", "RNA"), ("Routinediagnostik",), region="DE7")
    evidence = [
        Evidence("https://example.org/a", method, "RNA in der Routinediagnostik")
        for method in ("DOM", "HTML")
    ]
    review = assess(branch, "a", evidence, region="DE1")
    assert not review.region_match
    assert len(review.passages) == 4 and review.matches == ("RNA",)
    assert review.warnings == ("Routinediagnostik",)
    assert (
        structured_identity("Muster", "A", {"name": " ", "address": {"addressLocality": "A"}})
        is None
    )
    with pytest.raises(ValueError):
        Branch((" ",))
    with pytest.raises(ValueError):
        assess(
            Branch((), version="WZ 2025", codes=("72.11",)),
            "x",
            [],
            code="72.10",
            version="WZ 2025",
            catalogue=frozenset({"7210"}),
        )


def test_section_requires_vintage_mapping() -> None:
    profile = Branch((), version="WZ 2008", codes=("M",))

    def match(sections: dict[str, tuple[str, ...]] | None) -> bool | None:
        return assess(
            profile,
            "a",
            [],
            version="WZ 2008",
            code="72.11",
            catalogue=frozenset({"M", "7211"}),
            sections=sections,
        ).code_match

    assert match(None) is None
    assert match({"M": ("72",)}) is True
    assert match({"M": ("73",)}) is False


def test_character_expanding_to_several_words() -> None:
    text = Evidence("https://example.org", "HTML", "\ufdfa Biotechnology")
    assert assess(Branch(("Biotechnology",)), "test", [text]).matches
