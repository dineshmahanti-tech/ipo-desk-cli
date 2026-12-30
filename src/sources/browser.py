import logging
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


def is_playwright_available() -> bool:
    """Return True if playwright package is importable in the current environment."""
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except ImportError:
        return False


def fetch_rendered_html(
    url: str,
    timeout_ms: int = 10000,
    wait_ms: int = 1500,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Render a JavaScript-heavy page using headless Chromium via Playwright.
    Always degrades gracefully: returns (None, error_message) if Playwright
    is not installed, browser launch fails, or navigation times out.
    """
    if not is_playwright_available():
        return None, "playwright_not_installed"

    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                    )
                )
                page = context.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                page.wait_for_timeout(wait_ms)
                html = page.content()
                return html, None
            finally:
                browser.close()
    except Exception as exc:
        logger.warning("Playwright render failed for %s: %s", url, exc)
        return None, str(exc)
