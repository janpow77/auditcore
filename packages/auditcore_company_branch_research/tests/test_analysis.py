"""Kennzahlen je Einrichtung, für Branche und Region sowie im Zeitvergleich."""

from datetime import date

import pytest

from auditcore_company_branch_research import (
    Branch,
    Event,
    History,
    Hit,
    Measure,
    Paragraph,
    Population,
    Proof,
    Snapshot,
    Unit,
    evidence_strength,
    group_candidates,
    innovation_signals,
    network_summary,
    period_compare,
    profile,
    sector_summary,
)

BRANCH = Branch(("Enzyme",))
TITLE = Hit("fachwort_titel", "Enzyme", "stark")
NAME = Hit("fachwort_name", "Biotech", "stark")
WEAK = Hit("wortstamm", "protein", "schwach")


def by_subject(found: tuple[Measure, ...], key: str) -> dict[str, Measure]:
    return {" / ".join(m.bezug): m for m in found if m.method_key == key}


def test_evidence_strength() -> None:
    rows = [
        {"Name": "Muster GmbH", "Quellsystem": s, "Fundstelle": s, "Quelle": "https://example.org"}
        for s in ("bund", "tam")
    ]
    candidate = group_candidates([{**rows[0], "Treffer": (TITLE, WEAK)}, rows[1]])[0]
    found = evidence_strength(candidate)
    assert found.wert == candidate.points == 23
    assert found.einzelwerte == (
        ("fachwort_titel", 20),
        ("wortstamm", 1),
        ("weitere_belege", 1),
        ("mehrere_quellen", 1),
    )
    assert found.belege[0].quelle == "https://example.org" and found.hinweis == ""
    assert evidence_strength(group_candidates([rows[0]])[0]).hinweis == "kein fachlicher Treffer"


def test_innovation_signals() -> None:
    projects = [
        {"Quellsystem": "bund", "Verbund": "V1", "Projekt": "Enzyme", "Treffer": (TITLE,)},
        {"Quellsystem": "bund", "Verbund": "V1", "Treffer": ()},
        {"Quellsystem": "bund", "Fundstelle": "F2", "Treffer": (NAME,)},
    ]
    patents = [
        {"Quellsystem": "dpma", "Patentfamilie": "1", "Treffer": (TITLE,)},
        {"Quellsystem": "epo", "Patentfamilie": "1", "Treffer": (TITLE,)},
        {"Quellsystem": "epo", "Treffer": (TITLE,)},
    ]
    pages = [
        Paragraph("Wir entwickeln Enzyme für die Industrie.", "https://example.org/a"),
        Paragraph("Wir produzieren Enzyme für die Industrie.", "https://example.org/b"),
    ]
    found = innovation_signals(BRANCH, projects=projects, patents=patents, paragraphs=pages)
    assert [(m.method_key, m.wert, m.nenner) for m in found] == [
        ("gefoerderte_vorhaben", 1, 2),
        ("patentfamilien", 1, 1),
        ("eigene_entwicklung", 1, 2),
    ]
    assert found[0].belege[0].fundstelle == "V1" and found[0].belege[0].auszug == "Enzyme"
    assert found[1].hinweis == "1 Zeilen ohne Kennung nicht gezählt"


def test_missing_signals_are_not_zero() -> None:
    assert [m.wert for m in innovation_signals(BRANCH)] == [None, None, None]
    found = innovation_signals(BRANCH, projects=[], patents=[{"Name": "A"}], paragraphs=[])
    assert [m.wert for m in found] == [None, None, None]
    assert found[0].hinweis == "nicht belegt; keine Vorhaben gefunden"
    assert "1 Zeilen ohne Kennung" in found[1].hinweis
    with pytest.raises(TypeError):
        innovation_signals(BRANCH, projects=[{"Fundstelle": "1", "Treffer": "Enzyme"}])


