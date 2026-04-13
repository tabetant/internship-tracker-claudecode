"""
Supabase client singleton + typed helpers for every table operation.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timezone

from supabase import create_client, Client

from config.settings import SUPABASE_URL, SUPABASE_SERVICE_KEY

_client: Client | None = None


def get_client() -> Client:
    global _client
    if _client is None:
        _client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
    return _client


# ──────────────────────────────────────────────────────────────
# Normalization helpers
# ──────────────────────────────────────────────────────────────

# Legal suffixes to strip from company names before dedup comparison
_COMPANY_SUFFIXES = re.compile(
    r",?\s*(inc\.?|corp\.?|corporation|llc\.?|ltd\.?|limited|co\.?|plc\.?|gmbh|s\.a\.?|pty\.?)$",
    re.IGNORECASE,
)
# Collapse whitespace and trim
_WS = re.compile(r"\s+")


def normalize_company(name: str) -> str:
    """Strip legal suffixes and normalize whitespace for dedup comparison."""
    name = _COMPANY_SUFFIXES.sub("", name.strip())
    return _WS.sub(" ", name).strip()


_TRACKING_PARAMS = re.compile(
    r"[&?](utm_\w+|ref|source|gh_src|via|from|medium|campaign)=[^&]*",
    re.IGNORECASE,
)

def normalize_url(url: str) -> str:
    """Strip only tracking params; keep ATS job-ID params (gh_jid, jid, etc.)."""
    url = _TRACKING_PARAMS.sub("", url)
    url = url.rstrip("?&").rstrip("/").lower()
    return url


def _dedup_key(company: str, role: str) -> str:
    """Replicate Postgres generated column logic in Python."""
    c = re.sub(r"[^a-zA-Z0-9]", "", normalize_company(company)).lower()
    r = re.sub(r"[^a-zA-Z0-9]", "", role).lower()
    return f"{c}||{r}"


# ──────────────────────────────────────────────────────────────
# Postings
# ──────────────────────────────────────────────────────────────

def upsert_posting(posting: dict) -> dict | None:
    """
    Insert a posting, skipping silently on duplicates.

    Dedup is three-layered:
      1. Python: normalize company name (strip Inc/Corp/LLC) before insert
      2. DB unique index on dedup_key (company_slug || role_slug)
      3. DB partial unique index on normalized URL (migration 002)

    Returns the inserted row, or None if it was a duplicate.
    """
    client = get_client()

    # Normalize company name in-place so the DB dedup_key is consistent
    if "company" in posting:
        posting["company"] = normalize_company(posting["company"])

    # Drop the generated column — Postgres computes it
    posting.pop("dedup_key", None)

    # Layer 3: check URL uniqueness in Python before hitting the DB,
    # to avoid relying solely on the DB index (which may not exist yet
    # if migration 002 hasn't been run).
    url = posting.get("url", "")
    if url:
        norm_url = normalize_url(url)
        # Exact match on the normalized URL
        existing = (
            client.table("postings")
            .select("id")
            .eq("url", norm_url)
            .limit(1)
            .execute()
        )
        if existing.data:
            return None  # duplicate by URL
        # Also store the normalized URL so future checks match
        posting["url"] = norm_url

    result = (
        client.table("postings")
        .upsert(posting, on_conflict="dedup_key", ignore_duplicates=True)
        .execute()
    )
    return result.data[0] if result.data else None


def get_unfiltered_postings(limit: int = 200) -> list[dict]:
    client = get_client()
    result = (
        client.table("postings")
        .select("*")
        .eq("status", "new")
        .is_("ai_score", "null")
        .limit(limit)
        .execute()
    )
    return result.data or []


def update_posting(posting_id: str, updates: dict) -> None:
    client = get_client()
    client.table("postings").update(updates).eq("id", posting_id).execute()


def get_eligible_postings(limit: int = 100) -> list[dict]:
    client = get_client()
    result = (
        client.table("postings")
        .select("*, applications(id)")
        .eq("eligible", True)
        .eq("status", "filtered")
        .limit(limit)
        .execute()
    )
    return result.data or []


# ──────────────────────────────────────────────────────────────
# Applications
# ──────────────────────────────────────────────────────────────

def create_application(posting_id: str) -> dict:
    client = get_client()
    result = (
        client.table("applications")
        .insert({"posting_id": posting_id})
        .execute()
    )
    return result.data[0]


def update_application(app_id: str, updates: dict) -> None:
    client = get_client()
    client.table("applications").update(updates).eq("id", app_id).execute()


def get_all_applications() -> list[dict]:
    client = get_client()
    result = (
        client.table("applications")
        .select("*, postings(company, role, url, location)")
        .order("created_at", desc=True)
        .execute()
    )
    return result.data or []


def get_stale_applications(days: int = 7) -> list[dict]:
    """Applications sent more than `days` ago with no response."""
    from datetime import timedelta
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()
    client = get_client()
    result = (
        client.table("applications")
        .select("*, postings(company, role, url)")
        .eq("outreach_sent", True)
        .is_("response", "null")
        .lt("outreach_date", cutoff)
        .execute()
    )
    return result.data or []


# ──────────────────────────────────────────────────────────────
# Gmail rate-limit log
# ──────────────────────────────────────────────────────────────

def emails_sent_today() -> int:
    today = date.today().isoformat()
    client = get_client()
    result = (
        client.table("gmail_sent_log")
        .select("id", count="exact")
        .gte("sent_at", today)
        .execute()
    )
    return result.count or 0


def log_email_sent(recipient: str, subject: str) -> None:
    client = get_client()
    client.table("gmail_sent_log").insert({"recipient": recipient, "subject": subject}).execute()
