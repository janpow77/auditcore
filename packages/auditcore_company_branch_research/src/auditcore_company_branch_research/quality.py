"""Prüfbare Güte: Stichproben mit Obergrenze, Güte je Schritt und Trichter je Lauf."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .coverage import ReviewSample
from .intervals import upper_bound, wilson_interval
from .methods import NOT_PROVEN, Measure, Reference, measure, share

# Was in der jeweiligen Grundmenge ein Fehler ist.
SAMPLES = {
    "knapp_verworfen": "gehört doch zum Fachgebiet",
    "vorgeschlagen": "gehört nicht zum Fachgebiet",
}
STEPS = {
    "webseite_zugeordnet": "Webseite gehört zur Einrichtung",
    "webseite_lesbar": "Webseite war lesbar",
    "fach_richtig": "Fachliche Einordnung stimmt",
    "quelle_stabil": "Quelle lieferte im erwarteten Aufbau",
}
STAGES = ("gelesen", "passend", "vorgeschlagen", "aufgenommen")
UNCHECKED = "noch nicht geprüft"


def sample_result(
    sample: ReviewSample, errors: Mapping[str, bool], *, group: str, base: str
) -> Measure:
    """Obergrenze der Fehler in der Grundmenge einer mit review_sample gezogenen Stichprobe.

    ``errors`` nennt je gezogenem Fall, ob er ein Fehler ist; ``base`` beschreibt die
    Grundmenge, etwa Lauf und Auswahlregel. Jeder gezogene Fall muss beurteilt sein.
    """
    if group not in SAMPLES or not base.strip():
        raise ValueError("Stichprobe braucht eine bekannte Gruppe und eine Beschreibung.")
    if sample.allocation:
        raise ValueError("Die Obergrenze gilt nur für eine Auswahl ohne Schichten.")
    if set(errors) != set(sample.ids):
        raise ValueError("Genau die gezogenen Fälle beurteilen, keinen auslassen.")
    size, found = len(sample.ids), sum(errors.values())
    bound = upper_bound(sample.population, size, found) if size else None
    return measure(
        "stichprobe",
        bound,
        count=found,
        total=size,
        subject=(group, base.strip()),
        evidence=[Reference("", key, SAMPLES[group]) for key in sample.ids if errors[key]],
        parts=[
            ("grundmenge", sample.population),
            ("startwert", sample.seed),
            ("obergrenze_anteil", bound / sample.population if bound is not None else None),
        ],
        notes=["gilt nur für diese Grundmenge" if size else NOT_PROVEN],
    )


@dataclass(frozen=True)
class StepCheck:
    """Eine von Hand geprüfte Entscheidung eines Verarbeitungsschritts."""

    step: str
    key: str
    correct: bool
    source: str

    def __post_init__(self) -> None:
        if self.step not in STEPS or not self.key.strip() or not self.source.strip():
            raise ValueError("Prüfung braucht einen bekannten Schritt, Schlüssel und Nachweis.")


def step_quality(checks: Iterable[StepCheck]) -> tuple[Measure, ...]:
    """Anteil richtiger Ergebnisse je Schritt mit Vertrauensbereich (Wilson, 95 %)."""
    found: dict[str, dict[str, StepCheck]] = defaultdict(dict)
    for check in checks:
        if check.key in found[check.step]:
            raise ValueError(f"{check.key} ist im Schritt {check.step} doppelt geprüft.")
        found[check.step][check.key] = check
    result = []
    for step in STEPS:
        rows = [found[step][key] for key in sorted(found[step])]
        if not rows:
            result.append(measure("guete_je_schritt", None, subject=(step,), notes=[UNCHECKED]))
            continue
        good = sum(row.correct for row in rows)
        low, high = wilson_interval(good, len(rows))
        result.append(
            share(
                "guete_je_schritt",
                good,
                len(rows),
                subject=(step,),
                evidence=[Reference(row.source, row.key) for row in rows if not row.correct],
                parts=[("untere_grenze", low), ("obere_grenze", high)],
            )
        )
    return tuple(result)


def run_funnel(
    *, read: int, matched: int, proposed: int, accepted: int, excluded: Mapping[str, int]
) -> tuple[Measure, ...]:
    """Trichter eines Laufs. ``excluded`` nennt je Grund die ausgeschlossenen Vorschläge.

    Gelesen und passend zählen Registerzeilen, die übrigen Stufen Einrichtungen.
    """
    counts = (read, matched, proposed, accepted)
    open_cases = proposed - accepted - sum(excluded.values())
    if min(*counts, open_cases, *excluded.values()) < 0 or list(counts) != sorted(
        counts, reverse=True
    ):
        raise ValueError("Jede Stufe darf höchstens so groß sein wie die vorige.")
    if any(not reason.strip() for reason in excluded):
        raise ValueError("Jeder Ausschluss braucht einen Grund.")
    rows: list[tuple[tuple[str, ...], int]] = [
        ((stage,), count) for stage, count in zip(STAGES, counts, strict=True)
    ]
    rows += [(("ausgeschlossen", reason), count) for reason, count in sorted(excluded.items())]
    rows.append((("offen",), open_cases))
    return tuple(measure("trichter", count, count=count, subject=key) for key, count in rows)
