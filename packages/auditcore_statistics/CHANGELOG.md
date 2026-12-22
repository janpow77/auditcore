# Changelog auditcore_statistics

## 0.5.1 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung außer der Versionskennung (die Benford-Versionskennung
`_VERSION`); neue Version, weil sich Paketinhalte geändert haben.

- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).
- Exakte Bindungen angehoben: `auditcore_common==0.2.2`.

## 0.5.0 – 2026-11-23 – Runde Beträge im Test der ersten zwei Ziffern

Fehlerbehebung mit geänderter Voreinstellung.

- Korrektur: Die Ziffernbildung verwarf nachgestellte Nullen
  (`Decimal.normalize()`), 500, 1 000 und 10,00 galten als einstellig und
  fielen mit `short_values="exclude"` aus dem Test. Jetzt zählen 500 zu 50,
  1 000 und 10,00 zu 10. Als „kurz“ gelten nur einstellig geschriebene Werte
  wie 5 oder 0,3 (ST-C08). Methode heißt deshalb `auditcore_statistics.benford/2`.
- Voreinstellung: `short_values` ist für `digits=2` nicht mehr Pflicht,
  Standard `"pad"` (Signifikand 5 → 5,0 → Gruppe 50). `"exclude"` nur
  ausdrücklich; das Ergebnis nennt dann Anzahl und Anteil (`short_share`) und
  warnt über 5 % (`warnings`, Konstante `SHORT_SHARE_WARNING`).
- Neu: Parameter `lower_bound` (Betrag, > 0); Ausschlüsse in
  `below_lower_bound`. `BenfordResult` erhält `lower_bound`,
  `below_lower_bound`, `warnings` und die Eigenschaft `short_share`;
  `to_dict` zusätzlich `lower_bound`, `excluded.below_lower_bound`,
  `short_share`, `warnings`.
- REST `/analyze`: `short_values` optional (Standard `pad`), neues optionales
  Feld `lower_bound` (Zahl > 0 oder `null`). Fehlt es, gilt keine Grenze; der
  Dienst lässt ohne Anforderung keinen Wert weg, Anfragen ohne das Feld
  rechnen wie bisher. Katalog mit `defaults`.
- Vertragsänderung `/analyze`: Fehlt `short_values` bei `first_two`/`second`,
  gilt jetzt `pad` (vorher Pflichtfeld); `excluded` hat zusätzlich
  `below_lower_bound`, `distribution` die Felder `lower_bound`, `short_share`
  und `warnings`; `method` lautet `auditcore_statistics.benford/2`.
- Ziffern werden exakt gelesen, ohne Rundung auf die Decimal-Kontextgenauigkeit
  von 28 Stellen: 10**29 − 1 gehört zur Gruppe 99 (vorher 10).
- Legacy-Adapter `legacy_run_benford` in `_legacy_flowstat.py` verschoben,
  öffentlicher Import unverändert; `LegacyDtype` und `numpy_round` bleiben aus
  `auditcore_statistics.benford` importierbar.
- Zielwerttests `tests/test_zielwerte_benford.py` (Fälle B3, B7).

## 0.4.0 – 2026-11-04 – Konzentrationsmaße

Abwärtskompatible Erweiterung.

- Neues Modul `concentration`: `gini` (exakte diskrete Formel, identisch mit
  der Trapezregel auf den Lorenzpunkten), `lorenz_curve` (`LorenzCurve` mit
  n + 1 Punkten), `herfindahl_hirschman`, `concentration_ratio` (CR_k).
- Negative oder nicht endliche Werte ergeben `StatisticsInputError`; leere
  Grundgesamtheit oder Summe null ergibt `None` statt eines Gini von 0.
  Abweichung gegenüber FlowStat `chart_service.lorenz_curve` (verwarf
  negative Werte still und meldete 0,0): siehe `docs/behavior-changes.md`.

## 0.3.5 – 2026-10-03

Status „spezifiziert“: fachliche Spezifikation `docs/spezifikation.md` (Zweck,
Verträge, Invarianten, Fehlerfälle, Abgrenzung, bewusste Abweichungen vom
Altverhalten), 9 Invarianten als Hypothesis-Eigenschaftstests
(`tests/test_spezifikation.py`, `hypothesis` im Extra `dev`),
`specification`-Block in `provenance.json`. Legacy-Varianten benannt:
`legacy_run_benford`, `legacy_flowinvoice_benford`. Keine Befunde. Keine Verhaltensänderung.

Keine Versionsanhebung (Release-Ablauf). Abwärtskompatible Erweiterung.

- Neues Modul `significance`: `chi_square_test` (χ², Freiheitsgrade, p-Wert,
  kritische Werte bei 0,10/0,05/0,01 und gewähltem α per Bisektion auf
  `chi2_survival`; Entscheidung nur mit Niveau), `digit_z_test` (z je Ziffer,
  Stetigkeitskorrektur ausdrücklich, Markierung nur mit `z_critical`),
  `chi2_critical_value`. `conformity.digit_counts` öffentlich.
- REST `POST /analyze`: optionales Feld `metrics` (`chi_square`, `digit_z`);
  ohne `metrics` unveränderte Antwort. `GET /profiles` nennt `metrics` und
  `standard_levels`.
- Parität mit flowinvoice (63 synthetische Fälle, beide Fassungen ausgeführt,
  `tools/capture_flowinvoice_significance.py`): χ², p, Freiheitsgrade,
  kritischer Wert 15,507 und Entscheidung gleich flowinvoice@06c06a8;
  auffällige Ziffern (z > 2,576 ohne Korrektur) gleich flowinvoice@fb2d185.

