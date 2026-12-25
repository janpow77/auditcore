# auditcore_company_branch_research

## Zweck

Die Bibliothek unterstützt die Suche nach Unternehmen einer Branche.

Die Regeln und Auswertungen arbeiten ohne Netz, Datenbank oder externe KI. Nur das Unterpaket
`database` legt eine lokale Datei an und spricht auf Wunsch mit einer Firmendatenbank; einen
Datenbestand enthält das Paket nicht. Der abrufende Dienst liefert extrahierten HTML-Text,
sichtbaren Browsertext oder strukturierte JSON-LD-Daten. Für Recherchen zu bereits
bekannten Unternehmen und Fördermitteln gibt es separat auditcore_company_research.

## Installation

Aus dem Repository, Python ab 3.11:

```bash
python -m pip install ./packages/auditcore_company_branch_research
```

Paketname und Import: `auditcore_company_branch_research`, Version `0.3.0`. Das Wheel
läuft offline. Für den optionalen Förderimport das Extra `[funding]` mit den
zugehörigen auditcore-Wheels installieren. `[dev]` enthält Prüfwerkzeuge.

Für die Entwicklung im Paketverzeichnis `python -m pip install -e '.[dev]'`
mit Paketindex oder lokalem Wheel-Vorrat ausführen. Für eine bearbeitbare Installation
ohne Netz müssen setuptools ab 83 und wheel bereits installiert sein.
Dann funktioniert `python -m pip install --no-index --no-build-isolation -e .`.

Nach Veröffentlichung stehen die üblichen Installationswege zur Verfügung;
die folgenden Release- und Hashangaben sind ausdrücklich Platzhalter:

```bash
python -m pip install 'auditcore_company_branch_research==0.3.0' \
  --index-url https://janpow77.github.io/auditcore/simple/
sudo apt-get install python3-auditcore-company-branch-research
```

