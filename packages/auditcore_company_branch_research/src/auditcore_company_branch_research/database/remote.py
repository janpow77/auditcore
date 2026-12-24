"""Anbindung einer Firmendatenbank über HTTP. Jede Antwort wird gegen den Vertrag geprüft."""

from collections.abc import Callable, Iterable, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from time import monotonic
from typing import TypeVar
from urllib.parse import quote

from .contract import Fields, endpoint
from .findings import pack
from .forget import Numbers
from .last_state import LastState, Saved, day
from .messages import (
    STANDING,
    Reply,
    branch_message,
    database_key,
    invalid,
    path_of,
    proposal_message,
    read_branch_hit,
    read_field,
    read_hit,
    read_record,
    read_reply,
    read_state,
    read_step,
    same_stock,
    search_message,
    values_of,
)
from .model import (
    DATABASE,
    LAST_STATE,
    Answer,
    BranchHit,
    BranchQuery,
    CheckStep,
    Company,
    CompanyHit,
    CompanyQuery,
    Limitation,
    Origin,
    Proposal,
    Receipt,
    SourceError,
    SourceRecord,
    SourceState,
    Withheld,
)
from .reconcile import Reconciler
from .transport import Connection, Transport

_PROPOSALS = 100
# Nach diesen Fehlern fragt der Baustein eine Minute lang nicht erneut an.
_DOWN = ("nicht_erreichbar", "zeitgrenze")
_PAUSE = 60.0
T = TypeVar("T")


def _definition(name: str) -> str:
    return str(endpoint(name)["daten"]).removeprefix("#/$defs/")


def _reduced(limitations: Iterable[Limitation]) -> frozenset[Limitation]:
    """Was eine Antwort mindert; dauerhafte Regeln der Gegenstelle zählen nicht."""
    return frozenset(e for e in limitations if e.reduces and e.code not in STANDING)


def _entries(reply: Reply, build: Callable[[object, Reply], T]) -> list[T]:
    return [build(value, reply) for value in values_of(reply)]


def _unique(found: Sequence[T], limit: int | None) -> tuple[T, ...]:
    unique: dict[object, T] = {}
    for entry in found:
        unique.setdefault(getattr(entry, "key", entry), entry)
    return tuple(unique.values())[:limit]


def _company(reply: Reply, key: str) -> Company | None:
    if reply.data is None:
        return None
    entry = Fields(reply.data)
    if database_key(reply.stock, entry.text("id")) != key:
        raise invalid("andere Firma als angefragt")
    fields = tuple(read_field(value, reply) for value in entry.entries("felder"))
    return Company(key, entry.text("name"), fields, entry.flag("nur_kandidat"))


@dataclass(frozen=True)
class DatabaseInfo:
    """Auskunft der Firmendatenbank. ``key`` bleibt gleich, auch wenn die Adresse wechselt."""

    key: str
    name: str
    data_as_of: str
    accepts_proposals: bool


class _Pages:
    """Sammelt Seiten und hält fest, warum sie unvollständig sind."""

    def __init__(self, first: Reply) -> None:
        self.first = self.last = first
        self.limitations: dict[Limitation, None] = dict.fromkeys(first.limitations)
        self.cursors: set[str] = set()
        self.withheld: dict[Withheld, None] = {}

    def note(self, code: str, text: str) -> None:
        self.limitations[Limitation(code, text)] = None

    def add(self, reply: Reply) -> None:
        if reply.stock != self.first.stock:
            raise invalid("der Bestand wechselt zwischen zwei Seiten")
        if reply.data_as_of != self.first.data_as_of:
            self.note(
                "datenstand_gewechselt",
                "Der Datenstand der Firmendatenbank hat sich während des Abrufs geändert.",
            )
        self.limitations.update(dict.fromkeys(reply.limitations))
        self.last = reply

    def next(self) -> str:
        """Marke der nächsten Seite; eine Wiederholung wäre eine Endlosschleife."""
        cursor = self.last.cursor
        if cursor in self.cursors:
            raise invalid("dieselbe Seite kommt mehrfach")
        if cursor:
            self.cursors.add(cursor)
        return cursor


def _gathered(replies: Sequence[Reply]) -> _Pages:
    """Gespeicherte Seiten mit allen Einschränkungen, die auch beim Abruf galten."""
    pages = _Pages(replies[0])
    for reply in replies[1:]:
        pages.add(reply)
    return pages


