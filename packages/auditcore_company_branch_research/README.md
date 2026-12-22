# auditcore_company_branch_research

## Zweck

Die Bibliothek unterstützt die Suche nach Unternehmen einer Branche.

Sie arbeitet
ohne Netz, Datenbank oder externe KI. Der abrufende Dienst liefert extrahierten HTML-Text,
sichtbaren Browsertext oder strukturierte JSON-LD-Daten. Für Recherchen zu bereits
bekannten Unternehmen und Fördermitteln gibt es separat auditcore_company_research.

## Installation

Aus dem Repository, Python ab 3.11:

```bash
python -m pip install ./packages/auditcore_company_branch_research
```

Paketname und Import: `auditcore_company_branch_research`, Version `0.1.5`. Das Wheel
läuft offline. Für den optionalen Förderimport das Extra `[funding]` mit den
zugehörigen auditcore-Wheels installieren. `[dev]` enthält Prüfwerkzeuge.

Für die Entwicklung im Paketverzeichnis `python -m pip install -e '.[dev]'`
mit Paketindex oder lokalem Wheel-Vorrat ausführen. Für eine bearbeitbare Installation
ohne Netz müssen setuptools ab 83 und wheel bereits installiert sein.
Dann funktioniert `python -m pip install --no-index --no-build-isolation -e .`.

Nach Veröffentlichung stehen die üblichen Installationswege zur Verfügung;
die folgenden Release- und Hashangaben sind ausdrücklich Platzhalter:

```bash
python -m pip install 'auditcore_company_branch_research==0.1.5' \
  --index-url https://janpow77.github.io/auditcore/simple/
sudo apt-get install python3-auditcore-company-branch-research
```

```text
auditcore_company_branch_research @ https://github.com/janpow77/auditcore/releases/download/<release>/auditcore_company_branch_research-0.1.5-py3-none-any.whl#sha256=<sha256>
```

Den tatsächlichen Hash dem Paketindex entnehmen; die APT-Quelle ist in der
[Paketbereitstellung](../../docs/deployment/package-feed.md) beschrieben.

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
Öffentliche Namen aus `auditcore_company_branch_research.__all__` (25):

| Name | Art | Kurzbeschreibung (erste Docstring-Zeile) | Modul |
|---|---|---|---|
| `Agreement` | Datenklasse | Übereinstimmung automatischer Einstufung mit manueller Prüfung in der Stichprobe. | `coverage` |
| `Assessment` | Datenklasse | Ein Prüfergebnis pro Eingabe, auch ohne Treffer. | `core` |
| `Branch` | Datenklasse | Suchprofil mit optionalen WZ-Codes aus einer einzelnen Fassung. | `core` |
| `Change` | Datenklasse | Unterschied je Profil; ``kind`` ist neu, entfallen oder geändert. | `changes` |
| `CoverageRow` | Datenklasse | Gefundene gegen amtliche Anzahl je Gebiet und Code; kein Vollständigkeitsnachweis. | `coverage` |
| `Evidence` | Datenklasse | Ein Text mit Quelle und Verfahrensangabe, etwa HTML oder Browser. | `core` |
| `Identity` | Datenklasse | Nur Vergleich des Namens und Orts, keine rechtliche Identitätsfeststellung. | `core` |
| `NetworkCandidate` | Datenklasse | Ein Hinweis auf Zusammenarbeit, kein Branchennachweis. | `network` |
| `Organisation` | Datenklasse | Vorgeschlagene Einrichtungsart mit angewandter Regel. | `organisations` |
| `ReviewSample` | Datenklasse | Zufallsauswahl mit Seed; wiederholbar bei gleicher Grundgesamtheit. | `coverage` |
| `agreement` | Funktion | Anteil gleicher Einstufungen mit Wilson-Intervall; nur für ungewichtete Zufallsauswahl. | `coverage` |
| `assess` | Funktion | Sichtet auch ausgeschlossene Profile. Der Katalog enthält kompakte Codes einer Fassung. | `core` |
| `compare` | Funktion | Vergleicht zwei Stände über eine stabile ID. | `changes` |
| `coverage` | Funktion | Vergleicht Zählungen; ``below`` ist None, wenn die amtliche Zahl fehlt oder gesperrt ist. | `coverage` |
| `harvest_funding` | Funktion | Importiert offene Hinweise aus öffentlichen CSV- oder XLSX-Begünstigtenlisten. | `funding` |
| `identity` | Funktion | Lokaler Wortfolgenvergleich auf bereits extrahiertem Impressumstext. | `core` |
| `matches_term` | Funktion | Prüft eine vollständige Wortfolge mit denselben Grenzen wie assess. | `core` |
| `missing` | Funktion | Kontrollliste: erwartete Einrichtungen, die in keiner Zeile vorkommen. | `organisations` |
| `name_key` | Funktion | Vergleichsschlüssel ohne Rechtsform; ersetzt keine Identitätsprüfung. | `network` |
| `network` | Funktion | Teilnehmer gemeinsamer Verbünde mit bestätigten Profilen in der Region. | `network` |
| `organisation` | Funktion | Ordnet eine Zeile genau einer Art zu; die ausführende Stelle geht dem Empfänger vor. | `organisations` |
| `recheck` | Funktion | Profile, die erneut fachlich zu prüfen sind: neu oder Änderung in einem Auslösefeld. | `changes` |
| `review_sample` | Funktion | Einfache oder geschichtete Zufallsstichprobe ohne Zurücklegen. | `coverage` |
| `state_aid_candidates` | Funktion | Verknüpft nach Namen. Keine automatische Freigabe oder Ableitung eines Sitzes. | `state_aid` |
| `structured_identity` | Funktion | Vergleicht nur Felder derselben JSON-LD-Entität. Fehlende Felder bleiben offen. | `core` |

