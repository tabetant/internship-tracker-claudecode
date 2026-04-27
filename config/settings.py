import os
from dotenv import load_dotenv

load_dotenv(override=True)

# Anthropic — only needed by outreach/generator.py; agents use MCP instead
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()

# Supabase
SUPABASE_URL = os.environ["SUPABASE_URL"].strip()
SUPABASE_SERVICE_KEY = os.environ["SUPABASE_SERVICE_KEY"].strip()

# Gmail
GMAIL_CLIENT_ID = os.getenv("GMAIL_CLIENT_ID", "")
GMAIL_CLIENT_SECRET = os.getenv("GMAIL_CLIENT_SECRET", "")
GMAIL_REFRESH_TOKEN = os.getenv("GMAIL_REFRESH_TOKEN", "")
GMAIL_SENDER_ADDRESS = os.getenv("GMAIL_SENDER_ADDRESS", "")
GMAIL_DAILY_LIMIT = int(os.getenv("GMAIL_DAILY_LIMIT", "20"))

# LinkedIn
LINKEDIN_EMAIL = os.getenv("LINKEDIN_EMAIL", "")
LINKEDIN_PASSWORD = os.getenv("LINKEDIN_PASSWORD", "")

# Personalization
YOUR_NAME = os.getenv("YOUR_NAME", "Antoine Tabet")
YOUR_EMAIL = os.getenv("YOUR_EMAIL", "")
YOUR_SCHOOL = os.getenv("YOUR_SCHOOL", "University of Toronto")
YOUR_PROGRAM = os.getenv("YOUR_PROGRAM", "Engineering Science")
YOUR_GRAD_YEAR = os.getenv("YOUR_GRAD_YEAR", "2028")
YOUR_BIO = os.getenv("YOUR_BIO", "")

# Extra ATS targets — strip placeholders like "company1", "company2"
def _parse_urls(env_var: str) -> list[str]:
    return [
        u.strip() for u in os.getenv(env_var, "").split(",")
        if u.strip() and not u.strip().rstrip("/").endswith(("company1", "company2"))
    ]

EXTRA_WORKDAY_URLS = _parse_urls("EXTRA_WORKDAY_URLS")
EXTRA_GREENHOUSE_URLS = _parse_urls("EXTRA_GREENHOUSE_URLS")
EXTRA_LEVER_URLS = _parse_urls("EXTRA_LEVER_URLS")

# Resend email notifier (priority-source matches) — optional
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
NOTIFY_FROM_EMAIL = os.getenv("NOTIFY_FROM_EMAIL", "").strip()
NOTIFY_TO_EMAIL = os.getenv("NOTIFY_TO_EMAIL", "").strip() or YOUR_EMAIL

# Target roles / dates
TARGET_ROLES = ["software engineer", "software developer", "swe", "technical consultant",
                "technical consulting", "full stack", "backend", "frontend", "data engineer"]
TARGET_START_WINDOWS = ["summer 2027", "winter 2027", "fall 2026", "summer 2026", "2027", "2026"]
TARGET_LOCATIONS = ["toronto", "canada", "remote", "new york", "san francisco", "seattle", "waterloo"]
