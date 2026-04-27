"""
Microsoft Careers scraper — https://apply.careers.microsoft.com

This is the Phenom-powered career portal (separate from the
microsoft.wd1.myworkdayjobs.com Workday tenant we already scrape via
scraper/workday.py — Microsoft posts the same job in both, but Phenom
has the early-career / university grad pipeline).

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
    "https://apply.careers.microsoft.com/careers"
    "?start=0&location=Canada&pid=1970393556850543"
    "&sort_by=match&filter_include_remote=1"
)
# Phenom job links look like /careers/job/<id>
JOB_LINK_RE = re.compile(r"/careers/job/(\d+)")
MAX_PAGES = 5


def scrape() -> list[RawPosting]:
    results: list[RawPosting] = []
    seen: set[str] = set()

    with browser_session() as (_, _, page):
        if not goto_with_retry(page, SEARCH_URL):
            logger.warning("microsoft_careers: navigation failed")
            return []

        try:
            page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        # Phenom: scroll to trigger lazy-load
        for _ in range(MAX_PAGES):
            page.mouse.wheel(0, 4000)
            random_delay(1.0, 2.0)

        soup = BeautifulSoup(page.content(), "lxml")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if not JOB_LINK_RE.search(href):
                continue
            url = href if href.startswith("http") else f"https://apply.careers.microsoft.com{href.split('?')[0]}"
            if url in seen:
                continue

            title = clean_text(a.get_text(" "))
            if not title or not is_intern(title):
                continue

            location = ""
            row = a.find_parent(["li", "div", "article"])
            if row:
                loc_el = row.find(string=re.compile(r"(Canada|Toronto|Vancouver|Montreal|Ottawa|Remote)", re.I))
                if loc_el:
                    location = clean_text(str(loc_el))

            seen.add(url)
            results.append(RawPosting(
                company="Microsoft",
                role=title,
                url=url,
                source="microsoft_careers",
                location=location,
                priority_source=True,
            ))

    logger.info("microsoft_careers: %d intern postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.location, "|", p.url)
