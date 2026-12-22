"""Eine Zeile je Einrichtung, Stand der Entscheidung und Stabilität."""

from itertools import permutations

import pytest

from auditcore_company_branch_research import Candidate, Hit, group_candidates

STRONG = Hit("fachwort_titel", "Enzyme", "stark")
NAMED = Hit("fachwort_name", "Biotech", "stark")
MIDDLE = Hit("foerderbereich", "B00308", "mittel")
WEAK = Hit("wortstamm", "protein", "schwach")


def row(name: str = "Muster GmbH", number: object = "1", **fields: object) -> dict[str, object]:
    base: dict[str, object] = {
        "Name": name,
        "Ort": "Kassel",
        "NUTS": "DE731",
        "Quellsystem": "bund",
        "Quelle": "https://example.org",
        "Fundstelle": number,
        "Treffer": (STRONG,),
    }
    return {**base, **fields}


def one(rows: list[dict[str, object]], **options: object) -> Candidate:
    result = group_candidates(rows, **options)  # type: ignore[arg-type]
    assert len(result) == 1
    return result[0]


def decision(candidate: Candidate, status: str = "abgelehnt") -> dict[str, dict[str, object]]:
    return {
        candidate.key: {
            "status": status,
            "keys": list(candidate.keys),
            "strength": candidate.strength,
            "evidence": list(candidate.evidence),
        }
    }


def test_one_line_per_organisation() -> None:
    rows = [
        row(number="1", Jahr=2019, Treffer=[WEAK]),
        row("MUSTER GMBH & Co. KG", 2, Gewährt="2023-05-01", Treffer=(STRONG, WEAK)),
        row("Muster GmbH", "3", Quellsystem="tam", Ort=None, Jahr=float("nan"), Treffer=None),
        row("Muster GmbH", "3", Quellsystem="tam", Ort=None),
    ]
    found = one(rows)
    assert found.key == "name|muster|kassel" and found.keys == (found.key, "name|muster|")
    assert found.name == "Muster GmbH" and found.names == ("MUSTER GMBH & Co. KG", "Muster GmbH")
    assert found.sources == ("bund", "tam") and found.evidence_count == 3
    assert found.last_year == 2023 and found.kind == "unternehmen"
    assert found.hits == (STRONG, WEAK) and found.strength == "stark" and found.status == "neu"
    assert found.notes == ("Abweichende Rechtsform", "Ort in einzelnen Belegen offen")


def test_same_name_in_other_places_stays_separate() -> None:
    rows = [row(), row(number="2", Ort="Fulda"), row(number="3", Ort="")]
    found = {c.key: c for c in group_candidates(rows)}
    assert set(found) == {"name|muster|kassel", "name|muster|fulda", "name|muster|"}
    assert found["name|muster|kassel"].notes == ("Gleicher Name an anderem Ort: Fulda",)
    assert found["name|muster|"].notes == (
        "Gleicher Name an anderem Ort: Fulda, Kassel",
        "Ort offen",
    )
    assert found["name|muster|kassel"].keys == ("name|muster|kassel",)


@pytest.mark.parametrize(
    "place", ["Frankfurt/Main", "FRANKFURT", "Frankfurt a. M.", "60311 Frankfurt"]
)
def test_place_spelling(place: str) -> None:
    assert one([row(Ort="Frankfurt am Main"), row(number="2", Ort=place)]).evidence_count == 2


def test_organisation_id_joins_names() -> None:
    rows = [
        row("Muster GmbH", "1", Quellsystem="cordis", Organisations_ID=77),
        row("Muster Holding GmbH", "2", Quellsystem="cordis", Organisations_ID="77", Ort="Fulda"),
        row("Muster AG", "3"),
    ]
    found = one(rows)
    assert found.key == "id|cordis|77" and "name|muster|kassel" in found.keys
    assert "Verschiedene Namen unter einer Kennung" in found.notes


def test_ambiguous_organisation_id_is_not_joined() -> None:
    rows = [
        row(number="1", Quellsystem="cordis", Organisations_ID="1"),
        row(number="2", Quellsystem="cordis", Organisations_ID="2"),
        row(number="3"),
    ]
    keys = {c.key for c in group_candidates(rows)}
    assert keys == {"id|cordis|1", "id|cordis|2", "name|muster|kassel"}


def test_id_belongs_to_recipient() -> None:
    """Die Kennung des Trägers verbindet dessen verschiedene Einrichtungen nicht."""
    rows = [
        row("Träger e.V.", n, Ausführende_Stelle=f"Institut {n}", Organisations_ID="9")
        for n in ("Alpha", "Beta")
    ]
    assert [c.name for c in group_candidates(rows)] == ["Institut Alpha", "Institut Beta"]


