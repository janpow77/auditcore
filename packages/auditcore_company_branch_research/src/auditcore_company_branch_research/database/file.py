"""Lokale SQLite-Datei: anlegen, prüfen, sichern, aktualisieren. Nie still ersetzen."""

import errno
import os
import sqlite3
from collections.abc import Iterator
from contextlib import AbstractContextManager, closing, contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path

from . import schema
from .model import Limitation, LocalDatabaseError

_BACKUP = ".sicherung-"
_FULL = (errno.ENOSPC, errno.EDQUOT)
# Schreiben scheitert, Lesen kann gelingen.
_UNWRITABLE = ("nur_lesbar", "platte_voll", "schreibfehler")
_PROTECTED = (errno.EACCES, errno.EPERM, errno.EROFS)
_CODES = {
    sqlite3.SQLITE_BUSY: ("gesperrt", "ist durch ein anderes Programm gesperrt"),
    sqlite3.SQLITE_LOCKED: ("gesperrt", "ist durch ein anderes Programm gesperrt"),
    sqlite3.SQLITE_FULL: ("platte_voll", "lässt sich nicht erweitern, der Speicherplatz ist voll"),
    sqlite3.SQLITE_CORRUPT: ("beschaedigt", "ist beschädigt"),
    sqlite3.SQLITE_NOTADB: ("beschaedigt", "ist beschädigt oder keine Datenbank"),
    sqlite3.SQLITE_READONLY: ("nur_lesbar", "ist schreibgeschützt"),
    sqlite3.SQLITE_CANTOPEN: ("nicht_lesbar", "lässt sich nicht öffnen"),
}
_KEPT = "Die Datei bleibt unverändert."


def now() -> str:
    """Zeitpunkt in UTC als ISO-Text."""
    return datetime.now(UTC).isoformat(timespec="microseconds")


