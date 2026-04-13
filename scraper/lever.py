"""
Lever ATS scraper.

Lever exposes a public JSON API:
  GET https://api.lever.co/v0/postings/{company}?mode=json&commitment=Internship
"""
from __future__ import annotations

import logging
import re
from urllib.parse import urlencode

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from scraper.base import RawPosting, random_delay, clean_text
from config.settings import EXTRA_LEVER_URLS

logger = logging.getLogger(__name__)

_API = "https://api.lever.co/v0/postings/{slug}"

DEFAULT_SLUGS = [
    # Confirmed 200 from prior runs
    "wealthsimple",
    "metabase",
    "flatfile",
    # Toronto / Canada
    "koho",
    "tulip-retail",
    "integrate-ai",
    "miovision",
    "snapcommerce",
    "ritual",
    # US tech known to use Lever
    "duolingo",
    "asana",
    "mozilla",
    "elastic",
    "twilio",
    "cloudflare",
    "hashicorp",
    "netlify",
    "algolia",
    "amplitude",
    "heap",
    "segment",
    "launchdarkly",
    "snyk",
    "postman",
    "sentry",
    "grafana",
    "discord",
    "dropbox",
]

INTERN_KEYWORDS = re.compile(
    r"\b(intern|internship|co-?op|student|new grad|entry.?level)\b", re.I
)


def _slug_from_url(url: str) -> str:
    return url.rstrip("/").split("/")[-1]


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _fetch_postings(slug: str) -> list[dict]:
    params = {"mode": "json", "limit": "200"}
    url = f"{_API.format(slug=slug)}?{urlencode(params)}"
    resp = httpx.get(url, timeout=20, headers={"User-Agent": "internship-tool/1.0"})
    if resp.status_code in (404, 403):
        return []
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, list) else []


def _is_relevant(posting: dict) -> bool:
    title = posting.get("text", "")
    commitment = posting.get("commitment", "").lower()
    return bool(INTERN_KEYWORDS.search(title)) or "intern" in commitment


def _parse_posting(posting: dict, company: str) -> RawPosting:
    # Strip HTML from description
    desc_parts = posting.get("descriptionPlain", "") or ""
    desc = clean_text(re.sub(r"<[^>]+>", " ", desc_parts))[:3000]

    location = posting.get("categories", {}).get("location", "") or ""
    team = posting.get("categories", {}).get("team", "") or ""

    return RawPosting(
        company=company,
        role=clean_text(posting.get("text", "")),
        url=posting.get("hostedUrl", ""),
        source="lever",
        location=clean_text(location),
        description=desc,
    )


def scrape() -> list[RawPosting]:
    extra_slugs = [_slug_from_url(u) for u in EXTRA_LEVER_URLS]
    all_slugs = list(dict.fromkeys(DEFAULT_SLUGS + extra_slugs))

    results: list[RawPosting] = []

    for slug in all_slugs:
        logger.info("Lever: fetching '%s'", slug)
        try:
            postings = _fetch_postings(slug)
        except Exception as exc:
            logger.warning("Lever: failed for '%s': %s", slug, exc)
            random_delay(0.5, 1.5)
            continue

        company = slug.replace("-", " ").title()
        relevant = [p for p in postings if _is_relevant(p)]
        for p in relevant:
            results.append(_parse_posting(p, company))

        logger.debug("Lever: %s → %d/%d relevant", slug, len(relevant), len(postings))
        random_delay(0.3, 1.0)

    logger.info("Lever: found %d total intern postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape():
        print(p.company, "|", p.role, "|", p.url)
