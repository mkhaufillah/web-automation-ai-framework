"""
Custom exceptions for the web automation framework.
"""


class WebAutomationError(Exception):
    """Base exception for all framework errors."""


class ConfigError(WebAutomationError):
    """Configuration validation errors."""


class BrowserError(WebAutomationError):
    """Browser launch or lifecycle errors."""


class ElementError(WebAutomationError):
    """Element interaction failures."""


class TimeoutError(ElementError):
    """Element not found within timeout."""


class HealingError(WebAutomationError):
    """AI or heuristic healing failures."""


class HeuristicError(HealingError):
    """All heuristic fallback strategies exhausted."""


class LLMError(HealingError):
    """LLM-based healing failed (API, parsing, etc.)."""