```text
auditcore_company_branch_research @ https://github.com/janpow77/auditcore/releases/download/<release>/auditcore_company_branch_research-0.3.0-py3-none-any.whl#sha256=<sha256>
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
Öffentliche Namen aus `auditcore_company_branch_research.__all__` (57):

| Name | Art | Kurzbeschreibung (erste Docstring-Zeile) | Modul |
|---|---|---|---|
| `Agreement` | Datenklasse | Übereinstimmung automatischer Einstufung mit manueller Prüfung in der Stichprobe. | `coverage` |
| `Assessment` | Datenklasse | Ein Prüfergebnis pro Eingabe, auch ohne Treffer. | `core` |
| `Branch` | Datenklasse | Suchprofil mit optionalen WZ-Codes aus einer einzelnen Fassung. | `core` |
| `BranchRules` | Datenklasse | Zusätzliche Regeln eines Profils. Leere Felder ergeben keine zusätzlichen Treffer. | `rules` |
| `Candidate` | Datenklasse | Vorschlag zur Sichtung. ``points`` sortiert nur und schließt nichts aus. | `candidates` |
| `Change` | Datenklasse | Unterschied je Profil; ``kind`` ist neu, entfallen oder geändert. | `changes` |
| `CoverageRow` | Datenklasse | Gefundene gegen amtliche Anzahl je Gebiet und Code; kein Vollständigkeitsnachweis. | `coverage` |
| `Event` | Datenklasse | Belegtes Ereignis einer Einrichtung mit Datum und Nachweis. | `periods` |
| `Evidence` | Datenklasse | Ein Text mit Quelle und Verfahrensangabe, etwa HTML oder Browser. | `core` |
| `History` | Datenklasse | Belegte Zeitangaben einer Einrichtung. Fehlende Angaben bleiben None. | `periods` |
| `Hit` | Datenklasse | Ein Treffergrund mit auslösendem Begriff und Stärke stark, mittel oder schwach. | `rules` |
| `Identity` | Datenklasse | Nur Vergleich des Namens und Orts, keine rechtliche Identitätsfeststellung. | `core` |
| `Measure` | Datenklasse | Ein Messwert mit Methode und Belegen. ``wert`` None bedeutet nicht belegt, nie 0. | `methods` |
| `Method` | Datenklasse | Beschreibung einer Kennzahl in verständlicher Sprache, mit Fassung und Grenzen. | `methods` |
| `NetworkCandidate` | Datenklasse | Ein Hinweis auf Zusammenarbeit, kein Branchennachweis. | `network` |
| `Organisation` | Datenklasse | Vorgeschlagene Einrichtungsart mit angewandter Regel. | `organisations` |
| `Paragraph` | Datenklasse | Ein gelesener Absatz einer Webseite mit seiner HTTPS-Adresse. | `activity` |
| `Population` | Datenklasse | Amtliche Einwohnerzahl eines Kreises. Ohne Stand und Quelle unzulässig. | `regions` |
| `Profile` | Datenklasse | Steckbrief mit Feldern, Kennzahlen, Verflechtungen und Belegen. | `sheet` |
| `Proof` | Datenklasse | Datum mit Nachweis. | `periods` |
| `Reference` | Datenklasse | Fundstelle eines Messwerts mit kurzem Auszug oder Kennung. | `methods` |
| `ReviewSample` | Datenklasse | Zufallsauswahl mit Seed; wiederholbar bei gleicher Grundgesamtheit. | `coverage` |
| `Snapshot` | Datenklasse | Bestand an einem Stichtag. Je Einrichtung ein Eintrag mit allen Candidate.keys. | `periods` |
| `StepCheck` | Datenklasse | Eine von Hand geprüfte Entscheidung eines Verarbeitungsschritts. | `quality` |
| `Unit` | Datenklasse | Eine Einrichtung mit stabilem Schlüssel und allem, was die Auswertung braucht. | `summary` |
| `activity_intensity` | Funktion | Anteil der gelesenen Absätze, die eine eigene Tätigkeit im Fachgebiet beschreiben. | `activity` |
| `agreement` | Funktion | Anteil gleicher Einstufungen mit Wilson-Intervall; nur für ungewichtete Zufallsauswahl. | `coverage` |
| `assess` | Funktion | Sichtet auch ausgeschlossene Profile. Der Katalog enthält kompakte Codes einer Fassung. | `core` |
| `company_key` | Funktion | Schlüssel ohne Rechtsform und Abteilungszusatz; ü, ue und u sind gleich. | `names` |
| `compare` | Funktion | Vergleicht zwei Stände über eine stabile ID. | `changes` |
| `coverage` | Funktion | Vergleicht Zählungen; ``below`` ist None, wenn die amtliche Zahl fehlt oder gesperrt ist. | `coverage` |
| `evidence_strength` | Funktion | Punkte eines Kandidaten mit den Einzelbeiträgen je Belegart. | `indicators` |
| `group_candidates` | Funktion | Fasst Registerzeilen je Einrichtung zusammen und ordnet den Stand zu. | `candidates` |
| `harvest_funding` | Funktion | Importiert offene Hinweise aus öffentlichen CSV- oder XLSX-Begünstigtenlisten. | `funding` |
| `identity` | Funktion | Lokaler Wortfolgenvergleich auf bereits extrahiertem Impressumstext. | `core` |
| `innovation_signals` | Funktion | Drei einzelne Hinweise, bewusst ohne Gesamtwert und ohne Wahrscheinlichkeit. | `indicators` |
| `load_rules` | Funktion | Liest die optionalen Trefferregeln eines Profils. Fehlende Felder bleiben leer. | `rules` |
| `match_row` | Funktion | Alle Treffergründe einer Registerzeile, starke zuerst. Ohne Treffer ein leeres Tupel. | `rules` |
| `matches_term` | Funktion | Prüft eine vollständige Wortfolge mit denselben Grenzen wie assess. | `core` |
| `method` | Funktion | Methode zu einer Kennzahl. Ohne Eintrag gibt es keine Kennzahl. | `methods` |
| `methods` | Funktion | Alle Methoden in der Reihenfolge des Verzeichnisses. | `methods` |
| `missing` | Funktion | Kontrollliste: erwartete Einrichtungen, die in keiner Zeile vorkommen. | `organisations` |
| `name_key` | Funktion | Vergleichsschlüssel ohne Rechtsform; ersetzt keine Identitätsprüfung. | `network` |
| `network` | Funktion | Teilnehmer gemeinsamer Verbünde mit bestätigten Profilen in der Region. | `network` |
| `network_summary` | Funktion | Verbindungen je Paar. Gemeinsame Vorhaben und Webverweise bleiben getrennt. | `summary` |
| `organisation` | Funktion | Ordnet eine Zeile genau einer Art zu; die ausführende Stelle geht dem Empfänger vor. | `organisations` |
| `period_compare` | Funktion | Bestandsrechnung zwischen zwei Stichtagen. Jede Zeile nennt die Schlüssel als Beleg. | `periods` |
| `profile` | Funktion | Stellt Registerangaben und belegte Einzelangaben zu einem Steckbrief zusammen. | `sheet` |
| `recheck` | Funktion | Profile, die erneut fachlich zu prüfen sind: neu oder Änderung in einem Auslösefeld. | `changes` |
| `review_sample` | Funktion | Einfache oder geschichtete Zufallsstichprobe ohne Zurücklegen. | `coverage` |
| `run_funnel` | Funktion | Trichter eines Laufs. ``excluded`` nennt je Grund die ausgeschlossenen Vorschläge. | `quality` |
| `sample_result` | Funktion | Obergrenze der Fehler in der Grundmenge einer mit review_sample gezogenen Stichprobe. | `quality` |
| `sector_summary` | Funktion | Bestand, Kandidaten, Dichte, Felder, Rollen, Webseiten, Verteilungen, Quellenabdeckung. | `summary` |
| `similar_names` | Funktion | Ähnliche Bestandsnamen als Hinweis zur Sichtung, nie als Zusammenführung. | `names` |
| `state_aid_candidates` | Funktion | Verknüpft nach Namen. Keine automatische Freigabe oder Ableitung eines Sitzes. | `state_aid` |
| `step_quality` | Funktion | Anteil richtiger Ergebnisse je Schritt mit Vertrauensbereich (Wilson, 95 %). | `quality` |
| `structured_identity` | Funktion | Vergleicht nur Felder derselben JSON-LD-Entität. Fehlende Felder bleiben offen. | `core` |

Öffentliche Module:

| Modul | Kurzbeschreibung |
|---|---|
| `auditcore_company_branch_research.activity` | Eigene Tätigkeit auf Webseiten von Erwähnung, Vertrieb und Stellenanzeige trennen. |
| `auditcore_company_branch_research.candidates` | Eine Zeile je Einrichtung mit Belegen, Gründen und Stand der Entscheidung. |
| `auditcore_company_branch_research.changes` | Veränderungssuche zwischen zwei Ständen derselben Erhebung. |
| `auditcore_company_branch_research.clauses` | Wer handelt im Satz? Feste Wortregeln für Deutsch und Englisch, ohne Sprachmodell. |
| `auditcore_company_branch_research.core` | Regeln für die fachliche Sichtung. Ein Treffer ist keine Aufnahmeentscheidung. |
| `auditcore_company_branch_research.coverage` | Abdeckung gegen amtliche Zählungen und zufällige Prüfstichproben. |
| `auditcore_company_branch_research.database` | Datenquellen der Unternehmenssuche: Firmendatenbank, eigene Funde und direkter Abruf. |
| `auditcore_company_branch_research.decisions` | Frühere Entscheidungen wiederfinden und mit den heutigen Belegen vergleichen. |
| `auditcore_company_branch_research.funding` | Begünstigtenlisten aus freigegebenen Downloads lokal mit Auditcore auswerten. |
| `auditcore_company_branch_research.indicators` | Belegstärke und beobachtbare Innovationshinweise einer Einrichtung. |
| `auditcore_company_branch_research.intervals` | Vertrauensbereiche ohne Zusatzpaket: Wilson, Poisson (exakt) und hypergeometrisch (exakt). |
| `auditcore_company_branch_research.methods` | Methodenverzeichnis und Messwert. Eine Quelle für Baustein, Bericht und Export. |
| `auditcore_company_branch_research.names` | Namensschlüssel und Ähnlichkeitshinweise. Beides ersetzt keine Identitätsprüfung. |
| `auditcore_company_branch_research.network` | Netzwerksuche: Partner bestätigter Profile aus Förder-, Patent- oder Publikationslisten. |
| `auditcore_company_branch_research.organisations` | Einrichtungsart je Treffer. Ein Vorschlag nach festen Regeln, keine Freigabe. |
| `auditcore_company_branch_research.periods` | Zeitvergleich zweier Bestände: neu entstanden ist etwas anderes als neu entdeckt. |
| `auditcore_company_branch_research.places` | Ortsangaben vergleichen: Grundname, Zusatz und Land sind getrennte Merkmale. |
| `auditcore_company_branch_research.profiles` | Branchenprofile und Offline-Adapter für vorhandene Tabellen. |
| `auditcore_company_branch_research.quality` | Prüfbare Güte: Stichproben mit Obergrenze, Güte je Schritt und Trichter je Lauf. |
| `auditcore_company_branch_research.regions` | Kreiswerte je Einwohner: Rohwert mit Vertrauensbereich und geglättete zweite Ansicht. |
| `auditcore_company_branch_research.rules` | Trefferregeln eines Branchenprofils. Jeder Treffer ist ein Hinweis, keine Aufnahme. |
| `auditcore_company_branch_research.self_reference` | Eigenen Namen im Satz erkennen und durch eine feste Selbstbezeichnung ersetzen. |
| `auditcore_company_branch_research.sheet` | Steckbrief einer Einrichtung. Jede Angabe ist belegt oder ausdrücklich nicht belegt. |
| `auditcore_company_branch_research.state_aid` | Lokaler Abgleich öffentlicher eCohesion-Beihilfemeldungen, ohne Betragsaggregation. |
| `auditcore_company_branch_research.summary` | Auswertungen für Branche und Region aus Einrichtungen, Quellen und Verbindungen. |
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
gefiltert. negativbegriffe liefern Warnungen. wz_ausschluss und regeln sind Prüfvorgaben
für die Fachanwendung. patentklassen wertet `match_row` aus. Die Patentklassen sind
Suchhinweise und allein für eine statistische Patentabgrenzung ungeeignet. Das Modul vergibt keine
Zulassung, keine automatische Freigabe und keine amtliche Branchenzugehörigkeit.

`verzeichnis` und `foerderung` lesen bereits vorliegende Tabellenzeilen. Name, Quelle
(Quellenname oder HTTPS-URL) und NUTS sind erforderlich. Suchtext, Projekt, Betragsart
und Betrag bleiben einzeln erhalten. Fehlende Felder ergeben None. Der Aufrufparameter
region hat Vorrang vor der Profilregion. Ohne Texttreffer bleiben Kandidaten sichtbar.
Mehrere Profile werden getrennt ausgeführt. Gleiche Rechtseinheiten können mehreren
Branchen angehören. Vor Aggregationen ist nach der gewählten Zähleinheit zu bereinigen.
Das Paket ruft keine Daten über das Internet ab.

### Trefferregeln je Registerzeile (ab 0.2.0)

`load_rules(profil)` liest die optionalen Felder unten, `match_row(rules, branch, zeile)`
nennt alle Treffergründe als `Hit(kind, term, strength)`. Fehlt ein Feld im Profil, entfällt
nur dieser Treffergrund. `assess` bleibt davon unberührt.

| Profilfeld | Inhalt | Vergleich |
|---|---|---|
| `lps_codes`, `lps_ausschluss` | Förderbereiche des Förderkatalogs, etwa `B` und `B005*` | Anfang der Kennung |
| `patentklassen` | IPC- oder CPC-Klassen, etwa `C12N` | Anfang der Klasse |
| `euroscivoc` | Pfade der CORDIS-Fachklassifikation | ganze Ebenen ab der Wurzel |
| `wortstaemme` | Wortteile ab vier Zeichen, auch als `{"stamm": "genom", "ausnahmen": ["genommen"]}` | im Wort |
| `namensbestandteile` | Wortteile ab vier Zeichen | im Wort, nur im Namen |

| `kind` | Eingabefeld | `strength` |
|---|---|---|
| `fachwort_name` | Name, Ausführende_Stelle | stark |
| `fachwort_titel` | Projekt, Suchtext | stark |
| `foerderbereich` | LPS_Code, LPS_Text nur zur Anzeige | mittel |
| `patentklasse` | Patentklassen | mittel |
| `projektziel` | Projektziel | schwach |
| `fachklassifikation` | Fachklassifikation | schwach |
| `wortstamm` | Projekt, Suchtext | schwach |
| `namensbestandteil` | Name, Ausführende_Stelle | schwach |
| `verzeichniseintrag` | Verzeichnis (`eudamed_akteur` oder `ortsverzeichnis`) | schwach |

Projektziel und Fachklassifikation beschreiben den Verbund und nicht das einzelne
Unternehmen, deshalb sind sie schwach. Ein Wortstamm im Namen gilt als Namensbestandteil.
Ein Verzeichniseintrag belegt keine Tätigkeit. Steht eine Einrichtung nur im Ortsverzeichnis,
setzt `group_candidates` `clarify` und den Hinweis „Klären, nur im Ortsverzeichnis gefunden“.
Fachklassifikation und Patentklassen dürfen Listen oder mit `|` getrennte Texte sein.

### Eine Zeile je Einrichtung (ab 0.2.0)

```python
from auditcore_company_branch_research import Branch, group_candidates, load_rules, match_row

