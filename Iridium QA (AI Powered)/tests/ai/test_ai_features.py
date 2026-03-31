"""
Iridium QA — AI Feature Tests
Validates Gemini integration: test generation, bug classification, self-healing.
Skips gracefully if GEMINI_API_KEY is not set.
"""

import pytest
from src.core.config_loader import config


def _require_gemini():
    if not config.gemini_api_key:
        pytest.skip("GEMINI_API_KEY not set — skipping AI tests")


class TestAIFeatures:

    def test_test_generator_returns_cases(self):
        """TestGenerator should return a list of test cases."""
        _require_gemini()
        from src.ai.test_generator import TestGenerator
        gen = TestGenerator()
        cases = gen.generate_test_cases("User can log in with valid credentials", count=2)
        assert isinstance(cases, list), "Expected list of test cases"
        assert len(cases) > 0, "Expected at least one test case"
        if cases:
            assert "test_name" in cases[0], "Test case missing 'test_name'"

    def test_bug_classifier_returns_dict(self):
        """BugClassifier should return a classification dict."""
        _require_gemini()
        from src.ai.bug_classifier import BugClassifier
        clf = BugClassifier()
        result = clf.classify(
            test_name="test_login",
            error_message="TimeoutError: waiting for selector '#submit'",
            test_type="ui",
        )
        assert isinstance(result, dict), "Expected dict from classifier"
        assert "severity" in result, "Classification missing 'severity'"
        assert "bug_type" in result, "Classification missing 'bug_type'"

    def test_self_healer_returns_selector(self):
        """SelfHealer should return a non-empty selector string."""
        _require_gemini()
        from src.ai.self_healer import SelfHealer
        healer = SelfHealer()
        html = '<form><input type="email" id="emailField"><input type="password" name="pass"><button type="submit">Login</button></form>'
        result = healer.heal_selector("#broken-email", html, page_title="Login")
        assert result is not None, "Expected a healed selector"
        assert isinstance(result, str) and len(result) > 0, "Healed selector should be non-empty"

    def test_pytest_code_generation(self):
        """TestGenerator should produce valid Python pytest stub code."""
        _require_gemini()
        from src.ai.test_generator import TestGenerator
        gen = TestGenerator()
        code = gen.generate_pytest_code("User registration with email verification", count=2)
        assert "import pytest" in code or "def test_" in code, \
            "Generated code should contain pytest content"
