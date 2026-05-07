# Internship Tracker

> **Status:** Frozen (May 7, 2026). Active development moved to [`internship-tracker`](https://github.com/tabetant/internship-tracker). See [`FROZEN.md`](./FROZEN.md).

[![Claude Code](https://img.shields.io/badge/Claude%20Code-Sonnet-D97706?style=flat-square&logo=anthropic&logoColor=white)](https://docs.claude.com/en/docs/claude-code)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org)
[![Playwright](https://img.shields.io/badge/Playwright-headless-2EAD33?style=flat-square&logo=playwright&logoColor=white)](https://playwright.dev)
[![Supabase](https://img.shields.io/badge/Supabase-Postgres-3ECF8E?style=flat-square&logo=supabase&logoColor=white)](https://supabase.com)
[![Next.js 14](https://img.shields.io/badge/Next.js-14-000000?style=flat-square&logo=nextdotjs&logoColor=white)](https://nextjs.org)
![Status](https://img.shields.io/badge/status-frozen%20v1-lightgrey?style=flat-square)
![Last commit](https://img.shields.io/github/last-commit/tabetant/internship-tracker-claudecode?style=flat-square)

A daily-running multi-agent system that scrapes 18+ portals, scores every posting against my profile, drafts outreach in my voice, and emails me a digest of priority matches. Built on [Claude Code](https://docs.claude.com/en/docs/claude-code) subagents with MCP servers for tool access, scheduled via macOS `launchd`.

**Last working state:** 239 applications discovered, scored, and drafted end-to-end.

![Review dashboard showing 239 scored applications](docs/dashboard.png)

## Why this exists

LinkedIn and Indeed block scrapers. UofT's CLNx is behind SSO. The remaining surface area (YC Work at a Startup, Greenhouse and Lever boards, Workday tenants, Apple/Google/Meta/Microsoft early-career portals, the big 4 consulting firms, plus a community-maintained GitHub list of Canadian tech internships) is fragmented across 18+ sources, each with its own quirks.

Manually checking these every morning is the kind of work that should be a script. But the scoring step (is this role a fit, is this company worth applying to, is this urgent) genuinely requires reasoning. So this isn't a scraper, it's a pipeline: deterministic Python for the scraping and database work, Claude as a tool for the parts that need judgment.

## Architecture

```mermaid
flowchart TB
    cron["launchd<br/>(daily 8am ET)"] --> coord[coordinator]

    coord -->|parallel dispatch| sYC[scraper-yc]
    coord -->|parallel dispatch| sATS[scraper-ats]
    coord -->|parallel dispatch| sPRI[scraper-priority]

    sYC --> dbw[db-writer]
    sATS --> dbw
    sPRI --> dbw

    dbw -->|upsert postings| pg[(Supabase<br/>postings)]

    coord --> intel[intelligence]
    intel -->|score & filter| dbw
    intel -.->|priority match| resend[Resend<br/>digest email]

    coord -.manual trigger.-> outr[outreach]
    outr -->|draft cold email + LinkedIn| pg2[(Supabase<br/>applications)]

    pg2 --> ui[Next.js<br/>review dashboard]
    pg --> ui

    style coord fill:#1e40af,color:#fff
    style intel fill:#7c3aed,color:#fff
    style outr fill:#7c3aed,color:#fff
    style dbw fill:#059669,color:#fff
    style cron fill:#dc2626,color:#fff
```

Seven Claude Code subagents, each with a single responsibility, defined as Markdown files in `.claude/agents/`. The coordinator is the only agent that orchestrates others; every other agent does one job.

## Agents

| Agent | Responsibility |
|---|---|
| **coordinator** | Dispatches scrapers in parallel, hands raw postings to db-writer, invokes intelligence to score new rows, generates the daily report. |
| **scraper-yc** | Scrapes Y Combinator's Work at a Startup. Filters server-side by role, client-side by intern-keyword regex. |
| **scraper-ats** | Hits Greenhouse and Lever public JSON APIs (35+ companies), shells out to Playwright for 11 Workday tenants. |
| **scraper-priority** | The 7 hand-picked priority portals (Apple, Microsoft Phenom, Google, Meta, PwC, Deloitte, EY) plus the `negarprh/Canadian-Tech-Internships-2026` community list. Tags everything with `priority_source: true` for the +20 score boost. |
| **intelligence** | Scores every new posting 0 to 100 against my profile. Tier-based base score (S/A/B/C), modifiers for location, role fit, recency, co-op programs, and priority sources. Hard filters for timing, duration, and education level. |
| **db-writer** | Single gateway for all Supabase writes. Validates and normalizes every row (strips legal suffixes, UTM params, HTML), inserts one row at a time so a single bad row never aborts a batch. Idempotent via `ON CONFLICT (dedup_key) DO NOTHING`. |
| **outreach** | On-demand only. Drafts a cold email and LinkedIn note for every eligible posting, written in my voice with rules around tone and banned phrases. Never sends; writes drafts to the applications table for manual review. |

Full agent specifications live in [`.claude/agents/`](./.claude/agents/).

## Stack

- **Orchestration:** Claude Code (Sonnet) with subagent dispatch
- **Tool access:** MCP, with Supabase MCP server for DB ops and Filesystem MCP for local files
- **Scrapers:** Python 3.11, Playwright (headless Chromium), `httpx` for JSON APIs
- **Database:** Supabase (Postgres) with row-level dedup via generated columns
- **Notifications:** Resend (priority-match digest email)
- **Frontend:** Next.js 14 review dashboard, localhost-only
- **Scheduling:** macOS `launchd` plist, daily 8am ET

## Daily run

1. **08:00 ET.** `launchd` fires `claude --agent .claude/agents/coordinator.md --dangerously-skip-permissions`
2. **08:00 to 08:03.** coordinator dispatches the three scraper agents in parallel
3. **08:03 to 08:08.** scrapers return raw postings; db-writer upserts with idempotent dedup
4. **08:08 to 08:12.** intelligence scores all `status='new'` rows, writes back via db-writer
5. **08:12.** Resend digest fires if any priority-source postings hit `eligible=true`
6. **08:13.** coordinator emits a summary report (sources, counts, top postings, action items)

Outreach drafting is **not** part of the daily run. I trigger it manually when I want to batch-draft for new eligible postings.

## Design decisions worth calling out

**Single-writer pattern.** Only `db-writer` writes to Supabase. Every other agent returns data, never inserts. This means schema validation and dedup rules live in exactly one place, and one agent failing mid-run can't leave the DB in an inconsistent state.

**Priority-source flag, not a separate table.** Priority portals (Apple, Google, etc.) get a boolean column on the same `postings` table, which lets the intelligence agent apply a +20 score boost uniformly and lets the dashboard pin them with one query. Splitting them into a second table would have made joins ugly for marginal gain.

**Hard filters before scoring.** Timing (Summer 2027), duration (4 to 16 months), and education (no Master's-only roles) are pass/fail gates evaluated before the LLM sees the posting. Saves tokens, prevents the model from rationalizing an ineligible posting into eligibility.

**Idempotency everywhere.** Re-running the daily pipeline mid-day produces zero duplicates. The Resend notifier writes to a `priority_notifications` table to avoid double-emails on the same posting.

**LinkedIn and Indeed are excluded by design.** Both bot-block aggressively. The coordinator instead reminds me to check UofT's CLNx (SSO-protected) manually in the daily report.

## Repo layout

```
.claude/agents/         # 7 agent definitions (the system itself)
scraper/                # Python scraping modules called by ATS and priority agents
notify/                 # Resend digest notifier
frontend/               # Next.js review dashboard (localhost only)
supabase/migrations/    # Schema, generated columns, indexes
.github/workflows/      # GitHub Actions (deprecated, replaced by launchd)
```

## What I'd do differently in v2

This is the rationale for the [production rewrite](https://github.com/tabetant/internship-tracker):

- **Replace Claude Code as the runtime.** Calling `claude` from cron works but couples the system to a CLI tool meant for interactive use. The production version uses the Anthropic SDK directly so the orchestrator can be containerized, deployed, and observed properly.
- **Move off my laptop.** `launchd` is fine for a personal tool but the system should run when my laptop is closed. AWS Fargate + EventBridge.
- **Infra as code.** Terraform-managed everything. The current setup is a `.plist` file and a Supabase project I configured by clicking around.

The agent design carries forward unchanged: the single-writer pattern, the hard filters, the priority-source flag, the on-demand outreach split.

## 👤 Author

**Antoine Tabet**, UofT Computer Engineering
[LinkedIn](https://linkedin.com/in/antoinetabetuoft) · [antoine.tabet@mail.utoronto.ca](mailto:antoine.tabet@mail.utoronto.ca) · [GitHub](https://github.com/tabetant)
