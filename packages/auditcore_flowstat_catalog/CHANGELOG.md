# Changelog – auditcore_flowstat_catalog

## 0.1.1 – 2026-12-26

- Die Unternehmensrecherche unterscheidet Branchenrecherche, Bestandsfilter
  und Beobachtung anhand des gespeicherten Modus. Ohne Modus bleibt die
  bisherige Zuordnung erhalten.

## 0.1.0 – 2026-12-22 – Gemeinsame Bausteinbeschreibung

- Katalog mit 91 Bausteinen, 7 Familien, 11 Gruppen und 42 Formen samt
  JSON-Schema (`auditcore_flowstat_catalog/1`).
- `load_catalog`, `load_schema`, `find_block` und `block_ids_for_node`
  (Baustein zu Art und Parametern eines gespeicherten Knotens).
- Fehlende Angaben stehen je Baustein unter `open`.
