# Changelog @auditcore/common

## Unveröffentlicht

Vor dem nächsten Release als 0.1.2 veröffentlichen (siehe Root-`CHANGELOG.md`,
„Unreleased“). Ausgaben aller Formatierer unverändert.

- `parseTable` liest große Dateien: Die Spaltenbreite wird in einer Schleife
  bestimmt statt mit `Math.max(0, ...zeilen)`. Bisher brach das Einlesen ab
  etwa 130 000 Zeilen mit `RangeError` ab (Safari schon ab 65 536 Zeilen).
  200 000 Zeilen dauern jetzt rund 180 ms.
- `parseTable(text, hasHeader, columnLabel, { maxRows })`: zerlegt höchstens
  `maxRows` Datenzeilen in Zellen; die übrigen werden nur gezählt. Gespart wird
  nur das Zerlegen in Zellen, der Text wird weiterhin vollständig in Zeilen
  geteilt. `0` zählt nur; fehlend, `NaN` oder negativ heißt „alle Zeilen“.
  Das Ergebnis meldet `totalRows` (Datenzeilen der Datei) und `truncated`. Die
  Spaltenbreite ergibt sich aus Kopfzeile und übernommenen Zeilen, ohne
  Kopfzeile mindestens aus der ersten Datenzeile; breitere Zeilen jenseits von
  `maxRows` gehen nicht ein. Beide Felder sind in `ParsedTable` optional,
  vorhandene Objekte bleiben gültig. Neuer Typ `ParseTableOptions`.
- Formatierer halten `Intl.NumberFormat`, `Intl.DateTimeFormat` (nur mit
  fester Zeitzone) und `Intl.RelativeTimeFormat` je Sprache und Optionen
  vor, statt sie bei jedem Aufruf neu anzulegen (`format/cache`, intern,
  höchstens 256 Einträge je Art). Gespeichert werden nur schlichte
  Optionsobjekte (ohne Prototyp-Werte, Getter oder nicht aufzählbare
  Eigenschaften); `NaN`/`Infinity` fallen im Schlüssel nicht mit `null`
  zusammen. Gemessen unter Node 20: `formatNumber`
  21,2 → 1,9 µs, `formatEur` 27,8 → 4,6 µs, `formatPercent` 21,7 → 1,6 µs,
  `formatDate` 58,0 → 3,2 µs je Aufruf. `intlFormatDate` ohne Zeitzone bleibt
  ungespeichert, weil es der Rechnerzeit folgt.

## 0.1.1 – 2026-09-26 – Release v0.4.2

- **Breaking:** Paketname `@auditcore/common` statt `@flowaudit/common` (npm-Scope einheitlich mit den Python-Paketen `auditcore_*`). Imports, `package.json`-Einträge und Tarball-Namen (`auditcore-common-<version>.tgz`) anpassen; siehe `docs/ui/umbenennung-auditcore.md`. Web-Component-Tags und CSS-Präfixe unverändert.

Keine Verhaltensänderung. Build mit Vite 8 und vite-plugin-dts 5 (#169); README: Installation als Tarball aus dem GitHub-Release (#157). Der Stand 0.1.0 wurde vor dem Release als Tarball in Anwendungen eingebunden; 0.1.1 ist der erste als Release-Datei veröffentlichte Stand.

## 0.1.0 – 2026-09-25

Erste Fassung.

- Anzeigeformatierer `formatDate`, `formatDateTime`, `formatTime`,
  `toIsoDate`, `formatNumber`, `formatInt`, `formatPercent`, `formatEur`,
  `formatEurCompact`, `formatBytes`, `formatDuration`, `formatUptime`,
  `formatRelativeTime` mit den Festlegungen aus
  `contracts/common-cases/decisions.json` (Ersatzwert „—“, Europe/Berlin,
  reine Datumswerte ohne Verschiebung, Beträge half-up, Basis 1024).
- Strikte Zahleneingabe `parseDecimal`, `parseDecimalString`,
  `parseDecimalResult` (Modi `strict-de`, `strict-en`, `auto`; Gründe
  `empty`, `ambiguous`, `invalid`, `negative`).
- `errorMessage`/`httpStatus` (Axios, FastAPI-`detail` inkl. 422-Liste,
  auditcore-Hülle), `TokenStore`, `escapeHtml`/`truncate`/`initials`/
  `slugify`, CSV (`toCsv`, `escapeCsvCell`, `recordsToCsv`, `parseCsv`,
  `csvBlob`), `debounce`/`throttle`/`keyedDebounce`/`poll`, Prüfziffern
  (`mod97`, `isValidIban`, `isValidLei`, `isValidLeitwegId`), `newId`,
  Toast-Warteschlange; Unterpfad `@flowaudit/common/browser` mit
  `saveFile`, `downloadBlob`, `copyText`, `safeStorage`,
  `subscribeMediaQuery`, `onClickOutside`.
- Aus `@flowaudit/ui` 0.1.0 verschoben (dort weiter exportiert): Intl-
  Formatierer (`intlFormatDate`, `intlFormatNumber`, `intlFormatPercent`,
  `localeTag`), REST-Client (`requestJson`, `requestFile`, `RestError`),
  Tabellensortierung, Tabellen-Einlesen (`parseTable`, `parseNumber` …),
  `saveFile`. Abwärtskompatible Erweiterungen: `nextSort` mit Option
  `cycle: 'bi'`; `RestError` übernimmt FastAPI-`detail`, wenn die Antwort
  keine auditcore-Hülle hat (bisher „HTTP 422“); `requestFile` liest
  `filename*=UTF-8''…` (`contentDispositionFilename`); `saveFile` gibt die
  Objekt-URL erst nach 1 s frei (bisher sofort, zu früh für manche Browser).
- Besteht alle TypeScript-Fälle der Vertragsdateien
  `contracts/common-cases/*.json` (Test liest die Dateien direkt, Lauf in
  `America/New_York`).
