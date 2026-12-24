# @auditcore/bookmarks

## Zweck

Merken mit Stand und Notiz: Einträge einer Anwendung im Browser merken, mit einem Stand und einer Notiz versehen, wiederfinden, exportieren und importieren.

Für Anwendungen, die Wohnungen, Stellen, Verfahren oder Ähnliches auflisten. Das
Paket enthält keinen Serverdienst, keine Anmeldung und keinen Abgleich zwischen
Geräten.

## Installation

Version 0.1.0 ist noch nicht veröffentlicht. Nach dem Release:

```sh
npm install @auditcore/bookmarks
```

Ohne Registry-Zugang der Tarball aus dem GitHub-Release:

```sh
npm install @auditcore/bookmarks@https://github.com/janpow77/auditcore/releases/download/v<release>/auditcore-bookmarks-0.1.0.tgz
```

Seiten ohne Bauwerkzeug kopieren aus `dist/` nur zwei Dateien:
`auditcore-bookmarks.js` und `auditcore-bookmarks.css`. Anleitung mit
Integritätsprüfung:
[frontend-installation.md](../../docs/deployment/frontend-installation.md).
Im Repository gehört das Paket zum npm-Workspace (`npm ci` im Stamm, Bau mit
`npm run build -w @auditcore/bookmarks`).

## Schnellstart

```ts run
import { createBookmarks, createMemoryStore } from '@auditcore/bookmarks'

const bookmarks = createBookmarks({ app: 'beispiel', store: createMemoryStore() })
bookmarks.add({
  id: 'wohnung-101',
  title: 'Drei Zimmer mit Balkon, Musterstadt',
  url: 'https://example.org/wohnung/101',
  source: 'Wohnungen Beispiel',
  deadline: '2027-03-15',
  details: [{ label: 'Zimmer', value: '3' }, { label: 'Warmmiete', value: '940 €' }],
})
bookmarks.setNote('wohnung-101', 'Besichtigung anfragen')
if (!(await bookmarks.flush())) throw new Error('nicht gespeichert')

const check = bookmarks.previewImport(bookmarks.exportJson())
if (!check.ok || check.preview.unchanged.length !== 1) throw new Error('Export nicht lesbar')
```

## Einbindung

### Seite ohne Bauwerkzeug

```html
<link rel="stylesheet" href="/lib/auditcore-bookmarks.css" />
<script src="/lib/auditcore-bookmarks.js" defer></script>
<script src="/seite.js" defer></script>
```

```js
// seite.js
const { createBookmarks, createBrowserStore, mountBookmarkButton, mountBookmarkList } = window.AuditcoreBookmarks
const bookmarks = createBookmarks({ app: 'wohnungen', store: createBrowserStore({ app: 'wohnungen' }) })

mountBookmarkButton(document.querySelector('#merken-101'), { bookmarks, target })
mountBookmarkList(document.querySelector('#merkliste'), { bookmarks })
```

Es genügt `script-src 'self'; style-src 'self'`. Das Paket verwendet keine
Inline-Skripte, keine Stilattribute und kein `innerHTML` und läuft auch mit
`require-trusted-types-for 'script'`. Beide Funktionen geben ein Objekt mit
`destroy()` zurück; vor dem Entfernen des Elements aufrufen.

### React und Next.js

```tsx
'use client'
import { createBookmarks, createBrowserStore, type BookmarkTarget } from '@auditcore/bookmarks'
import { BookmarkButton, BookmarkList } from '@auditcore/bookmarks/react'
import '@auditcore/bookmarks/style.css'

const bookmarks = createBookmarks({ app: 'verfahren', store: createBrowserStore({ app: 'verfahren' }) })

export const Merken = ({ target }: { target: BookmarkTarget }) => <BookmarkButton bookmarks={bookmarks} target={target} />
export const Merkliste = () => <BookmarkList bookmarks={bookmarks} locale="de" />
```

Die Merkliste einmal je Seite anlegen, nicht je Komponente. Auf dem Server
entsteht nur ein leeres Element; der Speicher wird erst im Browser gelesen.
`useBookmarks(bookmarks)` liefert den Stand, z. B. für einen Zähler.

