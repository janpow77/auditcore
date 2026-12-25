"""Gleicht den letzten Stand regelmäßig mit der Firmendatenbank ab."""

from dataclasses import dataclass
from time import monotonic

from .last_state import LastState
from .marks import Numbers
from .model import Limitation, SourceError
from .presence import Ask, compare

# So viele Sekunden nach einem gelungenen Abgleich ist der nächste fällig.
INTERVAL = 3600.0
# So viele Sekunden nach einem Fehler, damit nicht jede Suche erneut wartet.
RETRY = 300.0
# Zeitgrenze für alle Pakete zusammen; höchstens ein Viertel der Restzeit des Aufrufs.
_LIMIT = 10.0
_SHARE = 0.25
_DOUBTFUL = Limitation(
    "abgleich_auffaellig",
    "Die Firmendatenbank meldet auffällig viele gespeicherte Einträge als nicht mehr vorhanden. "
    "Sie bleiben im gespeicherten Stand, bis ein Abgleich nach mindestens einer Stunde das "
    "bestätigt.",
    reduces=False,
)


@dataclass(frozen=True)
class Contact:
    """Was ein Kontakt ergibt: Hinweise für die Antwort und zu Löschendes."""

    notes: tuple[Limitation, ...] = ()
    gone: Numbers = Numbers()


class Reconciler:
    """Findet im letzten Stand, was die Firmendatenbank nicht mehr ausgibt.

    Übertragen werden nur Kennungen, die von ihr selbst stammen.
    """

    def __init__(self, last_state: LastState, ask: Ask) -> None:
        self._last_state = last_state
        self._ask = ask
        self._due = float("-inf")
        # Bis zum nächsten Versuch trägt jede Antwort den Hinweis zum jüngsten Abgleich.
        self._notes: tuple[Limitation, ...] = ()

    def contact(self, stock: str, deadline: float) -> Contact:
        """Bei jedem Kontakt aufzurufen; ein Fehler gilt nie als Ausfall der Firmendatenbank."""
        start = monotonic()
        if start < self._due:
            return Contact(self._notes)
        gone = Numbers()
        try:
            gone, doubtful = self._compare(stock, start + min(_LIMIT, (deadline - start) * _SHARE))
        except SourceError as exc:
            # Ältere Gegenstellen kennen keinen Abgleich; das ändert sich nicht so bald.
            wait = INTERVAL if exc.code == "falsche_adresse" else RETRY
            text = (
                "Gelöschte Einträge ließen sich nicht mit der Firmendatenbank abgleichen "
                f"({exc.code}). Der gespeicherte Stand verfällt {self._last_state.days} Tage "
                "nach seinem Abruf."
            )
            self._notes = (Limitation("abgleich_fehlt", text, reduces=False),)
        else:
            wait, self._notes = INTERVAL, (_DOUBTFUL,) if doubtful else ()
        self._due = monotonic() + wait
        return Contact(self._notes, gone)

    def _compare(self, stock: str, deadline: float) -> tuple[Numbers, Numbers]:
        """Sicher Gelöschtes und das, was noch zu bestätigen ist."""
        known = self._last_state.numbers(stock)
        checked = compare(self._ask, stock, known, deadline)
        if checked.failure:
            raise checked.failure
        confirmed = self._last_state.confirm(stock, checked.doubtful, INTERVAL)
        doubtful = checked.doubtful - confirmed
        return checked.gone - doubtful, doubtful
