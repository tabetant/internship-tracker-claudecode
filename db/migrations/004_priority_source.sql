-- ============================================================
-- Migration 004 — Priority source flag
-- Run in Supabase SQL editor after 001-003
-- ============================================================

-- Postings from sources Antoine has hand-picked as high-signal
-- (Apple, Microsoft, Google, Meta, OpenAI, Anthropic, PwC, Deloitte, EY)
-- get this flag. The intelligence agent boosts their score by +20
-- (capped at 100), and the dashboard pins them to the top.
--
-- The github awesome-list source is NOT a priority source.

ALTER TABLE postings
    ADD COLUMN IF NOT EXISTS priority_source BOOLEAN NOT NULL DEFAULT false;

CREATE INDEX IF NOT EXISTS postings_priority_source_idx
    ON postings (priority_source)
    WHERE priority_source = true;

-- ============================================================
-- Notifications log — used by the Resend notifier to dedup
-- ============================================================
-- Tracks which priority postings have already been emailed about,
-- so re-running the grader doesn't spam Antoine.

CREATE TABLE IF NOT EXISTS priority_notifications (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    posting_id   UUID NOT NULL REFERENCES postings(id) ON DELETE CASCADE,
    sent_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    channel      TEXT NOT NULL DEFAULT 'resend',
    UNIQUE (posting_id, channel)
);

CREATE INDEX IF NOT EXISTS priority_notifications_posting_idx
    ON priority_notifications (posting_id);