## 0.3.4 – 2026-09-26 – Paketstand für Release v0.4.2 – REST-Schicht aus auditcore_common

Keine Verhaltensänderung: alle 184 bestehenden Tests laufen unverändert grün;
die gemeinsamen Funktionen sind in `auditcore_common` gegen die wörtlichen
Kopien differenziell und mit Hypothesis geprüft.

- `web.ContractError` ist eine Unterklasse von
  `auditcore_common.rest.ContractError` (gleiche Attribute, Meldungen und
  `to_dict`); `Reply`, JSON-Antwort, Dekodierung (weiter mit
  `parse_float=Decimal`), Fehlerabbildung, `_field` (über `rest.choice`) und
  die Listenprüfung von `values` kommen aus `auditcore_common.rest`. Der
  FastAPI-Router nutzt die Antwortumwandlung des Starlette-Moduls.

Pins: `auditcore_common==0.2.0`.

## 0.3.3 – 2026-09-26 – Paketstand für Release v0.4.1

Keine Verhaltensänderung. Pflichtabhängigkeit `auditcore_common==0.1.1`; README nach der Vorlage.

## 0.3.2 – Hilfsfunktionen aus auditcore_common

Keine fachliche Änderung außer der Bibliothekskennung in den Ergebnissen
(„auditcore_statistics 0.3.2“). Neue Laufzeitabhängigkeit
`auditcore_common==0.1.0` (APT `python3-auditcore-common`).

- `numeric.numpy_pairwise_sum` und `numeric.numpy_round` sind dieselben
  Objekte wie in `auditcore_common.numeric` (dort bitgleich gegen die
  bisherigen Kopien und gegen NumPy geprüft); die Namen in
  `auditcore_statistics.numeric` bleiben.

## 0.3.1 – Refaktorierung ohne Verhaltensänderung

Keine fachliche Änderung: alle 184 bestehenden Tests (Replays gegen die
aufgezeichneten Ausgaben von flowstat `run_benford` und flowinvoice
`BenfordsLawAnalyzer.analyze`, Konformität, REST-Vertrag, Reproduzierbarkeit,
Architektur) laufen unverändert grün. Ein zusätzlicher Differenzlauf gegen
0.3.0 (56 695 Aufrufe mit Zufallsdaten inkl. `None`, NaN, Null, Negativwerten,
`Decimal`, Text und allen Fehlerpfaden) ergab bitgleiche Ergebnisse und
identische Fehlermeldungen.

- `benford_test`: Klassifizierung der Werte (`_classify` mit `_Tally`) und
  χ²-Summe (`_chi2_statistic`) als eigene Schritte.
- `legacy_run_benford`: positive Werte, Ziffernbildung, Tabellenzeile und
  SciPy-Summenprüfung als eigene Schritte; Reihenfolge der Fehler und der
  Rundungspfade (NumPy- bzw. Python-`round`) unverändert.
- `legacy_flowinvoice_benford`: kleine Stichprobe, χ²/z-Test und
  Interpretationstext als eigene Schritte.
- Typen: `legacy_run_benford(digit=…)` von `Any` auf `object`,
  `recommended_flowinvoice_benford` liefert annotiert `BenfordResult` statt
  `Any`; interne Zeilen als `dict[str, object]`.
- `conformity` und `web` (seit 0.3.0) erfüllen die Maßstäbe bereits und sind
  unverändert.

Einzige sichtbare Änderung ist die Versionskennung `library` in
`BenfordResult.to_dict()` („auditcore_statistics 0.3.1“); sie folgt vertraglich
`__version__` (siehe `tests/test_reproducibility.py`).

Messung mit `auditcore-codegate check --package auditcore_statistics`:

| Messung | 0.3.0 | 0.3.1 |
|---|---|---|
| Funktionen mit McCabe > 10 | 1 | 0 |
| Funktionen > 60 Zeilen | 3 | 0 |
| Module > 400 Zeilen | 0 | 0 |
| `Any`-Verwendungen | 10 | 6 |
| mypy --strict | sauber | sauber |

Keine Umbenennungen öffentlicher Namen. Die verbleibenden `Any` stehen an
öffentlichen Rückgabe-Dictionaries (`to_dict`, Legacy-Ergebnisse),
`RECOMMENDED_PARAMETERS` und dem Parameter von
`recommended_flowinvoice_benford`; eine Verengung dort würde typisierte
Consumer brechen.

## 0.3.0 – Konformitätskennzahlen und REST-Vertrag (Extra `web`)

`benford_test`, die Legacy-Adapter und ihre Ergebnisse bleiben unverändert.

- Neues Modul `auditcore_statistics.conformity`: MAD mit Bewertungsbändern,
  z-Wert je Ziffer (mit Stetigkeitskorrektur) und Zweitziffertest, abgeleitet
  aus einem `BenfordResult`. Stufen und kritische Werte nur aus dem
  ausdrücklich benannten Profil `nigrini.2012`; eine Stufe ist keine
  Feststellung.
- Neues Unterpaket `auditcore_statistics.web`: REST-Vertrag (`catalogue`,
  `analyse`; JSON-Zahlen exakt als `Decimal`), Starlette-Routen und optionaler
  FastAPI-Router. Vertrag: `docs/ui/benford-rest.md`.
- Extra `web` (`starlette>=0.26`, Debian `python3-starlette`).
