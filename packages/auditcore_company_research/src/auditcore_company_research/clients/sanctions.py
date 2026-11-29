"""Sanctions source client."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import requests

from .._shared import log


class _SanctionsClient:
    """Prüft Unternehmen gegen die konsolidierte EU-Sanktionsliste (CFSP).

    Quelle: OpenSanctions (aggregiert EU Financial Sanctions Database)
    URL: https://www.opensanctions.org/datasets/eu_fsf/
    Rechtsgrundlage: Art. 63(2) VO (EU) 2021/1060
    """

    # OpenSanctions stellt täglich aktualisierte EU-Sanktionslisten bereit
    SANCTIONS_CSV_URL = "https://data.opensanctions.org/datasets/latest/eu_fsf/targets.simple.csv"
    # Fallback: Nur Namen als Textdatei (kleiner, schneller)
    SANCTIONS_NAMES_URL = "https://data.opensanctions.org/datasets/latest/eu_fsf/names.txt"

    def __init__(self, session: requests.Session, cache_dir: str | None = None):
        self.session = session
        self._entities: list[dict[str, object]] = []
        self._loaded_at: str = ""
        self.cache_dir = Path(cache_dir) if cache_dir else Path(".sanctions_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / "eu_fsf_targets_simple_cache.json"

    def _load_from_cache(self, max_age_hours: int = 24) -> bool:
        """Lädt Sanktionsdaten aus lokalem Cache, wenn frisch genug."""
        if not self.cache_file.exists():
            return False
        try:
            data = json.loads(self.cache_file.read_text(encoding="utf-8"))
            fetched_at = data.get("fetched_at", "")
            entities = data.get("entities", [])
            if not fetched_at or not isinstance(entities, list) or not entities:
                return False
            fetched_dt = datetime.fromisoformat(fetched_at)
            age_h = (datetime.now() - fetched_dt).total_seconds() / 3600.0
            if age_h > max_age_hours:
                log.info(f"  [SANCTIONS] Cache veraltet ({age_h:.1f}h), lade neu...")
                return False
            self._entities = entities
            self._loaded_at = data.get("loaded_at", fetched_at.replace("T", " ")[:16])
            log.info(
                f"  [SANCTIONS] Cache HIT: {len(self._entities)} Einträge "
                f"(Stand: {self._loaded_at}, Alter: {age_h:.1f}h)"
            )
            return True
        except Exception as e:
            log.warning(f"  [SANCTIONS] Cache-Lesefehler: {e}")
            return False

    def _save_cache(self) -> None:
        """Speichert geladene Sanktionsdaten lokal."""
        try:
            payload = {
                "fetched_at": datetime.now().isoformat(timespec="seconds"),
                "loaded_at": self._loaded_at,
                "entities": self._entities,
            }
            self.cache_file.write_text(
                json.dumps(payload, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            log.warning(f"  [SANCTIONS] Cache-Schreibfehler: {e}")

    def _ensure_loaded(self) -> None:
        """Load the current sanctions dataset once and retain a local cache."""
        if self._entities or self._load_from_cache():
            return
        log.info("  [SANCTIONS] Lade EU-Sanktionsliste (OpenSanctions)...")
        try:
            self._load_csv()
        except Exception as exc:
            log.error("  [SANCTIONS] CSV-Fehler: %s", exc)
            self._load_fallback_names()

    def _load_csv(self) -> None:
        import csv
        import io

        response = self.session.get(self.SANCTIONS_CSV_URL, timeout=60)
        response.raise_for_status()
        self._loaded_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        text = response.text
        delimiter = "," if '","' in text.split("\n", 1)[0] else ";"
        reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
        self._entities = [_entity_from_csv_row(row) for row in reader]
        self._entities = [entity for entity in self._entities if entity["name"]]
        log.info(
            "  [SANCTIONS] %s Einträge geladen (Stand: %s)",
            len(self._entities),
            self._loaded_at,
        )
        self._save_cache()

    def _load_fallback_names(self) -> None:
        try:
            log.info("  [SANCTIONS] Fallback: Lade names.txt...")
            response = self.session.get(self.SANCTIONS_NAMES_URL, timeout=30)
            response.raise_for_status()
            self._loaded_at = datetime.now().strftime("%Y-%m-%d %H:%M")
            self._entities = [
                _name_entity(line.strip()) for line in response.text.splitlines() if line.strip()
            ]
            log.info(
                "  [SANCTIONS] %s Namen geladen (Fallback, Stand: %s)",
                len(self._entities),
                self._loaded_at,
            )
            self._save_cache()
        except Exception as exc:
            log.error("  [SANCTIONS] Auch Fallback fehlgeschlagen: %s", exc)

    def search(self, company_name: str) -> list[dict[str, object]]:
        """Sucht nach einem Firmennamen in der Sanktionsliste (Fuzzy-Matching)."""
        self._ensure_loaded()
        if not self._entities:
            return []

        name_lower = company_name.lower().strip()
        name_parts = set(name_lower.split())
        matches = []

        for entity in self._entities:
            entity_value = entity.get("name", "")
            entity_name = entity_value.lower() if isinstance(entity_value, str) else ""
            # Exact substring match
            if name_lower in entity_name or entity_name in name_lower:
                matches.append({**entity, "match_type": "exact"})
                continue
            # Word overlap match (mindestens 2 Wörter übereinstimmend)
            entity_parts = set(entity_name.split())
            overlap = name_parts & entity_parts
            # Filter common words
            common_words = {
                "gmbh",
                "co",
                "kg",
                "ag",
                "se",
                "ltd",
                "inc",
                "mbh",
                "ohg",
                "ug",
                "und",
                "and",
                "the",
                "der",
                "die",
                "das",
                "&",
                "e.v.",
                "e.v",
                "kgaa",
            }
            meaningful_overlap = overlap - common_words
            if len(meaningful_overlap) >= 2:
                matches.append(
                    {
                        **entity,
                        "match_type": "word_overlap",
                        "overlap_words": list(meaningful_overlap),
                    }
                )

        return matches

    @property
    def loaded_at(self) -> str:
        return self._loaded_at


def _entity_from_csv_row(row: dict[str, str]) -> dict[str, object]:
    name = (
        row.get("caption", "") or row.get("name", "") or row.get("nameAlias_wholeName", "")
    ).strip()
    return {
        "name": name,
        "type": row.get("schema", row.get("subjectType", "")),
        "programme": row.get("sanctions", row.get("programme", "")),
        "listed_since": row.get("first_seen", row.get("regulation_entryIntoForceDate", "")),
        "remark": (row.get("countries", "") or "")[:200],
        "dataset": row.get("dataset", "eu_fsf"),
    }


def _name_entity(name: str) -> dict[str, object]:
    return {
        "name": name,
        "type": "",
        "programme": "",
        "listed_since": "",
        "remark": "",
        "dataset": "eu_fsf",
    }
