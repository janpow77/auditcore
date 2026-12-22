"""Datenregeln des Katalogs."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import jsonschema
import pytest

from auditcore_flowstat_catalog import Block, __version__, find_block, load_catalog, load_schema

CATALOG = load_catalog()
BLOCKS = CATALOG["blocks"]
LUCIDE = Path(__file__).parent / "fixtures" / "lucide_names.txt"


def _duplicates(values: list[str]) -> list[str]:
    return [value for value, count in Counter(values).items() if count > 1]


def test_schema() -> None:
    schema = load_schema()
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(CATALOG, schema)


def test_schema_lehnt_unbekannte_angaben_ab() -> None:
    broken = load_catalog()
    broken["blocks"][0]["stand"] = "neu"  # type: ignore[typeddict-unknown-key]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(broken, load_schema())


def test_umfang_und_eindeutige_kennungen() -> None:
    assert len(BLOCKS) == 91
    assert _duplicates([block["id"] for block in BLOCKS]) == []
    assert _duplicates([block["name"] for block in BLOCKS]) == []
    assert _duplicates([family["id"] for family in CATALOG["families"]]) == []
    assert _duplicates([group["id"] for group in CATALOG["groups"]]) == []


def test_familien_gruppen_und_formen_sind_bekannt_und_verwendet() -> None:
    assert {block["family"] for block in BLOCKS} == {f["id"] for f in CATALOG["families"]}
    assert {block["group"] for block in BLOCKS} == {g["id"] for g in CATALOG["groups"]}
    assert {block["shape"] for block in BLOCKS} == set(CATALOG["shapes"])


@pytest.mark.parametrize(
    ("block_id", "shape", "symbol"),
    [
        ("stat_tests", "galtonbrett", "chart-candlestick"),
        ("transform", "verwandler", "replace"),
        ("personnel_costs", "stechuhr", "users"),
        ("custom", "puzzleteil", "puzzle"),
        ("component", "noppensteine", "toy-brick"),
        ("metanode", "innenleben", "component"),
    ],
)
def test_eigene_form_und_eigenes_symbol(block_id: str, shape: str, symbol: str) -> None:
    assert [block["id"] for block in BLOCKS if block["shape"] == shape] == [block_id]
    assert [block["id"] for block in BLOCKS if block["symbol"] == symbol] == [block_id]


def test_symbole_gibt_es_in_beiden_lucide_paketen() -> None:
    lines = LUCIDE.read_text(encoding="utf-8").splitlines()
    names = {name for line in lines if not line.startswith("#") for name in line.split()}
    assert {block["symbol"] for block in BLOCKS} - names == set()


@pytest.mark.parametrize("block", BLOCKS, ids=lambda block: block["id"])
def test_offene_angaben_sind_benannt(block: Block) -> None:
    assert ("kinds" in block["open"]) == (not block["kinds"])
    assert ("help" in block["open"]) == ("help" not in block)
    incomplete = any("open" in field for field in block["fields"])
    if not block["fields"] or incomplete:
        assert "fields" in block["open"]


@pytest.mark.parametrize("block", BLOCKS, ids=lambda block: block["id"])
def test_felder_gehoeren_zu_arten_des_bausteins(block: Block) -> None:
    refs = {ref["kind"]: ref for ref in block["kinds"]}
    seen: set[tuple[str, str, str]] = set()
    for field in block["fields"]:
        assert set(field["kinds"]) <= set(refs), field["name"]
        for variant in field.get("variants", []):
            allowed = refs[field["kinds"][0]].get("variants")
            assert allowed is None or variant in allowed, (field["name"], variant)
        for kind in field["kinds"]:
            for variant in field.get("variants", ["*"]):
                key = (field["name"], kind, variant)
                assert key not in seen, key
                seen.add(key)
        if field["type"] == "enum":
            assert ("options" in field) != ("options" in field.get("open", [])), field["name"]


def test_zugang() -> None:
    assert CATALOG["version"] == __version__
    block = find_block("mus")
    assert block is not None and block["family"] == "analysis"
    assert find_block("gibt_es_nicht") is None


def test_rueckgaben_sind_unabhaengig() -> None:
    load_catalog()["blocks"].clear()
    assert len(load_catalog()["blocks"]) == 91
