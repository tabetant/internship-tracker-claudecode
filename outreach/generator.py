"""
Outreach generator — uses Claude to produce a cold email and LinkedIn note
for each eligible posting, then stores them back in the DB.

Usage:
    python -m outreach.generator            # generate for all eligible postings
    python -m outreach.generator --limit 10
    python -m outreach.generator --dry-run  # print without saving
"""
from __future__ import annotations

import argparse
import json
import logging

import httpx
import certifi
import anthropic
from tenacity import retry, stop_after_attempt, wait_exponential

from config.settings import (
    ANTHROPIC_API_KEY, YOUR_NAME, YOUR_EMAIL, YOUR_SCHOOL,
    YOUR_PROGRAM, YOUR_GRAD_YEAR, YOUR_BIO,
)
from db.client import get_eligible_postings, create_application, update_application
from outreach.resume_loader import load_resume_for_posting

logger = logging.getLogger(__name__)

# NOTE: This module is the only remaining direct user of the Anthropic SDK.
# AI scoring/filtering has moved to the intelligence.md agent (uses MCP).
# Once an outreach agent is created, this file can be deleted entirely.
_client = None
if ANTHROPIC_API_KEY:
    _client = anthropic.Anthropic(
        api_key=ANTHROPIC_API_KEY,
        http_client=httpx.Client(verify=certifi.where()),
    )

_SYSTEM = """\
You are a career coach helping a university student write outreach messages for internship applications.

Student profile:
- Name: {name}
- Email: {email}
- School: {school}, {program}, graduating {grad_year}
- Bio: {bio}

Resume:
{resume}

Rules for all output:
- Be genuine and concise — no fluff, no generic phrases like "I am writing to express my interest"
- Reference something specific about the company/role
- Keep the cold email under 200 words
- Keep the LinkedIn note under 300 characters (hard limit)
- Do NOT include placeholders like [Your Name] — use the actual name
- Output only the JSON object, no markdown fences
"""

_USER_TEMPLATE = """\
Generate outreach messages for this job posting.

Company: {company}
Role: {role}
Location: {location}
URL: {url}
Description (may be truncated):
{description}

Output a JSON object with exactly these keys:
{{
  "email_subject": "<compelling subject line, under 60 chars>",
  "email_body": "<full cold email body, plain text, under 200 words>",
  "linkedin_note": "<connection request note, MUST be under 300 characters>"
}}
"""


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _generate(posting: dict, resume: str) -> dict:
    if _client is None:
        raise RuntimeError("ANTHROPIC_API_KEY not set — cannot generate outreach messages")
    system = _SYSTEM.format(
        name=YOUR_NAME,
        email=YOUR_EMAIL,
        school=YOUR_SCHOOL,
        program=YOUR_PROGRAM,
        grad_year=YOUR_GRAD_YEAR,
        bio=YOUR_BIO,
        resume=resume[:3000] if resume else "No resume provided.",
    )
    user = _USER_TEMPLATE.format(
        company=posting.get("company", ""),
        role=posting.get("role", ""),
        location=posting.get("location", ""),
        url=posting.get("url", ""),
        description=(posting.get("description") or "")[:1500],
    )

    message = _client.messages.create(
        model="claude-opus-4-6",
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    raw = message.content[0].text.strip()

    # Strip markdown fences
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    result = json.loads(raw)

    # Hard-enforce LinkedIn 300-char limit
    note = result.get("linkedin_note", "")
    if len(note) > 300:
        result["linkedin_note"] = note[:297] + "..."

    return result


def run(limit: int = 50, dry_run: bool = False) -> dict:
    postings = get_eligible_postings(limit=limit)

    # Only process postings that don't already have an application row
    to_process = [
        p for p in postings
        if not p.get("applications")  # joined field from get_eligible_postings
    ]

    logger.info("Outreach generator: %d postings to generate for", len(to_process))
    stats = {"generated": 0, "errors": 0}

    for posting in to_process:
        label = f"{posting['company']} / {posting['role']}"
        resume, resume_label = load_resume_for_posting(posting)
        try:
            messages = _generate(posting, resume)
        except Exception as exc:
            logger.error("Generation failed for %s: %s", label, exc)
            stats["errors"] += 1
            continue

        if dry_run:
            print(f"\n{'='*60}")
            print(f"Company: {posting['company']}")
            print(f"Role:    {posting['role']}")
            print(f"Resume:  {resume_label}")
            print(f"\nSubject: {messages['email_subject']}")
            print(f"\n{messages['email_body']}")
            print(f"\nLinkedIn note ({len(messages['linkedin_note'])} chars):")
            print(messages["linkedin_note"])
        else:
            # Create application row and store generated messages
            app = create_application(posting["id"])
            update_application(app["id"], {
                "cold_email_subject": messages["email_subject"],
                "cold_email_body": messages["email_body"],
                "linkedin_note": messages["linkedin_note"],
            })
            logger.info("Saved outreach for %s", label)

        stats["generated"] += 1

    logger.info(
        "Outreach generation complete: %d generated, %d errors",
        stats["generated"], stats["errors"],
    )
    return stats


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(description="Generate outreach messages")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run(limit=args.limit, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
