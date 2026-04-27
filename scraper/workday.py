"""
Workday ATS scraper.

Workday doesn't have a public REST API, so we use Playwright to load
each company's careers page, search for intern/co-op roles, and extract
job listings from the rendered DOM.

Base URLs look like:
  https://{tenant}.wd1.myworkdayjobs.com/en-US/careers
  https://{tenant}.wd5.myworkdayjobs.com/en-US/External
"""
from __future__ import annotations

import json
import logging
import re

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from bs4 import BeautifulSoup

from scraper.base import RawPosting, random_delay, clean_text
from scraper.sources import is_priority_workday
from config.settings import EXTRA_WORKDAY_URLS

logger = logging.getLogger(__name__)

# Canadian banks & large employers on Workday that hire interns
DEFAULT_WORKDAY_URLS = [
    "https://rbc.wd3.myworkdayjobs.com/en-US/RBC_Careers",
    "https://td.wd3.myworkdayjobs.com/en-US/TD_Bank_Careers",
    "https://bmo.wd3.myworkdayjobs.com/en-US/External",
    "https://cibc.wd3.myworkdayjobs.com/en-US/CIBC_Careers",
    "https://scotiabank.wd3.myworkdayjobs.com/en-US/Scotiabank_Careers",
    "https://rogers.wd3.myworkdayjobs.com/en-US/Rogers_External",
    "https://bell.wd3.myworkdayjobs.com/en-US/Bell_Careers",
    "https://sunlife.wd3.myworkdayjobs.com/en-US/Sunlife",
    "https://manulife.wd3.myworkdayjobs.com/en-US/Manulife_Careers",
    "https://microsoft.wd1.myworkdayjobs.com/en-US/Global",
    "https://ibm.wd3.myworkdayjobs.com/en-US/IBM_Careers",
]

INTERN_KEYWORDS = re.compile(
    r"\b(intern|internship|co-?op|student)\b", re.I
)


def _extract_jobs_from_workday_page(page, base_url: str) -> list[RawPosting]:
    """Navigate a Workday careers page, search intern, and extract results."""
    results: list[RawPosting] = []
    priority = is_priority_workday(base_url)

    try:
        page.goto(base_url, wait_until="networkidle", timeout=45_000)
        random_delay(2.0, 3.5)

        # Try to use the search box
        search_box = page.query_selector("input[data-automation-id='searchBox'], input[placeholder*='Search']")
        if search_box:
            search_box.fill("intern")
            search_box.press("Enter")
            random_delay(2.0, 3.5)

        html = page.content()
        soup = BeautifulSoup(html, "lxml")

        # Workday renders job cards with data-automation-id
        for card in soup.select("[data-automation-id='jobTitle'], li.css-1q2dra3"):
            try:
                title_el = card.select_one("[data-automation-id='jobTitle'] a, a[data-automation-id='jobTitle']") or card
                link_el = card.select_one("a") or card.find_parent("a")

                title = clean_text(title_el.get_text())
                if not INTERN_KEYWORDS.search(title):
                    continue

                href = ""
                if link_el and link_el.name == "a":
                    href = link_el.get("href", "")
                elif title_el and title_el.name == "a":
                    href = title_el.get("href", "")

                if href and not href.startswith("http"):
                    from urllib.parse import urlparse
                    parsed = urlparse(base_url)
                    href = f"{parsed.scheme}://{parsed.netloc}{href}"

                # Try to find company name from page title or URL
                company = re.sub(r"\.(wd\d+\.myworkdayjobs\.com).*", "", base_url.split("//")[-1])
                company = company.replace(".", " ").replace("-", " ").title()

                location_el = card.select_one("[data-automation-id='locationRef'], dd.css-129m7dg")
                location = clean_text(location_el.get_text()) if location_el else ""

                if title and href:
                    results.append(RawPosting(
                        company=company,
                        role=title,
                        url=href,
                        source="workday",
                        location=location,
                        priority_source=priority,
                    ))
            except Exception as exc:
                logger.debug("Workday card parse error: %s", exc)

    except PlaywrightTimeoutError:
        logger.warning("Workday timeout: %s", base_url)
    except Exception as exc:
        logger.warning("Workday error for %s: %s", base_url, exc)

    return results


def scrape() -> list[RawPosting]:
    all_urls = list(dict.fromkeys(DEFAULT_WORKDAY_URLS + EXTRA_WORKDAY_URLS))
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
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()

        for url in all_urls:
            logger.info("Workday: scraping %s", url)
            batch = _extract_jobs_from_workday_page(page, url)
            for p in batch:
                if p.url not in seen_urls:
                    seen_urls.add(p.url)
                    results.append(p)
            random_delay(1.5, 3.0)

        browser.close()

    logger.info("Workday: found %d postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.url)
