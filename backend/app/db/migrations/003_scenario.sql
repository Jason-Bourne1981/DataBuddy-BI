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

-- ---------------------------------------------------------------------------
-- metric_slots / dimension_slots / filter_slots — T002 (data-model.md L73-111)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS metric_slots (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id    UUID NOT NULL REFERENCES scenario_templates(id) ON DELETE CASCADE,
    label          VARCHAR(200) NOT NULL,
    metric_type    VARCHAR(20) NOT NULL
                     CHECK (metric_type IN ('atomic', 'derived')),
    aggregation    VARCHAR(20) NOT NULL
                     CHECK (aggregation IN ('sum','count','count_distinct','avg','ratio')),
    format         VARCHAR(20) NOT NULL
                     CHECK (format IN ('int','decimal2','pct','currency')),
    need_compare   BOOLEAN NOT NULL DEFAULT FALSE,
    binding_status VARCHAR(20) NOT NULL DEFAULT 'unbound'
                     CHECK (binding_status IN ('unbound','pending','confirmed')),
    binding_id     UUID,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_metric_slots_template
    ON metric_slots (template_id);

CREATE TABLE IF NOT EXISTS dimension_slots (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id     UUID NOT NULL REFERENCES scenario_templates(id) ON DELETE CASCADE,
    label           VARCHAR(200) NOT NULL,
    hierarchy_level VARCHAR(50) NOT NULL,
    role            VARCHAR(20) NOT NULL
                      CHECK (role IN ('row','grouping')),
    binding_status  VARCHAR(20) NOT NULL DEFAULT 'unbound'
                      CHECK (binding_status IN ('unbound','pending','confirmed')),
    binding_id      UUID,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_dimension_slots_template
    ON dimension_slots (template_id);

CREATE TABLE IF NOT EXISTS filter_slots (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id    UUID NOT NULL REFERENCES scenario_templates(id) ON DELETE CASCADE,
    label          VARCHAR(200) NOT NULL,
    data_type      VARCHAR(20) NOT NULL
                     CHECK (data_type IN ('date','string','enum','number')),
    required       BOOLEAN NOT NULL DEFAULT TRUE,
    default_value  JSONB,
    option_source  VARCHAR(100),
    binding_status VARCHAR(20) NOT NULL DEFAULT 'unbound'
                     CHECK (binding_status IN ('unbound','pending','confirmed')),
    binding_id     UUID,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_filter_slots_template
    ON filter_slots (template_id);

-- ---------------------------------------------------------------------------
-- business_calibers / semantic_bindings — T003 (data-model.md L113-144)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS business_calibers (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id         UUID NOT NULL REFERENCES scenario_templates(id) ON DELETE CASCADE,
    natural_language    TEXT NOT NULL,
    parsed_dsl          JSONB NOT NULL DEFAULT '{}'::jsonb,
    parse_confidence    DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    confirmed_by_user   BOOLEAN NOT NULL DEFAULT FALSE,
    confirmed_at        TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL DEFAULT 'pending'
                          CHECK (status IN ('pending','confirmed','rejected')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_business_calibers_template
    ON business_calibers (template_id);

CREATE TABLE IF NOT EXISTS semantic_bindings (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id   UUID NOT NULL REFERENCES scenario_templates(id) ON DELETE CASCADE,
    slot_type     VARCHAR(20) NOT NULL
                    CHECK (slot_type IN ('metric','dimension','filter')),
    slot_id       UUID NOT NULL,
    target_type   VARCHAR(50) NOT NULL,
    target_id     VARCHAR(200) NOT NULL,
    target_name   VARCHAR(200) NOT NULL,
    confidence    DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    alternatives  JSONB NOT NULL DEFAULT '[]'::jsonb,
    confirmed     BOOLEAN NOT NULL DEFAULT FALSE,
    confirmed_by  VARCHAR(100),
    confirmed_at  TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_semantic_bindings_template
    ON semantic_bindings (template_id);
CREATE INDEX IF NOT EXISTS idx_semantic_bindings_slot
    ON semantic_bindings (slot_type, slot_id);

-- ---------------------------------------------------------------------------
-- semantic_query_plans / query_tasks / template_previews — T004 (L148-194)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS semantic_query_plans (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id          UUID NOT NULL REFERENCES scenario_templates(id) ON DELETE CASCADE,
    metric_bindings      JSONB NOT NULL DEFAULT '[]'::jsonb,
    dimension_bindings   JSONB NOT NULL DEFAULT '[]'::jsonb,
    filter_bindings      JSONB NOT NULL DEFAULT '[]'::jsonb,
    caliber_rules        JSONB NOT NULL DEFAULT '[]'::jsonb,
    data_model_bindings  JSONB NOT NULL DEFAULT '[]'::jsonb,
    group_by             JSONB NOT NULL DEFAULT '[]'::jsonb,
    filters              JSONB NOT NULL DEFAULT '[]'::jsonb,
    measures             JSONB NOT NULL DEFAULT '[]'::jsonb,
    time_grain           VARCHAR(10) NOT NULL DEFAULT 'month'
                           CHECK (time_grain IN ('day','week','month','quarter','year')),
    lineage_preview      JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_semantic_query_plans_template
    ON semantic_query_plans (template_id);

CREATE TABLE IF NOT EXISTS query_tasks (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id    UUID NOT NULL REFERENCES scenario_templates(id) ON DELETE CASCADE,
    plan_id        UUID NOT NULL REFERENCES semantic_query_plans(id) ON DELETE CASCADE,
    sql            TEXT NOT NULL,
    bind_params    JSONB NOT NULL DEFAULT '{}'::jsonb,
    status         VARCHAR(20) NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending','running','succeeded','failed')),
    started_at     TIMESTAMPTZ,
    finished_at    TIMESTAMPTZ,
    duration_ms    INT NOT NULL DEFAULT 0,
    row_count      INT,
    error_message  TEXT
);
CREATE INDEX IF NOT EXISTS idx_query_tasks_template
    ON query_tasks (template_id);
CREATE INDEX IF NOT EXISTS idx_query_tasks_plan
    ON query_tasks (plan_id);
CREATE INDEX IF NOT EXISTS idx_query_tasks_status
    ON query_tasks (status);

CREATE TABLE IF NOT EXISTS template_previews (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id       UUID NOT NULL REFERENCES scenario_templates(id) ON DELETE CASCADE,
    plan_id           UUID NOT NULL REFERENCES semantic_query_plans(id) ON DELETE CASCADE,
    query_task_id     UUID NOT NULL REFERENCES query_tasks(id) ON DELETE CASCADE,
    result_rows       JSONB NOT NULL DEFAULT '[]'::jsonb,
    result_columns    JSONB NOT NULL DEFAULT '[]'::jsonb,
    sql_summary       TEXT NOT NULL DEFAULT '',
    plan_summary      JSONB NOT NULL DEFAULT '{}'::jsonb,
    data_sources      JSONB NOT NULL DEFAULT '[]'::jsonb,
    duration_ms       INT NOT NULL DEFAULT 0,
    warning_messages  JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_template_previews_template
    ON template_previews (template_id, created_at DESC);
