# 🌐 Web Automation AI Framework

**Playwright-powered web automation framework with AI-driven element auto-healing.**

When a test breaks because a button's ID changed or a CSS selector went stale, this framework doesn't just fail — it **heals itself** using a smart fallback pipeline and, when needed, an LLM that reads the page like a human would.

---

## ✨ Features at a Glance

| Feature | What it does |
|---|---|
| **🧠 AI Auto-Healing** | When element locators fail, heuristics try alternatives. If those fail, an LLM (GPT-4o, Claude, Ollama, etc.) analyzes the screenshot + HTML to find the right element. |
| **⚡ Heuristic Fallback** | First tries `test_id → role → label → placeholder → css → xpath → text → ...` automatically, without any API cost. |
| **💾 Healing Cache** | Healed locators are persisted to disk. Next test run uses them directly — no re-healing. |
| **🥇 Playwright Native** | Full Playwright API underneath. No abstraction leaks, no performance tax. |
| **📦 Clean POM** | Type-safe locators with clear strategy ordering. Page objects are plain Python classes. |
| **📸 Auto-Artifacts** | Screenshots and logs captured automatically on every test failure. |
| **🔌 Pluggable LLM** | Supports OpenAI, OpenAI-compatible (Groq, Together, etc.), and LiteLLM (Ollama, vLLM, Anthropic, Google). |

---

## 📋 Architecture

```
web-automation-ai-framework/
├── src/webfw/                        # ← Framework core
│   ├── core/
│   │   ├── config.py                 # YAML + env configuration
│   │   ├── exceptions.py             # 8 typed exception classes
│   │   └── __init__.py               # Constants, enums, timeouts
│   ├── locator.py                    # Multi-strategy element descriptor
│   ├── browser.py                    # Playwright lifecycle manager
│   ├── healer/
│   │   ├── __init__.py               # Orchestrator (cache→heuristic→LLM)
│   │   ├── heuristics.py             # Zero-cost fallback strategies
│   │   ├── llm_healer.py             # LLM-based healing (vision + HTML)
│   │   └── cache.py                  # Persisted healing cache (JSON)
│   ├── elements.py                   # BaseElement with auto-healing
│   ├── page.py                       # BasePage for POM
│   ├── utils.py                      # Logging, screenshot, wait/retry
│   └── conftest.py                   # Pytest fixtures & hooks
├── tests/
│   ├── unit/                         # 31 unit tests (no browser needed)
│   │   ├── test_core.py
│   │   ├── test_locator.py
│   │   ├── test_healing.py
│   │   └── test_utils.py
│   └── web/                          # Example web tests
│       ├── pages/
│       │   └── login_page.py
│       └── test_login.py
├── config/config.yaml                # Default configuration
├── conftest.py                       # Root conftest (delegates)
└── requirements.txt
```

### Healing Pipeline — Visual Flow

```
Element action fails (locator can't find element)
    │
    ▼
┌─────────────────────────────────────┐
│ 1. HEALING CACHE CHECK              │  ← Instant. Checks if this
│    Hit? → Use cached locator        │    element was healed before
└─────────────┬───────────────────────┘
              │ Miss
              ▼
┌─────────────────────────────────────┐
│ 2. HEURISTIC FALLBACK               │  ← Free. Tries alternative
│    test_id → role → label → css...  │    strategies in priority order
│    (max_attempts configured)         │
└─────────────┬───────────────────────┘
              │ All strategies fail
              ▼
┌─────────────────────────────────────┐
│ 3. LLM VISION HEALING               │  ← ~$0.01/call with GPT-4o-mini
│    Sends to LLM:                    │
│    • Element context (name, desc)   │
│    • Page HTML source               │
│    • Screenshot (optional)          │
│    → LLM returns corrected locator  │
└─────────────┬───────────────────────┘
              │ Success
              ▼
┌─────────────────────────────────────┐
│ 4. CACHE & RETRY                    │
│    • Save healed locator to cache   │
│    • Retry the action               │
│    • Test continues normally        │
└─────────────────────────────────────┘
```

---

## 🚀 Quick Start

### 1. Install

```bash
# Clone
git clone https://github.com/mkhaufillah/web-automation-ai-framework.git
cd web-automation-ai-framework

# Virtual env
python3 -m venv .venv
source .venv/bin/activate

# Dependencies
pip install -r requirements.txt

# Playwright browsers
playwright install chromium
```

### 2. Configure

Edit `config/config.yaml`:

```yaml
browser: chromium        # chromium | firefox | webkit
headless: true           # false to watch tests

healing:
  enabled: true
  llm:
    api_key: "${OPENAI_API_KEY}"     # or set env: HEALING_API_KEY
    model: gpt-4o-mini
```

### 3. Run Tests

```bash
# Unit tests (no browser needed)
pytest tests/unit/ -v

# Web tests with browser
pytest tests/web/ --headless -v

# With AI healing disabled (see raw failures)
pytest tests/web/ --disable-healing -v
```

---

## 🧪 Writing Tests

### Locator — The Core Building Block

