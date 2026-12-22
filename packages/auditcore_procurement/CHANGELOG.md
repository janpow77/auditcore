# Changelog auditcore_procurement

## 0.4.1 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung; neue Version, weil sich Paketinhalte geändert haben.

- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).
- Exakte Bindungen angehoben: `auditcore_common==0.2.2`,
  `auditcore_harvest==0.1.6`.

## 0.4.0 – 2026-11-24

Neues Profil `procurement.hvtg 2026.11.1` (`CURRENT_PROFILE`) und Abfragen
nationaler Vorschriften je Stichtag. 2026.10.1 und ältere Profile bleiben
bytegleich und ladbar; Ergebnisse mit gepinntem Profil ändern sich nicht.

- Soziale und andere besondere Dienstleistungen: 750.000 EUR (Art. 4 Buchst. d
  RL 2014/24/EU) und 1.000.000 EUR (Art. 15 Buchst. c RL 2014/25/EU) gelten ab
  18.04.2016 ohne Enddatum, weil Art. 6 RL 2014/24/EU und Art. 17
  RL 2014/25/EU nur die übrigen Werte alle zwei Jahre neu festsetzen. Wortlaut
  dieser Artikel und die am 23.11.2026 geprüften Änderungsrechtsakte stehen im
  Profil (`tools/build_eu_regimes_2026_11.py`). Alle übrigen Werte ab 2028
  bleiben „nicht hinterlegt“.
- Schema: Zeilen dürfen `valid_to: null` tragen, nur mit Begründung
  `open_end`; die Katalogausgabe führt `open_end` in jeder Zeile (`None` bei
  befristeten Werten).
- Der Hinweis zu zentralen Regierungsbehörden zitiert § 106 Abs. 2 Nr. 1 GWB
  „in der Fassung ab 01.07.2026“ statt mit Abrufdatum und nennt die Fassung
  vom 18.04.2016 bis 30.06.2026.
- Neue öffentliche Namen: `central_government_rule`, `CentralGovernmentRule`
  (Modul `authority_rules`); `check_small_lots`, `Lot`, `estimation_hints`,
  `small_lots_rule`, `VgvProvision` (Modul `lot_rules`, § 3 Abs. 1, 4, 7, 8
  und 9 VgV in allen Fassungen seit 18.04.2016). `check_small_lots` meldet
  `PASS`, wenn die Ausnahme möglich ist, und `WARNING`, wenn als ausgenommen
  markierte Lose die Bedingungen nicht erfüllen.
- `profile_from_ruleset(..., year_bound=True)` ohne `eu_version` übernimmt
  jetzt 2026.11.1 (anderer Fingerprint); `eu_version="2026.10.1"` reproduziert
  den bisherigen.
- Werttests gegen Sollwerte, die wörtlich aus den amtlichen Texten zitiert
  sind (`tests/test_quoted_thresholds.py`, `tests/test_national_rules.py`).

## 0.3.1 – 2026-11-04

Keine Verhaltensänderung. Neuer exakter Pin `auditcore_harvest==0.1.5` (additiv: gemeinsame Abruf-Taktung `SharedRateLimit`/`RateLimitStore`, `parse_retry_after`, `RetryPolicy.should_retry`/`backoff`).

## 0.3.0 – 2026-10-13

EU-Schwellenwerte vollständig: Profil `procurement.hvtg 2026.10.1` (Schema 3,
`CURRENT_PROFILE`) führt neben der Jahrestabelle der Vorprüfung den Block
`eu_regimes` mit allen Schwellenwerten 2014–2027 je Regime, Auftragsart,
Auftraggeberart und Geltungszeitraum.

- Neu: Sektorenaufträge (Art. 15 RL 2014/25/EU, bis 17.04.2016 Art. 16
  RL 2004/17/EG), Konzessionen (Art. 8 Abs. 1 RL 2014/23/EU, ab 18.04.2016),
  Verteidigung und Sicherheit (Art. 8 RL 2009/81/EG), soziale und andere
  besondere Dienstleistungen (750.000 EUR nach Art. 4 Buchst. d RL 2014/24/EU,
  1.000.000 EUR nach Art. 15 Buchst. c RL 2014/25/EU, jeweils ab 18.04.2016).
  Die Werte für öffentliche Bau-, Liefer- und Dienstleistungsaufträge wurden
  am 13.10.2026 erneut am amtlichen Text geprüft: keine Abweichung.