Öffentliche Module:

| Modul | Kurzbeschreibung |
|---|---|
| `auditcore_company_branch_research.changes` | Veränderungssuche zwischen zwei Ständen derselben Erhebung. |
| `auditcore_company_branch_research.core` | Regeln für die fachliche Sichtung. Ein Treffer ist keine Aufnahmeentscheidung. |
| `auditcore_company_branch_research.coverage` | Abdeckung gegen amtliche Zählungen und zufällige Prüfstichproben. |
| `auditcore_company_branch_research.funding` | Begünstigtenlisten aus freigegebenen Downloads lokal mit Auditcore auswerten. |
| `auditcore_company_branch_research.network` | Netzwerksuche: Partner bestätigter Profile aus Förder-, Patent- oder Publikationslisten. |
| `auditcore_company_branch_research.organisations` | Einrichtungsart je Treffer. Ein Vorschlag nach festen Regeln, keine Freigabe. |
| `auditcore_company_branch_research.profiles` | Branchenprofile und Offline-Adapter für vorhandene Tabellen. |
| `auditcore_company_branch_research.state_aid` | Lokaler Abgleich öffentlicher eCohesion-Beihilfemeldungen, ohne Betragsaggregation. |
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

### Vor der Auswertung prüfen

* Für die Abdeckung eine Zeile pro Zähleinheit übergeben. WZ-Fassung,
  Gebietsversion, Stichtag und statistische Einheit müssen zu den amtlichen
  Zahlen passen. Eine WZ-Vergleichsquote zeigt keine Vollständigkeit einer
  branchenübergreifenden Suche. NUTS-Präfixlänge und numerische WZ-Stellenzahl
  liegen jeweils zwischen 2 und 5. Der Nenner muss pro Zielschlüssel eindeutig
  sein und exakt auf der Zielebene vorliegen. Funde dürfen feiner sein.
  Nur fachlich addierbare Teilgebiete vorab zusammenfassen. Das Paket
  lehnt doppelte Nenner ab. Zahlen als Ganzzahl oder mit deutschen
  Tausenderpunkten wie `1.234` liefern.
* Jede Schicht der Stichprobe ausdrücklich zuteilen, gegebenenfalls mit null.
  Das Wilson-Intervall gilt für ungewichtete Zufallsstichproben. Leere
  Entscheidungen vorab separat ausweisen und aus der Berechnung herausnehmen.
* Die Netzwerksuche verbindet Teilnehmer nur bei gleicher `Art`, gleichem
  `Quellsystem` und gleichem `Verbund`. Ohne Quellsystem dient `Quelle` als
  Namensraum. Mit `Organisations_ID` erfolgt der Abgleich über `confirmed_ids=`
  aus derselben ID-Systematik, sonst über Namen. Namensähnlichkeit erfordert
  fachliche Prüfung. `evidence` enthält je Verbindung Art, Quellsystem, Verbund,
  Kandidatenquelle, Partnername, Partnerquelle und Partner-ID.
* Nur Stände derselben Kohorte mit stabilen ganzzahligen oder textlichen IDs
  vergleichen. Fehlende Schlüssel sind unzulässig. Felder und Auslöser als
  Listen übergeben, etwa `fields=["Ort"]`. Änderungen sind Prüfhinweise.

## Herkunft und Charakterisierung

Eigenständige Entwicklung im Auditcore-Repository. Synthetische Vertragstests
prüfen Konflikte, leere Werte, historische Codes und Strukturangaben.

