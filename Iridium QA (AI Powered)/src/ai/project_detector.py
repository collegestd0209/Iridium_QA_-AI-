"""
Iridium QA — AI Project Detector
Crawls a URL with Playwright, sends DOM to Gemini, detects selectors
and API endpoints, then writes results to config.yaml.
"""

import json
import logging
import time
from typing import Callable, Optional
from urllib.parse import urljoin, urlparse

logger = logging.getLogger(__name__)

# Common API paths to probe during backend discovery
_API_PROBE_PATHS = [
    "/api",
    "/api/health",
    "/api/status",
    "/health",
    "/status",
    "/api/auth",
    "/api/login",
    "/auth/login",
    "/api/users",
    "/api/user",
    "/api/me",
    "/api/products",
    "/api/orders",
    "/api/v1",
    "/api/v2",
    "/swagger.json",
    "/openapi.json",
    "/docs",
]


class ProjectDetector:
    """
    Detects project structure (selectors, routes, API endpoints)
    using Playwright + Gemini AI.

    Usage:
        detector = ProjectDetector(log_fn=my_log_callback)
        result = detector.detect(base_url, api_base_url)
        # result: {"selectors": {...}, "endpoints": [...], "credentials": {...}}
    """

    def __init__(self, log_fn: Optional[Callable[[str, str], None]] = None):
        """
        log_fn: optional callback(message, level) for UI logging.
                level is one of: "info", "success", "warning", "error"
        """
        self._log = log_fn or (lambda msg, lvl="info": logger.info(msg))

    # ── Public entry-point ─────────────────────────────────────────────────

    def detect(self, base_url: str, api_base_url: str = "") -> dict:
        """
        Run full detection and write results to config.yaml.
        Returns dict with keys: selectors, endpoints, credentials.
        Guaranteed to return a dict — never raises.
        """
        result = {
            "selectors": {},
            "endpoints": [],
            "credentials": {},
        }

        try:
            self._log(f"Starting detection for: {base_url}", "info")
            dom_html, page_title = self._crawl(base_url)
            if dom_html:
                selectors = self._ai_detect_selectors(dom_html, page_title, base_url)
                result["selectors"] = selectors
                self._log("Selector detection complete.", "success")
            else:
                self._log("Could not crawl page — skipping selector detection.", "warning")

            # API discovery
            probe_base = api_base_url or base_url
            endpoints = self._discover_api(probe_base)
            result["endpoints"] = endpoints

            # Persist to config
            self._write_config(base_url, api_base_url or (base_url + "/api"), result)
            self._log("Detection complete — config.yaml updated.", "success")

        except Exception as exc:
            self._log(f"Detection error: {exc}", "error")
            logger.exception("ProjectDetector.detect failed")

        return result

    # ── Playwright crawler ─────────────────────────────────────────────────

    def _crawl(self, url: str) -> tuple[str, str]:
        """
        Launch headless Chromium, load the page, return (html, title).
        Returns ("", "") on failure.
        """
        try:
            from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
        except ImportError:
            self._log("Playwright not installed. Run: pip install playwright && playwright install", "error")
            return "", ""

        self._log(f"Crawling {url} ...", "info")
        html = ""
        title = ""
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                try:
                    ctx = browser.new_context(
                        viewport={"width": 1280, "height": 720},
                        ignore_https_errors=True,
                    )
                    page = ctx.new_page()
                    page.set_default_timeout(20_000)
                    try:
                        page.goto(url, wait_until="domcontentloaded", timeout=20_000)
                        page.wait_for_load_state("networkidle", timeout=10_000)
                    except PWTimeout:
                        self._log("Page load timed out — using partial DOM.", "warning")
                    except Exception as nav_err:
                        self._log(f"Navigation error: {nav_err}", "warning")

                    title = page.title() or ""
                    # Grab a trimmed version of the DOM (first 8 KB is enough for detection)
                    raw = page.content()
                    html = self._trim_html(raw, max_bytes=8000)
                    self._log(f"Crawled OK — title: '{title}', DOM: {len(html)} chars", "info")
                    ctx.close()
                finally:
                    browser.close()
        except Exception as exc:
            self._log(f"Playwright error: {exc}", "error")

        return html, title

    @staticmethod
    def _trim_html(html: str, max_bytes: int = 8000) -> str:
        """Keep only the <body> content and truncate to max_bytes."""
        import re
        body_match = re.search(r"<body[^>]*>(.*?)</body>", html, re.DOTALL | re.IGNORECASE)
        content = body_match.group(1) if body_match else html
        # Strip script/style blocks to reduce noise
        content = re.sub(r"<script[^>]*>.*?</script>", "", content, flags=re.DOTALL | re.IGNORECASE)
        content = re.sub(r"<style[^>]*>.*?</style>", "", content, flags=re.DOTALL | re.IGNORECASE)
        return content[:max_bytes]

    # ── Gemini selector detection ─────────────────────────────────────────

    def _ai_detect_selectors(self, html: str, title: str, url: str) -> dict:
        """
        Send DOM to Gemini and extract selectors.
        Falls back to empty dict on any failure.
        """
        from src.core.config_loader import config

        api_key = config.gemini_api_key
        if not api_key:
            self._log("GEMINI_API_KEY not set — skipping AI selector detection.", "warning")
            return {}

        prompt = f"""You are a senior QA automation engineer.

Analyze this HTML from the page "{title}" ({url}) and extract CSS selectors for key UI elements.

HTML:
{html}

Return ONLY valid JSON with this exact structure (use empty string "" if not found):
{{
  "login_email": "css_selector_or_empty",
  "login_password": "css_selector_or_empty",
  "login_button": "css_selector_or_empty",
  "success_indicator": "css_selector_or_empty",
  "error_message": "css_selector_or_empty",
  "nav_menu": "css_selector_or_empty",
  "dashboard": "css_selector_or_empty",
  "notes": "brief description of what was detected"
}}

Rules:
- Prefer id selectors (#id) over class selectors
- Use data-testid attributes if present ([data-testid="..."])
- Use input[type="email"] or input[name="email"] for email fields
- Use input[type="password"] for password
- Use button[type="submit"] or form button for login button
- If no login form found, return empty strings for login fields"""

        self._log("Asking Gemini to detect selectors...", "info")
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-2.5-flash")
            response = model.generate_content(prompt)
            text = response.text.strip()

            # Strip markdown code fences if present
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()

            data = json.loads(text)
            notes = data.pop("notes", "")
            if notes:
                self._log(f"AI notes: {notes}", "info")

            # Filter out empty values for logging
            found = {k: v for k, v in data.items() if v}
            self._log(f"Detected {len(found)} selectors: {list(found.keys())}", "success")
            return data

        except ImportError:
            self._log("google-generativeai not installed. Run: pip install google-generativeai", "error")
        except json.JSONDecodeError as exc:
            self._log(f"Gemini returned invalid JSON: {exc}", "error")
        except Exception as exc:
            self._log(f"Gemini API error: {exc}", "error")

        return {}

    # ── API endpoint discovery ─────────────────────────────────────────────

    def _discover_api(self, base_url: str) -> list[str]:
        """
        Probe common API paths and return list of responding endpoints.
        Never raises.
        """
        import requests

        if not base_url:
            return []

        self._log(f"Probing API endpoints at {base_url} ...", "info")
        found: list[str] = []

        for path in _API_PROBE_PATHS:
            url = base_url.rstrip("/") + path
            try:
                resp = requests.get(url, timeout=5, allow_redirects=False,
                                    headers={"Accept": "application/json"})
                if resp.status_code < 500:
                    found.append(url)
                    self._log(f"  Found: {url} [{resp.status_code}]", "success")
            except requests.exceptions.ConnectionError:
                pass  # endpoint doesn't exist
            except requests.exceptions.Timeout:
                self._log(f"  Timeout: {url}", "warning")
            except Exception:
                pass

        self._log(f"API discovery complete — {len(found)} endpoints found.", "success" if found else "warning")
        return found

    # ── Config writer ─────────────────────────────────────────────────────

    def _write_config(self, base_url: str, api_base_url: str, result: dict):
        """Merge detection results into config.yaml via ConfigLoader."""
        from src.core.config_loader import config

        if base_url:
            config.base_url = base_url
        if api_base_url:
            config.api_base_url = api_base_url

        if result.get("selectors"):
            for k, v in result["selectors"].items():
                config.set("selectors", k, v)

        config.save()
        self._log("config.yaml saved.", "success")
