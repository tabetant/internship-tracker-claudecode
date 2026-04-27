"""
Scraper runner — CLI entry point for invoking individual scrapers.

NOTE: Pipeline orchestration has moved to the coordinator agent
(.claude/agents/coordinator.md). This file is kept because agents
shell out to it as a fallback (e.g. for Workday Playwright scraping):
    python -m scraper.runner --source workday --dry-run

Usage:
    python -m scraper.runner            # run all scrapers
    python -m scraper.runner --source linkedin,greenhouse
    python -m scraper.runner --dry-run  # print without saving
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Callable

from scraper.base import RawPosting
from db.client import upsert_posting

logger = logging.getLogger(__name__)

SOURCES: dict[str, Callable[[], list[RawPosting]]] = {}


def _register():
    """Import scrapers lazily so missing deps don't crash unrelated sources."""
    global SOURCES
    from scraper import (
        linkedin, indeed, greenhouse, lever, workday, yc, clnx,
        github_md, apple, google, microsoft_careers, meta, pwc, deloitte, ey,
    )
    SOURCES = {
        # Existing aggregators
        "linkedin":          linkedin.scrape,
        "indeed":            indeed.scrape,
        "greenhouse":        greenhouse.scrape,
        "lever":              lever.scrape,
        "workday":            workday.scrape,
        "yc":                  yc.scrape,
        "clnx":                clnx.scrape,
        # Curated GitHub awesome-list (non-priority)
        "github_md":           github_md.scrape,
        # Priority bespoke portals
        "apple":               apple.scrape,
        "google":              google.scrape,
        "microsoft_careers":   microsoft_careers.scrape,
        "meta":                meta.scrape,
        "pwc":                 pwc.scrape,
        "deloitte":            deloitte.scrape,
        "ey":                  ey.scrape,
    }


def run(sources: list[str] | None = None, dry_run: bool = False) -> dict[str, int]:
    _register()
    active = sources or list(SOURCES.keys())
    stats: dict[str, int] = {}

    for name in active:
        if name not in SOURCES:
            logger.warning("Unknown source: %s", name)
            continue

        logger.info("=== Running scraper: %s ===", name)
        try:
            postings = SOURCES[name]()
        except Exception as exc:
            logger.error("Scraper '%s' failed: %s", name, exc, exc_info=True)
            stats[name] = 0
            continue

        saved = 0
        for p in postings:
            if dry_run:
                print(json.dumps(p.to_dict()))
                saved += 1
            else:
                try:
                    result = upsert_posting(p.to_dict())
                    if result:  # None means it was a duplicate
                        saved += 1
                except Exception as exc:
                    logger.error("DB upsert failed for %s/%s: %s", p.company, p.role, exc)

        stats[name] = saved
        logger.info("Scraper '%s': %d new postings saved", name, saved)

    total = sum(stats.values())
    logger.info("=== Scraper run complete. Total new: %d ===", total)
    logger.info("Per-source: %s", stats)
    return stats


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(description="Run internship scrapers")
    parser.add_argument(
        "--source",
        help="Comma-separated list of sources to run (default: all)",
        default=None,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print postings without saving to DB",
    )
    args = parser.parse_args()

    sources = [s.strip() for s in args.source.split(",")] if args.source else None
    run(sources=sources, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
