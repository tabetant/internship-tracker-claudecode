"""
Apple jobs scraper — https://jobs.apple.com/en-ca/search?location=canada-CANC

The jobs.apple.com API sits behind Akamai bot detection, so we render the
search page in Playwright and pull links matching /details/<id>/... from
the rendered DOM. Pagination is handled by clicking "Show more results"
until exhausted (capped to avoid runaway scraping).

Marked as a priority source.
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

from scraper.base import RawPosting, clean_text, random_delay
from scraper._playwright_util import browser_session, goto_with_retry, is_intern

logger = logging.getLogger(__name__)

SEARCH_URL = "https://jobs.apple.com/en-ca/search?search=intern&location=canada-CANC&sort=newest"
JOB_LINK_RE = re.compile(r"^/en-ca/details/")
MAX_PAGES = 5  # safety cap on "Show more" clicks


def scrape() -> list[RawPosting]:
    results: list[RawPosting] = []
    seen: set[str] = set()

    with browser_session() as (_, _, page):
        if not goto_with_retry(page, SEARCH_URL):
            logger.warning("apple: navigation failed")
            return []

        # Akamai sometimes serves a challenge page; give JS a moment to settle
        try:
            page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        # Click "Show more results" up to MAX_PAGES times
        for _ in range(MAX_PAGES):
            btn = page.query_selector("button:has-text('Show more')")
            if not btn:
                break
            try:
                btn.click()
                random_delay(1.0, 2.0)
            except Exception:
                break

        soup = BeautifulSoup(page.content(), "lxml")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if not JOB_LINK_RE.match(href):
                continue
            url = f"https://jobs.apple.com{href.split('?')[0]}"
            if url in seen:
                continue

            title = clean_text(a.get_text(" "))
            if not title or not is_intern(title):
                continue

            # Look for a sibling/nearby element with location text
            location = ""
            row = a.find_parent(["li", "tr", "article", "div"])
            if row:
                loc_el = row.find(string=re.compile(r"(Canada|Toronto|Vancouver|Ottawa|Montreal|Remote)", re.I))
                if loc_el:
                    location = clean_text(str(loc_el))

            seen.add(url)
            results.append(RawPosting(
                company="Apple",
                role=title,
                url=url,
                source="apple",
                location=location,
                priority_source=True,
            ))

    logger.info("apple: %d intern postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.location, "|", p.url)
