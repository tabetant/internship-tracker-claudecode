"""
Priority source registry.

Antoine has hand-picked a set of company portals + one community-curated
GitHub list as his most important sources. Postings from the priority set
get +20 to their AI score (capped at 100), are pinned to the top of the
dashboard, and trigger a Resend notification when first scored eligible.

The github awesome-list source is intentionally NOT priority — it's a
high-volume aggregator and would drown out the curated priority list.
"""
from __future__ import annotations


# Priority slugs on Greenhouse (matched against scraper.greenhouse slug list)
PRIORITY_GREENHOUSE_SLUGS: set[str] = {"openai", "anthropic"}

# Priority Workday tenants (matched against the URL hostname's first segment)
PRIORITY_WORKDAY_TENANTS: set[str] = {"microsoft"}

# Custom-source modules that are entirely priority (every posting they emit
# is from a priority portal).
PRIORITY_CUSTOM_SOURCES: set[str] = {
    "apple",        # jobs.apple.com
    "microsoft_careers",  # apply.careers.microsoft.com (Phenom, separate from Workday Global)
    "google",       # careers.google.com
    "meta",         # metacareers.com
    "pwc",          # jobs-ca.pwc.com
    "deloitte",     # careers.deloitte.ca
    "ey",           # eyglobal.yello.co
}

# Non-priority custom sources
NON_PRIORITY_CUSTOM_SOURCES: set[str] = {
    "github_md",  # negarprh/Canadian-Tech-Internships-2026 awesome-list
}


def is_priority_greenhouse(slug: str) -> bool:
    return slug.lower() in PRIORITY_GREENHOUSE_SLUGS


def is_priority_workday(url: str) -> bool:
    """Match the tenant subdomain in https://{tenant}.wd*.myworkdayjobs.com/..."""
    try:
        host = url.split("//", 1)[1].split("/", 1)[0]
        tenant = host.split(".", 1)[0]
        return tenant.lower() in PRIORITY_WORKDAY_TENANTS
    except Exception:
        return False


def is_priority_custom(source: str) -> bool:
    return source in PRIORITY_CUSTOM_SOURCES
