"""Einrichtungsart, ausführende Stelle und Kontrollliste."""

import pytest

from auditcore_company_branch_research import missing, organisation
from auditcore_company_branch_research.profiles import load_candidates

PEI = "BUNDESINSTITUT FUR IMPFSTOFFE UND BIOMEDIZINISCHE ARZNEIMITTEL"
PROFILE = {"id": "test", "version": "1", "begriffe": ["test"], "region": "DE7"}


@pytest.mark.parametrize(
    "row,name,kind",
    [
        ({"Name": PEI, "Typ": "PUB"}, "Paul-Ehrlich-Institut", "behoerde"),
        ({"Name": "Paul-Ehrlich-Institut"}, "Paul-Ehrlich-Institut", "behoerde"),
        ({"Name": "Georg-Speyer-Haus", "Typ": "REC"}, "Georg-Speyer-Haus", "forschung"),
        ({"Name": "Justus-Liebig-Universität Gießen"}, None, "hochschule"),
        ({"Name": "Philipps-Universitaet Marburg"}, None, "hochschule"),
        ({"Name": "Muster Biotech GmbH"}, None, "unternehmen"),
        ({"Name": "Muster Stiftung GmbH"}, None, "unternehmen"),
        ({"Name": "Muster e.V."}, None, "verband"),
        ({"Name": PEI, "Typ": "REC"}, "Paul-Ehrlich-Institut", "behoerde"),
        ({"Name": "Freunde des Paul-Ehrlich-Institut e.V."}, None, "verband"),
        ({"Name": "Paul-Ehrlich-Institut Service GmbH"}, None, "unternehmen"),
        ({"Name": "Universitätsstadt Marburg"}, None, "behoerde"),
        ({"Name": "Universitätsklinikum Gießen und Marburg GmbH"}, None, "hochschule"),
        ({"Name": "Klinikum Fulda gAG"}, None, "unternehmen"),
        ({"Name": "Institut für Zellbiologie, AG Molekulare Medizin"}, None, "klaerung"),
        ({"Name": "Biotest AG"}, None, "unternehmen"),
        ({"Name": "Gesellschaft für Technologietransfer mbH"}, None, "unternehmen"),
        ({"Name": "Regierungspräsidium Gießen"}, None, "behoerde"),
        ({"Name": "Robert Koch-Institut"}, None, "behoerde"),
        ({"Name": "Bundesministerium für Gesundheit"}, None, "behoerde"),
        ({"Name": "Muster", "Typ": "OTH"}, None, "klaerung"),
        ({"Name": "Muster"}, None, "klaerung"),
    ],
)
def test_kind(row: dict[str, object], name: str | None, kind: str) -> None:
    result = organisation(row)
    assert result.kind == kind and result.name == (name or row["Name"]) and result.rule


def test_executing_body_precedes_recipient() -> None:
    row = {
        "Name": "Max-Planck-Gesellschaft zur Förderung der Wissenschaften e.V.",
        "Ort": "München",
        "Typ": "PUB",
        "Ausführende_Stelle": "Max-Planck-Institut für Biophysik",
        "Ausführender_Ort": "Frankfurt am Main",
    }
    result = organisation(row)
    assert (result.name, result.place, result.kind) == (
        "Max-Planck-Institut für Biophysik",
        "Frankfurt am Main",
        "forschung",
    )


@pytest.mark.parametrize(
    "name",
    [
        "MAX-PLANCK-INSTITUT FUR BIOPHYSIK",
        "MPI für Biophysik",
        "Max Planck Institute of Biophysics",
        "Max-Planck-Institut fu\u0308r Biophysik",
    ],
)
def test_spellings_of_known_institute(name: str) -> None:
    assert missing([{"Name": name}], ["Max-Planck-Institut für Biophysik"]) == []


