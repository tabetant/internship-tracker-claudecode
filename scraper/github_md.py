"""
GitHub awesome-list scraper — negarprh/Canadian-Tech-Internships-2026.

Parses the markdown table from the repo's README. The table has columns:
    | Company | Role | Location | Apply | Date Posted |

Special row syntax:
- "↳" in the Company cell means "same as previous row's company"
- Apply cell is `[![Apply](shield-url)](real-url)` — we extract the inner URL

This source is intentionally NOT marked as priority — it's a high-volume
aggregator that would drown out the curated priority portals.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime

import httpx

from scraper.base import RawPosting, clean_text

logger = logging.getLogger(__name__)

README_URL = (
    "https://raw.githubusercontent.com/negarprh/"
    "Canadian-Tech-Internships-2026/main/README.md"
)

# Markdown shield link inside the Apply column
_APPLY_LINK_RE = re.compile(r"\]\((https?://[^)]+)\)")
# Bracketed alt link, fallback
_BRACKET_LINK_RE = re.compile(r"\[(?:[^\]]*)\]\((https?://[^)]+)\)")
# Date like "Apr 22, 2026"
_DATE_RE = re.compile(r"\b([A-Z][a-z]{2})\s+(\d{1,2}),\s*(\d{4})\b")


def _extract_apply_url(cell: str) -> str:
    """The Apply cell is a markdown shield. Get the OUTER URL (not the badge img)."""
    matches = _APPLY_LINK_RE.findall(cell)
    if not matches:
        matches = _BRACKET_LINK_RE.findall(cell)
    if not matches:
        return ""
    # The last match is the outer link (the actual job URL, not the shield img)
    return matches[-1].strip()


def _parse_date(cell: str) -> str | None:
    m = _DATE_RE.search(cell)
    if not m:
        return None
    try:
        return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%b %d %Y").date().isoformat()
    except ValueError:
        return None


def _split_row(line: str) -> list[str] | None:
    """Split a markdown table row into cell strings, or None if not a data row."""
    if not line.startswith("|"):
        return None
    # Strip leading/trailing pipes, split, and trim cells
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) < 5:
        return None
    # Skip header and separator rows
    if cells[0].lower() == "company" or set(cells[0].replace("-", "").replace(":", "")) == {""}:
        return None
    if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
        return None
    return cells


def _is_intern_role(role: str) -> bool:
    return bool(re.search(r"\b(intern|internship|co-?op|student|new grad)\b", role, re.I))


def scrape() -> list[RawPosting]:
    logger.info("github_md: fetching %s", README_URL)
    try:
        resp = httpx.get(README_URL, timeout=20, headers={"User-Agent": "internship-tool/1.0"})
        resp.raise_for_status()
    except Exception as exc:
        logger.warning("github_md: fetch failed: %s", exc)
        return []

    results: list[RawPosting] = []
    last_company = ""
    seen_urls: set[str] = set()

    for raw_line in resp.text.splitlines():
        cells = _split_row(raw_line)
        if not cells:
            continue
        company_cell, role_cell, location_cell, apply_cell, *date_rest = cells
        date_cell = date_rest[0] if date_rest else ""

        company = clean_text(company_cell)
        if company == "↳" and last_company:
            company = last_company
        elif company in {"", "↳"}:
            continue
        else:
            last_company = company

        role = clean_text(role_cell)
        if not _is_intern_role(role):
            continue

        url = _extract_apply_url(apply_cell)
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        results.append(RawPosting(
            company=company,
            role=role,
            url=url,
            source="github_md",
            location=clean_text(location_cell),
            date_posted=_parse_date(date_cell),
            priority_source=False,
        ))

    logger.info("github_md: parsed %d intern postings", len(results))
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    for p in scrape()[:10]:
        print(p.company, "|", p.role, "|", p.location, "|", p.url)
