"""
AI filter — scores each raw posting using Claude and marks it eligible or not.

Criteria:
  - Role: SWE or technical consulting (not pure sales, marketing, HR, etc.)
  - Type: internship / co-op / new grad (not full-time senior)
  - Start window: summer 2027, winter 2027, or flexible/unspecified
  - Location: Toronto, Canada, US, or remote
  - Duration: preferably 12–16 months; 4-month terms acceptable

Usage:
    python -m filter.ai_filter              # filter all unscored postings
    python -m filter.ai_filter --limit 50
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import date
from typing import Any

import httpx
import certifi
import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import ANTHROPIC_API_KEY, YOUR_NAME, YOUR_SCHOOL, YOUR_PROGRAM
from db.client import get_unfiltered_postings, update_posting

logger = logging.getLogger(__name__)

_client = anthropic.Anthropic(
    api_key=ANTHROPIC_API_KEY,
    http_client=httpx.Client(verify=certifi.where()),
)

_SYSTEM = """\
You are a job-posting filter for a UofT engineering student seeking internships/co-ops.

Student profile:
- Name: {name}
- School: {school}, {program}
- Target: SWE or technical consulting internship/co-op
- Preferred start: Summer 2027 or Winter 2027 (12–16 months preferred)
- Citizenship: Canadian — Canadian roles are strongly preferred; US roles are acceptable
- Not interested in: pure finance, sales, marketing, HR, operations, non-technical roles

Location priority (high to low):
  1. Toronto / Ontario / Canada → top priority, +10 to score vs equivalent US role
  2. Remote (can work from Canada) → high priority
  3. Major US tech hubs (SF, NYC, Seattle, Boston, Austin) → acceptable
  4. Other US cities → marginal
  5. Outside North America → not eligible unless explicitly remote

Company prestige guide (affects score within the same role/location tier):
  - Tier 1 (add 8–10 pts): Google, Microsoft, Amazon, Meta, Apple, Nvidia, OpenAI, Anthropic,
    Stripe, Shopify, Databricks, Cohere, Waymo, DeepMind, Adobe, Salesforce
  - Tier 2 (add 4–7 pts): Airbnb, Figma, Notion, Ramp, Brex, Plaid, Wealthsimple, Rippling,
    Verkada, Anduril, Scale AI, Cohere, Benchling, Lattice, Gusto, Mercury, Linear, Retool
  - Tier 3 (add 0–3 pts): Other well-funded startups or established tech companies
  - Unknown/small companies: no prestige adjustment

Your job: given a job posting, output a JSON object (and nothing else) with:
{{
  "score": <integer 0-100>,
  "eligible": <true|false>,
  "reason": "<one sentence explaining the score, mentioning location and company tier if relevant>"
}}

Base scoring guide (before location/prestige adjustments):
- 85–100: Perfect match (SWE/technical consulting intern/co-op, Canada, top company)
- 65–84: Good match (right role type, strong company or good location)
- 40–64: Marginal (technical role but wrong level, weak location, or vague posting)
- 0–39: Not eligible (non-technical, senior-only, outside North America, no intern indication)

Set eligible=true if final score >= 65.
""".format(name=YOUR_NAME, school=YOUR_SCHOOL, program=YOUR_PROGRAM)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _score_posting(posting: dict) -> dict:
    """Call Claude to score a single posting. Returns {score, eligible, reason}."""
    content = f"""Company: {posting.get('company', 'Unknown')}
Role: {posting.get('role', 'Unknown')}
Location: {posting.get('location', 'Unknown')}
Source: {posting.get('source', '')}
URL: {posting.get('url', '')}

Job description (may be truncated):
{posting.get('description', 'No description available.')[:2000]}
"""
    message = _client.messages.create(
        model="claude-opus-4-6",
        max_tokens=256,
        system=_SYSTEM,
        messages=[{"role": "user", "content": content}],
    )
    raw = message.content[0].text.strip()

    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    result = json.loads(raw)
    return {
        "score": int(result.get("score", 0)),
        "eligible": bool(result.get("eligible", False)),
        "reason": str(result.get("reason", "")),
    }


def _recency_boost(date_found: str | None) -> int:
    """Return a score bonus based on how recently the posting was found."""
    if not date_found:
        return 0
    try:
        found = date.fromisoformat(date_found[:10])
        days_old = (date.today() - found).days
        if days_old <= 1:
            return 8
        if days_old <= 3:
            return 5
        if days_old <= 7:
            return 2
    except Exception:
        pass
    return 0


def run(limit: int = 100, dry_run: bool = False) -> dict:
    postings = get_unfiltered_postings(limit=limit)
    logger.info("AI filter: %d unscored postings to evaluate", len(postings))

    stats = {"processed": 0, "eligible": 0, "rejected": 0, "errors": 0}

    for posting in postings:
        pid = posting["id"]
        label = f"{posting.get('company')} / {posting.get('role')}"
        try:
            result = _score_posting(posting)
        except Exception as exc:
            logger.error("Filter failed for %s: %s", label, exc)
            stats["errors"] += 1
            continue

        boost = _recency_boost(posting.get("date_found"))
        final_score = min(100, result["score"] + boost)
        eligible = final_score >= 65

        updates = {
            "ai_score": final_score,
            "ai_reason": result["reason"] + (f" [+{boost} recency]" if boost else ""),
            "eligible": eligible,
            "status": "filtered",
        }

        if dry_run:
            boost_str = f" +{boost}↑" if boost else ""
            icon = "✓" if eligible else "✗"
            print(f"[{icon} {final_score:3d}{boost_str}] {label}")
            print(f"       {result['reason']}")
        else:
            update_posting(pid, updates)

        stats["processed"] += 1
        stats["eligible" if eligible else "rejected"] += 1

    logger.info(
        "AI filter complete: %d processed, %d eligible, %d rejected, %d errors",
        stats["processed"], stats["eligible"], stats["rejected"], stats["errors"],
    )
    return stats


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(description="AI filter for job postings")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run(limit=args.limit, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
