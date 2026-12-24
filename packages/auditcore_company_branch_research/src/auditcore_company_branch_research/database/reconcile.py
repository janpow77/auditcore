"""Gleicht den letzten Stand regelmäßig mit der Firmendatenbank ab."""

from collections.abc import Callable
from time import monotonic

from .contract import Fields
from .forget import Numbers
from .last_state import LastState
from .messages import Reply, same_stock
from .model import Limitation, SourceError, Withheld

_NUMBERS = 1000
# So viele Sekunden nach einem gelungenen Abgleich ist der nächste fällig.
INTERVAL = 3600.0
# So viele Sekunden nach einem Fehler, damit nicht jede Suche erneut wartet.
RETRY = 300.0
# Zeitgrenze für alle Pakete zusammen; höchstens ein Viertel der Restzeit des Aufrufs.
_LIMIT = 10.0
_SHARE = 0.25


class Reconciler:
    """Löscht aus dem letzten Stand, was die Firmendatenbank nicht mehr ausgibt.

    Übertragen werden nur Kennungen, die von ihr selbst stammen.
    """

    def __init__(self, last_state: LastState, ask: Callable[[object, float], Reply]) -> None:
        self._last_state = last_state
        self._ask = ask
        self._due = float("-inf")
        # Bis zum nächsten Versuch trägt jede Antwort den Hinweis auf den fehlenden Abgleich.
        self._missing: tuple[Limitation, ...] = ()
        # Fund des jüngsten Abgleichs; bis zum nächsten steht er in jeder Antwort.
        self.withheld: tuple[Withheld, ...] = ()

    def contact(self, stock: str, deadline: float) -> tuple[Limitation, ...]:
        """Bei jedem Kontakt aufzurufen; ein Fehler gilt nie als Ausfall der Firmendatenbank."""
        start = monotonic()
        if start < self._due:
            return self._missing
        try:
            self._reconcile(stock, start + min(_LIMIT, (deadline - start) * _SHARE))
        except SourceError as exc:
            # Ältere Gegenstellen kennen keinen Abgleich; das ändert sich nicht so bald.
            wait = INTERVAL if exc.code == "falsche_adresse" else RETRY
            text = (
                "Gelöschte Einträge ließen sich nicht mit der Firmendatenbank abgleichen "
                f"({exc.code}). Der gespeicherte Stand verfällt {self._last_state.days} Tage "
                "nach seinem Abruf."
            )
            self._missing = (Limitation("abgleich_fehlt", text, reduces=False),)
        else:
            wait, self._missing = INTERVAL, ()
        self._due = monotonic() + wait
        return self._missing

    def _reconcile(self, stock: str, deadline: float) -> None:
        known = self._last_state.numbers(stock)
        left = self._left(stock, known, deadline)
        if known.firms and not left.firms or known.records and not left.records:
            # „Alles gelöscht“ kann ein Fehler der Gegenstelle sein und zählt erst beim zweiten Mal.
            left |= self._left(stock, known, deadline)
        gone = known - left
        self.withheld = self._last_state.forget(stock, gone) if gone else ()

    def _left(self, stock: str, known: Numbers, deadline: float) -> Numbers:
        firms, records, left = sorted(known.firms), sorted(known.records), Numbers()
        for start in range(0, max(len(firms), len(records)), _NUMBERS):
            part = slice(start, start + _NUMBERS)
            reply = self._ask({"firmen": firms[part], "belege": records[part]}, deadline)
            same_stock(reply, stock)
            entry = Fields(reply.data)
            left |= Numbers(frozenset(entry.texts("firmen")), frozenset(entry.texts("belege")))
        return left
