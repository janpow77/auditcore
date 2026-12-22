"""Belegstärke und beobachtbare Innovationshinweise einer Einrichtung."""

from collections import defaultdict
from collections.abc import Iterable, Mapping

from .activity import Paragraph, read_paragraphs, reference
from .candidates import Candidate
from .core import Branch
from .methods import NOT_PROVEN, Measure, Reference, measure
from .organisations import field_text
from .rules import NAME_KINDS, Hit, contributions

_Row = Mapping[str, object]


def evidence_strength(candidate: Candidate) -> Measure:
    """Punkte eines Kandidaten mit den Einzelbeiträgen je Belegart."""
    parts = contributions(candidate.hits, candidate.evidence_count, len(candidate.sources))
    return measure(
        "belegstaerke",
        sum(points for _, points in parts),
        evidence=[Reference(url) for url in candidate.urls],
        parts=parts,
        notes=["" if candidate.hits else "kein fachlicher Treffer"],
    )


def _related(row: _Row) -> bool:
    hits = row.get("Treffer") or ()
    if not isinstance(hits, (tuple, list)) or not all(isinstance(hit, Hit) for hit in hits):
        raise TypeError("Treffer erfordert die Ergebnisse von match_row.")
    return any(hit.kind not in NAME_KINDS for hit in hits)


def _count(key: str, rows: Iterable[_Row] | None, fields: tuple[str, ...], label: str) -> Measure:
    if rows is None:
        return measure(key, None, notes=[NOT_PROVEN, "Quelle nicht ausgewertet"])
    groups: dict[tuple[str, str], list[_Row]] = defaultdict(list)
    unnamed = 0
    for row in rows:
        code = field_text(row, *fields)
        if code:
            groups[field_text(row, "Quellsystem") if key != "patentfamilien" else "", code].append(
                row
            )
        else:
            unnamed += 1
    skipped = f"{unnamed} Zeilen ohne Kennung nicht gezählt" if unnamed else ""
    if not groups:
        return measure(key, None, notes=[NOT_PROVEN, f"keine {label} gefunden", skipped])
    related = {k: v for k, v in groups.items() if any(_related(row) for row in v)}
    evidence = [
        Reference(field_text(row, "Quelle"), code, field_text(row, "Projekt", "Suchtext")[:300])
        for (_, code), found in sorted(related.items())
        for row in found[:1]
    ]
    return measure(
        key, len(related), count=len(related), total=len(groups), evidence=evidence, notes=[skipped]
    )


def _development(paragraphs: Iterable[Paragraph] | None, branch: Branch) -> Measure:
    key = "eigene_entwicklung"
    found = None if paragraphs is None else read_paragraphs(paragraphs, branch)
    if not found:
        return measure(key, None, notes=[NOT_PROVEN, "keine Webseite gelesen"])
    own = [finding for finding in found if finding.kind == "eigene_taetigkeit"]
    develops = [finding for finding in own if finding.develops]
    return measure(
        key,
        len(develops),
        count=len(develops),
        total=len(own),
        evidence=[reference(finding) for finding in develops],
    )


def innovation_signals(
    branch: Branch,
    *,
    projects: Iterable[_Row] | None = None,
    patents: Iterable[_Row] | None = None,
    paragraphs: Iterable[Paragraph] | None = None,
) -> tuple[Measure, ...]:
    """Drei einzelne Hinweise, bewusst ohne Gesamtwert und ohne Wahrscheinlichkeit.

    ``projects`` sind Zeilen geförderter Forschungsvorhaben mit Verbund oder Fundstelle,
    ``patents`` Zeilen mit Patentfamilie, beide mit Treffer aus match_row. None bedeutet,
    dass die Quelle nicht ausgewertet wurde.
    """
    return (
        _count("gefoerderte_vorhaben", projects, ("Verbund", "Fundstelle"), "Vorhaben"),
        _count("patentfamilien", patents, ("Patentfamilie",), "Patentfamilien"),
        _development(paragraphs, branch),
    )
