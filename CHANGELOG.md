# Changelog

## Unreleased

- `auditcore_compute` 0.1.1 berechnet Personalkosten je Zeile, Kennung und Tabelle.
  `auditcore_risk` 0.4.5 bindet denselben Rechenkern. Die Risikoregeln bleiben unverändert.
- `auditcore_flowstat_catalog` und `@auditcore/flowstat-catalog` 0.1.1
  unterscheiden drei Varianten der Unternehmensrecherche anhand des
  gespeicherten Modus. Die Zuordnung für gespeicherte Portalstände bleibt erhalten.

- `@auditcore/bookmarks` 0.1.0 (neu): Merken mit Stand und Notiz für Seiten
  ohne Bauwerkzeug (eine JS- und eine CSS-Datei) und für React. Austauschbarer
  Speicher mit Fassungsprüfung, geprüfter Import mit Vorschau, Übernahme älterer
  Merklisten. Kein Serverdienst.
- `auditcore_flowstat_catalog` 0.1.0 und `@auditcore/flowstat-catalog` 0.1.0
  (neu): gemeinsame Beschreibung der 91 FlowStat-Bausteine aus einer Datei, mit
  Zuordnung der gespeicherten Arten. Fehlende Angaben sind als offen geführt.

## v0.23.1 – 2026-12-25

Versionen: `auditcore_company_branch_research` 0.3.1 (Patch); alle übrigen Pakete
bleiben auf dem Stand von v0.23.0. Gebaut aus dem Quellstand von v0.23.0 (Commit
`d9070fce`) und diesem einen Paket; der Tag liegt außerhalb von `main`, der Branch
`release/v0.23.1-quellstand` hält ihn erreichbar. Wheels, Debian-Pakete und
npm-Tarballs der übrigen Pakete sind bytegleich zu v0.23.0, die SDists nur
inhaltsgleich (Zeitstempel). Die unter „Unreleased“ geführten Pakete
und `auditcore_runner` 0.1.31 sind nicht enthalten.

- `auditcore_company_branch_research` 0.3.1: Kommt eine Trefferart in mehreren
  Stärken vor, zählt immer die höchste. Bisher konnten Punkte und Reihenfolge der
  Kandidaten bei gleichen Daten von Lauf zu Lauf abweichen. Belege abgelöster
  Entscheidungen und Meldungen zu Vertragsverstößen haben eine feste Reihenfolge.

## v0.23.0 – 2026-12-25

