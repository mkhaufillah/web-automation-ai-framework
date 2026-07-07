"""
Locator — a single, web-focused element descriptor.

Each locator holds one or more Playwright-compatible strategies.
The framework tries them in order, falling back to healing on failure.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Optional


@dataclass
class Locator:
    """
    Describes a web element with a name and prioritized strategies.

    Strategies are listed in order of stability preference.
    The framework tries each strategy until one succeeds.

    Example:
        LOGIN_BUTTON = Locator(
            "Login button",
            by_test_id="login-btn",
            by_role=("button", "Sign in"),
            by_text="Sign in",
            description="Primary sign-in CTA on the landing page",
        )

        # Framework tries: test_id → role → text
    """

    name: str
    """Human-readable name (used in logs, healing context, reports)."""

    # ---- Locator strategies (ordered by preference) ----
    by_test_id: Optional[str] = None
    """data-testid attribute value. Most stable — prefer this."""

    by_role: Optional[tuple[str, str]] = None
    """ (role, name) tuple, e.g. ("button", "Submit")."""

    by_label: Optional[str] = None
    """<label> text or aria-label value."""

    by_placeholder: Optional[str] = None
    """placeholder attribute for input fields."""

    by_css: Optional[str] = None
    """CSS selector, e.g. "#my-id" or ".btn-primary"."""

    by_xpath: Optional[str] = None
    """XPath expression, e.g. "//button[@type='submit']"."""

    by_text: Optional[str] = None
    """Exact visible text content."""

    by_alt_text: Optional[str] = None
    """Alt text on images."""

    by_title: Optional[str] = None
    """Title attribute."""

    # ---- Metadata ----
    description: str = ""
    """What this element does — used as context for AI healing."""

    parent_page: str = ""
    """Page object class this belongs to (for healing context)."""

    # ---- Runtime ----
    _healed: Optional[dict[str, Any]] = None
    """Runtime: healed locator from a previous healing session."""

    def __post_init__(self):
        # Validate: at least one strategy must be set
        if not any([
            self.by_test_id, self.by_role, self.by_label,
            self.by_placeholder, self.by_css, self.by_xpath,
            self.by_text, self.by_alt_text, self.by_title,
        ]):
            raise ValueError(f"Locator '{self.name}' must have at least one strategy")

    def strategies(self) -> list[dict[str, Any]]:
        """Return all configured strategies as a list of {strategy: value} dicts.

        Ordered by stability. If a healed locator exists, it's returned first.
        """
        if self._healed:
            return [self._healed]

        strategies = []
        mapping = [
            ("test_id", self.by_test_id),
            ("role", self.by_role),
            ("label", self.by_label),
            ("placeholder", self.by_placeholder),
            ("css", self.by_css),
            ("xpath", self.by_xpath),
            ("text", self.by_text),
            ("alt_text", self.by_alt_text),
            ("title", self.by_title),
        ]
        for key, value in mapping:
            if value is not None:
                if key == "role":
                    # by_role is a tuple (role, name)
                    strategies.append({"role": value[0], "name": value[1]})
                else:
                    strategies.append({key: value})
        return strategies

    def heal(self, new_locator: dict[str, Any]) -> None:
        """Store a healed locator for this session."""
        self._healed = new_locator

    def to_healing_context(self) -> dict[str, Any]:
        """Serialize for the AI healer."""
        return {
            "name": self.name,
            "description": self.description,
            "page": self.parent_page,
            "strategies": self.strategies(),
        }

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result.pop("_healed", None)
        return result