@pytest.mark.parametrize(
    "name,known",
    [
        (
            "Georg-Speyer-Haus, Institut für Tumorbiologie und experimentelle Therapie",
            "Georg-Speyer-Haus",
        ),
        (
            "Chemotherapeutisches Forschungsinstitut Georg-Speyer-Haus "
            "Stiftung des öffentlichen Rechts",
            "Georg-Speyer-Haus",
        ),
        (
            "Max-Planck-Institut für Biophysik - Molekulare Membranbiologie",
            "Max-Planck-Institut für Biophysik",
        ),
        ("Bundesrepublik Deutschland, Paul-Ehrlich-Institut", "Paul-Ehrlich-Institut"),
    ],
)
def test_long_names_of_known_institutes(name: str, known: str) -> None:
    assert organisation({"Name": name}).name == known


def test_other_max_planck_institute_stays_separate() -> None:
    name = "Max-Planck-Institut für biophysikalische Chemie"
    assert organisation({"Name": name}).name == name


def test_similar_names_do_not_close_gap() -> None:
    rows = [
        {"Name": "Freunde des Paul-Ehrlich-Institut e.V."},
        {"Name": "Paul-Ehrlich-Institut Service GmbH"},
    ]
    assert missing(rows, ["Paul-Ehrlich-Institut"]) == ["Paul-Ehrlich-Institut"]


def test_missing_values_from_tables() -> None:
    row = {"Name": "Biotest AG", "Ort": "Dreieich", "Ausführende_Stelle": float("nan")}
    assert organisation(row).name == "Biotest AG" and organisation(row).place == "Dreieich"
    source = {**row, "NUTS": "DE71C", "Quelle": "Liste", "Ausführende_NUTS": float("nan")}
    result = load_candidates([source], adapter="verzeichnis", region="", profile=PROFILE)
    assert result[0]["NUTS"] == "DE71C"


def test_place_of_recipient_is_not_place_of_other_body() -> None:
    row = {"Name": "Muster e.V.", "Ort": "München", "Ausführende_Stelle": "Institut A"}
    assert organisation(row).place == ""


def test_missing() -> None:
    rows = [{"Name": PEI, "Typ": "PUB"}]
    assert missing(rows, ["Paul-Ehrlich-Institut", "Georg-Speyer-Haus"]) == ["Georg-Speyer-Haus"]
    assert missing([{"Name": "Georg-Speyer-Haus Frankfurt"}], ["Georg-Speyer-Haus"]) == []
    long = [{"Name": "Max-Planck-Institut für Biophysik, Abteilung A"}]
    assert missing(long, ["Max-Planck-Institut für Biophysik"]) == []
    with pytest.raises(TypeError):
        missing(rows, "Paul-Ehrlich-Institut")


def test_candidates_keep_kind_and_original_name() -> None:
    row = {"Name": PEI, "Typ": "PUB", "Ort": "Langen", "NUTS": "DE71C", "Quelle": "CORDIS"}
    result = load_candidates([row], adapter="foerderung", region="", profile=PROFILE)[0]
    assert result["Name"] == PEI and result["Einrichtung"] == "Paul-Ehrlich-Institut"
    assert result["Einrichtungsart"] == "behoerde" and result["Artregel"] == "Bekannter Name"
    assert result["Ort"] == "Langen" and result["Prüfstatus"] == "Offen"


def test_candidates_use_region_of_executing_body() -> None:
    row = {
        "Name": "Max-Planck-Gesellschaft e.V.",
        "NUTS": "DE212",
        "Ausführende_NUTS": "DE712",
        "Ausführende_Stelle": "Max-Planck-Institut für Biophysik",
        "Quelle": "Förderkatalog",
    }
    result = load_candidates([row], adapter="foerderung", region="DE7", profile=PROFILE)
    assert [r["NUTS"] for r in result] == ["DE712"]


@pytest.mark.parametrize(
    "name",
    [
        "Paul-Ehrlich-Institut Consulting SE",
        "Paul-Ehrlich-Institut Catering OHG",
        "Paul-Ehrlich-Institut Labor GbR",
        "Stadt Apotheke Kassel GmbH",
        "Landkreis Gießen Service GmbH",
        "Gemeinde- und Städtebau AG",
    ],
)
def test_private_legal_form_is_no_authority(name: str) -> None:
    assert organisation({"Name": name}).kind != "behoerde"
    assert missing([{"Name": name}], ["Paul-Ehrlich-Institut"]) == ["Paul-Ehrlich-Institut"]
