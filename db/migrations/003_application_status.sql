-- ============================================================
-- Migration 003 — Simplified application status
-- Run in Supabase SQL editor after 001 and 002
-- ============================================================

-- Replace the free-text `stage` column on applications with a
-- constrained `status` column that the frontend drives.
--
-- New status values:
--   not_applied  — eligible posting, outreach generated, not yet submitted
--   applied      — application submitted / cold email sent
--   interviewing — any round of interviews underway
--   offer        — received an offer
--   rejected     — rejected at any stage
--   withdrawn    — you pulled out

ALTER TABLE applications
    ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'not_applied'
    CHECK (status IN ('not_applied','applied','interviewing','offer','rejected','withdrawn'));

-- Migrate existing stage values → new status
UPDATE applications SET status = 'applied'      WHERE stage IN ('applied');
UPDATE applications SET status = 'interviewing' WHERE stage IN ('phone_screen','technical','final');
UPDATE applications SET status = 'offer'        WHERE stage = 'offer';
UPDATE applications SET status = 'rejected'     WHERE stage = 'rejected';
UPDATE applications SET status = 'withdrawn'    WHERE stage = 'withdrawn';

-- Index for fast board queries
CREATE INDEX IF NOT EXISTS applications_status_idx ON applications (status);
