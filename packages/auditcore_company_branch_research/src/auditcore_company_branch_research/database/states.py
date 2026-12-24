"""Letzter Stand der Firmendatenbank in der lokalen Datei."""

import json
from collections.abc import Sequence

from .file import LocalFile
from .findings import pack
from .forget import forget, stored_numbers
from .marks import Numbers
from .text import storable


class StoredStates:
    """Teil der lokalen Datenbank: speichern, lesen, verfallen lassen, Gelöschtes entfernen."""

    file: LocalFile

    def save_state(self, request: str, pages: Sequence[object], at: str) -> None:
        """Ersetzt den letzten Stand der Firmendatenbank für diese Anfrage."""
        with self.file.write() as link:
            link.execute(
                "INSERT INTO last_state (request, saved_at, pages) VALUES (?, ?, ?) "
                "ON CONFLICT (request) DO UPDATE SET saved_at = excluded.saved_at, "
                "pages = excluded.pages",
                (storable(request), at, storable(pack(pages))),
            )

    def load_state(self, request: str) -> tuple[str, list[object]] | None:
        """Letzter Stand der Firmendatenbank für diese Anfrage mit seinem Zeitpunkt."""
        with self.file.read() as link:
            found = link.execute(
                "SELECT saved_at, pages FROM last_state WHERE request = ?", (storable(request),)
            ).fetchone()
        return (str(found[0]), list(json.loads(found[1]))) if found else None

    def expire_states(self, before: str) -> dict[str, str]:
        """Löscht Stände der Firmendatenbank, die vor ``before`` abgerufen wurden."""
        with self.file.read() as link:
            query = "SELECT request, saved_at FROM last_state WHERE saved_at < ?"
            found = dict(link.execute(query, (before,)).fetchall())
        if found:
            with self.file.write() as link:
                link.execute("DELETE FROM last_state WHERE saved_at < ?", (before,))
        return found

    def state_numbers(self, stock: str) -> Numbers:
        """Firmen und Belege dieser Firmendatenbank, die lokal gespeichert sind."""
        with self.file.read() as link:
            return stored_numbers(link, stock)

    def forget_numbers(self, stock: str, gone: Numbers) -> None:
        """Entfernt Firmen und Belege, welche die Firmendatenbank nicht mehr ausgibt."""
        with self.file.write() as link:
            forget(link, stock, gone)

    def confirm_numbers(self, stock: str, gone: Numbers, at: str, before: str) -> Numbers:
        """Merkt fraglich Gelöschtes; gibt zurück, was schon vor ``before`` ebenso fehlte."""
        with self.file.write() as link:
            query = "SELECT noted_at, numbers FROM pending_deletion WHERE stock = ?"
            row = link.execute(query, (stock,)).fetchone()
            if row and gone:
                if row[0] > before:
                    return Numbers()
                if noted := gone & Numbers(*map(frozenset, json.loads(row[1]))):
                    # Der Eintrag bleibt, bis nichts mehr fraglich ist: Bricht das Programm vor
                    # dem Löschen ab, bestätigt ihn der nächste Abgleich erneut.
                    return noted
            link.execute("DELETE FROM pending_deletion WHERE stock = ?", (stock,))
            if gone:
                numbers = pack([sorted(gone.firms), sorted(gone.records)])
                link.execute(
                    "INSERT INTO pending_deletion (stock, noted_at, numbers) VALUES (?, ?, ?)",
                    (stock, at, numbers),
                )
        return Numbers()
