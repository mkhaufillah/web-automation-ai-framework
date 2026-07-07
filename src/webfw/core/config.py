"""
Web Automation AI Framework — Core Configuration.

Loads from config/config.yaml with environment variable overrides.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import ClassVar, Optional

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class _HeuristicConfig(BaseSettings):
    enabled: bool = True
    max_attempts: int = 3


class _LLMConfig(BaseSettings):
    enabled: bool = True
    provider: str = "openai"
    model: str = "gpt-4o-mini"
    api_key: str = ""
    api_base: str = ""
    temperature: float = 0.1
    max_tokens: int = 500
    timeout: int = 15
    include_screenshot: bool = True
    include_page_source: bool = True

    @property
    def resolved_api_key(self) -> str:
        return (
            self.api_key
            or os.getenv("HEALING_API_KEY")
            or os.getenv("OPENAI_API_KEY", "")
        )


class _CacheConfig(BaseSettings):
    enabled: bool = True
    db_path: str = ".healing_cache.json"


class _HealingConfig(BaseSettings):
    enabled: bool = True
    heuristics: _HeuristicConfig = _HeuristicConfig()
    llm: _LLMConfig = _LLMConfig()
    cache: _CacheConfig = _CacheConfig()


class _ReportingConfig(BaseSettings):
    enabled: bool = True
    output_dir: str = "reports/"
    screenshots: bool = True


class _LoggingConfig(BaseSettings):
    level: str = "INFO"
    file: str = "logs/framework.log"
    format: str = "{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}"


class Config(BaseSettings):
    """
    Central configuration for the web automation framework.

    Priority: env vars > config.yaml > defaults.

    Usage:
        cfg = Config.load("config/config.yaml")
        cfg = Config()  # uses defaults + env overrides only
    """

    model_config = SettingsConfigDict(
        env_prefix="WEBFW_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    _config_path: ClassVar[Optional[Path]] = None

    # Browser
    browser: str = "chromium"
    headless: bool = False
    viewport: dict = Field(default_factory=lambda: {"width": 1280, "height": 720})
    locale: str = "en-US"
    timezone: str = "Asia/Jakarta"
    base_url: str = ""
    screenshot_on_failure: bool = True
    slow_mo: int = 0

    # Sub-configs
    healing: _HealingConfig = _HealingConfig()
    reporting: _ReportingConfig = _ReportingConfig()
    logging: _LoggingConfig = _LoggingConfig()

    @classmethod
    def load(cls, path: str | Path = "config/config.yaml") -> "Config":
        config_path = Path(path)
        cls._config_path = config_path

        raw = {}
        if config_path.exists():
            with open(config_path) as f:
                raw = yaml.safe_load(f) or {}

        return cls(**raw)

    def save(self, path: str | Path | None = None) -> None:
        target = Path(path or self._config_path or "config/config.yaml")
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w") as f:
            yaml.dump(
                self.model_dump(mode="python"),
                f,
                default_flow_style=False,
                allow_unicode=True,
                indent=2,
            )
