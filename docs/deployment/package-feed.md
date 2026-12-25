# Öffentliche Preview-Paketquelle verwenden

**Aktuell: [Pre-release v0.23.1](https://github.com/janpow77/auditcore/releases/tag/v0.23.1)**
mit 39 Python-Bibliotheken, 12 npm-Paketen und 260 Release-Dateien mit signierten Prüfsummen.
Neu ist allein `auditcore_company_branch_research` 0.3.0 → 0.3.1: Kommt eine
Trefferart in mehreren Stärken vor, zählt immer die höchste. Bisher konnten
Punkte und Reihenfolge der Kandidaten bei gleichen Daten von Lauf zu Lauf
abweichen. Die Methode `belegstaerke` trägt deshalb die Fassung 1.2.

Alle übrigen 38 Python-Bibliotheken und alle 12 npm-Pakete sind gegenüber
v0.23.0 unverändert; ihre Wheels, Debian-Pakete und npm-Tarballs sind
bytegleich, die SDists nur inhaltsgleich (Zeitstempel abweichend). Gebaut wurde
aus dem Quellstand von v0.23.0 (Commit `d9070fce`) und diesem einen Paket, mit
setuptools 84.0.0. Der Tag liegt außerhalb von `main`; der Branch
`release/v0.23.1-quellstand` hält ihn erreichbar und darf nicht gelöscht werden.
Neuere Arbeiten auf `main`, etwa `@auditcore/bookmarks`,
`auditcore_flowstat_catalog` und `auditcore_runner` 0.1.31, sind nicht enthalten.

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.23.1/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.23.1/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.23.1/requirements-auditcore_company_branch_research.txt
```

Nach der Veröffentlichung ließ sich `auditcore_company_branch_research` 0.3.1
ohne Anmeldung aus dem öffentlichen Paketindex installieren und bestand die
Funktionsprüfung. Der Workflow `npm-publish` übersprang alle zwölf Pakete.
Der Bibliotheksrelease stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.23.0

**[Pre-release v0.23.0](https://github.com/janpow77/auditcore/releases/tag/v0.23.0)** (25.12.2026)
mit 39 Python-Bibliotheken, 12 npm-Paketen und 260 Release-Dateien mit signierten Prüfsummen.
Neu war allein `auditcore_company_branch_research` 0.2.0 → 0.3.0 (#443): Das
Unterpaket `database` trennt Suche und Firmendatenbank. Die Suche läuft ohne
Firmendatenbank, mit einer auf demselben Rechner oder mit einer im Netz; eigene
Funde und Entscheidungen liegen in einer lokalen SQLite-Datei. Fällt die
Firmendatenbank aus, sucht der Baustein weiter und meldet das. Einen
Datenbestand enthält das Paket nicht. Die bisherigen Funktionen arbeiten
weiterhin ohne Netz und Datenbank.

Alle übrigen 38 Python-Bibliotheken und alle 12 npm-Pakete sind gegenüber
v0.22.0 unverändert; ihre Wheels, Debian-Pakete und npm-Tarballs sind
bytegleich, die SDists nur inhaltsgleich (Zeitstempel abweichend). Gebaut wurde
aus dem Quellstand von v0.22.0 (Commit `50f793d3`) und diesem einen Paket, mit
setuptools 84.0.0. Der Tag liegt außerhalb von `main`; der Branch
`release/v0.23.0-quellstand` hält ihn erreichbar und darf nicht gelöscht werden.
Neuere Arbeiten auf `main`, etwa `@auditcore/bookmarks`,
`auditcore_flowstat_catalog` und `auditcore_runner` 0.1.31, sind nicht enthalten.

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.23.0/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.23.0/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.23.0/requirements-auditcore_company_branch_research.txt
```

Vor der Veröffentlichung bestand am 25.12.2026 die Installationsprüfung der 39
Pakete: Paketbau, selektive pip-Installation mit Funktionsprüfung und
Entfernung, APT-Installation, Upgrade und Entfernung (zusammen 290
Prüfschritte), dazu die PDF-/Excel-Ausgabe. Danach ließ
sich `auditcore_company_branch_research` 0.3.0 ohne Anmeldung aus dem
öffentlichen Paketindex installieren und bestand die Funktionsprüfung. Der
Workflow `npm-publish` übersprang alle zwölf Pakete. Der Bibliotheksrelease
stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.22.0

**[Pre-release v0.22.0](https://github.com/janpow77/auditcore/releases/tag/v0.22.0)** (23.12.2026)
mit 39 Python-Bibliotheken, 12 npm-Paketen und 260 Release-Dateien mit signierten Prüfsummen.
Der Release war der erste seit v0.20.0, der wieder vollständig aus `main` gebaut wurde
(Tag auf `50f793d3`, Release-PR #421).

`@auditcore/common` 0.1.1 → 0.1.2 liest große Tabellen ohne Absturz:
`parseTable` bricht nicht mehr mit `RangeError` ab (bisher ab etwa 130 000
Zeilen, in Safari ab 65 536), `maxRows` begrenzt die Zeilen und meldet die
Kürzung über `totalRows` und `truncated`. Die `Intl`-Formatierer werden
zwischengespeichert; Zahlen, Beträge, Prozent und Datum sind unter Node 20 rund
vier- bis elfmal schneller bei unveränderter Ausgabe (#398).
`@auditcore/ui-core` 0.7.0 → 0.8.0 bringt die Standardbewegungen
`styles/motion.css` mit `animateMove`, `bindGlide`, `holdToConfirm`, `shake`,
`spotlight` und `motionSpeed`, die `prefers-reduced-motion` beachten (#399).
`@auditcore/ui` 0.9.0 bündelt diese Stile in `style.css`; Anwendungen mit
gleichnamigen eigenen Klassen (etwa `.fa-switch`, `.fa-progress-button`) prüfen
ihre Darstellung. Wegen der exakten Bindungen folgen `ui-react` 1.6.1,
`sampling-templates-core` 0.1.17, `sampling-templates-vue` 0.1.20, `layout`
0.1.6, `bpmn-vue` 0.5.6 und `bpmn-react` 0.5.6; `bpmn-editor` 0.1.3 und
`bpmn-flowaudit` 0.5.1 ändern nur die README.

Bei den Python-Paketen verwendet `auditcore_extrapolation` 0.3.2 die amtlichen
Begriffe der DelVO (EU) 2023/67 in der Erläuterung der Auswertung (#374), neu
ist `auditcore_company_branch_research` 0.2.0 (#401, #430), und
`auditcore_runner` 0.1.18 → 0.1.30 ändert Platzvergabe, Nachfrage verlorener
Jobs und Runner-Image (#380, #385, #411, #428, #433). Beim Umstieg von 0.1.18
laufende Plätze einmalig von Hand neu starten und GPU-Aufträge vorher auslaufen
lassen ([`packages/auditcore_runner/docs/webhook.md`](../../packages/auditcore_runner/docs/webhook.md),
Abschnitt „Neue Fassung auf laufende Plätze bringen“). Alle übrigen Python-Bibliotheken erscheinen als
Patch-Version ohne Verhaltensänderung (README, Bindung an
`auditcore_common==0.2.2`). Unverändert sind `auditcore_compute` 0.1.0,
`auditcore_officebank` 0.1.0 und `@auditcore/kanban-core` 0.2.1; ihre Wheels,
Debian-Pakete und npm-Tarballs sind bytegleich zu v0.21.0, die SDists nur
inhaltsgleich (Zeitstempel abweichend).

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.22.0/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.22.0/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
npm install @auditcore/common@0.1.2
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.22.0/requirements-auditcore_runner.txt
```

Vor der Veröffentlichung bestand in der Nacht zum 23.12.2026 die
Installationsprüfung der 39 Pakete: Paketbau, selektive pip-Installation mit
Funktionsprüfung und Entfernung, APT-Installation, Upgrade und Entfernung
(zusammen 290 Prüfschritte). Die Signatur der hochgeladenen SHA256SUMS mit dem
Release-Schlüssel ist gültig, alle Prüfsummen passen. Veröffentlicht
am 23.12.2026: Die Workflows `package-index` und `npm-publish` liefen grün; alle
zwölf npm-Pakete stehen als `latest` mit der Integrität aus `npm-packages.json`
im Register. Ein anonymer Installationsnachweis gegen den öffentlichen Pfad
liegt für v0.22.0 nicht vor. Der Bibliotheksrelease stellt produktive
Anwendungen nicht automatisch um.

## Historischer Stand v0.21.0

**[Pre-release v0.21.0](https://github.com/janpow77/auditcore/releases/tag/v0.21.0)** (10.12.2026)
mit 38 Python-Bibliotheken, 12 npm-Paketen und 254 Release-Dateien; neu war der
überarbeitete Stichprobenrechner: `@auditcore/sampling-templates-core`
0.1.16 und `@auditcore/sampling-templates-vue` 0.1.19 mit den Begriffen der
DelVO (EU) 2023/67 und der VO (EU) 2021/1060, schrittweiser Führung und
offenen Folgewerten bei unplausiblen Eingaben; Rechenwege unverändert. Dazu
`auditcore_runner` 0.1.18. Gebaut aus dem Quellstand von v0.20.0 (Commit
`a85ed4b8`); der Tag liegt außerhalb von `main`, der Branch
`release/v0.21.0-quellstand` hält ihn erreichbar und darf nicht gelöscht
werden. Der Vorlauf vom 09.12.2026 bestand 283 Prüfschritte; 159 Dateien waren
bytegleich zu v0.20.0. Die npm-Veröffentlichung wurde am 09.12.2026
freigegeben, die Workflows `package-index` und `npm-publish` liefen grün. Ein
anonymer Installationsnachweis gegen den öffentlichen Pfad liegt für v0.21.0
nicht vor.

## Historischer Stand v0.20.0

**[Pre-release v0.20.0](https://github.com/janpow77/auditcore/releases/tag/v0.20.0)** (29.11.2026)
mit der festlegbaren Bereinigung in „PDF schwärzen“ (`sanitize`):
`@auditcore/ui-core` 0.7.0, `@auditcore/ui` 0.8.0 und `@auditcore/ui-react`
1.6.0. Ist der Wert gesetzt, ist das Häkchen „Bereinigen“ gesperrt; als
HTML-Attribut schaltet nur `"false"` die Bereinigung ab. Neu im Controller ist
`fixSanitize`, `RedactionData` hat das Pflichtfeld `sanitizeFixed`. Dazu
`auditcore_runner` 0.1.13; `@auditcore/bpmn-vue` 0.5.5, `@auditcore/bpmn-react`
0.5.5, `@auditcore/layout` 0.1.5 und `@auditcore/sampling-templates-vue` 0.1.15
zogen nur Bindungen und Versionsbereiche nach. Bei allen übrigen Paketen waren
Wheels, Debian-Pakete und npm-Tarballs gegenüber v0.19.0 bytegleich. Die
Workflows `package-index` und `npm-publish` liefen grün.

## Historischer Stand v0.19.0

**[Pre-release v0.19.0](https://github.com/janpow77/auditcore/releases/tag/v0.19.0)** (26.11.2026)
mit Datei und Startwerten für „PDF schwärzen“ (`file`, `filename`, `terms`,
`patterns`): `@auditcore/ui-core` 0.6.0, `@auditcore/ui` 0.7.0 und
`@auditcore/ui-react` 1.5.0. Ändern sich die Kriterien, während ein Plan
vorliegt oder eine Suche läuft, verfällt der Plan mit Hinweis; während des
Schwärzens und im Ergebnis werden neue Vorgaben nur vorgemerkt. Der
Datenschutz-Assistent zeigt seine Prüfpunkte als Baum. Dazu `auditcore_runner`
0.1.12; `@auditcore/bpmn-vue` 0.5.4, `@auditcore/bpmn-react` 0.5.4,
`@auditcore/layout` 0.1.4 und `@auditcore/sampling-templates-vue` 0.1.14 zogen
nur die Bindungen nach. Der als v0.18.1 vorbereitete Stand erschien nicht eigens; ui-core
0.5.1, ui 0.6.1 und ui-react 1.4.1 gibt es nicht. Bei allen übrigen Paketen
waren Wheels, Debian-Pakete und npm-Tarballs gegenüber v0.18.0 bytegleich. Die
Workflows `package-index` und `npm-publish` liefen grün.

## Historischer Stand v0.18.0

**[Pre-release v0.18.0](https://github.com/janpow77/auditcore/releases/tag/v0.18.0)** (25.11.2026)
mit „PDF schwärzen“ als Oberfläche und REST-Vertrag: `auditcore_pdf` 0.3.0 mit
`auditcore_pdf.web` (Vertrag `pdf_redaction/1`) sowie `@auditcore/ui-core`
0.5.0, `@auditcore/ui` 0.6.0 und `@auditcore/ui-react` 1.4.0.
`auditcore_identifiers` 0.3.1 zählt in `POST /check/batch` nur Zeilen mit
geprüfter Prüfziffer als `valid`; `auditcore_extrapolation` 0.3.1 schreibt die
Restfehlerquote auf Wunsch (`residual`) in den Export. Dazu
`auditcore_documents` 0.5.2, `auditcore_dummybundle` 0.3.1 und
`auditcore_runner` 0.1.11; `@auditcore/bpmn-vue` 0.5.3, `@auditcore/bpmn-react`
0.5.3, `@auditcore/layout` 0.1.3 und `@auditcore/sampling-templates-vue` 0.1.13
ziehen nur die Bindungen nach. Hinweis für Nutzer von `auditcore_pdf` 0.2.0:
`Selection.from_dict` prüft Wahrheitswerte und `rect` streng. Bei allen
übrigen Paketen waren Wheels, Debian-Pakete und npm-Tarballs gegenüber v0.17.0
bytegleich. Die Workflows `package-index` und `npm-publish` liefen grün.

## Historischer Stand v0.17.0

**[Pre-release v0.17.0](https://github.com/janpow77/auditcore/releases/tag/v0.17.0)** (24.11.2026)
mit strengeren Kennungsprüfungen (`auditcore_identifiers` 0.3.0 mit
Prüfziffernurteil `CheckResult.verdict`), dem Vergabeprofil
`procurement.hvtg 2026.11.1` (`auditcore_procurement` 0.4.0), exakten
Benford-Ziffern (`auditcore_statistics` 0.5.0), korrigierter Hochrechnung
(`auditcore_extrapolation` 0.3.0) und der zweistufigen Schwärzung
`auditcore_pdf.redaction` (`auditcore_pdf` 0.2.0). Dazu `auditcore_documents`
0.5.1, `auditcore_dummybundle` 0.3.0, `auditcore_risk` 0.4.3 und
`auditcore_runner` 0.1.5. Vertragsänderung in `evaluation/1`: Die RER
`not_applicable` trägt die deutsche Begründung, der Vorlagenwortlaut steht in
`not_applicable_template`. `auditcore_dummybundle` 0.3.0 erzeugt aus demselben
Seed andere Daten als 0.2.0. Bei allen übrigen Paketen waren Wheels,
Debian-Pakete und npm-Tarballs gegenüber v0.16.0 bytegleich. Die Workflows `package-index` und `npm-publish` liefen grün.

## Historischer Stand v0.16.0

**[Pre-release v0.16.0](https://github.com/janpow77/auditcore/releases/tag/v0.16.0)** (04.11.2026)
mit 38 Python-Bibliotheken, 12 npm-Paketen und 254 Release-Dateien mit signierten Prüfsummen.
Neu ist allein `auditcore_reportgates` 0.1.0 → 0.2.0: Lesarten für Zahlen im
Fließtext (`ClaimSyntax`, `PointReading`, je Aufruf über
`extract_claims(..., syntax=...)`), Einheit und Fundstelle je Behauptung
(`unit_text`, `unit_inherited`, `token`), Währungsbezug in `scale_of`
(`currency=…`), Gleitkommapuffer in `same_value` (`epsilon=…`) und
Rundungsart in `format_de` (`rounding=…`). Verhaltensänderung ohne neuen
Parameter: Formen wie „10.10“ oder „1.2345“ werden nicht mehr zu 1 bzw. 1234
abgeschnitten, sondern gelten als mehrdeutig.

Alle übrigen 37 Python-Bibliotheken und alle 12 npm-Pakete sind gegenüber
v0.15.0 unverändert; ihre Wheels und Debian-Pakete sind bytegleich, die SDists
inhaltsgleich (nur Zeitstempel abweichend). Gebaut wurde wie bei v0.15.0 mit
setuptools 84.0.0 (der CI-Lock führt inzwischen 84.2.1) und Dateimodus 0644.

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.16.0/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.16.0/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.16.0/requirements-auditcore_reportgates.txt
```

Veröffentlicht am 04.11.2026. Die Workflows `package-index` und `npm-publish`
liefen grün. Ein anonymer Installationsnachweis gegen den öffentlichen Pfad
liegt für v0.16.0 nicht vor. Der Bibliotheksrelease stellt produktive
Anwendungen nicht automatisch um.

## Historischer Stand v0.15.0

**[Pre-release v0.15.0](https://github.com/janpow77/auditcore/releases/tag/v0.15.0)** (04.11.2026)
mit 38 Python-Bibliotheken, 12 npm-Paketen und 254 Release-Dateien mit signierten Prüfsummen.
Neu ist `auditcore_reportgates` 0.1.0: deutsche Zahlen lesen (`read_number`,
`read_cell`; mehrdeutige Formen wie „2.5“ werden nicht geraten), Wertvergleich mit
Drucktoleranz (`same_value`), deutsche Ausgabe (`format_de`), Zahlenbehauptungen
aus Fließtext (`extract_claims`) und Prüfergebnisse mit Freigaberegel (`release`:
ein Fehlschlag wiegt schwerer als „nicht ausgeführt“). Weitere neue Versionen:

- `auditcore_statistics` 0.3.5 → 0.4.0 (Konzentrationsmaße `gini`, `lorenz_curve`,
  `herfindahl_hirschman`, `concentration_ratio`),
- `auditcore_runner` 0.1.1 → 0.1.2,
- `auditcore_llm_client` 0.1.3 → 0.2.0 (neuer Fehlertyp `BackgroundDeferredError`
  für zurückgestellte Hintergrundarbeit, `ClientConfig.work`),
- `auditcore_tyfindings` 0.2.0 → 0.3.0 (Regelwerk `efre.uebersicht_vue` 2026.10.1),
- `auditcore_harvest` 0.1.4 → 0.1.5 (gemeinsamer Abruftakt `SharedRateLimit`),
- nur wegen der exakten Bindung an harvest: `auditcore_funding_sources` 0.1.7,
  `auditcore_geo` 0.3.3, `auditcore_legal_sources` 0.1.7,
  `auditcore_price_sources` 0.1.5, `auditcore_procurement` 0.3.1,
  `auditcore_property_sources` 0.1.5, `auditcore_registry_sources` 0.2.5,
  weitergereicht `auditcore_bpmn` 0.1.4 und `auditcore_risk` 0.4.2.

Die übrigen 23 Python-Bibliotheken und alle 12 npm-Pakete sind gegenüber v0.14.2
unverändert; ihre Wheels und Debian-Pakete sind bytegleich, die SDists
inhaltsgleich. Damit das gilt, liefen die Wheel-Bauten mit setuptools
84.0.0 wie bei v0.14.2 (der CI-Lock führt inzwischen 84.2.1, das nur die Zeile
`Generator` im Wheel ändert) und mit Dateimodus 0644.

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.15.0/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.15.0/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.15.0/requirements-auditcore_reportgates.txt
```

Vor der Veröffentlichung am 04.11.2026 bestanden Paketbau, selektive
pip-Installation mit Funktionsprüfung und Entfernung, APT-Installation, Upgrade
und Entfernung sowie die PDF-/Excel-Ausgabe (298 Prüfschritte); die Prüfsummen
aller 254 hochgeladenen Dateien stimmen mit den lokalen überein. Die Workflows
`package-index` und `npm-publish` liefen grün. Ein anonymer Installationsnachweis
gegen den öffentlichen Pfad liegt für v0.15.0 nicht vor.
Der Bibliotheksrelease stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.14.2

**[Pre-release v0.14.2](https://github.com/janpow77/auditcore/releases/tag/v0.14.2)** (18.10.2026)
mit 37 Python-Bibliotheken, 12 npm-Paketen und 248 Release-Dateien mit signierten Prüfsummen.
Neu ist der überarbeitete Stichprobenrechner in `@auditcore/sampling-templates-core`
0.1.12 und `@auditcore/sampling-templates-vue` 0.1.12 (vorher 0.1.3 und 0.1.4):
Er rechnet wie Microsoft Excel (Sollwerte aus Excel 16, 10.531 Fälle), verwendet
die Begriffe der Delegierten Verordnung (EU) 2023/67 („Signifikanzschwelle“) und
folgt dort, wo die Excel-Vorlage abweicht, den Vorgaben der Kommission
(DelVO (EU) 2023/67, EGESIF_16-0014-01, Rechenbeispiele 7.10.3.x); jede solche
Stelle ist gekennzeichnet. Ungültige Eingaben werden nie wie leere gerechnet,
sondern mit Grund gemeldet. Alle 37 Python-Bibliotheken und die übrigen zehn
npm-Pakete sind gegenüber v0.14.1 unverändert; ihre Wheels, Debian-Pakete und
npm-Tarballs sind bytegleich, die SDists inhaltsgleich (nur die
Archivzeitstempel des Neubaus weichen ab).

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.14.2/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.14.2/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
npm install @auditcore/sampling-templates-vue@0.1.12
# Python-Bibliotheken unverändert, etwa
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.14.2/requirements-auditcore_sampling.txt
```

Vor der Veröffentlichung am 18.10.2026 bestanden Paketbau, selektive
pip-Installation mit Funktionsprüfung und Entfernung, APT-Installation, Upgrade
und Entfernung sowie die PDF-/Excel-Ausgabe (291 Prüfschritte); Prüfsummen und
Signatur der 248 Dateien wurden vor dem Hochladen geprüft. Der Workflow
`npm-publish` hat am selben Tag die beiden Stichprobenpakete auf npmjs.org
veröffentlicht (`latest`); ihre Integrität dort stimmt mit `npm-packages.json`
des Releases überein. Die übrigen npm-Pakete waren bereits vorhanden. Ein
anonymer Installationsnachweis gegen den öffentlichen Pfad liegt für v0.14.2
nicht vor.
Der Bibliotheksrelease stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.14.1

**[Pre-release v0.14.1](https://github.com/janpow77/auditcore/releases/tag/v0.14.1)** (17.10.2026)
mit 37 Python-Bibliotheken, 12 npm-Paketen und 248 Release-Dateien.
Für die 2-%-Schwelle der Fehlerquote gilt der Begriff „Signifikanzschwelle“
(Delegierte Verordnung (EU) 2023/67, Anhang I Nr. 1; VO (EU) 2021/1060,
Anhang XX Nr. 5.9) statt „Wesentlichkeitsschwelle“: `@auditcore/ui-core` 0.4.1,
`@auditcore/ui` 0.5.1, `@auditcore/ui-react` 1.3.1, `auditcore_extrapolation`
0.2.1 und `auditcore_sampling` 0.2.5; nur wegen der exakten Bindungen
`@auditcore/bpmn-vue` 0.5.2, `@auditcore/bpmn-react` 0.5.2 und
`@auditcore/layout` 0.1.2. Bezeichner, Schlüssel und REST-Verträge blieben
unverändert. Geprüft wurden 291 Schritte (Paketbau, pip, APT, PDF-/Excel-Ausgabe).

## Historischer Stand v0.14.0

**[Pre-release v0.14.0](https://github.com/janpow77/auditcore/releases/tag/v0.14.0)** (17.10.2026)
mit 37 Python-Bibliotheken, 12 npm-Paketen und 248 Release-Dateien.
Neu waren der Namensbaukasten für synthetische Firmennamen in
`auditcore_dummygenerator` 0.2.0 und `auditcore_dummybundle` 0.2.0 (gleicher
Startwert ergibt andere Daten als 0.1.0), die Bindungsanhebungen
`auditcore_invoicegenerator` 0.2.5 und `auditcore_invoicesynth` 0.3.1 sowie
erstmals als Tarball `@auditcore/sampling-templates-core` 0.1.3 und
`@auditcore/sampling-templates-vue` 0.1.4. Geprüft wurden 291 Schritte.

## Historischer Stand v0.13.0

**[Pre-release v0.13.0](https://github.com/janpow77/auditcore/releases/tag/v0.13.0)** (13.10.2026)
mit 37 Python-Bibliotheken, 10 npm-Paketen und 246 Release-Dateien.
Neu waren die EU-Schwellenwerte 2014–2027 für alle Vergaberegime in
`auditcore_procurement` 0.3.0 (Profil `procurement.hvtg 2026.10.1`), das Paket
`auditcore_dummybundle` 0.1.0 für zusammenhängende synthetische Testbündel und
– nur wegen der Bindung im Extra `procurement` – `auditcore_risk` 0.4.1.
Geprüft wurden 291 Schritte.

## Historischer Stand v0.12.0

**[Pre-release v0.12.0](https://github.com/janpow77/auditcore/releases/tag/v0.12.0)**
mit 36 Python-Bibliotheken, 10 npm-Paketen und 240 Release-Dateien mit signierten Prüfsummen.
Neu ist der Datenschutz-Assistent: `auditcore_dataprotection` 0.6.0 mit dem
Fragenkatalog 2026.10.3 und dem Regelprofil `auditcore.hdsig_ji` 2026.10.5
sowie die Oberfläche in `@auditcore/ui-core` 0.4.0, `@auditcore/ui` 0.5.0 und
`@auditcore/ui-react` 1.3.0. Ebenfalls neu sind `auditcore_invoicesynth` 0.3.0
und `auditcore_runner` 0.1.1. `@auditcore/bpmn-react` 0.5.1,
`@auditcore/bpmn-vue` 0.5.1 und `@auditcore/layout` 0.1.1 tragen nur die
angehobene Bindung an `ui-core` beziehungsweise `ui`. Alle übrigen Pakete sind
gegenüber v0.11.0 unverändert.

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.12.0/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.12.0/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.12.0/requirements-auditcore_dataprotection.txt
# oder über den Paketindex
python -m pip install auditcore-dataprotection==0.6.0 --index-url https://janpow77.github.io/auditcore/simple/
```

Vor der Veröffentlichung am 12.10.2026 bestanden Paketbau, selektive
pip-Installation mit Funktionsprüfung und Entfernung, APT-Installation, Upgrade
und Entfernung sowie die PDF-/Excel-Ausgabe (284 Prüfschritte); Prüfsummen und
Signatur der 240 Dateien wurden vor dem Hochladen geprüft. Ein anonymer
Installationsnachweis gegen den öffentlichen Pfad liegt für v0.12.0 nicht vor.
Die npm-Tarballs des Releases sind seit dem 12.10.2026 auf npmjs.org
veröffentlicht (Workflow `npm-publish`: acht Pakete veröffentlicht, `common`
0.1.1 und `kanban-core` 0.2.1 waren bereits vorhanden). Seit diesem Tag ist
die Repository-Variable `NPM_PUBLISH_ENABLED` gesetzt; künftige Releases
veröffentlichen ihre npm-Pakete damit ohne manuellen Start.
Der Bibliotheksrelease stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.8.1

**[Pre-release v0.8.1](https://github.com/janpow77/auditcore/releases/tag/v0.8.1)**
mit 35 Python-Bibliotheken, 10 npm-Paketen und 234 Release-Dateien mit signierten Prüfsummen.
Neu ist `auditcore_tyfindings` 0.2.0: Standardprofil `efre.tof_2021_2027`
2026.10.2 mit den deutschen Kategoriebezeichnungen (`kategorie_de`, Fassung der
AKB-Auswertung, fachlich freigegeben am 05.10.2026); Regeln und
Zuordnungsergebnisse sind unverändert.
Die übrigen 34 Python-Bibliotheken und alle npm-Pakete sind gegenüber v0.8.0
unverändert; ihre Wheels, Debian-Pakete und npm-Tarballs sind bytegleich, die
SDists inhaltsgleich (nur die Archivzeitstempel des Neubaus weichen ab, der
Paketindex verlinkt die neueren Dateien). Die npm-Tarballs sind aus dem Stand
von v0.8.0 gebaut, weil seitdem nur eine Entwicklungsabhängigkeit von
`@auditcore/layout` angehoben wurde.

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.8.1/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.8.1/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.8.1/requirements-auditcore_tyfindings.txt
# oder über den Paketindex
python -m pip install auditcore-tyfindings==0.2.0 --index-url https://janpow77.github.io/auditcore/simple/
```

Am 05.10.2026 wurden alle 234 Dateien anonym heruntergeladen und geprüft:
Prüfsummen und Signaturen, pip-Installation aller 35 Pakete über die Hash-Locks
und den Paketindex mit Funktionsprüfung, APT-Installation und Entfernung, die
zehn npm-Tarballs sowie die PDF-/Excel-Ausgabe. Alle zehn npm-Versionen sind
bereits mit identischer Integrität veröffentlicht.
[Öffentlicher Prüfnachweis](../reports/domain-public-installation-v0.8.1.json).
Der Bibliotheksrelease stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.8.0

**[Pre-release v0.8.0](https://github.com/janpow77/auditcore/releases/tag/v0.8.0)**
mit 35 Python-Bibliotheken, 10 npm-Paketen und 234 Release-Dateien mit signierten Prüfsummen.
Neu ist `auditcore_tyfindings` 0.1.0: Zuordnung der Feststellungen der
EFRE-Verwaltungsprüfungen zu den Types of Findings 2021–2027 (Katalog,
Kennziffer- und Formalregeln, versioniertes Profil mit Fingerabdruck).
Die übrigen 34 Python-Bibliotheken und alle npm-Pakete sind gegenüber v0.7.0
unverändert; ihre Wheels, Debian-Pakete und npm-Tarballs sind bytegleich, die
SDists inhaltsgleich (nur die Archivzeitstempel des Neubaus weichen ab, der
Paketindex verlinkt die neueren Dateien).

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.8.0/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.8.0/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.8.0/requirements-auditcore_tyfindings.txt
# oder über den Paketindex
python -m pip install auditcore-tyfindings==0.1.0 --index-url https://janpow77.github.io/auditcore/simple/
```

Am 04.10.2026 wurden alle 234 Dateien anonym heruntergeladen und geprüft:
Prüfsummen und Signaturen, pip-Installation aller 35 Pakete über die Hash-Locks
und den Paketindex mit Funktionsprüfung, APT-Installation und Entfernung, die
zehn npm-Tarballs sowie die PDF-/Excel-Ausgabe. Alle zehn npm-Versionen sind
bereits mit identischer Integrität veröffentlicht.
[Öffentlicher Prüfnachweis](../reports/domain-public-installation-v0.8.0.json).
Der Bibliotheksrelease stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.7.0

**[Pre-release v0.7.0](https://github.com/janpow77/auditcore/releases/tag/v0.7.0)**
mit 34 Python-Bibliotheken, 10 npm-Paketen und 228 Release-Dateien mit signierten Prüfsummen.
Neu ist `auditcore_flow_agent` 0.1.0: dauerhafte Auftragswarteschlange,
atomare Ressourcenvergabe mit Kapazitätsprüfung und überwachte Prozessausführung.
Die übrigen 33 Python-Bibliotheken und alle npm-Pakete sind gegenüber v0.6.0
unverändert; ihre Wheels und npm-Tarballs sind bytegleich, die SDists
inhaltsgleich (nur die Archivzeitstempel des Neubaus weichen ab, der Paketindex
verlinkt die neueren Dateien).

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.7.0/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.7.0/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

```bash
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.7.0/requirements-auditcore_flow_agent.txt
# oder über den Paketindex
python -m pip install auditcore-flow-agent==0.1.0 --index-url https://janpow77.github.io/auditcore/simple/
```

Am 03.10.2026 wurden alle 228 Dateien anonym heruntergeladen und geprüft:
Prüfsummen und Signaturen, pip-Installation aller 34 Pakete über die Hash-Locks
und den Paketindex mit Funktionsprüfung, APT-Installation und Entfernung, die
zehn npm-Tarballs sowie die PDF-/Excel-Ausgabe. Alle zehn npm-Versionen waren
bereits mit identischer Integrität veröffentlicht und wurden übersprungen.
[Öffentlicher Prüfnachweis](../reports/domain-public-installation-v0.7.0.json).
Der Bibliotheksrelease stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.6.0

**[Pre-release v0.6.0](https://github.com/janpow77/auditcore/releases/tag/v0.6.0)**
mit 33 Python-Bibliotheken, 10 npm-Paketen und 222 Release-Dateien mit signierten Prüfsummen.
Compute 0.1.0 ergänzt centgenaue NumPy-/Numba-Rechenkerne und wiederverwendbare
Quoten. Documents 0.5.0 vermeidet wiederholte Aufbereitung innerhalb eines
Prüflaufs und begrenzt parallele OCR-Aufrufe. Risk 0.4.0 wertet vorbereitete
Spalten direkt aus; vorhandene fachliche Profile bleiben unverändert.
[Recherche und Messungen](../performance/compute-review-2026-10-03.md).

Die Versionen und Prüfsummen stehen im
[Release-Manifest](https://github.com/janpow77/auditcore/releases/download/v0.6.0/preview-manifest.json)
und in den signierten
[SHA256SUMS](https://github.com/janpow77/auditcore/releases/download/v0.6.0/SHA256SUMS).
Der bestehende Signaturschlüssel bleibt unverändert:
`E427F95CC37CBFD0876314CA0D1580A6CAE37327`.

Compute und Risk benötigen NumPy. Bei Verwendung der auf auditcore begrenzten
Paketquelle wird diese externe Laufzeitabhängigkeit vorher aus der normalen
Paketquelle installiert. Numba bleibt optional:

```bash
python -m pip install 'numpy>=1.24'
python -m pip install -r https://github.com/janpow77/auditcore/releases/download/v0.6.0/requirements-auditcore_risk.txt
```

Alternativ, nach Installation von NumPy:

```bash
python -m pip install auditcore-risk==0.4.0 --index-url https://janpow77.github.io/auditcore/simple/
```

Die MIT-Provenienz von Checklists, PDF und Privacy ist für den Release geprüft.
PyMuPDF wird nicht mitgeliefert; bei Verwendung des optionalen Extras gelten
weiterhin [AGPL oder die kommerzielle Lizenz von Artifex](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright).

Am 03.10.2026 wurden alle 222 Dateien anonym heruntergeladen und geprüft.
pip-Installation aller 33 Pakete über die Hash-Locks und den Paketindex,
APT-Installation und Entfernung, die zehn npm-Tarballs sowie die PDF-/Excel-Ausgabe
sind erfolgreich geprüft. Alle zehn Registry-Integritäten stimmen mit den
signierten npm-Tarballs überein; `@auditcore/layout` 0.1.0 wurde neu veröffentlicht.
[Öffentlicher Prüfnachweis](../reports/domain-public-installation-v0.6.0.json).
Der Bibliotheksrelease stellt produktive Anwendungen nicht automatisch um.

## Historischer Stand v0.4.2

**[Preview v0.4.2](https://github.com/janpow77/auditcore/releases/tag/v0.4.2)**
mit 27 Python-Distributionen und 9 npm-Paketen (185 Assets). Neu sind
`auditcore_extrapolation` 0.1.0 (Hochrechnung, TER und RER) und
`auditcore_common` 0.2.0 (Modul `rest`), dazu REST-Verträge in documents 0.4.0,
identifiers 0.2.0 und reporting 0.3.0. Alle übrigen Pakete tragen neue Pins
(`auditcore_common==0.2.0`). Erstmals liegen die npm-Pakete `@auditcore/*` als
signierte Tarballs bei.
Downloadpfad `https://github.com/janpow77/auditcore/releases/download/v0.4.2`;
derselbe Signaturschlüssel wie v0.1.0. Pro Paket gibt es `requirements-<paket>.txt`
(hashgebunden, `--no-index`), dazu `requirements-all-locked.txt` und die
Renderer-Locks für invoice (`pdf`) und reporting (`excel`). Am 26.09.2026 wurden
gegen den öffentlichen Pfad anonym geprüft: pip-Installation aller 27 Pakete
(hashgebunden und über den Paketindex) mit Funktionsprüfung, APT-Installation
samt Funktionsprüfung und Entfernung sowie die Installation aller 9 npm-Pakete
aus den Tarball-URLs. [Nachweis](../reports/domain-public-installation-v0.4.2.json),
[npm-Nachweis](../reports/npm-tarball-installation-v0.4.2.json).
Vorgänger v0.4.1: [Nachweis](../reports/domain-public-installation-v0.4.1.json),
v0.4.0: [Nachweis](../reports/domain-public-installation-v0.4.0.json),
v0.3.2: [Nachweis](../reports/domain-public-installation-v0.3.2.json).

Wheels in v0.4.2 (SHA-256):

| Distribution | Version | Wheel-SHA-256 |
|---|---|---|
| `auditcore_auth` | 0.1.1 | `0af1a2a8c27dd4d2847cfb4e90fe4a46c7f0dd2ca96fd5a1bd7e832b77c20f9b` |
| `auditcore_bpmn` | 0.1.2 | `8419ad7f93874999c7ad5038621b08efb36834dc953b88386d98ae60f4e50cba` |
| `auditcore_common` | 0.2.0 | `08971a3a3128c26e6230414ae338e22186e030a0ffe034758f267cae11539456` |
| `auditcore_dataprotection` | 0.5.1 | `9fd7a540b53ee28a44a1edc5093f434a64469697c71f83f9ba577c0bcf10e1da` |
| `auditcore_documents` | 0.4.0 | `d29319749e6c458140bbe153ccaa450eea16ce95c8191f733614db48f952dc2d` |
| `auditcore_dummygenerator` | 0.1.3 | `854afcdf7a14765ddca2acb33226099c223e464c244e6fc05969b3223b8fd457` |
| `auditcore_entity_matching` | 0.2.4 | `a289fdd1132538eb0984793c98260487bfb16795242763e4cba6462dcb90074e` |
| `auditcore_extrapolation` | 0.1.0 | `0ca9a6634ac9392fdb3731a35309e8e381cd21ead763f1b129fbdbb091df7900` |
| `auditcore_funding_sources` | 0.1.5 | `1b8cdbda142afbf2a1dd9a3bf02f304d7016b2afe9205c3355391a0534c145bc` |
| `auditcore_geo` | 0.3.1 | `7d674abef3675cc50326005a30f7341803207b7dae6d91b39c1d935745f75a70` |
| `auditcore_harvest` | 0.1.3 | `b5d08aa53e21f488277bd5df14b9d0df9aa4795b7f3fe6c3650ee0797600adb9` |
| `auditcore_identifiers` | 0.2.0 | `ee7e4df7a64ceb6b047c015bbc7ede2ae6e696cb59bd50f3c3e7ac880be28631` |
| `auditcore_invoicegenerator` | 0.2.3 | `e56c2af581677cf12c4485291e318f13d0d723ed93058ab178ce15ae09cb1f6a` |
| `auditcore_invoicesynth` | 0.2.0 | `e22380b0426655f14b5dc3c02246e4aef658b5ea4936a0a6b1113b2f3966433d` |
| `auditcore_kanban` | 0.1.2 | `569c89f84f4289c9608fef8a4ca821db32596a518881f1bc4feddfd3ea59432d` |
| `auditcore_legal_sources` | 0.1.5 | `f82611b739c226675e5507c67d74c52e58ef2820ee700375bd189b743aa08554` |
| `auditcore_llm_client` | 0.1.2 | `56be64b8d6b5c53bf2a2f3a763bbee8b48ad0e0274677fafca003df960928b1b` |
| `auditcore_market_indicators` | 0.1.3 | `0e359850489db6ed7e284260989527603ebc65f5b2987da6a75572155cd92895` |
| `auditcore_price_analysis` | 0.1.3 | `69423286e560b4d1ce25cb0ade227b803d526ee0db20d825eb19638bbc93b0e2` |
| `auditcore_price_sources` | 0.1.3 | `f48ee1f9dd1ab3dfc283b17e40a0cfc5e76152f496a36c75acb6264796211d74` |
| `auditcore_procurement` | 0.2.4 | `4b2271bf17bdd39955d56091b6cb77e8db275e56f1c8b1bbccd2769b117917e7` |
| `auditcore_property_sources` | 0.1.3 | `afee96064a67d0d786be548ae9d2c19789eaa4f6f9d5d53d335035c8c52dd1dc` |
| `auditcore_registry_sources` | 0.2.3 | `9fba74ab942874128794dcebb396e965cb50ade299b7740866e394f1a19acec6` |
| `auditcore_reporting` | 0.3.0 | `b0058d75d82e5367942ebed8e1381ac994cf8874ad30afee92f511672a8069a2` |
| `auditcore_risk` | 0.3.4 | `811970b803f1609e3e0810d18170428c97d15b9361f0e0cd3487b1c2916c5b69` |
| `auditcore_sampling` | 0.2.3 | `30391db774421c955a200e590efeb22766a1fb1b947dc009df2891d4bc3ae63c` |
| `auditcore_statistics` | 0.3.4 | `7ef4b80d8b006ac820f13baf80e40b3db1cf19600751ee922c9ba3ad5ad80d5a` |

npm-Tarballs in v0.4.2 (`npm-packages.json`; Integrität wie in `package-lock.json`):

| Paket | Version | Datei | SHA-256 | npm-Integrität |
|---|---|---|---|---|
| `@auditcore/bpmn-editor` | 0.1.1 | `auditcore-bpmn-editor-0.1.1.tgz` | `fc0a57099cd162b05ebdfa2fb4cd5a5659175ec4408ee8a7aa1bf7c10f18287f` | `sha512-iuttfny2f7iWGLdtQTv0IzkaCAq+JZC3iB32jkz5OmgAemzLIF0D6lZ/P/wpX4QJ/V68M4O9oHT6d+/oRmIjig==` |
| `@auditcore/bpmn-flowaudit` | 0.2.1 | `auditcore-bpmn-flowaudit-0.2.1.tgz` | `96b218831c4a7dbdf8b402f98102f4f4d604e64d71b32487029e14f7316657ab` | `sha512-TQKFoL56gpzk3hlWb6ttH7s4ZHRwNeks+8WiPHK5JBmQMhtFmL3AUwnB6a5gwadHXEMfBIQLFq5aNaqhkOU26g==` |
| `@auditcore/bpmn-react` | 0.2.1 | `auditcore-bpmn-react-0.2.1.tgz` | `b4f7dc347c9f57733ce4dbbc74a1fb9915511b1fc64e364fd34e00bfb1d06dff` | `sha512-AQ0K1PN+LIAbrXHmnv+/zhFHrZJX7aO0qEkAML1PS7I5r8kNjErAzx2YdmG69X3gAG+U0nnrkgPyQETi9VgDHQ==` |
| `@auditcore/bpmn-vue` | 0.2.1 | `auditcore-bpmn-vue-0.2.1.tgz` | `0df240e60456519d7aa210496c301a6c390637f242ae43288847438f020a13fc` | `sha512-89j+W+h9/uz0yeNJAySgHPPZW2g6Zd0yNBIftRFVqUvsxriwZKMvDaE5kyxMLq4O9dndT1SpcDg84EWQI+PdFA==` |
| `@auditcore/common` | 0.1.1 | `auditcore-common-0.1.1.tgz` | `2d633cf1795faba04f6b385d829751f2999de0f6ad607d722daa812a7871a514` | `sha512-Y+ss0woO3jOB7y91EaU3VmR4oxUDCUDv5h70OwE11PMESD7zG2BzcDb+1zDpnLhrCJZ4mG2qTV7eiZjdRoKpDw==` |
| `@auditcore/kanban-core` | 0.2.1 | `auditcore-kanban-core-0.2.1.tgz` | `fe084d2b267a1953c6227163bc977bbf5185812bde18768c6de4c0ba53d623a2` | `sha512-c9JNSqTAgmLZTDz9OGn4rGziBKHjw7MEOZwQKQJ8qFdIz16W7jC3eRPPzWgeVm085rjALzO9zALC9YXXn+tsxA==` |
| `@auditcore/ui` | 0.3.0 | `auditcore-ui-0.3.0.tgz` | `7c9e40bbfe14340aa99e5a98ed078743cfcfdbb9a3381ad9067ead5b7dd17760` | `sha512-C8JbW7soA9gm7JyXCKo84oFZ0Y8nihfSWb8HLpXybpoE+YONfJsNo11CJ7WkD3mMAH5X4SCZbNh08IVag4fYrg==` |
| `@auditcore/ui-core` | 0.2.0 | `auditcore-ui-core-0.2.0.tgz` | `fba4fc3a10c405044cc471ee48e3add88e19390af7a00a127f83087f4696b24d` | `sha512-iCFk974FY15VTr6Oa1z8Pxgzs9xMcjGKPKLEkXcOQTm29yO+hQuBFCbA5EsboyelUO2jhcOEXFwexdmhwTJ92w==` |
| `@auditcore/ui-react` | 1.1.0 | `auditcore-ui-react-1.1.0.tgz` | `2dc8ea65edb007bd98e25532f160f127e3e005803b69d8582baa5d7182f298a4` | `sha512-aFjq4J/iCr3yzRZ4RU4GXDHU3O2oZKL+BIriR5CIwwxrtGMX7GsvTDuBzfTVvE2zCiV6226wb/ZsTVOZICKwaA==` |

**npm-Pakete (`@auditcore/*`):** Seit v0.4.2 legt
`scripts/prepare_library_release.py` jedes Paket unter `packages-js/` als
`npm pack`-Tarball bei, mit `npm-packages.json` (npm-Integrität `sha512-…`,
SHA-256, vollständige Abhängigkeitshülle) und in `SHA256SUMS` samt Signatur
`SHA256SUMS.asc`. Der Workflow `npm-publish` veröffentlicht nach dem Release
genau diese Tarballs auf npmjs.org (Standardweg `npm install @auditcore/<paket>`,
Einrichtung in [npm-veroeffentlichung.md](npm-veroeffentlichung.md)); die
Tarball-URLs bleiben der Weg für Intranet und Offline-Betrieb.
Installation in Vue-, React- und framework-freien Anwendungen:
[frontend-installation.md](frontend-installation.md).

Zusätzlich gibt es einen Paketindex nach PEP 503 auf GitHub Pages, der die
Release-Dateien aller Versionen mit SHA-256 verlinkt:

```bash
pip install auditcore-geo --index-url https://janpow77.github.io/auditcore/simple/
```

Mit `--index-url` (nicht `--extra-index-url`) besteht kein Risiko, dass ein
gleichnamiges fremdes Paket von PyPI bezogen wird. Die folgenden Abschnitte
beschreiben das Verfahren am Beispiel v0.1.0; für v0.3.0 gelten sie mit dem
neuen Pfad und den Paketnamen des Releases. Vorgänger:
[v0.2.0](https://github.com/janpow77/auditcore/releases/tag/v0.2.0)
([Nachweis](../reports/domain-public-installation-v0.2.0.json)).

Die drei Fachbibliotheken sind eigenständig installierbare Distributionen im
Repository `auditcore`. Anwendungen behalten ihre eigenen Repositories und
deklarieren die benötigte Bibliothek in ihren Requirements oder Debian-Depends.
`auditcore_invoicegenerator` benötigt `auditcore_dummygenerator` transitiv.
Die Plattformwerkzeuge sind keine Laufzeitpflicht dieser Fachbibliotheken.

## Vorbereitung durch Maintainer

Die Vorbereitung veröffentlicht nichts. Sie erfordert einen vollständigen
erfolgreichen Lauf von `scripts/verify_domain_packages.py --apt` einschließlich
selektiver pip-Installation, tatsächlicher Importtests sowie APT-Installation,
Upgrade und Remove. Alte Testbauten mit ungeklärter Lizenz werden abgewiesen.

```bash
python scripts/prepare_library_release.py .auditcore/domain-packages-release \
  --platform-python .auditcore/domain-platform-venv/bin/python \
  --output .auditcore/release-assets-v0.1.0 --version 0.1.0
```

Das Skript verifiziert Nachweis- und Artefakthashes, MIT-Metadaten und den
konkreten Freigabenachweis der beiden übernommenen Generatorquellen. Es kopiert
ausschließlich die explizit geprüften Wheels, SDists und Debian-Revision 1,
die mit den Wheel-Hashes verbundenen validierten SBOMs sowie kleine öffentliche
Debian-Manifeste mit Version, Abhängigkeiten, Lizenz und Hashes ohne lokale Hostpfade,
erzeugt signierte Flat-APT-Indizes, Requirements und `SHA256SUMS` mit
abgetrennter Signatur `SHA256SUMS.asc`. Zusätzlich baut es aus dem committeten
Stand von `packages-js/` jedes npm-Paket (`npm run build`, `npm pack`) und
beschreibt die Tarballs in `npm-packages.json` (siehe
[frontend-installation.md](frontend-installation.md)). Der öffentliche
Signaturschlüssel ist `auditcore-preview-keyring.gpg`; sein Fingerprint steht in
`preview-manifest.json`. Revision 2 dient ausschließlich dem lokalen Upgrade-Test.

Ein dedizierter persistenter Schlüssel entsteht bei Bedarf ausschließlich unter
`.auditcore/release-signing` (Verzeichnisse 0700, reguläre Dateien 0600). Dieser
bereits ignorierte Pfad wird niemals kopiert; bestehende persönliche GPG-Keys
werden nicht verwendet. Der lokale Schlüssel ist ohne interaktive Passphrase
für automatisiertes Signieren angelegt: Zugriffsschutz und gesicherte lokale
Aufbewahrung dieses Verzeichnisses gehören zum Maintainerbetrieb. Nur der
exportierte öffentliche Key gehört zu den Release-Assets. Kein Upload ganzer
`.auditcore`-Verzeichnisse oder Verifikationsprotokolle.

Bei der Vorbereitung in einem Git-Worktree zeigt `--signing-workspace` auf
den Hauptcheckout mit diesem bestehenden dedizierten Schlüssel. Dadurch
bleibt die Signaturidentität erhalten, ohne den privaten Schlüssel in den
Worktree zu kopieren oder dort einen neuen Schlüssel zu erzeugen.

Die [Preview v0.1.0](https://github.com/janpow77/auditcore/releases/tag/v0.1.0)
ist mit 27 Assets veröffentlicht. Der Downloadpfad lautet
`https://github.com/janpow77/auditcore/releases/download/v0.1.0`.
Am 22.09.2026 wurden anonyme pip- und APT-Installationen, echte Funktionsaufrufe
und Entfernung gegen diesen öffentlichen URL erfolgreich ausgeführt,
einschließlich GitHub-Redirects. [Prüfnachweis](../reports/domain-public-installation.json).
Der beigefügte `preview-manifest.json` dokumentiert unverändert den Stand vor Upload;
er ist von diesem tatsächlichen Veröffentlichungsnachweis zu unterscheiden.
Der Release ist eine Bibliotheks-Preview, keine Freigabe einer Fachanwendung.

## pip aus einem eigenen Anwendungsrepository

Die bereitgestellte
[requirements-auditcore_invoicegenerator.txt](https://github.com/janpow77/auditcore/releases/download/v0.1.0/requirements-auditcore_invoicegenerator.txt)
kann in das Anwendungsrepository übernommen werden. Sie enthält
`--no-index`, SHA256-gebundene `--find-links`-URLs auf die einzelnen Wheels und
genau eine fachliche Anforderung:

```text
auditcore_invoicegenerator==0.1.0
```

```bash
curl -fsSLO https://github.com/janpow77/auditcore/releases/download/v0.1.0/requirements-auditcore_invoicegenerator.txt
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-auditcore_invoicegenerator.txt
.venv/bin/python -I -c 'from auditcore_invoicegenerator import InvoiceScenario'
```

Die deklarierte Dummy-Abhängigkeit wird dabei automatisch geladen. Es wird kein
Quellcode in das Anwendungsrepository kopiert. Für alle drei Bibliotheken mit
expliziten Hash-Locks gibt es `requirements-all-locked.txt`; für Dummy und
Reporting jeweils eine eigene selektive Requirements-Datei. Zusätzliche
Anwendungsabhängigkeiten benötigen ihren eigenen Index-/Lockvertrag, da diese
Dateien absichtlich nur die Preview-Wheels anbieten. Eine öffentliche
PyPI-Veröffentlichung wird hier nicht behauptet.

## APT auf Debian mit Python 3.11 oder neuer

Signaturschlüssel-Fingerprint: **`E427F95CC37CBFD0876314CA0D1580A6CAE37327`**.
Die folgenden Schritte wurden gegen die öffentliche Paketquelle geprüft:

```bash
BASE=https://github.com/janpow77/auditcore/releases/download/v0.1.0
curl -fsSL "$BASE/auditcore-preview-keyring.gpg" -o auditcore-preview-keyring.gpg
gpg --show-keys --with-fingerprint auditcore-preview-keyring.gpg
# Fingerprint gegen den separat geprüften Release-Nachweis abgleichen.
sudo install -m 0644 auditcore-preview-keyring.gpg /usr/share/keyrings/auditcore-preview.gpg
echo "deb [signed-by=/usr/share/keyrings/auditcore-preview.gpg] $BASE ./" \
  | sudo tee /etc/apt/sources.list.d/auditcore-preview.list
sudo apt-get update
sudo apt-get install python3-auditcore-invoicegenerator=0.1.0-1
/usr/bin/python3 -I -c 'from auditcore_invoicegenerator import InvoiceScenario'
```

APT installiert die passende Dummy-Abhängigkeit. `Signed-By` begrenzt das
Vertrauen auf diese Paketquelle; `trusted=yes` wird nicht verwendet. Pakete liegen
unter `/usr/lib/python3/dist-packages`; eine gewöhnliche isolierte venv sieht sie
nicht automatisch. Anwendungen wählen entweder pip in ihrer eigenen venv oder
Debian-Systempython mit passenden Paketabhängigkeiten. Auf dem Zielsystem sind
keine Compiler, Poetry, uv, npm, Node-Buildwerkzeuge oder PyPI-Downloads erforderlich.

Jede veröffentlichte Preview-Version behält ihre Artefakte unverändert. Ein Update
erhält einen neuen Releasepfad, neue Prüfnachweise und eine explizit ausgewählte
Version. Diese Flat-APT-Quelle behauptet keinen bereits betriebenen rollenden
Produktionskanal, Backupdienst oder Anwendungsschutz.
