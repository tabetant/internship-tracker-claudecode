-- ============================================================
-- Migration 002 — secondary dedup via URL
-- Run after 001_initial_schema.sql
-- ============================================================

-- Partial unique index on normalized URL (strips query params after '?')
-- This catches the same job found by multiple scrapers via different URLs
-- e.g. greenhouse + linkedin both pointing to the same application page.
--
-- We use a partial index so NULL urls don't conflict.
CREATE UNIQUE INDEX IF NOT EXISTS postings_url_idx
    ON postings ( split_part(url, '?', 1) )
    WHERE url IS NOT NULL AND url <> '';
