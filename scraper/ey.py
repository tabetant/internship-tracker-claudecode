"""
EY Yello board scraper —
https://eyglobal.yello.co/job_boards/c1riT--B2O-KySgYWsZO1Q?locale=en

Yello is a campus-recruiting platform. Render in Playwright and extract
links to job_postings/<id>.

Marked as a priority source.
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

from scraper.base import RawPosting, clean_text, random_delay
from scraper._playwright_util import browser_session, goto_with_retry, is_intern

logger = logging.getLogger(__name__)

SEARCH_URL = "https://eyglobal.yello.co/job_boards/c1riT--B2O-KySgYWsZO1Q?locale=en"
JOB_LINK_RE = re.compile(r"/job_postings/([\w-]+)")


def scrape() -> list[RawPosting]:
    results: list[RawPosting] = []
    seen: set[str] = set()

    with browser_session() as (_, _, page):
        if not goto_with_retry(page, SEARCH_URL):
            logger.warning("ey: navigation failed")
            return []

        try:
            page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        for _ in range(8):
            page.mouse.wheel(0, 4000)
            random_delay(0.8, 1.5)

        soup = BeautifulSoup(page.content(), "lxml")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            m = JOB_LINK_RE.search(href)
            if not m:
                continue
            url = href if href.startswith("http") else f"https://eyglobal.yello.co{href.split('?')[0]}"
            if url in seen:
                continue

            title = clean_text(a.get_text(" "))
            if not title:
                continue
            # The Yello board may include all early-talent roles; keep intern-ish
            if not is_intern(title):
                continue

            location = ""
            row = a.find_parent(["li", "div", "article", "tr"])
            if row:
                loc_el = row.find(string=re.compile(r"(Canada|Toronto|Montreal|Vancouver|Calgary|Ottawa)", re.I))
                if loc_el:
                    location = clean_text(str(loc_el))

            seen.add(url)
            results.append(RawPosting(
                company="EY",
                role=title,
                url=url,
                source="ey",
                location=location,
                priority_source=True,
            ))

    logger.info("ey: %d intern postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.location, "|", p.url)
