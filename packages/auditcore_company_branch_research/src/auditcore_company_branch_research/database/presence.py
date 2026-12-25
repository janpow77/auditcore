"""Fragt, ob Firmen und Belege noch bestehen, und deutet die Antwort vorsichtig."""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, replace

from .contract import Fields
from .marks import Numbers, mark
from .messages import Reply, database_key, same_stock
from .model import (
    DATABASE,
    GONE,
    PRESENT,
    UNCHECKED,
    Answer,
    Limitation,
    Origin,
    Presence,
    SourceError,
)
from .notes import UNCLEAR

_NUMBERS = 1000
# Diese Dauerregeln lassen im Abgleich nur weg, was ohnehin niemand mehr ausgibt.
_HARMLESS = frozenset(("personen_ausgenommen", UNCLEAR))
# Mehr als so viele und mehr als dieser Anteil zugleich gelten als auffällig.
_MANY = 10
_SHARE = 0.2

Ask = Callable[[object, float], Reply]
Pair = tuple[str, str]


@dataclass(frozen=True)
class Checked:
    """Ergebnis eines Abgleichs; ``failure`` nennt, warum er vorzeitig endete."""

    asked: Numbers = Numbers()
    left: Numbers = Numbers()
    failure: SourceError | None = None

    @property
    def gone(self) -> Numbers:
        return self.asked - self.left

    @property
    def doubtful(self) -> Numbers:
        """Fehlendes, wenn auffällig viel fehlt; Firmen und Belege zählen getrennt."""
        gone = self.gone
        firms = _many(len(gone.firms), len(self.asked.firms))
        records = _many(len(gone.records), len(self.asked.records))
        return Numbers(
            gone.firms if firms else frozenset(), gone.records if records else frozenset()
        )


def _many(gone: int, asked: int) -> bool:
    return gone > _MANY and gone > asked * _SHARE


def _once(ask: Ask, stock: str, part: Numbers, deadline: float) -> Numbers:
    body = {"firmen": sorted(part.firms), "belege": sorted(part.records)}
    reply = ask(body, deadline)
    same_stock(reply, stock)
    _complete(reply)
    entry = Fields(reply.data)
    return part & Numbers(frozenset(entry.texts("firmen")), frozenset(entry.texts("belege")))


def _complete(reply: Reply) -> None:
    """Wirft, wenn die Antwort sich selbst als gemindert bezeichnet."""
    if any(entry.reduces and entry.code not in _HARMLESS for entry in reply.limitations):
        raise SourceError(
            "abgleich_unvollstaendig",
            "Die Firmendatenbank nennt den Abgleich selbst unvollständig; er zählt nicht.",
        )


def compare(ask: Ask, stock: str, known: Numbers, deadline: float) -> Checked:
    """Fragt paketweise nach allen Kennungen. Was vor einem Fehler geklärt war, bleibt geklärt."""
    firms, records = sorted(known.firms), sorted(known.records)
    asked = left = Numbers()
    for start in range(0, max(len(firms), len(records)), _NUMBERS):
        cut = slice(start, start + _NUMBERS)
        part = Numbers(frozenset(firms[cut]), frozenset(records[cut]))
        try:
            found = _once(ask, stock, part, deadline)
            if part.firms and not found.firms or part.records and not found.records:
                # „Alles weg“ kann ein Fehler sein und zählt erst beim zweiten Mal.
                found |= _once(ask, stock, part, deadline)
        except SourceError as exc:
            return Checked(asked, left, exc)
        asked, left = asked | part, left | found
    return Checked(asked, left)


def unchecked(
    companies: Iterable[str], records: Iterable[Pair], *notes: Limitation
) -> Answer[Presence]:
    presence = Presence(dict.fromkeys(companies, UNCHECKED), dict.fromkeys(records, UNCHECKED))
    return Answer(presence, (), notes)


def _failed(cause: SourceError) -> Limitation:
    if cause.code == "falsche_adresse":
        return Limitation("abgleich_fehlt", "Diese Firmendatenbank bietet keinen Abgleich.")
    return Limitation(cause.code, f"{cause.text} Nicht alle Kennungen sind geprüft.")


def look_up(
    call: Callable[[str, object], Reply], wanted: Answer[Presence], accept_many: bool
) -> Answer[Presence]:
    """Stand je Kennung; ohne eindeutige Antwort bleibt es bei „nicht geprüft“."""
    companies, pairs = wanted.data.companies, wanted.data.records
    if not companies and not pairs:
        return wanted
    try:
        # Erst der Bestand: Kennungen einer anderen Firmendatenbank gehen nicht hinaus.
        info = call("auskunft", None)
        _complete(info)
    except SourceError as exc:
        return replace(wanted, limitations=(_failed(exc),))
    prefix = database_key(info.stock, "")

    def number(key: str) -> str:
        return mark(key.removeprefix(prefix)) if key.startswith(prefix) else ""

    firms = {key: number(key) for key in companies}
    records = {pair: mark(pair[1]) if number(pair[0]) else "" for pair in pairs}
    known = Numbers(frozenset(firms.values()) - {""}, frozenset(records.values()) - {""})
    # Jedes Paket hat seine eigene Gesamtzeit, sonst reichte sie bei vielen Kennungen nie.
    checked = compare(lambda body, _: call("abgleich", body), info.stock, known, 0.0)
    gone = checked.gone if accept_many else checked.gone - checked.doubtful

    def state(entry: str, left: frozenset[str], lost: frozenset[str]) -> str:
        return PRESENT if entry in left else GONE if entry in lost else UNCHECKED

    presence = Presence(
        {key: state(entry, checked.left.firms, gone.firms) for key, entry in firms.items()},
        {pair: state(entry, checked.left.records, gone.records) for pair, entry in records.items()},
    )
    foreign = sum(not entry for entry in (*firms.values(), *records.values()))
    origin = Origin(DATABASE, info.stock, info.data_as_of)
    return Answer(presence, (origin,), tuple(_notes(checked, foreign, accept_many)))


def _notes(checked: Checked, foreign: int, accept_many: bool) -> Iterator[Limitation]:
    if foreign:
        text = f"{foreign} Kennungen sind ungültig oder stammen aus einer anderen Firmendatenbank."
        yield Limitation("kennung_unpassend", text)
    if checked.failure:
        yield _failed(checked.failure)
    if checked.doubtful and not accept_many:
        gone, asked = checked.gone, checked.asked
        yield Limitation(
            "auffaellig_viele",
            f"Auffällig viel fehlt auf einmal: {len(gone.firms)} von {len(asked.firms)} Firmen "
            f"und {len(gone.records)} von {len(asked.records)} Belegen. Entfernen "
            "erst nach einem zweiten Lauf mit Abstand, und nur, was hier ungeprüft blieb und dort "
            "fehlt.",
        )
