"""
Iridium QA — Generic Login Page Object
Selectors are loaded from config.yaml (auto-filled by AI detector).
Falls back gracefully when selectors are missing.
"""

import logging
from playwright.sync_api import Page, TimeoutError as PWTimeout
from src.core.base_page import BasePage
from src.core.config_loader import config

logger = logging.getLogger(__name__)


class LoginPage(BasePage):
    """
    Generic, config-driven login page object.
    Selectors come from config.yaml selectors section.
    Integrates self-healing when a selector fails.
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self._healer = None  # lazy init

    # ── Selector helpers ───────────────────────────────────────────────────

    def _sel(self, key: str) -> str:
        """Return a selector from config, or empty string."""
        return config.get("selectors", key) or ""

    def _safe_fill(self, config_key: str, value: str) -> bool:
        """Fill a field. Attempts self-healing on failure."""
        sel = self._sel(config_key)
        if not sel:
            logger.warning("No selector configured for '%s' — skipping fill", config_key)
            return False
        try:
            self.fill(sel, value)
            return True
        except (PWTimeout, Exception) as exc:
            logger.warning("Fill failed for '%s' (%s): %s — attempting self-heal", config_key, sel, exc)
            return self._heal_and_fill(config_key, sel, value)

    def _safe_click(self, config_key: str) -> bool:
        """Click an element. Attempts self-healing on failure."""
        sel = self._sel(config_key)
        if not sel:
            logger.warning("No selector configured for '%s' — skipping click", config_key)
            return False
        try:
            self.click(sel)
            return True
        except (PWTimeout, Exception) as exc:
            logger.warning("Click failed for '%s' (%s): %s — attempting self-heal", config_key, sel, exc)
            return self._heal_and_click(config_key, sel)

    def _get_healer(self):
        if self._healer is None:
            from src.ai.self_healer import SelfHealer
            self._healer = SelfHealer()
        return self._healer

    def _heal_and_fill(self, config_key: str, broken_sel: str, value: str) -> bool:
        healer = self._get_healer()
        return healer.heal_and_retry(
            broken_sel, self.page,
            action="fill", value=value,
            config_key=config_key,
        )

    def _heal_and_click(self, config_key: str, broken_sel: str) -> bool:
        healer = self._get_healer()
        return healer.heal_and_retry(
            broken_sel, self.page,
            action="click",
            config_key=config_key,
        )

    # ── Public API ─────────────────────────────────────────────────────────

    def navigate_to_login(self, path: str = ""):
        """Navigate to base_url (or a specific login path)."""
        self.navigate(path)

    def login(self, username: str, password: str) -> bool:
        """
        Perform login with given credentials.
        Returns True if login attempt was made, False if selectors missing.
        """
        ok_user = self._safe_fill("login_email", username)
        ok_pass = self._safe_fill("login_password", password)
        ok_btn  = self._safe_click("login_button")
        return ok_user and ok_pass and ok_btn

    def login_with_config_credentials(self) -> bool:
        """Login using credentials stored in config.yaml."""
        creds = config.credentials
        username = creds.get("username", "")
        password = creds.get("password", "")
        if not username or not password:
            logger.warning("No credentials in config — skipping login")
            return False
        return self.login(username, password)

    def get_error_message(self) -> str:
        sel = self._sel("error_message")
        if not sel:
            return ""
        try:
            return self.get_text(sel)
        except Exception:
            return ""

    def is_error_displayed(self) -> bool:
        sel = self._sel("error_message")
        if not sel:
            return False
        return self.is_visible(sel)

    def is_login_successful(self) -> bool:
        """Check if login succeeded by looking for the success indicator."""
        sel = self._sel("success_indicator")
        if sel:
            return self.is_visible(sel)
        # Fallback: URL changed away from login page
        current_url = self.page.url
        base = config.base_url
        return current_url != base and "login" not in current_url.lower()