class LocalFile:
    """Eine Datei am übergebenen Pfad, beim ersten Gebrauch angelegt.

    Gleichzeitige Zugriffe warten höchstens ``timeout`` Sekunden. Eine beschädigte, fremde
    oder neuere Datei wird gemeldet und nicht angefasst.
    """

    def __init__(self, path: Path, *, timeout: float = 10.0) -> None:
        self.path = Path(path).absolute()
        self._timeout = timeout
        self.created = False
        # Sicherungskopie der letzten Aktualisierung in dieser Sitzung.
        self.backup: Path | None = None
        self._ensure_file()
        self._prepare()

    def _error(self, code: str, text: str) -> LocalDatabaseError:
        return LocalDatabaseError(code, f"Die lokale Datenbank {self.path} {text}")

    def _explain(self, exc: sqlite3.Error | OSError) -> LocalDatabaseError:
        if isinstance(exc, OSError):
            if exc.errno in _FULL:
                return self._error(*self._sentence(sqlite3.SQLITE_FULL))
            return self._error("nicht_lesbar", f"ist nicht zugänglich. {_KEPT}")
        # Die unteren acht Bit nennen die Fehlerart, der Rest Einzelheiten.
        code = getattr(exc, "sqlite_errorcode", sqlite3.SQLITE_ERROR) & 0xFF
        if code in (sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR):
            self._settle()
        if code == sqlite3.SQLITE_IOERR:
            return self._error("schreibfehler", f"meldet einen Lese- oder Schreibfehler. {_KEPT}")
        if code in _CODES:
            return self._error(*self._sentence(code))
        return self._error("fehler", f"meldet einen Fehler ({type(exc).__name__}). {_KEPT}")

    def _settle(self) -> None:
        """Stellt den Stand vor dem Abbruch sofort her.

        Ohne Platz bleibt die Rücknahme liegen; SQLite holt sie beim nächsten Lesen nach.
        """
        with suppress(sqlite3.Error, OSError), closing(self._connect()) as link:
            link.execute("SELECT name FROM sqlite_master").fetchone()

    def _sentence(self, code: int) -> tuple[str, str]:
        name, text = _CODES[code]
        advice = f" {self._advice()}" if name == "beschaedigt" else ""
        if name in ("nicht_lesbar", "nur_lesbar"):
            advice = self._journal_advice()
        return name, f"{text}. {_KEPT}{advice}"

    def _journal_advice(self) -> str:
        """Ausweg, wenn eine unvollendete Änderung wegen fehlender Rechte liegen blieb."""
        journal = Path(f"{self.path}-journal")
        if not os.path.isfile(journal) or os.access(journal, os.W_OK):
            return ""
        return (
            f" Daneben liegt {journal} mit einer unvollendeten Änderung und ist schreibgeschützt. "
            "Bitte dieser Datei und der Datenbank Schreibrecht geben, dann stellt der nächste "
            "Aufruf den letzten vollständigen Stand her. Die Journaldatei nicht löschen, sonst "
            "kann die Datenbank unbrauchbar werden."
        )

    def obstacle(self) -> tuple[Limitation, ...]:
        """Nennt den Grund, falls die Datei gerade nichts aufnimmt; ändert ihren Inhalt nicht.

        Erst eine Schreibprobe mit Rücknahme zeigt volle Platten und geschützte Ordner. Eine
        Sperre durch ein anderes Programm ist kein Hindernis: Dort wird gerade geschrieben.
        """
        try:
            with closing(self._connect(0)) as link:
                link.execute("BEGIN IMMEDIATE")
                link.execute(f"PRAGMA user_version = {len(schema.STEPS)}")
                link.execute("ROLLBACK")
        except (sqlite3.Error, OSError) as exc:
            failure = self._explain(exc)
            if failure.code != "gesperrt":
                text = f"{failure.text} Neue Funde können deshalb fehlen."
                return (Limitation(failure.code, text),)
        return ()

    def backups(self) -> tuple[Path, ...]:
        """Vorhandene Sicherungskopien, die jüngste zuletzt."""
        found = self.path.parent.glob(f"{_escape(self.path.name)}{_BACKUP}*")
        return tuple(sorted((p for p in found if p.suffix == ".sqlite"), key=_age))

    def _advice(self) -> str:
        copies = self.backups()
        return f"Letzte Sicherungskopie: {copies[-1]}" if copies else "Keine Sicherungskopie."

    def _ensure_file(self) -> None:
        """Legt eine leere Datei an, außer Sicherungskopien zeugen von einem Verlust."""
        try:
            empty = not self.path.exists() or self.path.stat().st_size == 0
            if empty and self.backups():
                raise self._error("fehlt", f"fehlt oder ist leer. {self._advice()}")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            os.close(os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600))
        except OSError as exc:
            if exc.errno in _PROTECTED and os.path.isfile(self.path):
                # Lesen kann noch gehen, das klärt _prepare.
                return
            raise self._explain(exc) from exc

    def _connect(self, timeout: float | None = None) -> sqlite3.Connection:
        # mode=rw: Eine inzwischen gelöschte Datei wird nicht unbemerkt neu angelegt.
        link = sqlite3.connect(
            f"{self.path.as_uri()}?mode=rw",
            uri=True,
            timeout=self._timeout if timeout is None else timeout,
            isolation_level=None,
        )
        link.execute("PRAGMA foreign_keys = ON")
        # Gelöschte Angaben sollen auch in freien Bereichen der Datei nicht stehen bleiben.
        link.execute("PRAGMA secure_delete = ON")
        return link

    def _prepare(self) -> None:
        try:
            with closing(self._connect()) as link, _transaction(link, "IMMEDIATE"):
                version = self._recognise(link)
                self._restrict()
                if version == len(schema.STEPS):
                    return
                if version:
                    self.backup = self._same_copy(link, version) or self._save_copy(version)
                self._upgrade(link, version)
                self.created = version == 0
        except (sqlite3.Error, OSError) as exc:
            failure = self._explain(exc)
            if failure.code not in _UNWRITABLE or not self._readable():
                raise failure from exc

    def _restrict(self) -> None:
        """Nimmt anderen Nutzern das Leserecht; eine fremde Datei ist hier schon abgelehnt."""
        with suppress(OSError):
            mode = self.path.stat().st_mode
            if mode & 0o077:
                self.path.chmod(mode & 0o700)

    def _readable(self) -> bool:
        """Eine nicht beschreibbare Datei passender Fassung lässt sich weiter durchsuchen."""
        try:
            with closing(self._connect()) as link, _transaction(link, "DEFERRED"):
                return self._recognise(link) == len(schema.STEPS)
        except sqlite3.Error as exc:
            raise self._explain(exc) from exc

    def _recognise(self, link: sqlite3.Connection) -> int:
        """Fassung der Datei; 0 heißt neu. Fremdes, Neueres und Beschädigtes wirft."""
        version, owner = _number(link, "user_version"), _number(link, "application_id")
        if version == owner == 0 and not _number(link, "schema_version"):
            return 0
        if owner != schema.APPLICATION_ID or version < 1:
            raise self._error("fremde_datei", f"gehört zu einem anderen Programm. {_KEPT}")
        if version > len(schema.STEPS):
            raise self._error(
                "neuere_fassung",
                f"hat Fassung {version}, dieser Baustein kennt {len(schema.STEPS)}. "
                f"{_KEPT} Bitte den Baustein aktualisieren.",
            )
        if link.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
            raise self._error(*self._sentence(sqlite3.SQLITE_CORRUPT))
        if not _expected_columns(version) <= _columns(link):
            raise self._error(
                "zwischenstand",
                "stammt aus einem älteren Zwischenstand des Bausteins und passt nicht zu dieser "
                f"Fassung. {_KEPT} Bitte die Datei umbenennen oder einen anderen Pfad angeben, "
                "dann entsteht eine neue.",
            )
        return version

    def _same_copy(self, link: sqlite3.Connection, version: int) -> Path | None:
        """Vorhandene Sicherung genau dieses Stands, etwa nach gescheiterter Aktualisierung."""
        copies = [p for p in self.backups() if f"{_BACKUP}v{version}-" in p.name]
        if not copies:
            return None
        # Über SQLite gelesen: Schließen der Datei daneben würde die eigene Sperre aufheben.
        content = link.serialize()
        for path in reversed(copies):
            # Eine unlesbare Kopie zählt nicht und hält die Aktualisierung nicht auf.
            with suppress(OSError):
                if path.stat().st_size == len(content) and _comparable(
                    path.read_bytes()
                ) == _comparable(content):
                    return path
        return None

    def _save_copy(self, version: int) -> Path:
        """Sichert den Stand vor der Aktualisierung; erst die geprüfte Kopie erhält den Namen."""
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        target = self.path.with_name(f"{self.path.name}{_BACKUP}v{version}-{stamp}.sqlite")
        partial = target.with_suffix(".teil")
        try:
            os.close(os.open(partial, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600))
            with closing(self._connect()) as source, closing(sqlite3.connect(partial)) as copy:
                source.backup(copy)
                if copy.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
                    raise sqlite3.DatabaseError("Sicherungskopie nicht lesbar")
            os.replace(partial, target)
        except (sqlite3.Error, OSError) as exc:
            for rest in (partial, Path(f"{partial}-journal")):
                rest.unlink(missing_ok=True)
            reason = self._explain(exc)
            raise self._error(
                "sicherung_fehlgeschlagen",
                f"wurde nicht aktualisiert, weil die Sicherungskopie misslang. {_KEPT}",
            ) from reason
        return target

    def _upgrade(self, link: sqlite3.Connection, version: int) -> None:
        """Führt alle fehlenden Schritte in einer Transaktion aus."""
        for statements in schema.STEPS[version:]:
            for statement in statements:
                link.execute(statement)
        link.execute(f"PRAGMA application_id = {schema.APPLICATION_ID}")
        link.execute(f"PRAGMA user_version = {len(schema.STEPS)}")

    @contextmanager
    def _use(self, kind: str) -> Iterator[sqlite3.Connection]:
        try:
            with closing(self._connect()) as link, _transaction(link, kind):
                if _number(link, "user_version") != len(schema.STEPS):
                    raise self._error(
                        "fassung_gewechselt",
                        "wurde inzwischen von einer anderen Fassung des Bausteins geändert. "
                        "Bitte neu starten.",
                    )
                yield link
        except (sqlite3.Error, OSError) as exc:
            raise self._explain(exc) from exc

    def read(self) -> AbstractContextManager[sqlite3.Connection]:
        """Lesen mit einheitlichem Stand über mehrere Abfragen."""
        return self._use("DEFERRED")

    def write(self) -> AbstractContextManager[sqlite3.Connection]:
        """Schreiben: ganz oder gar nicht."""
        return self._use("IMMEDIATE")