branch = Branch(("Enzyme",), region="DE7")
rules = load_rules({"lps_codes": ["B"]})
rows = [
    {
        "Name": "Muster GmbH",
        "Ort": "Kassel",
        "Quellsystem": "bund",
        "Fundstelle": "1",
        "Suchtext": "Neue Enzyme",
        "LPS_Code": "B00308",
    },
    {"Name": "Muster GmbH & Co. KG", "Ort": "Kassel", "Quellsystem": "tam", "Fundstelle": "2"},
]
hits = [{**row, "Treffer": match_row(rules, branch, row)} for row in rows]
first = group_candidates(hits, inventory=[], decisions={}, previous=[])[0]
assert first.status == "neu" and first.strength == "stark" and first.evidence_count == 2
assert first.notes == ("Abweichende Rechtsform",)

# Ablehnung speichern und beim nächsten Lauf mitgeben
rejected = {
    first.key: {
        "status": "abgelehnt",
        "decided_at": "2026-12-22T10:00:00+01:00",
        "keys": first.keys,
        "names": first.names,
        "evidence": first.evidence,
    }
}
assert group_candidates(hits, decisions=rejected)[0].status == "abgelehnt"
```

`group_candidates` fasst nach `Organisations_ID` des Quellsystems zusammen, sonst nach
`company_key` und Ort. Der Schlüssel enthält keine Rechtsform, auch keine ausgeschriebene,
und keinen Zusatz nach der Rechtsform. Alle Originalnamen stehen in `names`. Abweichende
Rechtsformen und Schreibweisen (ü, ue und u) sowie weggelassene Zusätze stehen in `notes`.
„AG“ am Anfang eines Namens oder in einem Institut gilt als Arbeitsgruppe. Gleiche Namen an
verschiedenen Orten bleiben getrennt und verweisen aufeinander. Ortszusätze unterscheiden:
Frankfurt am Main und Frankfurt (Oder) sind zwei Orte, ebenso Friedberg in Hessen und in Bayern.
Verschiedene Länder werden nie vereint, ein fehlendes Land passt zu jedem. „Frankfurt am Main“
und „Frankfurt, Hessen“ bleiben zwei Zeilen, weil das Paket keine Liste der Flüsse und Länder
führt. Ein Ortsteil hinter dem Flussnamen gehört zum selben Ort; ohne Flussnamen gilt er als
genauere Angabe, etwa Kassel (Nord). „Deutschland“ oder „Hessen“ allein gilt als
offener Ort. Eine ungenaue
Angabe wird nur zugeordnet, wenn genau ein Ort in Frage kommt, und gekennzeichnet; passt sie zu
mehreren, bleibt sie eine eigene Zeile mit `clarify`. `similar_names`
nennt ähnliche Bestandsnamen nur als Hinweis.

`points` dient der Sortierung (stark 20, mittel 8, schwach 1 je Art des Treffers, höchstens
3 für weitere Belege und Quellen) und schließt keinen Kandidaten aus.

| `status` | Bedeutung |
|---|---|
| `im_bestand` | gleiche Kennung derselben Quelle oder gleicher `company_key` bei passendem oder unbekanntem Ort |
| `neu` | in keinem früheren Lauf enthalten; steht der Name an einem anderen Ort im Bestand, ist `clarify` gesetzt und ein Hinweis beginnt mit „Klären“ |
| `bekannt_offen` | in `previous` enthalten, noch nicht entschieden |
| `abgelehnt`, `zurueckgestellt` | Entscheidung aus `decisions` |
| `neuer_beleg` | abgelehnt, seither ein neuer oder stärkerer Beleg |

Für die Wiedererkennung immer alle `Candidate.keys` speichern, nicht nur `key`. Eine
Entscheidung braucht `status`, `decided_at` (ISO-Zeitpunkt, ohne Zone gilt UTC), `keys`,
`names` und `evidence`, alles unverändert aus dem Kandidaten. Fehlt etwas, bricht der Aufruf
mit ValueError ab. Treffen mehrere Entscheidungen zu, gilt die jüngste, und die Belege aller
gelten als bekannt. Eine Entscheidung wirkt nicht auf denselben Namen an einem anderen Ort.
Bestandszeilen dürfen `Quellsystem` und `Organisations_ID` tragen. `previous` ist eine Liste mit
je einem Tupel `Candidate.keys`; derselbe Name und Ort mit anderer Kennung derselben Quelle gilt
als neu. Passt ein Kandidat ohne Ort nur über den Namen zum Bestand, steht das als Hinweis da.
Ist der gespeicherte Ort im Bestand, in einer Entscheidung oder in `previous` ungenauer als der
heutige, nennt das ein Hinweis. Fehlt er ganz oder steht dort nur „Deutschland“ oder ein Land wie
„Hessen“, ist auch `clarify` gesetzt. Bei gleicher Kennung entfällt der Hinweis. Ist der
heutige Ort ungenauer, steht das ebenfalls als Hinweis da, ohne `clarify`. Steht derselbe Name mit
anderer Ortsangabe in einer Entscheidung oder in `previous`, bleibt der Kandidat eigenständig,
nennt den früheren Eintrag und trägt `clarify`. Reine Namen im
Bestand sind deshalb zu klären, sobald der Kandidat einen Ort hat. Berlin, Hamburg, Bremen und
Brandenburg gelten allein als Ort.
Kommen mehrere gleichnamige Bestandseinträge in Frage, passt ein Eintrag zu mehreren
Einrichtungen oder weicht ohne Ort die Rechtsform ab, ist `clarify` gesetzt.

Ein Beleg wird über Quellsystem und Fundstelle erkannt, ohne Fundstelle über seinen Inhalt.
Beide Angaben müssen deshalb zwischen den Läufen gleich bleiben. Eine Ablehnung wird wieder
vorgelegt, wenn ein Beleg hinzukommt oder stärker wird und mindestens so stark ist wie der
stärkste damals bekannte. Bewerten nur geänderte Regeln denselben Beleg stärker, steht der
Hinweis „Neue Regelfassung“ dabei. Treffer im Namen zählen dafür nicht, denn der Name war bei
der Entscheidung bekannt.

### Kennzahlen, Auswertungen und Methoden (ab 0.2.0)

```python
from auditcore_company_branch_research import Branch, Paragraph, activity_intensity, method

