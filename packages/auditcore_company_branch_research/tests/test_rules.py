"""Trefferregeln je Registerzeile und ihre Stärke."""

import pytest
from test_profiles import profile

from auditcore_company_branch_research import Branch, BranchRules, Hit, load_rules, match_row
from auditcore_company_branch_research.profiles import load_profile

RAW = profile("biotech_recall")
BRANCH, RULES = load_profile(RAW), load_rules(RAW)


def kinds(**row: object) -> dict[str, tuple[str, str]]:
    return {hit.kind: (hit.term, hit.strength) for hit in match_row(RULES, BRANCH, row)}


def test_term_in_name_and_title_is_strong() -> None:
    assert kinds(Name="Muster Biotech GmbH") == {"fachwort_name": ("Biotech", "stark")}
    assert kinds(Name="A", Ausführende_Stelle="Institut Genomik")["fachwort_name"][1] == "stark"
    assert kinds(Name="A", Projekt="Neue Impfstoffe") == {"fachwort_titel": ("impfstoffe", "stark")}
    assert kinds(Name="A", Suchtext="CRISPR")["fachwort_titel"] == ("CRISPR", "stark")


def test_fields_are_not_joined() -> None:
    assert kinds(Name="A", Projekt="stem", Suchtext="cells") == {}


@pytest.mark.parametrize(
    "code,hit",
    [
        ("B00308", True),
        ("b01001", True),
        ("B00307", False),
        ("B00503", False),
        ("B01054", False),
        ("AA0510", False),
        ("", False),
        (None, False),
    ],
)
def test_funding_area(code: object, hit: bool) -> None:
    found = kinds(Name="A", LPS_Code=code, LPS_Text="BioChance")
    expected = {"foerderbereich": (f"{str(code).upper()} BioChance", "mittel")} if hit else {}
    assert found == expected


def test_goal_and_classification_are_weak() -> None:
    path = "/engineering and technology/industrial biotechnology/bioplastics"
    found = kinds(Name="A", Projektziel="We use enzymes and proteins.", Fachklassifikation=[path])
    assert found == {
        "projektziel": ("enzymes", "schwach"),
        "fachklassifikation": ("engineering and technology/industrial biotechnology", "schwach"),
    }
    text = "/social sciences/law | /natural sciences/biological sciences/genetics/DNA"
    assert "fachklassifikation" in kinds(Name="A", Fachklassifikation=text)
    # Nur ganze Ebenen zählen; Implantate gehören zur Medizintechnik.
    other = [
        "/natural sciences/biological sciences/geneticsx",
        "/medical and health sciences/medical biotechnology/implants",
    ]
    assert kinds(Name="A", Fachklassifikation=other) == {}
    assert kinds(Name="A", Fachklassifikation=float("nan")) == {}


def test_patent_classes() -> None:
    assert kinds(Name="A", Patentklassen=["H04L 9/00", "C12N 15/10"]) == {
        "patentklasse": ("C12N", "mittel")
    }
    rules = load_rules({"patentklassen": ["C12N 1*"]})
    branch = Branch(("Test",))
    assert match_row(rules, branch, {"Patentklassen": "C12N 15/10"}) == ()
    assert match_row(rules, branch, {"Patentklassen": "C12N 1/20"})[0].term == "C12N1"


def test_stems() -> None:
    assert kinds(Name="A", Suchtext="Humangenomprojekt") == {"wortstamm": ("genom", "schwach")}
    assert kinds(Name="A", Suchtext="Genommedizin") == {"wortstamm": ("genom", "schwach")}
    assert kinds(Name="A", Suchtext="Es wurde vorgenommen und übernommen.") == {}
    both = kinds(Name="A", Suchtext="vorgenommene Genomanalyse")
    assert both == {"wortstamm": ("genom", "schwach")}
    # Der Wortteil eines gefundenen Fachworts zählt nicht noch einmal.
    assert set(kinds(Name="A", Suchtext="Enzyme")) == {"fachwort_titel"}


def test_name_parts_only_in_name() -> None:
    assert kinds(Name="Musterbiopharm GmbH") == {"namensbestandteil": ("biopharm", "schwach")}
    assert kinds(Name="A", Suchtext="Biomedizin") == {}
    assert kinds(Name="Proteinwerk GmbH") == {"namensbestandteil": ("protein", "schwach")}


def test_public_profile_names_no_company() -> None:
    """Wortteile stammen aus dem Fach, nicht aus den Namen einzelner Unternehmen."""
    parts = set(RULES.name_parts)
    assert parts.isdisjoint({"phytobiotics", "biotest", "biotake", "biocon"})


def test_directory_entry_is_weak() -> None:
    assert kinds(Name="A", Verzeichnis="eudamed_akteur") == {
        "verzeichniseintrag": ("EUDAMED-Akteur", "schwach")
    }
    with pytest.raises(ValueError, match="Verzeichnis"):
        kinds(Name="A", Verzeichnis="telefonbuch")


def test_order_and_missing_rules() -> None:
    row = {"Name": "A", "Suchtext": "Enzyme und Proteinchemie", "LPS_Code": "B00308"}
    hits = match_row(RULES, BRANCH, row)
    assert [hit.strength for hit in hits] == ["stark", "mittel", "schwach"]
    assert load_rules({}) == BranchRules()
    assert match_row(BranchRules(), BRANCH, row) == (Hit("fachwort_titel", "Enzyme", "stark"),)


@pytest.mark.parametrize("key", ["biotech", "biotech_plus", "medtech"])
def test_other_profiles_only_use_patent_classes(key: str) -> None:
    raw = profile(key)
    assert load_rules(raw) == BranchRules(patent_classes=tuple(raw["patentklassen"]))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "field,value",
    [
        ("wortstaemme", "genom"),
        ("wortstaemme", ["dna"]),
        ("wortstaemme", ["zwei worte"]),
        ("wortstaemme", [{"ausnahmen": ["genommen"]}]),
        ("wortstaemme", [7]),
        ("lps_codes", ["!"]),
        ("lps_ausschluss", "B005"),
        ("patentklassen", ["Biotech"]),
        ("euroscivoc", ["//"]),
        ("namensbestandteile", ["bio"]),
    ],
)
def test_invalid_rules(field: str, value: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        load_rules({field: value})
