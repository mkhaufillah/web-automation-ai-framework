"""
Constants and enumerations.
"""

from enum import Enum


class BrowserType(str, Enum):
    CHROMIUM = "chromium"
    FIREFOX = "firefox"
    WEBKIT = "webkit"


class LocatorStrategy(str, Enum):
    """Playwright locator strategies ordered by stability preference."""

    TEST_ID = "test_id"          # data-testid (most stable)
    ROLE = "role"                # ARIA role + name
    LABEL = "label"              # <label> / aria-label
    PLACEHOLDER = "placeholder"  # placeholder attribute
    CSS = "css"                  # CSS selector
    XPATH = "xpath"              # XPath expression
    TEXT = "text"                # Visible text content
    ALT_TEXT = "alt_text"        # Image alt text
    TITLE = "title"              # Title attribute


# Priority order for heuristic fallbacks (most → least stable)
HEURISTIC_PRIORITY: list[LocatorStrategy] = [
    LocatorStrategy.TEST_ID,
    LocatorStrategy.ROLE,
    LocatorStrategy.LABEL,
    LocatorStrategy.PLACEHOLDER,
    LocatorStrategy.CSS,
    LocatorStrategy.XPATH,
    LocatorStrategy.TEXT,
    LocatorStrategy.ALT_TEXT,
    LocatorStrategy.TITLE,
]

# Timeouts
DEFAULT_TIMEOUT_MS = 10_000      # 10 seconds
DEFAULT_POLL_INTERVAL_MS = 500   # 0.5 seconds
AI_HEALING_TIMEOUT_MS = 30_000   # 30 seconds