branch = Branch(("Enzyme",))
pages = [
    Paragraph("Wir entwickeln Enzyme für die Industrie.", "https://example.org/technologie"),
    Paragraph("Wir vertreiben Enzyme namhafter Marken im Fachhandel.", "https://example.org/shop"),
]
found = activity_intensity(pages, branch)
assert (found.wert, found.zaehler, found.nenner) == (0.5, 1, 2)
assert found.hinweis == "kleine Fallzahl: 2"
assert method(found.method_key).version == found.method_version
```

`methods()` liefert das Methodenverzeichnis aus `data/methods.json`: je Kennzahl was und wie
gemessen wird, Formel, Eingaben, Wertebereich, Lesehilfe, Grenzen, vorgesehener Zweck,
ungeeignete Verwendung, Prüfstand und Fassung.
Baustein, Bericht und Export sollen diese Texte unverändert übernehmen. Jeder `Measure`
nennt `method_key` und `method_version`. Ohne Eintrag im Verzeichnis entsteht kein Messwert.
`wert` ist `None`, wenn nichts belegt ist, und wird als „nicht belegt“ angezeigt, nie als 0.

| Funktion | Ergebnis | Methoden |
|---|---|---|
| `activity_intensity(absätze, branch, website=)` | Anteil der Absätze mit eigener Tätigkeit, daneben Vertrieb, Stellenanzeige, Erwähnung, ohne Bezug und gelesene Seiten | `taetigkeitsintensitaet` |
| `evidence_strength(kandidat)` | Punkte mit Einzelbeiträgen | `belegstaerke` |
| `innovation_signals(branch, projects=, patents=, paragraphs=, website=)` | drei einzelne Hinweise ohne Gesamtwert | `gefoerderte_vorhaben`, `patentfamilien`, `eigene_entwicklung` |
| `profile(kandidat, angaben, measures=, links=)` | Steckbrief; jede Angabe mit Quelle | keine eigene Kennzahl |
| `sector_summary(einrichtungen, population=, sources=)` | Bestand, Kandidaten, Dichte mit Vertrauensbereich und geglättet, Felder, Rollen, eigene Forschung, Webseiten, Verteilungen, Quellenabdeckung | `bestand_je_gebiet`, `kandidaten_je_gebiet`, `dichte`, `dichte_geglaettet`, `taetigkeitsfelder`, `rollen`, `eigene_forschung`, `sichtbarkeit_webseite`, `verteilung`, `quellenabdeckung` |
| `network_summary(verbindungen)` | Paare mit gemeinsamen Vorhaben, Webverweise getrennt | `gemeinsame_vorhaben`, `webverweise` |
| `period_compare(vorher, nachher, ereignisse)` | Bestandsrechnung mit einem Grund je Veränderung | `zeitvergleich` |
| `run_funnel(read=, matched=, proposed=, accepted=, excluded=)` | Trichter eines Laufs mit Ausschlussgründen | `trichter` |
| `sample_result(stichprobe, fehler, group=, base=)` | Obergrenze der Fehler in der Liste, aus der `review_sample` gezogen hat | `stichprobe` |
| `step_quality(prüfungen)` | Anteil richtiger Ergebnisse je Verarbeitungsschritt mit Vertrauensbereich | `guete_je_schritt` |

`own_names` nimmt bei `activity_intensity` und `innovation_signals` die Namen der Einrichtung
auf, etwa `Candidate.names`. Nur dann zählt „Die Muster GmbH entwickelt Enzyme“ als eigene
Tätigkeit. Namen aus einem Wort brauchen dafür die angegebene Rechtsform. Andere Rechtsformen,
Namenszusätze und „Muster und Beispiel“ zählen nicht als der eigene Name. Die Regeln vergleichen
nur den Wortlaut: Ein mehrteiliger Name aus allgemeinen Wörtern kann auch etwas anderes meinen.

`website` ist `keine_webseite_bekannt`, `nicht_abrufbar` oder `gelesen`. Nur nach dem Lesen
entsteht ein Wert. `Unit` nimmt dazu `role` (`kern`, `ausruester`, `kern_und_ausruester`,
`teilbereich`, `anwender`, `finanzierung_beratung`, `unklar`) und `own_research` (`ja`, `nein`,
`nicht_belegt`) auf. Rolle und Forschung legt die Durchsicht fest, das Paket berechnet sie nicht.
Der Anteil der Webseitenabsätze ist nicht die OECD-Schwelle von 75 Prozent.

Für den Zeitvergleich liefert `History(...).events()` die Ereignisse aus `gegruendet_am`,
`erstmals_entdeckt_am`, `fachlich_seit` und `beendet_am`, jeweils als `Proof` mit Datum und
Nachweis. Zuzug, Wegzug, Regeländerung und Fehlaufnahme kommen als `Event` hinzu. Ein Abgang
ohne Nachweis heißt „nicht mehr gefunden“ und ist keine Schließung.

`network` aus 0.1.3 bleibt unverändert und sucht Partner bestätigter Profile. Die Auswertung
der Verbindungen heißt deshalb `network_summary`.

Die Trennung von eigener Tätigkeit, Vertrieb, Stellenanzeige und Erwähnung folgt festen
Wortregeln für Deutsch und Englisch. Ihre Güte ist noch nicht an geprüften Webseiten
gemessen. `Snapshot.entries` enthält je Einrichtung alle `Candidate.keys`, damit ein neuer
Hauptschlüssel nicht als Abgang und Zugang erscheint. Geänderte Berechnungen brauchen eine neue Fassung in `data/methods.json`;
`tests/test_methods.py` vergleicht die Ergebnisse fester Fälle sowie alle Konstanten und
Regelmuster mit `tests/methods_lock.json`.

### Mit oder ohne Firmendatenbank suchen (ab 0.3.0)

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from auditcore_company_branch_research.database import (
    CompanyQuery,
    CompanySearch,
    DirectResult,
    Settings,
    SourceState,
)


def fetch(query: CompanyQuery) -> DirectResult:
    row = {
        "Name": "Muster Enzyme GmbH",
        "Ort": "Musterstadt",
        "Quellsystem": "Testliste",
        "Fundstelle": "T-1",
        "Quelle": "https://example.org/t/1",
        "Projekt": "Erfundene Enzyme",
    }
    return DirectResult([row], [SourceState("t", "Testliste", "ok", "2026-11-01")])


with TemporaryDirectory() as folder:
    search = CompanySearch(Settings(Path(folder) / "firmen.sqlite"), fetch)
    answer = search.search(CompanyQuery("Enzyme"))
    assert answer.complete and answer.summary() == "1 gefunden."
    search.decide(answer.data[0], "abgelehnt", reason="nur Handel")
    assert search.search(CompanyQuery("Enzyme")).data[0].status == "abgelehnt"
```

