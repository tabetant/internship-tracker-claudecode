"""
Shared Playwright helpers for the bespoke career-portal scrapers.

These portals (Apple, Google, Microsoft Phenom, Meta, PwC, Deloitte, EY)
sit behind Akamai/Cloudflare/Phenom challenges that block plain HTTP, so
each one requires a real browser session. This module owns the Playwright
boilerplate.
"""
from __future__ import annotations

import logging
import re
import time
from contextlib import contextmanager
from typing import Iterator

from playwright.sync_api import (
    sync_playwright,
    Browser,
    BrowserContext,
    Page,
    TimeoutError as PlaywrightTimeoutError,
)

logger = logging.getLogger(__name__)

INTERN_RE = re.compile(r"\b(intern|internship|co-?op|student|new grad|university grad)\b", re.I)

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


@contextmanager
def browser_session(headless: bool = True) -> Iterator[tuple[Browser, BrowserContext, Page]]:
    """Yield a Playwright browser/context/page with sane defaults."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1366, "height": 900},
            locale="en-CA",
        )
        page = context.new_page()
        page.set_default_timeout(45_000)
        try:
            yield browser, context, page
        finally:
            browser.close()


def goto_with_retry(page: Page, url: str, attempts: int = 2) -> bool:
    """Navigate, tolerating one transient failure."""
    for i in range(attempts):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45_000)
            return True
        except PlaywrightTimeoutError as exc:
            logger.warning("goto timeout (%d/%d) for %s: %s", i + 1, attempts, url, exc)
            time.sleep(2.0)
        except Exception as exc:
            logger.warning("goto error (%d/%d) for %s: %s", i + 1, attempts, url, exc)
            time.sleep(2.0)
    return False


def is_intern(text: str) -> bool:
    return bool(INTERN_RE.search(text or ""))
