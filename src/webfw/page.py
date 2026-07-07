"""
BasePage — foundation for all page objects.

Provides element creation, navigation, and page-level utilities.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from playwright.sync_api import Page as PwPage

from webfw.browser import BrowserManager
from webfw.core import DEFAULT_TIMEOUT_MS
from webfw.core.config import Config
from webfw.elements import BaseElement
from webfw.healer import HealingOrchestrator
from webfw.locator import Locator

logger = logging.getLogger(__name__)


class BasePage:
    """
    Base class for all page objects.

    Example:
        class LoginPage(BasePage):
            USERNAME = Locator("Username", by_placeholder="Email")
            PASSWORD = Locator("Password", by_placeholder="Password")
            LOGIN_BTN = Locator("Login", by_test_id="login-btn")

            def login(self, user: str, pwd: str):
                self.element(self.USERNAME).type(user)
                self.element(self.PASSWORD).type(pwd)
                self.element(self.LOGIN_BTN).click()
    """

    def __init__(
        self,
        browser_mgr: BrowserManager,
        config: Config,
        healing: Optional[HealingOrchestrator] = None,
    ):
        self._browser = browser_mgr
        self._config = config
        self._healing = healing

    # -- Page-level API --

    @property
    def driver(self) -> PwPage:
        """The underlying Playwright Page."""
        return self._browser.page

    @property
    def config(self) -> Config:
        return self._config

    @property
    def healing(self) -> Optional[HealingOrchestrator]:
        return self._healing

    def open(self, url: str) -> "BasePage":
        """Navigate to a URL. If relative, prepend base_url."""
        if not url.startswith("http"):
            base = self._config.base_url.rstrip("/")
            url = f"{base}/{url.lstrip('/')}"
        self.driver.goto(url, wait_until="networkidle")
        logger.info("Navigated to: %s", url)
        return self

    def refresh(self) -> "BasePage":
        self.driver.reload()
        return self

    def title(self) -> str:
        return self.driver.title()

    def url(self) -> str:
        return self.driver.url

    def source(self) -> str:
        return self.driver.content()

    def screenshot(self, path: Optional[str] = None) -> bytes:
        return self.driver.screenshot(path=path, full_page=True)

    def wait_for_load(self, state: str = "networkidle") -> "BasePage":
        self.driver.wait_for_load_state(state)
        return self

    # -- Element factory --

    def element(
        self,
        locator: Locator,
        timeout: int = DEFAULT_TIMEOUT_MS,
    ) -> BaseElement:
        """Create a BaseElement with auto-healing."""
        return BaseElement(
            locator=locator,
            page=self.driver,
            healing=self._healing,
            timeout=timeout,
        )

    # -- Script --

    def execute_js(self, script: str, *args) -> Any:
        return self.driver.evaluate(script, *args)
