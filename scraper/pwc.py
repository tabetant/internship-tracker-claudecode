"""
PwC Canada campus scraper — https://jobs-ca.pwc.com/campus/ca/en/co-op-internship-opportunities

PwC's site is Phenom-powered; we render in Playwright and extract
links matching /campus/ca/en/job/<id>.

Marked as a priority source.
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

from scraper.base import RawPosting, clean_text, random_delay
from scraper._playwright_util import browser_session, goto_with_retry, is_intern

logger = logging.getLogger(__name__)

SEARCH_URL = "https://jobs-ca.pwc.com/campus/ca/en/co-op-internship-opportunities"
JOB_LINK_RE = re.compile(r"/campus/ca/en/job/(\d+)")


def scrape() -> list[RawPosting]:
    results: list[RawPosting] = []
    seen: set[str] = set()

    with browser_session() as (_, _, page):
        if not goto_with_retry(page, SEARCH_URL):
            logger.warning("pwc: navigation failed")
            return []

        try:
            page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass

        # Scroll & try "Load more"
        for _ in range(6):
            page.mouse.wheel(0, 4000)
            random_delay(0.8, 1.5)
            btn = page.query_selector("button:has-text('Load more'), button:has-text('Show more')")
            if btn:
                try:
                    btn.click()
                    random_delay(1.0, 2.0)
                except Exception:
                    pass

        soup = BeautifulSoup(page.content(), "lxml")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            m = JOB_LINK_RE.search(href)
            if not m:
                continue
            url = href if href.startswith("http") else f"https://jobs-ca.pwc.com{href.split('?')[0]}"
            if url in seen:
                continue

            title = clean_text(a.get_text(" "))
            if not title:
                continue
            # PwC campus page is already filtered to co-op/internship roles,
            # but we double-check in case unrelated links sneak in.
            if not is_intern(title):
                continue

            location = ""
            row = a.find_parent(["li", "div", "article"])
            if row:
                loc_el = row.find(string=re.compile(r"(Canada|Toronto|Montreal|Vancouver|Calgary|Ottawa)", re.I))
                if loc_el:
                    location = clean_text(str(loc_el))

            seen.add(url)
            results.append(RawPosting(
                company="PwC",
                role=title,
                url=url,
                source="pwc",
                location=location,
                priority_source=True,
            ))

    logger.info("pwc: %d intern/co-op postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.location, "|", p.url)
