"""
Greenhouse ATS scraper.

Greenhouse exposes a public JSON API:
  GET https://boards-api.greenhouse.io/v1/boards/{company}/jobs?content=true

We also accept a list of board slugs from EXTRA_GREENHOUSE_URLS in .env.
"""
from __future__ import annotations

import logging
import re
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from scraper.base import RawPosting, random_delay, clean_text
from scraper.sources import is_priority_greenhouse
from config.settings import EXTRA_GREENHOUSE_URLS

logger = logging.getLogger(__name__)

_API = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"

# Well-known companies on Greenhouse that hire interns/co-ops
DEFAULT_SLUGS = [
    "airbnb", "stripe", "figma", "notion", "ramp", "brex", "rippling",
    "benchling", "verkada", "anduril", "scale", "openai", "anthropic",
    "cohere", "wealthsimple", "shopify", "databricks", "huggingface",
    "lattice", "linear", "retool", "plaid", "gusto", "mercury",
]

INTERN_KEYWORDS = re.compile(
    r"\b(intern|internship|co-?op|student|new grad|entry.?level)\b", re.I
)


def _slug_from_url(url: str) -> str:
    """Extract slug from https://boards.greenhouse.io/slug or bare slug."""
    return url.rstrip("/").split("/")[-1]


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _fetch_jobs(slug: str) -> list[dict]:
    url = _API.format(slug=slug)
    resp = httpx.get(url, timeout=20, headers={"User-Agent": "internship-tool/1.0"})
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    return resp.json().get("jobs", [])


def _is_relevant(job: dict) -> bool:
    title = job.get("title", "")
    return bool(INTERN_KEYWORDS.search(title))


def _parse_job(job: dict, company: str, priority: bool = False) -> RawPosting:
    # location is either a plain string or a dict with a "name" key
    loc_raw = job.get("location", "")
    if isinstance(loc_raw, dict):
        location = loc_raw.get("name", "")
    else:
        location = str(loc_raw)

    # Strip HTML from content
    content = job.get("content", "")
    content = re.sub(r"<[^>]+>", " ", content)
    content = clean_text(content)[:3000]

    return RawPosting(
        company=company,
        role=clean_text(job.get("title", "")),
        url=job.get("absolute_url", ""),
        source="greenhouse",
        location=clean_text(str(location)),
        description=content,
        priority_source=priority,
    )


def scrape() -> list[RawPosting]:
    extra_slugs = [_slug_from_url(u) for u in EXTRA_GREENHOUSE_URLS]
    all_slugs = list(dict.fromkeys(DEFAULT_SLUGS + extra_slugs))  # dedup, preserve order

    results: list[RawPosting] = []

    for slug in all_slugs:
        logger.info("Greenhouse: fetching '%s'", slug)
        try:
            jobs = _fetch_jobs(slug)
        except Exception as exc:
            logger.warning("Greenhouse: failed for '%s': %s", slug, exc)
            random_delay(0.5, 1.5)
            continue

        company = slug.replace("-", " ").title()
        # Try to get company name from first job's metadata
        if jobs:
            co = jobs[0].get("company")
            if isinstance(co, dict):
                company = co.get("name", company)
            elif isinstance(co, str) and co:
                company = co

        priority = is_priority_greenhouse(slug)
        relevant = [j for j in jobs if _is_relevant(j)]
        for job in relevant:
            results.append(_parse_job(job, company, priority=priority))

        logger.debug("Greenhouse: %s → %d/%d relevant", slug, len(relevant), len(jobs))
        random_delay(0.3, 1.0)

    logger.info("Greenhouse: found %d total intern postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.url)
