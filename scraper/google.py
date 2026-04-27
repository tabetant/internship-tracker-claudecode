"""
Google careers scraper — https://www.google.com/about/careers/applications/jobs/results

Google's jobs site is a React SPA. We render the page in Playwright,
filter for intern roles, and extract job links matching /jobs/results/<id>.

Marked as a priority source.
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

from scraper.base import RawPosting, clean_text, random_delay
from scraper._playwright_util import browser_session, goto_with_retry, is_intern

logger = logging.getLogger(__name__)

SEARCH_URL = (
    "https://www.google.com/about/careers/applications/jobs/results"
    "?employment_type=INTERN&location=Canada&sort_by=date"
)
JOB_LINK_RE = re.compile(r"/jobs/results/(\d+)")
MAX_PAGES = 5


def scrape() -> list[RawPosting]:
    results: list[RawPosting] = []
    seen: set[str] = set()

    with browser_session() as (_, _, page):
        if not goto_with_retry(page, SEARCH_URL):
            logger.warning("google: navigation failed")
            return []

        try:
            page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        # Try clicking "Load more" / "Next" buttons up to MAX_PAGES times
        for _ in range(MAX_PAGES):
            btn = (
                page.query_selector("button:has-text('Load more')")
                or page.query_selector("button:has-text('Next')")
            )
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
            m = JOB_LINK_RE.search(href)
            if not m:
                continue
            url = f"https://www.google.com/about/careers/applications/jobs/results/{m.group(1)}"
            if url in seen:
                continue

            title = clean_text(a.get_text(" "))
            if not title or not is_intern(title):
                continue

            # Locations are typically in a sibling element
            location = ""
            row = a.find_parent(["li", "div", "article"])
            if row:
                loc_el = row.find(string=re.compile(r"(Canada|Toronto|Waterloo|Montreal|Vancouver|Remote)", re.I))
                if loc_el:
                    location = clean_text(str(loc_el))

            seen.add(url)
            results.append(RawPosting(
                company="Google",
                role=title,
                url=url,
                source="google",
                location=location,
                priority_source=True,
            ))

    logger.info("google: %d intern postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.location, "|", p.url)
