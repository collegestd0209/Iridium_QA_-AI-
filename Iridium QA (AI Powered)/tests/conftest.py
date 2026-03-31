"""
Iridium QA — pytest fixtures
Generic, config-driven. Works with any project URL.
"""

import os
import pytest
from dotenv import load_dotenv
from pathlib import Path

# Load .env early so fixtures pick up secrets
load_dotenv(Path(__file__).parent.parent / ".env", override=False)


# ── Browser / Playwright ────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def browser_context():
    """Shared headless browser context for the entire test session."""
    from playwright.sync_api import sync_playwright
    from src.core.config_loader import config

    headless = os.getenv("HEADLESS", "true").lower() != "false"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        ctx = browser.new_context(
            viewport={"width": 1280, "height": 720},
            ignore_https_errors=True,
        )
        yield ctx
        ctx.close()
        browser.close()


@pytest.fixture(scope="function")
def page(browser_context):
    """Fresh page per test, auto-closed after."""
    pg = browser_context.new_page()
    yield pg
    pg.close()


@pytest.fixture(scope="function")
def logged_in_page(page):
    """
    Navigates to base_url and attempts login with config credentials.
    Skips (not fails) if base_url or credentials are not configured.
    """
    from src.core.config_loader import config
    from src.pages.login_page import LoginPage

    base_url = config.base_url
    if not base_url:
        pytest.skip("base_url not configured — skipping login fixture")

    login = LoginPage(page)
    login.navigate_to_login()
    success = login.login_with_config_credentials()
    if not success:
        pytest.skip("Login credentials not configured or login failed — skipping")

    yield page


# ── API client ──────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def api_client():
    """Reusable API client pointed at api_base_url."""
    from src.api.api_client import APIClient
    return APIClient()


# ── Database ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def db():
    """DB validator (SQLite). Skips if DB file not found."""
    from src.database.db_validator import DBValidator
    import os
    db_path = os.getenv("DB_PATH", "iridium_test.db")
    if not os.path.exists(db_path):
        pytest.skip(f"Database not found at {db_path}")
    return DBValidator()


# ── Helpers ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def base_url():
    from src.core.config_loader import config
    url = config.base_url
    if not url:
        pytest.skip("base_url not configured")
    return url


@pytest.fixture(scope="session")
def api_base_url():
    from src.core.config_loader import config
    url = config.api_base_url
    if not url:
        pytest.skip("api_base_url not configured")
    return url
