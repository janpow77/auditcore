# auditcore_flowstat_catalog

## Zweck

Gemeinsame Beschreibung der 91 FlowStat-Bausteine: Kennung, Name, Familie, Symbol, 3D-Form, gespeicherte Arten, Hilfe und Felder.

Für Dienste und Oberflächen mit FlowStat-Abläufen. Dieselben Daten liest das
npm-Paket [`@auditcore/flowstat-catalog`](../../packages-js/flowstat-catalog).
Das Paket rechnet nichts. Ob ein Dienst einen Baustein ausführen kann und wie
weit er dort umgesetzt ist, entscheidet und zeigt die Anwendung.

## Installation

Version 0.1.1 ist noch nicht veröffentlicht. Nach dem Release aus dem
Paketindex von auditcore (PEP 503, jede Datei mit SHA-256 verlinkt):

```bash
python -m pip install 'auditcore_flowstat_catalog==0.1.1' \
  --index-url https://janpow77.github.io/auditcore/simple/
```

Hashgebunden in einer `requirements.txt` (Direkt-URL und `sha256` stehen dann im
Index unter `https://janpow77.github.io/auditcore/simple/auditcore-flowstat-catalog/`):

```text
auditcore_flowstat_catalog @ https://github.com/janpow77/auditcore/releases/download/v<release>/auditcore_flowstat_catalog-0.1.1-py3-none-any.whl#sha256=<sha256>
```

Debian/Ubuntu über die signierte APT-Quelle des Releases
([Einrichtung](../../docs/deployment/package-feed.md)):

```bash
sudo apt-get install python3-auditcore-flowstat-catalog
```

Extras: `[dev]` – Test- und Prüfwerkzeuge.

## Schnellstart

```python
from auditcore_flowstat_catalog import block_ids_for_node, find_block

# Ein gespeicherter Knoten behält seine Art; der Katalog nennt den Baustein dazu.
assert block_ids_for_node("sampling", {"method": "MUS"}) == ("mus",)
assert block_ids_for_node("stat_test_t_test") == ("group_tests",)

# Ohne Auswahlparameter ist eine geteilte Art mehrdeutig, eine unbekannte leer.
assert len(block_ids_for_node("ml")) == 6
assert block_ids_for_node("gibt_es_nicht") == ()

baustein = find_block("procurement")
assert baustein is not None
assert baustein["open"] == ["fields", "help"]
```

## API-Überblick

<!-- api-overview:start (generiert: python scripts/docs/api_overview.py --write) -->
Öffentliche Namen aus `auditcore_flowstat_catalog.__all__` (16):

| Name | Art | Kurzbeschreibung (erste Docstring-Zeile) | Modul |
|---|---|---|---|
| `Block` | TypedDict | One block; ``open`` names the parts that are missing or incomplete. | `_types` |
| `Catalog` | TypedDict | The complete block description. | `_types` |
| `Family` | TypedDict | Colour family of a block. | `_types` |
| `Field` | TypedDict | Parameter of a block; ``variants`` limits it to these variants of its kinds. | `_types` |
| `Group` | TypedDict | Section of the block palette, in display order. | `_types` |
| `Help` | TypedDict | Short usage advice. | `_types` |
| `KindRef` | TypedDict | Stored node kind a block stands for, narrowed by variant or parameter if shared. | `_types` |
| `Option` | TypedDict | Selectable value of an ``enum`` field. | `_types` |
| `Step` | Datenklasse | Gespeicherte Art, Status und druckbarer Marker. | `_steps` |
| `block_ids_for_node` | Funktion | Return the ids of the blocks that describe a stored node. | `_access` |
| `complete_trail` | Funktion | Prüft Laufabschluss, Anzahl und Endstände der protokollierten Schritte. | `_steps` |
| `describe_step` | Funktion | Nur bekannte Statuszusätze abtrennen. Eigene Arten enthalten selbst einen Doppelpunkt. | `_steps` |
| `find_block` | Funktion | Return the block with this identifier, or ``None``. | `_access` |
| `load_catalog` | Funktion | Return the complete catalog; every call yields an independent copy. | `_access` |
| `load_schema` | Funktion | Return the JSON schema of the catalog file. | `_access` |
| `status_label` | Funktion | Deutsche Bezeichnung des Lauf- oder Schrittstatus für Berichte. | `_steps` |
<!-- api-overview:end -->

## Aufbau der Daten

Eine Datei, `data/catalog.json`, geprüft gegen `data/catalog-1.schema.json`:

| Teil | Inhalt |
|---|---|
| `families`, `groups` | Farbfamilien mit Farbwert und Abschnitte der Auswahl |
| `shapes` | bekannte 3D-Formen; `symbol` ist ein Lucide-Name |
| `selectors` | je geteilter Art die Parameter, aus denen die Dienste die Variante lesen, in dieser Reihenfolge |
| `listSelectors` | je Art der Parameter mit einer Liste von Varianten, etwa `tests` |
| `blocks` | die Bausteine |

