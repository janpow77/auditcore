"""Public Registers source client."""

from __future__ import annotations

import requests

from .._shared import log


class _GLEIFClient:
    """Abfrage von globalen Unternehmensdaten via GLEIF API.
    Kostenlos, keine Registrierung erforderlich.
    """

    BASE_URL = "https://api.gleif.org/api/v1/lei-records"

    def __init__(self, session: requests.Session):
        self.session = session

    def search(self, name: str) -> list[dict[str, object]]:
        """Sucht nach LEI-Einträgen anhand des Firmennamens."""
        try:
            # Suche über legalName (filter[entity.legalName]=...)
            params = {"filter[entity.legalName]": name, "page[size]": "5"}
            resp = self.session.get(self.BASE_URL, params=params, timeout=10)
            if resp.status_code != 200:
                return []

            data = resp.json()
            results = []
            for item in data.get("data", []):
                attr = item.get("attributes", {})
                ent = attr.get("entity", {})
                results.append(
                    {
                        "lei": item.get("id"),
                        "legal_name": ent.get("legalName", {}).get("name"),
                        "status": ent.get("status"),
                        "jurisdiction": ent.get("jurisdiction"),
                        "category": ent.get("entityCategory"),
                        "legal_form": ent.get("legalForm", {}).get("entityLegalFormCode"),
                        "address": ent.get("legalAddress", {}).get("addressLines", []),
                        "city": ent.get("legalAddress", {}).get("city"),
                        "country": ent.get("legalAddress", {}).get("country"),
                    }
                )
            return results
        except Exception as e:
            log.warning(f"  [GLEIF] Fehler: {e}")
            return []


class _LobbyregisterClient:
    """Abfrage des deutschen Lobbyregisters via offizieller REST API.
    Kostenlos, keine Registrierung erforderlich.
    """

    BASE_URL = "https://www.lobbyregister.bundestag.de/api/v2"

    def __init__(self, session: requests.Session):
        self.session = session

    def search(self, name: str) -> list[dict[str, object]]:
        """Sucht Organisationen im Lobbyregister."""
        try:
            # Suche nach Organisationen
            url = f"{self.BASE_URL}/suche/organisation"
            params = {"name": name}
            resp = self.session.get(url, params=params, timeout=10)
            if resp.status_code != 200:
                return []

            data = resp.json()
            results = []
            # Die API liefert eine Liste von Kurz-Einträgen
            for entry in data.get("results", []):
                # Details abrufen für Finanzdaten
                id_code = entry.get("id")
                if id_code:
                    detail = self.get_details(id_code)
                    results.append(detail or entry)
                else:
                    results.append(entry)
            return results
        except Exception as e:
            log.warning(f"  [LOBBY] Fehler: {e}")
            return []

    def get_details(self, id_code: str) -> dict[str, object] | None:
        """Ruft detaillierte Informationen inklusive Finanzdaten ab."""
        try:
            url = f"{self.BASE_URL}/registereintrag/{id_code}"
            resp = self.session.get(url, timeout=10)
            if resp.status_code != 200:
                return None

            d = resp.json()
            # Relevante Felder extrahieren
            fin = d.get("finanzielleAufwendungenEuro", {})
            return {
                "id": id_code,
                "name": d.get("name"),
                "typ": d.get("kategorie"),
                "mitarbeiter_anzahl": d.get("anzahlBeschaeftigte"),
                "lobby_ausgaben": f"{fin.get('von', 0)} - {fin.get('bis', 0)} €",
                "interessen": [i.get("name") for i in d.get("interessenbereiche", [])],
                "web_url": f"https://www.lobbyregister.bundestag.de/suche/{id_code}",
            }
        except Exception:
            return None
