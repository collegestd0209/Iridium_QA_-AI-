"""
Iridium QA — Generic Login UI Tests
Config-driven: selectors and credentials come from config.yaml.
Tests skip gracefully when project is not configured.
"""

import pytest
from src.core.config_loader import config


def _require_login_config():
    """Skip test if login selectors are not configured."""
    sel = config.selectors
    if not sel.get("login_email") and not sel.get("login_password"):
        pytest.skip("Login selectors not configured — run Auto Detect first")
    if not config.base_url:
        pytest.skip("base_url not configured")


class TestLoginUI:

    def test_login_page_loads(self, page, base_url):
        """Page at base_url should load successfully."""
        page.goto(base_url, timeout=20_000)
        assert page.url  # any URL is fine — just didn't crash

    def test_login_form_visible(self, page, base_url):
        """Login form elements should be visible on the page."""
        _require_login_config()
        from src.pages.login_page import LoginPage
        login = LoginPage(page)
        login.navigate_to_login()

        email_sel = config.get("selectors", "login_email")
        password_sel = config.get("selectors", "login_password")
        button_sel = config.get("selectors", "login_button")

        if email_sel:
            assert login.is_visible(email_sel), f"Email field not visible: {email_sel}"
        if password_sel:
            assert login.is_visible(password_sel), f"Password field not visible: {password_sel}"
        if button_sel:
            assert login.is_visible(button_sel), f"Login button not visible: {button_sel}"

    def test_login_with_valid_credentials(self, page, base_url):
        """Login with configured credentials should succeed."""
        _require_login_config()
        creds = config.credentials
        if not creds.get("username") or not creds.get("password"):
            pytest.skip("No credentials in config")

        from src.pages.login_page import LoginPage
        login = LoginPage(page)
        login.navigate_to_login()
        result = login.login(creds["username"], creds["password"])
        assert result, "Login action failed (selectors may be wrong)"

        page.wait_for_timeout(2000)
        assert not login.is_error_displayed(), \
            f"Login error shown: {login.get_error_message()}"

    def test_login_with_invalid_credentials(self, page, base_url):
        """Login with wrong credentials should show an error or stay on login page."""
        _require_login_config()
        from src.pages.login_page import LoginPage
        login = LoginPage(page)
        login.navigate_to_login()
        login.login("invalid_user_xyz@test.invalid", "wrong_password_xyz")
        page.wait_for_timeout(2000)

        error_visible = login.is_error_displayed()
        still_on_login = ("login" in page.url.lower()
                          or page.url.rstrip("/") == base_url.rstrip("/"))
        assert error_visible or still_on_login, \
            "Expected error or login page after invalid credentials"

    def test_page_title_not_empty(self, page, base_url):
        """Page title should not be blank."""
        page.goto(base_url, timeout=20_000)
        title = page.title()
        assert title.strip() != "", "Page title is empty"