Versionen: `auditcore_company_branch_research` 0.3.0 (Minor wegen des neuen
Unterpakets `database`, #443); alle übrigen Pakete bleiben auf dem Stand von
v0.22.0. Gebaut aus dem Quellstand von v0.22.0 (Commit `50f793d3`) und diesem
einen Paket; der Tag liegt außerhalb von `main`, der Branch
`release/v0.23.0-quellstand` hält ihn erreichbar. Wheels, Debian-Pakete und
npm-Tarballs der übrigen Pakete sind bytegleich zu v0.22.0, die SDists nur
inhaltsgleich (Zeitstempel). Die unter „Unreleased“ geführten Pakete
und `auditcore_runner` 0.1.31 sind nicht enthalten.

- `auditcore_company_branch_research` 0.3.0: Unterpaket `database` trennt Suche und
  Firmendatenbank. Lokale SQLite-Datei beim ersten Gebrauch, HTTP-Anbindung mit
  dokumentiertem Vertrag, sichtbarer Rückfall bei Ausfall, Vorschläge nur nach Vorschau.

## v0.22.0 – 2026-12-22

Erster Release seit v0.20.0, der wieder vollständig aus `main` gebaut wird.
Die README-Installationszeilen (#362) stecken in Wheels und npm-Tarballs;
deshalb erhält jedes Paket mit geänderter README eine neue Version, und mit
ihm jedes Paket, das ein angehobenes Paket exakt bindet. Unverändert bleiben
`auditcore_compute` 0.1.0, `auditcore_officebank` 0.1.0 und
`@auditcore/kanban-core` 0.2.1.

- `@auditcore/common` 0.1.2 (#398): `parseTable` liest große Dateien ohne
  `RangeError` (bisher Abbruch ab etwa 130 000 Zeilen, in Safari ab 65 536);
  neue Option `maxRows` mit `totalRows`/`truncated`; `Intl`-Formatierer werden
  zwischengespeichert (Zahlen, Beträge, Prozent, Datum unter Node 20 rund
  vier- bis elfmal schneller), Ausgaben unverändert. Wegen der exakten
  Bindung folgen `@auditcore/ui-react` 1.6.1,
  `@auditcore/sampling-templates-core` 0.1.17 (zusätzlich schnellere
  Auswertung geschichteter Blätter, Rechenwege unverändert) und
  `@auditcore/sampling-templates-vue` 0.1.20 (Bereiche `ui` jetzt `<0.10.0`,
  `ui-core` `<0.9.0`), über `ui`/`ui-core` außerdem `@auditcore/layout`
  0.1.6, `@auditcore/bpmn-vue` 0.5.6 und `@auditcore/bpmn-react` 0.5.6.
- `@auditcore/ui-core` 0.8.0: Standardbewegungen `styles/motion.css` mit den
  Helfern `animateMove`, `bindGlide`, `holdToConfirm`, `shake`, `spotlight`
  und `motionSpeed` (#399); dazu die Bindung an `@auditcore/common` 0.1.2.
- `@auditcore/ui` 0.9.0: `style.css` bündelt die ui-core-Stile und enthält
  damit die Standardbewegungen (neue globale Klassen wie `.fa-switch`,
  `.fa-progress-button`); Komponenten unverändert.
- `@auditcore/bpmn-editor` 0.1.3 und `@auditcore/bpmn-flowaudit` 0.5.1: nur
  README (#362).
- `auditcore_extrapolation` 0.3.2 (#374): Die Erläuterung der Auswertung
  verwendet die amtlichen Begriffe der DelVO (EU) 2023/67 („extrapolierter
  Fehler“, „Genauigkeit der Stichprobe“, „obere Fehlergrenze“); Feldnamen und
  Zahlen unverändert.
- Neu im Paketindex: `auditcore_company_branch_research` 0.2.0 (#401, #430),
  Branchensuche mit Einrichtungsart je Treffer und Kontrollliste fehlender
  Einrichtungen, Trefferregeln je Registerzeile mit drei Stärken, einer Zeile
  je Einrichtung mit Belegen und Stand, festen Entscheidungen, einem
  Methodenverzeichnis mit Messwerten (Tätigkeit, Belegstärke,
  Innovationssignale, Branchen-, Netzwerk- und Zeitvergleich), Kreiswerten
  mit Vertrauensbereich und Stichproben mit Obergrenze. Ohne
  Laufzeitabhängigkeiten; das Extra `funding` bindet
  `auditcore_funding_sources` 0.1.8 und `auditcore_harvest` 0.1.6.
- `auditcore_runner` 0.1.30 (bisher veröffentlicht 0.1.18; 0.1.19 bis 0.1.29
  sind nicht einzeln erschienen, 0.1.20 bis 0.1.28 kamen mit #428, 0.1.29 und
  0.1.30 mit #433): Platzvergabe zieht lange wartende Jobs vor (#380),
  Einzelabgleich nicht mehr gemeldeter Jobs (#411), Runner-Image mit
  GTK4-/libadwaita-Buildabhängigkeiten (#385), Zugang zum
  FlowAgent-Paketserver, xdist-Begrenzung auf die CPU-Quote, Profilangabe
  `netz.mtu`, robustere Zielwahl bei hängendem Abgleich, Belegt-Erkennung im
  Container statt GitHub-Abfrage, optionales Löschen verwaister
  Registrierungen, reihum verteilte freie Plätze bei überfälligen Aufträgen
  und das gebündelte `runner-elements.js` mit den Stilen aus ui-core 0.8.0
  (#399). Beim Umstieg von 0.1.18 laufende Plätze einmalig von Hand neu
  starten und GPU-Aufträge vorher auslaufen lassen (`docs/webhook.md`, „Neue
  Fassung auf laufende Plätze bringen“); im Status-JSON können `registriert`,
  `belegt`, `unbekannte_runner` und ohne `--schreiben` die Warteschlange
  `null` sein. Einzelheiten im Paket-CHANGELOG.
- Alle übrigen Python-Bibliotheken als Patch-Version ohne Verhaltensänderung:
  README (#362) und angehobene exakte Bindungen, insbesondere
  `auditcore_common==0.2.2`; bei `auditcore_flow_agent`, `auditcore_pdf`,
  `auditcore_reportgates` und `auditcore_tyfindings` nur die Bindungen.
  Ausgegebene Versionskennungen (etwa `library`/`LIBRARY` in Ergebnissen)
  folgen der neuen Version.

## v0.21.0 – 2026-12-10

Versionen: `@auditcore/sampling-templates-core` 0.1.16 und
`@auditcore/sampling-templates-vue` 0.1.19 (amtliche Begriffe, durchgehendes
Beispiel, Plausibilitätsprüfung und Formularführung, #374), `auditcore_runner`
0.1.18 (#365, #366, #367, #372, #373). Die übrigen Pakete bleiben auf dem Stand
von v0.20.0. Ihre README-Installationszeilen (#362) und Tests haben sich seitdem
geändert, ihre Versionen nicht; ihre Release-Dateien sind deshalb aus dem Stand
von v0.20.0 gebaut (Commit `a85ed4b8`, Branch `release/v0.21.0-quellstand`,
darauf liegt der Tag). Wheels, Debian-Pakete und npm-Tarballs dieser Pakete
sind bytegleich zu v0.20.0, die SDists nur inhaltsgleich (Zeitstempel);
Requirements-Dateien, APT-Index und Manifeste sind neu. Die neuen Texte der
Auswertungserläuterung in `auditcore_extrapolation` (#374, im Paket-CHANGELOG
„Unveröffentlicht“) sind nicht enthalten; sie erscheinen mit einer eigenen
Version 0.3.2.

- Stichprobenrechner (`@auditcore/sampling-templates-core` 0.1.16,
  `@auditcore/sampling-templates-vue` 0.1.19, #374): Begriffe nach der DelVO
  (EU) 2023/67 und der VO (EU) 2021/1060 mit Begriffsverzeichnis
  (`docs/begriffe.md`), etwa „Extrapolierter Fehler (angepasst nach Anhang III)“
  statt „Hochgerechneter Fehler“. Ein durchgehendes Beispiel (Blatt 17 mit acht
  Einheiten) läuft bis in den Bericht. Unplausible Eingaben (negative Werte,
  Quoten über 100 %, Stichprobe über der Grundgesamtheit u. a.) lassen die
  abhängigen Zellen offen und werden mit Regel benannt; eine Signifikanzschwelle
  über 2 % wird gegen 2 % gewürdigt. Das Formular führt Schritt für Schritt mit
  einer Hauptschaltfläche, Vorgaben der Vorlage, freiwilligen Angaben und
  Feldfehlern am Feld; ungültige Eingaben blockieren den Schrittwechsel, statt
  still verloren zu gehen. Excel-Interna wie Blattnummern und Zellbezüge
  erscheinen nur noch im Excel-Export. Rechenwege, Excel-Golden- und
  KOM-Sollwerte sind unverändert. Die Rechtefrage ist geklärt, die
  Veröffentlichung auf npm am 09.12.2026 freigegeben; `HELD` in
  `scripts/npm_publish.py` ist leer.
- Runner (`auditcore_runner` 0.1.14 bis 0.1.18): sparsamere
  Warteschlangenabfrage (0.1.14), PostgreSQL mit TimescaleDB, PostGIS und
  pgvector sowie tesseract-ocr im Runner-Image (0.1.15), Erneuerung des
  GitHub-Tokens wartender Runner (0.1.16), Webhook-Zuteilung für den Repo-Pool
  (0.1.17) und ein rootless BuildKit-Dienst für Docker-Builds ohne Docker-Socket
  (0.1.18).

## v0.20.0 – 2026-11-29

Versionen: `@auditcore/ui-core` 0.7.0, `@auditcore/ui` 0.8.0,
`@auditcore/ui-react` 1.6.0 (Eigenschaft `sanitize` in „PDF schwärzen“, #356),
`auditcore_runner` 0.1.13 (das gebündelte `runner-elements.js` enthält die Stile
aus ui-core 0.7.0). Wegen der exakten Bindungen folgen `@auditcore/bpmn-vue`
0.5.5, `@auditcore/bpmn-react` 0.5.5 und `@auditcore/layout` 0.1.5 ohne Änderung
am Paket selbst; `@auditcore/sampling-templates-vue` 0.1.15 erweitert nur die
Bereiche auf `@auditcore/ui` `<0.9.0` und `@auditcore/ui-core` `<0.8.0`. Die
übrigen Pakete bleiben auf dem Stand von v0.19.0.

- PDF schwärzen (`@auditcore/ui-core` 0.7.0, `@auditcore/ui` 0.8.0,
  `@auditcore/ui-react` 1.6.0, #356): Neue Eigenschaft `sanitize`. Damit legt die
  Anwendung die Bereinigung fest; das Häkchen in der Prüfansicht zeigt den Wert,
  ist gesperrt und trägt den Zusatz „(von der Anwendung festgelegt)“. Ohne Angabe
  bleibt es frei wählbar. Neu im Controller: `fixSanitize`; `RedactionData` hat
  dafür das Pflichtfeld `sanitizeFixed`. Am Web Component wird ein Attributwert
  fail-closed gedeutet: Nur `"false"` schaltet die Bereinigung ab. Anlass: KPAnG
  bereinigt die Einsichtskopie serverseitig immer, ein abwählbares Häkchen war
  dort irreführend.
- Regulierung-Pakettest (`scripts/regulierung_package_test.py`, #355): Das
  PGDG-Archiv (`<codename>-pgdg-archive`) ist zweite Paketquelle. PGDG führt je
  Suite nur die neueste PostGIS-Fassung; die gepinnte 3.6.4 liegt nur noch im
  Archiv.

## v0.19.0 – 2026-11-26

Versionen: `@auditcore/ui-core` 0.6.0, `@auditcore/ui` 0.7.0,
`@auditcore/ui-react` 1.5.0 (Prüfpunkt-Baum des Datenschutz-Assistenten #285,
Vorgaben für „PDF schwärzen“ #352), `auditcore_runner` 0.1.12 (JIT-Statusabfrage
mit laufenden PR-Läufen; das gebündelte `runner-elements.js` enthält die Stile
aus ui-core 0.6.0). Wegen der exakten Bindungen folgen `@auditcore/bpmn-vue`
0.5.4, `@auditcore/bpmn-react` 0.5.4 und `@auditcore/layout` 0.1.4 ohne Änderung
am Paket selbst; `@auditcore/sampling-templates-vue` 0.1.14 erweitert nur die
Bereiche auf `@auditcore/ui` `<0.8.0` und `@auditcore/ui-core` `<0.7.0`. Die
übrigen Pakete bleiben auf dem Stand von v0.18.0. Der zunächst als v0.18.1
vorbereitete Stand (#351) ist nicht eigens veröffentlicht worden und geht in
diesem Release auf; die Zwischenversionen ui-core 0.5.1, ui 0.6.1 und
ui-react 1.4.1 gibt es nicht.

- PDF schwärzen (`@auditcore/ui-core` 0.6.0, `@auditcore/ui` 0.7.0,
  `@auditcore/ui-react` 1.5.0): Die Anwendung kann die Datei vorgeben. Mit den Eigenschaften
  `file` und `filename` entfällt das Dateifeld, angezeigt wird „Dokument“ mit dem
  Namen, und „Neu beginnen“ behält die Vorgabe. Ein Wechsel der Datei verwirft Plan
  und Fehlermeldung, auch die einer noch laufenden Anfrage zum alten Dokument.
  `terms` und `patterns` belegen Begriffe und Muster vor; nicht angebotene Muster
  entfallen, alles bleibt änderbar. Ein Plan zu alten Kriterien verfällt mit Hinweis; während
  des Schwärzens und im Ergebnis werden Vorgaben vorgemerkt. Neu im Controller:
  `provideFile` und `presetCriteria`. Anlass: KPAnG
  stellt die Arbeitsfassung der Akteneinsicht auf dem Server zusammen und schlägt
  die Begriffe aus den Beteiligtendaten vor.
- Datenschutz-Assistent (`@auditcore/ui-core` 0.6.0, `@auditcore/ui` 0.7.0, `@auditcore/ui-react` 1.5.0): Der Reiter „Prüfpunkte“ zeigt CHK-01 bis CHK-30 als aufklappbaren
  Baum (Bereich → Prüfpunkt → Angaben und Status) mit Fortschritt je Bereich statt als
  flache Tabelle; Bearbeitung und Frist sind dort jetzt eintragbar. Vorbild ist der
  Checklistenbaum im audit_designer; der Serververtrag
  bleibt unverändert, das Baum-Modell liegt in `checklistTree.ts`. Eine ungespeicherte
  Eingabe bleibt erhalten, wenn ein anderer Prüfpunkt gespeichert wird (Zurücksetzen nur
  bei geändertem Serverinhalt des Prüfpunkts); erst später eintreffende Bereiche klappen
  einmal auf, ohne bedienten Knoten zu überschreiben; die Texte der Ansicht gibt es auch
  auf Englisch.

## v0.18.0 – 2026-11-25

Versionen: `auditcore_pdf` 0.3.0 (#344), `auditcore_identifiers` 0.3.1,
`auditcore_extrapolation` 0.3.1, `auditcore_documents` 0.5.2,
`auditcore_dummybundle` 0.3.1 (#343), `@auditcore/ui-core` 0.5.0,
`@auditcore/ui` 0.6.0, `@auditcore/ui-react` 1.4.0 (#343, #344),
`auditcore_runner` 0.1.11 (#347 und weitere Runner-PRs: JIT-Repo-Wechsel,
Sollwerte, FFmpeg im Image, GPU-Zuordnung; dazu die gebündelten Stile aus
ui-core 0.5.0; die Zwischenstände 0.1.6 bis 0.1.10 waren nur lokal installiert). Wegen
der exakten Bindungen folgen `@auditcore/bpmn-vue` 0.5.3,
`@auditcore/bpmn-react` 0.5.3 und `@auditcore/layout` 0.1.3 ohne Änderung am
Paket selbst; `@auditcore/sampling-templates-vue` 0.1.13 erweitert nur die
Bereiche auf `@auditcore/ui` `<0.7.0` und `@auditcore/ui-core` `<0.6.0`.
Bindungen: documents und dummybundle → `auditcore_identifiers==0.3.1`. Die
übrigen Pakete bleiben auf dem Stand von v0.17.0. Der zunächst als v0.17.1
vorbereitete Stand (#343) ist nicht eigens veröffentlicht worden und geht
in diesem Release auf; die Zwischenversionen ui-core 0.4.2, ui 0.5.2 und
ui-react 1.3.2 gibt es nicht.

Hinweis für Nutzer von `auditcore_pdf` 0.2.0: `Selection.from_dict` prüft jetzt
streng; `sanitize`, `case_sensitive` und `whole_word` müssen Wahrheitswerte
sein, `rect` eine Liste aus Zahlen. Gespeicherte oder selbst erzeugte
Auswahlen mit `"false"` oder `0` werden abgelehnt statt umgedeutet.

- „PDF schwärzen“ als Oberfläche und REST-Vertrag: `auditcore_pdf` 0.3.0 mit
  `auditcore_pdf.web` (Vertrag `pdf_redaction/1`, zustandslos, Starlette oder
  FastAPI); `PdfRedaction`/`<flowaudit-pdf-redaction>` in `@auditcore/ui` und
  `FlowauditPdfRedaction` in `@auditcore/ui-react` aus dem gemeinsamen Kern in
  `@auditcore/ui-core` (Suchkriterien, Prüfansicht mit Seitenbild, eigene
  Bereiche mit Zeiger und Tastatur, nachgeprüftes Ergebnis). Paritätstests mit
  Antworten des echten Dienstes; Demo-Seite „PDF schwärzen“. Dokumentation:
  `docs/ui/redaction.md`, `docs/ui/redaction-rest.md`.
- **Vertragsänderung** `identifiers_ui/1`, `POST /check/batch`
  (`auditcore_identifiers` 0.3.1): `summary.valid` zählt nur Zeilen mit
  geprüfter Prüfziffer (`verdict` `valid`); nur dem Format nach gültige Zeilen
  (BIC, Steuernummer, Legacy-Profile) stehen allein in `summary.format_valid`.
  Bis 0.3.0 standen sie in beiden Zahlen, ein REST-Nutzer las eine BIC oder
  Steuernummer damit als „gültig“. Die Oberfläche nennt die Zahl getrennt
  und zeigt solche Zeilen als „nur Format gültig“.
- `auditcore_documents` 0.5.2 und `auditcore_dummybundle` 0.3.1: nur Bindung
  an identifiers 0.3.1; gleicher Startwert ergibt in dummybundle dieselben
  Daten wie 0.3.0 (bis auf die Versionsangabe).
- `auditcore_extrapolation` 0.3.1: `POST /evaluate/export` nimmt optional
  `residual` an und schreibt die RER mit Begründung für „entfällt“
  (`not_applicable`), Wortlaut der Vorlage, Hinweisen und Zeilen A–M in CSV
  und JSON (neues Feld `residual`, `null` ohne RER) und gleicht A und D mit
  der Hochrechnung ab (`residual_matches_evaluation`). Ohne `residual` bleibt
  die CSV-Datei unverändert.
- `@auditcore/ui`, `@auditcore/ui-react` und `@auditcore/ui-core`:
  Die RER-Karte der Hochrechnung zeigt die
  Begründung für „entfällt“ und die Hinweise des Backends; eine neue
  Hochrechnung entfernt sie mit der RER, auch wenn die RER-Antwort erst
  danach eintrifft. Der Export gibt die zuletzt berechnete RER mit, wenn das
  Backend sie annimmt (≥ 0.3.1).

## v0.17.0 – 2026-11-24

Versionen: `auditcore_identifiers` 0.3.0, `auditcore_documents` 0.5.1,
`auditcore_dummybundle` 0.3.0, `auditcore_procurement` 0.4.0,
`auditcore_risk` 0.4.3 (#339), `auditcore_statistics` 0.5.0,
`auditcore_extrapolation` 0.3.0 (#340), `auditcore_pdf` 0.2.0 (#341),
`auditcore_runner` 0.1.5 (erstmals seit 0.1.2 veröffentlicht); die übrigen
Pakete bleiben auf dem Stand von v0.16.0. Bindungen: documents und
dummybundle → `auditcore_identifiers==0.3.0`, risk (Extras `procurement`,
`dev`) → `auditcore_procurement==0.4.0`; `auditcore_dummygenerator` bleibt
0.2.0.

- `auditcore_identifiers` 0.3.0: neues Feld `CheckResult.check_digit`
  (`verified`/`failed`/`not_checked`/`none`) und Gesamturteil
  `CheckResult.verdict` (`valid` nur mit geprüfter Prüfziffer, sonst
  `format_valid`). IBAN-/LEI-Prüfziffern 00, 01, 99 ungültig; nationale
  Prüfziffern der USt-IdNr. aller 27 EU-Staaten; `HRB 0` ungültig,
  Registergericht wird abgetrennt; BIC höchstens `format_valid`.
- `auditcore_documents` 0.5.1: nur Bindung an identifiers 0.3.0.
- `auditcore_dummybundle` 0.3.0: Rechnungssteller, Steuersatz und
  Vergabeart folgen dem Land (AT 20 %, BVergG 2018); Auszahlungsverzögerung
  endet spätestens am Bezugsdatum bzw. Stichtag; `discount_gross` macht
  Brutto − Skonto = gezahlt centgenau; Hinweis zu `company` berichtigt.
  Derselbe Seed erzeugt deshalb andere Daten als 0.2.0. Die mit v0.16.0
  veröffentlichte 0.2.0 trug in N1 noch den Stand „Entwurf“/`NOT_GRANTED`;
  0.3.0 führt die erteilte Freigabe.
- `auditcore_procurement` 0.4.0: Profil `procurement.hvtg 2026.11.1`
  (soziale und andere besondere Dienstleistungen ab 2028 als fester Wert ohne
  Enddatum, Werttests gegen zitierte Richtlinienbeträge), § 3 Abs. 9 VgV
  (`check_small_lots`, `estimation_hints`) und § 106 Abs. 2 Nr. 1 GWB je
  Stichtag (`central_government_rule`; alte Fassung bis 30.06.2026, neue ab
  01.07.2026).
- `auditcore_risk` 0.4.3: nur Bindung an procurement 0.4.0.
- `auditcore_statistics` 0.5.0: Benford-Ziffern werden exakt gelesen
  (500 → 50, 1 000 und 10,00 → 10; vorher verwarf `Decimal.normalize()` die
  nachgestellten Nullen und die Werte fielen als einstellig heraus), Methode
  `auditcore_statistics.benford/2`. `short_values` ist bei zwei Ziffern
  optional (Standard `pad`), neuer Parameter `lower_bound` (REST: fehlt das
  Feld, gilt keine Grenze), Warnung über 5 % kurzer Werte.
- `auditcore_extrapolation` 0.3.0: geschichtete Präzision bei nicht
  proportionaler Aufteilung, Mindestumfang nach Art. 5 Abs. 5 DelVO (EU)
  2023/67 als Einschränkung (`limitations`), Basispräzision SI × RF(0) beim
  MUS-Standardansatz ohne Fehler (ohne t-Vergleich, weil Poisson-Grenze).
  Konservativer Ansatz: Basispräzision und erster Zuschlag verwenden dasselbe
  RF(0) = 2,31 aus Tabelle 4 des Leitfadens, weil 6.3.5.5 den ersten Zuschlag
  mit (3,89 − 2,31 − 1) = 0,58 rechnet; vorher nahm der erste Zuschlag 2,30
  aus Anhang 3. Im Beispiel 6.3.5.7 sinkt der erste Zuschlag um höchstens
  308.815 € (0,24 % der ULE). Vertragsänderung in `evaluation/1`: RER
  `not_applicable` trägt jetzt die deutsche Begründung statt des
  Vorlagenwortlauts, dieser steht in `not_applicable_template`; wer den Wert
  bisher als Vorlage auswertete, muss auf das neue Feld umstellen.
- `auditcore_pdf` 0.2.0: Unterpaket `auditcore_pdf.redaction` mit
  zweistufiger Schwärzung (`build_plan` → bestätigte `Selection` →
  `apply_plan`, fail-closed nachgeprüft), Mustern mit Prüfziffer, Prüfung
  versteckter Ablagen und `sanitize`; übernommen aus pdf-editor unter MIT.
- `auditcore_runner` 0.1.5 (enthält 0.1.3 und 0.1.4): Runner-Pools über
  mehrere Repositories (#334); Supervisor findet das Console-Script relativ
  zum aktiven Python, wenn `~/.local/bin` im systemd-PATH fehlt; Runner-Image
  mit Tauri-v2-Buildabhängigkeiten, `en_US.UTF-8` und Rust 1.98.1 (`clippy`,
  `rustfmt`). Exitcode 127 in einem Shell-Befehl (`sh`, `bash`, `dash`, auch
  `/bin/sh`, `bash -lc`, `sh -euc`) meldet jetzt „Programm im Befehl nicht
  gefunden (Exitcode 127)“ statt „sh im Image bzw. auf dem Rechner nicht
  gefunden“, mit der aussagekräftigsten Zeile (enthält „not found“, „no such
  file“ oder „nicht gefunden“, sonst die letzte; Docker-Zeilen „Run '…“
  übersprungen; ohne stderr aus stdout); Anlass: Ein Worktree ohne
  `frontend/node_modules` erschien als fehlende Shell (#330). Das
  Runner-Image lädt Chromium und FFmpeg für Playwright über einen engen
  lokalen Proxy (#335).
- `scripts/regulierung_package_test.py`: neue Option `--accel auto|kvm|tcg`
  (Standard `auto`). Ist `/dev/kvm` für den aufrufenden Benutzer nutzbar,
  läuft die Test-VM mit KVM und dem festen CPU-Modell `Westmere`
  (x86-64-v2 plus AES-NI/PCLMULQDQ) statt der Host-CPU; der Container bekommt
  das Gerät und dessen Gruppe. Bei rootless Docker, userns-remap oder einem
  entfernten Docker-Daemon wählt `auto` TCG. Sonst unverändert TCG mit
  `-cpu max`. Der Regulierung-Upgradetest dauerte damit auf der NUC 64 s statt
  rund 15 min (31/31 PASS). `result.json` nennt Beschleuniger, Anforderung,
  QEMU-Argumente und Host-CPU.
- Fund dabei: Die Regulierung-Laufzeit braucht mehr als x86-64-v2. Mit
  `-cpu Nehalem` startet das Backend nicht (Neustartschleife), mit `Westmere`
  besteht der Test.

## v0.16.0 – 2026-11-04

Versionen: `auditcore_reportgates` 0.2.0 (Minor wegen neuer Parameter); die
übrigen Pakete bleiben auf dem Stand von v0.15.0.

- `auditcore_reportgates` 0.2.0: Parameter, mit denen bestehende Lesarten
  abbildbar sind, ohne den Standard zu ändern – `ClaimSyntax` (Einheitenmenge,
  Lesart „2.5“, Masken), `scale_of` für Mischüberschriften, `epsilon` in
  `same_value`/`tolerance`, `rounding` in `format_de`. Korrektur: „10.10“ und
  „1.2345“ werden nicht mehr zu 1 bzw. 1234 abgeschnitten, sondern sind
  mehrdeutig.
- Release v0.15.0 (04.11.2026) veröffentlicht und in `docs/deployment/package-feed.md`
  als aktueller Stand dokumentiert; v0.14.2 ist dort historischer Abschnitt.

## v0.15.0 – 2026-11-04

Versionen: `auditcore_statistics` 0.4.0 (Minor wegen neuer Funktionen),
`auditcore_reportgates` 0.1.0 (Erstveröffentlichung), `auditcore_runner` 0.1.2.

- `auditcore_reportgates` 0.1.0 (neu): Fail-closed-Zahlengates für erzeugte
  Berichte – Prosa-Zahlen-Gate, Wertegate gegen Referenztabellen mit
  Datenstandsbindung, Freigabeentscheidung über Pflicht-Gates. Herausgelöst
  aus FlowStat (HIS-Bericht) mit sechs Korrekturen (Prozent ≠ Prozentpunkte,
  ungebundene Zahl ist Befund, nicht prüfbar = `not_run`, Skala aus der
  Spalteneinheit, Zählzeilen im Wertegate, Fehlwert ≠ Null).
- `auditcore_reportgates` 0.1.0, Folgebefunde der Gegenprüfung: Jahreszahlen
  mit Gegenbeleg (Einheit `Euro`/`€`, Zählwort), Satzanfang vor Verb als Jahr,
  Fehlwertzeichen `.`, `:`, `...` und `spalte_mehrdeutig` dokumentiert.
- `auditcore_runner` 0.1.2: `befunde` vergleicht den Pfad des letzten Laufs
  beidseitig aufgelöst (Symlinks, relative Pfade).
- `auditcore_statistics` 0.4.0: Konzentrationsmaße `gini`, `lorenz_curve`,
  `herfindahl_hirschman`, `concentration_ratio` (abwärtskompatibel).
- `auditcore_harvest` 0.1.5: gemeinsamer Abruftakt über Prozessgrenzen
  (`SharedRateLimit` mit `acquire` – Wartezeit zurück statt Schlafen über
  `max_wait` –, Port `RateLimitStore`, `MemoryRateLimitStore`),
  `parse_retry_after` mit HTTP-Datum und `RetryPolicy.should_retry`/`backoff`
  ohne Zufallszahl; additiv, `delay` und `raise_for_status` unverändert. Nur
  wegen der exakten Bindung neu: `auditcore_funding_sources` 0.1.7,
  `auditcore_geo` 0.3.3, `auditcore_legal_sources` 0.1.7,
  `auditcore_price_sources` 0.1.5, `auditcore_procurement` 0.3.1,
  `auditcore_property_sources` 0.1.5, `auditcore_registry_sources` 0.2.5,
  weitergereicht `auditcore_bpmn` 0.1.4 und `auditcore_risk` 0.4.2.
- Helfer-Katalog: Thema `py-shorten-text` (Text auf eine Länge kürzen, an der
  Wortgrenze, mit „…“) mit Ziel `auditcore_common.text.shorten` im Status
  `geplant` – fünf gleichartige Kopien in vier Anwendungen.
- CI-Lock `requirements/ci.lock`: certifi 2026.7.22 → 2026.10.23
  (PYSEC-2026-4320), filelock 4.0.4 → 4.2.4 (CVE-2026-112940, CVE-2026-112913,
  CVE-2026-112907) und setuptools 84.0.0 → 84.2.1 (GHSA-xmj3-9gf7-h52w)
  angehoben, gezielt mit `uv pip compile --upgrade-package`; alle übrigen Pins
  unverändert. `pip-audit` und AC-DEP-001 im Quality-Job wieder ohne Befund.
  Keine Paketänderung, keine neuen Versionen.
- `auditcore_llm_client` 0.2.0: zurückgestellte Hintergrundarbeit des
  Flow-Agents (HTTP 429, `X-Flow-Agent-Error: hintergrund-zurueckgestellt`,
  Vertrag 1.15) als eigener Fehlertyp `BackgroundDeferredError`
  (`ErrorKind.DEFERRED`, `retry_after`), weder wiederholt noch im
  Circuit-Breaker oder Health gezählt; `ClientConfig.work` (`WorkType`) setzt
  `X-Flow-Arbeit`. Ohne neue Option unverändertes Verhalten.
- `auditcore_tyfindings` 0.3.0: neues Regelwerk `efre.uebersicht_vue`
  2026.10.1 für den Abgleich der Übersicht über die Verwaltungsüberprüfungen
  (Fallgruppen der Kürzungsbeschreibungen, Merkmale für Unregelmäßigkeit,
  Betrug, Vergabe, ausstehende Abhilfe und offene Angaben, Schwellen nach
  Artikel 2 Nr. 33), portiert aus `modAKB_Regeln.bas` der AKB-Auswertung 1.8.1
  und von der Prüfbehörde am 20.10.2026 fachlich bestätigt; neu
  `match_rule`, `threshold`, `load_overview_rules` und `tools/vba_regeln.py`.
  Profil `efre.tof_2021_2027` und Zuordnungsergebnisse unverändert.
- Release v0.14.2 (18.10.2026) veröffentlicht und in `docs/deployment/package-feed.md`
  als aktueller Stand dokumentiert: `@auditcore/sampling-templates-core` 0.1.12 und
  `@auditcore/sampling-templates-vue` 0.1.12, auf npmjs.org veröffentlicht. Die
  Zwischenstände v0.13.0 bis v0.14.1 sind dort als historische Abschnitte nachgetragen.
- Vorbereitung Release v0.14.2 (18.10.2026): npm
  `@auditcore/sampling-templates-core` 0.1.12 und
  `@auditcore/sampling-templates-vue` 0.1.12. Der Stichprobenrechner rechnet
  wie Microsoft Excel (Sollwerte aus Excel 16, 10.531 Fälle), verwendet die
  amtlichen Begriffe der Delegierten Verordnung (EU) 2023/67
  („Signifikanzschwelle“) und folgt dort, wo die Excel-Vorlage abweicht, den
  Vorgaben der Kommission (DelVO 2023/67 und EGESIF_16-0014-01, belegt mit
  den Rechenbeispielen 7.10.3.x); jede solche Stelle ist gekennzeichnet.
  Ungültige Eingaben werden nie wie leere gerechnet, sondern mit Grund
  gemeldet. Einzelheiten in den Paket-Changelogs. Alle übrigen Pakete sind
  gegenüber v0.14.1 unverändert und behalten ihre Version.
- Vorbereitung Release v0.14.1 (17.10.2026): Begriff „Signifikanzschwelle“
  statt „Wesentlichkeitsschwelle“ bzw. „Wesentlichkeit“ für die 2-%-Schwelle der
  Fehlerquote (Delegierte Verordnung (EU) 2023/67, Anhang I Nr. 1; VO (EU)
  2021/1060, Anhang XX Nr. 5.9) in npm `@auditcore/ui-core` 0.4.1,
  `@auditcore/ui` 0.5.1, `@auditcore/ui-react` 1.3.1 sowie in
  `auditcore_extrapolation` 0.2.1 und `auditcore_sampling` 0.2.5. Nur Texte;
  Bezeichner, Schlüssel und REST-Verträge bleiben unverändert, die englische
  Bezeichnung bleibt „materiality threshold“. Wegen der exakten Bindungen
  folgen `@auditcore/bpmn-vue` 0.5.2, `@auditcore/bpmn-react` 0.5.2 und
  `@auditcore/layout` 0.1.2 ohne Änderung am Paket selbst. Alle übrigen Pakete
  sind gegenüber v0.14.0 unverändert und behalten ihre Version.
- Vorbereitung Release v0.14.0 (17.10.2026): `auditcore_dummygenerator` 0.2.0
  (Namensbaukasten für synthetische Firmennamen), `auditcore_dummybundle` 0.2.0
  (Firmennamen aus dem Namensbaukasten; gleicher Startwert ergibt andere Daten
  als 0.1.0) sowie – nur wegen der exakten Bindung an den Feldgenerator –
  `auditcore_invoicegenerator` 0.2.5 und `auditcore_invoicesynth` 0.3.1, beide
  ohne Verhaltensänderung. Erstmals als Tarball dabei: npm
  `@auditcore/sampling-templates-core` 0.1.3 und
  `@auditcore/sampling-templates-vue` 0.1.4. Alle übrigen Pakete sind gegenüber
  v0.13.0 unverändert und behalten ihre Version.
- Vorbereitung Release v0.13.0 (13.10.2026): `auditcore_procurement` 0.3.0,
  `auditcore_dummybundle` 0.1.0 und – nur wegen der exakten Bindung im Extra
  `procurement` – `auditcore_risk` 0.4.1. Alle übrigen Pakete, auch die
  npm-Pakete, sind gegenüber v0.12.0 unverändert und behalten ihre Version.
- Neues Paket `auditcore_dummybundle` 0.1.0 (veröffentlicht mit v0.13.0): zusammenhängende
  synthetische Testbündel Vorhaben → Mittelabrufe → Belege → Zahlungsanträge an
  die Kommission → Rechnungslegung mit Summenbindung in Dezimalrechnung
  (`amounts.allocate`: die eine Fassung der Betragsverteilung mit Restausgleich),
  acht Summenproben, elf Vorlagenprofile als Daten (V0 bis V9 und die kompakte
  Belegliste N1; vom Rechteinhaber am 13.10.2026 freigegeben, jedes mit
  Inhaltshash), freie Tabelle aus einem
  Rezept mit 21 Feldtypen und den Regeln `when` und `sum_to`, 13 Auffälligkeiten
  mit getrennter Lösung, REST-Vertrag `dummybundle_ui/1`. IBAN und USt-IdNr.
  tragen im Standard eine gezielt verfehlte Prüfziffer. Firmennamen
  kommen aus der Liste des Feldgenerators. Die Köpfe der Vorlagen
  V5 und V6 stammen aus dem Amtsblatt (ABl. L 231 vom 30.6.2021, deutsche
  Fassung, Abruf 13.10.2026). `auditcore_dummygenerator` bleibt unverändert.
- `auditcore_procurement` 0.3.0 (veröffentlicht mit v0.13.0): Profil `procurement.hvtg 2026.10.1`
  führt die EU-Schwellenwerte 2014–2027 vollständig – neben öffentlichen Bau-,
  Liefer- und Dienstleistungsaufträgen (RL 2014/24/EU) jetzt Sektorenaufträge
  (RL 2014/25/EU), Konzessionen (RL 2014/23/EU), Verteidigung und Sicherheit
  (RL 2009/81/EG) sowie soziale und andere besondere Dienstleistungen. Jeder
  Wert trägt Verordnung, ABl.-Fundstelle, CELEX-Nummer, Prüfsumme und Wortlaut
  des am 13.10.2026 abgerufenen amtlichen Textes. Neue Funktionen
  `eu_catalogue`, `check_eu_threshold`, `eu_regime_threshold` werten nur den
  EU-Teil aus; bisherige Aufrufe und die Profile bis 2026.09.3 bleiben
  unverändert. `CURRENT_PROFILE` zeigt auf 2026.10.1.
- Release v0.12.0 (12.10.2026) veröffentlicht und in `docs/deployment/package-feed.md`
  als aktueller Stand dokumentiert: `auditcore_dataprotection` 0.6.0 mit dem
  Datenschutz-Assistenten, `auditcore_invoicesynth` 0.3.0, `auditcore_runner` 0.1.1,
  `@auditcore/ui-core` 0.4.0, `@auditcore/ui` 0.5.0, `@auditcore/ui-react` 1.3.0.
- `auditcore_invoicesynth` 0.3.0 (veröffentlicht mit v0.12.0): Generatorvariante `v2` für die
  Donut-Trainingsrunde „Stufe 5“ (`--variety v2`, Standard bleibt `v1`).
  Anlass: Fehleranalyse auf dem Layout-Holdout T2 (Fälligkeit 180× als
  Lieferdatum gelesen, Rechnungsdatum 17× vertauscht; Ziffernfehler in
  IBAN/USt-IdNr.; fehlender `<s_supplier>`-Block). Neu in `v2`: Reihenfolge der
  Kopfdaten seed-bestimmt variiert, Lieferdatum in rund einem Viertel der Belege
  weggelassen, Fälligkeit öfter als Fließtext mit fünf deutschen und drei
  englischen Formulierungen, zusätzliche Beschriftungen (z. B.
  „Leistungserbringung“, „Liefertag“, „Fälligkeitsdatum“, „zahlbar bis
  spätestens“, „Rechnungsdatum/Invoice date“), zwei neue Trainingsvorlagen
  `kopf_zeile` (Kopfdaten in einer Zeile) und `kopf_kasten` (senkrechter Kasten,
  Beschriftung über dem Wert), USt-IdNr. wahlweise direkt unter dem
  Absendernamen, seltene starke Verschlechterung (Herunter-/Hochskalieren,
  Unschärfe, JPEG; Anteil 12 %) sowie die freie Schrift Lato (`fonts-lato`).
  Reproduzierbarkeit: `v1` erzeugt bitgleich dieselben Datensätze und
  Planprüfsummen wie bisher (geprüft: Datensatz-Hash und `plan_sha256`
  unverändert); in `v2` bleibt der Satz `test_layout_holdout` (T2) bitgleich zu
  `v1`, Holdout-Vorlagen und DejaVu Serif bleiben ausschließlich dort.

- npm `@auditcore/bpmn-editor` 0.1.2, `@auditcore/bpmn-flowaudit`,
  `@auditcore/bpmn-vue` und `@auditcore/bpmn-react` 0.5.0: Ordnerübersicht in
  voller Breite mit Kacheln, Liste und Vorschaubildern; Eigenschaften und
  Diagrammsammlung mit verschiebbarer Trennlinie, einklappbar (Breite und
  Zustand je Browser); Pools lassen sich in der Fläche greifen und mit Inhalt
  verschieben (vorher nur am Titelstreifen). Anlass: Rückmeldung aus dem
  BPMN-Editor des audit_designer (07.10.2026).
- npm `@auditcore/bpmn-flowaudit`, `@auditcore/bpmn-vue` und
  `@auditcore/bpmn-react` 0.4.0: Reiter „Prüfungsmerkmale“ – Name/Wert-Merkmale
  nach dem Profil (`profile.properties`), gespeichert als `camunda:property` und
  damit im Camunda Modeler lesbar. Keine feste Merkmalsliste in der Bibliothek;
  Laden und Speichern ohne Bearbeitung bleiben unverändert. Anlass: Pflege der
  Prüfungsmerkmale der Systemprüfungen im BPMN-Editor des audit_designer
  (07.10.2026).
- npm `@auditcore/bpmn-flowaudit`, `@auditcore/bpmn-vue` und
  `@auditcore/bpmn-react` 0.3.1: Ordner der Diagrammsammlung umbenennen – auf
  der Ordnerkarte direkt, im Baum per Doppelklick oder F2. Leere Namen werden
  nicht übernommen. Anlass: Rückmeldung zum BPMN-Editor des audit_designer
  (07.10.2026).
- npm `@auditcore/bpmn-flowaudit`, `@auditcore/bpmn-vue` und
  `@auditcore/bpmn-react` 0.3.0: Übersicht der obersten Ebene als Ordnerkarten
  mit inline bearbeitbaren Beschreibungen und eingeklapptem Bereich
  „Prüfhinweise“, Palette „Elemente“/„Pool mit Rolle“ als Symbole, Kacheln oder
  Liste, Umbruch der Rollenkacheln, dezente Linienauswahl (diagram-js-Grundstile
  jetzt in `style.css` enthalten) sowie Aktionen des Hosts (`hostActions`,
  `folderActions`). Anlass: Auftrag des audit_designer zum BPMN-Editor
  (06.10.2026).
- Neues Paket `auditcore_officebank` 0.1.0 (unveröffentlicht), Etappe 0 laut
  [Plan](docs/projekt/20261005_Plan_auditcore_officebank_0.1.md): Rechnerprofil
  und Projektdatei mit Schemaversion, Ausgabe-Maskierung, Gast-Schnittstelle mit
  Fake, CLI `auditcore-officebank` (`status`, `konfig`; geplante Gruppen enden
  mit Exit 3), Kern nur Standardbibliothek, Extras `[docx]` und `[xlsx]`. Dazu
  das Plugin-Gerüst `plugins/auditcore-office/` (Manifest, 8 Skills und
  6 Agenten als Platzhalter) und das Prüfprofil `officebank`.
- Pre-release v0.8.1 (05.10.2026): `auditcore_tyfindings` 0.2.0 mit dem
  Standardprofil 2026.10.2 (deutsche Kategoriebezeichnungen); alle übrigen
  Bibliotheken und npm-Pakete unverändert. Öffentlicher Nachweis in
  `docs/reports/domain-public-installation-v0.8.1.json`.
- `auditcore_tyfindings` 0.2.0: Profil `efre.tof_2021_2027` 2026.10.2 mit
  deutschen Kategoriebezeichnungen (`kategorie_de`, Fassung der AKB-Auswertung,
  fachlich freigegeben am 05.10.2026) ist neues `STANDARDPROFIL`; neu
  `ToFEintrag.kategorie_de` und `ToFProfil.kategorie_de(kategorie)`. Regeln und
  Zuordnungsergebnisse unverändert, 2026.10.1 bleibt ladbar.
- Pre-release v0.8.0 (04.10.2026): neues Paket `auditcore_tyfindings` 0.1.0
  (Types of Findings 2021–2027); alle übrigen Bibliotheken unverändert.
  Öffentlicher Nachweis in `docs/reports/domain-public-installation-v0.8.0.json`.
- Neues Paket `auditcore_tyfindings` 0.1.0: Types of Findings 2021–2027 für
  Feststellungen der EFRE-Verwaltungsprüfungen, portiert aus dem VBA-Modul
  `modAKB_ToF.bas` – Katalog (86 Unterkategorien), Zuordnung der
  Fehlerkennziffern mit Schlüsselwortregeln und Gold-plating-Kennzeichen,
  Formalregeln für nichtfinanzielle Mängel, versioniertes Profil
  `efre.tof_2021_2027` 2026.10.1 mit Fingerabdruck. Dazu die bewusst
  unvollständige Tabelle `efre.kuerzungsgrund_zs` (nur „0“ sicher, übrige
  Schlüssel vom Fachbereich zu befüllen). Lokaler Paritätstest gegen eine
  VBA-Ergebnismappe: 574 Belege und 46 Mängel ohne Abweichung.
- Pre-release v0.7.0 (03.10.2026): neues Paket `auditcore_flow_agent` 0.1.0
  (Auftragswarteschlange, Ressourcenvergabe, Prozesswächter); alle übrigen
  Bibliotheken unverändert. Öffentlicher Nachweis in
  `docs/reports/domain-public-installation-v0.7.0.json`.

- Code-Qualitäts-Gate: Fällt ruff oder mypy aus, nennt die Meldung Exit-Code
  oder beendendes Signal und die Ausgabe des Werkzeugs (bisher bei leerem
  stderr nur „ruff failed:“). Wird das Werkzeug von außen durch ein Signal
  beendet, etwa unter Speicherdruck auf einem geteilten Runner, wiederholt das
  Gate den Aufruf genau einmal; jeder andere Exit-Code schlägt sofort fehl.

- `auditcore_risk` 0.4.0: neue Profilversion `audit_designer.flowstat_belegliste`
  2026.10.1 rechnet BL_RF07 und BL_RF10 in ganzen Cent (RK-C12, fachlich
  freigegeben; Legacy-Profil 1254591156d3 unverändert; 41 BL_RF07-Treffer mit genau 1 Cent Differenz entfallen
  in den 112 Flowstat-Frames, ein Beleg mit unendlichem Betrag wird unbestimmt);
  neuer Spaltenpfad `columns.evaluate_columns` / `frame.evaluate_frame_columns`
  ohne `to_dict("records")` (500.000 Belege 0,9 s statt 21,9 s). Neue
  Abhängigkeiten `auditcore_compute==0.1.0` und `numpy>=1.24`
  (`packaging/library-runtime.json`).
- `auditcore_compute` 0.1.0 (vor Veröffentlichung ergänzt): `to_cents_buffer`
  und `factorize` vektorisiert und bitgleich zum Elementpfad,
  `validation.first_occurrence_codes`.

- Neues Paket `auditcore_compute` 0.1.0: deterministische Rechenkerne mit
  optionaler Numba-Kompilierung (`@accelerate`, `to_buffer`, Rückfall auf
  dieselbe Python-Funktion mit Meldung, `fastmath` verboten), Zinsen auf
  Rückforderungen mit stückweisen Sätzen, Quoten in ganzen Cent,
  Plausibilitätsprüfungen und kompensierte Statistik. Erste Bibliothek mit
  einer Drittpaket-Laufzeitabhängigkeit (NumPy): `verify_domain_packages.py`
  installiert deklarierte Drittpakete aus `packaging/library-runtime.json`
  vor den hashgebundenen Wheels und im APT-Test aus einem abgeleiteten Image.
- `auditcore_extrapolation` und UI: verbleibende Leitfaden-Verfahren – Ausschluss
  nach verhältnismäßiger Kontrolle (7.10), negative Stichprobeneinheiten (4.6),
  Discovery- und Stop-or-go-Stichprobe (7.9.6), Programme über mehrere
  Zeiträume; neue Komponente `AttributeSampling`/`FlowauditAttributeSampling`
  (`npm run ui:neu`), mehrstufige Teilstichproben mit Teilschichten und dritter
  Stufe in der Hochrechnung.
- `auditcore_reporting`: versionierte Berichtsvorlagen als Bibliotheksfunktion
  (`auditcore_reporting.templates`): Datenvertrag als JSON-Schema-Teilmenge,
  bedingte Textbausteine mit Pflichtkennzeichen und Rechtsgrundlage,
  Abschnitte mit Bedingung und Wiederholung, deterministische Ausgabe als DOCX
  (Standardbibliothek), HTML und PDF (neues Extra `pdf`, reportlab, BSD) sowie
  Befüllen von Word-Vorlagen der Anwendung mit Sicherheitsprüfung (Makros,
  ActiveX, OLE, externe Quellen, nachladende Felder, ZIP-Bomben; XML über
  `auditcore_common.safe_xml`, neues Extra `docx`). Neutrale Vorlagen
  `vermerk` und `pruefbericht`, Gestaltung nur als austauschbares Profil
  (`neutral-v1`). REST-Vertrag `reporting_ui/1` um `/templates…` erweitert;
  Oberfläche `ReportTemplates` / `FlowauditReportTemplates`
  (`<flowaudit-report-templates>`) per Generator, Paritätsfälle, Demo und
  Browsertest. Spezifikation um die Invarianten I14–I18 ergänzt.
- auditcore_documents: Bestandsprüfung `documents_batch_checks/1` (C-01 bis
  C-13, A-07, B-12, Ergänzungen ERG-01/ERG-02) mit Oberfläche `BatchChecks` /
  `<flowaudit-batch-checks>` / `FlowauditBatchChecks`; Regelmeldungen der
  Pipeline deutsch (D9). Siehe `docs/ui/batch-checks-rest.md`.
- `auditcore_extrapolation`: fehlende Verfahren des Stichprobenleitfadens
  EGESIF_16-0014-01 ergänzt – mehrere Zeiträume, zwei-/dreistufige Stichprobe
  inkl. ETC, Neuberechnung des Konfidenzniveaus (7.7), Gruppen von Programmen
  (7.8), Merkmalsstichprobe (7.9); REST `evaluation/1` abwärtskompatibel
  erweitert, `POST /attributes`; UI `ExtrapolationPanel`/`FlowauditExtrapolation`
  mit Zeiträumen, Gruppen, Teilstichproben und Neuberechnung. Fehlerbehebung:
  konservativer MUS-Ansatz mit allen Niveaus aus Tabelle 4.
- `auditcore_sampling`: Stichprobenumfang nach dem KOM-Leitfaden
  EGESIF_16-0014-01 als neues Modul `guidance` mit Status „nach Leitfaden“
  (SRS, Differenzenschätzung, MUS Standard/geschichtet/konservativ,
  nicht-statistische Mindestumfänge nach Art. 79 Abs. 2 VO (EU) 2021/1060),
  Belegziehung einer Zwischengeschalteten Stelle (`intermediate_body`,
  Paritätstest gegen flowinvoice), REST-Vertrag `auditcore_sampling.guidance/1`;
  Oberfläche `SampleSizePlanner` / `FlowauditSampleSizePlanner`
  (`<flowaudit-sample-size-planner>`). Konsistenztest Planung → Hochrechnung
  in `auditcore_extrapolation`.
- Preview v0.4.2 veröffentlicht (Prerelease, 185 Assets, main `f2220bf5`) und
  anonym installiert: pip 27/27 (hashgebunden) und 27/27 (Paketindex), APT
  (debian:bookworm) 27/27, npm 9/9 aus den Tarball-URLs sowie die Beispiele
  Vue, React und Web Components. Nachweise
  `docs/reports/domain-public-installation-v0.4.2.json` und
  `docs/reports/npm-tarball-installation-v0.4.2.json`, Hashes in
  `docs/deployment/package-feed.md`. Die README-Installationszeilen der Pakete
  zeigen auf v0.4.2. Das Donut-Job-Image bezieht seine auditcore-Abhängigkeiten
  wieder hashgebunden aus dem Release (`requirements-auditcore.txt` auf v0.4.2).
- `scripts/regulierung_package_test.py`: Der Gast richtet PGDG und das
  Timescale-Repository für den Codename des Gast-Images ein und installiert
  PostgreSQL, TimescaleDB und PostGIS in den Versionen aus den
  Kontrollfeldern des Pakets (`Regulierung-PostgreSQL`, `-TimescaleDB`,
  `-PostGIS`); damit läuft die Lebenszyklusprüfung auch mit
  `--guest-image ubuntu:26.04`. Nachweise der regulierung-Build-Matrix
  Ubuntu 26.04 (Python 3.14) und 24.04 unter
  `docs/validation/regulierung-apt/ubuntu-26.04/`.

- **Institutsneutrale Pakete:** Die Pakete nennen keine konkreten Institute
  mehr, sondern fachlich neutrale Rollen (z. B. „Zwischengeschaltete Stelle“,
  Art. 71 Abs. 3 VO (EU) 2021/1060; Code `intermediate_body`). Neuer Wächter
  `scripts/check_institution_names.py` im Job `code-quality-gate`: Namen aus
  `quality/institutsnamen-denylist.txt` sind in `packages/`, `packages-js/`,
  `docs/ui/` u. a. verboten, Ausnahmen nur mit Begründung in
  `quality/institutsnamen-ausnahmen.txt`. Umbenannte bzw. neu versionierte
  Profile:
  - `auditcore_risk`: `flowinvoice.rbvk_wibank` heißt jetzt
    `flowinvoice.rbvk_intermediate_body` (Versionen `fb2d18568d2e` und
    `2026.09.2`, fachlich unverändert, neue Fingerprints). Die alte Kennung
    lädt übergangsweise mit `DeprecationWarning` das neue Profil
    (`profiles.DEPRECATED_ALIASES`, entfällt mit dem ersten Release nach dem
    31.12.2026). Charakterisierungs-Fixture: Schlüssel `rbvk` statt des
    Institutsnamens.
  - `auditcore_legal_sources`: `auditdatabase.esi` und `audit_designer.vp_ai`
    2026.09.2 ersetzen 2026.09.1 (Relevanz-Schlagwörter „Zwischengeschaltete
    Stelle“ und „Landesförderinstitut“ statt Institutsnamen);
    `auditcore_bpmn` nutzt `auditdatabase.esi` 2026.09.2, der Quellkatalog
    von `auditcore_harvest` ist nachgezogen.
  - `auditcore_funding_sources`: `designer.deminimis.authority_levels`
    2026.09.2 ersetzt 2026.09.1 (Erkennungsmuster mit Institutsnamen
    entfallen; Zuordnung über Landesnamen und Landesbehörden).
  - `auditcore_procurement`: Der User-Agent der HAD-Suche lautet
    `EFRE-AuditTool/2.0` (ohne Behördenzusatz).
  Beobachtete Fixtures sind entsprechend neutralisiert und tragen den Hinweis
  `neutralized`; die Aufzeichnungswerkzeuge neutralisieren künftig selbst.
  Die BPMN-Neutralitätstests lesen die Namen aus der Denylist.
- Paketkatalog: neuer Status **„spezifiziert“** für charakterisierte Pakete
  mit fachlicher Spezifikation (`docs/spezifikation.md` je Paket: Zweck,
  Verträge, Invarianten, Fehlerfälle, Abgrenzung, bewusste Abweichungen vom
  Altverhalten), Invarianten als Hypothesis-Eigenschaftstests und benannten
  Legacy-Varianten. `scripts/docs/specification.py` prüft den
  `specification`-Block in `provenance.json`; `catalog.py` setzt den Status
  nur, wenn er hält (Vorlage `docs/bibliotheken/spezifikation-vorlage.md`).
  Welche Pakete umgestellt sind, steht in den Paket-CHANGELOGs.
- Duplikatgruppe A16 abgeschlossen: Die Prüfung „JSON-Objekt am Pfad“ in
  sampling (`as_object`), geo (`Body.of`) und extrapolation (`Reader`) nutzt
  `auditcore_common.rest.json_object`; geo `web.decode`, `Reply` und `_json`
  laufen über `auditcore_common.rest` (`decode_body` mit neuen Parametern
  `too_large_code`/`invalid_json_code`). Verhalten unverändert
  (Differenztests, Paketlauf alt gegen neu über HTTP).
- flowinvoice-Parität für die gemeinsamen Oberflächen: `auditcore_statistics`
  Chi²-Test mit kritischen Werten und auffällige Ziffern (REST-Feld `metrics`),
  `auditcore_risk` Betrugsprüfsignale im Vertrag der Risiko-Merkmale
  (`POST /fraud-signals/evaluate`, Profil `flowinvoice.fraud_signals` 2026.09.3
  mit Bezeichnungen), Benford-Komponente (Vue/React) mit `metrics`,
  `autoAnalyse`, `hideInputs`. Keine Versionsanhebung.

## 0.4.2 – 2026-09-26

- **Breaking – npm-Scope umbenannt:** Alle JS-Pakete unter `packages-js/`
  heißen jetzt `@auditcore/<paket>` statt `@flowaudit/<paket>` (common,
  ui-core, ui, ui-react, kanban-core, bpmn-editor, bpmn-flowaudit, bpmn-vue,
  bpmn-react), einheitlich mit den Python-Paketen `auditcore_*`. Auf npm war
  unter dem alten Scope nie etwas veröffentlicht. Release-Tarballs heißen
  `auditcore-<paket>-<version>.tgz`, die npm-Organisation ist `auditcore`,
  die Registry-Sperre in `.npmrc` lautet `@auditcore:registry=…`.
  Unverändert bleiben Web-Component-Tags (`<flowaudit-…>`),
  Komponentennamen (`Flowaudit…`), CSS-Präfixe (`--fa-*`) und Klassennamen.
  Umstellung der Anwendungen: `docs/ui/umbenennung-auditcore.md`.

- Vorbereitung Release v0.4.2: Versionen aller seit v0.4.1 geänderten Pakete
  angehoben. Python: `auditcore_common` 0.2.0 (neues Modul `rest` mit
  `json_object`), documents 0.4.0, identifiers 0.2.0, invoicesynth 0.2.0,
  reporting 0.3.0, neues Paket `auditcore_extrapolation` 0.1.0; alle übrigen
  als Patch (README im Wheel geändert, Pins auf `auditcore_common==0.2.0` und
  die neuen Paketstände). npm: `@auditcore/ui-core` 0.2.0,
  `@auditcore/ui-react` 1.1.0, `@auditcore/common` 0.1.1,
  `@auditcore/kanban-core` 0.2.1, `@auditcore/bpmn-editor` 0.1.1,
  `@auditcore/bpmn-flowaudit`/`-vue`/`-react` 0.2.1; `@auditcore/ui` 0.3.0
  erstmals als Release-Datei. Die npm-Pakete liegen ab diesem Release als
  `npm pack`-Tarballs mit `npm-packages.json` bei.
- Code-Gate: `codegate_js` zählt Build-Ausgaben `dist-*` (z. B. `dist-wc`,
  `dist-standalone` von bpmn-vue) nicht mehr als Quelltext.
- Donut-Job-Image (`donut-train-image`): Verlangt das Rad von
  `auditcore_invoicesynth` auditcore-Stände, die noch nicht veröffentlicht
  sind, baut der Workflow genau diese Abhängigkeiten aus demselben
  Repository-Stand (`docker/train/deps_source.py`, Label `auditcore.deps=repo`).
  Sonst bleiben sie hashgebunden aus dem Release.
- Vue ↔ React per Code erzwungen statt nur dokumentiert:
  `npm run ui:gate` (`scripts/js/ui-parity-gate.mjs`, fail closed in
  `js-packages` und im Pflicht-Job `code-quality-gate`) leitet die
  öffentlichen Komponenten aus den Quellen ab (Exporte, `ELEMENTS`,
  `defineCustomElement`; TypeScript-Compiler-API) und prüft je Komponente die
  native React-Fassung und umgekehrt, je Gruppe Kernmodul mit Controller und
  Stil sowie `cases-<gruppe>.ts`, die ein Vue- und ein React-Paritätstest
  importieren, und dass das React-Paket kein Vue lädt. Ausnahmen nur
  befristet in `quality/ui-parity-exceptions.json` (Ratchet: nur Abbau).
  Generator `npm run ui:neu -- <gruppe> <Komponente>` erzeugt Kern,
  Stil, Vue-SFC, Web Component, React-Komponente, Exporte, Paritätsfälle,
  beide Paritätstests und Doku-Stub; das Gerüst besteht Lint, Typprüfung,
  Tests und Gate (`npm run test:scripts`). Bestand: Vue exportiert jetzt auch
  `KanbanToolbar`, `CardAppearance`, `CardChecklistEditor`, `CardReferences`,
  `CardTagsEditor`, `ColumnEditorRow`, `DbKanbanColumn`, `DbKanbanCard` (wie
  React); neue Paritätsfälle für den Datei-Import (`TableImport`) und die
  BPMN-Basis (`FaIcon`, `BaseDialog`); `cases.ts` aufgeteilt in
  `cases-synopsis.ts`/`cases-table.ts`, BPMN-Seitenansichten in
  `cases-views.ts`; Kern `ui-core/src/table/` und `ui-core/src/base/index.ts`.
  Drei befristete Ausnahmen (Controller für Basis und Tabelle,
  Paritätsfälle der BPMN-Web-Component).
- npm-Veröffentlichung der `@auditcore`-Pakete: Workflow `npm-publish`
  veröffentlicht nach einem GitHub-Release (oder von Hand mit Tag, standardmäßig
  als Probelauf) genau die signierten Release-Tarballs auf npmjs.org, nach
  Prüfung von Signatur, SHA-256, Größe und npm-Integrität gegen
  `npm-packages.json` (`scripts/npm_publish.py`), in Abhängigkeitsreihenfolge,
  idempotent (gleiche Version mit gleicher Integrität wird übersprungen, mit
  anderem Inhalt nie überschrieben und als Fehler gemeldet), `--provenance`, dist-tag `next` für
  Vorabversionen. Anmeldung per Trusted Publishing, für die Erstveröffentlichung
  per Secret `NPM_TOKEN`; Automatik erst mit der Variable
  `NPM_PUBLISH_ENABLED`. Alle `package.json` unter `packages-js/` mit
  `repository` (nötig für Provenance), `homepage`, `bugs` und
  `publishConfig.access=public`. Installationsdoku: `npm install
  @auditcore/<paket>` als Standardweg, Tarball-URL für Intranet/offline;
  Einrichtung in `docs/deployment/npm-veroeffentlichung.md`. Keine
  Versionsanhebung (Paketstände kommen mit v0.4.2).

- Neues Paket `auditcore_extrapolation` 0.1.0: Hochrechnung von
  Stichprobenfehlern für Prüfbehörden nach dem KOM-Leitfaden EGESIF_16-0014-01
  (Mittelwert-, Verhältnis- und Differenzenschätzung, MUS Standard/geschichtet/
  konservativ mit Hochwertschicht, nicht-statistische Stichproben),
  Gesamtfehlerquote (TER) mit systemischen und anomalen Fehlern,
  Fehlerobergrenze und Ergebnis, getrennt davon Restfehlerquote (RER) nach
  CPRE_23-0013-01 Annex 3; REST-Vertrag `auditcore_extrapolation.evaluation/1`.
  Oberfläche `ExtrapolationPanel`/`<flowaudit-extrapolation>` (Vue) und
  `FlowauditExtrapolation` (React nativ) auf dem Kern in `@auditcore/ui-core`
  mit Paritätsfällen. `EXPECTED_SOURCES`, `packaging/library-extras.json` und
  Baseline ergänzt.

- `auditcore_common.rest.json_object`: gemeinsame JSON-Objekt-Prüfung der
  REST-Verträge `identifiers_ui/1` und `reporting_ui/1` (vorher wörtlich
  gleiche `_object`-Kopien, `duplicate_functions` wieder 0); beide Pakete
  hängen neu von `auditcore_common==0.1.1` ab, ihre `ContractError` sind
  Unterklassen von `rest.ContractError`. Differenztest gegen beide Kopien,
  Duplikatgruppe A16 in `docs/quality/duplikate.md`. Keine Versionsanhebung.

- Tabellenexport nach Excel: `auditcore_reporting.web` mit versioniertem
  REST-Vertrag `reporting_ui/1` (`GET /profiles`, `POST /preview`,
  `POST /export`; Starlette und FastAPI, neue Extras `web` und `fastapi`,
  `packaging/library-extras.json` ergänzt) und Oberfläche
  `<flowaudit-report-export>` (Vue `ReportExportPanel`, React nativ
  `FlowauditReportExport`, Kern `createReportingController` in
  `@auditcore/ui-core`): Formatprofil wählen, Vorschau mit Excel-Format je
  Spalte, ersten Zeilen und Probelauf, XLSX-Export. Das Paket hat keine
  Berichtsvorlagen; „Vorlage“ ist hier das Formatprofil
  (`docs/ui/reporting-rest.md`). Sechs Paritätsfälle plus Interaktionsfolge,
  Demo-Seite „Tabellenexport (Excel)“ und API-E2E-Test.

- CI (`js-packages`, `nightly`): Vitest-Worker an die CPU-Quote der
  selbst gehosteten Runner angepasst (`scripts/js/vitest-workers.sh` setzt
  `VITEST_MAX_WORKERS`). Node 20 (libuv 1.46) ignoriert die cgroup-Quote von
  2 CPUs und meldet 20, Vitest startete daher 19 Worker; die Paritätstests in
  `ui-react` liefen sporadisch in das 5-s-Zeitlimit. Node 22 beachtete die
  Quote bereits. Das pauschale `testTimeout` von 20 s in
  `ui-react/vitest.config.ts` (aus #159) ist wieder entfernt; nur die
  Paritätsdateien setzen über `test/parity/setup.ts` gezielt 10 s.

- Geo-Karte: UTM-Eingabe des Bezugspunkts (`POST /utm/geographisch` von
  `auditcore_geo.web`) in Vue (`GeoUtmInput`) und React nativ – Zone,
  Halbkugel, Ost- und Nordwert mit Feldprüfung im Kern
  (`parseUtm`, `parseMetres`), Rückrechnung über den neuen optionalen
  Port-Eintrag `fromUtm` (`createGeoRestPort` bietet ihn an), Felder
  folgen dem Bezugspunkt; Ellipsoid-Auswahl auch vor dem ersten
  Bezugspunkt. 5 Paritätsfälle plus 2 Interaktionsfolgen, E2E ergänzt.

- „Kennung prüfen“: REST-Vertrag `identifiers_ui/1` in
  `auditcore_identifiers.web` (Extras `web`, `fastapi`) und Oberfläche
  `IdentifierCheck`/`<flowaudit-identifier-check>` (Vue) sowie native
  `FlowauditIdentifierCheck` (React) auf gemeinsamem Kern in
  `@auditcore/ui-core` (`createIdentifierController`,
  `createIdentifiersRestPort`): Prüfprofil mit sichtbarer Empfehlung,
  Einzelprüfung mit Status, Begründung, Grund, Normalform und Einzelheiten,
  Stapelprüfung aus CSV/TSV über den TableImport-Controller mit
  Spaltenzuordnung, Filter „Nur Auffälligkeiten“ und CSV-Export. 4
  Paritätsfälle plus 2 Interaktionsfolgen, Demo-Seite und API-E2E
  (`docs/ui/identifiers-rest.md`).

- Belegerkennung: REST-Vertrag `documents_extraction/1` in
  `auditcore_documents.web` (Upload → Extraktionsergebnis mit Konfidenz →
  Validierungsbefunde; OCR/Donut nur über Ports der Anwendung, ohne Engine
  abgeschaltet) und Oberfläche `<flowaudit-extraction>` (Vue `FaExtraction`,
  React nativ `FlowauditExtraction`, Kern `createExtractionController` in
  `@auditcore/ui-core`), 8 Paritätsfälle plus Interaktionsfolge, Demo mit
  Attrappen-Ports. Vertrag: `docs/ui/extraction-rest.md`.

- Donut-Nachtraining E3 auf dem GPU-Rechner (`auditcore_invoicesynth.train`):
  Job-Image `ghcr.io/janpow77/auditcore-donut-train:cu128` (Workflow
  `donut-train-image`, Basis per Digest, torch 2.11.0+cu128, gepinnte
  Laufzeit, Lizenzhinweise unter `/licenses`); Hängeschutz mit atomarer
  `progress.json` samt Herzschlag, SIGTERM → Checkpoint (Frist 90 s),
  NaN/Inf-Loss und CUDA-OOM mit Sicherung des letzten guten Stands und
  eigenen Exit-Codes, gezählte unlesbare Beispiele; Kommando je Lauf im
  FlowAgent-Job (zweiter Lauf 1536×1152, Seed + 1, vorher gleiche
  Konfiguration auf beiden Karten); `train.evaluate` bewertet Kandidat und
  Donut-CORD mit einem Befehl. Keine Versionsanhebung.

- `auditcore_common`-Migrationen Teil A: neues Modul `auditcore_common.rest`
  (rahmenwerkfreier Teil der REST-Schicht, Duplikatgruppe B1);
  `auditcore_sampling` und `auditcore_statistics` nutzen es,
  `auditcore_sampling` zusätzlich `numeric.numpy_pairwise_sum`/`numpy_round`,
  `auditcore_market_indicators` `numpy_pairwise_sum`, `require_finite`,
  `canonical_sha256` und die Profil-Lader. sampling und market_indicators
  hängen neu von `auditcore_common==0.1.1` ab. Paritätstests alt ↔ neu
  (Differenz- und Hypothesis-Tests in `auditcore_common`); keine
  Verhaltensänderung.

- Offene `auditcore_common`-Migrationen (Teil B): `auditcore_price_sources`
  (kanonisches JSON, Paketbytes bytegleich), `auditcore_geo` (Endlichkeit),
  `auditcore_property_sources` (HTML-Erkennung, Zeitzonenprüfung) und
  `auditcore_invoicesynth` (SHA-256, Steuersatz, Kennungen) nutzen
  `auditcore_common`; `auditcore_documents` nutzt die Prüfziffern aus
  `auditcore_identifiers` (neue Pflichtabhängigkeit `auditcore_identifiers==0.1.0`).
  Neue Pins `auditcore_common==0.1.1` für geo, invoicesynth und price_sources.
  Paritätstests alt ↔ neu je Paket; Code-Gate `duplicate_functions` 4 → 0
  (documents 2 → 0, identifiers 2 → 0). Keine Versionsanhebung (Release v0.4.2).
- JS-Bauwerkzeuge: Vite 7 → 8 (Rolldown statt Rollup, Oxc statt esbuild,
  CSS-Minifizierung mit Lightning CSS) und vite-plugin-dts 4 → 5
  (unplugin-dts, `@vue/language-core` 3 als eigene Entwicklungsabhängigkeit).
  Konfigurationen auf `build.rolldownOptions`, `oxc`, `codeSplitting: false`
  und `import.meta.dirname` umgestellt. Exporte und Typdeklarationen der Pakete sind
  unverändert (Vue-SFC-Deklarationen im Format von language-core 3).
  `@auditcore/bpmn-flowaudit` kennzeichnet `src/index.ts` als
  seiteneffektbehaftet, damit die Stile der Diagrammschicht (`--fa-hit`,
  Rundgang-/Vergleichsmarkierungen) in Standalone-App und Web Component
  ankommen; die Web Component `<flowaudit-bpmn-editor>` enthielt sie bisher
  nicht. Lizenzprüfung: Einzelfreigabe für `lightningcss` (MPL-2.0, nur
  Entwicklungsabhängigkeit von Vite 8).

## 0.4.1 – 2026-09-26 (einschließlich 0.4.0 und der Vorschauen seit 0.3.0)

- Vorbereitung Release v0.4.1: Versionen aller seit v0.4.0 geänderten Pakete
  angehoben (Pins auf `auditcore_common==0.1.1` und die neuen Paketstände),
  `auditcore_harvest` 0.1.2 parst Feeds nur noch über defusedxml
  (`auditcore_common.safe_xml`, neues Extra `xml`), `canonical_hash` und der
  Profil-Fingerprint von `auditcore_price_analysis` nutzen
  `auditcore_common.hashing` (duplicate_functions 7 → 4). Die signierte
  APT-Release-Datei trägt ein `Date`-Feld (RFC 2822, `SOURCE_DATE_EPOCH`
  beachtet); apt meldet nicht mehr „Invalid 'Date' entry“.
- Festlegungen der gemeinsamen Vertragsfälle entschieden (Nutzer, 25.09.2026):
  Ersatzwert „—“, Dateigröße Basis 1024 mit KB/MB und Dezimalkomma, „1.5“ und
  „1.234“ in Beträgen ungültig bzw. mehrdeutig mit Hinweis, höchstens zwei
  Nachkommastellen bei Beträgen (de), Anzeige-Zeitzone Europe/Berlin
  (`contracts/common-cases/decisions.json`: Status „festgelegt (Nutzer
  2026-09-25)“, `DECISIONS.md`). Verträge `parse-number`, `empty-value`,
  `format-date`, `format-filesize` jetzt `verbindlich`; Rundung von Beträgen
  und Trenner Datum/Zeit bleiben vorläufig.
- Neues Paket `auditcore_bpmn` 0.1.0: BPMN 2.0 mit FlowAudit-Erweiterung
  Schema 1.1 (verbindlich in `docs/bpmn/flowaudit-schema-1.1.md`, XSD im
  Paket), gehärtetes Parsen, Elementmodell, Prüfregeln mit stabilen IDs
  (de/en), Profile je Förderperiode (KA nach Anhang XI VO (EU) 2021/1060 und
  Anhang IV Delegierte VO (EU) Nr. 480/2014 aus den amtlichen Texten),
  Diagrammsammlung mit Speicher-Port, Versions- und Soll/Ist-Vergleich,
  Neutralisieren, Anreichern von Altbeständen, Berichte (Prozesstabelle,
  RCM, Feststellungen, KA-Kategorievorschlag) sowie die legacy-treue
  Übernahme von `bpmn_analyzer.py`, `validate_bpmn_bva` und
  `bpmn_export.py` aus audit_designer (charakterisiert, eine dokumentierte
  Abweichung). `EXPECTED_SOURCES` und `packaging/library-extras.json`
  ergänzt.
- CI-Automatisierung (Rechteinhaber, 25.09.2026): Sammel-Check `ci-ok` als
  Required Check neben `code-quality-gate`, Workflows `autofix` (ruff, ESLint,
  reine Baseline-Absenkungen; Hilfsskript `scripts/ci_baseline_lower_only.py`),
  `update-pr-branches`, `dependabot-automerge` und `nightly` (Vollprüfung mit
  Issue „Nightly rot“), dazu `.github/dependabot.yml` und Auto-Merge im
  Repository. Siehe `docs/deployment/ci-automatisierung.md`.

## 0.3.0

- Helfer-Verträge für App-Repositorys (Nutzerauftrag 25.09.2026, „Frontend-
  inventur im Code einbauen, damit die Fehler immer identifiziert werden“):
  neues Modul `auditcore.tools.helpers`, Befehl `auditcore-helpers`
  (`scan`, `lint`, `contracts`, `check`, `toolchain`, `rules`), gemeinsame
  Vertragsfälle `contracts/common-cases/*.json` (11 Verträge, 165 Fälle,
  JSON-Schema, Festlegungen vorläufig in `DECISIONS.md`), 11 deklarative
  Regeln (u. a. Zahlparser wie `BeleglisteGrid.parseDecimal`, Datum ohne
  Zeitzone, handgebaute €-Formatierung, CSV ohne Formelschutz, 422-Fehlertexte;
  zwei Regeln führen erkannte Helfer isoliert aus), Ratchet gegen
  `.auditcore/helpers-baseline.json`, Action `.github/actions/helper-contracts`,
  Nachtlauf `scripts/helpers_nightly.sh` mit systemd-User-Timer (nicht
  aktiviert). Siehe `docs/quality/helper-contracts.md`.
- Verbindliche Code-Qualitätsmaßstäbe als Ratchet (Rechteinhaber, 25.09.2026):
  neue Module `auditcore.tools.quality.codegate*`, Befehl
  `auditcore-codegate check` bzw. `scripts/verify_code_quality.py`, Baseline
  `quality/baseline.json`, Pflicht-Job `code-quality-gate`, pre-commit-Hook
  und Release-Blocker in `verify_domain_packages.py`/`prepare_library_release.py`.
  Siehe `docs/quality/code-quality.md`.

## 0.2.0

- Pflicht zum fachlichen Rauchtest nach Produktions-Deploys (Rechteinhaber,
  24.09.2026): neues Modul `auditcore.tools.deployer.smoke`, Befehl
  `auditcore-deploy smoke`, Blocker in `auditcore-deploy plan` für jedes
  Ziel außer `internal_test` ohne gültige `functional_smoke`-Fälle, Action
  `.github/actions/functional-smoke`. Health-Endpunkte zählen nicht als
  Rauchtest. Siehe `docs/deployment/functional-smoke.md`.

## 0.1.0

Initial platform: framework-independent core models and reporting function,
policy-aware quality gates, GitHub inventory and consolidation planning,
KIRA/Graphify providers, transactional application migration, Debian builds
and isolated lifecycle validation. Release authorization remains separate from
technical build success; see the platform build report for actual evidence.
