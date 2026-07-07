"""
Example page object — Login page.

Illustrates the Locator API + page interaction patterns.
"""

from webfw.locator import Locator
from webfw.page import BasePage


class LoginPage(BasePage):
    """Example login page with typed locators."""

    URL = "/login"

    USERNAME = Locator(
        "Username / Email",
        by_placeholder="Email address",
        by_label="Email",
        by_test_id="email-input",
        description="Email or username text field",
        parent_page="LoginPage",
    )

    PASSWORD=Locator"password-input",
        by_placeholder="Password",
        by_label="Password",
        description="Password field",
        parent_page="LoginPage",
    )

    LOGIN_BTN = Locator(
        "Sign in button",
        by_test_id="login-btn",
        by_role=("button", "Sign in"),
        by_text="Sign in",
        description="Primary sign-in CTA",
        parent_page="LoginPage",
    )

    ERROR_MSG = Locator(
        "Error message",
        by_test_id="login-error",
        description="Visible error text on login failure",
        parent_page="LoginPage",
    )

    FORGOT_LINK = Locator(
        "Forgot password link",
        by_role=("link", "Forgot password?"),
        by_text="Forgot password?",
        description="Password reset navigation link",
        parent_page="LoginPage",
    )

    REMEMBER_ME = Locator(
        "Remember me checkbox",
        by_label="Remember me",
        by_test_id="remember-me",
        description="Stay logged in toggle",
        parent_page="LoginPage",
    )

    # -- Actions --

    def open_login(self, base_url: str) -> "LoginPage":
        return self.open(f"{base_url}{self.URL}")

    def enter_username(self, username: str) -> "LoginPage":
        self.element(self.USERNAME).type(username)
        return self

    def enter_password(self, password: str) -> "LoginPage":
        self.element(self.PASSWORD).type(password)
        return self

    def click_login(self) -> "LoginPage":
        self.element(self.LOGIN_BTN).click()
        return self

    def login(self, username: str, password: str) -> "LoginPage":
        return self.enter_username(username).enter_password(password).click_login()

    def has_error(self) -> bool:
        return self.element(self.ERROR_MSG).is_visible()

    def error_text(self) -> str:
        return self.element(self.ERROR_MSG).text()
