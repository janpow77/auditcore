# Changelog @auditcore/ui

## 0.9.0 – 2026-12-22 – Release v0.22.0

- `style.css` enthält die Standardbewegungen aus `@auditcore/ui-core` 0.8.0
  (#399): neue globale Klassen wie `.fa-switch`, `.fa-progress-button`,
  `.fa-glide` und `.fa-fold`, dazu Keyframes und Token. Die Komponenten
  selbst sind unverändert; Anwendungen mit gleichnamigen eigenen Klassen
  prüfen ihre Darstellung.
- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).
- Exakte Bindungen angehoben: `@auditcore/common@0.1.2`,
  `@auditcore/ui-core@0.8.0`.

## 0.8.0 – 2026-11-29

- Abhängigkeit `@auditcore/ui-core` auf 0.7.0 angehoben.
- `PdfRedaction` / `<flowaudit-pdf-redaction>`: Eigenschaft oder Attribut `sanitize` legt die Bereinigung fest (`sanitize="false"` aus, jeder andere Attributwert an); das Häkchen ist dann gesperrt und benennt die Festlegung.

## 0.7.0 – 2026-11-26

Der als 0.6.1 vorbereitete Stand ist nicht eigens veröffentlicht worden und geht hier auf.

- Abhängigkeit `@auditcore/ui-core` auf 0.6.0 angehoben.
- PDF schwärzen: `PdfRedaction` und `<flowaudit-pdf-redaction>` nimmt `file`, `filename`, `terms` und `patterns` an; mit `file` entfällt das Dateifeld.
- Datenschutz-Assistent: Der Reiter „Prüfpunkte“ zeigt CHK-01 bis CHK-30 als aufklappbaren Baum (Bereich → Prüfpunkt → Angaben und Status) mit Fortschritt je Bereich statt als flache Tabelle; Bearbeitung und Frist sind dort eintragbar. Der Serververtrag bleibt unverändert. (`AssistantChecklist`, `AssistantChecklistNode`, `AssistantChecklistDetail`).

## 0.6.0 – 2026-11-25

- Abhängigkeit `@auditcore/ui-core` auf 0.5.0 angehoben.
- Neu: `PdfRedaction` und `<flowaudit-pdf-redaction>` (Eigenschaften `port`, `locale`, `urls`; Ereignisse `redaction-planned`, `redaction-completed`, `error`).
- `ExtrapolationPanel`: Die Karte der Restfehlerquote zeigt bei „entfällt“ die
  Begründung des Backends (`not_applicable`) und die Hinweise (`notes`), etwa
  dass die Finanzkorrekturen den Risikobetrag übersteigen. Eine neue
  Hochrechnung entfernt sie mit der RER. Der Export enthält die zuletzt
  berechnete RER, sofern das Backend `auditcore_extrapolation` ≥ 0.3.1 meldet;
  gegen ältere Backends enthält der Export weiterhin keine RER (ohne eigene
  Meldung in der Oberfläche).
- `ExtrapolationPanel`: Begründung und Hinweise stammen wörtlich aus dem
  Backend und sind deshalb auch mit `locale: 'en'` deutsch; nur die
  Überschriften sind übersetzt.
- `IdentifierCheck`: Zusammenfassung der Stapelprüfung mit getrennter Zahl der
  nur dem Format nach gültigen Zeilen; solche Zeilen und Einzelergebnisse
  heißen „nur Format gültig“ (Warnfarbe) statt „gültig“ und bleiben bei „Nur
  Auffälligkeiten zeigen“ sichtbar (Texte aus `@auditcore/ui-core`).

## 0.5.1 – 2026-10-17

- Abhängigkeit `@auditcore/ui-core` auf 0.4.1 angehoben.
- Begriff: `ExtrapolationPanel` und `SampleSizePlanner` zeigen „Signifikanzschwelle“ statt „Wesentlichkeitsschwelle“ bzw. „Wesentlichkeit“ (Texte aus `@auditcore/ui-core`, DelVO (EU) 2023/67, Anhang I Nr. 1). Eigenschaften und Ereignisse bleiben unverändert.

## 0.4.0 – 2026-09-29

Konten-/Mandantenoberfläche einschließlich Bild-Upload, Webcam und Corporate Design.
Noch nicht veröffentlicht.


## 0.5.0 – 2026-10-11

