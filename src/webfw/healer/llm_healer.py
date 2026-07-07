"""
LLM-powered element locator healing.

When heuristic fallbacks fail, this module sends a screenshot + page source
to an LLM and asks it to identify the correct element.
"""

from __future__ import annotations

import base64
import json
import logging
import re
from typing import Any, Optional

from webfw.core.config import Config
from webfw.core.exceptions import LLMError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt for the LLM
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are an expert test automation engineer. Your task is to diagnose why a Playwright element locator failed and provide a corrected locator.

## Input
1. **Element context**: name, description, page, and the locator strategies that failed
2. **Page source**: the current HTML of the page
3. **Screenshot**: (optional) a screenshot of the page

## Instructions
Analyze the HTML and screenshot to find the correct element. Return ONLY valid JSON.

## Valid locator formats
- `{"test_id": "value"}` — data-testid attribute (prefer this)
- `{"css": "selector"}` — CSS selector
- `{"xpath": "//xpath"}` — XPath
- `{"text": "exact text"}` — visible text
- `{"role": "button", "name": "Submit"}` — ARIA role + accessible name
- `{"label": "Email"}` — label or aria-label
- `{"placeholder": "Enter text"}` — placeholder
- `{"alt_text": "logo"}` — alt text
- `{"title": "tooltip"}` — title attribute

## Rules
1. The HTML is ground truth — use it primarily
2. Prefer stable selectors: test_id > role > label > css > xpath > text
3. If the element likely changed (different text/position/structure), explain in `reason`
4. Set confidence to "low" if you're guessing

## Response JSON
```json
{
  "locator": {"strategy": "value"},
  "reason": "What changed and why this locator works",
  "confidence": "high" | "medium" | "low"
}
```"""


class LLMHealer:
    """
    Sends page context to an LLM and returns a corrected locator.

    Supports OpenAI API (and compatibles) and LiteLLM (Ollama, vLLM, etc.).
    """

    def __init__(self, config: Config):
        llm_config = config.healing.llm
        self._model = llm_config.model
        self._provider = llm_config.provider
        self._api_key = llm_config.resolved_api_key
        self._api_base = llm_config.api_base
        self._temperature = llm_config.temperature
        self._max_tokens = llm_config.max_tokens
        self._timeout = llm_config.timeout
        self._include_screenshot = llm_config.include_screenshot
        self._include_source = llm_config.include_page_source

    def heal(
        self,
        element_context: dict[str, Any],
        page_source: str,
        screenshot_b64: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Call the LLM to heal a locator.

        Returns:
            {"locator": {...}, "reason": "...", "confidence": "high|medium|low"}

        Raises:
            LLMError on API failure or invalid response.
        """
        if not self._api_key:
            raise LLMError(
                "LLM healing enabled but no API key. "
                "Set HEALING_API_KEY, OPENAI_API_KEY, or healing.llm.api_key."
            )

        messages = self._build_messages(element_context, page_source, screenshot_b64)

        try:
            raw = self._call_llm(messages)
        except Exception as e:
            raise LLMError(f"LLM API call failed: {e}") from e

        return self._parse(raw)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _build_messages(
        self,
        ctx: dict[str, Any],
        page_source: str,
        screenshot_b64: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Build the chat messages for the LLM."""

        user_text = (
            f"## Element Context\n"
            f"- **Name**: {ctx.get('name', 'unknown')}\n"
            f"- **Description**: {ctx.get('description', 'N/A')}\n"
            f"- **Page**: {ctx.get('page', 'N/A')}\n"
            f"- **Failed strategies**: {json.dumps(ctx.get('strategies', []))}\n\n"
            f"## Page Source\n"
            f"```html\n{page_source[:8000]}\n```\n"
            f"{'--- (truncated)' if len(page_source) > 8000 else ''}"
        )

        content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]

        if screenshot_b64 and self._include_screenshot:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{screenshot_b64}",
                    "detail": "high",
                },
            })

        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ]

    def _call_llm(self, messages: list[dict[str, Any]]) -> str:
        if self._provider == "litellm":
            return self._call_litellm(messages)
        return self._call_openai(messages)

    def _call_openai(self, messages: list[dict[str, Any]]) -> str:
        from openai import OpenAI

        kwargs = {"api_key": self._api_key}
        if self._api_base:
            kwargs["base_url"] = self._api_base

        client = OpenAI(**kwargs)
        resp = client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=self._temperature,
            max_tokens=self._max_tokens,
            timeout=self._timeout,
        )
        return resp.choices[0].message.content or ""

    def _call_litellm(self, messages: list[dict[str, Any]]) -> str:
        from litellm import completion

        resp = completion(
            model=self._model,
            messages=messages,
            temperature=self._temperature,
            max_tokens=self._max_tokens,
            timeout=self._timeout,
            api_key=self._api_key,
            base_url=self._api_base or None,
        )
        return resp.choices[0].message.content or ""

    @staticmethod
    def _parse(raw: str) -> dict[str, Any]:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise LLMError(f"No JSON in LLM response:\n{raw[:500]}")

        try:
            data = json.loads(match.group())
        except json.JSONDecodeError as e:
            raise LLMError(f"Failed to parse LLM JSON: {e}\n{raw[:500]}")

        if "locator" not in data:
            raise LLMError(f"LLM response missing 'locator': {data}")

        return data
