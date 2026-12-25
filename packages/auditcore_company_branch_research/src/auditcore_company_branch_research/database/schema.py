"""Aufbau der lokalen Datenbank. Jede Fassung ist ein Schritt; alte Schritte ändern sich nie."""

# Kennzeichnet die Datei als lokale Datenbank dieses Bausteins („acfd“ in ASCII).
APPLICATION_ID = 0x61636664

_VERSION_1 = (
    """CREATE TABLE search_run (
        id INTEGER PRIMARY KEY AUTOINCREMENT, finished_at TEXT NOT NULL,
        programme_version TEXT NOT NULL, mode TEXT NOT NULL, query TEXT NOT NULL,
        complete INTEGER NOT NULL, origins TEXT NOT NULL, limitations TEXT NOT NULL)""",
    # Eine Originalzeile je Beleg. slot erkennt eine geänderte Fassung desselben Satzes.
    """CREATE TABLE finding (
        id INTEGER PRIMARY KEY AUTOINCREMENT, digest TEXT NOT NULL UNIQUE, slot TEXT NOT NULL,
        name_key TEXT NOT NULL, organisation_key TEXT NOT NULL, search_text TEXT NOT NULL,
        content TEXT NOT NULL, hits TEXT NOT NULL, data_as_of TEXT NOT NULL,
        origin_key TEXT NOT NULL, first_at TEXT NOT NULL, last_at TEXT NOT NULL,
        replaced_at TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX finding_slot ON finding (slot)",
    "CREATE INDEX finding_origin ON finding (origin_key)",
    "CREATE INDEX finding_name ON finding (name_key)",
    "CREATE INDEX finding_organisation ON finding (organisation_key)",
    """CREATE TABLE run_hit (
        run_id INTEGER NOT NULL REFERENCES search_run, position INTEGER NOT NULL,
        keys TEXT NOT NULL, snapshot TEXT NOT NULL, PRIMARY KEY (run_id, position))""",
    """CREATE TABLE source_state (
        id INTEGER PRIMARY KEY AUTOINCREMENT, recorded_at TEXT NOT NULL, key TEXT NOT NULL,
        name TEXT NOT NULL, state TEXT NOT NULL, data_as_of TEXT NOT NULL,
        retrieved_at TEXT NOT NULL, rows INTEGER, usage TEXT NOT NULL, note TEXT NOT NULL)""",
    "CREATE INDEX source_state_key ON source_state (key, id)",
    # Nur anfügen: Frühere Entscheidungen bleiben nachvollziehbar.
    """CREATE TABLE decision (
        id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL, status TEXT NOT NULL,
        decided_at TEXT NOT NULL, decided_by TEXT NOT NULL, reason TEXT NOT NULL,
        keys TEXT NOT NULL, names TEXT NOT NULL, places TEXT NOT NULL, evidence TEXT NOT NULL)""",
    "CREATE INDEX decision_key ON decision (key, id)",
    # Welche Belege welche Firmendatenbank schon als Vorschlag bekommen hat.
    """CREATE TABLE transfer (
        target TEXT NOT NULL, evidence TEXT NOT NULL, proposal TEXT NOT NULL,
        sent_at TEXT NOT NULL, result TEXT NOT NULL, note TEXT NOT NULL,
        PRIMARY KEY (target, evidence))""",
)
_VERSION_2 = (
    # Je Anfrage nur die jüngste vollständige Antwort; Gelöschtes verschwindet mit ihr.
    """CREATE TABLE last_state (
        request TEXT PRIMARY KEY, saved_at TEXT NOT NULL, pages TEXT NOT NULL)""",
)
_VERSION_3 = (
    # Auffällig viele Löschungen je Bestand; sie gelten erst nach einer späteren Bestätigung.
    """CREATE TABLE pending_deletion (
        stock TEXT PRIMARY KEY, noted_at TEXT NOT NULL, numbers TEXT NOT NULL)""",
)
# Schritt n hebt eine Datei von Fassung n - 1 auf Fassung n.
STEPS: tuple[tuple[str, ...], ...] = (_VERSION_1, _VERSION_2, _VERSION_3)
