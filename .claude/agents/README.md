# Agent Definitions

Each `.md` file defines one agent in the internship tracker pipeline.

Run an agent: `claude --agent .claude/agents/<name>.md`
Run the full pipeline: `claude --agent .claude/agents/coordinator.md`

| Agent | Purpose |
|-------|---------|
| coordinator.md | Orchestrates scrape → score → store pipeline |
| scraper-yc.md | Scrapes YC Work at a Startup |
| scraper-ats.md | Scrapes Greenhouse, Lever, Workday |
| scraper-priority.md | Scrapes Antoine's hand-picked priority portals (Apple, Microsoft Phenom, Google, Meta, PwC, Deloitte, EY) + GitHub awesome-list |
| intelligence.md | Scores postings against Antoine's profile |
| db-writer.md | Validates and writes to Supabase |
| outreach.md | Drafts cold emails / LinkedIn notes for eligible postings |