| Betriebsart | Datenquelle | Eigene Suchen und Entscheidungen |
|---|---|---|
| `ohne` | direkter Abruf der Anwendung | lokale Datei |
| `lokal` | Firmendatenbank auf demselben Rechner | lokale Datei |
| `netz` | Firmendatenbank über https mit Anmeldung | lokale Datei |

Den direkten Abruf bei den öffentlichen Quellen übergibt die Anwendung als Funktion. Sie liefert
Registerzeilen wie für `group_candidates` und den Stand jeder Quelle. `SourceState.name` muss dem
`Quellsystem` der Zeilen entsprechen, damit der Datenstand an den Belegen steht.

Kennt die Quelle eine eindeutige Kennung je Satz, gehört sie als `Satz_ID` in die Zeile. Nur dann
ersetzt eine geänderte Fassung die frühere, und nie eine mit älterem Datenstand. Ohne `Satz_ID`
entscheidet der fachliche Inhalt: Ändern sich nur Datenstand oder Abrufangaben wie `Abgerufen_am`,
bleibt es bei einer Zeile. Bei anderem Inhalt an derselben Fundstelle bleiben beide mit dem Hinweis
„mögliche andere Fassung, Quelle nennt keine Satznummer“. Fehlt eine Zeile in einem späteren
Ergebnis, bleibt sie gültig.

