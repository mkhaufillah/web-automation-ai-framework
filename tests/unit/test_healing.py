"""Unit tests for the healing pipeline."""

import json
import tempfile
from pathlib import Path

import pytest

from webfw.healer.heuristics import HeuristicHealer
from webfw.healer.cache import HealingCache
from webfw.healer import HealingOrchestrator
from webfw import Config


class TestHeuristics:

    def test_attempt_tracking(self):
        h = HeuristicHealer(max_attempts=2)
        assert h.exhausted is False

        h.heal([{"test_id": "x"}])
        assert h._attempts == 1

        h.reset()
        assert h._attempts == 0

    def test_skips_failed_strategies(self):
        h = HeuristicHealer(max_attempts=3)
        r1 = h.heal([{"test_id": "btn"}])
        # Should not return test_id since it already failed
        assert "test_id" not in r1
        assert "role" in r1 or "label" in r1

    def test_role_fallback(self):
        h = HeuristicHealer(max_attempts=1)
        result = h.heal([{"test_id": "btn"}])
        # First unused is ROLE
        assert "role" in result

    def test_exhausted(self):
        h = HeuristicHealer(max_attempts=999)
        # Use up all strategies
        tried = [{"test_id": "x"}, {"role": ("btn", "x")},
                 {"label": "x"}, {"placeholder": "x"},
                 {"css": "x"}, {"xpath": "x"},
                 {"text": "x"}, {"alt_text": "x"}, {"title": "x"}]
        with pytest.raises(Exception):
            for _ in range(20):
                h.heal(tried)


class TestCache:

    def test_hit_and_miss(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            p = f.name
        try:
            c = HealingCache(p)
            assert c.get("LoginPage", "BTN") is None
            c.set("LoginPage", "BTN", {"test_id": "btn"}, "high", "test")
            assert c.get("LoginPage", "BTN") == {"test_id": "btn"}
        finally:
            Path(p).unlink()

    def test_invalidate(self):
        c = HealingCache("/tmp/test_inv.json")
        c.set("P", "E", {"css": "#x"}, "high")
        c.invalidate("P", "E")
        assert c.get("P", "E") is None
        c.clear()

    def test_persistence(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            p = f.name
        try:
            c1 = HealingCache(p)
            c1.set("Pg", "El", {"test_id": "x"}, "high")
            del c1

            c2 = HealingCache(p)
            assert c2.get("Pg", "El") == {"test_id": "x"}
        finally:
            Path(p).unlink()


class TestOrchestrator:

    @pytest.fixture
    def config(self):
        cfg = Config()
        cfg.healing.llm.enabled = False
        cfg.healing.heuristics.max_attempts = 3
        cfg.healing.cache.db_path = "/tmp/test_orch.json"
        return cfg

    @pytest.fixture
    def orch(self, config):
        o = HealingOrchestrator(config)
        yield o
        if o._cache:
            o._cache.clear()

    def test_heuristic_returns_locator(self, orch):
        result = orch.heal(
            element_context={
                "name": "btn",
                "page": "LoginPage",
                "strategies": [{"test_id": "old-btn"}],
            },
            get_page_source=lambda: "<html></html>",
        )
        assert "locator" in result
        assert result["source"] == "heuristic"

    def test_cache_used_on_second_call(self, orch):
        ctx = {"name": "x", "page": "P", "strategies": [{"test_id": "x"}]}

        r1 = orch.heal(ctx, lambda: "<html></html>")
        assert r1["source"] == "heuristic"

        r2 = orch.heal(ctx, lambda: "<html></html>")
        assert r2["source"] == "cache", f"Expected cache, got {r2['source']}"

    def test_all_healing_disabled_raises(self):
        cfg = Config()
        cfg.healing.enabled = False
        cfg.healing.heuristics.enabled = False
        cfg.healing.llm.enabled = False
        cfg.healing.cache.enabled = False
        orch = HealingOrchestrator(cfg)

        with pytest.raises(Exception):
            orch.heal(
                {"name": "x", "page": "P", "strategies": []},
                lambda: "",
            )
