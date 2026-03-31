"""
Iridium QA — Self-Healing Locator
When a Playwright selector fails, asks Gemini for an alternative,
retries the action, and updates config.yaml so future runs use the fix.
"""

import logging
from typing import Optional, Callable

logger = logging.getLogger(__name__)


class SelfHealer:
    """
    Heals broken CSS/XPath selectors using Gemini AI.
    Optionally persists healed selectors back to config.yaml.
    """

    MODEL = "gemini-2.5-flash"

    def __init__(self, log_fn: Optional[Callable[[str, str], None]] = None):
        self._log = log_fn or (lambda msg, lvl="info": logger.info(msg))
        self._model = None
        self.healing_log: list[dict] = []

    def _get_model(self):
        if self._model is not None:
            return self._model
        try:
            import google.generativeai as genai
            from src.core.config_loader import config
            api_key = config.gemini_api_key
            if not api_key:
                self._log("GEMINI_API_KEY not set — self-healer disabled", "warning")
                return None
            genai.configure(api_key=api_key)
            self._model = genai.GenerativeModel(self.MODEL)
            return self._model
        except ImportError:
            self._log("google-generativeai not installed", "error")
        except Exception as exc:
            self._log(f"SelfHealer init failed: {exc}", "error")
        return None

    def heal_selector(
        self,
        broken_selector: str,
        page_html: str,
        page_title: str = "",
        config_key: Optional[str] = None,
    ) -> Optional[str]:
        """
        Ask Gemini for a working alternative to `broken_selector`.

        Args:
            broken_selector: The CSS selector that failed.
            page_html:       Current page HTML/DOM (trimmed to ~4 KB).
            page_title:      Page title for context.
            config_key:      If given (e.g. "login_email"), persist healed
                             selector to config.yaml under selectors.<key>.

        Returns the healed selector string, or None on failure.
        """
        model = self._get_model()
        if model is None:
            return None

        self._log(f"Healing broken selector: {broken_selector}", "warning")

        prompt = f"""You are a QA automation expert. A CSS selector has stopped working.

Page title: {page_title}
Broken selector: {broken_selector}

Page HTML (excerpt):
{page_html[:4000]}

Return ONLY the replacement CSS selector or XPath — nothing else.
No quotes. No explanation. Just the selector."""

        try:
            response = model.generate_content(prompt)
            healed = response.text.strip().strip("'\"")
            if not healed:
                self._log("Gemini returned empty selector", "error")
                return None

            self._log(f"Healed: {broken_selector}  →  {healed}", "success")
            self.healing_log.append({
                "original": broken_selector,
                "healed": healed,
                "page": page_title,
            })

            # Persist back to config if a key was provided
            if config_key:
                self._persist(config_key, healed)

            return healed

        except Exception as exc:
            self._log(f"SelfHealer error: {exc}", "error")
            return None

    def heal_and_retry(
        self,
        broken_selector: str,
        page,  # Playwright Page object
        action: str = "click",
        value: str = "",
        config_key: Optional[str] = None,
    ) -> bool:
        """
        Heal `broken_selector` then retry `action` on the Playwright page.

        action: "click" | "fill" | "visible"
        value:  text to fill (only used when action=="fill")

        Returns True on success, False on failure.
        """
        try:
            html = page.content()
            title = page.title()
            # Trim script/style noise
            import re
            html = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
            html = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.DOTALL | re.IGNORECASE)
        except Exception:
            html, title = "", ""

        healed = self.heal_selector(broken_selector, html, title, config_key)
        if not healed:
            return False

        try:
            if action == "click":
                page.click(healed, timeout=10_000)
            elif action == "fill":
                page.fill(healed, value, timeout=10_000)
            elif action == "visible":
                return page.is_visible(healed)
            return True
        except Exception as exc:
            self._log(f"Retry with healed selector failed: {exc}", "error")
            return False

    def _persist(self, config_key: str, selector: str):
        """Write healed selector to config.yaml."""
        try:
            from src.core.config_loader import config
            config.set("selectors", config_key, selector)
            config.save()
            self._log(f"Persisted healed selector [{config_key}] to config.yaml", "success")
        except Exception as exc:
            self._log(f"Could not persist healed selector: {exc}", "warning")

    def get_report(self) -> list[dict]:
        return list(self.healing_log)

    # Legacy alias
    def heal_locator(self, broken_selector: str, page_title: str, page_context: str) -> str:
        result = self.heal_selector(broken_selector, page_context, page_title)
        return result or broken_selector