### Fristen als Kalenderdatei

```js
const { calendarText, saveTextFile } = window.AuditcoreBookmarks
const { entries } = bookmarks.getState()
const text = calendarText(entries, false, { app: 'wohnungen', locale: 'de' }) // true: mit Notizen
saveTextFile('fristen.ics', text, 'text/calendar')
```

`messages` nimmt eigene Texte wie bei der Liste, z. B.
`{ deadline: 'Abgabe: {date}' }`. Im Termintitel steht dort der Titel des Eintrags.

### Ältere Merkliste übernehmen

```js
const { readLegacy, saveTextFile } = window.AuditcoreBookmarks
const text = localStorage.getItem('alter-schluessel')
if (text !== null) saveTextFile('alte-merkliste.json', text) // Sicherung vorab

const old = readLegacy(text) // wirft nie; nichts gespeichert ergibt eine leere Liste
if (!old.ok) {
  meldung.textContent = 'Die alte Merkliste ist nicht lesbar. Sie wurde nicht verändert.'
} else {
  const preview = bookmarks.previewLegacy(
    old.items,
    (item) => ({ id: item.key, title: item.name, url: item.link, source: 'Alte Liste' }),
    { mapId: (id) => neueKennungen[id] }, // nur nötig, wenn sich Kennungen geändert haben
  )
  const result = await bookmarks.applyImport(preview, 'new')
}
```

Vorher muss die Merkliste geladen sein (`getState().ready`). Der alte Bestand
wird nur gelesen und bleibt liegen. Der Aufruf ist wiederholbar: Vorhandene
Einträge werden nie ersetzt. Nicht Umrechenbares und Einträge, die auf dieselbe
neue Kennung fallen, stehen in `preview.skipped`. Liegt die Liste nicht ganz
außen, holt sie `readLegacy(text, (data) => data.liste)` heraus.

### Beispielseite

`npm run build` und `npm run demo` in diesem Verzeichnis; die Seite unter
`http://127.0.0.1:5198/` nutzt erfundene Daten und eine strenge
Content-Security-Policy.

## API-Überblick

<!-- api-overview:start (generiert: python scripts/docs/api_overview.py --write) -->
Exporte der Einstiegspunkte aus `package.json#exports` (63):

