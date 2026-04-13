"""
LinkedIn Jobs scraper — uses Playwright to search for co-op/intern postings.

LinkedIn is heavily rate-limited. This scraper:
  - Uses public job-search URLs (no login required for basic data)
  - Adds realistic delays between requests
  - Falls back gracefully when blocked

Usage:
    python -m scraper.linkedin
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Generator

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from bs4 import BeautifulSoup

from scraper.base import RawPosting, random_delay, clean_text

logger = logging.getLogger(__name__)

# Public LinkedIn job-search endpoint — no auth needed for listing pages
_BASE = "https://www.linkedin.com/jobs/search"

SEARCH_QUERIES = [
    ("software engineer intern", "Toronto, Ontario, Canada"),
    ("software developer co-op", "Toronto, Ontario, Canada"),
    ("technical consultant intern", "Toronto, Ontario, Canada"),
    ("software engineer intern", "Canada"),
    ("software engineer intern", "United States"),
    ("co-op software", "Toronto, Ontario, Canada"),
]


def _build_url(keywords: str, location: str, start: int = 0) -> str:
    from urllib.parse import urlencode
    params = {
        "keywords": keywords,
        "location": location,
        "f_JT": "I",           # Job type = Internship
        "f_TPR": "r2592000",   # Posted within 30 days
        "start": start,
    }
    return f"{_BASE}?{urlencode(params)}"


def _parse_job_cards(html: str, source_url: str) -> list[RawPosting]:
    soup = BeautifulSoup(html, "lxml")
    postings: list[RawPosting] = []

    for card in soup.select("li.jobs-search__results-list > div, li > div.base-card"):
        try:
            title_el = card.select_one("h3.base-search-card__title, h3")
            company_el = card.select_one("h4.base-search-card__subtitle, h4")
            location_el = card.select_one("span.job-search-card__location")
            link_el = card.select_one("a.base-card__full-link, a[href*='/jobs/view/']")

            if not (title_el and company_el and link_el):
                continue

            href = link_el.get("href", "")
            # Strip tracking query params — keep only the path
            href = re.sub(r"\?.*", "", href)

            postings.append(RawPosting(
                company=clean_text(company_el.get_text()),
                role=clean_text(title_el.get_text()),
                url=href,
                source="linkedin",
                location=clean_text(location_el.get_text()) if location_el else "",
            ))
        except Exception as exc:
            logger.debug("Card parse error: %s", exc)

    return postings


def scrape(max_results_per_query: int = 50) -> list[RawPosting]:
    results: list[RawPosting] = []
    seen_urls: set[str] = set()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()

        for keywords, location in SEARCH_QUERIES:
            logger.info("LinkedIn: searching '%s' in '%s'", keywords, location)
            start = 0
            while start < max_results_per_query:
                url = _build_url(keywords, location, start)
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                    random_delay(2.0, 4.5)
                    html = page.content()
                except PlaywrightTimeoutError:
                    logger.warning("LinkedIn timeout at %s", url)
                    break

                batch = _parse_job_cards(html, url)
                if not batch:
                    break

                for p in batch:
                    if p.url not in seen_urls:
                        seen_urls.add(p.url)
                        results.append(p)

                start += 25
                random_delay(1.5, 3.0)

        browser.close()

    logger.info("LinkedIn: found %d postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape(max_results_per_query=25):
        print(p)
