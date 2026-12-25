"""Der Vertrag ist ein gültiges JSON-Schema, und die eigene Prüfung urteilt wie dieses."""

import copy

import pytest
from company_database_server import COMPANY, RECORDS, SOURCES, STEPS, firm

from auditcore_company_branch_research.database import (
    INTERFACE_VERSION,
    contract,
    interface_contract,
)
from auditcore_company_branch_research.database.contract import (
    ContractError,
    Fields,
    check,
    endpoint,
)

ENVELOPE = {
    "schnittstelle": "firmendatenbank",
    "fassung": "1.0",
    "bestand": "testbestand",
    "datenstand": "2026-11-30",
    "daten": None,
}
PROPOSAL = {"id": "a1", "name": "Muster GmbH", "belege": [{"quelle": "T", "link": "https://a.de"}]}
VALID = {
    "huelle": ENVELOPE,
    "firma": COMPANY,
    "belegliste": RECORDS,
    "laufkarte": STEPS,
    "quellenliste": SOURCES,
    "trefferliste": [firm(1)],
    "vorschlag": PROPOSAL,
    "firma_oder_leer": None,
}
INVALID = {
    "falscher Typ": ("firma", {**COMPANY, "name": 1}),
    "Ja statt Zahl": ("treffer", {**firm(1), "belegzahl": True}),
    "negative Zahl": ("treffer", {**firm(1), "belegzahl": -1}),
    "Pflichtangabe fehlt": ("treffer", {"id": "f1"}),
    "zu lang": ("treffer", {**firm(1), "name": "x" * 301}),
    "leer": ("treffer", {**firm(1), "name": ""}),
    "Steuerzeichen": ("treffer", {**firm(1), "name": "a\x00b"}),
    "Skript statt Link": ("beleg", {**RECORDS[0], "link": "javascript:alert(1)"}),
    "Zeilenende in der Kennung": ("beleg", {**RECORDS[0], "id": "b1\n"}),
    "kein Kalendertag": ("beleg", {**RECORDS[0], "datum": "2026-02-31"}),
    "unbekanntes Ergebnis": ("schritt", {**STEPS[0], "ergebnis": "gut"}),
    "andere Schnittstelle": ("huelle", {**ENVELOPE, "schnittstelle": "anderes"}),
    "unbekannte Angabe im Vorschlag": ("vorschlag", {**PROPOSAL, "suchtext": "Enzyme"}),
    "kein Beleg": ("vorschlag", {**PROPOSAL, "belege": []}),
    "Liste erwartet": ("trefferliste", {}),
}


@pytest.mark.parametrize("name", VALID)
def test_valid_messages_pass(name: str) -> None:
    check(name, VALID[name])


@pytest.mark.parametrize("case", INVALID)
def test_invalid_messages_fail_without_showing_their_content(case: str) -> None:
    name, value = INVALID[case]
    with pytest.raises(ContractError) as caught:
        check(name, value)
    assert "javascript" not in str(caught.value) and "Enzyme" not in str(caught.value)


def test_same_verdict_as_a_full_validator() -> None:
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator.check_schema(interface_contract())

    def valid(name: str, value: object) -> bool:
        schema = {"$ref": f"#/$defs/{name}", "$defs": interface_contract()["$defs"]}
        checker = jsonschema.FormatChecker(("date",))
        return jsonschema.Draft202012Validator(schema, format_checker=checker).is_valid(value)

    assert all(valid(name, value) for name, value in VALID.items())
    # In Python passt $ auch vor einem Zeilenende; die eigene Prüfung ist dort strenger.
    stricter = {"Zeilenende in der Kennung"}
    assert {case for case, (name, value) in INVALID.items() if valid(name, value)} == stricter


def test_contract_uses_only_checked_rules() -> None:
    known = {
        "$ref", "anyOf", "type", "enum", "const", "pattern", "format", "minLength", "maxLength",
        "minItems", "maxItems", "minimum", "maximum", "items", "properties", "required",
        "additionalProperties", "description",
    }  # fmt: skip

    def walk(schema: dict[str, object]) -> None:
        assert schema.keys() <= known
        for entry in schema.get("properties", {}).values():
            walk(entry)
        if "items" in schema:
            walk(schema["items"])
        if "anyOf" in schema:
            assert len(schema["anyOf"]) == 2 and schema["anyOf"][1] == {"type": "null"}

    for schema in interface_contract()["$defs"].values():
        walk(schema)


def test_version_and_endpoints() -> None:
    assert interface_contract()["x-fassung"] == INTERFACE_VERSION
    names = {"auskunft", "suche", "firma", "belege", "laufkarte", "quellen", "vorschlag"}
    names |= {"branchensuche", "abgleich"}
    assert interface_contract()["x-endpunkte"].keys() == names
    assert endpoint("suche")["methode"] == "POST"


def test_reader_treats_other_types_as_missing() -> None:
    entry = Fields({"a": 1, "b": "x", "c": ["y", 2]})
    assert (entry.text("a"), entry.optional("a"), entry.number("b")) == ("", None, None)
    assert entry.flag("b", True) and entry.entries("b") == [] and entry.texts("c") == ("y",)
    assert entry.child("fehlt") is None


def test_damaged_contract_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    broken = copy.deepcopy(interface_contract())
    broken["$defs"]["treffer"] = []
    monkeypatch.setattr(contract, "interface_contract", lambda: broken)
    with pytest.raises(TypeError, match="beschädigt"):
        check("treffer", {})
