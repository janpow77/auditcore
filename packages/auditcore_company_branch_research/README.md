# auditcore_company_branch_research

## Zweck

Die Bibliothek unterstützt die Suche nach Unternehmen einer Branche.

Sie arbeitet
ohne Netz, Datenbank oder externe KI. Der abrufende Dienst liefert extrahierten HTML-Text,
sichtbaren Browsertext oder strukturierte JSON-LD-Daten. Für Recherchen zu bereits
bekannten Unternehmen und Fördermitteln gibt es separat auditcore_company_research.

## Installation

Lokaler Entwicklungsstand 0.1.3. Das Wheel läuft offline mit Python ab 3.11.

```bash
python -m pip install --no-index auditcore_company_branch_research-0.1.3-py3-none-any.whl
```

Für die Entwicklung im Paketverzeichnis `python -m pip install -e '.[dev]'`
mit Paketindex oder lokalem Wheel-Vorrat ausführen. Für eine bearbeitbare Installation
ohne Netz müssen setuptools ab 83 und wheel bereits installiert sein.
Dann funktioniert `python -m pip install --no-index --no-build-isolation -e .`.

Aktuell nicht veröffentlicht sind der Paketindex (`--index-url https://janpow77.github.io/auditcore/simple/`),
eine Direkt-URL mit `#sha256=` und das APT-Paket `python3-auditcore-company-branch-research`.

## Schnellstart

```python
from auditcore_company_branch_research import Branch, Evidence, assess

profile = Branch(("Biotechnologie", "biotechnology"), ("Handel",), region="DE7")
document = Evidence("https://example.org/forschung", "HTML", "Biotechnologie und Handel")
review = assess(profile, "test-1", [document], region="DE712")
assert review.matches and review.warnings
```

## API-Überblick

<!-- api-overview:start (generiert: python scripts/docs/api_overview.py --write) -->
Öffentliche Namen aus `auditcore_company_branch_research.__all__` (8):

| Name | Art | Kurzbeschreibung (erste Docstring-Zeile) | Modul |
|---|---|---|---|
| `Assessment` | Datenklasse | Ein Prüfergebnis pro Eingabe, auch ohne Treffer. | `core` |
| `Branch` | Datenklasse | Suchprofil mit optionalen WZ-Codes aus einer einzelnen Fassung. | `core` |
| `Evidence` | Datenklasse | Ein Text mit Quelle und Verfahrensangabe, etwa HTML oder Browser. | `core` |
| `Identity` | Datenklasse | Nur Vergleich des Namens und Orts, keine rechtliche Identitätsfeststellung. | `core` |
| `assess` | Funktion | Sichtet auch ausgeschlossene Profile. Der Katalog enthält kompakte Codes einer Fassung. | `core` |
| `identity` | Funktion | Lokaler Wortfolgenvergleich auf bereits extrahiertem Impressumstext. | `core` |
| `matches_term` | Funktion | Prüft eine vollständige Wortfolge mit denselben Grenzen wie assess. | `core` |
| `structured_identity` | Funktion | Vergleicht nur Felder derselben JSON-LD-Entität. Fehlende Felder bleiben offen. | `core` |

Öffentliche Module:

| Modul | Kurzbeschreibung |
|---|---|
| `auditcore_company_branch_research.core` | Regeln für die fachliche Sichtung. Ein Treffer ist keine Aufnahmeentscheidung. |
| `auditcore_company_branch_research.profiles` | Branchenprofile und Offline-Adapter für vorhandene Tabellen. |
<!-- api-overview:end -->

## Profile und Konfiguration

Für Such- und Ausschlussbegriffe sowie Codes Tupel oder Listen übergeben.
Die Funktion `matches_term` wertet ganze Wörter aus. Unterstrich und Bindestrich
trennen Wörter. Ä, Ö, Ü und ß entsprechen ae, oe, ue und ss. Dadurch können
auch unterschiedliche Eigennamen gleich erscheinen.

`region` akzeptiert NUTS-Präfixe wie DE7 und de7*. Die Prüfung ist syntaktisch.
`code_status` meldet compared, not_requested, missing_catalogue, missing_version,
different_version, missing_code, invalid_code, unknown_code oder missing_section.
Eine nicht leere Katalogmenge muss alle Suchcodes enthalten. Der Aufrufer liefert den
zur Profilfassung passenden Katalog. Es erfolgt kein eigener Abgleich mit Destatis.

Alle Zeilen bleiben in der Prüfung. Gebietscodes werden als hierarchische Präfixe
verglichen. Für WZ ist ein Satz kompakter amtlicher Codes der gewählten Fassung
zu übergeben. Die Präfixprüfung unterstützt numerische Hierarchien, für Buchstaben
liefert `sections` die Abteilungen je Abschnitt und Fassung. Ohne Zuordnung bleibt
der Vergleich zwischen Abschnitt und numerischem Code offen. Bei fehlender Version oder unbekanntem
Eingangscode bleibt das Ergebnis offen. Das Ergebnis enthält originale
Textfenster mit höchstens 200 Zeichen auf jeder Seite des Treffers. Ein Vorkommen
ist kein Nachweis eigener Tätigkeit. Verneinungen und Konflikte sind fachlich zu prüfen.

