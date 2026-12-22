# Changelog

## 0.1.6 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung; neue Version, weil sich Paketinhalte geändert haben.

- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).
- Exakte Bindungen angehoben: `auditcore_common==0.2.2`.

## 0.1.5 – unveröffentlicht

Additiv; bestehende Aufrufe verhalten sich unverändert.

- Neu `pacing`: Port `RateLimitStore` (`reserve(key, interval, now, max_wait)`,
  `defer(key, until)`) für einen Abruftakt über Prozessgrenzen hinweg,
  `SharedRateLimit` (`acquire` → `0.0` nach dem Warten oder die Sekunden bis
  zum nächsten freien Platz, ohne zu schlafen; `wait` als Kurzform mit `bool`;
  `pause` nach `Retry-After`) und `MemoryRateLimitStore` (thread-sicher, ein
  Prozess). `reserve` liefert immer die Wartezeit; ein Wert über `max_wait`
  heißt „nicht reserviert, später wiederkommen“ – damit plant ein Aufrufer
  eine Aufgabe mit dieser Frist neu ein, statt einen Worker schlafen zu lassen
  (audit_designer: Takt von 30 s je Host hat drei Celery-Prozesse belegt).
  Anlass: audit_designer ruft denselben Host aus mehreren Celery-Prozessen ab;
  248 × HTTP 429 in einem Staging-Lauf am 25.10.2026.
- Neu `parse_retry_after(value, now=None)`: Sekundenangabe wie bisher, mit
  `now` auch ein HTTP-Datum (RFC 9110, Abschnitt 10.2.3). `raise_for_status`
  nutzt die Funktion ohne `now`; ein HTTP-Datum ergibt dort weiterhin
  `retry_after=None`.
- Neu `RetryPolicy.should_retry(attempt, error)` (reine Entscheidung ohne
  Wartezeit und Zufallszahl, für gespeicherte Versuchszähler) und
  `RetryPolicy.backoff(attempt)` (Abstand ohne Streuung). `delay` rechnet
  über beide, das Ergebnis ist unverändert (Test gegen alle Fehlerarten).

## 0.1.4 – 2026-10-03

Gemeinsamer Release v0.6.0 mit aktuellem Paketstand, Dokumentation und
exakt gebundenen internen Abhängigkeiten.

## 0.1.3 – 2026-09-26 – Paketstand für Release v0.4.2

Keine Verhaltensänderung. README mit den Installationsangaben aus Release v0.4.1. Pins: `auditcore_common==0.2.0`.

## 0.1.2 – 2026-09-26 – Paketstand für Release v0.4.1

Sicherheit: `FeedAdapter` parst RSS/Atom nur noch über `defusedxml`
(`auditcore_common.safe_xml.parse_xml` mit `forbid_dtd=True`) statt über
`xml.etree.ElementTree.fromstring`. Die Vorprüfung auf DOCTYPE/ENTITY bleibt.
Ohne das neue Extra `xml` (`defusedxml>=0.7.1`, Debian: python3-defusedxml)
meldet der Feed-Adapter einen `ConfigError`, es gibt keinen Rückfall auf den
Standardparser. `JsonApiAdapter` braucht das Extra nicht.

- Neue Pflichtabhängigkeit `auditcore_common==0.1.1` (APT
  `python3-auditcore-common`).
- `canonical_hash` rechnet über `auditcore_common.hashing.canonical_sha256`;
  Hashwerte unverändert (Test gegen die bisherige Formel).
- README nach der Vorlage.

## 0.1.1 – 2026-09-25

Refaktorierung ohne Verhaltensänderung; Vertrag `auditcore_harvest.contract/1`
unverändert, alle bisherigen Namen bleiben importierbar.

### Hinzugefügt
- `FetchContext.record(source, record_id, raw, normalized, locator, *, deleted=False)`:
  Datensatz mit Provenienz über den Rohwert in einem Schritt.
- `decode_json(body, message="Antwort ist kein JSON.")`: JSON-Antwortkörper
  lesen, unlesbare Körper als `ParserError` mit quellenspezifischem Text
  (Gegenstück zu `raise_for_status` im Fehlervertrag des Abrufs).
- `page_result(records, issues=(), next_cursor=None, *, total_hint=None)`:
  übliche Seite (abgeschlossen genau ohne Folgecursor, `PARTIAL` bei Issues).
  Die drei Hilfen fassen die in den Quellenpaketen mehrfach kopierten
  Abrufschritte zusammen. Allgemeine Hilfen (JSON-Sicherung, Hashing, XML,
  HTML-Links, Profile) gehören nicht hierher, sondern nach `auditcore_common`.
- `JSON` und `Cursor` (Typaliase des Vertrags) sind aus `auditcore_harvest`
  importierbar.

### Geändert (nur intern bzw. Typen)
- `check_adapter`: die zehn Vertragsfälle sind Methoden einer internen
  Suite-Klasse statt verschachtelter Funktionen (Reihenfolge, Texte und
  Ergebnisse unverändert). `assert_adapter` nennt seine Schlüsselwortparameter
  explizit statt `**kwargs`.
- `HarvestEngine.run`: Seitenschleife nach `_pages` ausgelagert.
- `RetryPolicy`, `RateLimit`, `CancelToken` liegen in `policies`; sie bleiben
  aus `auditcore_harvest` und `auditcore_harvest.engine` importierbar.
- `JsonApiAdapter.fetch_page` und `FeedAdapter.fetch_page` in kleine
  Hilfsfunktionen zerlegt.
- Typen: `SourceAdapter.fetch_page` liefert `PageResult`, `require` den
  geprüften Typ (`type[T] -> T`), `cli._factory` eine Adapterfabrik.
  JSON-Nutzlasten laufen über den dokumentierten Alias `JSON`; `Any` bleibt
  nur dort (Alias) und in `**kwargs` der Testtransporte.

### Messung (Code-Qualitäts-Gate)
| Kennzahl | 0.1.0 | 0.1.1 |
|---|---|---|
| McCabe > 10 | 2 | 0 |
| Funktionen > 60 Zeilen | 3 | 0 |
| Module > 400 Zeilen | 0 | 0 |
| `Any`-Verwendungen | 45 | 3 |
| mypy --strict | 0 | 0 |

## 0.1.0 – 2026-09-22

Erstausgabe mit Vertrag `auditcore_harvest.contract/1`: `HarvestEngine`,
Ports, Referenzadapter (JSON-API, RSS/Atom), Contract-Suite
`auditcore_harvest.testing`, Adapteranleitung und versionierter
Quellenkatalog (35 belegte Quellen). Characterization der Bestandsharvester
aus auditdatabase, audit_designer und regulierung
(`tests/fixtures/legacy_harvest_observed.json`). Netzwerktransporte
(`UrllibTransport`) sind nicht Teil des Kerns, sondern Beispiel in
`docs/examples/urllib_transport.py`.