def test_points_only_sort() -> None:
    rows = [
        row("Schwach GmbH", "1", Treffer=(WEAK,)),
        row("Ohne GmbH", "2", Treffer=()),
        row("Mittel GmbH", "3", Treffer=(MIDDLE,), Jahr=2020),
        row("Neuer GmbH", "4", Treffer=(MIDDLE,), Jahr=2024),
        row("Stark GmbH", "5"),
    ]
    found = group_candidates(rows)
    assert [c.name.split()[0] for c in found] == ["Stark", "Neuer", "Mittel", "Schwach", "Ohne"]
    assert [c.strength for c in found] == ["stark", "mittel", "mittel", "schwach", ""]
    assert [c.points for c in found] == [20, 8, 8, 1, 0]


def test_inventory() -> None:
    found = one([row()], inventory=[{"Name": "Muster AG", "Ort": "Fulda"}, "Beispiel GmbH"])
    assert found.status == "im_bestand" and found.inventory == ("Muster AG",)
    assert found.notes == ("Abweichende Rechtsform", "Bestand nennt anderen Ort: Fulda")
    same = one([row()], inventory=["Muster GmbH"], decisions=decision(one([row()])))
    assert same.status == "im_bestand" and same.notes == ()


def test_previous_and_decisions() -> None:
    before = one([row()])
    assert one([row()], previous=before.keys).status == "bekannt_offen"
    assert one([row()], decisions=decision(before)).status == "abgelehnt"
    deferred = decision(before, "zurueckgestellt")
    assert one([row(), row(number="2")], decisions=deferred).status == "zurueckgestellt"


@pytest.mark.parametrize(
    "first,hits,status",
    [
        ((MIDDLE,), (WEAK,), "abgelehnt"),
        ((MIDDLE,), (MIDDLE,), "neuer_beleg"),
        ((MIDDLE,), (STRONG,), "neuer_beleg"),
        # Der Name war bei der Ablehnung bekannt; eine weitere Förderung ändert daran nichts.
        ((NAMED,), (NAMED,), "abgelehnt"),
        ((NAMED,), (NAMED, STRONG), "neuer_beleg"),
    ],
)
def test_rejected_returns_with_new_evidence(
    first: tuple[Hit, ...], hits: tuple[Hit, ...], status: str
) -> None:
    before = one([row(Treffer=first)])
    rows = [row(Treffer=first), row(number="2", Treffer=hits)]
    assert one(rows, decisions=decision(before)).status == status


def test_rejected_with_hash_only() -> None:
    before = one([row(Treffer=(MIDDLE,))])
    stored = {before.key: {"status": "abgelehnt", "strength": "mittel"}}
    more = [row(Treffer=(MIDDLE,)), row(number="2", Treffer=(MIDDLE,))]
    assert one(more, decisions=stored).status == "abgelehnt"
    stored[before.key]["evidence_hash"] = before.evidence_hash
    assert one([row(Treffer=(MIDDLE,))], decisions=stored).status == "abgelehnt"
    assert one(more, decisions=stored).status == "neuer_beleg"


def test_decision_survives_missing_source_and_later_place() -> None:
    """Fällt die Quelle mit der Kennung aus, gilt die Entscheidung über den Namen weiter."""
    cordis = row(number="1", Quellsystem="cordis", Organisations_ID="7")
    bund = row(number="2")
    before = one([cordis, bund])
    assert before.key == "id|cordis|7"
    assert one([bund], decisions=decision(before)).status == "abgelehnt"
    without_place = one([row(Ort="")])
    assert one([row(Ort=""), bund], decisions=decision(without_place)).status == "neuer_beleg"
    assert one([row(Ort=""), cordis], previous=without_place.keys).status == "bekannt_offen"


def test_order_does_not_matter() -> None:
    rows = [
        row(number="1", Quellsystem="cordis", Organisations_ID="7"),
        row("Muster AG", "2", Treffer=(WEAK,)),
        row("Muster GmbH - Abteilung A", "", Suchtext="Eins", Ort=""),
        row("Beispiel GmbH", "4"),
    ]
    results = [group_candidates(order) for order in permutations(rows)]
    assert all(result == results[0] for result in results)
    # Neue Treffergründe allein sind kein neuer Beleg, ein anderer Text ist einer.
    base = one([row(number=None, Suchtext="Eins")])
    assert one([row(number=None, Suchtext="Eins", Treffer=())]).evidence_hash == base.evidence_hash
    assert one([row(number=None, Suchtext="Zwei")]).evidence_hash != base.evidence_hash


def test_invalid_input() -> None:
    with pytest.raises(ValueError, match="Zeile 1: Name fehlt"):
        group_candidates([{"Name": " "}])
    with pytest.raises(TypeError, match="match_row"):
        group_candidates([row(Treffer="Enzyme")])
    with pytest.raises(TypeError, match="Bestand"):
        group_candidates([], inventory="Muster GmbH")
    with pytest.raises(TypeError, match="Schlüssel"):
        group_candidates([], previous="name|muster|")
    with pytest.raises(ValueError, match="Entscheidung"):
        group_candidates([], decisions={"name|muster|": {"status": "neu"}})