| Einstieg | Name | Art | Kurzbeschreibung (erste JSDoc-Zeile) | Modul |
|---|---|---|---|---|
| `@auditcore/bookmarks` | `AddResult` | Typ | Ergebnis des Merkens. `omitted` nennt unpassende Nebenangaben, die ganz oder teilweise fehlen. | `target` |
| `@auditcore/bookmarks` | `BookmarkButtonOptions` | Schnittstelle | Einstellungen des Merken-Knopfs. | `dom/button` |
| `@auditcore/bookmarks` | `BookmarkCandidate` | Typ | Eintrag vor der Prüfung; fehlende Angaben werden ergänzt. | `model` |
| `@auditcore/bookmarks` | `BookmarkDetail` | Schnittstelle | Ein Paar der Eckdaten, z. B. „Zimmer“ und „3“; nur Text. | `model` |
| `@auditcore/bookmarks` | `BookmarkEntry` | Schnittstelle | Gemerkter Eintrag. | `model` |
| `@auditcore/bookmarks` | `BookmarkField` | Typ | Feld, an dem die Prüfung gescheitert ist. | `model` |
| `@auditcore/bookmarks` | `BookmarkListOptions` | Schnittstelle | Einstellungen der Merkliste. | `dom/list` |
| `@auditcore/bookmarks` | `BookmarkLocale` | Typ | – | `dates` |
| `@auditcore/bookmarks` | `BookmarkMessageKey` | Typ | Schlüssel der Texte. | `messages` |
| `@auditcore/bookmarks` | `BookmarkMessages` | Typ | Vollständiger Satz Texte. | `messages` |
| `@auditcore/bookmarks` | `BookmarkRefresh` | Typ | Neue Angaben zu einem gemerkten Gegenstand; was fehlt oder leer ist, bleibt wie gemerkt. | `target` |
| `@auditcore/bookmarks` | `BookmarkSort` | Typ | Sortierung: nächste Frist zuerst (abgelaufene und fehlende am Ende) oder zuletzt geändert zuerst. | `view` |
| `@auditcore/bookmarks` | `BookmarkStatus` | Schnittstelle | Stand, den ein Eintrag haben kann; `id` wird gespeichert, `label` angezeigt. | `statuses` |
| `@auditcore/bookmarks` | `BookmarkStore` | Schnittstelle | Austauschbarer Speicher; alle Zugriffe sind asynchron. | `store` |
| `@auditcore/bookmarks` | `BookmarkTarget` | Schnittstelle | Was die Anwendung über einen merkbaren Gegenstand weiß. | `model` |
| `@auditcore/bookmarks` | `BookmarkTextOptions` | Schnittstelle | Sprache und einzelne eigene Texte der Oberfläche. | `messages` |
| `@auditcore/bookmarks` | `Bookmarks` | Schnittstelle | Merkliste einer Seite; je Seite genügt eine. | `types` |
| `@auditcore/bookmarks` | `BookmarksOptions` | Schnittstelle | Einstellungen der Merkliste. | `types` |
| `@auditcore/bookmarks` | `BookmarksState` | Schnittstelle | Unveränderlicher Stand der Merkliste; gleiche Referenz bis zur nächsten Änderung. | `types` |
| `@auditcore/bookmarks` | `BrowserStoreOptions` | Schnittstelle | Einstellungen des Browserspeichers. | `browserStore` |
| `@auditcore/bookmarks` | `CalendarTextOptions` | Schnittstelle | Kennung der Anwendung, Sprache und eigene Texte der Kalenderdatei. | `dom/calendarDialog` |
| `@auditcore/bookmarks` | `DEFAULT_STATUSES` | Konstante | Voreingestellte Stände: interessant, in Arbeit, erledigt, verworfen. | `statuses` |
| `@auditcore/bookmarks` | `DETAIL_LIMITS` | Konstante | Grenzen der Eckdaten: Anzahl der Paare und Zeichen je Bezeichnung und Wert. | `model` |
| `@auditcore/bookmarks` | `EXPORT_FORMAT` | Konstante | Kennzeichen der Exportdatei. | `transfer` |
| `@auditcore/bookmarks` | `EntrySaveState` | Typ | Speicherstand eines Eintrags. | `entrySync` |
| `@auditcore/bookmarks` | `EntryStatus` | Schnittstelle | Speicherstand und mögliche fremde Fassung eines Eintrags. | `types` |
| `@auditcore/bookmarks` | `IMPORT_LIMITS` | Konstante | Grenzen einer Importdatei. | `transfer` |
| `@auditcore/bookmarks` | `ImportCheck` | Typ | Ergebnis der Dateiprüfung. | `transfer` |
| `@auditcore/bookmarks` | `ImportMode` | Typ | `new` übernimmt nur neue Einträge, `replace` ersetzt zusätzlich abweichende. | `types` |
| `@auditcore/bookmarks` | `ImportPreview` | Schnittstelle | Vergleich mit dem Bestand; ändert nichts. | `transfer` |
| `@auditcore/bookmarks` | `ImportRejection` | Typ | Grund, aus dem eine Datei als Ganzes abgelehnt wird. | `transfer` |
| `@auditcore/bookmarks` | `ImportResult` | Schnittstelle | Ergebnis der Übernahme; `failed` wurde nicht übernommen und ist unverändert. | `types` |
| `@auditcore/bookmarks` | `LIMITS` | Konstante | Höchstlängen in Zeichen; gelten für Speicher, Import und Oberfläche. | `model` |
| `@auditcore/bookmarks` | `LegacyConverter` | Typ | Rechnet einen Eintrag der alten Liste um; `null`, wenn er nicht übernommen werden kann. | `legacy` |
| `@auditcore/bookmarks` | `LegacyOptions` | Schnittstelle | Zusätzliche Angaben zur Übernahme. | `legacy` |
| `@auditcore/bookmarks` | `LegacyRead` | Typ | Gelesene alte Liste oder der Grund, aus dem sie nicht lesbar ist. | `legacy` |
| `@auditcore/bookmarks` | `LoadResult` | Schnittstelle | Ergebnis des Ladens. Lesbare Einträge kommen auch dann, wenn andere beschädigt sind. | `store` |
| `@auditcore/bookmarks` | `MemoryBackend` | Schnittstelle | Gemeinsamer Arbeitsspeicher; jede Verbindung verhält sich wie ein eigenes Fenster. | `memoryStore` |
| `@auditcore/bookmarks` | `Mounted` | Schnittstelle | Eingehängter Teil der Oberfläche. | `dom/button` |
| `@auditcore/bookmarks` | `MountedButton` | Schnittstelle | Eingehängter Merken-Knopf. | `dom/button` |
| `@auditcore/bookmarks` | `SCHEMA_VERSION` | Konstante | Fassung des Datenmodells in Speicher und Exportdatei. | `model` |
| `@auditcore/bookmarks` | `SaveSummary` | Schnittstelle | Gesamter Speicherstand; `code` nennt den Grund bei `failed`. | `types` |
| `@auditcore/bookmarks` | `SetAsideItem` | Schnittstelle | Beiseitegelegter, nicht lesbarer Inhalt im Original. | `store` |
| `@auditcore/bookmarks` | `SkippedEntry` | Schnittstelle | Ausgelassener Eintrag: Position (ab 1), Titel soweit lesbar, Grund. | `transfer` |
| `@auditcore/bookmarks` | `StoreChange` | Typ | Änderung von außen: ein Eintrag (gelöscht = `null`) oder „alles neu laden“. | `store` |
| `@auditcore/bookmarks` | `StoreFailure` | Typ | Grund, aus dem ein Speicher nicht lesen oder schreiben konnte. `newer`: Der Inhalt stammt aus einer neueren Fassung dieses Bausteins und bleibt unberührt. | `store` |
| `@auditcore/bookmarks` | `StoreIssue` | Schnittstelle | Hinweis beim Laden; `count` = betroffene Einträge. | `store` |
| `@auditcore/bookmarks` | `TargetField` | Typ | Feld einer Angabe der Anwendung. | `target` |
| `@auditcore/bookmarks` | `WriteResult` | Typ | Ergebnis eines Schreibzugriffs. Bei `conflict` steht in `current` der gespeicherte Eintrag. | `store` |
| `@auditcore/bookmarks` | `calendarText` | Funktion | Fristen als Text einer `.ics`-Datei; Notizen nur mit `notes: true`. | `dom/calendarDialog` |
| `@auditcore/bookmarks` | `createBookmarks` | Funktion | Legt eine Merkliste an. Gelesen wird erst mit `start()`; die Oberfläche ruft das selbst auf. | `bookmarks` |
| `@auditcore/bookmarks` | `createBrowserStore` | Funktion | Merkliste im `localStorage` dieses Browsers; gilt je Gerät, Browser und Adresse. | `browserStore` |
| `@auditcore/bookmarks` | `createMemoryBackend` | Funktion | Arbeitsspeicher für Tests und Vorschauen; nach dem Neuladen ist er leer. | `memoryStore` |
| `@auditcore/bookmarks` | `createMemoryStore` | Funktion | Einzelner Speicher im Arbeitsspeicher. | `memoryStore` |
| `@auditcore/bookmarks` | `messagesDe` | Konstante | Deutsche Texte; `{name}` sind Platzhalter. | `messages` |
| `@auditcore/bookmarks` | `messagesEn` | Konstante | Englische Texte. | `messages` |
| `@auditcore/bookmarks` | `mountBookmarkButton` | Funktion | Hängt den Knopf „Merken“ in `host` ein. | `dom/button` |
| `@auditcore/bookmarks` | `mountBookmarkList` | Funktion | Hängt die Merkliste in `host` ein. | `dom/list` |
| `@auditcore/bookmarks` | `readLegacy` | Funktion | Liest eine alte Liste aus gespeichertem Text und wirft nie. `null` (nichts gespeichert) ergibt eine leere Liste. | `legacy` |
| `@auditcore/bookmarks` | `saveTextFile` | Funktion | Bietet Text als Datei zum Speichern an, z. B. zur Sicherung einer alten Merkliste. | `dom/download` |
| `@auditcore/bookmarks/react` | `BookmarkButton` | Funktion | Knopf „Merken“; Texte und Sprache gelten ab dem Einhängen. | `react` |
| `@auditcore/bookmarks/react` | `BookmarkList` | Funktion | Merkliste; Texte, Sprache und Anfangssortierung gelten ab dem Einhängen. | `react` |
| `@auditcore/bookmarks/react` | `useBookmarks` | Funktion | Aktueller Stand der Merkliste, z. B. für einen Zähler. | `react` |
<!-- api-overview:end -->

