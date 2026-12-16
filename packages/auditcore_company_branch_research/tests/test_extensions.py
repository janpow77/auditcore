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
        [
            _official("DE71", "72.1", 10),
            _official("DE72", "21.2", "."),
            _official("DE73", "72.1", 0),
        ],
        level=4,
        digits=3,
        min_ratio=0.5,
    )
    by = {(r.region, r.code): r for r in rows}
    assert by["DE71", "721"].found == 2 and by["DE71", "721"].below is True
    assert by["DE72", "212"].official is None and by["DE72", "212"].below is None
    assert by["DE73", "721"].ratio is None and by["DE73", "721"].below is None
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


def test_coverage_refuses_duplicate_targets_in_both_orders() -> None:
    a = _official("DE71", "72.11", 10)
    b = _official("DE71", "72.11", 20)
    for rows in ([a, b], [b, a]):
        with pytest.raises(ValueError, match="Mehrere amtliche"):
            coverage(FOUND, rows, level=4, digits=4, min_ratio=0.1)


@pytest.mark.parametrize("value", ["1.5", "1.00", "1..000", "1,5", "2_000"])
def test_invalid_number(value: str) -> None:
    with pytest.raises(ValueError):
        coverage(FOUND, [_official("DE71", "72", value)], level=4, digits=2, min_ratio=1)


def test_grouped_number() -> None:
    r = coverage(FOUND, [_official("DE71", "72", "1.234")], level=4, digits=2, min_ratio=1)
    assert r[0].official == 1234


@pytest.mark.parametrize("field", ["Quelle", "Stichtag"])
def test_missing_metadata(field: str) -> None:
    with pytest.raises(ValueError):
        coverage(
            FOUND, [_official("DE71", "72", 3) | {field: None}], level=4, digits=2, min_ratio=1
        )


@pytest.mark.parametrize(("level", "digits"), [(0, 2), (6, 2), (4, 1), (4, -1), (4, 6)])
def test_bad_dimensions(level: int, digits: int) -> None:
    with pytest.raises(ValueError):
        coverage(FOUND, [], level=level, digits=digits, min_ratio=1)


def test_missing_decisions_and_strata() -> None:
    with pytest.raises(ValueError):
        agreement({"1": " "}, {"1": ""})
    with pytest.raises(ValueError):
        review_sample(["1", "2"], seed=42, strata={"1": "a", "2": "b"}, allocation={"a": 1})


def test_change_without_key_or_with_string() -> None:
    with pytest.raises(ValueError):
        compare([{"ID": None, "Ort": "A"}], [{"ID": None, "Ort": "B"}], key="ID", fields=["Ort"])
    with pytest.raises(TypeError):
        compare([], [], key="ID", fields="Ort")
    with pytest.raises(TypeError):
        recheck([], triggers="Ort")


def test_network_collision_and_identity() -> None:
    a = _link("1", "Alpha GmbH", "DE711", "patent")
    b = _link("1", "Beta GmbH", "DE711")
    assert not network([a, b], ["Alpha"], region="DE7")
    assert not network([a, dict(b, Art="patent", Quelle="B")], ["Alpha"], region="DE7")
    a.update(Organisations_ID="A", Quellsystem="Test")
    b.update(Organisations_ID="B", Quellsystem="Test", Art="patent", Quelle="B", Name="Alpha GmbH")
    assert not network([a, b], ["Alpha"], region="DE7")
    result = network([a, b], ["Alpha"], region="DE7", confirmed_ids=["A"])
    assert len(result) == 1 and result[0].organization_id == "B"
    assert result[0].evidence == (("patent", "Test", "1", "B", "Alpha GmbH", "Testliste", "A"),)


@pytest.mark.parametrize(("nuts", "code"), [("DE711", "72"), ("DE71", "72.1"), ("DE7", "72")])
def test_exact_official_level(nuts: str, code: str) -> None:
    with pytest.raises(ValueError, match="Zielebene"):
        coverage(FOUND, [_official(nuts, code, 5)], level=4, digits=2, min_ratio=1)


@pytest.mark.parametrize(("nuts", "code"), [(None, "72.1"), ("DE71", "72"), ("DE7", "72.1")])
def test_reject_coarse_or_missing_location(nuts: object, code: str) -> None:
    with pytest.raises(ValueError):
        coverage([{"NUTS": nuts, "WZ": code}], [], level=4, digits=3, min_ratio=1)


def test_no_false_norwegian_organization() -> None:
    with pytest.raises(ValueError, match="NUTS"):
        network(
            [{"Name": "A", "Quelle": "Test", "Art": "patent", "Verbund": "1", "NUTS": None}],
            ["A"],
            region="NO",
        )


def test_preserve_distinct_partners_with_same_name() -> None:
    a = dict(_link("1", "Alpha", "DE711"), Organisations_ID="A")
    b = dict(_link("1", "Beta", "DE711"), Organisations_ID="B")
    result = network(
        [a, dict(a, Organisations_ID="A2"), b], [], region="DE7", confirmed_ids=["A", "A2"]
    )
    assert {e[-1] for e in result[0].evidence} == {"A", "A2"}
