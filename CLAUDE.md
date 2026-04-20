# Internship Tracker — Multi-Agent Orchestrator

## Project Overview

Automated internship discovery and application tracking system for Antoine Tabet (2nd year CompEng, University of Toronto). The system scrapes job boards, scores postings with AI, and writes results to Supabase.

## Architecture

This is a **multi-agent system** powered by Claude Code. Each agent has a single responsibility and communicates through Supabase as the shared state layer.

### Agent Roster

| Agent | File | Role |
|-------|------|------|
| **Coordinator** | `.claude/agents/coordinator.md` | Orchestrates the pipeline end-to-end |
| **Scraper (YC)** | `.claude/agents/scraper-yc.md` | Scrapes Y Combinator's Work at a Startup |
| **Scraper (ATS)** | `.claude/agents/scraper-ats.md` | Scrapes Greenhouse, Lever, and Workday portals |
| **Intelligence** | `.claude/agents/intelligence.md` | Scores and filters postings using Antoine's profile |
| **DB Writer** | `.claude/agents/db-writer.md` | Validates and writes data to Supabase |
| **Outreach** | `.claude/agents/outreach.md` | Drafts cold emails and LinkedIn notes for eligible postings (on-demand) |

### Pipeline Flow

```
Coordinator
  ├─→ Scraper (YC)     ─→ raw postings ─→ DB Writer ─→ postings table (status: new)
  ├─→ Scraper (ATS)    ─→ raw postings ─→ DB Writer ─→ postings table (status: new)
  └─→ Intelligence      ─→ reads new   ─→ DB Writer ─→ postings table (status: filtered)
```

## Supabase Schema

**Project:** internship-tracker (use MCP server `supabase-skule` — the PAT is account-level)

### postings
| Column | Type | Notes |
|--------|------|-------|
| id | uuid | PK, auto |
| company | text | Normalized (no Inc/Corp/LLC suffixes) |
| role | text | Job title |
| url | text | Normalized (no tracking params) |
| source | text | yc, greenhouse, lever, workday |
| location | text | |
| description | text | Truncated to 3000 chars |
| date_posted | date | nullable |
| date_found | timestamptz | auto |
| ai_score | int | 0-100, set by intelligence agent |
| ai_reason | text | One-line explanation from intelligence agent |
| eligible | boolean | true if ai_score >= 65 |
| dedup_key | text | Generated: normalized(company) || normalized(role) |
| status | text | new → filtered → applied → rejected → offer |
| created_at | timestamptz | auto |
| updated_at | timestamptz | auto |

### applications
| Column | Type | Notes |
|--------|------|-------|
| id | uuid | PK, auto |
| posting_id | uuid | FK → postings.id |
| date_applied | date | |
| outreach_sent | boolean | |
| outreach_date | date | |
| response | text | nullable |
| stage | text | applied → phone → technical → onsite → offer → rejected |
| cold_email_subject | text | |
| cold_email_body | text | |
| linkedin_note | text | |
| notes | text | |
| status | text | |
| created_at | timestamptz | auto |
| updated_at | timestamptz | auto |

## Dedup Rules

Three layers prevent duplicate postings:
1. **Python normalization:** Strip company suffixes (Inc, Corp, LLC, Ltd) before insert
2. **DB unique index:** `dedup_key` = slugified(company) || slugified(role)
3. **URL dedup:** Partial unique index on normalized URL (tracking params stripped)

Agents MUST use the DB Writer agent for all writes — never write to Supabase directly.

## MCP Servers Available

- **supabase-skule**: Supabase MCP for the internship tracker project. Use for all DB reads/writes via `execute_sql` or table operations.
- **filesystem**: Read/write files under `/Users/antoinetabet/Developer/`

## Conventions

- All agents use the Supabase MCP server, never raw HTTP to Supabase
- Scraper agents return structured JSON arrays, never free text
- The Intelligence agent scores postings individually, never in batch summaries
- The DB Writer agent validates every row before insert
- When in doubt about a posting's eligibility, include it (let Intelligence decide)
- Sources that require authentication (LinkedIn, Indeed, UofT CLNX) are flagged for manual check — agents do not attempt to bypass SSO/login

## Running the Pipeline

To run a full discovery cycle, invoke the Coordinator agent:
```
claude --agent .claude/agents/coordinator.md
```

To run individual agents:
```
claude --agent .claude/agents/scraper-yc.md
claude --agent .claude/agents/scraper-ats.md
claude --agent .claude/agents/intelligence.md
```

## Source Priority

1. **YC Work at a Startup** — most reliable, public API intercept
2. **Greenhouse** — public JSON API, covers ~25 top companies
3. **Lever** — public JSON API, covers ~30 companies
4. **Workday** — Playwright scraping, covers banks + big consulting
5. **UofT CLNX** — behind SSO, agent reminds Antoine to check manually
6. **LinkedIn/Indeed** — skip, they block scrapers