## Konfiguration

- **Stände:** `statuses: [{ id, label }]` in `createBookmarks`; der erste gilt
  für neue Einträge. Voreinstellung: interessant, in Arbeit, erledigt,
  verworfen. Unbekannte Stände bleiben gespeichert und werden als solche
  angezeigt.
- **Texte:** `locale: 'de' | 'en'` und `messages` für einzelne eigene Texte;
  alle Schlüssel stehen in `messagesDe`.
- **Farben:** die Variablen `--fa-…` aus `@auditcore/ui-core`, z. B.
  `--fa-color-accent`. Dunkel folgt dem System oder `data-fa-theme="dark"`.
- **Unpassende Angaben:** `add` wirft nicht. Eine unpassende Frist, Quelle, Art
  oder überzählige Eckdaten fehlen dann und stehen in `omitted`; nur ohne
  Kennung, Titel oder gültige Adresse wird nichts gemerkt (`ok: false`). Der
  Knopf zeigt beides an.
- **Art:** `kind`, z. B. „Wohnung“ oder „Stelle“. Kommt mehr als eine Art vor,
  zeigt die Liste einen Filter dafür.
- **Kalender:** Die Liste speichert die Fristen der gerade angezeigten Einträge
  als `.ics`-Datei mit ganztägigen Terminen. Notizen kommen nur auf
  ausdrückliche Wahl hinein. Ein eigener Aufruf steht unter „Fristen als
  Kalenderdatei“.
