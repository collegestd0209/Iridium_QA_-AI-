"""
Iridium QA — AI Bug Classifier
Uses Gemini 2.5 Flash to classify test failures by type, severity, and fix.
"""

import json
import logging

logger = logging.getLogger(__name__)


class BugClassifier:
    """Classifies test failures using Gemini AI."""

    MODEL = "gemini-2.5-flash"

    _FALLBACK = {
        "bug_type": "Unknown",
        "severity": "Medium",
        "priority": "P3",
        "likely_cause": "Unknown — investigate manually",
        "affected_users": "Unknown",
        "suggested_fix": "Review the test and application logs",
    }

    def __init__(self):
        self._model = None

    def _get_model(self):
        if self._model is not None:
            return self._model
        try:
            import google.generativeai as genai
            from src.core.config_loader import config
            api_key = config.gemini_api_key
            if not api_key:
                logger.warning("GEMINI_API_KEY not set — bug classifier disabled")
                return None
            genai.configure(api_key=api_key)
            self._model = genai.GenerativeModel(self.MODEL)
            return self._model
        except ImportError:
            logger.error("google-generativeai not installed")
        except Exception as exc:
            logger.error("BugClassifier init failed: %s", exc)
        return None

    def classify(self, test_name: str, error_message: str, test_type: str = "ui") -> dict:
        """
        Classify a test failure.
        Returns a classification dict. Never raises.
        """
        model = self._get_model()
        if model is None:
            return dict(self._FALLBACK, likely_cause=error_message)

        prompt = f"""You are a senior QA engineer analyzing a test failure.

Test Name:    {test_name}
Test Type:    {test_type}
Error:        {error_message}

Return ONLY a JSON object — no markdown, no explanation:
{{
  "bug_type": "UI Regression|API Contract Break|Data Integrity|Performance|Authentication|Network|Configuration",
  "severity": "Critical|High|Medium|Low",
  "priority": "P1|P2|P3|P4",
  "likely_cause": "brief root cause explanation",
  "affected_users": "who is affected (all users / admins / specific role)",
  "suggested_fix": "specific, actionable fix"
}}"""

        try:
            response = model.generate_content(prompt)
            text = response.text.strip()
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()
            result = json.loads(text)
            if isinstance(result, dict):
                return {**self._FALLBACK, **result}
        except json.JSONDecodeError as exc:
            logger.error("BugClassifier JSON parse error: %s", exc)
        except Exception as exc:
            logger.error("BugClassifier error: %s", exc)

        return dict(self._FALLBACK, likely_cause=error_message)

    # Legacy alias for backward compatibility
    def classify_bug(self, test_name: str, error_message: str, test_type: str = "ui") -> dict:
        return self.classify(test_name, error_message, test_type)
