import pytest

from auditcore_company_branch_research import (
    agreement,
    compare,
    coverage,
    name_key,
    network,
    recheck,
    review_sample,
)

FOUND = [
    {"NUTS": "DE712", "WZ": "72.11"},
    {"NUTS": "DE712", "WZ": "72.11"},
    {"NUTS": "DE721", "WZ": "21.20"},
    {"NUTS": "DEA23", "WZ": "72.11"},
]


def _official(nuts: str, wz: str, n: object) -> dict[str, object]:
    return {"NUTS": nuts, "WZ": wz, "Anzahl": n, "Quelle": "Testtabelle", "Stichtag": "2025"}


def test_coverage_flags_gap_and_keeps_secret_as_none() -> None:
    rows = coverage(
        FOUND,
        [_official("DE71", "72.1", 10), _official("DE72", "21.2", "."), _official("DE73", "72", 0)],
        level=4,
        digits=3,
        min_ratio=0.5,
    )
    by = {(r.region, r.code): r for r in rows}
    assert by["DE71", "721"].found == 2 and by["DE71", "721"].below is True
    assert by["DE72", "212"].official is None and by["DE72", "212"].below is None
    assert by["DE73", "72"].ratio is None and by["DE73", "72"].below is None
    assert by["DEA2", "721"].official is None and by["DEA2", "721"].source == ""


def test_coverage_requires_source_and_threshold() -> None:
    with pytest.raises(ValueError):
        coverage(FOUND, [{"NUTS": "DE71", "WZ": "72", "Anzahl": 3}], level=4, digits=2, min_ratio=1)
    with pytest.raises(ValueError):
        coverage(FOUND, [], level=4, digits=2, min_ratio=0)
    with pytest.raises(TypeError):
        coverage(FOUND, [_official("DE71", "72", True)], level=4, digits=2, min_ratio=1)


def test_review_sample_is_reproducible_and_order_independent() -> None:
    ids = [str(i) for i in range(1, 51)]
    first = review_sample(ids, seed=7, size=10)
    again = review_sample(reversed(ids), seed=7, size=10)
    assert first == again and len(set(first.ids)) == 10 and first.population == 50
    assert review_sample(ids, seed=8, size=10).ids != first.ids


def test_review_sample_stratified_uses_given_allocation() -> None:
    ids = [str(i) for i in range(20)]
    strata = {i: "A" if int(i) < 15 else "B" for i in ids}
    sample = review_sample(ids, seed=1, strata=strata, allocation={"A": 3, "B": 2})
    assert sum(strata[i] == "B" for i in sample.ids) == 2 and len(sample.ids) == 5
    with pytest.raises(ValueError):
        review_sample(ids, seed=1, strata=strata, allocation={"B": 6})
    with pytest.raises(ValueError):
        review_sample(ids, seed=1, size=3, strata=strata, allocation={"A": 1})


def test_agreement_wilson_interval() -> None:
    auto = {str(i): "Unternehmen" for i in range(10)}
    manual = dict(auto) | {"0": "Umfeld", "1": "Ausgeschlossen"}
    result = agreement(auto, manual)
    assert (result.reviewed, result.agreed) == (10, 8)
    assert result.low == pytest.approx(0.4902, abs=1e-3)
    assert result.high == pytest.approx(0.9433, abs=1e-3)
    with pytest.raises(ValueError):
        agreement(auto, {"x": "Umfeld"})


def _link(group: str, name: str, nuts: str, kind: str = "foerderung") -> dict[str, str]:
    return {"Verbund": group, "Name": name, "NUTS": nuts, "Art": kind, "Quelle": "Testliste"}


def test_network_finds_regional_partners_of_confirmed() -> None:
    links = [
        _link("P1", "Alpha GmbH", "DE712"),
        _link("P1", "Beta AG", "DE712"),
        _link("P1", "Gamma SE", "DE300"),
        _link("P2", "ALPHA", "DE712", "patent"),
        _link("P2", "Beta Aktiengesellschaft", "DE712", "patent"),
        _link("P3", "Delta GmbH", "DE712"),
        _link("P3", "Epsilon GmbH", "DE712"),
    ]
    result = network(links, ["Alpha GmbH"], region="DE7")
    assert [c.name for c in result] == ["Beta AG", "Beta Aktiengesellschaft"]
    assert result[0].links == ("P1",) and result[0].partners == ("Alpha GmbH",)
    assert name_key("Alpha GmbH") == name_key("ALPHA")


def test_network_rejects_unknown_kind_and_missing_region() -> None:
    with pytest.raises(ValueError, match="Zeile 1"):
        network([_link("P1", "A", "DE7", "presse")], ["A"], region="DE7")
    with pytest.raises(ValueError):
        network([], ["A"], region="")


def test_compare_and_recheck() -> None:
    old = [
        {"Profil": "1", "Status": "Offen", "Hash": "a"},
        {"Profil": "2", "Status": "Unternehmen", "Hash": "b"},
        {"Profil": "3", "Status": "Umfeld", "Hash": "c"},
    ]
    new = [
        {"Profil": "1", "Status": "Offen", "Hash": "z"},
        {"Profil": "2", "Status": "Unternehmen", "Hash": "b"},
        {"Profil": "4", "Status": "Offen"},
    ]
    changes = compare(old, new, key="Profil", fields=["Status", "Hash"])
    assert [(c.profile, c.kind) for c in changes] == [
        ("3", "entfallen"),
        ("4", "neu"),
        ("1", "geändert"),
    ]
    assert changes[2].fields == (("Hash", "a", "z"),)
    assert recheck(changes, triggers=["Hash"]) == ["4", "1"]
    assert recheck(changes, triggers=["Status"]) == ["4"]


def test_compare_rejects_duplicates() -> None:
    with pytest.raises(ValueError, match="doppelt"):
        compare([{"Profil": "1"}, {"Profil": "1"}], [], key="Profil", fields=["Status"])