def test_sector_summary() -> None:
    strengths = [Measure(value, None, None, "belegstaerke", "1.0") for value in (10, 20, None)]
    units = [
        Unit("a", "bestand", ("DE711", "de712"), ("Rot", "Weiß"), ("bund",), (strengths[0],)),
        Unit("b", "bestand", ("DE711",), ("Rot",), ("bund", "tam"), (strengths[1],)),
        Unit("c", "bestand", ("DE7",), (), (), (strengths[2],)),
        Unit("d", "kandidat", ("DE711",)),
    ]
    people = {"DE711": Population(200_000, "31.12.2025", "Statistisches Landesamt")}
    found = sector_summary(units, population=people, sources={"bund": True, "tam": False})
    stock = by_subject(found, "bestand_je_gebiet")
    assert {key: m.wert for key, m in stock.items()} == {
        "DE711": 2,
        "DE712": 1,
        "ohne Kreisangabe": 1,
        "gesamt": 3,
    }
    assert stock["gesamt"].hinweis == "kleine Fallzahl: 3"
    assert by_subject(found, "kandidaten_je_gebiet")["gesamt"].wert == 1
    density = by_subject(found, "dichte")
    assert density["DE711"].wert == 1.0 and density["DE711"].nenner == 200_000
    assert density["DE711"].belege[0].fundstelle == "Stand 31.12.2025"
    assert density["DE712"].wert is None and "ohne Kreisangabe" not in density
    fields = by_subject(found, "taetigkeitsfelder")
    assert [(k, m.zaehler) for k, m in fields.items()] == [
        ("Rot", 2),
        ("Weiß", 1),
        ("ohne Angabe", 1),
    ]
    spread = by_subject(found, "verteilung")["belegstaerke / 1.0"]
    assert spread.wert == 15 and (spread.zaehler, spread.nenner) == (2, 3)
    assert spread.einzelwerte[0] == ("kleinster", 10) and "1 ohne Wert" in spread.hinweis
    sources = by_subject(found, "quellenabdeckung")
    assert sources["bund"].zaehler == 2 and sources["tam"].wert is None


def test_warnings_at_the_numbers() -> None:
    people = {"DE711": Population(200_000, "2025", "Amt")}
    several = Unit("a", "bestand", ("DE711",), ("Rot", "Weiß"))
    found = sector_summary([several], population=people)
    assert "nicht addierbar" in by_subject(found, "taetigkeitsfelder")["Rot"].hinweis
    density = by_subject(found, "dichte")["DE711"].hinweis
    assert "nicht Wirtschaftskraft" in density and "nicht Betriebsstätte" in density
    assert "nicht Betriebsstätte" in by_subject(found, "bestand_je_gebiet")["DE711"].hinweis
    single = sector_summary([Unit("a", "bestand", (), ("Rot",))])
    assert "addierbar" not in by_subject(single, "taetigkeitsfelder")["Rot"].hinweis


def test_roles_and_websites() -> None:
    units = [
        Unit("a", "bestand", role="kern", own_research="ja", website="gelesen"),
        Unit("b", "bestand", role="kern", website="nicht_abrufbar"),
        Unit("c", "bestand", role="ausruester", own_research="nein"),
        Unit("d", "bestand"),
    ]
    found = sector_summary(units)
    roles = by_subject(found, "rollen")
    assert {key: m.wert for key, m in roles.items()} == {
        "kern": 0.5,
        "ausruester": 0.25,
        "unklar": 0.25,
    }
    research = by_subject(found, "eigene_forschung")
    assert (research["kern / ja"].zaehler, research["kern / ja"].nenner) == (1, 2)
    assert research["kern / nicht_belegt"].wert == 0.5
    sites = by_subject(found, "sichtbarkeit_webseite")
    assert [m.zaehler for m in sites.values()] == [0, 1, 1]
    assert "2 ohne Angabe" in sites["gelesen"].hinweis
    for wrong in ({"role": "x"}, {"own_research": "x"}, {"website": "x"}):
        with pytest.raises(ValueError):
            Unit("a", "bestand", **wrong)  # type: ignore[arg-type]


def test_distribution_with_one_value_and_large_stock() -> None:
    value = Measure(7, None, None, "belegstaerke", "1.0")
    found = sector_summary([Unit(str(i), "bestand", (), (), (), (value,)) for i in range(5)])
    assert by_subject(found, "bestand_je_gebiet")["gesamt"].hinweis == ""
    single = sector_summary([Unit("a", "bestand", (), (), (), (value,))])
    assert by_subject(single, "verteilung")["belegstaerke / 1.0"].wert == 7