```python
from webfw.locator import Locator

# Single strategy
USERNAME = Locator("Username", by_test_id="email-input")

# Multiple fallback strategies (tried in order)
LOGIN_BTN = Locator(
    "Login button",
    by_test_id="login-button",           # 1st: most stable
    by_role=("button", "Sign in"),       # 2nd: ARIA role
    by_text="Sign in",                   # 3rd: visible text
    description="Primary CTA on login",  # for AI healing context
    parent_page="LoginPage",             # for AI healing context
)
```

**Strategy priorities** (tried left → right):

| Strategy | Field | Example |
|---|---|---|
| `test_id` | `by_test_id` | `"login-button"` |
| `role` | `by_role` | `("button", "Sign in")` |
| `label` | `by_label` | `"Email address"` |
| `placeholder` | `by_placeholder` | `"Enter password"` |
| `css` | `by_css` | `".btn-primary"` |
| `xpath` | `by_xpath` | `"//button[@type='submit']"` |
| `text` | `by_text` | `"Sign in"` |
| `alt_text` | `by_alt_text` | `"Company logo"` |
| `title` | `by_title` | `"Close dialog"` |

### Page Object

```python
from webfw.locator import Locator
from webfw.page import BasePage

class LoginPage(BasePage):
    USERNAME = Locator("Username", by_test_id="email-input",
                       by_placeholder="Email")
    PASSWORD = Locator("Password", by_test_id="password-input",
                       by_placeholder="Password")
    LOGIN_BTN = Locator("Login", by_test_id="login-button",
                        by_role=("button", "Sign in"))

    def login(self, user: str, pwd: str):
        """Complete login flow. Auto-healing built-in."""
        self.element(self.USERNAME).type(user)
        self.element(self.PASSWORD).type(pwd)
        self.element(self.LOGIN_BTN).click()
```

### Test

```python
import pytest

@pytest.mark.web
class TestLogin:
    def test_successful_login(self, login_page):
        login_page.open("https://example.com/login")
        login_page.login("user@example.com", "securePass")
        assert "dashboard" in login_page.url()
```

---

## 🧠 AI Healing Deep Dive

### How It Works

When `.click()`, `.type()`, or any other element method fails:

1. **Framework catches the failure** automatically (no try/except needed)
2. **Heuristics kick in**: tries alternative locator strategies from the same `Locator` definition — all strategies you defined are tried in priority order
3. **LLM healer activates** (if all heuristics fail):
   - Captures full-page HTML and a screenshot
   - Sends to the configured LLM with context about what the element does
   - LLM returns a new, working locator with confidence score
4. **Result is cached** to disk — future test runs skip straight to the cached locator
5. **Action is retried** automatically — your test continues as if nothing happened

### Configure the LLM

```yaml
# config/config.yaml
healing:
  llm:
    enabled: true
    provider: openai        # "openai" or "litellm"
    model: gpt-4o-mini      # or "claude-3-haiku", "llama3.2", etc.
    api_key: ""              # or env: HEALING_API_KEY / OPENAI_API_KEY
    api_base: ""             # for local endpoints (Ollama, vLLM, etc.)
    temperature: 0.1
    max_tokens: 500
    include_screenshot: true
    include_page_source: true
```

**OpenAI-compatible endpoints** (set `provider: openai` + `api_base`):
- Groq: `https://api.groq.com/openai/v1`
- Together: `https://api.together.xyz/v1`
- Local vLLM: `http://localhost:8000/v1`

**LiteLLM** (set `provider: litellm`):
- Ollama: `ollama/llama3.2`
- Anthropic: `claude/claude-3-haiku`
- Google: `gemini/gemini-1.5-flash`

### Cache

Healed locators are saved in `.healing_cache.json`. To reset:

```bash
rm .healing_cache.json          # Clear all cached healings
pytest --heal-cache /tmp/cache.json  # Use custom cache path
```

---

## ⚙️ CLI Reference

| Flag | Description |
|---|---|
| `--headless` | Run browser in headless mode |
| `--disable-healing` | Disable all AI healing (see raw failures) |
| `--config path` | Custom config file path |
| `--heal-cache path` | Custom healing cache path |

### Examples

```bash
# Debug mode — watch the browser
pytest tests/web/ -v

# CI mode — headless + fresh cache
pytest tests/web/ --headless --heal-cache /tmp/fresh-cache.json -v

# Regression — full suite, healing enabled
pytest tests/ --headless -v

# Verify healing works / debug failures
pytest tests/web/ --disable-healing -v
```

---

## 📊 Project Structure Best Practices

```
project/
├── tests/
│   ├── web/
│   │   ├── pages/           # Page objects
│   │   ├── components/      # Reusable component objects (headers, modals)
│   │   └── test_*.py        # Test files
│   └── unit/                # Framework unit tests
├── config/
│   ├── config.yaml          # Base config
│   └── environments/        # Per-env overrides (staging.yaml, prod.yaml)
├── reports/                 # Auto-generated screenshots, logs
└── .healing_cache.json      # Auto-generated healing cache
```

---

## 🔧 Requirements

- Python 3.11+
- Playwright-compatible browser (Chromium, Firefox, or WebKit)
- For LLM healing: API key to an LLM provider (optional — heuristics work without it)

---

## 📄 License

MIT — use freely, contribute openly.
