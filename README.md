# Iridium QA

**AI-Powered, Zero-Config Test Automation**

Iridium is a production-ready QA automation tool that detects your project's structure,
generates tests, and runs them — all from a clean desktop UI. Works with localhost apps,
staging environments, and deployed production sites.

---

## Features

| Feature | Description |
|---|---|
| **Auto Detect** | Playwright crawls your site; Gemini AI extracts selectors automatically |
| **Self-Healing** | Broken selectors are fixed by AI and persisted back to config.yaml |
| **AI Test Generator** | Describe a feature → get pytest stubs in seconds |
| **Bug Classifier** | AI classifies every test failure by type, severity, and fix |
| **API Discovery** | Scans 15+ common API paths and maps live endpoints |
| **Zero Manual Config** | Enter a URL, click Auto Detect — done |
| **Fault Tolerant** | Every module retries, falls back, and logs warnings — never crashes |
| **Modern UI** | Sidebar navigation, dark/light themes, real-time console |

---

## Installation

```bash
# 1. Clone the repo
git clone https://github.com/your-username/iridium-qa.git
cd iridium-qa

# 2. Create a virtual environment
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install Playwright browsers
playwright install chromium

# 5. Set up your API key
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY
```

---

## Usage

### Launch the UI

```bash
python iridium_ui.py
```

### User Flow

```
1. Open UI
2. Go to "Project Setup" → enter your project URL
3. Click "Auto Detect" → AI detects selectors and API endpoints
4. Go to "Test Runner" → select suites → click "Run All Tests"
5. View results in "Dashboard" and "Reports"
```

### Run tests directly (CLI)

```bash
# All tests
pytest tests/ -v --html=reports/report.html

# Specific suite
pytest tests/ui/ -v
pytest tests/api/ -v
pytest tests/ai/ -v

# With real browser visible
HEADLESS=false pytest tests/ui/ -v
```

---

## Configuration

### `.env` — secrets only

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

### `config/config.yaml` — runtime config

```yaml
base_url: "https://yourapp.com"
api_base_url: "https://yourapp.com/api"

selectors:
  login_email: "input[type='email']"
  login_password: "input[type='password']"
  login_button: "button[type='submit']"
  success_indicator: ".dashboard"
  error_message: ".error-message"

credentials:
  username: "user@example.com"
  password: "yourpassword"

timeouts:
  page_load: 30000
  element: 10000
  api_response: 10
```

**The UI fills `config.yaml` automatically** — you rarely need to edit it manually.

---

## Architecture

```
iridium-qa/
├── iridium_ui.py              # Main desktop UI (Tkinter)
├── config/
│   └── config.yaml            # Runtime config (auto-updated by AI)
├── .env                       # Secrets (GEMINI_API_KEY)
├── src/
│   ├── core/
│   │   ├── config_loader.py   # Fault-tolerant YAML + .env loader
│   │   └── base_page.py       # Playwright page object base
│   ├── ai/
│   │   ├── project_detector.py  # Playwright + Gemini auto-detect
│   │   ├── test_generator.py    # AI test case generation
│   │   ├── bug_classifier.py    # AI failure classification
│   │   └── self_healer.py       # AI selector healing
│   ├── pages/
│   │   └── login_page.py      # Generic login page object
│   └── api/
│       └── api_client.py      # Fault-tolerant HTTP client
└── tests/
    ├── conftest.py            # Generic pytest fixtures
    ├── ui/                    # UI tests (config-driven)
    ├── api/                   # API tests (config-driven)
    ├── database/              # DB validation tests
    └── ai/                    # AI feature tests
```

---

## Demo Workflow

```
# 1. Launch UI
python iridium_ui.py

# 2. Settings → Enter Gemini API key → Save

# 3. Project Setup → Enter URL (e.g. http://localhost:3000) → Save Config

# 4. Auto Detect → Run Auto Detect
#    → Gemini detects: login form, nav, dashboard
#    → API scanner finds: /api/health, /api/users, etc.

# 5. Test Runner → Run All Tests
#    → Tests run against your live project
#    → Results stream in real time

# 6. Reports → Open Report in Browser
```

---

## Supported Environments

- `http://localhost:3000` — local dev server
- `https://staging.yourapp.com` — staging environment
- `https://yourapp.com` — production

---

## Requirements

- Python 3.11+
- Google Gemini API key (free tier available at aistudio.google.com)
- Chromium (installed via `playwright install chromium`)

---

## License

MIT
