"""
Playwright-based application form auto-filler.

Given an application URL, this script:
  1. Opens the page in a visible browser (so you can watch/intervene)
  2. Fills standard fields: name, email, phone, school, graduation year, LinkedIn
  3. Uploads your resume.pdf if a file input is found
  4. Pauses for manual review before submitting

Usage:
    python -m outreach.form_filler --url https://boards.greenhouse.io/company/jobs/123
    python -m outreach.form_filler --app-id <application_uuid>
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from playwright.sync_api import sync_playwright, Page

from config.settings import (
    YOUR_NAME, YOUR_EMAIL, YOUR_SCHOOL, YOUR_PROGRAM, YOUR_GRAD_YEAR,
)
from db.client import get_all_applications, update_application

logger = logging.getLogger(__name__)

_RESUME_PATH = Path(__file__).parent.parent / "resume.pdf"
if not _RESUME_PATH.exists():
    _RESUME_PATH = Path(__file__).parent.parent / "resume.txt"

# Common field selectors across ATS platforms
_FIELD_MAP = {
    # First / full name
    "first_name": [
        "input[name='first_name']", "input[id*='first']", "input[placeholder*='First']",
    ],
    "last_name": [
        "input[name='last_name']", "input[id*='last']", "input[placeholder*='Last']",
    ],
    "full_name": [
        "input[name='name']", "input[id*='name']:not([id*='first']):not([id*='last'])",
        "input[placeholder*='Full name']", "input[placeholder*='Your name']",
    ],
    "email": [
        "input[type='email']", "input[name='email']", "input[id*='email']",
        "input[placeholder*='Email']",
    ],
    "phone": [
        "input[type='tel']", "input[name='phone']", "input[id*='phone']",
        "input[placeholder*='Phone']",
    ],
    "school": [
        "input[name='school']", "input[id*='school']", "input[id*='university']",
        "input[placeholder*='School']", "input[placeholder*='University']",
    ],
    "linkedin": [
        "input[name='linkedin']", "input[id*='linkedin']",
        "input[placeholder*='LinkedIn']",
    ],
    "grad_year": [
        "input[name='graduation_year']", "input[id*='grad']",
        "input[placeholder*='Graduation']",
    ],
}

NAME_PARTS = YOUR_NAME.split(" ", 1)
_FIRST = NAME_PARTS[0]
_LAST = NAME_PARTS[1] if len(NAME_PARTS) > 1 else ""

_VALUES = {
    "first_name": _FIRST,
    "last_name": _LAST,
    "full_name": YOUR_NAME,
    "email": YOUR_EMAIL,
    "phone": "",  # Add your phone in .env if desired
    "school": YOUR_SCHOOL,
    "linkedin": "",  # Add your LinkedIn URL in .env if desired
    "grad_year": YOUR_GRAD_YEAR,
}


def _try_fill(page: Page, field: str, value: str) -> bool:
    """Try each selector for a field until one works. Returns True if filled."""
    if not value:
        return False
    for selector in _FIELD_MAP.get(field, []):
        try:
            el = page.query_selector(selector)
            if el and el.is_visible():
                el.fill(value)
                logger.debug("Filled %s via '%s'", field, selector)
                return True
        except Exception:
            continue
    return False


def _upload_resume(page: Page) -> bool:
    """Find a file input and upload the resume."""
    if not _RESUME_PATH.exists():
        logger.warning("No resume file found at %s", _RESUME_PATH)
        return False

    file_inputs = page.query_selector_all("input[type='file']")
    for inp in file_inputs:
        try:
            inp.set_input_files(str(_RESUME_PATH))
            logger.info("Resume uploaded via file input")
            return True
        except Exception:
            continue
    return False


def fill_form(url: str, app_id: str | None = None, auto_submit: bool = False) -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)  # visible for review
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()
        page.goto(url, wait_until="networkidle", timeout=45_000)

        filled = {}
        for field in _FIELD_MAP:
            value = _VALUES.get(field, "")
            if _try_fill(page, field, value):
                filled[field] = value

        resume_uploaded = _upload_resume(page)

        print(f"\nFilled fields: {list(filled.keys())}")
        print(f"Resume uploaded: {resume_uploaded}")
        print("\nPlease review the form in the browser.")

        if auto_submit:
            submit = page.query_selector(
                "button[type='submit'], input[type='submit'], button:has-text('Submit'), button:has-text('Apply')"
            )
            if submit:
                submit.click()
                page.wait_for_load_state("networkidle")
                logger.info("Form submitted.")
                if app_id:
                    from datetime import date
                    update_application(app_id, {
                        "date_applied": date.today().isoformat(),
                        "stage": "applied",
                    })
            else:
                logger.warning("No submit button found — please submit manually.")
        else:
            input("\nPress Enter when done reviewing (browser will close)...")

        browser.close()


def main():
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Auto-fill application forms")
    parser.add_argument("--url", help="Direct URL to the application form")
    parser.add_argument("--app-id", help="Application UUID from the DB")
    parser.add_argument(
        "--auto-submit",
        action="store_true",
        help="Automatically click Submit (use with caution!)",
    )
    args = parser.parse_args()

    url = args.url
    app_id = args.app_id

    if not url and app_id:
        apps = get_all_applications()
        match = next((a for a in apps if a["id"] == app_id), None)
        if match and match.get("postings"):
            url = match["postings"].get("url", "")

    if not url:
        parser.error("Provide --url or a valid --app-id")

    fill_form(url, app_id=app_id, auto_submit=args.auto_submit)


if __name__ == "__main__":
    main()