- **Eckdaten:** `details` nimmt höchstens 12 Paare aus Bezeichnung (100 Zeichen)
  und Wert (500 Zeichen) auf, nur Text, jede Bezeichnung einmal. Sie halten den
  Eintrag verständlich, wenn die Ursprungsseite verschwindet, und zählen bei
  Suche, Export und Vergleich mit.
- **Angaben auffrischen:** `bookmarks.refreshTarget({ id, … })`, wenn die
  Anwendung neue Angaben hat; sonst gilt der Stand beim Merken. Leeres,
  Fehlendes und Unpassendes ersetzt nie Vorhandenes. Eckdaten werden nach Bezeichnung
  zusammengeführt; neue kommen hinzu, solange Platz ist. Eine weggefallene Frist
  löscht nur `refreshTarget({ id }, { removeDeadline: true })`.
- **Quelle verschwunden:** `bookmarks.markUnavailable(id, 'JJJJ-MM-TT')`
  kennzeichnet den Eintrag sichtbar mit Datum (ohne Angabe: heute),
  `markAvailable(id)` hebt das auf. Gelöscht wird nichts.
- **Breite:** Ab 700 px Breite der Liste stehen Stand, Notiz und Entfernen
  nebeneinander, darunter untereinander.

### Speicher

| Umsetzung | Verwendung |
|---|---|
| `createBrowserStore({ app })` | `localStorage`, ein Schlüssel je Eintrag; gilt je Gerät, Browser und Adresse |
| `createMemoryStore()`, `createMemoryBackend()` | Tests; `connect()` steht für ein Fenster |

Ein eigener Speicher erfüllt `BookmarkStore`. Für einen späteren Serverdienst
gilt derselbe Vertrag; er ist hier beschrieben und mit einem nachgebildeten
Dienst geprüft (`test/fakeServer.ts`), aber nicht umgesetzt:

