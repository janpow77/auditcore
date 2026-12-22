"""Namensschlüssel über Rechtsformen, Abteilungen und Schreibweisen."""

import pytest

from auditcore_company_branch_research import company_key, name_key, similar_names
from auditcore_company_branch_research.names import entry_name, legal_form


@pytest.mark.parametrize(
    "name",
    [
        "Muster Müller GmbH",
        "MUSTER MULLER GMBH",
        "Muster Mueller Gesellschaft mit beschränkter Haftung",
        "Muster Müller mit beschr. Haftung",
        "Muster Müller Gesellschaft mbH",
        "Muster Müller G.m.b.H.",
        "Muster Müller gemeinnützige GmbH",
        "Muster Müller GmbH & Co. KG",
        "Muster Müller GmbH und Co. KG",
        "Muster Müller UG (haftungsbeschränkt)",
        "Muster Müller UG (haftungsbeschränkt) & Co. KG",
        "Muster Müller Aktiengesellschaft",
        "Muster Müller Kommanditgesellschaft auf Aktien",
        "Muster Müller SE & Co. KGaA",
        "Muster Müller GmbH - Abteilung Forschung",
        "Muster Müller GmbH, Kassel",
        "Muster Müller GmbH Werk Kassel",
    ],
)
def test_same_key(name: str) -> None:
    assert company_key(name) == "muster muller"


@pytest.mark.parametrize(
    "name,key",
    [
        ("Muster Service GmbH", "muster service"),
        (
            "Muster Forschung, Entwicklung und Vertrieb mbH",
            "muster forschung entwicklung und vertrieb",
        ),
        # Die zweite Rechtsform gehört zu einem weiteren Unternehmen.
        ("Muster GmbH - Beispiel AG", "muster beispiel"),
        ("Universität Musterstadt - Institut A", "universitat musterstadt institut a"),
        ("AG", "ag"),
        ("Werk Muster", "werk muster"),
    ],
)
def test_other_key(name: str, key: str) -> None:
    assert company_key(name) == key


def test_name_key_is_unchanged() -> None:
    assert name_key("Müller GmbH & Co. KG") == "mueller co"


def test_legal_form() -> None:
    assert legal_form("Muster GmbH & Co. KG - Abteilung A") == "gmbh kg"
    assert legal_form("Muster") == ""


def test_similar_names() -> None:
    stock = [
        "Musterzym GmbH",
        {"Name": "Beispiel Pharma AG"},
        "Deutsche Bio GmbH",
        "Musterzym GmbH",
    ]
    assert similar_names("Musterzym Service AG", stock) == ("Musterzym GmbH",)
    assert similar_names("Beispiell Pharma GmbH", stock) == ("Beispiel Pharma AG",)
    assert similar_names("Deutsche Labor GmbH", stock) == ()
    assert similar_names("Bio GmbH", ["Bio AG"]) == ("Bio AG",)


def test_invalid_inventory() -> None:
    with pytest.raises(TypeError):
        similar_names("A", "Muster GmbH")
    for bad in ("  ", {"Name": None}, {}):
        with pytest.raises(ValueError):
            entry_name(bad)
