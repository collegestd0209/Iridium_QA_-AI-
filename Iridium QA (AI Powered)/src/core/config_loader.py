"""
Iridium QA — Fault-tolerant config loader.
Reads config/config.yaml for runtime settings.
Reads .env for secrets (GEMINI_API_KEY).
.env values override config.yaml where applicable.
"""

import yaml
import os
import logging
from pathlib import Path
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Resolve project root regardless of where this file is imported from
_ROOT = Path(__file__).parent.parent.parent
_CONFIG_PATH = _ROOT / "config" / "config.yaml"
_ENV_PATH = _ROOT / ".env"

# Load .env into os.environ (does NOT overwrite existing env vars)
load_dotenv(_ENV_PATH, override=False)

# ─── Defaults ──────────────────────────────────────────────────────────────
_DEFAULTS: dict = {
    "base_url": "",
    "api_base_url": "",
    "selectors": {
        "login_email": "",
        "login_password": "",
        "login_button": "",
        "success_indicator": "",
        "error_message": "",
        "nav_menu": "",
        "dashboard": "",
    },
    "credentials": {
        "username": "",
        "password": "",
    },
    "timeouts": {
        "page_load": 30000,
        "element": 10000,
        "api_response": 10,
    },
    "thresholds": {
        "api_response_time": 3.0,
        "max_retries": 3,
    },
    "reporting": {
        "screenshot_on_failure": True,
        "screenshot_dir": "screenshots",
        "report_dir": "reports",
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override into base, returning a new dict."""
    result = base.copy()
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


class ConfigLoader:
    """
    Singleton config loader.
    Always returns a value — never raises KeyError on missing keys.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._data: dict = {}
            cls._instance._load()
        return cls._instance

    # ── Load ───────────────────────────────────────────────────────────────

    def _load(self):
        """Load YAML config, fall back to defaults on any error."""
        raw: dict = {}
        try:
            if _CONFIG_PATH.exists():
                with open(_CONFIG_PATH, "r", encoding="utf-8") as fh:
                    raw = yaml.safe_load(fh) or {}
            else:
                logger.warning("config.yaml not found at %s — using defaults", _CONFIG_PATH)
        except yaml.YAMLError as exc:
            logger.error("Invalid config.yaml (%s) — using defaults", exc)
        except Exception as exc:
            logger.error("Failed to read config.yaml (%s) — using defaults", exc)

        self._data = _deep_merge(_DEFAULTS, raw)

    # ── Public API ─────────────────────────────────────────────────────────

    def get(self, *keys, default=None):
        """
        Safe nested key access.
        config.get("timeouts", "element") → 10000
        Returns `default` (None) instead of raising on missing keys.
        """
        node = self._data
        for k in keys:
            if isinstance(node, dict):
                node = node.get(k)
            else:
                return default
            if node is None:
                return default
        return node

    def set(self, *keys_and_value):
        """
        In-memory nested set. Last argument is the value.
        config.set("selectors", "login_email", "#email")
        """
        if len(keys_and_value) < 2:
            return
        *keys, value = keys_and_value
        node = self._data
        for k in keys[:-1]:
            node = node.setdefault(k, {})
        node[keys[-1]] = value

    def reload(self):
        """Re-read config.yaml from disk."""
        self._load()

    def save(self):
        """Persist current in-memory config back to config.yaml."""
        try:
            _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(_CONFIG_PATH, "w", encoding="utf-8") as fh:
                yaml.dump(self._data, fh, default_flow_style=False, allow_unicode=True)
        except Exception as exc:
            logger.error("Failed to save config.yaml: %s", exc)

    def all(self) -> dict:
        """Return a copy of the entire config dict."""
        return dict(self._data)

    # ── Convenience properties ─────────────────────────────────────────────

    @property
    def base_url(self) -> str:
        return (
            os.getenv("BASE_URL")
            or self.get("base_url")
            or ""
        ).rstrip("/")

    @base_url.setter
    def base_url(self, value: str):
        self.set("base_url", value.rstrip("/"))

    @property
    def api_base_url(self) -> str:
        return (
            os.getenv("API_BASE_URL")
            or self.get("api_base_url")
            or ""
        ).rstrip("/")

    @api_base_url.setter
    def api_base_url(self, value: str):
        self.set("api_base_url", value.rstrip("/"))

    @property
    def gemini_api_key(self) -> str:
        return os.getenv("GEMINI_API_KEY", "")

    @property
    def selectors(self) -> dict:
        return self.get("selectors") or {}

    @property
    def timeouts(self) -> dict:
        return self.get("timeouts") or {}

    @property
    def credentials(self) -> dict:
        return self.get("credentials") or {}


# Module-level singleton — import this everywhere
config = ConfigLoader()
