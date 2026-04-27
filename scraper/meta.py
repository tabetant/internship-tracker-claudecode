"""
Meta careers scraper — https://www.metacareers.com/jobsearch?teams=...

Targets the three University Grad teams Antoine cares about:
  - University Grad - Business
  - University Grad - Engineering, Tech & Design
  - University Grad - PhD & Postdoc  (filtered out at the intelligence-agent
    level by the Education hard filter)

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
    "https://www.metacareers.com/jobsearch"
    "?teams%5B0%5D=University%20Grad%20-%20Business"
    "&teams%5B1%5D=University%20Grad%20-%20Engineering%2C%20Tech%20%26%20Design"
    "&teams%5B2%5D=University%20Grad%20-%20PhD%20%26%20Postdoc"
)
# Meta job links look like /jobs/<id>
JOB_LINK_RE = re.compile(r"/jobs/(\d+)")


def scrape() -> list[RawPosting]:
    results: list[RawPosting] = []
    seen: set[str] = set()

    with browser_session() as (_, _, page):
        if not goto_with_retry(page, SEARCH_URL):
            logger.warning("meta: navigation failed")
            return []

        try:
            page.wait_for_load_state("networkidle", timeout=25_000)
        except Exception:
            pass

        # Scroll to load more results
        for _ in range(6):
            page.mouse.wheel(0, 4000)
            random_delay(1.0, 2.0)

        soup = BeautifulSoup(page.content(), "lxml")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            m = JOB_LINK_RE.search(href)
            if not m:
                continue
            url = f"https://www.metacareers.com/jobs/{m.group(1)}"
            if url in seen:
                continue

            title = clean_text(a.get_text(" "))
            if not title:
                continue
            # Meta's University Grad pipeline is intern-equivalent even when
            # the title doesn't say "intern" (e.g. "Software Engineer, University Grad")
            if not (is_intern(title) or "university grad" in title.lower()):
                continue

            location = ""
            row = a.find_parent(["li", "div", "article"])
            if row:
                loc_el = row.find(string=re.compile(r"(Canada|Toronto|Vancouver|Montreal|Remote)", re.I))
                if loc_el:
                    location = clean_text(str(loc_el))

            seen.add(url)
            results.append(RawPosting(
                company="Meta",
                role=title,
                url=url,
                source="meta",
                location=location,
                priority_source=True,
            ))

    logger.info("meta: %d intern/grad postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.location, "|", p.url)
