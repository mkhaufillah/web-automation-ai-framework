"""
Heuristic fallback — tries alternative locator strategies when the primary fails.

This runs BEFORE the LLM healer — it's instant and costs nothing.
"""

from __future__ import annotations

import logging
from typing import Any

from webfw.core import HEURISTIC_PRIORITY, LocatorStrategy
from webfw.core.exceptions import HeuristicError

logger = logging.getLogger(__name__)


class HeuristicHealer:
    """
    Attempts alternative Playwright locator strategies in priority order.

    Strategy priority (most → least stable):
        test_id → role → label → placeholder → css → xpath → text → alt_text → title
    """

    def __init__(self, max_attempts: int = 3):
        self.max_attempts = max_attempts
        self._attempts = 0

    @property
    def exhausted(self) -> bool:
        return self._attempts >= self.max_attempts

    def reset(self) -> None:
        self._attempts = 0

    def heal(self, failed_strategies: list[dict[str, Any]]) -> dict[str, Any]:
        """
        Try the next unused strategy from the priority list.

        Args:
            failed_strategies: The locator strategies that already failed.

        Returns:
            A new locator dict with an alternative strategy.

        Raises:
            HeuristicError: when all fallback strategies are exhausted.
        """
        if self.exhausted:
            raise HeuristicError(
                f"Heuristic healing exhausted after {self.max_attempts} attempts"
            )

        # Collect which strategies have already been tried
        tried_keys = set()
        for s in failed_strategies:
            tried_keys.update(s.keys())

        # Find the first unused strategy from priority list
        available = [s for s in HEURISTIC_PRIORITY if s.value not in tried_keys]

        if self._attempts >= len(available):
            raise HeuristicError("All heuristic fallback strategies exhausted")

        chosen = available[self._attempts]
        self._attempts += 1

        # Build a sensible fallback locator
        healed = self._build_fallback(chosen, failed_strategies)

        logger.info("Heuristic #%d: tried %s → now trying %s",
                     self._attempts,
                     list(tried_keys),
                     chosen.value)
        return healed

    @staticmethod
    def _build_fallback(strategy: LocatorStrategy,
                        failed_strategies: list[dict[str, Any]]) -> dict[str, Any]:
        """Construct a locator dict for the given fallback strategy."""
        # Try to extract a meaningful value from the failed strategies
        original_value = ""
        for s in failed_strategies:
            for v in s.values():
                if isinstance(v, str) and v:
                    original_value = v
                    break
            if original_value:
                break

        if strategy == LocatorStrategy.ROLE:
            return {"role": "button", "name": original_value}

        if strategy == LocatorStrategy.XPATH and original_value:
            return {"xpath": f"//*[contains(text(), '{original_value}')]"}

        if strategy == LocatorStrategy.TEXT and original_value:
            return {"text": original_value}

        if strategy == LocatorStrategy.CSS and original_value:
            # Try treating it as an ID-based selector
            if not original_value.startswith("#") and not original_value.startswith("."):
                return {"css": f"[data-testid='{original_value}']"}
            return {"css": original_value}

        return {strategy.value: original_value or "*"}