`Settings.read` liest die Betriebsart aus einer Konfiguration. Das Geheimnis kommt getrennt davon
als `Secret` vom Aufrufer; steht es in der Konfiguration, bricht das Lesen ab:

```python
from auditcore_company_branch_research.database import Secret, Settings

settings = Settings.read(
    {
        "lokale_datenbank": "daten/firmen.sqlite",
        "betriebsart": "netz",
        "firmendatenbank": {"adresse": "https://firmen.example.org/api"},
    },
    Secret("aus-dem-geheimnisspeicher"),
)
assert "geheimnisspeicher" not in repr(settings)
```

**Lokale Datei nicht beschreibbar.** Ist die Platte voll oder die Datei schreibgeschützt, liest die
Suche sie weiter. Eigene Funde und Entscheidungen gelten also auch dann, und die Antwort meldet
`nicht_gespeichert`. Sobald Schreiben wieder geht, speichert der nächste Suchlauf ohne Neustart.
Solange nichts gespeichert wird, ist auch jede andere Auskunft aus der lokalen Datei unvollständig
(`complete` ist falsch). Ein Schlüssel ohne gespeicherten Fund ergibt `fund_nicht_gespeichert`, nie
„Nichts gefunden“. Lässt sich die Datei gar nicht lesen, tragen Treffer den Stand `nicht_geprueft`
statt `neu`, weil frühere Ablehnungen dann unbekannt sind.

**Vollständigkeit.** Nur wenn `Answer.complete` wahr ist, bedeutet eine leere Trefferliste, dass
nichts gefunden wurde. `Answer.summary()` liefert den passenden Satz für die Oberfläche. Ist die
Firmendatenbank nicht erreichbar, lehnt sie die Anmeldung ab oder passt ihre Fassung nicht, sucht
der Baustein mit eigenen Funden und direktem Abruf weiter und nennt den Grund in
`Answer.limitations`.

**Lokale Datei.** Sie entsteht beim ersten Gebrauch und ist nur für den angemeldeten Benutzer
lesbar. Vor einer Aktualisierung entsteht daneben eine geprüfte Kopie
`<Name>.sicherung-v<Fassung>-<Zeit>.sqlite`; scheitert die Aktualisierung,
nutzt der nächste Versuch dieselbe Kopie. Kopien löscht das Paket nicht. Beschädigte,
fremde und neuere Dateien sowie solche aus einem Zwischenstand vor der Veröffentlichung bleiben
unverändert und ergeben einen `LocalDatabaseError`. Fehlt die
Datei, obwohl Kopien vorhanden sind, wird das ebenfalls gemeldet. Wer Funde je Projekt trennen
will, übergibt je Projekt einen eigenen Pfad. SQLite-Dateien gehören nicht auf Netzlaufwerke.

**Werte.** Die Firmendatenbank liefert maßgebliche Werte nach ihrer Rangfolge. Eigene Funde haben
das Analyseraster nicht durchlaufen und gelten als ungeprüft. `ranking` nennt je Feld die
Quellsysteme in ihrer Rangfolge, sonst entscheidet der neuere Datenstand. Widersprechen sich
gleichrangige Angaben mit gleichem Stand, ist kein Wert gesichert und alle bleiben sichtbar.

**Branchensuche.** `CompanySearch.branches(BranchQuery("Biotech", "Hessen"))` fragt die
Firmendatenbank nach allen Einrichtungen einer Branche. Das Bundesland ist Pflicht; `"unbekannt"`
steht für Einträge ohne Land, ein leerer Text für alle Länder. Große Datenbanken lehnen die Suche
über alle Länder ab, dann die Länder nacheinander abfragen. `branches` ruft auch bei einem Ausfall
nicht direkt bei den Quellen ab und nennt das als `direkter_abruf_fehlt`. Jeder `BranchHit` nennt Gruppe, Branche, Code mit Stufe, Stand,
Herkunft und Begründung. Beruht ein Treffer nur auf Name, Förderung oder Auftrag, ist er ein Hinweis
und keine Branchenangabe. Ältere Gegenstellen kennen die Branchensuche nicht; die Antwort nennt dann
`branchensuche_fehlt`, und `search` sucht weiter nach Wörtern. Wörter mit bis zu vier Zeichen gelten
bei eigenen Funden nur als ganzes Wort, damit „NGS“ nicht jede Dienstleistung trifft.

