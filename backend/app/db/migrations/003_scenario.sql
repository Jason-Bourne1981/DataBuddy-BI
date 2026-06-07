-- 003_scenario.sql — Entry3-P0 场景化分析模板 schema
-- T001 scope: scenario_categories (seed) + scenario_templates (core)
-- T002-T004 will add: metric_slots / dimension_slots / filter_slots /
--                     business_calibers / semantic_bindings /
--                     semantic_query_plans / query_tasks / template_previews
--
-- Apply: python -m scripts.apply_migration backend/app/db/migrations/003_scenario.sql

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ---------------------------------------------------------------------------
-- scenario_categories: pre-seeded with 8 fixed categories; not user-creatable
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS scenario_categories (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(100) NOT NULL,
    description TEXT,
    sort_order  INT NOT NULL DEFAULT 0,
    enabled     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (name)
);

-- ---------------------------------------------------------------------------
-- scenario_templates: core entity; 6-state machine enforced in app code
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS scenario_templates (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name              VARCHAR(200) NOT NULL,
    description       TEXT,
    category_id       UUID NOT NULL REFERENCES scenario_categories(id) ON DELETE RESTRICT,
    owner_id          UUID NOT NULL,
    status            VARCHAR(30) NOT NULL DEFAULT 'DRAFT'
                        CHECK (status IN (
                            'DRAFT',
                            'SEMANTIC_BINDING_PENDING',
                            'BINDING_CONFIRMED',
                            'PREVIEW_READY',
                            'PREVIEW_FAILED',
                            'ARCHIVED'
                        )),
    time_grain        VARCHAR(10) NOT NULL DEFAULT 'month'
                        CHECK (time_grain IN ('day','week','month','quarter','year')),
    default_filters   JSONB NOT NULL DEFAULT '{}'::jsonb,
    latest_preview_id UUID,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Common query: "recent templates by status" + "templates by category"
CREATE INDEX IF NOT EXISTS idx_scenario_templates_status_created
    ON scenario_templates (status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_scenario_templates_category
    ON scenario_templates (category_id);
CREATE INDEX IF NOT EXISTS idx_scenario_templates_owner
    ON scenario_templates (owner_id);
