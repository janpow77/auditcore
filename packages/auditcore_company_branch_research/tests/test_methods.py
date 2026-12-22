"""Keine Kennzahl ohne Methode, keine geänderte Berechnung ohne neue Fassung."""

import json
from collections import defaultdict
from dataclasses import fields
from datetime import date
from hashlib import sha256
from pathlib import Path

import pytest

from auditcore_company_branch_research import (
    Branch,
    Event,
    Hit,
    Measure,
    Paragraph,
    Population,
    Snapshot,
    Unit,
    activity,
    activity_intensity,
    evidence_strength,
    group_candidates,
    innovation_signals,
    method,
    methods,
    network_summary,
    period_compare,
    rules,
    sector_summary,
)

LOCK = Path(__file__).with_name("methods_lock.json")
BRANCH = Branch(("Enzyme", "Antikörper"), ("Apotheke",))
SENTENCES = (
    "Wir entwickeln Enzyme für die Industrie.",
    "Seit 1990 produzieren wir Antikörper für Labore.",
    "Unsere Kunden entwickeln Enzyme für viele Zwecke.",
    "Wir vertreiben Enzyme namhafter Marken im Fachhandel.",
    "Wir suchen eine Laborkraft (m/w/d) für Enzyme.",
    "Unsere Anfahrt führt über die Autobahn nach Norden.",
)


def _all_measures() -> list[Measure]:
    """Feste synthetische Fälle, die jede Berechnung mindestens einmal auslösen."""
    hits = tuple(Hit(kind, "x", strength) for kind, strength in rules.KINDS.items())
    rows = [
        {"Name": f"Muster {i} GmbH", "Quellsystem": s, "Fundstelle": f"{s}{n}", "Treffer": hits[i:]}
        for i in range(len(hits))
        for s, n in (("bund", 1), ("bund", 2), ("bund", 3), ("tam", 1))[: i + 1]
    ]
    pages = [Paragraph(text, f"https://example.org/{i % 4}") for i, text in enumerate(SENTENCES)]
    strengths = [evidence_strength(candidate) for candidate in group_candidates(rows)]
    signal = {"Quellsystem": "a", "Fundstelle": "1", "Patentfamilie": "1", "Treffer": hits}
    other = {**signal, "Fundstelle": "2", "Patentfamilie": "2", "Treffer": hits[:1]}
    units = [
        Unit(str(i), "bestand" if i % 3 else "kandidat", (f"DE71{i % 4}",), ("Rot",), ("a",), (m,))
        for i, m in enumerate(strengths)
    ]
    link = {"Verbund": "1", "Ziel": "b", "Quelle": "https://example.org"}
    links = [{**link, "Art": "vorhaben", "Schlüssel": key} for key in "abc"]
    links.append({**link, "Art": "webverweis", "Schlüssel": "a"})
    return [
        activity_intensity(pages, BRANCH),
        *strengths,
        *innovation_signals(
            BRANCH, projects=[signal, other], patents=[signal, other], paragraphs=pages
        ),
        *sector_summary(
            units, population={"DE711": Population(1000, "2025", "Amt")}, sources={"a": True}
        ),
        *network_summary(links),
        *period_compare(
            Snapshot(date(2025, 1, 1), frozenset("abc"), "1"),
            Snapshot(date(2026, 1, 1), frozenset("cdef"), "2"),
            [Event("d", "gruendung", date(2025, 2, 1), "Auszug")],
        ),
    ]


def _fingerprints() -> dict[str, str]:
    found: dict[str, list[object]] = defaultdict(list)
    for m in _all_measures():
        found[m.method_key].append((m.wert, m.zaehler, m.nenner, m.bezug, m.einzelwerte, m.hinweis))
    # Regelmuster gehören zur Berechnung, auch wenn die Fälle oben sie nicht alle berühren.
    patterns = [
        value.pattern for name, value in sorted(vars(activity).items()) if hasattr(value, "pattern")
    ]
    found["taetigkeitsintensitaet"].append(patterns)
    found["eigene_entwicklung"].append(patterns)
    found["belegstaerke"].append(sorted(rules._POINTS.items()) + sorted(rules.KINDS.items()))
    return {key: sha256(repr(value).encode()).hexdigest()[:16] for key, value in found.items()}


def test_every_measure_has_a_method_and_every_method_a_measure() -> None:
    measures = _all_measures()
    assert {m.method_key for m in measures} == {entry.key for entry in methods()}
    assert all(m.method_version == method(m.method_key).version for m in measures)
    with pytest.raises(ValueError, match="Keine Methode"):
        Measure(1, None, None, "innovationswahrscheinlichkeit", "1.0")


def test_changed_calculation_needs_a_new_version() -> None:
    """Schlägt der Test fehl: Fassung und Datum in methods.json erhöhen, dann den Eintrag hier."""
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    current = {f"{key}@{method(key).version}": mark for key, mark in _fingerprints().items()}
    assert current == {key: lock.get(key) for key in current}


def test_descriptions_are_complete() -> None:
    entries = methods()
    assert len({entry.key for entry in entries}) == len(entries)
    for entry in entries:
        assert all(getattr(entry, field.name) for field in fields(entry)), entry.key
        date.fromisoformat(entry.geaendert_am)
        # Ohne durchgeführte Messung steht das ausdrücklich da.
        assert "noch nicht geprüft" in entry.qualitaet or any(c.isdigit() for c in entry.qualitaet)