- Jeder Wert nennt Verordnung, ABl.-Fundstelle, CELEX-Nummer, SHA-256 des
  abgerufenen Dokuments und den Wortlaut der einschlägigen Artikel
  (`tools/build_eu_regimes_profile.py`, `tools/eu_threshold_sources.json`).
  Das Profil lädt nicht, wenn ein Wert nicht im hinterlegten Wortlaut steht
  oder Jahrestabelle und Regimetabelle voneinander abweichen.
- Neue öffentliche Namen: `eu_catalogue`, `check_eu_threshold`,
  `eu_regime_threshold` (Module `eu_thresholds`, `eu_regimes`); sie werten nur
  den EU-Teil aus und geben keine nationale Stufe zurück.
  `check_threshold` nimmt zusätzlich `regime` und `contract_type`
  (nur `mode="strict"`).
- Unverändert: Ergebnisse aller bisherigen Aufrufe (`run_prechecks`,
  `check_threshold` ohne `regime`, beide Modi); die Profile 2026.09.1 bis
  2026.09.3 bleiben bytegleich und ladbar. `profile_from_ruleset(...,
  year_bound=True)` ohne `eu_version` übernimmt jetzt 2026.10.1 (anderer
  Fingerprint, gleiche Werte); `eu_version="2026.09.3"` reproduziert den
  bisherigen Fingerprint.
- Nicht enthalten: Zeiträume vor 2014 und ab 2028, Baukonzessionen nach
  Art. 56 RL 2004/18/EG vor dem 18.04.2016, subventionierte Aufträge (Art. 13
  RL 2014/24/EU), Wettbewerbe als eigene Auftragsart.

## 0.2.5 – 2026-10-03

Keine Verhaltensänderung. Fachliche Spezifikation `docs/spezifikation.md` (Zweck, Verträge, Invarianten, Fehlerfälle, Abgrenzung, bewusste Abweichungen vom Altverhalten mit benannten Legacy-Varianten); Status im Paketkatalog „spezifiziert“. 12 Invarianten (I1–I12) als Hypothesis-Eigenschaftstests in `tests/test_spezifikation.py`; keine Befunde. `hypothesis` im Extra `dev`.

## 0.2.4 – 2026-09-26 – Paketstand für Release v0.4.2

Keine Verhaltensänderung. README mit den Installationsangaben aus Release v0.4.1. Pins: `auditcore_common==0.2.0`, `auditcore_harvest==0.1.3`.

## 0.2.3 – 2026-09-26 – Paketstand für Release v0.4.1

Keine Verhaltensänderung. Pflichtabhängigkeit `auditcore_common==0.1.1`, Extra `sources` pinnt `auditcore_harvest==0.1.2`; README nach der Vorlage.

## 0.2.2 – Hilfsfunktionen aus auditcore_common

Keine fachliche Änderung. Neue Laufzeitabhängigkeit `auditcore_common==0.1.0`
(APT `python3-auditcore-common`).

- Profil-Fingerprint → `hashing.canonical_sha256`, `load_profile` →
  `profiles.load_packaged_profile(invalid_name="missing")` (ohne Typprüfung
  wie bisher). Das Laden der EU-Jahrestabelle (`_packaged_eu_block`) bleibt
  wegen eigener Meldung und Schemaprüfung im Paket.
- Meldungen und Ergebnisse unverändert; 241 Tests grün.

## 0.2.1 – Refaktorierung ohne Verhaltensänderung

