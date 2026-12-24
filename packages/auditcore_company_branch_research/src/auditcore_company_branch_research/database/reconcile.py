"""Gleicht den letzten Stand regelmäßig mit der Firmendatenbank ab."""

from collections.abc import Callable
from time import monotonic

from .contract import Fields
from .forget import Numbers
from .last_state import LastState
from .messages import Reply, same_stock
from .model import Limitation, SourceError

_NUMBERS = 1000
# So viele Sekunden nach einem gelungenen Abgleich ist der nächste fällig.
INTERVAL = 3600.0


class Reconciler:
    """Löscht aus dem letzten Stand, was die Firmendatenbank nicht mehr ausgibt.

    Übertragen werden nur Kennungen, die von ihr selbst stammen.
    """

    def __init__(self, last_state: LastState, ask: Callable[[object], Reply]) -> None:
        self._last_state = last_state
        self._ask = ask
        self._due = float("-inf")

    def contact(self, stock: str) -> tuple[Limitation, ...]:
        """Bei jedem Kontakt aufzurufen; nach einem Fehler holt der nächste ihn nach."""
        if monotonic() < self._due:
            return ()
        try:
            self._reconcile(stock)
        except SourceError as exc:
            if exc.code == "falsche_adresse":
                # Ältere Gegenstellen kennen keinen Abgleich.
                self._due = monotonic() + INTERVAL
            text = (
                "Gelöschte Einträge ließen sich nicht mit der Firmendatenbank abgleichen "
                f"({exc.code}). Der gespeicherte Stand verfällt {self._last_state.days} Tage "
                "nach seinem Abruf."
            )
            return (Limitation("abgleich_fehlt", text, reduces=False),)
        self._due = monotonic() + INTERVAL
        return ()

    def _reconcile(self, stock: str) -> None:
        known = self._last_state.numbers(stock)
        left = self._left(stock, known)
        if known.firms and not left.firms or known.records and not left.records:
            # „Alles gelöscht“ kann ein Fehler der Gegenstelle sein und zählt erst beim zweiten Mal.
            left |= self._left(stock, known)
        if gone := known - left:
            self._last_state.forget(stock, gone)

    def _left(self, stock: str, known: Numbers) -> Numbers:
        firms, records, left = sorted(known.firms), sorted(known.records), Numbers()
        for start in range(0, max(len(firms), len(records)), _NUMBERS):
            part = slice(start, start + _NUMBERS)
            reply = self._ask({"firmen": firms[part], "belege": records[part]})
            same_stock(reply, stock)
            entry = Fields(reply.data)
            left |= Numbers(frozenset(entry.texts("firmen")), frozenset(entry.texts("belege")))
        return left
