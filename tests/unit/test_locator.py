"""Unit tests for the Locator data class."""

import pytest

from webfw.locator import Locator


class TestLocator:

    def test_creates_with_test_id(self):
        loc = Locator("login", by_test_id="login-btn")
        assert loc.name == "login"
        assert loc.strategies() == [{"test_id": "login-btn"}]

    def test_multiple_strategies(self):
        loc = Locator("btn",
                      by_test_id="submit-btn",
                      by_role=("button", "Submit"),
                      by_text="Submit")
        strat = loc.strategies()
        assert len(strat) == 3
        assert strat[0] == {"test_id": "submit-btn"}
        assert strat[1] == {"role": "button", "name": "Submit"}
        assert strat[2] == {"text": "Submit"}

    def test_no_strategy_raises(self):
        with pytest.raises(ValueError):
            Locator("empty")

    def test_healed_locator_takes_priority(self):
        loc = Locator("test", by_test_id="old")
        loc.heal({"css": "#new"})
        assert loc.strategies()[0] == {"css": "#new"}

    def test_healing_context(self):
        loc = Locator(
            "login_btn",
            by_test_id="login-btn",
            description="The login button",
            parent_page="LoginPage",
        )
        ctx = loc.to_healing_context()
        assert ctx["name"] == "login_btn"
        assert ctx["page"] == "LoginPage"
        assert len(ctx["strategies"]) == 1
