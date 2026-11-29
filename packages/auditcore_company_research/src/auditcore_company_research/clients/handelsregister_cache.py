"""Handelsregister client _HandelsregisterCache behavior."""

from __future__ import annotations

import json
from pathlib import Path

import requests

from .._shared import log


class _HandelsregisterCache:
    def __init__(self, api_key: str, session: requests.Session, cache_dir: str | None = None):
        self.api_key = api_key
        self.session = session
        self.session.headers.update({"x-api-key": api_key})
        self.cache_dir = Path(cache_dir) if cache_dir else Path(".hr_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, entity_id: str) -> Path:
        safe_id = entity_id.replace("/", "_").replace("\\", "_")
        return self.cache_dir / f"{safe_id}.json"

    def _load_cache(self, entity_id: str) -> dict[str, object] | None:
        path = self._cache_path(entity_id)
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                log.info(f"HR Cache HIT: '{data.get('name', entity_id)}' ({path.name})")
                if isinstance(data, dict):
                    return {str(key): value for key, value in data.items()}
            except (json.JSONDecodeError, OSError) as e:
                log.warning(f"HR Cache-Lesefehler: {e}")
        return None

    def _save_cache(self, entity_id: str, data: dict[str, object]) -> None:
        try:
            path = self._cache_path(entity_id)
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            log.info(f"HR Cache SAVED: {path.name}")
        except OSError as e:
            log.warning(f"HR Cache-Schreibfehler: {e}")

    def list_cache(self) -> list[str]:
        """Listet alle gecachten entity_ids."""
        return [p.stem for p in self.cache_dir.glob("*.json")]
