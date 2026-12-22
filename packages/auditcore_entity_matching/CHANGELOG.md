# Changelog auditcore_entity_matching

## 0.2.6 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung; neue Version, weil sich Paketinhalte geändert haben.

- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).
- Exakte Bindungen angehoben: `auditcore_common==0.2.2`.

## 0.2.5 – 2026-10-03

- Unicode-Grenze von I2/I3 präzisiert und feste Regressionen für `ℬ`, `𝔅`
  und `ᴮ` ergänzt: NFKD nach der Kleinschreibung kann Großbuchstaben
  erzeugen (`ℬ → B → b`). Bestehende Profil-Ergebnisse bleiben erhalten.
- Neue Profilversion `flowworkshop.state_aid` 2026.09.3 mit dem Verfahren
  `casefold_then_translate`: Kleinschreibung und NFC vor der Zeichentabelle,
  dadurch idempotent (`SOCIÉTÉ → societe`, vorher `société`). 2026.09.1 und
  2026.09.2 bleiben bitgenau unverändert; die Empfehlung
  `entity_normalization` bleibt auf 2026.09.2.
- `MatchResult.unrounded_score`: ungerundeter Trefferwert, an dem
  `best_match` die Schwelle prüft; `score` bleibt auf eine Nachkommastelle
  gerundet (Quellverhalten).
- Spezifikation: beide Befunde als behoben dokumentiert, I2/I10 geschärft.

Keine Verhaltensänderung. Fachliche Spezifikation `docs/spezifikation.md` (Zweck, Verträge, Invarianten, Fehlerfälle, Abgrenzung, bewusste Abweichungen vom Altverhalten mit benannten Legacy-Varianten); Status im Paketkatalog „spezifiziert“. 11 Invarianten (I1–I11) als Hypothesis-Eigenschaftstests in `tests/test_spezifikation.py`. Befunde (dokumentiert, Code unverändert): `translate_then_casefold` ist nicht idempotent (`É → é → e`), `best_match` rundet den Wert und kann dadurch bis 0,05 unter einer ungerundeten Schwelle liegen. `hypothesis` im Extra `dev`.

## 0.2.4 – 2026-09-26 – Paketstand für Release v0.4.2

Keine Verhaltensänderung. README mit den Installationsangaben aus Release v0.4.1. Pins: `auditcore_common==0.2.0`.

## 0.2.3 – 2026-09-26 – Paketstand für Release v0.4.1

Keine Verhaltensänderung. Pflichtabhängigkeit `auditcore_common==0.1.1`; README nach der Vorlage.

## 0.2.2 – Hilfsfunktionen aus auditcore_common

Keine fachliche Änderung. Neue Laufzeitabhängigkeit `auditcore_common==0.1.0`
(APT `python3-auditcore-common`).

- `fingerprint` → `auditcore_common.hashing.canonical_sha256`,
  `available_profiles` → `profiles.packaged_profile_ids`,
  `load_profile` → `profiles.load_packaged_profile(require_text=True,
  invalid_name="missing")`, `recommended_profile` →
  `profiles.recommended_profile_id`, `_rapidfuzz` →
  `optional.require_module`. Öffentliche Namen, Meldungen und Fehlerklassen
  bleiben; die Gleichheit ist in `auditcore_common` differenziell belegt und
  hier durch die unveränderten Replay-/Vertragstests.

## 0.2.1 – Refaktorierung ohne Verhaltensänderung

Keine fachliche Änderung: alle 989 bestehenden Tests (Replays gegen die
aufgezeichneten Originalausgaben von flowworkshop, audit_designer, flowinvoice,
audit-portal und riskanalysis, Vertrags-, Entscheidungs- und
Architekturtests) laufen unverändert grün; Profildaten und Fingerprints sind
bytegleich.

- `normalize` je Algorithmus zerlegt (`_nfkd_lower_regex`,
  `_lower_nfkd_ascii`, `_translate_then_casefold`, `_casefold_fold_nfkd`)
  mit gemeinsamen Schritten `_apply_fold_map`, `_strip_combining` und
  `_drop_tokens`; die Auswahl steht als Tabelle, unbekannte Algorithmen
  fallen wie bisher auf die Casefold-Variante.
- `profile_from_dict` je Abschnitt zerlegt (`_normalization`,
  `_classification`, `_resolution`); Prüfreihenfolge und Fehlermeldungen
  unverändert.
- `Any` nur noch an der Grenze zum rohen Profil-JSON (`_RawDocument`) und
  im öffentlichen Feld `Profile.source`; `fingerprint`, `_strings` und
  `_mapping` nehmen `object`, `_rapidfuzz` liefert `ModuleType`.

| Messung | 0.2.0 | 0.2.1 |
|---|---|---|
| Funktionen mit McCabe > 10 | 2 | 0 |
| Funktionen > 60 Zeilen | 2 | 0 |
| Module > 400 Zeilen | 0 | 0 |
| `Any`-Vorkommen (Gate-Zählung) | 7 | 2 |
| mypy --strict | sauber | sauber |

Keine Umbenennungen öffentlicher Namen. `auditcore_risk` pinnt die neue
Version (`auditcore_entity_matching==0.2.2`).
