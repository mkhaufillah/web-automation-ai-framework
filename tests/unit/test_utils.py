"""Unit tests for utility functions."""

import time
import tempfile
from pathlib import Path

import pytest

from webfw.utils import wait_until, retry
from webfw.core.exceptions import TimeoutError


class TestWaitUntil:

    def test_returns_when_condition_true(self):
        result = wait_until(lambda: True, timeout=1000)
        assert result is True

    def test_returns_value(self):
        result = wait_until(lambda: "done", timeout=1000)
        assert result == "done"

    def test_timeout_raises(self):
        with pytest.raises(TimeoutError):
            wait_until(lambda: False, timeout=100, poll=50)

    def test_ignores_exceptions_until_timeout(self):
        calls = [0]
        def flaky():
            calls[0] += 1
            if calls[0] < 3:
                raise ValueError("not yet")
            return "ok"
        result = wait_until(flaky, timeout=5000, poll=10)
        assert result == "ok"


class TestRetry:

    def test_succeeds_on_first_try(self):
        result = retry(lambda: "ok", max_attempts=3)
        assert result == "ok"

    def test_retries_on_failure(self):
        calls = [0]
        def flaky():
            calls[0] += 1
            if calls[0] < 3:
                raise ValueError("nope")
            return "ok"
        result = retry(flaky, max_attempts=5, delay_ms=10)
        assert result == "ok"
        assert calls[0] == 3

    def test_exhausts_retries(self):
        def always_fails():
            raise ValueError("always")
        with pytest.raises(ValueError):
            retry(always_fails, max_attempts=2, delay_ms=10)
