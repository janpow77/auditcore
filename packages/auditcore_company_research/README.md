# auditcore_company_research

## Zweck

Wiederverwendbare Recherche zu Unternehmen in öffentlichen Registern und Förderdaten. Das Paket bündelt öffentliche Quellabfragen und austauschbare Anwendungsadapter.

Es richtet sich an Anwendungen, die diese Recherche in eigene Abläufe integrieren möchten. Eine Datenbank, ein Scheduler und die Entscheidung über die rechtliche Bewertung von Treffern gehören nicht zum Paket.

## Installation

Die Bibliothek wird nach dem Release über den auditcore-Paketindex angeboten:

```bash
python -m pip install 'auditcore_company_research==0.1.0' \
  --index-url https://janpow77.github.io/auditcore/simple/ \
  --extra-index-url https://pypi.org/simple
```

Der hashgebundene Release-Link wird nach Veröffentlichung im Paketindex bereitgestellt:

```text
auditcore_company_research @ https://github.com/janpow77/auditcore/releases/download/v<release>/auditcore_company_research-0.1.0-py3-none-any.whl#sha256=<sha256>
```

Unter Debian und Ubuntu ist das Paket nach Bereitstellung des signierten Releases verfügbar:

```bash
sudo apt-get install python3-auditcore-company-research
```

Extras: `[browser]` aktiviert optionales Browser-Scraping; `[excel]` ergänzt Excel-Exporte; `[maps]` ergänzt Kartenausgaben; `[geo]` ermöglicht Geometrieverarbeitung; `[typecheck]` installiert Entwicklungs- und Typprüfungswerkzeuge einschließlich der optionalen Integrationen.

## Schnellstart

```python
from auditcore_company_research import CompanyRecords

research = CompanyRecords(
    enable_tam=False,
    enable_handelsregister=False,
    enable_natura=False,
    enable_kohesio=False,
    enable_ted=False,
    enable_had=False,
    enable_sanctions=False,
    enable_insolvency=False,
    enable_gleif=False,
    enable_lobbyregister=False,
    enable_eu_transparency=False,
)
result = research.research("GVB Verkehrs- und Betriebsgesellschaft Gera mbH")
assert result.company_name == "GVB Verkehrs- und Betriebsgesellschaft Gera mbH"
```

## API-Überblick

Die Recherche wird über `CompanyRecords` gesteuert. Quellen lassen sich über die `enable_*`-Optionen auswählen; Geocoding und der EU-Transparenzregister-Bestand können als Adapter übergeben werden.

<!-- api-overview:start (generiert: python scripts/docs/api_overview.py --write) -->
Öffentliche Namen aus `auditcore_company_research.__all__` (6):

| Name | Art | Kurzbeschreibung (erste Docstring-Zeile) | Modul |
|---|---|---|---|
| `CompanyRecords` | Klasse | Orchestrates public sources without depending on an application. | `company_records` |
| `CompanyResult` | Datenklasse | Aggregiertes Ergebnis aller Datenquellen für ein Unternehmen. | `models` |
| `HADNotice` | Datenklasse | Einzelne Ausschreibung aus der HAD. | `models` |
| `TAMAward` | Datenklasse | Einzelne Beihilfe aus dem TAM. | `models` |
| `TEDNotice` | Datenklasse | Einzelne Vergabebekanntmachung aus TED. | `models` |
| `_NaturaClient` | Klasse | Abfrage von NATURA 2000-Schutzgebieten via BfN-WFS. | `clients.natura` |

Öffentliche Module:

| Modul | Kurzbeschreibung |
|---|---|
| `auditcore_company_research.clients` | Source clients used by the company research pipeline. |
| `auditcore_company_research.company_records` | Public company research facade and backwards-compatible client exports. |
| `auditcore_company_research.models` | Public records returned by company research. |
| `auditcore_company_research.query_awards` | Funding registry query operations. |
| `auditcore_company_research.query_hr` | Handelsregister result mapping. |
| `auditcore_company_research.query_natura` | NATURA 2000 query result mapping. |
| `auditcore_company_research.query_procurement` | Procurement source query operations. |
| `auditcore_company_research.query_registers` | Company registry query operations. |
| `auditcore_company_research.query_screening` | Sanctions and insolvency query operations. |
<!-- api-overview:end -->

## Profile und Konfiguration

Es gibt keine eingebauten Profile. Die aufrufende Anwendung konfiguriert die Recherche über die Optionen von `CompanyRecords`. Browser-Scraping ist standardmäßig deaktiviert und kann über `AUDITCORE_COMPANY_RESEARCH_PLAYWRIGHT=true` eingeschaltet werden. Für den Handelsregisterzugriff ist ein API-Schlüssel erforderlich.

## Herkunft und Charakterisierung

Das Paket wurde aus `company_records.py` im Repository `janpow77/audit_designer` extrahiert und für die Wiederverwendung angepasst. Der genaue Commit, die Quelldatei und die Änderungen sind in [`provenance.json`](src/auditcore_company_research/provenance.json) dokumentiert. Die Tests prüfen Ergebnisobjekte, injizierte Adapter sowie Dispatcher- und Batch-Verhalten ohne Netzabrufe; sie sind keine Live-Integrationstests der externen Quellen.

## Bewusste Verhaltensabweichungen

Anwendungseinstellungen und Persistenzzugriffe wurden entfernt. Geocoding und die Abfrage des EU-Transparenzregister-Bestands sind injizierte Adapter. Browser-Scraping ist optional. Es gibt keine weiteren dokumentierten Abweichungen; siehe [`NOTICE`](NOTICE).

## Abhängigkeiten

Erforderlich sind `requests>=2.28`, `urllib3>=1.26` und `lxml>=4.9`; unterstützt wird Python ab Version 3.11. Die optionalen Extras ergänzen Playwright (`browser`), pandas und openpyxl (`excel`), folium (`maps`), auditcore_geo (`geo`) sowie Entwicklungs- und Typprüfungswerkzeuge (`typecheck`). Eine Datenbank oder ein Geocoder ist keine Pflichtabhängigkeit.

## Sicherheit und Datenschutz

Das Paket sendet Rechercheanfragen an die ausgewählten externen Quellen. Dabei können übermittelte Suchbegriffe personenbezogene oder unternehmensbezogene Daten enthalten. API-Schlüssel werden von der aufrufenden Anwendung bereitgestellt und müssen dort geschützt werden. Browser-Scraping ist standardmäßig ausgeschaltet. Abrufgrenzen, Nutzungsbedingungen und Datenschutzvorgaben der Quellen sind einzuhalten. Ergebnisse sind Recherchehinweise und keine Freigabe oder rechtliche Bewertung.

## Lizenz und Herkunftsnachweis

Das Paket steht unter MIT-Lizenz; siehe [`LICENSE`](LICENSE), [`NOTICE`](NOTICE) und [`provenance.json`](src/auditcore_company_research/provenance.json). Rechteinhaber ist Jan Riener; die dokumentierte Freigabe gilt für die Bibliothek.

## Änderungen

Änderungen stehen in [`CHANGELOG.md`](CHANGELOG.md).