def test_network_summary() -> None:
    base = {"Art": "vorhaben", "Quellsystem": "bund", "Quelle": "https://example.org/v"}
    rows = [{**base, "Schlüssel": key, "Verbund": v} for v in ("1", "2") for key in ("b", "a")]
    rows.append({**base, "Schlüssel": "c", "Verbund": "1", "Quellsystem": "cordis"})
    link = {"Art": "webverweis", "Schlüssel": "b", "Ziel": "a", "Quelle": "https://example.org/x"}
    rows += [link, link, {**link, "Ziel": "b"}]
    found = network_summary(rows)
    assert [(m.method_key, m.bezug, m.wert) for m in found] == [
        ("gemeinsame_vorhaben", ("a", "b"), 2),
        ("webverweise", ("b", "a"), 1),
    ]


def test_period_compare() -> None:
    before = Snapshot(date(2025, 1, 1), tuple((k,) for k in "abcxyz"), "1.2.0")
    after = Snapshot(date(2026, 1, 1), tuple((k,) for k in "cdefghi"), "1.3.0")
    proof = Proof(date(2025, 5, 1), "Registerauszug")
    old = Proof(date(2010, 1, 1), "Registerauszug")
    events = [
        *History("d", gegruendet_am=proof, fachlich_seit=proof).events(),
        Event("e", "zuzug", date(2025, 6, 1), "Impressum"),
        # Schon vor dem ersten Stichtag gegründet und deshalb nur neu entdeckt.
        *History("f", gegruendet_am=old, erstmals_entdeckt_am=proof).events(),
        *History("g", gegruendet_am=old, fachlich_seit=proof, erstmals_entdeckt_am=proof).events(),
        Event("h", "regelaenderung", date(2025, 9, 1), "Regelfassung 1.3.0"),
        *History("a", beendet_am=proof).events(),
        Event("b", "wegzug", date(2025, 7, 1), "Registerauszug"),
        Event("x", "fehlaufnahme", date(2025, 7, 1), "Durchsicht"),
        Event("y", "regelaenderung", date(2025, 9, 1), "Regelfassung 1.3.0"),
    ]
    found = by_subject(period_compare(before, after, events), "zeitvergleich")
    assert {key: m.wert for key, m in found.items()} == {
        "Bestand am 2025-01-01": 6,
        "gegründet": 1,
        "zugezogen": 1,
        "neu im Fach": 1,
        "Regeländerung, Zugang": 1,
        "neu entdeckt": 2,
        "beendet": 1,
        "weggezogen": 1,
        "Fehlaufnahme": 1,
        "Regeländerung, Abgang": 1,
        "nicht mehr gefunden": 1,
        "Zuordnung geändert": 0,
        "Bestand am 2026-01-01": 7,
    }
    assert found["gegründet"].belege[0].auszug == "Ereignis am 2025-05-01"
    assert found["neu entdeckt"].hinweis == "Suchregeln geändert: 1.2.0 → 1.3.0"
    assert "keine Schließung" in found["nicht mehr gefunden"].hinweis
    with pytest.raises(ValueError):
        period_compare(after, before)
    with pytest.raises(ValueError, match="Nachweis"):
        Event("a", "schliessung", date(2025, 7, 1), " ")


def test_period_compare_uses_all_keys() -> None:
    """Ein neuer Hauptschlüssel ist kein Zugang, eine Aufteilung wird benannt."""
    old = (
        ("name|muster|kassel",),
        ("id|a|1", "name|beispiel|kassel"),
        ("name|zwei|",),
        ("name|eins|kassel",),
        ("name|eins|fulda",),
    )
    new = (
        ("id|a|7", "name|muster|kassel"),
        ("id|a|1",),
        ("name|beispiel|kassel",),
        ("name|zwei|fulda",),
        ("id|b|1", "name|eins|fulda", "name|eins|kassel"),
    )
    found = by_subject(
        period_compare(Snapshot(date(2025, 1, 1), old, "1"), Snapshot(date(2026, 1, 1), new, "1")),
        "zeitvergleich",
    )
    changed = {key: m.wert for key, m in found.items() if m.wert and "Bestand" not in key}
    # Eine Aufteilung und eine Zusammenführung heben sich auf und bleiben als Beleg stehen.
    assert changed == {} and len(found["Zuordnung geändert"].belege) == 3
    with pytest.raises(ValueError, match="Candidate.keys"):
        Snapshot(date(2025, 1, 1), ("name|muster|",), "1")  # type: ignore[arg-type]


