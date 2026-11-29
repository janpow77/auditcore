# auditcore_company_research

## Zweck

Wiederverwendbare Unternehmensrecherche aus öffentlichen Registern und
Förder-/Vergabedaten. Das Paket führt die Recherche über diese Quellen aus:

- EU State Aid Transparency (TAM)
- Handelsregister.ai (API-Schlüssel erforderlich)
- NATURA-2000-WFS (Geocoder als austauschbarer Adapter)
- Kohesio
- TED und Hessische Ausschreibungsdatenbank
- EU-Sanktionsliste und Insolvenzbekanntmachungen
- GLEIF und Deutsches Lobbyregister
- EU-Transparenzregister-Bestand (Bestandsabfrage als austauschbarer Adapter)

Installation:

```bash
python -m pip install auditcore_company_research \
  --index-url https://janpow77.github.io/auditcore/simple/ \
  --extra-index-url https://pypi.org/simple
```

Der auditcore-Paketindex wird nach der Veröffentlichung des Releases
aktualisiert. Bis dahin ist das Paket nur im Repository-Quellcode verfügbar.

Minimale Verwendung:

```python
from auditcore_company_research import CompanyRecords

research = CompanyRecords(
    enable_handelsregister=False,
    enable_natura=False,
    enable_eu_transparency=False,
)
result = research.research("GVB Verkehrs- und Betriebsgesellschaft Gera mbH")
print(result.to_dict())
```

Die Handelsregister-API benötigt `handelsregister_api_key`. Für NATURA muss
`geocoder` eine Funktion sein, die einen Ortsnamen auf `(lat, lon)` abbildet.
Für den EU-Transparenzregister-Bestand wird `eu_transparency_lookup` als
Funktion übergeben. Damit bleiben Geocoding, Datenbank und Mandantensysteme
beim aufrufenden Programm.

Browser-Scraping ist standardmäßig aus. Es kann optional über die
`browser`-Extra und `AUDITCORE_COMPANY_RESEARCH_PLAYWRIGHT=true` aktiviert
werden. Für NATURA-Geometrie wird `auditcore_company_research[geo]` benötigt.
Excel- und Kartenexporte benötigen die Extras `excel` beziehungsweise `maps`.

Die Recherche fragt Quellen direkt und synchron ab; sie enthält keinen
Scheduler und keine Datenbank. Abrufgrenzen, Zugriffsrechte und Nutzungsregeln
der jeweiligen Quelle bleiben zu beachten. Fehlende Treffer sind kein Beleg
für das Nichtvorliegen eines Sachverhalts.

Die mitgelieferten Tests prüfen Ergebnis-Dataclasses, injizierte Adapter,
Dispatcher- und Batch-Verhalten ohne Netzabrufe. Die einzelnen Quellen werden
damit nicht gegen Live-Dienste integriert getestet.

Die Klasse `CompanyRecords` ist der Orchestrator der Quellen. Jede Quelle kann
über `enable_*` abgeschaltet werden; `query()` führt eine Recherche für einen
Namen aus, `batch_query()` verarbeitet mehrere Einträge. Zugangsdaten und
Anwendungsadapter werden beim Erzeugen der Klasse übergeben.

Herkunft und Lizenz: siehe `NOTICE` und `provenance.json`.

## Paketprüfungen

Aus dem Paketverzeichnis installieren die folgenden Befehle das Paket samt
Entwickler- und Typprüfungsabhängigkeiten. Der auditcore-Index enthält
`auditcore_geo`; PyPI liefert die übrigen öffentlichen Abhängigkeiten:

```bash
python -m pip install -e '.[typecheck,geo]' \
  --index-url https://janpow77.github.io/auditcore/simple/ \
  --extra-index-url https://pypi.org/simple
python -m mypy src
python -m pytest tests -q
python -m ruff check src tests
python -m ruff format --check src tests
```

Die optionale Geometrieintegration wird zur Laufzeit dynamisch über das
`geo`-Extra geladen.
