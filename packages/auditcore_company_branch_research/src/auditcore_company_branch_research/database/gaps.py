"""Merkt sich, was die lokale Datei nicht aufnahm, damit keine Auskunft zu viel behauptet."""

from collections.abc import Iterable
from threading import RLock

from ..core import _words
from ..decisions import split_name
from .findings import Finding
from .model import Limitation, SourceState

_CODE = "fund_nicht_gespeichert"
NOT_STORED = Limitation(
    _CODE,
    "Zu diesem Schlüssel ist kein eigener Fund gespeichert. Ein früher angezeigter Treffer kann "
    "nicht gespeichert worden sein; bitte erneut suchen.",
)
UNSAVED_FIND = Limitation(
    _CODE, "Mindestens ein Fund dazu wurde nicht gespeichert und fehlt hier; bitte erneut suchen."
)
UNSAVED_STATE = Limitation(
    "quellenstand_nicht_gespeichert", "Der jüngste Stand einer Quelle wurde nicht gespeichert."
)


class Unsaved:
    """Funde und Quellenstände dieser Sitzung, die noch nicht in der Datei stehen."""

    def __init__(self) -> None:
        # Wer speichert, hält die Sperre; sonst sähe ein anderer Faden Funde mitten im Speichern.
        self.lock = RLock()
        self._findings: dict[str, Finding] = {}
        self._states: set[str] = set()

    def expect(self, findings: Iterable[Finding], states: Iterable[SourceState]) -> None:
        self._findings.update({entry.digest: entry for entry in findings})
        self._states.update(state.key for state in states)

    def saved(self, digests: Iterable[str], states: Iterable[SourceState]) -> None:
        for digest in digests:
            self._findings.pop(digest, None)
        self._states.difference_update(state.key for state in states)

    def states(self) -> tuple[Limitation, ...]:
        with self.lock:
            return (UNSAVED_STATE,) if self._states else ()

    def matching(self, text: str) -> tuple[Limitation, ...]:
        """Passt ein fehlender Fund zum Suchtext? Ort und Kennung bleiben außer Betracht."""
        words = _words(text).split()
        with self.lock:
            found = any(
                all(word in entry.search_text for word in words)
                for entry in self._findings.values()
            )
        return (UNSAVED_FIND,) if found else ()

    def about(self, key: str, stored: Iterable[Finding] = ()) -> tuple[Limitation, ...]:
        """Fehlt ein Fund gleichen Namens oder gleicher Kennung?"""
        named = split_name(key)
        keys = {named[0] if named else key}
        for entry in stored:
            keys |= {entry.name_key, entry.organisation_key}
        keys.discard("")
        with self.lock:
            found = any(
                entry.name_key in keys or entry.organisation_key in keys
                for entry in self._findings.values()
            )
        return (UNSAVED_FIND,) if found else ()