- Jeder Eintrag hat eine Fassungsnummer, die der Speicher vergibt und die mit
  jedem Schreiben steigt. Auch ein nach dem Löschen neu angelegter Eintrag
  erhält eine höhere Nummer als jede frühere dieser Kennung.
- `save` und `remove` nennen die erwartete Fassung. Passt sie nicht, antwortet
  der Speicher mit `conflict` und dem gespeicherten Eintrag und ändert nichts.
- `observe` meldet Änderungen anderer Fenster. Verspätete Meldungen schaden
  nicht: Passt eine nicht zur bekannten Fassung, wird neu geladen.
- `load` nennt vorhandene, aber nicht lesbare Einträge in `unreadable`, damit
  sie nicht als gelöscht gelten.
- Jeder gelieferte Eintrag wird geprüft. Ungültiges, etwa eine
  `javascript:`-Adresse, wird nicht angezeigt und als beschädigt gemeldet.
- Fehler kommen als `full`, `blocked`, `newer`, `corrupt` oder `unavailable`.

### Was bei Problemen geschieht

- **Speicher voll, gesperrt oder nicht erreichbar:** Der Eintrag bleibt in der
  Anzeige, der Grund steht daneben, „Erneut speichern“ wiederholt den Versuch.
  Vor dem Verlassen der Seite fragt der Browser nach.
- **Beschädigter Eintrag:** Er wird unter einem eigenen Schlüssel aufgehoben
  und lässt sich als Datei sichern; die übrigen Einträge bleiben nutzbar. Nach
  dem Sichern lässt sich der Hinweis schließen, der Inhalt bleibt unter
  `auditcore-bookmarks:<app>:aside:…` liegen.
- **Eintrag aus einer neueren Programmfassung:** Er bleibt unverändert. Eine
  offene Notiz bleibt stehen und wird als nicht gespeichert gemeldet.
- **Zwei Fenster ändern denselben Eintrag:** Was sich nicht widerspricht, etwa
  die Notiz hier und die Frist dort, wird zusammengeführt. Haben beide Stand
  oder Notiz verschieden geändert oder hat eines gelöscht, werden beide
  Fassungen angezeigt; gespeichert wird erst nach der Entscheidung.
- **Import:** höchstens 20 MB und 20 000 Einträge, jede Angabe geprüft.
  Abweichende Einträge lassen sich nur ersetzen, wenn jeder Eintrag der Datei
  lesbar ist. Der Import löscht nie vorhandene Einträge.

Grenze: Löscht ein Fenster einen Eintrag im selben Augenblick, in dem ein
anderes ihn speichert, gilt das Löschen; „Rückgängig“ gibt es nur im löschenden
Fenster und bis zum Neuladen der Seite.

## Herkunft und Charakterisierung

Neu entwickelt, kein übernommener Code. Farben, Symbole und kleine Hilfen
stammen aus `@auditcore/ui-core` und `@auditcore/common`. Geprüft mit Vitest
(Kern, Speichervertrag, Import, zwei Fenster, Oberfläche, React) und mit
Playwright samt axe in Chromium (`npm run test:e2e`, nach dem Bau).

## Abhängigkeiten

Keine Laufzeitabhängigkeiten: Die benutzten Teile von `@auditcore/ui-core` und
`@auditcore/common` werden beim Bau aufgenommen. Nur für
`@auditcore/bookmarks/react` ist `react` (`^18.3.0 || ^19.0.0`) nötig, als
optionale Peer-Abhängigkeit.

## Sicherheit und Datenschutz

Kein Netzwerkzugriff. Notizen liegen unverschlüsselt im `localStorage` und sind
für jedes Skript derselben Adresse und jede Person mit Zugang zum
Browserprofil lesbar; vertrauliche Angaben gehören nicht hinein. Inhalte werden
nur als Text ausgegeben, Adressen nur mit http oder https angenommen.

## Lizenz und Herkunftsnachweis

MIT-Lizenz gemäß [`LICENSE`](LICENSE). Kein fremder Code.

## Änderungen

Alle Änderungen sind im [Changelog](CHANGELOG.md) verzeichnet.
