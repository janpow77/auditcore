"""Keine Kennzahl ohne Methode, keine geänderte Berechnung ohne neue Fassung."""

import json
import re
from collections import defaultdict
from dataclasses import fields
from datetime import date
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from types import ModuleType

import pytest

from auditcore_company_branch_research import (
    Branch,
    Event,
    Hit,
    Measure,
    Paragraph,
    Population,
    Snapshot,
    StepCheck,
    Unit,
    activity,
    activity_intensity,
    clauses,
    evidence_strength,
    group_candidates,
    indicators,
    innovation_signals,
    intervals,
    method,
    methods,
    network_summary,
    period_compare,
    periods,
    quality,
    regions,
    review_sample,
    rules,
    run_funnel,
    sample_result,
    sector_summary,
    self_reference,
    step_quality,
    summary,
)

package_methods = import_module("auditcore_company_branch_research.methods")
LOCK = Path(__file__).with_name("methods_lock.json")
BRANCH = Branch(("Enzyme", "Antikörper"), ("Apotheke",))
SENTENCES = (
    "Wir entwickeln Enzyme für die Industrie.",
    "Seit 1990 produzieren wir Antikörper für Labore.",
    "Unsere Kunden entwickeln Enzyme für viele Zwecke.",
    "Wir vertreiben Enzyme namhafter Marken im Fachhandel.",
    "Wir suchen eine Laborkraft (m/w/d) für Enzyme.",
    "Wir entwickeln keine Enzyme, wir kaufen sie ein.",
    "Wir vertreiben nicht nur, sondern entwickeln auch Enzyme.",
    "Wir liefern Enzyme, die wir in Kassel herstellen.",
    "Die Enzyme wurden von uns in Kassel entwickelt.",
    "Unsere eigene Forschung gilt neuen Enzymen und Enzyme sind unser Thema.",
    "We are developing enzymes and Enzyme for textiles.",
    "Die Muster GmbH entwickelt Enzyme für Labore.",
    "Wir sind ein führender Hersteller für Enzyme.",
    "Bei uns werden Enzyme hergestellt.",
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
        Unit(
            str(i),
            "bestand" if i % 3 else "kandidat",
            (f"DE71{i % 4}",),
            ("Rot",),
            ("a",),
            (m,),
            website="gelesen",
        )
        for i, m in enumerate(strengths)
    ]
    link = {"Verbund": "1", "Ziel": "b", "Quelle": "https://example.org"}
    links = [{**link, "Art": "vorhaben", "Schlüssel": key} for key in "abc"]
    links.append({**link, "Art": "webverweis", "Schlüssel": "a"})
    return [
        activity_intensity(pages, BRANCH, own_names=["Muster GmbH"]),
        *strengths,
        *innovation_signals(
            BRANCH, projects=[signal, other], patents=[signal, other], paragraphs=pages
        ),
        *sector_summary(
            units,
            population={
                "DE711": Population(1000, "2025", "Amt"),
                "DE712": Population(90_000, "2025", "Amt"),
            },
            sources={"a": True},
        ),
        *network_summary(links),
        *period_compare(
            Snapshot(date(2025, 1, 1), tuple((k,) for k in "abc"), "1"),
            Snapshot(date(2026, 1, 1), tuple((k,) for k in "cdef"), "2"),
            [Event("d", "gruendung", date(2025, 2, 1), "Auszug")],
        ),
        *run_funnel(read=9, matched=5, proposed=4, accepted=1, excluded={"Doppelt": 1}),
        *step_quality([StepCheck("fach_richtig", key, key != "a", "Durchsicht") for key in "abc"]),
        sample_result(
            review_sample("abcdefgh", seed=1, size=3),
            dict.fromkeys(review_sample("abcdefgh", seed=1, size=3).ids, False),
            group="vorgeschlagen",
            base="Lauf 1",
        ),
    ]


# Module, deren feste Werte und Regelmuster zur Berechnung der Methode gehören.
CONSTANTS: dict[str, tuple[ModuleType, ...]] = {
    "taetigkeitsintensitaet": (activity, clauses, self_reference, package_methods),
    "eigene_entwicklung": (activity, clauses, self_reference, indicators),
    "gefoerderte_vorhaben": (indicators,),
    "patentfamilien": (indicators,),
    "belegstaerke": (rules,),
    "zeitvergleich": (periods,),
    "gemeinsame_vorhaben": (summary,),
    "webverweise": (summary,),
    "dichte": (regions, intervals, package_methods),
    "dichte_geglaettet": (regions,),
    "stichprobe": (quality, intervals),
    "guete_je_schritt": (quality, intervals, package_methods),
    "trichter": (quality,),
}
SUMMARY = (summary, package_methods, regions)


def _plain(value: object) -> object:
    """Feste Darstellung ohne zufällige Reihenfolge."""
    if isinstance(value, re.Pattern):
        return value.pattern, value.flags
    if isinstance(value, (set, frozenset)):
        return sorted(map(repr, value))
    if isinstance(value, tuple):
        return tuple(map(_plain, value))
    if callable(value):
        return getattr(value, "__qualname__", "")
    if isinstance(value, dict):
        return sorted((repr(key), repr(_plain(entry))) for key, entry in value.items())
    return value


def _constants(module: ModuleType) -> list[tuple[str, str]]:
    kinds = (str, int, float, tuple, dict, set, frozenset, re.Pattern)
    return [
        (name, repr(_plain(value)))
        for name, value in sorted(vars(module).items())
        if name.isupper() and isinstance(value, kinds)
    ]


def _fingerprints() -> dict[str, str]:
    found: dict[str, list[object]] = defaultdict(list)
    for m in _all_measures():
        found[m.method_key].append((m.wert, m.zaehler, m.nenner, m.bezug, m.einzelwerte, m.hinweis))
    for key, values in found.items():
        values.extend(_constants(module) for module in CONSTANTS.get(key, SUMMARY))
    return {key: sha256(repr(value).encode()).hexdigest()[:16] for key, value in found.items()}


@pytest.mark.parametrize(
    "module,name,value,key",
    [
        (clauses, "_NOT", re.compile("niemals"), "taetigkeitsintensitaet"),
        (clauses, "MAX_CLAUSE_WORDS", 50, "eigene_entwicklung"),
        (activity, "_MIN_WORDS", 6, "taetigkeitsintensitaet"),
        (package_methods, "SMALL_SHARE", 19, "taetigkeitsintensitaet"),
        (package_methods, "SMALL_COUNT", 6, "bestand_je_gebiet"),
        (indicators, "_TITLE_WORDS", 3, "gefoerderte_vorhaben"),
        (rules, "_POINTS", {"stark": 21, "mittel": 8, "schwach": 1}, "belegstaerke"),
    ],
)
def test_lock_notices_changed_rules(
    monkeypatch: pytest.MonkeyPatch, module: ModuleType, name: str, value: object, key: str
) -> None:
    before = _fingerprints()[key]
    monkeypatch.setattr(module, name, value)
    assert _fingerprints()[key] != before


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
