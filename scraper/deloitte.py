"""
Deloitte Canada campus scraper —
https://careers.deloitte.ca/go/Studentnew-graduate-opportunities/984400/

SAP SuccessFactors-powered career site. Render in Playwright and extract
links matching /job/<location>/.../<id>/.

Marked as a priority source.
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

from scraper.base import RawPosting, clean_text, random_delay
from scraper._playwright_util import browser_session, goto_with_retry, is_intern

logger = logging.getLogger(__name__)

SEARCH_URL = "https://careers.deloitte.ca/go/Studentnew-graduate-opportunities/984400/"
JOB_LINK_RE = re.compile(r"/job/[^/]+/[^/]+/(\d+)")
MAX_PAGES = 6


def scrape() -> list[RawPosting]:
    results: list[RawPosting] = []
    seen: set[str] = set()

    with browser_session() as (_, _, page):
        if not goto_with_retry(page, SEARCH_URL):
            logger.warning("deloitte: navigation failed")
            return []

        try:
            page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        # SuccessFactors paginates with "Next" button
        for _ in range(MAX_PAGES):
            soup = BeautifulSoup(page.content(), "lxml")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                m = JOB_LINK_RE.search(href)
                if not m:
                    continue
                url = href if href.startswith("http") else f"https://careers.deloitte.ca{href.split('?')[0]}"
                if url in seen:
                    continue

                title = clean_text(a.get_text(" "))
                if not title or not is_intern(title):
                    continue

                location = ""
                row = a.find_parent(["tr", "li", "div", "article"])
                if row:
                    loc_el = row.find(string=re.compile(r"(Canada|Toronto|Montreal|Vancouver|Calgary|Ottawa)", re.I))
                    if loc_el:
                        location = clean_text(str(loc_el))

                seen.add(url)
                results.append(RawPosting(
                    company="Deloitte",
                    role=title,
                    url=url,
                    source="deloitte",
                    location=location,
                    priority_source=True,
                ))

            next_btn = page.query_selector("a:has-text('Next'), button:has-text('Next')")
            if not next_btn:
                break
            try:
                next_btn.click()
                random_delay(1.5, 2.5)
            except Exception:
                break

    logger.info("deloitte: %d intern/co-op postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.location, "|", p.url)
