"""Suche in allen Betriebsarten: Firmendatenbank, eigene Funde und direkter Abruf."""

import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from importlib.resources import files
from typing import TypeVar

from .file import now
from .findings import Finding, Row, group, marked, read_rows, same_reference, to_hit
from .gaps import Unsaved
from .last_state import REFUSED, LastState
from .local import LocalDatabase
from .messages import STANDING, is_database_key
from .model import (
    DATABASE,
    DIRECT,
    UNCHECKED,
    Answer,
    BranchHit,
    BranchQuery,
    CheckStep,
    Company,
    CompanyHit,
    CompanyQuery,
    CompanySource,
    Limitation,
    LocalDatabaseError,
    Origin,
    Presence,
    Proposal,
    Receipt,
    SourceError,
    SourceRecord,
    SourceState,
)
from .presence import unchecked
from .remote import RemoteDatabase
from .report import Report
from .settings import Settings
from .tables import Decision
from .text import storable

# Bewusste Grenze: Eine Branche lässt sich bei den Quellen nicht einheitlich abfragen.
_NOT_DIRECT = Limitation(
    "direkter_abruf_fehlt",
    "Die Branchensuche ruft nicht direkt bei den Quellen ab. Die Suche nach Wörtern tut das.",
)
T = TypeVar("T")


@dataclass(frozen=True)
class DirectResult:
    """Registerzeilen eines direkten Abrufs, wie group_candidates sie erwartet.

    ``Satz_ID`` ist wahlfrei: die Kennung des einzelnen Satzes bei der Quelle. Nur mit ihr
    ersetzt eine geänderte Zeile die frühere; ohne sie bleiben beide sichtbar.
    """

    rows: Sequence[Row]
    # Stand jeder befragten Quelle; ohne Angabe gilt der Abruf als unvollständig.
    sources: Sequence[SourceState] = ()


# Den Abruf bei den öffentlichen Quellen stellt die Anwendung bereit.
DirectFetch = Callable[[CompanyQuery], DirectResult]


@lru_cache(maxsize=1)
def _version() -> str:
    path = files("auditcore_company_branch_research").joinpath("provenance.json")
    return str(json.loads(path.read_text(encoding="utf-8"))["version"])


