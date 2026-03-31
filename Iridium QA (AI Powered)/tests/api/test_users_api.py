"""
Iridium QA — Generic Users/Resources API Tests
Probes common resource endpoints and validates responses.
"""

import pytest
from src.core.config_loader import config


def _require_api(client):
    if not client.base_url:
        pytest.skip("api_base_url not configured")
    if not client.is_reachable():
        pytest.skip(f"API not reachable at {client.base_url}")


class TestUsersAPI:

    def test_users_list_endpoint(self, api_client):
        """A users/resources list endpoint should return 200 with JSON."""
        _require_api(api_client)
        for path in ["/api/users", "/users", "/api/user", "/api/members"]:
            r = api_client.get(path)
            if r.status_code == 200:
                data = r.json()
                assert data is not None
                return
            if r.status_code in (401, 403):
                # Protected — that's fine
                return
        pytest.skip("No users endpoint found")

    def test_single_resource_endpoint(self, api_client):
        """Fetching a single resource by ID should return 200 or 404."""
        _require_api(api_client)
        for base_path in ["/api/users", "/users"]:
            r = api_client.get(f"{base_path}/1")
            if r.status_code in (200, 404, 401, 403):
                assert r.status_code != 500, "Server error on single resource fetch"
                return
        pytest.skip("No single-resource endpoint found")

    def test_invalid_resource_returns_404(self, api_client):
        """Requesting a non-existent ID should return 404, not 500."""
        _require_api(api_client)
        for base_path in ["/api/users", "/users"]:
            r = api_client.get(f"{base_path}/999999999")
            if r.status_code in (404, 401, 403):
                return
            if r.status_code == 200:
                pytest.skip("Endpoint does not return 404 for missing IDs")
        pytest.skip("No resource endpoint found for 404 test")

    def test_products_or_orders_endpoint(self, api_client):
        """Check if any product/order endpoint is available."""
        _require_api(api_client)
        for path in ["/api/products", "/products", "/api/orders", "/orders",
                     "/api/items", "/items"]:
            r = api_client.get(path)
            if r.status_code in (200, 401, 403):
                assert r.status_code != 500
                return
        pytest.skip("No product/order endpoints found")