- Neu: `FaDatenschutzAssistent` / `<flowaudit-datenschutz-assistent>` (Eigenschaften `port`, `activityId`, `locale`; Ereignisse `change`, `error`): führt auf Wunsch Schritt für Schritt durch die Fragen W01 bis W12, sonst freie Bearbeitung; Prüfpunkte, getrennte Status und Sperren. Composable `useAssistant`. Demo unter `#/datenschutz` (Ansicht „Assistent“).
- Neu `RunnerConsole` / `<flowaudit-runner-console>` (Attribut `api`) mit Bereichen Status, Einstellungen, Werkzeuge, Prioritäten; eigenständiges Bündel für `auditcore_runner` per `npm run build:runner` (`runner-bundle/`).
- Neu `AttributeSampling` / `<flowaudit-attribute-sampling>` (Leitfaden 7.9, Vertrag `POST /attributes`).
- `ExtrapolationPanel`: Teilschichten und dritte Stufe im Teilstichproben-Editor, Spalte „Programm (optional)“ bei mehreren Zeiträumen.
- Neu: Bestandsprüfung – `BatchChecks` / `<flowaudit-batch-checks>` (Vue, Web Component); Vertrag `documents_batch_checks/1` (`docs/ui/batch-checks-rest.md`).
- `ExtrapolationPanel`: Aufbau der Stichprobe (Zeiträume, Gruppen), Spalte Zeitraum/Programm, Teilstichprobe je Einheit (`ExtrapolationSubsample`), Systembewertung und Ergänzungen im Ergebnis (`ExtrapolationDetails`: Zeiträume, Programme, Teilstichproben, Neuberechnung des Konfidenzniveaus).
- Neu `SampleSizePlanner` / `<flowaudit-sample-size-planner>`: Stichprobenumfang nach KOM-Leitfaden planen (Vertrag `auditcore_sampling.guidance/1`).
- Benford (`<flowaudit-benford>`, `FlowauditBenford`): neue Eigenschaften `metrics`
  (zusätzliche Kennzahlen des REST-Vertrags: Chi²-Test mit kritischen Werten,
  auffällige Ziffern mit z je Ziffer), `autoAnalyse` (nach dem Laden und bei neuen
  Werten analysieren) und `hideInputs` (Einbettung in Berichte). Vorgegebene
  Kennzahlen sind im Formular abwählbar. Ohne `metrics` unverändert; ältere Server
  ohne Kennzahlen werden unterstützt (Abschnitt entfällt).

## 0.3.0 – 2026-09-26 – Release v0.4.2

- **Breaking:** Paketname `@auditcore/ui` statt `@flowaudit/ui` (npm-Scope einheitlich mit den Python-Paketen `auditcore_*`). Imports, `package.json`-Einträge und Tarball-Namen (`auditcore-ui-<version>.tgz`) anpassen; siehe `docs/ui/umbenennung-auditcore.md`. Web-Component-Tags und CSS-Präfixe unverändert.

