"""
Resend-powered email notifier for priority-source matches.

Run after the intelligence agent has scored postings:
    python -m notify.resend            # send digest for new priority matches
    python -m notify.resend --dry-run  # print what would be sent

A "priority match" is a posting where:
    priority_source = true
    AND eligible    = true
    AND status      = 'filtered'
    AND no row in priority_notifications for (posting.id, channel='resend')

After sending, we insert a priority_notifications row so we don't re-spam.

Env vars required:
    RESEND_API_KEY     — https://resend.com/api-keys
    NOTIFY_FROM_EMAIL  — verified sender (e.g. notifications@yourdomain.com)
    NOTIFY_TO_EMAIL    — where to send (defaults to YOUR_EMAIL from settings)
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from typing import Any

import httpx

from db.client import get_client
from config.settings import YOUR_EMAIL

logger = logging.getLogger(__name__)

RESEND_API = "https://api.resend.com/emails"


def _build_html(matches: list[dict]) -> str:
    rows_html = []
    for m in matches:
        score = m.get("ai_score") or 0
        reason = (m.get("ai_reason") or "").replace("<", "&lt;").replace(">", "&gt;")
        rows_html.append(
            f"""
            <tr>
              <td style="padding:8px 12px;border-bottom:1px solid #eee;">
                <strong>{m['company']}</strong><br>
                <span style="color:#555;">{m['role']}</span><br>
                <span style="color:#888;font-size:12px;">{m.get('location') or '—'}</span>
              </td>
              <td style="padding:8px 12px;border-bottom:1px solid #eee;text-align:right;font-variant-numeric:tabular-nums;">
                <span style="display:inline-block;padding:2px 8px;border-radius:6px;background:#fff7d6;color:#8a6d00;font-weight:600;">
                  {score}
                </span>
              </td>
              <td style="padding:8px 12px;border-bottom:1px solid #eee;color:#555;font-size:13px;">
                {reason}
              </td>
              <td style="padding:8px 12px;border-bottom:1px solid #eee;">
                <a href="{m['url']}" style="color:#2563eb;text-decoration:none;">Open ↗</a>
              </td>
            </tr>
            """
        )
    body = "".join(rows_html)
    return f"""\
<!doctype html>
<html><body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#111;background:#fafafa;padding:24px;">
  <div style="max-width:720px;margin:0 auto;background:#fff;border-radius:12px;border:1px solid #eee;overflow:hidden;">
    <div style="padding:20px 24px;border-bottom:1px solid #eee;">
      <h2 style="margin:0;font-size:18px;">⭐ {len(matches)} new priority internship match{'es' if len(matches) != 1 else ''}</h2>
      <p style="margin:4px 0 0;color:#666;font-size:13px;">
        From your hand-picked priority sources (Apple, Microsoft, Google, Meta, OpenAI, Anthropic, PwC, Deloitte, EY).
      </p>
    </div>
    <table style="width:100%;border-collapse:collapse;">{body}</table>
    <div style="padding:14px 24px;color:#888;font-size:12px;">
      Open the dashboard: <a href="http://localhost:3117/dashboard" style="color:#2563eb;">localhost:3117/dashboard</a>
    </div>
  </div>
</body></html>"""


def _build_text(matches: list[dict]) -> str:
    lines = [f"{len(matches)} new priority internship match(es):", ""]
    for m in matches:
        lines.append(f"  • {m['company']} — {m['role']}")
        lines.append(f"    Score: {m.get('ai_score')}  |  {m.get('location') or '—'}")
        lines.append(f"    {m.get('ai_reason') or ''}")
        lines.append(f"    {m['url']}")
        lines.append("")
    lines.append("Open the dashboard: http://localhost:3117/dashboard")
    return "\n".join(lines)


def _fetch_unsent_priority_matches() -> list[dict]:
    """Find priority postings that are eligible but haven't been notified yet."""
    db = get_client()
    # Pull all eligible priority postings, then exclude ones already in priority_notifications.
    eligible = (
        db.table("postings")
        .select("id, company, role, url, location, ai_score, ai_reason")
        .eq("priority_source", True)
        .eq("eligible", True)
        .eq("status", "filtered")
        .execute()
    )
    rows = eligible.data or []
    if not rows:
        return []

    sent = (
        db.table("priority_notifications")
        .select("posting_id")
        .eq("channel", "resend")
        .in_("posting_id", [r["id"] for r in rows])
        .execute()
    )
    sent_ids = {r["posting_id"] for r in (sent.data or [])}
    return [r for r in rows if r["id"] not in sent_ids]


def _record_sent(posting_ids: list[str]) -> None:
    if not posting_ids:
        return
    db = get_client()
    db.table("priority_notifications").upsert(
        [{"posting_id": pid, "channel": "resend"} for pid in posting_ids],
        on_conflict="posting_id,channel",
    ).execute()


def send_digest(dry_run: bool = False) -> int:
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    from_email = os.getenv("NOTIFY_FROM_EMAIL", "").strip()
    to_email = (os.getenv("NOTIFY_TO_EMAIL", "").strip() or YOUR_EMAIL).strip()

    matches = _fetch_unsent_priority_matches()
    logger.info("notify.resend: %d unsent priority matches", len(matches))
    if not matches:
        return 0

    if dry_run:
        print(_build_text(matches))
        return len(matches)

    if not api_key or not from_email or not to_email:
        logger.error(
            "notify.resend: missing config (RESEND_API_KEY=%s, NOTIFY_FROM_EMAIL=%s, NOTIFY_TO_EMAIL=%s)",
            bool(api_key), bool(from_email), bool(to_email),
        )
        return 0

    payload: dict[str, Any] = {
        "from": from_email,
        "to": [to_email],
        "subject": f"⭐ {len(matches)} new priority internship match{'es' if len(matches) != 1 else ''}",
        "html": _build_html(matches),
        "text": _build_text(matches),
    }
    resp = httpx.post(
        RESEND_API,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json=payload,
        timeout=20,
    )
    if resp.status_code >= 300:
        logger.error("notify.resend: send failed (%d): %s", resp.status_code, resp.text[:300])
        return 0

    _record_sent([m["id"] for m in matches])
    logger.info("notify.resend: sent digest to %s with %d matches", to_email, len(matches))
    return len(matches)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Email a digest of unsent priority-source matches via Resend")
    parser.add_argument("--dry-run", action="store_true", help="Print payload without sending")
    args = parser.parse_args()
    sent_count = send_digest(dry_run=args.dry_run)
    return 0 if sent_count >= 0 else 1


if __name__ == "__main__":
    sys.exit(main())
