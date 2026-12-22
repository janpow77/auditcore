"""Branchenprofile, WZ-Grenzfälle und lokale Adapter."""

import json
from importlib.resources import files

import pytest

from auditcore_company_branch_research import Branch, assess
from auditcore_company_branch_research.profiles import load_candidates, load_profile


def profile(key: str) -> dict[str, object]:
    payload = files("auditcore_company_branch_research").joinpath("data").joinpath(key + ".json")
    return dict(json.loads(payload.read_text(encoding="utf-8")))


@pytest.mark.parametrize("bad", ["72.1.1", "72.110", "7.211"])
def test_wz_syntax(bad: str) -> None:
    with pytest.raises(ValueError):
        Branch((), codes=(bad,), version="2008")
    branch = Branch((), codes=("72.11",), version="2008")
    result = assess(
        branch, "test", [], code=bad, version="2008", catalogue=frozenset({"7211", "72110"})
    )
    assert result.code_status == "invalid_code"


@pytest.mark.parametrize(
    "key,term,code,warning",
    [
        ("biotech", "Biotechnology", "72.10.1", "Brauerei"),
        ("medtech", "medical device", "26.60", "Sanitätshaus"),
    ],
)
def test_examples(key: str, term: str, code: str, warning: str) -> None:
    branch = load_profile(profile(key))
    assert term in branch.terms and warning in branch.exclusions
    assert code in branch.codes and "71.20" in branch.codes
    assert branch.version == "WZ 2025"


@pytest.mark.parametrize("adapter", ["foerderung", "verzeichnis"])
def test_rows(adapter: str) -> None:
    base: dict[str, object] = {
        "Name": " A ",
        "NUTS": " de712 ",
        "Quelle": " https://example.org ",
        "Prüfstatus": "Freigegeben",
    }
    rows: list[dict[str, object]] = [
        base,
        {**base, "Betrag": 0, "Projekt": "X", "Betragsart": "EU"},
        {**base, "NUTS": "DE1"},
    ]
    result = load_candidates(iter(rows), adapter=adapter, region="DE7*", profile=profile("biotech"))
    assert len(result) == 2 and result[0]["Betrag"] is None and result[1]["Betrag"] == 0
    assert result[0]["Quelle"] == "https://example.org" and result[0]["NUTS"] == "DE712"
    assert result[0]["Name"] == "A" and result[0]["Adapter"] == adapter
    assert result[0]["Prüfstatus"] == "Offen" and result[1]["Betragsart"] == "EU"
    assert result[0]["Branche"] == "biotech" and result[1]["Projekt"] == "X"


def test_another_profile() -> None:
    custom = {"id": "test", "version": "2", "begriffe": ["test"], "region": "DE7"}
    row = {"Name": "A", "Quelle": "Verzeichnis", "NUTS": "DE712"}
    result = [
        load_candidates([row], adapter="verzeichnis", region="", profile=p)[0]
        for p in (custom, profile("biotech"))
    ]
    assert [r["Branche"] for r in result] == ["test", "biotech"]


@pytest.mark.parametrize(
    "field,value",
    [("regeln", {}), ("synonyme", "foo"), ("wz_ausschluss", ["7.211"]), ("begriffe", "ABC")],
)
def test_invalid_profile(field: str, value: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        load_profile({**profile("biotech"), field: value})


@pytest.mark.parametrize(
    "field,value",
    [
        ("Quelle", "http://example.org"),
        ("Quelle", ""),
        ("Name", ""),
        ("NUTS", "!"),
        ("Quelle", "https://user:pw@example.org"),
    ],
)
def test_invalid_row(field: str, value: str) -> None:
    row = {"Name": "A", "NUTS": "DE7", "Quelle": "Verzeichnis", field: value}
    with pytest.raises(ValueError, match="Datensatz 1"):
        load_candidates([row], adapter="foerderung", region="DE7", profile=profile("medtech"))


def test_bad_adapter() -> None:
    with pytest.raises(ValueError):
        load_candidates([], adapter="falsch", region="DE7", profile=profile("biotech"))


def test_extended_profile_is_opt_in() -> None:
    base = load_profile(profile("biotech"))
    extended = load_profile(profile("biotech_plus"))
    assert "Sequenzierung" in extended.terms and "Sequenzierung" not in base.terms
    assert profile("biotech_plus")["version"] != profile("biotech")["version"]


def test_recall_profile_preserves_baseline_and_portal_budget() -> None:
    baseline = load_profile(profile("biotech_plus"))
    expanded = load_profile(profile("biotech_recall"))
    assert set(baseline.terms) < set(expanded.terms)
    assert expanded.exclusions == baseline.exclusions
    assert expanded.codes == baseline.codes
    assert len(expanded.terms) + len(expanded.exclusions) <= 160


def test_recall_profile_review_not_automatic_exclusion() -> None:
    from auditcore_company_branch_research import Evidence

    text = "Brauerei mit enzymatischer Forschung. Viral vectors. Impfstoffhandel."
    evidence = Evidence("https://example.org", "text", text)
    result = assess(load_profile(profile("biotech_recall")), "a", [evidence], region="DE71")
    assert set(result.matches) == {"enzymatischer", "viral vectors"}
    assert result.warnings == ("Brauerei",)
    assert result.region_match is True
