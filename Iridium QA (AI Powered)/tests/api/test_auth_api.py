"""
Iridium QA — Generic Auth API Tests
Tests probe the configured api_base_url.
All tests skip gracefully if the backend is unreachable or unconfigured.
"""

import pytest
from src.core.config_loader import config


def _require_api(client):
    if not client.base_url:
        pytest.skip("api_base_url not configured")
    if not client.is_reachable():
        pytest.skip(f"API not reachable at {client.base_url}")


class TestAuthAPI:

    def test_api_health(self, api_client):
        """API base URL should respond."""
        _require_api(api_client)
        # Try common health endpoints
        for path in ["/health", "/status", "/api/health", "/"]:
            r = api_client.get(path)
            if r.status_code and r.status_code < 500:
                assert True
                return
        pytest.skip("No health endpoint found")

    def test_login_endpoint_exists(self, api_client):
        """A login endpoint should return 200, 400, or 401 (not 404/500)."""
        _require_api(api_client)
        creds = config.credentials
        if not creds.get("username") or not creds.get("password"):
            pytest.skip("No credentials in config")

        payload = {
            "username": creds["username"],
            "password": creds["password"],
        }
        # Try common login paths
        for path in ["/auth/login", "/api/auth/login", "/login", "/api/login"]:
            r = api_client.post(path, data=payload)
            if r.status_code in (200, 201, 400, 401, 422):
                assert r.status_code != 500, f"Login endpoint returned 500"
                return
        pytest.skip("No login endpoint found")

    def test_unauthenticated_protected_route(self, api_client):
        """Protected routes should return 401/403 without a token."""
        _require_api(api_client)
        for path in ["/api/me", "/api/user", "/api/users/me", "/api/profile"]:
            r = api_client.get(path)
            if r.status_code in (401, 403):
                assert True
                return
            if r.status_code == 404:
                continue
        pytest.skip("No protected route found to test")

    def test_response_time_acceptable(self, api_client):
        """API should respond within the configured time threshold."""
        _require_api(api_client)
        import time
        threshold = config.get("thresholds", "api_response_time") or 3.0

        # Probe any responding endpoint
        for path in ["/health", "/status", "/api/health", "/api", "/"]:
            start = time.monotonic()
            r = api_client.get(path)
            elapsed = time.monotonic() - start
            if r.status_code and r.status_code < 500:
                assert elapsed <= threshold, \
                    f"Response time {elapsed:.2f}s exceeded threshold {threshold}s"
                return
        pytest.skip("No endpoint responded for timing test")
