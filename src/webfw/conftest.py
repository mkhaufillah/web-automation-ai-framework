"""
Pytest conftest — framework fixtures, hooks, and CLI options.
"""

from __future__ import annotations

import logging
from typing import Generator, Optional

import pytest
from _pytest.config.argparsing import Parser
from _pytest.nodes import Item

from webfw.browser import BrowserManager
from webfw.core.config import Config
from webfw.healer import HealingOrchestrator
from webfw.utils import setup_logging

logger = logging.getLogger(__name__)


def pytest_addoption(parser: Parser) -> None:
    parser.addoption("--config", default="config/config.yaml",
                     help="Config file path")
    parser.addoption("--headless", action="store_true", default=None,
                     help="Run browser in headless mode")
    parser.addoption("--disable-healing", action="store_true", default=False,
                     help="Disable AI auto-healing")
    parser.addoption("--heal-cache", default=None,
                     help="Custom healing cache path")


def pytest_configure(config: pytest.Config) -> None:
    cfg_path = config.getoption("--config")
    try:
        cfg = Config.load(cfg_path)
        setup_logging(level=cfg.logging.level, file_path=cfg.logging.file)
    except Exception:
        setup_logging()


def pytest_collection_modifyitems(items: list[Item]) -> None:
    for item in items:
        if item.get_closest_marker("web"):
            item.user_properties.append(("platform", "web"))


# -- Session-scoped fixtures --

@pytest.fixture(scope="session")
def webfw_config(request: pytest.FixtureRequest) -> Config:
    cfg = Config.load(request.config.getoption("--config"))

    headless = request.config.getoption("--headless")
    if headless is not None:
        cfg.headless = headless

    if request.config.getoption("--disable-healing"):
        cfg.healing.enabled = False

    cache_path = request.config.getoption("--heal-cache")
    if cache_path:
        cfg.healing.cache.db_path = cache_path

    logger.info("Config: headless=%s, healing=%s",
                cfg.headless, cfg.healing.enabled)
    return cfg


@pytest.fixture(scope="session")
def webfw_browser(webfw_config: Config) -> Generator[BrowserManager, None, None]:
    mgr = BrowserManager(webfw_config)
    mgr.start()
    logger.info("Browser started: %s (headless=%s)",
                webfw_config.browser, webfw_config.headless)
    yield mgr
    mgr.stop()
    logger.info("Browser stopped.")


@pytest.fixture(scope="session")
def webfw_healing(webfw_config: Config) -> Optional[HealingOrchestrator]:
    if not webfw_config.healing.enabled:
        logger.info("Healing disabled.")
        return None
    orch = HealingOrchestrator(webfw_config)
    logger.info("Healing: heuristics=%s, llm=%s, cache=%s",
                webfw_config.healing.heuristics.enabled,
                webfw_config.healing.llm.enabled,
                webfw_config.healing.cache.enabled)
    return orch


# -- Failure hooks --

@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item: Item, call: pytest.CallInfo) -> Generator:
    outcome = yield
    report = outcome.get_result()

    if report.when == "call" and report.failed:
        try:
            browser = item._request.getfixturevalue("webfw_browser")
            page = browser.page
            test_name = item.nodeid.replace("::", "_").replace("/", "_")
            from webfw.utils import save_screenshot
            ss = save_screenshot(page, name=f"FAILED_{test_name}")
            if ss:
                report.user_properties.append(("screenshot", ss))
                logger.error("Screenshot saved: %s", ss)
        except Exception as e:
            logger.warning("Failed capture: %s", e)
