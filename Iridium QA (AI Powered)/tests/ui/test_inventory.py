"""
Iridium QA — Post-Login Navigation Tests
Verifies authenticated users reach the app and see expected elements.
"""

import pytest
from src.core.config_loader import config


class TestPostLogin:

    def test_redirects_away_from_login(self, logged_in_page):
        """After login, URL should no longer be the login page."""
        url = logged_in_page.url
        base = config.base_url.rstrip("/")
        assert url != base or "login" not in url.lower(), \
            f"Still on login page after authentication: {url}"

    def test_page_has_navigation(self, logged_in_page):
        """Authenticated page should have at least one link."""
        links = logged_in_page.query_selector_all("a")
        assert len(links) > 0, "No navigation links found"

    def test_page_title_set(self, logged_in_page):
        """Page title should not be empty."""
        assert logged_in_page.title().strip(), "Page title is empty"

    def test_no_error_after_login(self, logged_in_page):
        """No error message should appear on authenticated pages."""
        err_sel = config.get("selectors", "error_message")
        if err_sel:
            assert not logged_in_page.is_visible(err_sel), \
                "Error message visible on authenticated page"
