# auditcore_company_branch_research

## Zweck

Die Bibliothek unterstützt die Suche nach Unternehmen einer Branche.

Sie arbeitet
ohne Netz, Datenbank oder externe KI. Der abrufende Dienst liefert extrahierten HTML-Text,
sichtbaren Browsertext oder strukturierte JSON-LD-Daten. Für Recherchen zu bereits
bekannten Unternehmen und Fördermitteln gibt es separat auditcore_company_research.

## Installation

Lokaler Entwicklungsstand 0.1.0. Im Repository mit
`python -m pip install ./packages/auditcore_company_branch_research` installieren.
Erst nach einer Veröffentlichung sind die folgenden Bezugswege vorgesehen.

```bash
python -m pip install 'auditcore_company_branch_research==0.1.0' --index-url https://janpow77.github.io/auditcore/simple/
```

```text
auditcore_company_branch_research @ https://github.com/janpow77/auditcore/releases/download/v<release>/auditcore_company_branch_research-0.1.0-py3-none-any.whl#sha256=<sha256>
```

Das vorgesehene APT-Paket `python3-auditcore-company-branch-research` ist noch nicht veröffentlicht.
Das Extra `[dev]` enthält die Prüfwerkzeuge.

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
Öffentliche Namen aus `auditcore_company_branch_research.__all__` (7):

| Name | Art | Kurzbeschreibung (erste Docstring-Zeile) | Modul |
|---|---|---|---|
| `Assessment` | Datenklasse | Ein Prüfergebnis pro Eingabe, auch ohne Treffer. | `core` |
| `Branch` | Datenklasse | Suchprofil mit optionalen WZ-Codes aus einer einzelnen Fassung. | `core` |
| `Evidence` | Datenklasse | Ein Text mit Quelle und Verfahrensangabe, etwa HTML oder Browser. | `core` |
| `Identity` | Datenklasse | Nur Vergleich des Namens und Orts, keine rechtliche Identitätsfeststellung. | `core` |
| `assess` | Funktion | Sichtet auch ausgeschlossene Profile. Der Katalog enthält kompakte Codes einer Fassung. | `core` |
| `identity` | Funktion | Lokaler Wortfolgenvergleich auf bereits extrahiertem Impressumstext. | `core` |
| `structured_identity` | Funktion | Vergleicht nur Felder derselben JSON-LD-Entität. Fehlende Felder bleiben offen. | `core` |

Öffentliche Module:

| Modul | Kurzbeschreibung |
|---|---|
| `auditcore_company_branch_research.core` | Regeln für die fachliche Sichtung. Ein Treffer ist keine Aufnahmeentscheidung. |
<!-- api-overview:end -->

## Profile und Konfiguration

Alle Zeilen bleiben in der Prüfung. Gebietscodes werden als hierarchische Präfixe
verglichen. Für WZ ist ein Satz kompakter amtlicher Codes der gewählten Fassung
zu übergeben. Die Präfixprüfung unterstützt numerische Hierarchien, für Buchstaben
liefert `sections` die Abteilungen je Abschnitt und Fassung. Ohne Zuordnung bleibt
der Vergleich zwischen Abschnitt und numerischem Code offen. Bei fehlender Version oder unbekanntem
Eingangscode bleibt das Ergebnis offen. Das Ergebnis enthält normalisierte
Textfenster mit höchstens 200 Zeichen auf jeder Seite des Treffers. Ein Vorkommen
ist kein Nachweis eigener Tätigkeit. Verneinungen und Konflikte sind fachlich zu prüfen.

`identity` prüft Namens- und Ortswortfolgen im Impressum. `structured_identity`
prüft Felder desselben JSON-LD-Objekts, bei fehlenden Angaben ist das Ergebnis
`None`. Diese Prüfung ist keine Feststellung der rechtlichen Identität.
Bei mehreren Organisationen auf derselben Seite ist eine manuelle Prüfung nötig.

## Lokale Prüfung

Im Repository `auditcore-runner lokal company_branch_research --host --ohne-cache`
ausführen. Im Paketverzeichnis erzeugt `python -m build` die Distribution.

## Herkunft und Charakterisierung

Eigenständige Entwicklung im Auditcore-Repository. Synthetische Vertragstests
prüfen Konflikte, leere Werte, historische Codes und Strukturangaben.

## Bewusste Verhaltensabweichungen

Kein Vorgänger. Bei widersprüchlichen Hinweisen bleiben beide Befunde sichtbar.

## Abhängigkeiten

Python ab 3.11 und Standardbibliothek. Das Extra `[dev]` enthält pytest,
pytest-xdist, pytest-timeout, Ruff, mypy und build.

## Sicherheit und Datenschutz

Die Bibliothek führt keine URLs oder Skripte aus und speichert keine Daten.
Anwender müssen Auszüge vor der Weitergabe auf personenbezogene Daten prüfen.

## Lizenz und Herkunftsnachweis

[MIT](LICENSE), [NOTICE](NOTICE) und [Herkunft](provenance.json).

## Änderungen

[Versionsverlauf](CHANGELOG.md)
