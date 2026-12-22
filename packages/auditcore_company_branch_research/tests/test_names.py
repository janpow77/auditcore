"""Namensschlüssel über Rechtsformen, Abteilungen und Schreibweisen."""

import pytest

from auditcore_company_branch_research import company_key, name_key, similar_names
from auditcore_company_branch_research.names import entry_name, name_parts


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


def test_name_parts() -> None:
    assert name_parts("Muster GmbH & Co. KG - Abteilung A").legal_form == "gmbh kg"
    assert name_parts("Muster").legal_form == ""


@pytest.mark.parametrize(
    "name,form",
    [
        ("Muster Aktiengesellschaft", "ag"),
        ("Muster Gesellschaft mit beschränkter Haftung", "gmbh"),
        ("Muster gGmbH", "ggmbh"),
        ("Muster gemeinnützige GmbH", "ggmbh"),
        ("Muster G.m.b.H.", "gmbh"),
        ("Muster UG (haftungsbeschränkt)", "ug"),
        ("Muster Kommanditgesellschaft auf Aktien", "kgaa"),
        ("Muster Gesellschaft bürgerlichen Rechts", "gbr"),
        ("Muster SE & Co. KGaA", "se kgaa"),
        ("Muster Limited", "ltd"),
        ("Muster Kommanditgesellschaft", "kg"),
    ],
)
def test_legal_form_written_out_or_short(name: str, form: str) -> None:
    assert name_parts(name).legal_form == form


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


@pytest.mark.parametrize(
    "left,right",
    [
        ("Bauer GmbH", "Baur GmbH"),
        ("Muster GmbH (Nord)", "Muster GmbH (Süd)"),
        ("AG Müller, Universität", "Müller GmbH"),
        ("Institut für Chemie AG Müller", "Institut für Chemie Müller GmbH"),
    ],
)
def test_different_organisations_keep_different_keys(left: str, right: str) -> None:
    assert company_key(left) != company_key(right)


def test_company_at_the_end_is_a_legal_form() -> None:
    assert company_key("Muster AG") == "muster"
    assert company_key("Muster AG & Co. KG") == "muster"


def test_dropped_parts_stay_visible() -> None:
    parts = name_parts("Müller GmbH Werk Kassel, Halle 3")
    assert (parts.key, parts.spelling) == ("muller", "mueller")
    assert parts.extra == "werk kassel Halle 3"
