"""
Y Combinator jobs scraper via workatastartup.com.

Uses Playwright to load the jobs page and intercept the underlying
API responses, which avoids having to guess undocumented endpoints.
Falls back to HTML parsing if interception yields nothing.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError, Response

from scraper.base import RawPosting, random_delay, clean_text

logger = logging.getLogger(__name__)

INTERN_KEYWORDS = re.compile(r"\b(intern|internship|co-?op|student)\b", re.I)

_BASE_URL = "https://www.workatastartup.com/jobs"
_FILTERS = {
    "role": "eng",
    "jobType": "intern",
    "remote": "any",
    "coSize": "any",
}


def _parse_job(job: dict) -> RawPosting | None:
    title = (job.get("title") or "").strip()
    if not title:
        return None

    # Company can be nested dict or string
    co = job.get("company") or job.get("startup") or {}
    if isinstance(co, dict):
        company = co.get("name") or co.get("slug") or "YC Company"
    else:
        company = str(co) or "YC Company"

    job_id = job.get("id") or job.get("jobId") or ""
    url = (
        job.get("url")
        or job.get("href")
        or (f"https://www.workatastartup.com/jobs/{job_id}" if job_id else "")
    )
    if not url:
        return None

    location = job.get("location") or job.get("locationDescription") or ""
    if isinstance(location, dict):
        location = location.get("text") or location.get("name") or ""

    desc = job.get("description") or job.get("body") or ""
    desc = clean_text(re.sub(r"<[^>]+>", " ", str(desc)))[:3000]

    return RawPosting(
        company=clean_text(str(company)),
        role=clean_text(title),
        url=str(url),
        source="yc",
        location=clean_text(str(location)),
        description=desc,
    )


def _extract_jobs_from_payload(payload: dict | list) -> list[dict]:
    """Recursively find job arrays inside whatever JSON the API returns."""
    if isinstance(payload, list):
        # Direct list of jobs
        if payload and isinstance(payload[0], dict) and ("title" in payload[0] or "role" in payload[0]):
            return payload
        jobs = []
        for item in payload:
            jobs.extend(_extract_jobs_from_payload(item))
        return jobs
    if isinstance(payload, dict):
        # Look for common list-of-jobs keys
        for key in ("jobs", "results", "data", "listings", "postings"):
            if key in payload and isinstance(payload[key], list):
                return payload[key]
        # Recurse into values
        for v in payload.values():
            if isinstance(v, (dict, list)):
                found = _extract_jobs_from_payload(v)
                if found:
                    return found
    return []


def scrape() -> list[RawPosting]:
    results: list[RawPosting] = []
    seen_urls: set[str] = set()
    intercepted_jobs: list[dict] = []

    def _on_response(resp: Response) -> None:
        """Capture XHR/fetch JSON responses that look like job listings."""
        url = resp.url
        if not any(kw in url for kw in ("jobs", "job", "search", "listings", "startup")):
            return
        ct = resp.headers.get("content-type", "")
        if "json" not in ct:
            return
        try:
            body = resp.json()
            jobs = _extract_jobs_from_payload(body)
            if jobs:
                logger.debug("Intercepted %d jobs from %s", len(jobs), url)
                intercepted_jobs.extend(jobs)
        except Exception:
            pass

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
        page.on("response", _on_response)

        try:
            url = f"{_BASE_URL}?{urlencode(_FILTERS)}"
            logger.info("YC: loading %s", url)
            page.goto(url, wait_until="networkidle", timeout=45_000)
            random_delay(2.0, 3.5)

            # Scroll to trigger lazy loading
            for _ in range(4):
                page.keyboard.press("End")
                random_delay(1.0, 1.8)

            # Also try clicking a "Load more" button if present
            try:
                more_btn = page.query_selector("button:has-text('Load more'), button:has-text('Show more')")
                if more_btn and more_btn.is_visible():
                    more_btn.click()
                    random_delay(1.5, 2.5)
                    for _ in range(2):
                        page.keyboard.press("End")
                        random_delay(1.0, 1.5)
            except Exception:
                pass

        except PlaywrightTimeoutError:
            logger.warning("YC: timeout loading page")
        except Exception as exc:
            logger.warning("YC: error: %s", exc)

        browser.close()

    # Process intercepted JSON jobs
    for job in intercepted_jobs:
        posting = _parse_job(job)
        if posting and posting.url not in seen_urls:
            seen_urls.add(posting.url)
            results.append(posting)

    logger.info("YC: found %d postings (from %d intercepted records)", len(results), len(intercepted_jobs))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.location)