Keine fachliche Änderung: Alle 241 Tests (Replays der beobachteten
Originalausgaben – 57 Normalisierungs-/Datei-/Query-Fälle, 13 Abrufszenarien,
27 Precheck-Fälle, 30 Company-Client-Fälle –, Jahresschwellen-, Policy- und
Architekturtests) laufen unverändert grün. Zusätzlich lokal alte und neue
Implementierung verglichen: 20 000 zufällig erzeugte TED-Notices
(`normalize_notice` mit/ohne Auftragnehmerpflicht, `inspect_notice`,
`extract_*`, `to_iso_date`, `to_ted_date`), 3 000 Datei-Importe und Queries,
18 000 Precheck-Läufe über alle drei Profile in beiden Modi sowie 3 000
fehlerhafte Profile (Fehlermeldungen) und `profile_from_ruleset` – Ergebnisse
identisch.

- `ted.py` geteilt: Werteextraktion (`extract_text`, `extract_list`,
  `extract_amount`, `to_iso_date`, `first_present`) in `ted_values.py`;
  `ted` stellt alle öffentlichen Namen weiter bereit. `extract_text` über die
  Hilfen `_language_text`/`_first_text`, `normalize_notice` über
  `_field_value`, `inspect_notice` über `_amount_issues`.
- `prechecks.py` geteilt: Profilmodell, Profilprüfung, mitgelieferte Profile und
  EU-Zeiträume in `precheck_profile.py`; Status und Ergebniszeile in
  `precheck_common.py`; Schwellenwertprüfung (Legacy und strict) in
  `precheck_threshold.py`. `prechecks` re-exportiert alle öffentlichen Namen
  (`__all__`); Klassen sind dieselben Objekte.
- `_schema2` in `_eu_periods`/`_eu_period_row` zerlegt, die strikte
  Schwellenprüfung in `_case_threshold`, `_strict_tier`, `_strict_verdict`;
  Reihenfolge der Prüfungen und Fehlermeldungen unverändert.
- Typen: Eingaben der TED-Funktionen `object` statt `Any`; benannte Grenztypen
  `ProfileData` (Profil-/Regelwerk-JSON), `CheckResult` (Ergebniszeile) und
  `Mapping[str, object]` für Belege.

Abhängige Pakete: `auditcore_risk` pinnt `auditcore_procurement==0.2.1`
(Extra `procurement` und `dev`), `packaging/library-extras.json` entsprechend.

| Messung (nur `src/`) | 0.2.0 | 0.2.1 |
|---|---|---|
| Funktionen mit McCabe > 10 | 4 | 0 |
| Module > 400 Zeilen | 2 (`prechecks.py` 787, `ted.py` 472) | 0 (größtes: `ted.py` 364) |
| Funktionen > 60 Zeilen (Code-Gate) | 1 | 0 |
| `Any` (Textvorkommen / Code-Gate `any_usages`) | 71 / 66 | 42 / 34 |
| mypy --strict | sauber | sauber |

Keine Umbenennungen öffentlicher Namen. Private Hilfen (`_result`,
`_category`, `_tier`, `_missing`, `_first_present`) heißen in den neuen
Modulen `result`, `category_of`, `find_tier`, `is_missing`, `first_present`.

Befund (nicht korrigiert): `inspect_notice` durchläuft die Datumsfelder als
`frozenset`; bei mehreren unlesbaren Datumsangaben hängt die Reihenfolge der
`unparsed_date`-Meldungen vom Hash-Seed des Prozesses ab (`PYTHONHASHSEED`).
Inhalt der Meldungen ist stabil.

## 0.2.0 – 2026-09-23

- EU-Vergabeschwellen je Geltungszeitraum 2014–2027 mit amtlicher Fundstelle
  (Profil `procurement.hvtg 2026.09.3`, `eu_period`, `ThresholdUnavailable`,
  `authority_type`); Profil 2026.09.2 bleibt ladbar.
- Abweichungsschritt und Gesamtstatus der Prechecks ausgelagert.

## 0.1.0 – 2026-09-22

Erstausgabe: Datensatzvertrag `auditcore_procurement.notice/1`,
verhaltensgleiche TED-Normalisierung und Dateiimport, getrennte Varianten der
Unternehmenssuche, versioniertes Precheck-Profil aus dem Regelwerk der
Anwendung (`legacy`/`strict`), TED- und HAD-Adapter auf `auditcore_harvest`
mit Quellenkatalog. Characterization der Quellanwendungen
(`tests/fixtures/procurement_legacy_observed.json`).
