"""
CLNx (UofT Career Learning & Experience) scraper.

CLNx requires a UofT login (Shibboleth SSO) — full automation is fragile.
This module does what's publicly accessible and provides a logged-in helper.

Strategy:
  1. Public: none — CLNx is fully behind SSO.
  2. Authenticated: use Playwright with stored session cookies after
     a one-time manual login, then scrape the co-op job board.

Setup (one-time):
    python -m scraper.clnx --login
  This opens a browser, you log in manually, and the session is saved to
  .clnx_session.json. Subsequent runs reuse that session until it expires.
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from bs4 import BeautifulSoup

from scraper.base import RawPosting, random_delay, clean_text

logger = logging.getLogger(__name__)

_SESSION_FILE = Path(".clnx_session.json")
_CLNX_BASE = "https://clnx.utoronto.ca"
_JOBS_URL = f"{_CLNX_BASE}/myAccount/co-op/coop.htm"

INTERN_KEYWORDS = re.compile(r"\b(engineer|developer|software|technical|data|consult)\b", re.I)


def _save_session(context) -> None:
    cookies = context.cookies()
    _SESSION_FILE.write_text(json.dumps(cookies))
    logger.info("CLNx session saved to %s", _SESSION_FILE)


def _load_session(context) -> bool:
    if not _SESSION_FILE.exists():
        return False
    cookies = json.loads(_SESSION_FILE.read_text())
    context.add_cookies(cookies)
    return True


def _parse_job_table(html: str) -> list[RawPosting]:
    soup = BeautifulSoup(html, "lxml")
    postings: list[RawPosting] = []

    # CLNx renders a table of job postings
    for row in soup.select("table.job-listing tbody tr, tr.job-row"):
        try:
            cells = row.find_all("td")
            if len(cells) < 3:
                continue

            title = clean_text(cells[0].get_text())
            company = clean_text(cells[1].get_text())
            location = clean_text(cells[2].get_text()) if len(cells) > 2 else ""

            link = row.select_one("a[href*='job'], a[href*='posting']")
            if not link:
                continue

            href = link.get("href", "")
            if href.startswith("/"):
                href = _CLNX_BASE + href

            if not INTERN_KEYWORDS.search(title):
                continue

            postings.append(RawPosting(
                company=company,
                role=title,
                url=href,
                source="clnx",
                location=location,
            ))
        except Exception as exc:
            logger.debug("CLNx row parse error: %s", exc)

    return postings


def interactive_login() -> None:
    """Open a visible browser for manual login, then save session."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()
        page.goto(_CLNX_BASE, wait_until="networkidle", timeout=60_000)

        print("\nPlease log in to CLNx in the browser window.")
        print("After you are fully logged in and can see the dashboard, press Enter here.")
        input()

        _save_session(context)
        browser.close()
        print("Session saved. Future scrape() calls will use this session.")


def scrape() -> list[RawPosting]:
    if not _SESSION_FILE.exists():
        logger.warning(
            "CLNx: no session file found. Run `python -m scraper.clnx --login` first."
        )
        return []

    results: list[RawPosting] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context()

        if not _load_session(context):
            logger.warning("CLNx: could not load session.")
            browser.close()
            return []

        page = context.new_page()

        try:
            page.goto(_JOBS_URL, wait_until="networkidle", timeout=45_000)
            random_delay(1.5, 3.0)

            # Check if redirected to login (session expired)
            if "login" in page.url.lower() or "shibboleth" in page.url.lower():
                logger.warning("CLNx: session expired. Re-run --login.")
                browser.close()
                return []

            html = page.content()
            results = _parse_job_table(html)

        except PlaywrightTimeoutError:
            logger.warning("CLNx: timeout loading jobs page.")

        browser.close()

    logger.info("CLNx: found %d postings", len(results))
    return results


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    if "--login" in sys.argv:
        interactive_login()
    else:
        for p in scrape():
            print(p.company, "|", p.role, "|", p.url)
