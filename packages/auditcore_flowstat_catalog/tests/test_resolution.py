"""Jede gespeicherte Art führt zu einem Baustein.

``service_kinds.json`` enthält die Arten und Varianten der Dienste sowie unter
``storedKinds`` Arten, die kein Dienst ausführt, die aber in Abläufen vorkommen.
``resolution.json`` prüft auch das npm-Paket.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from auditcore_flowstat_catalog import block_ids_for_node, load_catalog

FIXTURES = Path(__file__).parent / "fixtures"
SERVICE = json.loads((FIXTURES / "service_kinds.json").read_text(encoding="utf-8"))
CASES = json.loads((FIXTURES / "resolution.json").read_text(encoding="utf-8"))
CATALOG = load_catalog()
REFS = [(block["id"], ref) for block in CATALOG["blocks"] for ref in block["kinds"]]

#: Arten, die mehrere Bausteine teilen; ohne Auswahlparameter bleiben sie mehrdeutig.
SHARED = {
    "analysis",
    "audit_tests",
    "data_manipulation",
    "ml",
    "sampling",
    "statistics_inference",
}


def test_katalog_und_dienste_kennen_dieselben_arten() -> None:
    stored = set(SERVICE["storedKinds"])
    assert stored.isdisjoint(SERVICE["kinds"])
    assert {ref["kind"] for _, ref in REFS} - {"custom:*"} == set(SERVICE["kinds"]) | stored
    assert all(len(block_ids_for_node(kind)) == 1 for kind in stored)


def test_nur_die_bekannten_arten_sind_mehrdeutig() -> None:
    ambiguous = {kind for kind in SERVICE["kinds"] if len(block_ids_for_node(kind)) > 1}
    assert ambiguous == SHARED
    assert all(block_ids_for_node(kind) for kind in SERVICE["kinds"])


def test_mehrfach_verwendete_arten_haben_auswahlparameter() -> None:
    counts = Counter(ref["kind"] for _, ref in REFS)
    shared = {kind for kind, count in counts.items() if count > 1}
    assert shared == SHARED | {"aggregate", "company_research"}
    assert shared <= set(CATALOG["selectors"])


@pytest.mark.parametrize(
    ("kind", "variant"),
    [(kind, variant) for kind, variants in SERVICE["variants"].items() for variant in variants],
)
def test_jede_variante_ist_bei_jedem_auswahlparameter_eindeutig(kind: str, variant: str) -> None:
    results = {block_ids_for_node(kind, {name: variant}) for name in CATALOG["selectors"][kind]}
    assert len(results) == 1
    assert len(results.pop()) == 1


def test_listenparameter_gehoeren_zu_geteilten_arten() -> None:
    assert set(CATALOG["listSelectors"]) <= SHARED


def test_keine_variante_ohne_beleg_im_code() -> None:
    for kind, variants in SERVICE["variants"].items():
        listed = [v for _, ref in REFS if ref["kind"] == kind for v in ref.get("variants", [])]
        assert sorted(listed) == sorted(variants), kind


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case['kind']}-{case['params']}")
def test_gemeinsame_faelle(case: dict[str, object]) -> None:
    result = block_ids_for_node(str(case["kind"]), case["params"])  # type: ignore[arg-type]
    assert list(result) == case["blocks"]
