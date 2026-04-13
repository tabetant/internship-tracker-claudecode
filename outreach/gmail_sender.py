"""
Gmail sender — sends cold emails via the Gmail API with daily rate limiting.

Setup (one-time):
    python -m outreach.gmail_sender --setup

This opens a browser OAuth2 flow. After authorizing, the refresh token is
printed — add it to your .env as GMAIL_REFRESH_TOKEN.

Usage:
    python -m outreach.gmail_sender            # send all pending outreach
    python -m outreach.gmail_sender --dry-run  # print without sending
    python -m outreach.gmail_sender --limit 5
"""
from __future__ import annotations

import argparse
import base64
import logging
import os
import re
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config.settings import (
    GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN,
    GMAIL_SENDER_ADDRESS, GMAIL_DAILY_LIMIT, YOUR_NAME,
)
from db.client import (
    get_all_applications, update_application,
    emails_sent_today, log_email_sent,
    get_client,
)

logger = logging.getLogger(__name__)

_SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

# Regex to extract recruiter email from posting description (best-effort)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}")


def _get_credentials() -> Credentials:
    creds = Credentials(
        token=None,
        refresh_token=GMAIL_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=GMAIL_CLIENT_ID,
        client_secret=GMAIL_CLIENT_SECRET,
        scopes=_SCOPES,
    )
    creds.refresh(Request())
    return creds


def _build_service():
    return build("gmail", "v1", credentials=_get_credentials(), cache_discovery=False)


def _make_message(to: str, subject: str, body: str) -> dict:
    msg = MIMEMultipart("alternative")
    msg["From"] = f"{YOUR_NAME} <{GMAIL_SENDER_ADDRESS}>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    return {"raw": raw}


def _send_email(service, to: str, subject: str, body: str) -> bool:
    try:
        service.users().messages().send(
            userId="me",
            body=_make_message(to, subject, body),
        ).execute()
        return True
    except HttpError as exc:
        logger.error("Gmail API error: %s", exc)
        return False


def setup_oauth() -> None:
    """One-time OAuth2 setup. Prints refresh token to add to .env."""
    client_config = {
        "installed": {
            "client_id": GMAIL_CLIENT_ID,
            "client_secret": GMAIL_CLIENT_SECRET,
            "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }
    flow = InstalledAppFlow.from_client_config(client_config, scopes=_SCOPES)
    creds = flow.run_local_server(port=0)
    print("\n" + "="*60)
    print("Add this to your .env file:")
    print(f"GMAIL_REFRESH_TOKEN={creds.refresh_token}")
    print("="*60)


def _get_pending_applications() -> list[dict]:
    """Applications with outreach messages but not yet sent."""
    apps = get_all_applications()
    return [
        a for a in apps
        if a.get("cold_email_body")
        and not a.get("outreach_sent")
        and a.get("stage") == "applied"
    ]


def _find_recipient_email(application: dict) -> str | None:
    """Try to find a recruiter email. Falls back to None (manual send required)."""
    posting = application.get("postings", {})
    description = posting.get("description", "") if posting else ""
    matches = _EMAIL_RE.findall(description)
    # Filter out no-reply / noreply addresses
    real = [m for m in matches if "noreply" not in m and "no-reply" not in m]
    return real[0] if real else None


def run(limit: int | None = None, dry_run: bool = False, recipient_override: str | None = None) -> dict:
    sent_today = emails_sent_today()
    remaining = GMAIL_DAILY_LIMIT - sent_today

    if remaining <= 0:
        logger.warning("Daily email limit reached (%d). Skipping.", GMAIL_DAILY_LIMIT)
        return {"sent": 0, "skipped": 0, "no_recipient": 0}

    pending = _get_pending_applications()
    if limit:
        pending = pending[:limit]
    pending = pending[:remaining]  # respect daily cap

    logger.info(
        "Gmail sender: %d pending, %d remaining today (limit %d)",
        len(pending), remaining, GMAIL_DAILY_LIMIT,
    )

    service = None if dry_run else _build_service()
    stats = {"sent": 0, "skipped": 0, "no_recipient": 0}

    for app in pending:
        posting = app.get("postings", {}) or {}
        label = f"{posting.get('company')} / {posting.get('role')}"
        subject = app.get("cold_email_subject", "Internship Inquiry")
        body = app.get("cold_email_body", "")

        to = recipient_override or _find_recipient_email(app)
        if not to:
            logger.info("No recipient found for %s — skipping (send manually)", label)
            stats["no_recipient"] += 1
            continue

        if dry_run:
            print(f"\n{'='*60}")
            print(f"TO:      {to}")
            print(f"SUBJECT: {subject}")
            print(f"\n{body}")
            stats["sent"] += 1
            continue

        success = _send_email(service, to, subject, body)
        if success:
            from datetime import date
            update_application(app["id"], {
                "outreach_sent": True,
                "outreach_date": date.today().isoformat(),
            })
            log_email_sent(to, subject)
            stats["sent"] += 1
            logger.info("Sent email to %s for %s", to, label)
        else:
            stats["skipped"] += 1

    logger.info("Gmail sender complete: %s", stats)
    return stats


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(description="Send outreach emails via Gmail")
    parser.add_argument("--setup", action="store_true", help="Run OAuth2 setup")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--to", help="Override recipient email (for testing)")
    args = parser.parse_args()

    if args.setup:
        setup_oauth()
    else:
        run(limit=args.limit, dry_run=args.dry_run, recipient_override=args.to)


if __name__ == "__main__":
    main()