Erste Veröffentlichung als Release-Datei. Build mit Vite 8 (#169); Abhängigkeiten `@auditcore/common` 0.1.1, `@auditcore/kanban-core` 0.2.1, `@auditcore/ui-core` 0.2.0.

- **Hochrechnung und Fehlerquoten:** `ExtrapolationPanel`
  (`<flowaudit-extrapolation>`) für `auditcore_extrapolation.web`: Methode,
  Konfidenzniveau und Faktorprofil wählen, Schichten und geprüfte Einheiten mit
  zufälligen, systemischen und anomalen Fehlern erfassen, Gesamtfehlerquote
  (TER) mit Präzision, Fehlerobergrenze, Ergebnis nach KOM-Leitfaden,
  Erläuterung und Herleitung, CSV/JSON-Export; getrennt davon die
  Restfehlerquote (RER) nach der Vorlage CPRE_23-0013-01 Annex 3. Logik im
  Kern (`createExtrapolationController`), Paritätsfälle für React, Demo-Seite
  „Hochrechnung (TER/RER)“ und Browserprüfung `extrapolation.api-e2e.ts`.
- **Dokumentvergleiche:** `FaComparisons` (`<flowaudit-comparisons>`) mit
  `ComparisonForm` und `ComparisonList` verwaltet Vergleiche über
  `auditcore_documents.web`: Hochladen zweier Fassungen (DOCX, DOCM, PDF) mit
  Vergleichsart, Dokumentart, Schwelle, Einbeziehen, Ausgabeabschnitten und
  Profil, Prüfung vor dem Hochladen, Suche, Öffnen mit eingebetteter Synopse,
  Löschen mit Bestätigung und Import fertiger Ergebnisse (JSON). Logik im
  Kern (`createComparisonsController`), Paritätsfälle für die React-Fassung.
- **Datenbankansicht als Kanban:** `FaDbKanban` (`<flowaudit-db-kanban>`)
  gruppiert Datensätze einer Tabelle nach einer Auswahl-Eigenschaft
  (useDbKanban aus audit_designer, Parität mit `group_by_value`): Spalte
  „Ohne Wert“, Ziehen und Ablegen oder Strg+Pfeil setzt den Zellwert (bei
  Fehlern zurückgenommen), Eintrag je Spalte anlegen, Suche,
  `v-model:group-by`, Nur-Lese-Modus. Datenquelle als `RecordPort` aus
  `@auditcore/kanban-core` oder als Tabelle (`table` + `table-change`).
  Logik im Kern (`createDbKanbanController`), Paritätsfälle für React.
- **Kern ausgelagert:** Texte, Datentypen der REST-Verträge, View-Modelle,
  Zustandsautomaten (Synopse, VVT, DSFA), Ports, Exporte, Symbole und die
  Stile von Basis, Tabelle, Synopse, Datenschutz und Geo-Karte liegen jetzt in
  `@auditcore/ui-core` (neue Laufzeitabhängigkeit). Die Vue-Komponenten
  binden die Controller über `useStore` an; dieselbe Logik nutzt die native
  React-Fassung `@auditcore/ui-react` 1.0.0. Öffentliche Namen der
  Kernfunktionen werden unverändert weitergereicht; `ui.css` enthält die
  Kernstile weiterhin.
- **Risiko-Merkmale, Screening, Stichprobe, Benford, Datei-Import:** Kern
  (Verträge, Ports, View-Logik, Zustandsautomaten, Stile) ebenfalls in
  `@auditcore/ui-core`; `RiskFlags`, `ScreeningReview`, `SamplingPanel`,
  `BenfordPanel` und `TableImport` sind in Props, Ereignissen und Markup
  unverändert und haben jetzt native Gegenstücke in `@auditcore/ui-react`.
  Die Stildatei `screening.css` liegt jetzt in `@auditcore/ui-core/styles`.
- **Breaking (Composables, Risiko bis Datei-Import):** `useSampling`,
  `useBenford` und `useTableImport` liefern `{ controller, state, … }` statt
  einzelner Refs; `useScreeningReview` hat statt beschreibbarer `filter`/
  `selectedHitId` die Aktionen `setFilter` und `select`; `useRiskFlags`
  liefert `filter` als beschreibbares `computed` und `selectedIndex` nur
  lesbar (Auswahl über `select`), zusätzlich `controller`.
- **Breaking (Composables):** `useSynopsis`, `useSynopsisNavigation`,
  `useSynopsisExport`, `useVvt` und `useDsfa` liefern jetzt Controller und
  Zustand des Kerns (`controller`, `state`, `view`/`selection`/`derived`)
  statt einzelner Refs; `useVvt`/`useDsfa` erwarten zusätzlich die
  Übersetzungsfunktion. Die Komponenten selbst (Props, Ereignisse, Markup)
  sind unverändert. `useGeoAreas` und `useGeoReference` entfallen; `useGeoMap`
  behält seine Felder (schreibbare berechnete Referenzen auf den Kern-Controller
  `createGeoController`). `focusableWithin`/`wrapTarget` kommen aus dem Kern.
- Synopse: Die unsichtbaren Vorlesetexte „gestrichen:“/„eingefügt:“ und
  „Ende“ sind jetzt durch Leerzeichen vom markierten Text getrennt (vorher
  hat der Vorlagencompiler das Leerzeichen entfernt).
- Kanban: Zustand, Aktionen, Verschieben (Tastatur und Zeiger),
  Boardliste, Spalteneditor und Personensuche kommen aus
  `@auditcore/kanban-core` 0.2.0; Texte und `kanban.css` aus
  `@auditcore/ui-core`. Die Composables (`useKanbanBoard`,
  `useKanbanActions`, `useKanbanFilter`, `useMoveController`, …) behalten
  ihre Rückgabe (Refs), `usePointerDrag().drag` ist jetzt eine Ref. Props,
  Ereignisse und Markup der Komponenten sind unverändert; Paritätsfälle in
  `kanban-core/test/parity` (Vue ↔ React).
- Gemeinsame Paritätsfälle (`ui-core/test/parity`) prüfen Synopse, Tabelle,
  VVT und DSFA gegen dieselben Erwartungen wie die React-Fassung.
- VVT und DSFA: `FaVvt` (`<flowaudit-vvt>`) und `FaDsfa` (`<flowaudit-dsfa>`)
  mit REST-Port `createDataProtectionRestPort` auf `auditcore_dataprotection.web`
  (Vertrag `dataprotection_ui/1`, `docs/ui/dataprotection-rest.md`).
  Pflichtangaben nach Art. 30 DSGVO, Vollständigkeitsprüfung der Bibliothek
  beim Tippen, Entwurf/Vier-Augen-Freigabe/Versionen, Druckansicht, Markdown
  und CSV mit Formelschutz (`csvDocument` aus `@auditcore/common`);
  Schwellwertanalyse, Risikoszenarien mit Vorschau der Bibliothek,
  Entscheidung, DSB-Einholung, Freigabe, Bericht. View-Logik ohne Vue
  (`registerView`, `dsfaView`, `exporters`). Parität:
  `docs/ui/dataprotection-paritaet.md`.

## 0.2.0 – 2026-09-25

- Framework-freie Module nach `@flowaudit/common` 0.1.0 verschoben und unter
  denselben Namen weitergereicht (keine Breaking Changes): `formatDate`,
  `formatNumber`, `formatPercent`, `localeTag`, `requestJson`,
  `requestFile`, `RestError`, `saveFile`, `compareValues`, `sortRows`,
  `nextSort`, `ariaSort`, `parseTable`, `parseNumber`, `detectDecimal` u. a.
  Neue Laufzeitabhängigkeit `@flowaudit/common`.
- Mitgenommene Verbesserungen aus `@flowaudit/common`: `RestError` zeigt
  FastAPI-`detail` (auch 422-Listen) statt „HTTP 422“, wenn die Antwort keine
  auditcore-Hülle hat; `requestFile` liest `filename*=UTF-8''…`; `saveFile`
  gibt die Objekt-URL erst nach 1 s frei; `nextSort` kennt `cycle: 'bi'`.
- Neue Composables auf Basis von `@flowaudit/common`: `useToast`
  (`sharedToastQueue`), `useMediaQuery`, `useClickOutside`, `useSort`,
  `useDebouncedFn`, `useDebouncedRef`, `useThrottledFn`, `useAuthToken`.

## 0.1.0 – 2026-09-25

Erste Fassung.

- Gerüst (PR #80): Vue-3-Bibliothek mit Web-Component-Einstieg
  `@flowaudit/ui/elements` (Namen `flowaudit-<name>`, Light DOM),
  Designtoken `--fa-*` mit Hell-/Dunkelmodus, i18n (Deutsch vollständig,
  Englisch vorbereitet, Formatierer), Basiskomponenten `FaButton`, `FaIcon`,
  `FaDialog`, `FaTable` (`<flowaudit-table>`), `FaBadge`, `FaTextField`,
  REST-Hilfen `requestJson`, `requestFile`, `createRunner`, `saveFile`,
  Demo-App mit Playwright-Prüfung.
- Kanban (PR #84): `KanbanBoard`, `KanbanBoardList`, Karten, Spalten,
  Detailansicht, Einstellungen, Teilen; Web Components
  `<flowaudit-kanban-board>` und `<flowaudit-kanban-boards>`; Ziehen per
  Pointer Events, Tastaturbedienung mit Ansagen, optimistische Änderungen mit
  Rücknahme.
- Geo-Karte: `FaGeoMap` (`<flowaudit-geo-map>`) mit REST-Port
  `createGeoRestPort` auf `auditcore_geo.web` (docs/ui/geo-rest.md):
  Punkte und Flächen auf Leaflet 1.9 (BSD-2-Clause, dynamisch geladen),
  Kachelquelle nur über `tiles` samt Namensnennung (kein fester
  Kachelserver), Bezugspunkt per Klick, Koordinateneingabe oder Punktliste,
  UTM-Anzeige, Umkreissuche mit ausdrücklichem Erdmodell und
  Entfernungsliste, Punkt in Fläche mit Randregel (D2), Randtoleranz und
  Randfall-Anzeige, Douglas-Peucker mit Toleranzregler (Meter/Grad),
  GeoPackage per Datei-Upload oder Serverquelle, Adresssuche nur mit
  `geocoding: true` und aktivem Server-Geocoder.
