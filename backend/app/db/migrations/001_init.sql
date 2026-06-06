-- 001_init.sql — initial schema for DataBuddy-BI v0.1
-- Sprint 1 Task 1.3
--
-- Tables: contracts (denormalized with cards in JSONB payload)
-- Apply: psql $DATABASE_URL -f backend/app/db/migrations/001_init.sql

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS contracts (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version          INT NOT NULL DEFAULT 1,
    status           VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
                       CHECK (status IN ('DRAFT','REVIEW','REVISED','LOCKED','EXECUTED')),
    industry         VARCHAR(50) NOT NULL,
    payload          JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_at        TIMESTAMPTZ,
    locked_signature VARCHAR(64)
);

-- Index for the common "recent contracts" query
CREATE INDEX IF NOT EXISTS idx_contracts_status_created
    ON contracts (status, created_at DESC);

-- Index for industry filter
CREATE INDEX IF NOT EXISTS idx_contracts_industry
    ON contracts (industry);
