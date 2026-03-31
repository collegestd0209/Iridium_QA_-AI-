"""
Iridium QA — Base Test Class
Minimal base for pytest test classes. Config-driven, no hard-coded sites.
"""

import logging
import pytest
from src.core.config_loader import config

logger = logging.getLogger(__name__)


class BaseTest:
    """
    Optional base class for test classes.
    Provides config access and per-test logging.
    All methods are safe to call even when config is empty.
    """

    @pytest.fixture(autouse=True)
    def _test_lifecycle(self, request):
        logger.info("START  %s", request.node.name)
        yield
        # Determine pass/fail without crashing on missing attribute
        failed = False
        if hasattr(request.node, "rep_call"):
            failed = request.node.rep_call.failed
        status = "FAILED" if failed else "PASSED"
        logger.info("%s  %s", status, request.node.name)

    @property
    def base_url(self) -> str:
        return config.base_url

    @property
    def api_base_url(self) -> str:
        return config.api_base_url


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)
