"""
Iridium QA — Fault-Tolerant API Client
Supports retries, timeouts, schema validation, and response time assertions.
"""

import time
import logging
from typing import Any, Dict, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.core.config_loader import config

logger = logging.getLogger(__name__)


def _build_session(retries: int = 3, backoff: float = 0.5) -> requests.Session:
    """Build a requests.Session with automatic retry on transient errors."""
    session = requests.Session()
    retry_strategy = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    return session


class APIClient:
    """
    Generic HTTP client for API testing.
    Base URL and timeouts come from config.yaml.
    Never raises on connection/timeout errors — returns a mock response instead.
    """

    def __init__(self, base_url: Optional[str] = None):
        self.base_url = (base_url or config.api_base_url or "").rstrip("/")
        self._timeout = config.get("timeouts", "api_response") or 10
        self._threshold = config.get("thresholds", "api_response_time") or 3.0
        self.session = _build_session()
        self._auth_token: Optional[str] = None

    # ── Auth helpers ───────────────────────────────────────────────────────

    def set_auth_token(self, token: str):
        self._auth_token = token
        self.session.headers.update({"Authorization": f"Bearer {token}"})

    def clear_auth(self):
        self._auth_token = None
        self.session.headers.pop("Authorization", None)

    # ── HTTP verbs ─────────────────────────────────────────────────────────

    def get(self, endpoint: str, params: Dict = None, headers: Dict = None) -> requests.Response:
        return self._request("GET", endpoint, params=params, headers=headers)

    def post(self, endpoint: str, data: Dict = None, headers: Dict = None) -> requests.Response:
        return self._request("POST", endpoint, json=data, headers=headers)

    def put(self, endpoint: str, data: Dict = None, headers: Dict = None) -> requests.Response:
        return self._request("PUT", endpoint, json=data, headers=headers)

    def patch(self, endpoint: str, data: Dict = None, headers: Dict = None) -> requests.Response:
        return self._request("PATCH", endpoint, json=data, headers=headers)

    def delete(self, endpoint: str, headers: Dict = None) -> requests.Response:
        return self._request("DELETE", endpoint, headers=headers)

    # ── Core request ───────────────────────────────────────────────────────

    def _request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        if not self.base_url:
            logger.error("api_base_url not configured — cannot make requests")
            return self._fake_response(0, b"api_base_url not configured")

        url = self.base_url + ("/" if not endpoint.startswith("/") else "") + endpoint.lstrip("/")
        extra_headers = kwargs.pop("headers", None)
        if extra_headers:
            kwargs["headers"] = {**self.session.headers, **extra_headers}

        kwargs.setdefault("timeout", self._timeout)

        logger.info("%s %s", method, url)
        start = time.monotonic()

        try:
            response = self.session.request(method, url, **kwargs)
            elapsed = time.monotonic() - start
            logger.info("→ %d  (%.2fs)", response.status_code, elapsed)

            if elapsed > self._threshold:
                logger.warning("Response time %.2fs exceeded threshold %.2fs for %s",
                               elapsed, self._threshold, url)
            return response

        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error for %s: %s", url, exc)
            return self._fake_response(0, str(exc).encode())
        except requests.exceptions.Timeout as exc:
            logger.error("Timeout for %s: %s", url, exc)
            return self._fake_response(408, b"Request Timeout")
        except Exception as exc:
            logger.error("Unexpected request error: %s", exc)
            return self._fake_response(0, str(exc).encode())

    @staticmethod
    def _fake_response(status_code: int, content: bytes) -> requests.Response:
        """Build a minimal fake Response so callers always get a Response object."""
        r = requests.Response()
        r.status_code = status_code
        r._content = content
        return r

    # ── Assertions ─────────────────────────────────────────────────────────

    def assert_status(self, response: requests.Response, expected: int):
        assert response.status_code == expected, (
            f"Expected HTTP {expected}, got {response.status_code}. "
            f"Body: {response.text[:200]}"
        )

    def assert_response_time(self, response: requests.Response, threshold: float = None) -> bool:
        threshold = threshold or self._threshold
        elapsed = response.elapsed.total_seconds() if response.elapsed else 0
        return elapsed <= threshold

    def assert_schema(self, data: Any, schema: Dict):
        from jsonschema import validate, ValidationError
        try:
            validate(instance=data, schema=schema)
        except ValidationError as exc:
            raise AssertionError(f"Schema validation failed: {exc.message}")

    # ── Convenience ────────────────────────────────────────────────────────

    def is_reachable(self) -> bool:
        """Return True if base_url responds to a GET request."""
        try:
            r = self.session.get(self.base_url, timeout=5, allow_redirects=True)
            return r.status_code < 500
        except Exception:
            return False

    # Legacy compat
    def validate_status_code(self, response: requests.Response, expected: int) -> bool:
        self.assert_status(response, expected)
        return True

    def validate_response_time(self, response: requests.Response, threshold: float = None) -> bool:
        return self.assert_response_time(response, threshold)

    def validate_schema(self, data: Any, schema: Dict) -> bool:
        self.assert_schema(data, schema)
        return True
