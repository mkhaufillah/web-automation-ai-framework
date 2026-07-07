"""
BaseElement — unified element wrapper with AI auto-healing.

Every element interaction automatically heals on failure:
    failed → heuristic fallback → LLM analysis → cache → retry
"""

from __future__ import annotations

import base64
import logging
from typing import Any, Optional

from playwright.sync_api import Locator as PwLocator, Page as PwPage, TimeoutError as PwTimeout

from webfw.core import DEFAULT_TIMEOUT_MS
from webfw.core.exceptions import ElementError
from webfw.healer import HealingOrchestrator
from webfw.locator import Locator

logger = logging.getLogger(__name__)

# Map Locator field names → Playwright locator methods
STRATEGY_RESOLVERS: dict[str, tuple] = {
    "test_id": ("get_by_test_id", None),
    "role": ("get_by_role", ("name",)),
    "label": ("get_by_label", None),
    "placeholder": ("get_by_placeholder", None),
    "css": ("locator", None),
    "xpath": ("locator", None),
    "text": ("get_by_text", None),
    "alt_text": ("get_by_alt_text", None),
    "title": ("locator", lambda v: f'[title="{v}"]'),
}


class BaseElement:
    """
    Wraps a Locator with auto-healing element interactions.

    Usage:
        btn = BaseElement(LoginPage.LOGIN_BTN, page, healing)
        btn.click()
        btn.type("hello")
        text = btn.text()
    """

    def __init__(
        self,
        locator: Locator,
        page: PwPage,
        healing: Optional[HealingOrchestrator] = None,
        timeout: int = DEFAULT_TIMEOUT_MS,
    ):
        self._locator = locator
        self._page = page
        self._healing = healing
        self._timeout = timeout

    # -- Properties --

    @property
    def name(self) -> str:
        return self._locator.name

    # -- Interaction API --

    def click(self, **kwargs) -> "BaseElement":
        self._do("click", **kwargs)
        return self

    def type(self, text: str, **kwargs) -> "BaseElement":
        self._do("fill", text=text, **kwargs)
        return self

    def clear(self, **kwargs) -> "BaseElement":
        self._do("clear", **kwargs)
        return self

    def text(self, **kwargs) -> str:
        return self._do("inner_text", **kwargs)

    def attribute(self, name: str, **kwargs) -> Optional[str]:
        return self._do("get_attribute", attr=name, **kwargs)

    def value(self, **kwargs) -> str:
        return self._do("input_value", **kwargs)

    def is_visible(self, **kwargs) -> bool:
        try:
            return self._do("is_visible", **kwargs)
        except ElementError:
            return False

    def is_enabled(self, **kwargs) -> bool:
        try:
            return self._do("is_enabled", **kwargs)
        except ElementError:
            return False

    def hover(self, **kwargs) -> "BaseElement":
        self._do("hover", **kwargs)
        return self

    def wait_until_visible(self, timeout: Optional[int] = None, **kwargs) -> "BaseElement":
        self._do("wait_for_visible", timeout=timeout, **kwargs)
        return self

    def select_option(self, value: str, **kwargs) -> "BaseElement":
        self._do("select_option", select_val=value, **kwargs)
        return self

    def scroll_into_view(self, **kwargs) -> "BaseElement":
        self._do("scroll_into_view", **kwargs)
        return self

    # -- Internal --

    def _do(self, action: str, **kwargs) -> Any:
        """Execute an action, triggering healing on failure."""
        try:
            el = self._resolve()
            return self._act(el, action, **kwargs)
        except ElementError:
            raise
        except PwTimeout as e:
            return self._heal_and_retry(action, **kwargs, _pw_error=e)
        except Exception as e:
            logger.warning("'%s' action='%s' failed: %s", self._locator.name, action, e)
            return self._heal_and_retry(action, **kwargs)

    def _resolve(self) -> PwLocator:
        """Find the element using the current (or healed) locator strategies."""
        for strategy in self._locator.strategies():
            pw_el = self._resolve_strategy(strategy)
            if pw_el is not None:
                try:
                    pw_el.wait_for(state="attached", timeout=self._timeout)
                    return pw_el
                except PwTimeout:
                    continue
        raise ElementError(
            f"'{self._locator.name}': all strategies exhausted"
        )

    def _resolve_strategy(self, strategy: dict[str, Any]) -> Optional[PwLocator]:
        """Resolve a single locator dict against the Playwright page."""
        for key, value in strategy.items():
            resolver = STRATEGY_RESOLVERS.get(key)
            if resolver is None:
                continue
            method_name, extra_fields = resolver
            method = getattr(self._page, method_name, None)
            if method is None:
                continue

            try:
                if method_name == "get_by_role":
                    el = method(value, name=strategy.get("name"))
                elif extra_fields:
                    # title: locator('[title="value"]')
                    el = method(extra_fields(value))
                else:
                    el = method(value)
                return el
            except Exception:
                continue
        return None

    @staticmethod
    def _act(el: PwLocator, action: str, **kwargs) -> Any:
        """Perform a named action on a resolved Playwright locator."""
        mapping = {
            "click": lambda: el.click(),
            "fill": lambda: el.fill(kwargs["text"]),
            "clear": lambda: el.clear(),
            "inner_text": lambda: el.inner_text(),
            "get_attribute": lambda: el.get_attribute(kwargs["attr"]),
            "input_value": lambda: el.input_value(),
            "is_visible": lambda: el.is_visible(),
            "is_enabled": lambda: el.is_enabled(),
            "hover": lambda: el.hover(),
            "wait_for_visible": lambda: el.wait_for(
                state="visible",
                timeout=kwargs.get("timeout", 10_000),
            ),
            "select_option": lambda: el.select_option(kwargs["select_val"]),
            "scroll_into_view": lambda: el.scroll_into_view_if_needed(),
        }
        fn = mapping.get(action)
        if fn is None:
            raise ElementError(f"Unknown action: {action}")
        return fn()

    def _heal_and_retry(self, action: str, **kwargs) -> Any:
        """Trigger healing pipeline, then retry the action."""
        if not self._healing:
            raise ElementError(
                f"'{self._locator.name}': action='{action}' failed, "
                f"and healing is disabled"
            )

        ctx = self._locator.to_healing_context()

        def get_source() -> str:
            try:
                return self._page.content()
            except Exception:
                return ""

        def get_screenshot() -> str:
            try:
                return base64.b64encode(
                    self._page.screenshot(full_page=True)
                ).decode("utf-8")
            except Exception:
                return ""

        result = self._healing.heal(
            element_context=ctx,
            get_page_source=get_source,
            get_screenshot=get_screenshot,
        )

        healed = result["locator"]
        self._locator.heal(healed)

        logger.info(
            "[HEAL] '%s' → %s via %s (%s)",
            self._locator.name, healed, result["source"], result.get("reason", "")
        )

        # Retry with healed locator
        el = self._resolve()
        return self._act(el, action, **kwargs)