def _escape(name: str) -> str:
    return "".join(f"[{char}]" if char in "*?[" else char for char in name)


def _comparable(content: bytes) -> bytes:
    """Inhalt ohne die Kopffelder, die nur Schreibart und Zahl der Änderungen nennen.

    Auch der Zähler für Änderungen am Aufbau gehört dazu: Das Sichern erhöht ihn.
    """
    return content[:18] + content[20:24] + content[28:40] + content[44:92] + content[100:]


def _age(path: Path) -> str:
    """Zeitstempel im Namen; die Fassungsnummer davor würde v10 vor v9 sortieren."""
    return path.stem.rpartition("-")[2]


def _number(link: sqlite3.Connection, name: str) -> int:
    return int(link.execute(f"PRAGMA {name}").fetchone()[0])


def _columns(link: sqlite3.Connection) -> set[tuple[str, str]]:
    return set(
        link.execute(
            "SELECT t.name, c.name FROM sqlite_master t, pragma_table_info(t.name) c "
            "WHERE t.type = 'table'"
        )
    )


def _expected_columns(version: int) -> set[tuple[str, str]]:
    """Spalten, die eine Datei dieser Fassung mindestens hat."""
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as link:
        for statements in schema.STEPS[:version]:
            for statement in statements:
                link.execute(statement)
        return _columns(link)


@contextmanager
def _transaction(link: sqlite3.Connection, kind: str) -> Iterator[None]:
    link.execute(f"BEGIN {kind}")
    try:
        yield
    except BaseException:
        # Bei voller Platte hat SQLite die Transaktion womöglich schon zurückgenommen.
        if link.in_transaction:
            link.execute("ROLLBACK")
        raise
    link.execute("COMMIT")
