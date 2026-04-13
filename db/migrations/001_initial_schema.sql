-- ============================================================
-- Internship Discovery Tool — Initial Schema
-- Run this in your Supabase SQL editor (once)
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ----------------------------------------------------------------
-- postings: every job discovered by the scrapers
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS postings (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company         TEXT NOT NULL,
    role            TEXT NOT NULL,
    url             TEXT NOT NULL,
    source          TEXT NOT NULL,          -- 'linkedin' | 'indeed' | 'greenhouse' | 'lever' | 'workday' | 'yc' | 'clnx'
    location        TEXT,
    description     TEXT,
    date_posted     DATE,
    date_found      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- AI filter output
    ai_score        SMALLINT,               -- 0–100
    ai_reason       TEXT,
    eligible        BOOLEAN DEFAULT FALSE,  -- passed the AI filter

    -- dedup key (company slug + role slug)
    dedup_key       TEXT GENERATED ALWAYS AS (
                        lower(regexp_replace(company, '[^a-zA-Z0-9]', '', 'g'))
                        || '||'
                        || lower(regexp_replace(role,    '[^a-zA-Z0-9]', '', 'g'))
                    ) STORED,

    status          TEXT NOT NULL DEFAULT 'new',   -- new | filtered | applied | rejected | offer
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS postings_dedup_key_idx ON postings (dedup_key);
CREATE INDEX IF NOT EXISTS postings_eligible_idx  ON postings (eligible);
CREATE INDEX IF NOT EXISTS postings_status_idx    ON postings (status);

-- ----------------------------------------------------------------
-- applications: one row per application attempt
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS applications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    posting_id      UUID NOT NULL REFERENCES postings(id) ON DELETE CASCADE,

    date_applied    DATE,
    outreach_sent   BOOLEAN DEFAULT FALSE,
    outreach_date   DATE,
    response        TEXT,                   -- null | 'no_response' | 'rejection' | 'interview' | 'offer'
    stage           TEXT DEFAULT 'applied', -- applied | phone_screen | technical | final | offer | rejected

    -- generated outreach
    cold_email_subject TEXT,
    cold_email_body    TEXT,
    linkedin_note      TEXT,

    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS applications_posting_id_idx  ON applications (posting_id);
CREATE INDEX IF NOT EXISTS applications_stage_idx       ON applications (stage);

-- ----------------------------------------------------------------
-- gmail_sent_log: daily rate-limit tracking
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS gmail_sent_log (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sent_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    recipient   TEXT NOT NULL,
    subject     TEXT
);

-- ----------------------------------------------------------------
-- updated_at trigger (shared)
-- ----------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER postings_updated_at
    BEFORE UPDATE ON postings
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE OR REPLACE TRIGGER applications_updated_at
    BEFORE UPDATE ON applications
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