## Bewusste Verhaltensabweichungen

Kein Vorgänger. Bei widersprüchlichen Hinweisen bleiben beide Befunde sichtbar.

## Abhängigkeiten

Python ab 3.11 und Standardbibliothek. Das Extra `[funding]` bindet
`auditcore_funding_sources[xlsx]==0.1.8` und `auditcore_harvest==0.1.6`;
im Debian-Paket stehen beide unter `Suggests`. Das Extra `[dev]` enthält
pytest, pytest-xdist, Ruff, mypy und build.

## Sicherheit und Datenschutz

Die Bibliothek führt keine URLs oder Skripte aus und speichert keine Daten.
Anwender müssen Auszüge vor der Weitergabe auf personenbezogene Daten prüfen.

## Lizenz und Herkunftsnachweis

[MIT](LICENSE), [NOTICE](NOTICE) und [Herkunft](provenance.json).

## Änderungen

[Versionsverlauf](CHANGELOG.md)

### Förderlisten

Mit dem Extra `funding` verarbeitet `harvest_funding` bereits heruntergeladene öffentliche CSV- und XLSX-Dateien. Die Funktion verwendet den Begünstigtenadapter aus auditcore_funding_sources und die HarvestEngine mit lokalem ReplayTransport. Die Quellenadresse löst keinen weiteren Abruf aus. Der Dateihash identifiziert den Eingangsstand. Bei Einlesestatus partial ist zuerst die Ursache zu prüfen. NUTS bezeichnet das Fördergebiet der Quelle. Gemeinsame Förderung oder Forschungskooperation darf nur aus tatsächlichen Teilnehmerlisten erschlossen werden.

```python
from pathlib import Path
from auditcore_company_branch_research import harvest_funding

def read_list(path: Path, url: str, mapping: dict[str, str]):
    return harvest_funding(
        path.read_bytes(), source=url, file_name=path.name, source_key="HE-EFRE-2127",
        fund="EFRE", period="2021-2027", region="DE7", header_row=6,
        amount_kind="Förderfähige Gesamtkosten in Euro", field_mapping=mapping,
    )
```

Der Fondsfilter dokumentiert die angefragte Kategorie. Er belegt keine tatsächliche Fondszugehörigkeit einzelner Vorhaben. Die Zuordnung enthält für name, projekt, beschreibung, aktenzeichen und kosten die Originalspalten der Datei. Beträge bleiben in ihrer ursprünglichen Kategorie. Eine Projektzeile entspricht keiner Unternehmenszählung.
Das optionale Profil biotech_plus 1.1.0 ergänzt unter anderem Sequenzierung, Zellkultur und Omics. Die bisherige Auswahl bleibt mit biotech 1.0.0 reproduzierbar. Worttreffer sind unbestätigte Hinweise.

### Nachrecherche mit dem Profil biotech_recall (1.2.0)

Für den Vergleich mit biotech_plus (1.1.0) dieselben Quellen, Felder und Stichtage
verwenden. In FlowStat unter Unternehmensrecherche das Branchenprofil
„Biotechnologie · Nachrecherche“ oder „Eigene JSON-Konfiguration“ mit der Datei
`data/biotech_recall.json` wählen. Suchfelder für Projekt und Suchtext gemeinsam
angeben. Die zusätzlichen deutschen Wortformen und englischen Fachbegriffe werden
als ganze Wörter gesucht. Ein Projekttreffer kann auch einen Dienstleister betreffen.
Warnbegriffe bleiben sichtbar. Treffer nach Quellsystem, Vorhaben und Teilnehmer
prüfen, die Namen mit dem Bestand abgleichen und erst nach fachlicher Prüfung
übernehmen. Ein gleicher Namensschlüssel beweist keine Identität. Keine Hochrechnung.

### Beihilferegister

`state_aid_candidates(rows, profiles, region="DE7")` verarbeitet die öffentlichen
Ergebniszeilen des eCohesion-Werkzeugs state-aid-register und die Spalten Name
und Profil einer Bestandsliste. Der Aufrufer prüft den Abrufumfang gegen total.
Die Ausgabe enthält pro Quellsystem und Meldungs-ID einen Prüfhinweis mit
Originalquelle. Widersprüche in den ausgegebenen Feldern führen zum Abbruch.
Mehrere Profile zum selben Namen bleiben sichtbar. Die Förderregion belegt
keinen Unternehmenssitz. Weder SA-Nummern noch Beihilfeziele belegen eine Branche.
Beträge und personenbezogene Identifikatoren werden nicht übernommen.
