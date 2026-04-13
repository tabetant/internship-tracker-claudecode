# Internship Discovery & Outreach Tool

Automated pipeline: scrape → AI filter → personalized outreach → application tracking.

**Target**: SWE / technical consulting co-ops starting Summer or Winter 2027, Toronto + remote + US.

---

## Architecture

```
scraper/     Playwright + BS4 scrapers (LinkedIn, Indeed, Greenhouse, Lever, Workday, YC, CLNx)
filter/      Claude-powered eligibility scoring
db/          Supabase (Postgres) client + schema migration
outreach/    Claude message generation + Gmail API sender + form auto-filler
tracker/     Rich CLI to view/update application status
.github/     Daily scrape+filter+generate cron + weekly report cron
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. Configure environment

```bash
cp .env.example .env
# Fill in all values — see sections below
```

### 3. Set up Supabase

See [`db/README.md`](db/README.md). Run `db/migrations/001_initial_schema.sql` in the SQL editor.

### 4. Add your resume

Place `resume.pdf` or `resume.txt` in the project root. Claude uses it to personalize outreach.

### 5. Gmail OAuth2 (one-time)

```bash
python -m outreach.gmail_sender --setup
# Authorizes in browser → prints GMAIL_REFRESH_TOKEN → add to .env
```

### 6. CLNx login (one-time, optional)

```bash
python -m scraper.clnx --login
# Opens browser → log in manually → session saved to .clnx_session.json
```

### 7. GitHub Actions secrets

Add every key from `.env.example` as a **repository secret** in GitHub → Settings → Secrets.

---

## Running manually

```bash
# 1. Scrape all sources
python -m scraper.runner

# Scrape specific sources only
python -m scraper.runner --source greenhouse,lever,yc

# Dry run (no DB writes)
python -m scraper.runner --dry-run

# 2. AI filter
python -m filter.ai_filter --limit 200

# 3. Generate outreach messages
python -m outreach.generator --limit 50

# 4. Send emails (up to daily limit)
python -m outreach.gmail_sender

# 4b. Auto-fill a specific application form
python -m outreach.form_filler --url https://boards.greenhouse.io/company/jobs/123
```

---

## Tracker CLI

```bash
# Show all applications
python -m tracker.cli list

# Filter by stage
python -m tracker.cli list --status phone_screen

# Show eligible postings not yet applied to
python -m tracker.cli list --eligible

# Update application stage (use short 8-char ID prefix)
python -m tracker.cli update abc12345 phone_screen
python -m tracker.cli update abc12345 rejected --response "automated rejection"

# Applications needing follow-up (>7 days, no response)
python -m tracker.cli followup

# Pipeline summary stats
python -m tracker.cli stats
```

**Valid stages**: `applied` → `phone_screen` → `technical` → `final` → `offer` / `rejected` / `withdrawn`

---

## Automated schedule (GitHub Actions)

| Workflow | Schedule | What it does |
|---|---|---|
| `daily-discovery.yml` | Daily 7 AM EST | scrape → filter → generate outreach |
| `weekly-report.yml` | Monday 8 AM EST | stats + follow-up reminders in GH summary |

Trigger manually from **Actions → workflow → Run workflow**.

---

## What I need from you

Before the tool is fully functional, provide:

1. **`resume.pdf` or `resume.txt`** — drop in project root
2. **Supabase project URL + service key** → `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`
3. **Anthropic API key** → `ANTHROPIC_API_KEY` *(optional — only needed for outreach generation; scoring now uses agents)*
4. **Gmail OAuth2 credentials** (Client ID + Secret from Google Cloud Console) → run `--setup`
5. **Your name, email, school, bio** → `YOUR_*` vars in `.env`
6. **Extra company targets** (Workday/Greenhouse/Lever URLs) → `EXTRA_*_URLS` in `.env`

---

## Notes

- LinkedIn scraping uses public job search pages (no login). If LinkedIn blocks the IP, reduce frequency or add a proxy.
- CLNx requires a one-time manual login; the session cookie lasts ~8 hours. Re-run `--login` when it expires.
- Gmail sending is capped at `GMAIL_DAILY_LIMIT` (default 20) emails/day tracked in Supabase.
- The form filler opens a **visible browser** and pauses before submitting — you review before anything is sent.
