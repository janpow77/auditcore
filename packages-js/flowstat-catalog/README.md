# @auditcore/flowstat-catalog

## Zweck

Gemeinsame Beschreibung der 91 FlowStat-Bausteine für TypeScript, mit denselben Daten und derselben Zuordnung wie `auditcore_flowstat_catalog`.

Für Oberflächen, die FlowStat-Bausteine anzeigen. Das Paket enthält keine
Komponenten und keine Symbole. Ob ein Baustein ausführbar ist, entscheidet die
Anwendung.

## Installation

Version 0.1.1 ist noch nicht veröffentlicht. Nach dem Release:

```sh
npm install @auditcore/flowstat-catalog@0.1.1
```

Ohne Registry-Zugang der Tarball aus dem GitHub-Release:

```sh
npm install @auditcore/flowstat-catalog@https://github.com/janpow77/auditcore/releases/download/v<release>/auditcore-flowstat-catalog-0.1.1.tgz
```

Anleitung mit Integritätsprüfung:
[frontend-installation.md](../../docs/deployment/frontend-installation.md).
Im Repository gehört das Paket zum npm-Workspace (`npm ci` im Stamm, Bau mit
`npm run build -w @auditcore/flowstat-catalog`).

## Schnellstart

```ts run
import { blockIdsForNode, findBlock, loadCatalog } from '@auditcore/flowstat-catalog'

const [id] = blockIdsForNode('sampling', { method: 'MUS' })
const block = id === undefined ? undefined : findBlock(id)
if (block?.symbol === undefined) throw new Error('Baustein fehlt')

const family = loadCatalog().families.find((entry) => entry.id === block.family)
console.log(block.name, block.symbol, family?.color)

// Mehrere Kennungen: Die Art wird geteilt und die Parameter entscheiden nicht.
if (blockIdsForNode('ml').length !== 6) throw new Error('unerwartet eindeutig')
```

## Unternehmensrecherche

Bei `company_research` ordnet der Katalog `modus: "nachrecherche"` der
Branchenrecherche zu, `"bestand"` dem Eingrenzen einer Firmentabelle und
`"monitor"` der Branchenbeobachtung. Andere oder fehlende Werte führen
weiterhin zu `company_check`. Das gilt auch für die gespeicherten
Rechercheergebnisse im Portal. Die Zuordnung führt keine Suche aus.

Für die Anzeige behandelt der Katalog Groß- und Kleinschreibung bei Varianten
gleich. So führt auch `MONITOR` zur Branchenbeobachtung. Der Designer verlangt
bei der Ausführung `monitor`. Bei einem Fremdimport muss die Anwendung die
gespeicherten Parameter vor dem Start prüfen.

## Einbindung

Reines ES-Modul ohne DOM und ohne Framework, nutzbar aus Vue, React und Node.
`symbol` ist ein Lucide-Name in Kleinschreibung mit Bindestrichen; alle Namen
gibt es in `lucide-react` 1.73.0 und `lucide-vue-next` 1.0.0.

## API-Überblick

<!-- api-overview:start (generiert: python scripts/docs/api_overview.py --write) -->
Exporte der Einstiegspunkte aus `package.json#exports` (14):

| Einstieg | Name | Art | Kurzbeschreibung (erste JSDoc-Zeile) | Modul |
|---|---|---|---|---|
| `@auditcore/flowstat-catalog` | `Block` | Schnittstelle | Ein Baustein. | `types` |
| `@auditcore/flowstat-catalog` | `Catalog` | Schnittstelle | Die vollständige Bausteinbeschreibung. | `types` |
| `@auditcore/flowstat-catalog` | `Family` | Schnittstelle | Farbfamilie eines Bausteins. | `types` |
| `@auditcore/flowstat-catalog` | `Field` | Schnittstelle | Parameter eines Bausteins; `variants` beschränkt ihn auf diese Varianten seiner Arten. | `types` |
| `@auditcore/flowstat-catalog` | `FieldOption` | Schnittstelle | Wählbarer Wert eines `enum`-Felds. | `types` |
| `@auditcore/flowstat-catalog` | `FieldType` | Typ | – | `types` |
| `@auditcore/flowstat-catalog` | `Group` | Schnittstelle | Abschnitt der Bausteinauswahl, in Anzeigereihenfolge. | `types` |
| `@auditcore/flowstat-catalog` | `Help` | Schnittstelle | Kurze Hinweise zur Verwendung. | `types` |
| `@auditcore/flowstat-catalog` | `KindRef` | Schnittstelle | Gespeicherte Art; geteilte Arten sind über Variante oder Parameter eingegrenzt. | `types` |
| `@auditcore/flowstat-catalog` | `OpenPart` | Typ | Teile eines Bausteins, die fehlen oder unvollständig sind. | `types` |
| `@auditcore/flowstat-catalog` | `blockIdsForNode` | Funktion | Kennungen der Bausteine, die einen gespeicherten Knoten beschreiben. | `index` |
| `@auditcore/flowstat-catalog` | `fieldLabel` | Funktion | Eindeutige Feldbezeichnung für eine Art oder über den gesamten Katalog. | `index` |
| `@auditcore/flowstat-catalog` | `findBlock` | Funktion | Baustein mit dieser Kennung oder `undefined`. | `index` |
| `@auditcore/flowstat-catalog` | `loadCatalog` | Funktion | Vollständiger Katalog; jeder Aufruf liefert eine unabhängige Kopie. | `index` |
<!-- api-overview:end -->

## Konfiguration

Keine. Aufbau der Daten, Regeln der Zuordnung und offene Angaben beschreibt die
[README des Python-Pakets](../../packages/auditcore_flowstat_catalog/README.md#aufbau-der-daten).

## Herkunft und Charakterisierung

Der Katalog steht nur im Python-Paket; Vite bündelt die Datei beim Bau. Die
Tests vergleichen die Daten mit dieser Datei und prüfen die Zuordnung mit
denselben Fällen wie Python
(`packages/auditcore_flowstat_catalog/tests/fixtures/resolution.json`).
Katalogänderungen brauchen in beiden Paketen dieselbe Version.

## Abhängigkeiten

Keine Laufzeit- und keine Peer-Abhängigkeiten.

## Sicherheit und Datenschutz

Kein Netzwerkzugriff, keine HTML-Ausgabe, keine gespeicherten Daten. Alle Texte
sind reiner Text.

## Lizenz und Herkunftsnachweis

MIT-Lizenz gemäß [`LICENSE`](LICENSE). Herkunftsangaben im
[Python-Paket](../../packages/auditcore_flowstat_catalog/provenance.json).

## Änderungen

Alle Änderungen sind im [Changelog](CHANGELOG.md) verzeichnet.