**Adresse eines Belegs.** `url_kind` ist `einzelsatz`, wenn die Adresse den Satz selbst öffnet, und
`quellseite`, wenn sie nur zur Quelle führt. Leer heißt ungeprüft. Ein Beleg ohne Adresse bleibt
gültig, solange er eine Fundstelle nennt.

**Letzter Stand.** Antworten bleiben für einen Ausfall gespeichert und verfallen nach
`Settings.last_state_days` Tagen (Konfiguration `letzter_stand_tage`, Vorgabe 90, 0 speichert
nichts). Eine Antwort mit minderndem Hinweis wird samt Hinweis gespeichert, wenn es noch keinen
gültigen Stand gibt oder dieser schon gleichartige Hinweise trägt; verglichen werden Code und Zahl,
nicht der Wortlaut. Sonst bleibt der bessere Stand, und
die Antwort nennt `letzter_stand_nicht_gespeichert`. Dauerhafte Regeln der Gegenstelle mit eigenem
Code zählen dabei nicht: `personen_ausgenommen`, `weitergabe_ungeklaert`, `treffer_begrenzt` und
`liste_gekuerzt`. Suchläufe speichern von Firmen der Firmendatenbank nur die Kennung. Jede Antwort
aus dem letzten Stand nennt sein Datum.

**Gelöschte Einträge.** Beim ersten Kontakt je Instanz und danach höchstens stündlich fragt der
Baustein, welche gespeicherten Firmen und Belege noch bestehen, und löscht die übrigen aus der
lokalen Datei. **Die Stunde ist keine Obergrenze.** Ohne Kontakt gibt es keinen Abgleich: Beginnt ein
Ausfall, bevor die Löschung abgeglichen ist, erscheint der gelöschte Eintrag weiter, bis die
Firmendatenbank wieder antwortet und der Abgleich gelingt, längstens bis zum Verfall des Stands.

Der Abgleich hat für alle Anfragen zusammen höchstens zehn Sekunden und höchstens ein Viertel der
Restzeit des Aufrufs. Scheitert er, gilt die Firmendatenbank nicht als ausgefallen. Die Antworten
nennen `abgleich_fehlt`, und nach fünf Minuten folgt der nächste Versuch. Eine Antwort mit minderndem
Hinweis zählt nicht. Fehlt in einem Paket alles, fragt der Baustein sofort ein zweites Mal. Fehlen
mehr als 10 und mehr als 20 Prozent der Firmen oder der Belege, bleiben sie zunächst gespeichert, und
die Antworten nennen `abgleich_auffaellig`. Gelöscht wird, wenn ein Abgleich nach mindestens einer
Stunde dasselbe ergibt, auch aus einem anderen Prozess. Was eine Antwort selbst ausgibt, löscht sie
nie.

Mit einem gelöschten Beleg entfallen seine Treffer und sein Eintrag in der Belegliste, außerdem alle
Angaben, die aus ihm stammen können: weitere Gründe bei anderen Treffern derselben Firma, ihre
Treffer ohne eigenen Beleg, ihre maßgeblichen Werte und ihre Laufkarte. Der übrige Stand bleibt und
trägt den Hinweis `stand_gekuerzt`. Eigene Entscheidungen bleiben; Name und Ort behalten sie nur,
soweit ein eigener Fund sie belegt. Vor jeder Aktualisierung angelegte Sicherungskopien ändert das
Paket nicht.

**Einzelne unbrauchbare Angaben.** Eine Webadresse ohne `http://` oder `https://` bleibt leer
(`webadresse_ungueltig`). Eine unbekannte Angabe zur Weitergabe gilt als ungeklärt
(`weitergabe_unbekannt`). Einträge, deren Weitergabe untersagt ist, gibt der Baustein nicht aus und
speichert sie nicht. Auch aus früheren gespeicherten Antworten verschwinden sie, über die
Belegkennung oder ohne eine solche über Firma und Quelle. Andere Verstöße gegen den Vertrag
verwerfen weiterhin die ganze Antwort.

**Eigene Ablage prüfen.** Wer Treffer oder Belege selbst speichert, etwa in Prüfliste, Export oder
Bericht, fragt vor der Verwendung mit `still_there`, was die Firmendatenbank noch ausgibt:

```python
answer = search.still_there(companies=[hit.key], records=[(hit.key, hit.record)])
gone = [key for key, state in answer.data.companies.items() if state == GONE]
```

Je Beleg sind dafür der Firmenschlüssel und die Belegkennung zu speichern (`BranchHit.record`,
`SourceRecord.key`, nicht `reference`). Die Abfrage braucht keinen letzten Stand und ändert nichts;
übertragen werden nur Kennungen dieser Firmendatenbank. Verbraucher sollen die Kennungen nicht
protokollieren.

| Stand | Bedeutung |
|---|---|
| `vorhanden` (`PRESENT`) | wird noch ausgegeben |
| `nicht_mehr_vorhanden` (`GONE`) | gelöscht, zusammengeführt oder untersagt, ohne Unterschied: Angaben nicht weiter ausgeben |
| `nicht_geprueft` (`UNCHECKED`) | keine sichere Antwort, der Grund steht in `limitations`: nichts entfernen |

Bei Ausfall, älterer Gegenstelle, fremder oder ungültiger Kennung und bei einer als unvollständig
gekennzeichneten Antwort bleibt es bei `UNCHECKED`. Fehlen mehr als 10 und mehr als 20 Prozent der
Firmen oder der Belege, bleiben auch diese `UNCHECKED` (`auffaellig_viele`). Dann folgt mit Abstand,
etwa nach einer Stunde, ein zweiter Lauf mit `accept_many=True`. **Entfernen nur, was im ersten Lauf
`UNCHECKED` war und im zweiten `GONE` ist.** Der Verbraucher merkt sich dafür das erste Ergebnis. Der
erste Lauf zählt nur, wenn `limitations` außer `auffaellig_viele` keinen Fehler nennt
(`kennung_unpassend` ausgenommen). Sonst ist auch `UNCHECKED`, was niemand geprüft hat. Beide Läufe
erhalten alle Kennungen in einem Aufruf, nicht in Teilen, sonst greift die Schwelle nicht.

