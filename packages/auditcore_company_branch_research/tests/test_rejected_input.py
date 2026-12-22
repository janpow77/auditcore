"""Ungültige Angaben führen zu einer Meldung und nie zu einem stillen Ergebnis."""

import sys
from collections.abc import Callable

import pytest

from auditcore_company_branch_research import (
    Branch,
    Identity,
    compare,
    coverage,
    network,
    organisation,
    review_sample,
    state_aid_candidates,
    structured_identity,
)
from auditcore_company_branch_research.funding import harvest_funding
from auditcore_company_branch_research.profiles import load_candidates, load_profile

PROFILE: dict[str, object] = {"id": "test", "version": "1", "begriffe": ["Test"]}
LINK: dict[str, object] = {
    "Verbund": "V1",
    "Name": "Muster GmbH",
    "Art": "foerderung",
    "Quelle": "Testtabelle",
    "NUTS": "DE712",
}


def _nested(depth: int) -> dict[str, object]:
    data: dict[str, object] = {"name": "Muster", "address": {"addressLocality": "A"}}
    for _ in range(depth):
        data = {"mainEntity": data}
    return data


def _funding(**changes: object) -> object:
    options: dict[str, object] = {
        "content": b"Firma;Titel\nBeispiel GmbH;Pilot\n",
        "source": "https://example.invalid/efre.csv",
        "file_name": "efre.csv",
        "source_key": "test",
        "fund": "EFRE",
        "period": "2021-2027",
        "region": "DE7",
        "amount_kind": "Ausgaben",
        **changes,
    }
    content = options.pop("content")
    return harvest_funding(content, **options)  # type: ignore[arg-type]


def test_structured_identity_stops_at_nesting_limit() -> None:
    assert structured_identity("Muster", "A", _nested(12)) == Identity(True, True)
    assert structured_identity("Muster", "A", _nested(13)) is None


def test_source_code_decides_when_name_is_unknown() -> None:
    result = organisation({"Name": "Muster", "Typ": "REC"})
    assert (result.kind, result.rule) == ("forschung", "Quellcode REC")


@pytest.mark.parametrize(
    "call,message",
    [
        (lambda: Branch((), codes=("72.11",), version="2003"), "WZ-Fassung"),
        (lambda: compare([{"id": " "}], [], key="id", fields=["Name"]), "Zeile ohne id"),
        (lambda: compare([], [], key="id", fields=[" "]), "ungültiger Feldname"),
        (lambda: compare([], [], key="id", fields=[]), "Mindestens ein Vergleichsfeld"),
        (
            lambda: coverage([{"NUTS": "DE712"}], [], level=5, digits=4, min_ratio=0.5),
            "NUTS und WZ erforderlich",
        ),
        (lambda: review_sample(["a"], seed=1), "genau size"),
        (lambda: review_sample(["a"], seed=1, size=2), "größer als Grundgesamtheit"),
        (lambda: review_sample(["a"], seed=1, strata={"a": "x"}), "genau allocation"),
        (lambda: review_sample(["a"], seed=1, strata={}, allocation={}), "Ohne Schicht: "),
        (
            lambda: review_sample(["a"], seed=1, strata={"a": "x"}, allocation={"x": 2}),
            "passt nicht zur Schicht",
        ),
        (lambda: network([{**LINK, "Verbund": " "}], [], region="DE7"), "Verbund erforderlich"),
        (lambda: network([{**LINK, "Name": "GmbH"}], [], region="DE7"), "unterscheidbare Wörter"),
        (lambda: load_profile({**PROFILE, "wz_ausschluss": ["72.11"]}), "WZ-Fassung"),
        (
            lambda: load_candidates([], adapter="verzeichnis", region="", profile=PROFILE),
            "Region fehlt",
        ),
        (lambda: state_aid_candidates([], [], region=""), "NUTS-Präfix fehlt"),
        (lambda: _funding(content=b""), "Leere oder zu große"),
        (lambda: _funding(file_name="efre.pdf"), "CSV oder XLSX"),
        (lambda: _funding(fund=" "), "Funding-Metadaten fehlen"),
    ],
)
def test_invalid_value_is_named(call: Callable[[], object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        call()


def test_wrong_types_are_rejected() -> None:
    with pytest.raises(TypeError, match="als Listen"):
        network([], "Muster GmbH", region="DE7")
    with pytest.raises(TypeError, match="erfordern Text"):
        load_profile({**PROFILE, "region": 7})


def test_funding_names_missing_packages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "auditcore_harvest", None)
    with pytest.raises(RuntimeError, match="benötigt auditcore_funding_sources"):
        _funding()
