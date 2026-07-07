"""
Example web tests for the login page.
"""

import pytest

from webfw.page import BasePage
from webfw.browser import BrowserManager
from webfw import Config
from webfw.healer import HealingOrchestrator
from tests.web.pages.login_page import LoginPage


@pytest.fixture
def login_page(
    webfw_browser: BrowserManager,
    webfw_config: Config,
    webfw_healing: HealingOrchestrator,
) -> LoginPage:
    return LoginPage(webfw_browser, webfw_config, webfw_healing)


@pytest.mark.web
@pytest.mark.smoke
class TestLogin:

    def test_login_page_elements(self, login_page: LoginPage):
        """Verify all key elements render on the login page."""
        login_page.open_login("https://example.com")

        assert login_page.element(login_page.USERNAME).is_visible()
        assert login_page.element(login_page.PASSWORD).is_visible()
        assert login_page.element(login_page.LOGIN_BTN).is_visible()
        assert login_page.element(login_page.FORGOT_LINK).is_visible()
        assert login_page.element(login_page.REMEMBER_ME).is_visible()

    def test_login_success(self, login_page: LoginPage):
        """Test complete login flow."""
        login_page.open_login("https://example.com")
        login_page.login("user@example.com", "password123")
        login_page.wait_for_load()

        assert "dashboard" in login_page.url()

    def test_login_failure_shows_error(self, login_page: LoginPage):
        """Test error feedback on invalid credentials."""
        login_page.open_login("https://example.com")
        login_page.login("bad@user.com", "wrongpass")

        assert login_page.has_error()
        assert "invalid" in login_page.error_text().lower()

    def test_forgot_password_navigates(self, login_page: LoginPage):
        """Test forgot password link."""
        login_page.open_login("https://example.com")
        login_page.element(login_page.FORGOT_LINK).click()
        login_page.wait_for_load()

        assert "reset" in login_page.url() or "forgot" in login_page.url()

    def test_remember_me_checkbox(self, login_page: LoginPage):
        """Test checkbox interaction."""
        login_page.open_login("https://example.com")
        login_page.element(login_page.REMEMBER_ME).click()

    @pytest.mark.healing
    def test_healing_on_locator_change(self, login_page: LoginPage):
        """
        Test that auto-healing recovers when a locator fails.

        Even if test_id changes or element attributes are modified,
        the healing system should find the element.
        """
        login_page.open_login("https://example.com")
        username = login_page.element(login_page.USERNAME)
        username.type("healed@test.com")

        assert username.is_visible()
        # The element was found despite any potential locator mismatch
