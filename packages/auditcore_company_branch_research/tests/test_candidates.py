"""Eine Zeile je Einrichtung, Stand der Entscheidung und Stabilität."""

from itertools import permutations

import pytest

from auditcore_company_branch_research import Candidate, Hit, group_candidates, places
from auditcore_company_branch_research.rules import contributions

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


def decision(
    candidate: Candidate, status: str = "abgelehnt", decided_at: str = "2026-12-22T10:00:00+00:00"
) -> dict[str, dict[str, object]]:
    return {
        candidate.key: {
            "status": status,
            "decided_at": decided_at,
            "keys": list(candidate.keys),
            "names": list(candidate.names),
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
    assert found.key == "name|muster|kassel" and found.keys == (found.key,)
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
        "Klären, Ortsangabe passt zu mehreren Einrichtungen gleichen Namens",
    )
    assert found["name|muster|"].clarify and not found["name|muster|kassel"].clarify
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
    found = one([row()], inventory=[{"Name": "Muster AG", "Ort": "Kassel"}, "Beispiel GmbH"])
    assert found.status == "im_bestand" and found.inventory == ("Muster AG",)
    assert found.notes == ("Abweichende Rechtsform",)
    stock = [{"Name": "Muster GmbH", "Ort": "Kassel"}]
    same = one([row()], inventory=stock, decisions=decision(one([row()])))
    assert same.status == "im_bestand" and same.notes == ()


def test_previous_and_decisions() -> None:
    before = one([row()])
    assert one([row()], previous=[before.keys]).status == "bekannt_offen"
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


def test_inventory_at_another_place_is_shown() -> None:
    """Ein gleicher Name an anderem Ort sperrt nicht, er ist zu klären."""
    stock: dict[str, object] = {"Name": "Muster AG", "Ort": "Fulda"}
    found = one([row()], inventory=[stock])
    assert found.status == "neu" and found.inventory == ()
    assert "Klären, gleicher Name im Bestand an anderem Ort: Muster AG (Fulda)" in found.notes
    # Dieselbe Kennung derselben Quelle belegt die Identität auch bei anderem Ort.
    stock |= {"Quellsystem": "bund", "Organisations_ID": 7}
    assert one([row(Organisations_ID="7")], inventory=[stock]).status == "im_bestand"


def test_rejection_does_not_spread_to_other_places() -> None:
    before = one([row()])
    found = one([row(number="2", Ort="Fulda")], decisions=decision(before))
    assert found.status == "neu"
    assert one([row(number="2", Ort="Fulda")], previous=[before.keys]).status == "neu"
    # Ohne Ort im Beleg gilt die Entscheidung, solange nur ein Ort in Frage kommt.
    assert one([row(Ort="")], decisions=decision(before)).status == "abgelehnt"
    both = {**decision(before), **decision(one([row(Ort="Fulda")]))}
    assert one([row(Ort="")], decisions=both).status == "neu"


def test_latest_decision_counts() -> None:
    named = one([row()])
    coded = one([row(number="2", Quellsystem="cordis", Organisations_ID="7")])
    rows = [row(), row(number="2", Quellsystem="cordis", Organisations_ID="7")]
    old, new = "2026-01-01", "2026-06-01T08:00:00+02:00"
    for first, second, status in ((old, new, "abgelehnt"), (new, old, "zurueckgestellt")):
        stored = {
            **decision(named, "zurueckgestellt", first),
            **decision(coded, "abgelehnt", second),
        }
        # Belege beider Entscheidungen sind bekannt, keiner legt erneut vor.
        assert one(rows, decisions=stored).status == status
        assert one(rows, decisions=dict(reversed(stored.items()))).status == status


def test_decision_of_another_source_code_is_not_used() -> None:
    old = one([row(number="1", Quellsystem="cordis", Organisations_ID="1")])
    new = row(number="2", Quellsystem="cordis", Organisations_ID="2")
    assert one([new], decisions=decision(old)).status == "neu"


def test_decision_about_another_name_is_marked() -> None:
    before = one([row("Muster AG")])
    found = one([row("Muster GmbH")], decisions=decision(before))
    assert found.status == "abgelehnt" and "Entscheidung betraf: Muster AG" in found.notes


@pytest.mark.parametrize(
    "first,second,text,status",
    [
        # Gleiche Fundstelle, neuer Text mit stärkerem Beleg.
        (WEAK, STRONG, "Zwei", "neuer_beleg"),
        # Gleicher Text, nur die Regeln bewerten ihn jetzt stärker.
        (WEAK, STRONG, "Eins", "neuer_beleg"),
        (STRONG, WEAK, "Zwei", "abgelehnt"),
        (STRONG, STRONG, "Zwei", "abgelehnt"),
    ],
)
def test_stronger_evidence_at_the_same_place(
    first: Hit, second: Hit, text: str, status: str
) -> None:
    before = one([row(Treffer=(first,), Suchtext="Eins")])
    found = one([row(Treffer=(second,), Suchtext=text)], decisions=decision(before))
    assert found.status == status
    marked = any(note.startswith("Neue Regelfassung") for note in found.notes)
    assert marked == (status == "neuer_beleg" and text == "Eins")


def test_middle_evidence_after_rejecting_only_a_name() -> None:
    before = one([row(Treffer=(NAMED,))])
    rows = [row(Treffer=(NAMED,)), row(number="2", Treffer=(MIDDLE,))]
    assert one(rows, decisions=decision(before)).status == "neuer_beleg"


@pytest.mark.parametrize("field", ["evidence", "keys", "names", "decided_at"])
def test_incomplete_decision_is_refused(field: str) -> None:
    stored = decision(one([row()]))
    del stored["name|muster|kassel"][field]
    with pytest.raises(ValueError, match=field):
        group_candidates([row()], decisions=stored)


def test_unreadable_evidence_is_refused() -> None:
    stored = decision(one([row()]))
    stored["name|muster|kassel"]["evidence"] = ["abc"]
    with pytest.raises(ValueError, match="evidence"):
        group_candidates([row()], decisions=stored)


@pytest.mark.parametrize(
    "left,right,same",
    [
        ("Frankfurt am Main", "Frankfurt an der Oder", False),
        ("Frankfurt am Main", "Frankfurt (Oder)", False),
        ("Frankfurt/M.", "60311 Frankfurt am Main", True),
        ("Neustadt (Hessen)", "Neustadt an der Weinstraße", False),
        ("Neustadt", "Neustadt (Hessen)", True),
        ("Frankfurt am Main", "Frankfurt am Main, Hessen", True),
        ("Frankfurt am Main", "Frankfurt am Main, Deutschland", True),
        ("Frankfurt am Main", "Frankfurt am Main (Höchst)", True),
        ("Frankfurt am Main (Höchst)", "Frankfurt/Main-Sachsenhausen", True),
        ("Bad Homburg v. d. H.", "Bad Homburg v. d. Höhe", True),
        ("Kassel, Hessen", "Kassel Deutschland", True),
        ("Kassel", "Kassel (Nord)", True),
        ("Friedberg, Hessen", "Friedberg, Bayern", False),
        ("Friedberg (Hess)", "61169 Friedberg Hessen", True),
        ("Halle, Sachsen-Anhalt", "Halle, NRW", False),
        ("Frankfurt, Hessen", "Frankfurt, Brandenburg", False),
        ("Königstein im Taunus", "Königstein, Sachsen", False),
        ("Königstein im Taunus, Hessen", "Königstein, Hessen", True),
        ("Neustadt (Hessen)", "Neustadt, Sachsen", False),
        ("Neustadt in Sachsen", "Neustadt Sachsen", True),
        ("Friedberg", "Friedberg, Bayern", True),
        ("Hessen", "Friedberg, Bayern", False),
        ("Hamburg", "Hamburg, Deutschland", True),
        ("Deutschland", "Kassel", True),
        ("Germany, Kassel", "Kassel", True),
        ("Germany, Kassel", "Germany, Fulda", False),
        ("34117, Kassel", "36037, Fulda", False),
        ("Hessen, Friedberg", "Friedberg, Bayern", False),
        ("Berlin", "Berlin, Berlin", True),
        ("Freie und Hansestadt Hamburg", "Hamburg", True),
        ("Hansestadt Bremen", "Bremen", True),
        ("Berlin", "Hamburg", False),
        ("Bremen", "Kassel", False),
        ("Land Hessen", "Hessen", True),
        ("Freistaat Bayern", "Friedberg, Hessen", False),
        # Ohne Liste der Flüsse und Länder nicht entscheidbar, deshalb zwei Zeilen.
        ("Frankfurt am Main", "Frankfurt, Hessen", False),
        ("Kassel (Nord)", "Kassel (Süd)", False),
    ],
)
def test_place_suffix(left: str, right: str, same: bool) -> None:
    found = group_candidates([row(Ort=left), row(number="2", Ort=right)])
    assert (len(found) == 1) is same


def test_ambiguous_place_is_not_guessed() -> None:
    places = ("Frankfurt", "Frankfurt am Main", "Frankfurt (Oder)")
    found = group_candidates([row(number=str(i), Ort=p) for i, p in enumerate(places)])
    assert len(found) == 3


def test_merged_spellings_and_extras_are_named() -> None:
    rows = [
        row("Müller GmbH"),
        row("Muller GmbH", "2"),
        row("Mueller GmbH - Abteilung A", "3", Ort="Kassel (Nord)"),
        *(row(f"Müller GmbH, Halle {i}", f"h{i}") for i in range(4)),
    ]
    found = one(rows)
    assert "Abweichende Schreibweise" in found.notes
    assert any("und 2 weitere" in note for note in found.notes)
    assert "Ort in einzelnen Belegen ohne Zusatz oder Land" in found.notes


def test_decision_survives_missing_source_and_later_place() -> None:
    """Fällt die Quelle mit der Kennung aus, gilt die Entscheidung über den Namen weiter."""
    cordis = row(number="1", Quellsystem="cordis", Organisations_ID="7")
    bund = row(number="2")
    before = one([cordis, bund])
    assert before.key == "id|cordis|7"
    assert one([bund], decisions=decision(before)).status == "abgelehnt"
    without_place = one([row(Ort="")])
    assert one([bund], decisions=decision(without_place)).status == "neuer_beleg"
    assert one([row(Ort=""), cordis], previous=[without_place.keys]).status == "bekannt_offen"


def test_place_directory_alone_needs_clarification() -> None:
    place = Hit("verzeichniseintrag", "Ortsverzeichnis", "schwach")
    device = Hit("verzeichniseintrag", "EUDAMED-Akteur", "schwach")
    alone = one([row(Treffer=(place,))])
    assert alone.clarify and "Klären, nur im Ortsverzeichnis gefunden" in alone.notes
    assert alone.strength == "schwach" and alone.points == 1
    assert not one([row(Treffer=(place,)), row(number="2")]).clarify
    assert not one([row(Treffer=(device,))]).clarify
    stock = [{"Name": "Muster GmbH", "Ort": "Kassel"}]
    assert not one([row(Treffer=(place,))], inventory=stock).clarify
    assert one([row()], inventory=[{"Name": "Muster GmbH", "Ort": "Fulda"}]).clarify
    # Ein Verzeichniseintrag belegt keine Tätigkeit und legt eine Ablehnung nicht wieder vor.
    before = one([row(Treffer=(NAMED,))])
    more = [row(Treffer=(NAMED,)), row(number="2", Treffer=(device,))]
    assert one(more, decisions=decision(before)).status == "abgelehnt"


def test_rejection_survives_a_more_exact_place() -> None:
    before = one([row(Ort="Frankfurt am Main")])
    for place in ("Frankfurt am Main, Hessen", "Frankfurt am Main (Höchst)", "Frankfurt"):
        assert one([row(Ort=place)], decisions=decision(before)).status == "abgelehnt"
        assert one([row(Ort=place)], previous=[before.keys]).status == "bekannt_offen"


HESSE, BAVARIA = "Friedberg, Hessen", "Friedberg, Bayern"


def test_place_without_state_never_joins_two_states() -> None:
    rows = [row(number=str(i), Ort=p) for i, p in enumerate((HESSE, BAVARIA, "Friedberg"))]
    for order in permutations(rows):
        found = {c.places[0]: c for c in group_candidates(order)}
        assert len(found) == 3
        assert found["Friedberg"].clarify and not found[HESSE].clarify
        assert "Friedberg, Bayern" in " ".join(found[HESSE].notes)
    # Auch zwei Quellen mit eigener Kennung verbindet die offene Angabe nicht.
    coded = [
        row(number=f"{system}{place}", Ort=place, Quellsystem=system, Organisations_ID=system)
        for system, place in (("a", HESSE), ("a", "Friedberg"), ("b", BAVARIA), ("b", "Friedberg"))
    ]
    assert len(group_candidates(coded)) == 2


def test_state_separates_decisions_and_stock() -> None:
    hesse, bavaria = one([row(Ort=HESSE)]), one([row(Ort=BAVARIA)])
    assert one([row(Ort=BAVARIA)], decisions=decision(hesse)).status == "neu"
    assert one([row(Ort=BAVARIA)], previous=[hesse.keys]).status == "neu"
    assert one([row(Ort="Friedberg")], decisions=decision(hesse)).status == "abgelehnt"
    both = {**decision(hesse), **decision(bavaria)}
    assert one([row(Ort="Friedberg")], decisions=both).status == "neu"
    opened = decision(one([row(Ort="Friedberg")]))
    assert one([row(Ort=HESSE)], decisions=opened).status == "abgelehnt"
    rows = [row(Ort=HESSE), row(number="2", Ort=BAVARIA)]
    assert {c.status for c in group_candidates(rows, decisions=opened)} == {"neu"}

    stock = [{"Name": "Muster GmbH", "Ort": HESSE}]
    other = one([row(Ort=BAVARIA)], inventory=stock)
    assert other.status == "neu" and other.clarify
    twice = [*stock, {"Name": "Muster GmbH", "Ort": BAVARIA}]
    unsure = one([row(Ort="Friedberg")], inventory=twice)
    assert unsure.status == "im_bestand" and unsure.clarify
    assert not one([row(Ort=HESSE)], inventory=twice).clarify
    # Ein Eintrag ohne Land oder Ort darf nicht still zu beiden Einrichtungen gehören.
    for place in ("Friedberg", ""):
        opened_stock = [{"Name": "Muster GmbH", "Ort": place}]
        both_found = group_candidates(rows, inventory=opened_stock)
        assert [(c.status, c.clarify) for c in both_found] == [("im_bestand", True)] * 2
        assert one([row(Ort=HESSE)], inventory=opened_stock).clarify is (not place)


OPEN = "Klären, Ort {} offen"
VAGUE = "Ort {} ungenauer als heute"
LESS = "Ort heute ungenauer als {}"


@pytest.mark.parametrize(
    ("stored", "today", "note"),
    [
        ("", "Fulda", OPEN),
        ("Deutschland", "Fulda", OPEN),
        ("", HESSE, OPEN),
        ("Hessen", HESSE, OPEN),
        ("Friedberg", HESSE, VAGUE),
        ("Frankfurt", "Frankfurt am Main", VAGUE),
        ("Fulda", "Fulda", ""),
        ("Berlin", "Berlin", ""),
        ("Hamburg", "Hamburg, Deutschland", ""),
        ("Bremen", "Bremen, Bremen", ""),
        (HESSE, "Friedberg", LESS),
        ("Frankfurt am Main", "Frankfurt", LESS),
    ],
)
def test_vague_stored_place_is_never_silent(stored: str, today: str, note: str) -> None:
    earlier = one([row(Ort=stored)])
    found = {
        "im Bestand": one([row(Ort=today)], inventory=[{"Name": "Muster GmbH", "Ort": stored}]),
        "in der Entscheidung": one([row(Ort=today)], decisions=decision(earlier)),
        "im früheren Lauf": one([row(Ort=today)], previous=[earlier.keys]),
    }
    states = [candidate.status for candidate in found.values()]
    assert states == ["im_bestand", "abgelehnt", "bekannt_offen"]
    for where, candidate in found.items():
        assert candidate.clarify is (note == OPEN)
        gaps = [text for text in candidate.notes if "ungenauer" in text or text.endswith(" offen")]
        assert gaps == ([note.format(where)] if note else [])


def test_plain_stock_name_or_same_code() -> None:
    assert one([row(Ort="Fulda")], inventory=["Muster GmbH"]).clarify
    coded = {"Quellsystem": "x", "Organisations_ID": "1"}
    before = one([row(**{"Ort": "", **coded})])
    today = [row(**{"Ort": "Fulda", **coded})]
    assert not one(today, inventory=[{"Name": "Muster GmbH", **coded}]).clarify
    assert not one(today, decisions=decision(before)).clarify
    assert not one(today, previous=[before.keys]).clarify
    # Ein genauer Eintrag genügt.
    both = ["Muster GmbH", {"Name": "Muster GmbH", "Ort": "Fulda"}]
    assert not one([row(Ort="Fulda")], inventory=both).clarify


def test_same_name_with_other_place_shows_the_earlier_decision() -> None:
    state, today = one([row(Ort="Hessen")]), [row(Ort="Fulda")]
    text = "Klären, gleicher Name {} mit anderer Ortsangabe: "
    note = text.format("in einer Entscheidung") + "Muster GmbH (hessen)"
    rejected = one(today, decisions=decision(state), previous=[state.keys])
    assert rejected.status == "neu" and rejected.clarify and rejected.notes == (note,)
    known = one(today, decisions=decision(state), previous=[one(today).keys])
    assert known.status == "bekannt_offen" and known.notes == (note,)
    seen = one(today, previous=[state.keys])
    assert seen.status == "neu" and seen.clarify
    assert seen.notes == (text.format("im früheren Lauf") + "muster (hessen)",)


def test_vague_place_fits_several_stored_entries() -> None:
    hesse, bavaria = one([row(Ort=HESSE)]), one([row(Ort=BAVARIA)])
    today = [row(Ort="Friedberg")]
    unsure = one(today, decisions={**decision(hesse), **decision(bavaria)})
    assert unsure.status == "neu" and unsure.clarify
    unsure = one(today, previous=[hesse.keys, bavaria.keys])
    assert unsure.status == "neu" and unsure.clarify
    # Genau wiedergefundene Einträge verweisen nicht auf andere.
    assert one([row(Ort=HESSE)], previous=[hesse.keys, bavaria.keys]).notes == ()


def test_same_code_needs_no_note_for_a_vaguer_place() -> None:
    coded = {"Quellsystem": "x", "Organisations_ID": "1"}
    before = one([row(**{"Ort": HESSE, **coded})])
    today = [row(**{"Ort": "Friedberg", **coded})]
    stock = [{"Name": "Muster GmbH", "Ort": HESSE, **coded}]
    assert one(today, inventory=stock).notes == ()
    assert one(today, decisions=decision(before)).notes == ()
    assert one(today, previous=[before.keys]).notes == ()


@pytest.mark.parametrize("place", ["Deutschland", "Hessen", ""])
def test_country_or_state_is_an_open_place(place: str) -> None:
    assert one([row(Ort=place)]).notes == ("Ort offen",)


def test_nonprofit_form_is_named() -> None:
    found = one([row(), row("Muster gGmbH", "2")])
    assert "Abweichende Rechtsform" in found.notes


def test_same_name_and_place_with_another_code_was_not_seen_before() -> None:
    before = one([row(Quellsystem="cordis", Organisations_ID="1")])
    other = row(number="2", Quellsystem="cordis", Organisations_ID="2")
    assert one([other], previous=[before.keys]).status == "neu"
    assert one([row()], previous=[before.keys]).status == "bekannt_offen"


def test_stock_found_by_name_without_place() -> None:
    def found(name: str, *stock: dict[str, object], **fields: object) -> tuple[str, bool, str]:
        candidate = one([row(name, **{"Ort": "", **fields})], inventory=stock)
        return candidate.status, candidate.clarify, " ".join(candidate.notes)

    kassel: dict[str, object] = {"Name": "Muster GmbH", "Ort": "Kassel"}
    status, clarify, notes = found("Muster GmbH", kassel)
    assert (status, clarify) == ("im_bestand", False) and "Nur über den Namen" in notes
    status, clarify, notes = found("Muster GmbH", kassel, {**kassel, "Ort": "Fulda"})
    assert (status, clarify) == ("im_bestand", True) and "mehrere gleichnamige" in notes
    coded = [{**kassel, "Quellsystem": "x", "Organisations_ID": number} for number in "12"]
    status, clarify, notes = found("Muster GmbH", *coded)
    assert (status, clarify) == ("im_bestand", True) and "mehrere gleichnamige" in notes
    status, clarify, notes = found("Muster AG", kassel)
    assert (status, clarify) == ("im_bestand", True) and "andere Rechtsform" in notes
    written_out = found("Muster Gesellschaft mit beschränkter Haftung", kassel)
    assert not written_out[1] and "Rechtsform" not in written_out[2]
    # Eine gemeinsame Kennung oder ein bekannter Ort braucht den Hinweis nicht.
    coded = {**kassel, "Quellsystem": "bund", "Organisations_ID": "7"}
    assert "Nur über" not in found("Muster GmbH", coded, Organisations_ID="7")[2]
    assert "Nur über" not in found("Muster GmbH", kassel, Ort="Kassel")[2]


def test_one_name_at_many_places_stays_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gezählt werden Ortsvergleiche; Zeit hinge vom Rechner und der Abdeckungsmessung ab."""
    compared = 0
    within = places._within

    def counted(general: str, exact: str) -> bool:
        nonlocal compared
        compared += 1
        return within(general, exact)

    monkeypatch.setattr(places, "_within", counted)
    assert len(group_candidates([row(number=str(i), Ort=f"Ort{i}") for i in range(100)])) == 100
    # Je Ortspaar einmal in beide Richtungen, für den Hinweis auf andere Orte.
    assert 0 < compared <= 2 * 100**2


@pytest.mark.parametrize("strengths", list(permutations(("stark", "mittel", "schwach"))))
def test_strongest_hit_of_a_kind_counts(strengths: tuple[str, ...]) -> None:
    hits = [Hit("fachwort_titel", strength, strength) for strength in strengths]
    assert contributions(hits, 1, 1)[0] == ("fachwort_titel", 20)
    assert contributions(hits[:2], 1, 1)[0][1] == (20 if "stark" in strengths[:2] else 8)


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
        group_candidates([], previous=("name|muster|",))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Entscheidung"):
        group_candidates([], decisions={"name|muster|": {"status": "neu"}})
