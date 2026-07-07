"""
Framework package root.
"""

from webfw.core.config import Config
from webfw.core.exceptions import (
    WebAutomationError,
    ConfigError,
    BrowserError,
    ElementError,
    TimeoutError,
    HealingError,
)

__all__ = [
    "Config",
    "WebAutomationError",
    "ConfigError",
    "BrowserError",
    "ElementError",
    "TimeoutError",
    "HealingError",
]
