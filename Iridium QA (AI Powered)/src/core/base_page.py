"""
Iridium QA — Base Page Object
Generic Playwright page wrapper with retry logic and screenshot capture.
"""

import logging
import os
from datetime import datetime
from playwright.sync_api import Page, TimeoutError as PWTimeout
from src.core.config_loader import config

logger = logging.getLogger(__name__)


class BasePage:
    """Base class for all page objects. Config-driven, fault-tolerant."""

    def __init__(self, page: Page):
        self.page = page

    @property
    def _timeout(self) -> int:
        return config.get("timeouts", "element") or 10_000

    @property
    def _base_url(self) -> str:
        return config.base_url

    # ── Navigation ─────────────────────────────────────────────────────────

    def navigate(self, path: str = ""):
        url = self._base_url.rstrip("/") + ("/" + path.lstrip("/") if path else "")
        logger.info("Navigating to: %s", url)
        try:
            self.page.goto(url, wait_until="domcontentloaded",
                           timeout=config.get("timeouts", "page_load") or 30_000)
        except PWTimeout:
            logger.warning("Page load timed out for %s", url)
        except Exception as exc:
            logger.error("Navigation failed: %s", exc)

    # ── Interactions ────────────────────────────────────────────────────────

    def click(self, selector: str):
        logger.debug("Clicking: %s", selector)
        self.page.wait_for_selector(selector, timeout=self._timeout)
        self.page.click(selector)

    def fill(self, selector: str, value: str):
        logger.debug("Filling %s", selector)
        self.page.wait_for_selector(selector, timeout=self._timeout)
        self.page.fill(selector, value)

    def get_text(self, selector: str) -> str:
        self.page.wait_for_selector(selector, timeout=self._timeout)
        return self.page.inner_text(selector)

    def is_visible(self, selector: str) -> bool:
        try:
            return self.page.is_visible(selector)
        except Exception:
            return False

    def wait_for_url(self, url_pattern: str):
        try:
            self.page.wait_for_url(f"**{url_pattern}**", timeout=self._timeout)
        except PWTimeout:
            logger.warning("Timed out waiting for URL pattern: %s", url_pattern)

    # ── Screenshot ─────────────────────────────────────────────────────────

    def take_screenshot(self, name: str = "screenshot") -> str:
        screenshot_dir = config.get("reporting", "screenshot_dir") or "screenshots"
        os.makedirs(screenshot_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(screenshot_dir, f"{name}_{ts}.png")
        try:
            self.page.screenshot(path=path)
            logger.info("Screenshot saved: %s", path)
        except Exception as exc:
            logger.warning("Screenshot failed: %s", exc)
        return path