Zusammengeführte Firmen sind unter der alten Kennung `GONE` und erscheinen bei der nächsten Suche unter
neuer Kennung; eine so entfallene Kennung darf beim Verbraucher keine Zeile verschwinden lassen, sondern
kennzeichnet sie als neu zuzuordnen. `PRESENT` beim Beleg bestätigt nur den Beleg, nicht seine Zuordnung
zur übergebenen Firma.

Einen Treffer ohne Belegkennung prüft die Abfrage nur über seine Firma. Wird allein seine Quelle
untersagt, bemerkt sie das nicht. Solche Treffer ersetzt der Verbraucher bei der nächsten
vollständigen Branchensuche.

**Vorschläge.** `preview(local, remote)` zeigt, was übertragen würde, und überträgt selbst nur die
Anmeldung. `send(local, remote, shown)` überträgt genau das: Name, Ort und Gebiet sowie je Beleg Quelle,
Rechnername und Datenstand. Fundstelle und vollständiger Link gehen nur bei Quellen hinaus, die
`record_sources` als feste Datensatzadressen nennt, und nur ohne frühere Suchangaben. Steckt eine
Suchangabe im Rechnernamen, geht nur die Quelle hinaus. Eine Adresse im Feld `Quellsystem` wird auf
den Rechnernamen gekürzt.

Lehnt die Firmendatenbank einen Vorschlag ab, erscheint er in der nächsten Vorschau erneut und ist
dort als früher abgelehnt gezählt. In der eigenen Sichtung abgelehnte und zurückgestellte Firmen
sowie Zeilen ohne öffentlichen Link bleiben lokal. Bei einer Suche erhält die verknüpfte
Firmendatenbank die Suchangaben im Rumpf der Anfrage, aber keine Projektangaben.

**Vertrag.** `interface_contract()` liefert das JSON-Schema aus
`data/company_database_contract.json` mit allen Endpunkten. Gleiche Hauptnummer der Fassung heißt
verträglich. Antworten werden vor der Verwendung auf Größe, Aufbau und Schreibweise geprüft;
Weiterleitungen folgt der Baustein nicht, und die Zertifikatsprüfung lässt sich nicht abschalten.
Hinweise des Betreibers erscheinen gekürzt und als „Hinweis des Betreibers“ gekennzeichnet.

## Lokale Prüfung

Im Repository `auditcore-runner lokal company_branch_research --host --ohne-cache`
ausführen. Vorher die Entwicklungsumgebung aktivieren, sie braucht `pytest-xdist` und
`auditcore-codegate`. Im Paketverzeichnis erzeugt `python -m build` die Distribution.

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
`company_key` ist gröber als `name_key`; beide Schlüssel nicht mischen.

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
        path.read_bytes(),
        source=url,
        file_name=path.name,
        source_key="HE-EFRE-2127",
        fund="EFRE",
        period="2021-2027",
        region="DE7",
        header_row=6,
        amount_kind="Förderfähige Gesamtkosten in Euro",
        field_mapping=mapping,
    )
```

Der Fondsfilter dokumentiert die angefragte Kategorie. Er belegt keine tatsächliche Fondszugehörigkeit einzelner Vorhaben. Die Zuordnung enthält für name, projekt, beschreibung, aktenzeichen und kosten die Originalspalten der Datei. Beträge bleiben in ihrer ursprünglichen Kategorie. Eine Projektzeile entspricht keiner Unternehmenszählung.
Das optionale Profil biotech_plus 1.1.0 ergänzt unter anderem Sequenzierung, Zellkultur und Omics. Die bisherige Auswahl bleibt mit biotech 1.0.0 reproduzierbar. Worttreffer sind unbestätigte Hinweise.

### Nachrecherche mit dem Profil biotech_recall (1.3.0)

Für den Vergleich mit biotech_plus (1.1.0) dieselben Quellen, Felder und Stichtage
verwenden. In FlowStat unter Unternehmensrecherche das Branchenprofil
„Biotechnologie · Nachrecherche“ oder „Eigene JSON-Konfiguration“ mit der Datei
`data/biotech_recall.json` wählen. Suchfelder für Projekt und Suchtext gemeinsam
angeben. Die zusätzlichen deutschen Wortformen und englischen Fachbegriffe werden
als ganze Wörter gesucht. Ein Projekttreffer kann auch einen Dienstleister betreffen.
Warnbegriffe bleiben sichtbar. Treffer nach Quellsystem, Vorhaben und Teilnehmer
prüfen, die Namen mit dem Bestand abgleichen und erst nach fachlicher Prüfung
übernehmen. Ein gleicher Namensschlüssel beweist keine Identität. Keine Hochrechnung.

Fassung 1.3.0 behält alle Begriffe und ergänzt die Trefferregeln für `match_row`: die
LPS-Gruppe B ohne Innovationsräume (B00307), gesellschaftlichen Wandel (B005) und
Welternährung (B01054), dazu Wortstämme, EuroSciVoc-Pfade und Namensbestandteile.
Medizintechnik (AA0510) und das Förderprofil sind nicht enthalten. Aus der medizinischen
Biotechnologie fehlen deshalb die Zweige Implantate und Nanomedizin.

### Beihilferegister

`state_aid_candidates(rows, profiles, region="DE7")` verarbeitet die öffentlichen
Ergebniszeilen des eCohesion-Werkzeugs state-aid-register und die Spalten Name
und Profil einer Bestandsliste. Der Aufrufer prüft den Abrufumfang gegen total.
Die Ausgabe enthält pro Quellsystem und Meldungs-ID einen Prüfhinweis mit
Originalquelle. Widersprüche in den ausgegebenen Feldern führen zum Abbruch.
Mehrere Profile zum selben Namen bleiben sichtbar. Die Förderregion belegt
keinen Unternehmenssitz. Weder SA-Nummern noch Beihilfeziele belegen eine Branche.
Beträge und personenbezogene Identifikatoren werden nicht übernommen.