**Arten.** `kinds` nennt die gespeicherten Namen; sie bleiben gültig. Teilen
sich mehrere Bausteine eine Art, grenzt `variants` sie ein (kleingeschriebener
Wert des ersten gesetzten Auswahlparameters) oder `whenParam` (gilt, sobald der
Parameter gesetzt ist). `whenParam` geht vor `variants`, danach folgt der
Baustein ohne Einschränkung. Entscheidet nichts davon, nennt die Auflösung alle
Bausteine der Art. Ein gesetzter Listenparameter ersetzt die Auswahlparameter:
Mit genau einem Eintrag gilt dieser, sonst bleibt der Knoten mehrdeutig.

`sub_kind` kann statt in den Parametern auch am Knoten selbst stehen. Die
Auflösung sieht nur die übergebenen Parameter; der Aufrufer nimmt `sub_kind`
dann mit auf. Eigene Bausteine (`custom:<uuid>`) stehen unter `custom:*`.

**Unternehmensrecherche.** Für `company_research` unterscheidet der Katalog
drei ausdrücklich gespeicherte Werte von `modus`.

| Modus | Baustein |
|---|---|
| `nachrecherche` | `sector_search` – Branchenrecherche |
| `bestand` | `company_filter` – Firmenbestand eingrenzen |
| `monitor` | `sector_monitor` – Branche beobachten |

Ohne Modus und bei anderen Werten bleibt die allgemeine Zuordnung
`company_check` erhalten. Das Portal liest nur einen gespeicherten Stand über
`storage_id`. Der Designer verwendet ohne Modus bei der Ausführung `bestand`.
Für diese Vorgabe kann der Designer vor der Zuordnung `modus` ergänzen.
Der Katalog selbst ändert keine gespeicherten Angaben.

Für die Anzeige behandelt der Katalog Groß- und Kleinschreibung bei Varianten
gleich. So führt auch `MONITOR` zur Branchenbeobachtung. Der Designer verlangt
bei der Ausführung `monitor`. Bei einem Fremdimport muss die Anwendung die
gespeicherten Parameter vor dem Start prüfen.

**Felder.** Aufgenommen sind gemeinsame Felder. Vorgabewerte, Grenzen und
Feldhilfen legt die Anwendung fest.

**Offene Angaben.** `open` nennt je Baustein, was fehlt oder unvollständig ist:
`kinds` (noch keine gespeicherte Art), `fields`, `help`; an einem Feld
`options`. Stand 0.1.1: 4 Bausteine ohne Art, 50 mit offenen Feldern, 19 ohne
Hilfe.

## Profile und Konfiguration

Keine. Der Katalog ist für alle Anwendungen gleich.

## Herkunft und Charakterisierung

Namen, Arten, Varianten und Felder stammen aus den FlowStat-Modulen von
audit_designer und audit-portal (Stände in `provenance.json`); Beschreibungen
und Hilfen sind neu geschrieben. `tests/fixtures/service_kinds.json` hält
103 Arten und 110 Varianten der Dienste fest, dazu unter `storedKinds` sechs
Arten aus der Oberfläche oder älteren Abläufen, die kein Dienst ausführt:
`component`, `custom`, `metanode`, `personnel_costs`, `stat_tests` und
`transform`. Die Tests verlangen, dass jede Variante genau einem Baustein
zugeordnet ist und Katalog und Liste dieselben Arten enthalten.

## Bewusste Verhaltensabweichungen

Die Zuordnung beschreibt gespeicherte Angaben. Die Ausführung bleibt Aufgabe der Anwendung.

## Abhängigkeiten

- Pflicht: nur Python `>=3.11`, keine weiteren Pakete
- Optional: `[dev]` – Test- und Prüfwerkzeuge (pytest, jsonschema, ruff, mypy, build).
- Bewusst keine Abhängigkeit: keine Symbolbibliothek; die Oberfläche löst den
  Lucide-Namen selbst auf.

## Sicherheit und Datenschutz

Kein Netzwerkzugriff, keine personenbezogenen Daten. Gelesen werden nur die
mitgelieferten JSON-Dateien. Eine Zuordnung ist keine Freigabe zur Ausführung;
Parameter prüft weiterhin der Dienst.

## Lizenz und Herkunftsnachweis

MIT-Lizenz gemäß [`LICENSE`](LICENSE) und [`NOTICE`](NOTICE).
Herkunftsnachweis in [`provenance.json`](provenance.json).

## Änderungen

Alle Änderungen sind im [Changelog](CHANGELOG.md) verzeichnet.

## Status im Laufnachweis

`describe_step("custom:abc:cancelled")` liefert die gespeicherte Art
`custom:abc`, den Status `cancelled` und den Marker `[ABGEBROCHEN]`.
Eigene Arten behalten ihren Doppelpunkt. Übernommene Ergebnisse sind als
solche erkennbar. Ein leerer Eintrag hat den Status `unknown`.