`identity` prüft Namens- und Ortswortfolgen im Impressum. `structured_identity`
prüft Felder desselben JSON-LD-Objekts, bei fehlenden Angaben ist das Ergebnis
`None`. Diese Prüfung ist keine Feststellung der rechtlichen Identität.
Listen, @graph, mainEntity und Adresslisten werden berücksichtigt. Bei mehreren
Objekten hat der gemeinsame Treffer Vorrang, danach der Name. Vor jeder Auswertung
`ambiguous` prüfen. Im Freitext weisen abweichende oder fehlende Rechtsformen
und getrennte Textblöcke auf Mehrdeutigkeit hin. Die Heuristik erkennt nicht alle
Mehrfirmen-Impressen. Ein Worttreffer erfordert immer eine manuelle Prüfung.
Webabruf, Dublettenabgleich, Register, Protokoll und Freigabe übernimmt der Aufrufer.

### Versionierte Profile und Eingabetabellen

```python
import json
from importlib.resources import files
from auditcore_company_branch_research.profiles import load_candidates, load_profile

path = files("auditcore_company_branch_research").joinpath("data").joinpath("biotech.json")
raw = json.loads(path.read_text(encoding="utf-8"))
branch = load_profile(raw)
rows = [{"Name": "Test", "Quelle": "https://example.org", "NUTS": "DE712"}]
open_rows = load_candidates(rows, adapter="verzeichnis", region="DE7", profile=raw)
assert open_rows[0]["Prüfstatus"] == "Offen"
```

Die Beispiele biotech.json und medtech.json sind Suchhilfen. Eigene JSON-Dateien können
ohne Änderung der Bibliothek eingelesen werden. Pflichtangaben sind id, version und
mindestens ein Begriff oder WZ-Code. Für Codes ist wz_version erforderlich.
begriffe und synonyme werden gemeinsam durchsucht, wz_kern und wz_rand gemeinsam
gefiltert. negativbegriffe liefern Warnungen. wz_ausschluss, regeln und patentklassen
sind Prüfvorgaben für die Fachanwendung. Die Patentklassen sind Suchhinweise und
allein für eine statistische Patentabgrenzung ungeeignet. Das Modul vergibt keine
Zulassung, keine automatische Freigabe und keine amtliche Branchenzugehörigkeit.

`verzeichnis` und `foerderung` lesen bereits vorliegende Tabellenzeilen. Name, Quelle
(Quellenname oder HTTPS-URL) und NUTS sind erforderlich. Suchtext, Projekt, Betragsart
und Betrag bleiben einzeln erhalten. Fehlende Felder ergeben None. Der Aufrufparameter
region hat Vorrang vor der Profilregion. Ohne Texttreffer bleiben Kandidaten sichtbar.
Mehrere Profile werden getrennt ausgeführt. Gleiche Rechtseinheiten können mehreren
Branchen angehören. Vor Aggregationen ist nach der gewählten Zähleinheit zu bereinigen.
Das Paket ruft keine Daten über das Internet ab.

## Lokale Prüfung

Im Repository `auditcore-runner lokal company_branch_research --host --ohne-cache`
ausführen. Im Paketverzeichnis erzeugt `python -m build` die Distribution.

## Abdeckung, Stichprobe, Netzwerk und Veränderungen (ab 0.1.3)

Alle Funktionen arbeiten auf vorliegenden Tabellen, ohne Netzabruf.

- `coverage(found, official, level=, digits=, min_ratio=)` vergleicht gefundene Profile je
  NUTS-Präfix und WZ-Stelle mit amtlichen Anzahlen. Gesperrte oder fehlende Werte ergeben
  `None`, nicht `False`. Den Schwellenwert legt der Aufrufer fachlich fest.
- `review_sample(ids, seed=, size=)` oder mit `strata=` und `allocation=` zieht eine
  wiederholbare Zufallsstichprobe. Die Zuteilung je Schicht kann aus
  `auditcore_sampling.stratified_allocation` stammen. `agreement(auto, manuell)` meldet
  die Übereinstimmung mit Wilson-Intervall.
- `network(links, bestätigte_namen, region=)` nennt Teilnehmer gemeinsamer Förderprojekte,
  Patentfamilien oder Publikationen. Ein Treffer ist ein Hinweis, kein Branchennachweis.
- `compare(alt, neu, key=, fields=)` und `recheck(änderungen, triggers=)` zeigen neue,
  entfallene und geänderte Profile zwischen zwei Stichtagen.

## Herkunft und Charakterisierung

Eigenständige Entwicklung im Auditcore-Repository. Synthetische Vertragstests
prüfen Konflikte, leere Werte, historische Codes und Strukturangaben.

## Bewusste Verhaltensabweichungen

Kein Vorgänger. Bei widersprüchlichen Hinweisen bleiben beide Befunde sichtbar.

## Abhängigkeiten

Python ab 3.11 und Standardbibliothek. Das Extra `[dev]` enthält pytest,
pytest-xdist, Ruff, mypy und build.

## Sicherheit und Datenschutz

Die Bibliothek führt keine URLs oder Skripte aus und speichert keine Daten.
Anwender müssen Auszüge vor der Weitergabe auf personenbezogene Daten prüfen.

## Lizenz und Herkunftsnachweis

[MIT](LICENSE), [NOTICE](NOTICE) und [Herkunft](provenance.json).

## Änderungen

[Versionsverlauf](CHANGELOG.md)