class RemoteDatabase:
    """Lesender Zugriff auf eine Firmendatenbank und Abgabe von Vorschlägen."""

    def __init__(self, connection: Connection, last_state: LastState | None = None) -> None:
        self._connection = connection
        self._transport = Transport(connection)
        self._last_state = last_state
        # Letzter Ausfall und Ende der Pause; sonst wartet jede Anfrage eines Laufs einzeln.
        self._outage: tuple[SourceError, float] | None = None
        self._answered = float("-inf")
        self._reconciler = (
            Reconciler(last_state, lambda body, end: self._ask("abgleich", end, body=body))
            if last_state
            else None
        )

    def _ask(self, name: str, deadline: float, *, path: str = "", body: object = None) -> Reply:
        """Eine Anfrage und ihre geprüfte Antwort, ohne Folgen für die Ausfallpause."""
        target = endpoint(name)
        raw = self._transport.request(
            str(target["methode"]), path or str(target["pfad"]), body, deadline
        )
        self._answered = monotonic()
        return read_reply(raw, _definition(name))

    def _call(self, name: str, deadline: float, *, path: str = "", body: object = None) -> Reply:
        """Wie _ask; nach einem Ausfall fragt eine Minute lang niemand erneut an."""
        if self._outage and monotonic() < self._outage[1]:
            raise SourceError(self._outage[0].code, self._outage[0].text)
        try:
            reply = self._ask(name, deadline, path=path, body=body)
        except SourceError as exc:
            # Antwortete sie in diesem Aufruf schon, ist nur dessen Gesamtzeit verbraucht.
            spent = exc.code == "zeitgrenze" and self._answered > deadline - self._connection.total
            down = exc.code in _DOWN and not spent
            self._outage = (exc, monotonic() + _PAUSE) if down else None
            raise
        self._outage = None
        return reply

    def _contact(self, stock: str, deadline: float) -> tuple[Limitation, ...]:
        """Jeder Kontakt gleicht bei Bedarf ab, immer bevor der letzte Stand einspringt."""
        return self._reconciler.contact(stock, deadline) if self._reconciler else ()

    def _withdraw(self, reply: Reply, key: str = "") -> dict[Withheld, None]:
        """Untersagte Einträge einer Seite; auch frühere Antworten verlieren ihre Belege."""
        named = (replace(entry, key=entry.key or key) for entry in reply.withheld)
        # Nur ein Schlüssel hieße: ganze Firma. Das meldet allein der Abgleich.
        found = [entry for entry in named if entry.key and (entry.source or entry.references)]
        records = frozenset(entry.record for entry in found if entry.record)
        if records and self._last_state:
            # Eine nicht nutzbare lokale Datei meldet schon _keep.
            with suppress(SourceError):
                self._last_state.forget(reply.stock, Numbers(records=records))
        return dict.fromkeys(found)

    def _gone(self) -> tuple[Withheld, ...]:
        return self._reconciler.withheld if self._reconciler else ()

    def _keep(
        self, name: str, request: str, replies: Sequence[Reply], limitations: Iterable[Limitation]
    ) -> tuple[Limitation, ...]:
        """Speichert die Antwort, außer sie ist stärker gemindert als der gespeicherte Stand."""
        if self._last_state is None:
            return ()
        reduced = _reduced(limitations)
        older = self._last_state.load(request, _definition(name)) if reduced else None
        if older and not reduced <= _reduced(_gathered(older.replies).limitations):
            text = (
                "Diese eingeschränkte Antwort ist nicht für einen Ausfall gespeichert; "
                f"der Stand vom {day(older.replies[0].data_as_of)} bleibt."
            )
        elif self._last_state.save(request, [reply.page for reply in replies]):
            return ()
        else:
            text = "Der Stand der Firmendatenbank ließ sich nicht für einen Ausfall speichern."
        return (Limitation("letzter_stand_nicht_gespeichert", text, reduces=False),)

    def _saved(self, name: str, request: str, cause: SourceError) -> Saved | None:
        if self._last_state is None:
            return None
        return self._last_state.load(request, _definition(name), cause)

    def _request(self, name: str, path: str, body: object, limit: int | None) -> str:
        """Kennung einer Anfrage. Die Adresse gehört dazu, das Geheimnis nie."""
        return pack([self._connection.address, name, path, body, limit])

    def _deadline(self) -> float:
        return monotonic() + self._connection.total

    def _pages(
        self,
        name: str,
        load: Callable[[str, float], Reply],
        build: Callable[[object, Reply], T],
        request: str,
        limit: int | None = None,
        key: str = "",
    ) -> Answer[tuple[T, ...]]:
        """Liest alle Seiten; bei einem Ausfall ergänzt oder ersetzt sie der letzte Stand."""
        deadline = self._deadline()
        try:
            reply = load("", deadline)
        except SourceError as exc:
            saved = self._saved(name, request, exc)
            if saved is None:
                raise
            return self._from_saved(saved, exc, build, limit)
        pages, found, kept = _Pages(reply), _entries(reply, build), [reply]
        pages.limitations.update(dict.fromkeys(self._contact(reply.stock, deadline)))
        pages.withheld |= dict.fromkeys(self._gone()) | self._withdraw(reply, key)
        cause: SourceError | None = None
        try:
            for _ in range(self._connection.max_pages - 1):
                cursor = pages.next()
                if not cursor or limit is not None and len(found) >= limit:
                    break
                reply = load(cursor, deadline)
                pages.add(reply)
                pages.withheld |= self._withdraw(reply, key)
                found.extend(_entries(reply, build))
                kept.append(reply)
        except SourceError as exc:
            cause = exc
            pages.note(exc.code, f"{exc.text} Der Abruf ist nur zum Teil gelesen.")
        else:
            if pages.last.cursor or limit is not None and len(found) > limit:
                pages.note(
                    "treffer_begrenzt",
                    "Die Firmendatenbank hat weitere Einträge; die Höchstzahl ist erreicht.",
                )
            unsaved = self._keep(name, request, kept, pages.limitations)
            pages.limitations.update(dict.fromkeys(unsaved))
        origin = Origin(DATABASE, pages.first.stock, pages.first.data_as_of)
        # Verschiebt sich der Bestand zwischen zwei Seiten, kommt eine Firma doppelt.
        answer = Answer(
            _unique(found, limit),
            (origin,),
            tuple(pages.limitations),
            withheld=tuple(pages.withheld),
        )
        saved = self._saved(name, request, cause) if cause else None
        if cause is None or saved is None:
            return answer
        older = self._from_saved(saved, cause, build, limit)
        return Answer(
            _unique([*answer.data, *older.data], limit),
            (*answer.origins, *older.origins),
            (*answer.limitations, *older.limitations),
            withheld=answer.withheld,
        )

    def _from_saved(
        self,
        saved: Saved,
        cause: SourceError,
        build: Callable[[object, Reply], T],
        limit: int | None,
    ) -> Answer[tuple[T, ...]]:
        """Antwort aus dem letzten Stand. Jeder Treffer trägt diese Herkunft."""
        first, notes = saved.replies[0], _gathered(saved.replies).limitations
        origin = Origin(LAST_STATE, first.stock, first.data_as_of, saved.at)
        found = [
            replace(entry, origin=origin) if isinstance(entry, (CompanyHit, BranchHit)) else entry
            for reply in saved.replies
            for entry in _entries(reply, build)
        ]
        if saved.replies[-1].cursor or limit is not None and len(found) > limit:
            notes[
                Limitation(
                    "treffer_begrenzt",
                    "Der letzte Stand enthält nur die Treffer bis zur Höchstzahl.",
                )
            ] = None
        used = Limitation("letzter_stand", f"{cause.text} {saved.text()}")
        return Answer(_unique(found, limit), (origin,), (used, *notes))

    def info(self) -> DatabaseInfo:
        """Fassung, Bestand und Datenstand; überträgt nichts außer der Anmeldung."""
        reply = self._call("auskunft", self._deadline())
        entry = Fields(reply.data)
        return DatabaseInfo(
            reply.stock, entry.text("name"), reply.data_as_of, entry.flag("vorschlag_erlaubt")
        )

    def search(self, query: CompanyQuery) -> Answer[tuple[CompanyHit, ...]]:
        """Firmen suchen. Übertragen werden nur die Suchangaben, keine Projektdaten."""
        body = {**search_message(query), "limit": min(query.limit, self._connection.page_size)}

        def load(cursor: str, deadline: float) -> Reply:
            following = {"weiter": cursor} if cursor else {}
            return self._call("suche", deadline, body={**body, **following})

        request = self._request("suche", "", search_message(query), query.limit)
        return self._pages("suche", load, read_hit, request, query.limit)

    def branches(self, query: BranchQuery) -> Answer[tuple[BranchHit, ...]]:
        """Einrichtungen einer Branche. Fehlt der Endpunkt, wirft branchensuche_fehlt."""
        body = {**branch_message(query), "limit": min(query.limit, self._connection.page_size)}

        def load(cursor: str, deadline: float) -> Reply:
            following = {"weiter": cursor} if cursor else {}
            return self._call("branchensuche", deadline, body={**body, **following})

        request = self._request("branchensuche", "", branch_message(query), query.limit)
        try:
            return self._pages("branchensuche", load, read_branch_hit, request, query.limit)
        except SourceError as exc:
            if exc.code != "falsche_adresse":
                raise
            raise SourceError(
                "branchensuche_fehlt", "Diese Firmendatenbank bietet keine Branchensuche."
            ) from None

    def _listing(
        self, name: str, build: Callable[[object, Reply], T], key: str = ""
    ) -> Answer[tuple[T, ...]]:
        path, stock = path_of(name, key) if key else (str(endpoint(name)["pfad"]), "")

        def load(cursor: str, deadline: float) -> Reply:
            suffix = f"?weiter={quote(cursor, safe='')}" if cursor else ""
            reply = self._call(name, deadline, path=path + suffix)
            same_stock(reply, stock)
            return reply

        return self._pages(name, load, build, self._request(name, path, None, None), key=key)

    def company(self, key: str) -> Answer[Company | None]:
        """Firma mit maßgeblichen Werten; None, wenn die Firmendatenbank sie nicht führt."""
        path, stock = path_of("firma", key)
        request = self._request("firma", path, None, None)
        limitations: tuple[Limitation, ...] = ()
        fresh: list[Reply] = []
        deadline = self._deadline()
        try:
            reply = self._call("firma", deadline, path=path)
        except SourceError as exc:
            saved = self._saved("firma", request, exc)
            if saved is None:
                raise
            reply = saved.replies[0]
            limitations = (Limitation("letzter_stand", f"{exc.text} {saved.text()}"),)
            origin = (Origin(LAST_STATE, reply.stock, reply.data_as_of, saved.at),)
        else:
            origin = (Origin(DATABASE, reply.stock, reply.data_as_of),)
            fresh = [reply]
        same_stock(reply, stock)
        found = _company(reply, key)
        if fresh:
            contact = self._contact(stock, deadline)
            unsaved = self._keep("firma", request, fresh, reply.limitations)
            limitations = (*contact, *unsaved)
        withheld = self._gone() if fresh else ()
        return Answer(found, origin, (*limitations, *reply.limitations), withheld=withheld)

    def records(self, key: str) -> Answer[tuple[SourceRecord, ...]]:
        """Belege mit Herkunft und Stand."""
        return self._listing("belege", read_record, key)

    def checks(self, key: str) -> Answer[tuple[CheckStep, ...]]:
        """Laufkarte der Firma."""
        return self._listing("laufkarte", read_step, key)

    def source_states(self) -> Answer[tuple[SourceState, ...]]:
        """Stand der Quellen."""
        return self._listing("quellen", read_state)

    def propose(self, proposals: Sequence[Proposal]) -> Answer[tuple[Receipt, ...]]:
        """Überträgt Vorschläge. Der übliche Weg mit Vorschau ist transfer.send."""
        receipts: list[Receipt] = []
        origins: dict[Origin, None] = {}
        limitations: dict[Limitation, None] = {}
        for start in range(0, len(proposals), _PROPOSALS):
            batch = proposals[start : start + _PROPOSALS]
            reply = self._call(
                "vorschlag", self._deadline(), body=[proposal_message(p) for p in batch]
            )
            entries = [Fields(value) for value in values_of(reply)]
            if sorted(e.text("id") for e in entries) != sorted(p.key for p in batch):
                raise invalid("Quittungen passen nicht zu den Vorschlägen")
            receipts += [
                Receipt(e.text("id"), e.text("ergebnis"), e.text("hinweis")) for e in entries
            ]
            origins[Origin(DATABASE, reply.stock, reply.data_as_of)] = None
            limitations.update(dict.fromkeys(reply.limitations))
        return Answer(tuple(receipts), tuple(origins), tuple(limitations))
