"""
Utilities — screenshot, logging, wait helpers.
"""

from __future__ import annotations

import base64
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from loguru import logger as _logger
from playwright.sync_api import Page

from webfw.core import DEFAULT_TIMEOUT_MS, DEFAULT_POLL_INTERVAL_MS
from webfw.core.exceptions import TimeoutError


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

class _InterceptHandler(logging.Handler):
    def emit(self, record: logging.Record) -> None:
        _logger.opt(depth=6, exception=record.exc_info).log(
            _logger.level(record.levelname).name, record.getMessage()
        )


def setup_logging(
    level: str = "INFO",
    file_path: str = "logs/framework.log",
    fmt: str = "{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}",
) -> None:
    _logger.remove()
    _logger.add(sys.stderr, level=level, format=fmt, colorize=True)
    Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    _logger.add(file_path, level=level, format=fmt, rotation="10 MB", retention="30 days")
    logging.basicConfig(handlers=[_InterceptHandler()], level=0, force=True)
    _logger.info("Logging: level=%s, file=%s", level, file_path)


# ---------------------------------------------------------------------------
# Screenshot
# ---------------------------------------------------------------------------

def screenshot_b64(page: Page) -> str:
    """Capture page as base64 PNG."""
    return base64.b64encode(page.screenshot(full_page=True)).decode("utf-8")


def save_screenshot(page: Page, name: str = "screenshot",
                    output_dir: str = "reports/screenshots/") -> Optional[str]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = out / f"{name}_{ts}.png"
    try:
        page.screenshot(path=str(path), full_page=True)
        return str(path)
    except Exception as e:
        _logger.warning("Screenshot failed: %s", e)
        return None


# ---------------------------------------------------------------------------
# Wait / retry
# ---------------------------------------------------------------------------

def wait_until(
    condition: Callable[[], Any],
    timeout: int = DEFAULT_TIMEOUT_MS,
    poll: int = DEFAULT_POLL_INTERVAL_MS,
    description: str = "condition",
) -> Any:
    deadline = time.monotonic() + timeout / 1000
    interval = poll / 1000
    while time.monotonic() < deadline:
        try:
            val = condition()
            if val:
                return val
        except Exception:
            pass
        time.sleep(interval)
    raise TimeoutError(f"Timed out ({timeout}ms) waiting for: {description}")


def retry(
    fn: Callable[[], Any],
    max_attempts: int = 3,
    delay_ms: int = 1000,
    backoff: float = 2.0,
) -> Any:
    last_ex = None
    delay = delay_ms / 1000
    for i in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as e:
            last_ex = e
            if i < max_attempts:
                _logger.warning("Retry %d/%d failed: %s", i, max_attempts, e)
                time.sleep(delay)
                delay *= backoff
    raise last_ex  # type: ignore