def test_projects_are_counted_once() -> None:
    title = "Neue Enzyme für die Lebensmittelindustrie"
    rows = [
        {
            "Quellsystem": "a",
            "Verbund": "V",
            "Fundstelle": 5,
            "Projekt": title,
            "Treffer": (TITLE,),
        },
        {"Quellsystem": "a", "Fundstelle": 5, "Treffer": (TITLE,)},
        {"Quellsystem": "b", "Fundstelle": "x", "Projekt": title, "Treffer": (TITLE,)},
        {"Quellsystem": "a", "Fundstelle": 6, "Förderkennzeichen": "031B0001", "Treffer": (TITLE,)},
        {"Quellsystem": "c", "Fundstelle": 6, "Förderkennzeichen": "031B 0001", "Treffer": ()},
        {"Quellsystem": "c", "Fundstelle": 7, "Projekt": "Enzyme", "Treffer": (TITLE,)},
        {"Quellsystem": "b", "Fundstelle": 8, "Projekt": "Enzyme", "Treffer": (TITLE,)},
    ]
    found = innovation_signals(BRANCH, projects=rows)[0]
    assert (found.wert, found.nenner, found.hinweis) == (4, 4, "")


def test_later_sentence_and_no_own_activity() -> None:
    page = "Wir produzieren Enzyme für Labore. Wir entwickeln Enzyme für Textilien."
    found = innovation_signals(BRANCH, paragraphs=[Paragraph(page, "https://example.org")])[2]
    assert (found.wert, found.nenner) == (1, 1)
    assert found.belege[0].auszug == "Wir entwickeln Enzyme für Textilien."
    other = Paragraph("Enzyme sind Proteine in jeder Zelle.", "https://example.org")
    empty = innovation_signals(BRANCH, paragraphs=[other])[2]
    assert empty.wert == 0 and "keine eigene Tätigkeit" in empty.hinweis


def test_profile() -> None:
    row = {
        "Name": "Muster GmbH",
        "Ort": "Kassel",
        "Quellsystem": "bund",
        "Fundstelle": "1",
        "Quelle": "https://example.org",
        "Treffer": (TITLE,),
    }
    candidate = group_candidates([row])[0]
    details = [
        {"Feld": "Ort", "Wert": "Fulda", "Quelle": "Impressum", "Stand": "22.12.2026"},
        {"Feld": "Wirtschaftszweig", "Wert": "72.10", "Fassung": "WZ 2025", "Quelle": "Register"},
    ]
    other = [
        {"Art": "vorhaben", "Schlüssel": key, "Verbund": v, "Quellsystem": "bund"}
        for v, key in (("1", candidate.key), ("1", "x"), ("2", "x"), ("2", "y"))
    ]
    found = profile(
        candidate, details, measures=[evidence_strength(candidate)], links=network_summary(other)
    )
    fields = {field.name: field for field in found.fields}
    assert fields["Ort"].text == "Kassel | Fulda" and fields["Ort"].note == "Mehrere Angaben"
    assert fields["Wirtschaftszweig"].text == "72.10 (WZ 2025)"
    assert fields["Größenangabe"].text == "nicht belegt"
    assert fields["Art der Einrichtung"].text == "Unternehmen"
    assert len(found.links) == 1 and found.measures[0].wert == 20


def test_invalid_input() -> None:
    candidate = group_candidates([{"Name": "Muster GmbH"}])[0]
    good = {"Feld": "Ort", "Wert": "Kassel", "Quelle": "Impressum"}
    for bad in ({"Feld": "Umsatz"}, {"Quelle": ""}, {"Wert": None}, {"Feld": "Wirtschaftszweig"}):
        with pytest.raises(ValueError):
            profile(candidate, [{**good, **bad}])
    for unit in (("", "bestand"), ("a", "neu")):
        with pytest.raises(ValueError):
            Unit(*unit)
    with pytest.raises(ValueError):
        Population(1000, "", "Amt")
    with pytest.raises(ValueError):
        sector_summary([Unit("a", "bestand"), Unit("a", "kandidat")])
    for row in ({"Art": "vorhaben", "Schlüssel": "a"}, {"Art": "webverweis", "Schlüssel": "a"}):
        with pytest.raises(ValueError, match="Zeile 1"):
            network_summary([row])
    with pytest.raises(ValueError):
        Event("a", "gruendung", date(2025, 1, 1), " ")
