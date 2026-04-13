"""
Indeed scraper — searches for co-op/intern postings via public search URLs.

Uses Playwright + BeautifulSoup. No login required for listing pages.
"""
from __future__ import annotations

import logging
import re
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from bs4 import BeautifulSoup

from scraper.base import RawPosting, random_delay, clean_text

logger = logging.getLogger(__name__)

_BASE = "https://ca.indeed.com/jobs"

SEARCH_QUERIES = [
    ("software engineer intern", "Toronto, ON"),
    ("software developer co-op", "Toronto, ON"),
    ("technical consultant intern", "Toronto, ON"),
    ("software engineer intern", "Canada"),
    ("software engineer co-op", "Canada"),
]


def _build_url(query: str, location: str, start: int = 0) -> str:
    params = {
        "q": query,
        "l": location,
        "jt": "internship",
        "fromage": "30",
        "start": start,
    }
    return f"{_BASE}?{urlencode(params)}"


def _parse_cards(html: str) -> list[RawPosting]:
    soup = BeautifulSoup(html, "lxml")
    postings: list[RawPosting] = []

    for card in soup.select("div.job_seen_beacon, div[data-testid='slider_item']"):
        try:
            title_el = card.select_one("h2.jobTitle span[title], h2.jobTitle a span")
            company_el = card.select_one("span[data-testid='company-name'], span.companyName")
            location_el = card.select_one("div[data-testid='text-location'], div.companyLocation")
            link_el = card.select_one("h2.jobTitle a, a.jcs-JobTitle")

            if not (title_el and company_el and link_el):
                continue

            href = link_el.get("href", "")
            if href.startswith("/"):
                href = "https://ca.indeed.com" + href
            href = re.sub(r"&vjk=\w+", "", href)

            postings.append(RawPosting(
                company=clean_text(company_el.get_text()),
                role=clean_text(title_el.get_text()),
                url=href,
                source="indeed",
                location=clean_text(location_el.get_text()) if location_el else "",
            ))
        except Exception as exc:
            logger.debug("Indeed card parse error: %s", exc)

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

        for query, location in SEARCH_QUERIES:
            logger.info("Indeed: searching '%s' in '%s'", query, location)
            start = 0
            while start < max_results_per_query:
                url = _build_url(query, location, start)
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                    random_delay(2.0, 4.0)
                    html = page.content()
                except PlaywrightTimeoutError:
                    logger.warning("Indeed timeout at %s", url)
                    break

                batch = _parse_cards(html)
                if not batch:
                    break

                for p in batch:
                    if p.url not in seen_urls:
                        seen_urls.add(p.url)
                        results.append(p)

                start += 10
                random_delay(1.5, 3.0)

        browser.close()

    logger.info("Indeed: found %d postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape(max_results_per_query=20):
        print(p)
