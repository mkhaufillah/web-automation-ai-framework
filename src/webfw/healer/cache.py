"""
Healing cache — persists corrected locators so future runs don't re-heal.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


class HealingCache:
    """
    File-based cache for healed locators.

    Key format: "{page_name}.{element_name}"
    """

    def __init__(self, db_path: str = ".healing_cache.json"):
        self._path = Path(db_path)
        self._data: dict[str, dict[str, Any]] = {}
        self._load()

    def get(self, page: str, element: str) -> Optional[dict[str, Any]]:
        """Return cached locator, or None."""
        key = self._key(page, element)
        entry = self._data.get(key)
        if entry:
            logger.debug("Cache HIT: %s", key)
            return entry["locator"]
        logger.debug("Cache MISS: %s", key)
        return None

    def set(self, page: str, element: str, locator: dict[str, Any],
            confidence: str = "medium", reason: str = "") -> None:
        key = self._key(page, element)
        self._data[key] = {
            "locator": locator,
            "confidence": confidence,
            "reason": reason,
            "healed_at": datetime.now().isoformat(),
        }
        self._save()
        logger.info("Cache SAVED: %s → %s", key, locator)

    def invalidate(self, page: str, element: str) -> None:
        key = self._key(page, element)
        self._data.pop(key, None)
        self._save()

    def clear(self) -> None:
        self._data.clear()
        self._save()

    def all(self) -> dict[str, dict[str, Any]]:
        return dict(self._data)

    # ------------------------------------------------------------------

    @staticmethod
    def _key(page: str, element: str) -> str:
        return f"{page}.{element}"

    def _load(self) -> None:
        if self._path.exists() and self._path.stat().st_size > 0:
            try:
                with open(self._path) as f:
                    self._data = json.load(f)
                logger.info("Loaded %d cache entries", len(self._data))
            except (json.JSONDecodeError, OSError) as e:
                logger.warning("Cache load failed: %s", e)
                self._data = {}

    def _save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._path, "w") as f:
                json.dump(self._data, f, indent=2, default=str)
        except OSError as e:
            logger.warning("Cache save failed: %s", e)