class CompanySearch:
    """Eine Schnittstelle für alle Betriebsarten.

    Fällt die Firmendatenbank aus, sucht der Baustein mit eigenen Funden und direktem Abruf
    weiter. Jede Antwort nennt das als Einschränkung; ``Answer.complete`` ist dann falsch.
    """

    def __init__(self, settings: Settings, direct: DirectFetch | None = None) -> None:
        self._settings = settings
        self._direct = direct
        self._stored: LocalDatabase | None = None
        # Gilt auch für Funde, bei denen sich die lokale Datei gar nicht öffnen ließ.
        self._unsaved = Unsaved()
        self._last_state = LastState(self.local, settings.last_state_days)
        self.remote = (
            RemoteDatabase(settings.connection, self._last_state) if settings.connection else None
        )

    def local(self) -> LocalDatabase:
        """Lokale Datenbank; legt sie beim ersten Gebrauch an oder wirft LocalDatabaseError."""
        if self._stored is None:
            self._stored = LocalDatabase(self._settings.local_path, ranking=self._settings.ranking)
            self._stored.unsaved = self._unsaved
        return self._stored

    def search(self, query: CompanyQuery) -> Answer[tuple[CompanyHit, ...]]:
        """Sucht, speichert Gefundenes lokal und hält den Suchlauf fest."""
        report, given = Report(), query
        query = storable(given)
        if query is not given:
            report.note(
                "zeichen_ersetzt", "Der Suchtext enthielt unlesbare Zeichen.", reduces=False
            )
        findings: Sequence[Finding] = ()
        states: Sequence[SourceState] = ()
        if not self._from_database(query, report):
            findings, states = self._from_sources(query, report)
        try:
            self._from_local(query, findings, states, report)
        except LocalDatabaseError as exc:
            report.note(exc.code, f"{exc.text} Eigene Funde und Entscheidungen fehlen.")
            report.note("nicht_gespeichert", "Dieser Suchlauf ist nicht gespeichert.")
            report.add(_unsaved(findings))
        answer = report.answer(query.limit)
        if any(entry.code == "nicht_gespeichert" for entry in answer.limitations):
            return answer
        try:
            self.local().save_run(query, self._settings.mode, _version(), answer)
        except LocalDatabaseError as exc:
            note = Limitation(
                "nicht_gespeichert", f"Dieser Suchlauf ist nicht gespeichert. {exc.text}", False
            )
            return replace(answer, limitations=(*answer.limitations, note))
        return answer

    def _from_database(self, query: CompanyQuery, report: Report) -> bool:
        """Fragt die Firmendatenbank. Falsch heißt: zusätzlich direkt abrufen."""
        if self.remote is None:
            return False
        try:
            answer = self.remote.search(query)
        except SourceError as exc:
            text = f"{exc.text}{self._missing(exc)} Gesucht wurde ohne Firmendatenbank."
            report.note(exc.code, text)
            return False
        report.add(answer)
        # Dauerhafte Regeln, erreichte Höchstzahl und Hinweise des Betreibers sind kein Ausfall.
        usual = STANDING | {"hinweis_firmendatenbank", "datenstand_gewechselt"}
        return all(entry.code in usual for entry in answer.limitations if entry.reduces)

    def _missing(self, cause: SourceError) -> str:
        """Warum kein letzter Stand einspringt; bei verweigertem Zugriff steht das schon da."""
        return "" if cause.code in REFUSED else f" {self._last_state.notes.absence}"

    def branches(self, query: BranchQuery) -> Answer[tuple[BranchHit, ...]]:
        """Einrichtungen einer Branche aus der Firmendatenbank oder ihrem letzten Stand.

        Bietet die Gegenstelle keine Branchensuche, nennt die Antwort branchensuche_fehlt;
        search sucht dann weiter nach Wörtern. Direkt bei den Quellen ruft branches nie ab,
        auch nicht bei einem Ausfall; die Antwort nennt das als direkter_abruf_fehlt.
        """
        if self.remote is None:
            text = "Es ist keine Firmendatenbank verknüpft."
            return Answer((), (), (Limitation("nicht_verknuepft", text),))
        try:
            answer = self.remote.branches(query)
        except SourceError as exc:
            missing = "" if exc.code == "branchensuche_fehlt" else self._missing(exc)
            return Answer((), (), (Limitation(exc.code, f"{exc.text}{missing}"), _NOT_DIRECT))
        live = all(entry.kind == DATABASE for entry in answer.origins)
        notes = (*answer.limitations, *(() if live else (_NOT_DIRECT,)))
        return replace(answer, limitations=notes)

    def _from_sources(
        self, query: CompanyQuery, report: Report
    ) -> tuple[Sequence[Finding], Sequence[SourceState]]:
        if self._direct is None:
            report.note("direkter_abruf_fehlt", "Ein direkter Abruf ist nicht eingerichtet.")
            return (), ()
        try:
            result = self._direct(query)
            states = storable(tuple(result.sources))
            findings, broken, repaired = read_rows(result.rows, states)
        except Exception as exc:
            # Der Text der Ausnahme könnte Zugangsdaten einer Quelle enthalten.
            report.note(
                "direkter_abruf_fehlgeschlagen",
                f"Der direkte Abruf ist fehlgeschlagen ({type(exc).__name__}).",
            )
            return (), ()
        if broken:
            report.note(
                "zeilen_unlesbar", f"{broken} Zeilen des direkten Abrufs sind nicht lesbar."
            )
        if repaired:
            report.note(
                "zeichen_ersetzt",
                f"{repaired} Zeilen des direkten Abrufs enthielten unlesbare Zeichen.",
                reduces=False,
            )
        for state in states:
            if state.state != "ok":
                detail = f": {state.note}" if state.note else ""
                report.note("quelle_unvollstaendig", f"{state.name} – {state.state}{detail}.")
            origin = Origin(DIRECT, state.name, state.data_as_of, state.retrieved_at)
            report.origins[origin] = None
        if not states:
            report.note("quellenstand_fehlt", "Der direkte Abruf nennt keinen Stand der Quellen.")
            report.origins[Origin(DIRECT, retrieved_at=now())] = None
        return findings, states

    def _from_local(
        self,
        query: CompanyQuery,
        findings: Sequence[Finding],
        states: Sequence[SourceState],
        report: Report,
    ) -> None:
        try:
            store = self.local()
            previous = store.known_keys()
        except LocalDatabaseError:
            self._unsaved.expect(findings, states)
            raise
        if store.file.created:
            store.file.created = False
            report.note(
                "lokale_datenbank_angelegt",
                f"Lokale Datenbank neu angelegt: {store.file.path}",
                reduces=False,
            )
        if store.file.backup:
            report.note(
                "lokale_datenbank_aktualisiert",
                f"Lokale Datenbank aktualisiert, Sicherungskopie: {store.file.backup}",
                reduces=False,
            )
            store.file.backup = None
        failure = None
        if findings or states:
            try:
                store.save_findings(findings, states)
            except LocalDatabaseError as exc:
                failure = exc
        # Lesen geht oft weiter, etwa bei voller Platte; sonst gälten Entscheidungen nicht mehr.
        found = store.search(
            query, fetched=findings, previous=previous, unsaved=failure is not None
        )
        if failure is not None:
            report.note(failure.code, failure.text)
            report.note(
                "nicht_gespeichert",
                "Neue Funde und dieser Suchlauf sind nicht gespeichert. "
                "Bisherige Funde und Entscheidungen gelten weiter.",
            )
        report.add(found)
        decided = _by_key(store.decisions().values())
        report.hits = [_with_decision(hit, decided) for hit in report.hits]

    def _source(self, key: str) -> CompanySource:
        if not is_database_key(key):
            return self.local()
        if self.remote is None:
            raise SourceError(
                "nicht_verknuepft", "Die Firma stammt aus einer nicht verknüpften Firmendatenbank."
            )
        return self.remote

    def _ask(self, call: Callable[[], Answer[T]], empty: T) -> Answer[T]:
        """Ein Ausfall wird zur sichtbaren Einschränkung, nicht zu einer leeren Antwort."""
        try:
            return call()
        except SourceError as exc:
            return Answer(empty, (), (Limitation(exc.code, exc.text),))

    def company(self, key: str) -> Answer[Company | None]:
        """Firma mit maßgeblichen Werten aus der Datenquelle, zu der der Schlüssel gehört."""
        return self._ask(lambda: self._source(key).company(key), None)

    def records(self, key: str) -> Answer[tuple[SourceRecord, ...]]:
        """Belege mit Herkunft und Stand."""
        return self._ask(lambda: self._source(key).records(key), ())

    def checks(self, key: str) -> Answer[tuple[CheckStep, ...]]:
        """Laufkarte der Firma."""
        return self._ask(lambda: self._source(key).checks(key), ())

    def source_states(self) -> Answer[tuple[SourceState, ...]]:
        """Stand der Quellen der Firmendatenbank und der direkt abgerufenen Quellen."""
        own: Answer[tuple[SourceState, ...]] = self._ask(lambda: self.local().source_states(), ())
        remote = self.remote
        if remote is None:
            return own
        shared: Answer[tuple[SourceState, ...]] = self._ask(remote.source_states, ())
        return Answer(
            (*shared.data, *own.data),
            (*shared.origins, *own.origins),
            (*shared.limitations, *own.limitations),
        )

    def still_there(
        self,
        companies: Iterable[str] = (),
        records: Iterable[tuple[str, str]] = (),
        *,
        accept_many: bool = False,
    ) -> Answer[Presence]:
        """Welche eigenen gespeicherten Firmen und Belege gibt die Firmendatenbank noch aus?

        ``records`` sind Paare aus Firmenschlüssel und Belegkennung (``BranchHit.record``,
        ``SourceRecord.key``). Alles in einem Aufruf übergeben, nicht in Teilen.
        Fehlt auffällig viel, bleibt das UNCHECKED. Dann folgt mit Abstand ein zweiter Lauf mit
        ``accept_many``: Entfernen nur, was im ersten Lauf UNCHECKED war und im zweiten GONE ist.
        GONE heißt auch: zusammengeführt. PRESENT beim Beleg bestätigt nicht seine Zuordnung zur
        übergebenen Firma. Hängt nicht vom letzten Stand ab und ändert nichts.
        """
        if self.remote is None:
            text = "Es ist keine Firmendatenbank verknüpft."
            return unchecked(companies, records, Limitation("nicht_verknuepft", text))
        return self.remote.still_there(companies, records, accept_many=accept_many)

    def propose(self, proposals: Sequence[Proposal]) -> Answer[tuple[Receipt, ...]]:
        """Nimmt Vorschläge lokal auf. An die Firmendatenbank gehen sie nur über transfer."""
        return self.local().propose(proposals)

    def decide(
        self, hit: CompanyHit, status: str, *, decided_by: str = "", reason: str = ""
    ) -> Decision:
        """Speichert eine Entscheidung lokal; misslingt das, wirft der Aufruf."""
        return self.local().decide(hit, status, decided_by=decided_by, reason=reason)


def _unsaved(findings: Sequence[Finding]) -> Answer[tuple[CompanyHit, ...]]:
    """Treffer eines direkten Abrufs, wenn die lokale Datenbank nicht nutzbar ist."""
    return Answer(
        tuple(
            # Ohne eigene Entscheidungen und frühere Läufe ist „neu“ nicht belegt.
            replace(to_hit(entry, DIRECT), status=UNCHECKED)
            for entry in marked(group(findings), same_reference(findings))
        ),
        (),
    )


def _by_key(decisions: Iterable[Decision]) -> dict[str, str]:
    return {key: entry.status for entry in decisions for key in entry.keys}


def _with_decision(hit: CompanyHit, decided: Mapping[str, str]) -> CompanyHit:
    """Überträgt eigene Entscheidungen auf Treffer der Firmendatenbank."""
    if not is_database_key(hit.key):
        return hit
    status = next((decided[key] for key in hit.keys if key in decided), "")
    return replace(hit, status=status) if status and status != "offen" else hit
