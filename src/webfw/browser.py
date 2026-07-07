"""
Browser manager — Playwright lifecycle in one place.

Creates, manages, and tears down Playwright browser, context, and page.
"""

from __future__ import annotations

import atexit
import logging
from typing import Optional

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from webfw.core.config import Config
from webfw.core.exceptions import BrowserError

logger = logging.getLogger(__name__)


class BrowserManager:
    """
    Manages Playwright browser lifecycle.

    Usage:
        mgr = BrowserManager(config)
        page = mgr.start()
        # ... interact ...
        mgr.stop()
    """

    def __init__(self, config: Config):
        self.config = config
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        atexit.register(self.stop)

    @property
    def page(self) -> Page:
        if self._page is None:
            raise BrowserError("Browser not started. Call start() first.")
        return self._page

    def start(self) -> Page:
        """Launch browser, create context + page. Returns the Page."""
        if self._page:
            return self._page

        try:
            self._playwright = sync_playwright().start()
        except Exception as e:
            raise BrowserError(f"Failed to start Playwright: {e}") from e

        browser_type_name = self.config.browser
        browser_type = getattr(self._playwright, browser_type_name, None)
        if browser_type is None:
            raise BrowserError(f"Unsupported browser: {browser_type_name}")

        try:
            self._browser = browser_type.launch(
                headless=self.config.headless,
                slow_mo=self.config.slow_mo,
                args=["--disable-blink-features=AutomationControlled"],
            )
        except Exception as e:
            raise BrowserError(f"Failed to launch {browser_type_name}: {e}") from e

        vp = self.config.viewport
        self._context = self._browser.new_context(
            viewport={"width": vp["width"], "height": vp["height"]},
            locale=self.config.locale,
            timezone_id=self.config.timezone,
        )

        self._page = self._context.new_page()
        self._page.set_default_timeout(30_000)

        logger.info(
            "Browser started: %s (headless=%s, viewport=%sx%s)",
            browser_type_name,
            self.config.headless,
            vp["width"],
            vp["height"],
        )
        return self._page

    def stop(self) -> None:
        """Close everything cleanly."""
        if self._page:
            try:
                self._page.close()
            except Exception:
                pass
            self._page = None

        if self._context:
            try:
                self._context.close()
            except Exception:
                pass
            self._context = None

        if self._browser:
            try:
                self._browser.close()
            except Exception:
                pass
            self._browser = None

        if self._playwright:
            try:
                self._playwright.stop()
            except Exception:
                pass
            self._playwright = None

        logger.info("Browser stopped.")

    def restart(self) -> Page:
        """Restart browser (useful for session cleanup)."""
        self.stop()
        return self.start()
