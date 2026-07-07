"""
Healing orchestrator — coordinates the full pipeline.

Flow:
    Cache check → Heuristic fallback → LLM healing → Cache save
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from webfw.core.config import Config
from webfw.core.exceptions import HealingError
from webfw.healer.heuristics import HeuristicHealer
from webfw.healer.llm_healer import LLMHealer
from webfw.healer.cache import HealingCache

logger = logging.getLogger(__name__)


class HealingOrchestrator:
    """
    Runs the healing pipeline and returns a corrected locator.

    Usage:
        healer = HealingOrchestrator(config)
        result = healer.heal(
            element_context={"name": "login_btn", ...},
            get_page_source=lambda: page.content(),
            get_screenshot=lambda: base64.b64encode(page.screenshot()),
        )
        healed_locator = result["locator"]
    """

    def __init__(self, config: Config):
        self.config = config
        self._heuristics = (
            HeuristicHealer(config.healing.heuristics.max_attempts)
            if config.healing.heuristics.enabled
            else None
        )
        self._llm = (
            LLMHealer(config)
            if config.healing.llm.enabled
            else None
        )
        self._cache = (
            HealingCache(config.healing.cache.db_path)
            if config.healing.cache.enabled
            else None
        )

    def heal(
        self,
        element_context: dict[str, Any],
        get_page_source: Callable[[], str],
        get_screenshot: Optional[Callable[[], str]] = None,
    ) -> dict[str, Any]:
        """
        Run the full healing pipeline.

        Returns:
            {"locator": {...}, "source": "cache"|"heuristic"|"llm"|"failed",
             "reason": "...", "confidence": "high"|"medium"|"low"}
        """
        page = element_context.get("page", "unknown")
        name = element_context.get("name", "unknown")

        # Phase 0: Cache
        if self._cache:
            cached = self._cache.get(page, name)
            if cached:
                logger.info("[HEAL] Cache hit: %s.%s", page, name)
                return {
                    "locator": cached,
                    "source": "cache",
                    "reason": "Reused previously healed locator",
                    "confidence": "high",
                }

        # Phase 1: Heuristics
        if self._heuristics:
            self._heuristics.reset()
            failed = element_context.get("strategies", [])
            for attempt in range(self.config.healing.heuristics.max_attempts):
                try:
                    healed = self._heuristics.heal(failed)
                    logger.info("[HEAL] Heuristic #%d: %s", attempt + 1, healed)

                    if self._cache:
                        self._cache.set(page, name, healed,
                                        confidence="medium",
                                        reason=f"Heuristic attempt #{attempt + 1}")

                    return {
                        "locator": healed,
                        "source": "heuristic",
                        "reason": f"Heuristic fallback #{attempt + 1}",
                        "confidence": "medium",
                    }
                except HealingError:
                    break
                except Exception as e:
                    logger.warning("Heuristic #%d error: %s", attempt + 1, e)

        # Phase 2: LLM
        if self._llm:
            try:
                page_source = get_page_source() if self.config.healing.llm.include_page_source else ""
                screenshot = get_screenshot() if (get_screenshot and self.config.healing.llm.include_screenshot) else None

                llm_result = self._llm.heal(element_context, page_source, screenshot)
                healed = llm_result.get("locator", {})
                confidence = llm_result.get("confidence", "medium")
                reason = llm_result.get("reason", "LLM-healed")

                if self._cache and healed:
                    self._cache.set(page, name, healed, confidence, reason)

                return {
                    "locator": healed,
                    "source": "llm",
                    "reason": reason,
                    "confidence": confidence,
                }
            except Exception as e:
                logger.error("[HEAL] LLM failed: %s", e)

        # All failed
        raise HealingError(
            f"All healing methods failed for '{name}' on '{page}'"
        )
