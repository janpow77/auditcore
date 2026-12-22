"""Belegstärke und beobachtbare Innovationshinweise einer Einrichtung."""

from collections.abc import Callable, Iterable, Mapping

from .activity import Paragraph, read_paragraphs, reference, website_note
from .candidates import Candidate
from .core import Branch, _words
from .methods import NOT_PROVEN, Measure, Reference, measure
from .organisations import field_text
from .rules import NO_ACTIVITY_KINDS, Hit, contributions

_Row = Mapping[str, object]
# Kürzere Titel wie „Forschung und Entwicklung“ tragen auch verschiedene Vorhaben.
_TITLE_WORDS = 4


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
    return any(hit.kind not in NO_ACTIVITY_KINDS for hit in hits)


def _code(value: object) -> str:
    return str(value).strip() if type(value) in (str, int) else ""


def _project_codes(row: _Row) -> list[str]:
    """Verbund und Fundstelle gelten je Quelle, Förderkennzeichen und Titel übergreifend."""
    system = field_text(row, "Quellsystem")
    found = [(name, _code(row.get(name))) for name in ("Verbund", "Fundstelle")]
    codes = [f"{name}|{system}|{code}" for name, code in found if code]
    number = _words(_code(row.get("Förderkennzeichen"))).replace(" ", "")
    codes += [f"fkz|{number}"] if number else []
    title = _words(field_text(row, "Projekt"))
    return codes + ([f"titel|{title}"] if codes and title.count(" ") >= _TITLE_WORDS - 1 else [])


def _patent_codes(row: _Row) -> list[str]:
    code = _code(row.get("Patentfamilie"))
    return [code] if code else []


def _merged(
    rows: Iterable[_Row], codes: Callable[[_Row], list[str]]
) -> tuple[list[list[_Row]], int]:
    """Zeilen mit einer gemeinsamen Kennung sind dasselbe Vorhaben oder dieselbe Familie."""
    groups: dict[int, list[_Row]] = {}
    owner: dict[str, int] = {}
    unnamed = 0
    for number, row in enumerate(rows):
        found = codes(row)
        unnamed += not found
        if not found:
            continue
        old = {owner[code] for code in found if code in owner}
        groups[number] = [entry for i in sorted(old) for entry in groups.pop(i)] + [row]
        owner = {code: number if i in old else i for code, i in owner.items()}
        owner.update(dict.fromkeys(found, number))
    return list(groups.values()), unnamed


def _count(
    key: str, rows: Iterable[_Row] | None, codes: Callable[[_Row], list[str]], label: str
) -> Measure:
    if rows is None:
        return measure(key, None, notes=[NOT_PROVEN, "Quelle nicht ausgewertet"])
    groups, unnamed = _merged(rows, codes)
    skipped = f"{unnamed} Zeilen ohne Kennung nicht gezählt" if unnamed else ""
    if not groups:
        return measure(key, None, notes=[NOT_PROVEN, f"keine {label} gefunden", skipped])
    related = [found for found in groups if any(_related(row) for row in found)]
    evidence = sorted(
        (
            Reference(
                field_text(row, "Quelle"),
                codes(row)[0].rpartition("|")[2],
                field_text(row, "Projekt", "Suchtext")[:300],
            )
            for found in related
            for row in found
        ),
        key=lambda r: (r.fundstelle, not r.auszug, r.quelle, r.auszug),
    )
    return measure(
        key, len(related), count=len(related), total=len(groups), evidence=evidence, notes=[skipped]
    )


def _development(
    paragraphs: Iterable[Paragraph] | None, branch: Branch, website: str, own_names: Iterable[str]
) -> Measure:
    key = "eigene_entwicklung"
    found = read_paragraphs(paragraphs or (), branch, own_names)
    note = website_note(website, found)
    if paragraphs is None and website == "gelesen":
        note = "keine Webseite gelesen"
    if note:
        return measure(key, None, notes=[NOT_PROVEN, note])
    own = [finding for finding in found if finding.kind == "eigene_taetigkeit"]
    develops = [finding for finding in own if finding.research]
    return measure(
        key,
        len(develops),
        count=len(develops),
        total=len(own),
        evidence=[reference(finding, finding.research) for finding in develops],
        notes=["" if own else "auf den gelesenen Seiten keine eigene Tätigkeit beschrieben"],
    )


def innovation_signals(
    branch: Branch,
    *,
    projects: Iterable[_Row] | None = None,
    patents: Iterable[_Row] | None = None,
    paragraphs: Iterable[Paragraph] | None = None,
    website: str = "gelesen",
    own_names: Iterable[str] = (),
) -> tuple[Measure, ...]:
    """Drei einzelne Hinweise, bewusst ohne Gesamtwert und ohne Wahrscheinlichkeit.

    ``projects`` sind Zeilen geförderter Forschungsvorhaben mit Verbund oder Fundstelle,
    ``patents`` Zeilen mit Patentfamilie, beide mit Treffer aus match_row. None bedeutet,
    dass die Quelle nicht ausgewertet wurde. ``website`` nennt den Zustand aus WEBSITE_STATES,
    ``own_names`` die Namen der Einrichtung.
    """
    return (
        _count("gefoerderte_vorhaben", projects, _project_codes, "Vorhaben"),
        _count("patentfamilien", patents, _patent_codes, "Patentfamilien"),
        _development(paragraphs, branch, website, own_names),
    )
