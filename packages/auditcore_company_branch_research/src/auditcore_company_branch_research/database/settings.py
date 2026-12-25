"""Betriebsart, Speicherort und Verbindung der Unternehmenssuche."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .last_state import KEPT_DAYS
from .transport import Connection, Secret

WITHOUT, ON_THIS_MACHINE, IN_NETWORK = "ohne", "lokal", "netz"
MODES = (WITHOUT, ON_THIS_MACHINE, IN_NETWORK)
_CONNECTION_KEYS = {
    "adresse": "address",
    "zertifizierungsstelle": "ca_file",
    "zeitgrenze_verbindung": "connect_timeout",
    "zeitgrenze_lesen": "read_timeout",
    "zeitgrenze_gesamt": "total",
    "hoechstgroesse": "max_bytes",
    "seitengroesse": "page_size",
    "hoechstzahl_seiten": "max_pages",
}
_MAX_DAYS = 3650


@dataclass(frozen=True)
class Settings:
    """Betriebsart und Speicherort. Ohne Firmendatenbank genügt der Pfad der lokalen Datei."""

    local_path: Path
    mode: str = WITHOUT
    connection: Connection | None = None
    ranking: Mapping[str, Sequence[str]] = field(default_factory=dict)
    # Tage bis zum Verfall des letzten Stands der Firmendatenbank; 0 speichert keinen.
    last_state_days: int = KEPT_DAYS

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError("Die Betriebsart ist ohne, lokal oder netz.")
        if (self.mode == WITHOUT) != (self.connection is None):
            raise ValueError("Eine Verbindung gehört genau zu den Betriebsarten lokal und netz.")
        if self.connection and self.connection.local != (self.mode == ON_THIS_MACHINE):
            raise ValueError("Die Adresse passt nicht zur Betriebsart lokal oder netz.")
        if type(self.last_state_days) is not int or not 0 <= self.last_state_days <= _MAX_DAYS:
            raise ValueError(f"letzter_stand_tage liegt zwischen 0 und {_MAX_DAYS}.")

    @classmethod
    def read(cls, values: Mapping[str, object], secret: Secret | None = None) -> "Settings":
        """Liest eine Konfiguration. Das Geheimnis kommt immer getrennt vom Aufrufer."""
        allowed = {"lokale_datenbank", "betriebsart", "firmendatenbank", "rangfolge"}
        allowed.add("letzter_stand_tage")
        database = values.get("firmendatenbank") or {}
        ranking = values.get("rangfolge") or {}
        if not isinstance(database, Mapping) or not isinstance(ranking, Mapping):
            raise ValueError("firmendatenbank und rangfolge sind Zuordnungen.")
        # Unbekannte Namen nennen, nie Werte: Es könnte ein Geheimnis darunter sein.
        unknown = {*(values.keys() - allowed), *(database.keys() - _CONNECTION_KEYS.keys())}
        if unknown:
            raise ValueError(
                f"Unbekannte Angabe: {', '.join(sorted(unknown))}. "
                "Zugangsdaten gehören nicht in die Konfiguration."
            )
        days = values.get("letzter_stand_tage", KEPT_DAYS)
        if type(days) is not int:
            raise ValueError("letzter_stand_tage ist eine ganze Zahl.")
        path = values.get("lokale_datenbank")
        if not isinstance(path, (str, Path)) or not str(path):
            raise ValueError("lokale_datenbank braucht einen Pfad.")
        return cls(
            Path(path),
            str(values.get("betriebsart", WITHOUT)),
            _connection(database, secret) if database else None,
            dict(ranking),
            days,
        )


def _connection(values: Mapping[str, object], secret: Secret | None) -> Connection:
    options = {_CONNECTION_KEYS[key]: value for key, value in values.items()}
    address, ca_file = options.pop("address", None), options.pop("ca_file", None)
    if not isinstance(address, str) or not isinstance(ca_file, (str, Path, type(None))):
        raise ValueError("firmendatenbank braucht eine adresse als Text.")
    numbers: dict[str, int] = {}
    for key, value in options.items():
        if type(value) is not int:
            raise ValueError("Zeit- und Mengengrenzen sind ganze Zahlen.")
        numbers[key] = value
    return Connection(address, secret, Path(ca_file) if ca_file else None, **numbers)
