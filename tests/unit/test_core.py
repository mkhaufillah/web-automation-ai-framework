"""Unit tests for the config, exceptions, and constants."""

import os
import tempfile
from pathlib import Path

import pytest
import yaml

from webfw import Config, WebAutomationError, ConfigError, BrowserError, ElementError, TimeoutError, HealingError
from webfw.core import HEURISTIC_PRIORITY, LocatorStrategy, DEFAULT_TIMEOUT_MS


class TestConfig:

    def test_load_defaults(self):
        cfg = Config()
        assert cfg.browser == "chromium"
        assert cfg.healing.enabled is True

    def test_load_from_file(self):
        with tempfile.NamedTemporaryFile(suffix=".yaml", mode="w", delete=False) as f:
            yaml.dump({"browser": "firefox"}, f)
            p = f.name
        try:
            cfg = Config.load(p)
            assert cfg.browser == "firefox"
        finally:
            Path(p).unlink()

    def test_api_key_resolution(self, monkeypatch):
        monkeypatch.setenv("HEALING_API_KEY", "key-123")
        cfg = Config()
        assert cfg.healing.llm.resolved_api_key == "key-123"

    def test_api_key_fallback(self, monkeypatch):
        monkeypatch.delenv("HEALING_API_KEY", raising=False)
        monkeypatch.setenv("OPENAI_API_KEY", "openai-key")
        cfg = Config()
        assert cfg.healing.llm.resolved_api_key == "openai-key"

    def test_save_and_reload(self):
        with tempfile.NamedTemporaryFile(suffix=".yaml", mode="w", delete=False) as f:
            p = f.name
        try:
            cfg = Config(browser="webkit")
            cfg.save(p)
            cfg2 = Config.load(p)
            assert cfg2.browser == "webkit"
        finally:
            Path(p).unlink()


class TestExceptions:

    def test_hierarchy(self):
        assert issubclass(ConfigError, WebAutomationError)
        assert issubclass(BrowserError, WebAutomationError)
        assert issubclass(ElementError, WebAutomationError)
        assert issubclass(TimeoutError, ElementError)
        assert issubclass(HealingError, WebAutomationError)

    def test_message(self):
        assert str(TimeoutError("too slow")) == "too slow"


class TestConstants:

    def test_priority_order(self):
        assert HEURISTIC_PRIORITY[0] == LocatorStrategy.TEST_ID
        assert HEURISTIC_PRIORITY[-1] == LocatorStrategy.TITLE

    def test_default_timeout(self):
        assert DEFAULT_TIMEOUT_MS == 10_000
