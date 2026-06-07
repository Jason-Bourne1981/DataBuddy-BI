# Data Model: Entry3-P0 场景化分析模板

## Entity Relationships

```
ScenarioCategory (1) ──── (N) ScenarioTemplate
                                  │
                                  │ 1
                                  ▼
                            ScenarioTemplate
                              │        │
                              │ M       │ M
                              ▼         ▼
                         MetricSlot  BusinessCaliber
                         DimensionSlot  SemanticBinding
                         FilterSlot
                              │
                              │ M (via scenario_template)
                              ▼
                        SemanticQueryPlan
                              │
                              │ 1
                              ▼
                            QueryTask
                              │
                              │ 1
                              ▼
                        TemplatePreview
```

## Entities

### ScenarioCategory

Pre-set category (seeded, not user-creatable in P0).

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| name | str | "收入分析", "客户离网分析", etc. |
| description | str \| null | Category description |
| sort_order | int | Display order |
| enabled | bool | Whether available for new templates |

### ScenarioTemplate

Core entity — represents one scenario analysis template.

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| name | str | Template name |
| description | str \| null | Template description |
| category_id | UUID (FK→ScenarioCategory) | Category |
| owner_id | UUID | Creator user ID |
| status | enum(str) | draft, semantic_binding_pending, binding_confirmed, preview_ready, preview_failed, archived |
| time_grain | str (enum) | day/week/month/quarter/year |
| default_filters | dict | Default time range, region, etc. |
| metric_slots | list[MetricSlot] | (embedded or separate table) |
| dimension_slots | list[DimensionSlot] | (embedded or separate table) |
| filter_slots | list[FilterSlot] | (embedded or separate table) |
| business_calibers | list[BusinessCaliber] | NL caliber descriptions |
| semantic_bindings | list[SemanticBinding] | Slot ↔ Registry bindings |
| latest_preview_id | UUID \| null | FK→TemplatePreview |
| created_at | datetime | Creation time |
| updated_at | datetime | Last modification time |

**Invariants**:
- `status` transitions MUST follow the 6-state machine (FR-023)
- `business_calibers` MUST be confirmed before status can leave `semantic_binding_pending`
- All required slots MUST be bound before `preview_ready`

### MetricSlot

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| template_id | UUID (FK→ScenarioTemplate) | Parent template |
| label | str | Display label (e.g. "本月离网客户数") |
| metric_type | str | atomic, derived |
| aggregation | str | sum, count, count_distinct, avg, ratio |
| format | str | int, decimal2, pct, currency |
| need_compare | bool | Whether delta/compare needed |
| binding_status | str | unbound, pending, confirmed |
| binding_id | UUID \| null (FK→SemanticBinding) | Resolved binding |

### DimensionSlot

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| template_id | UUID (FK→ScenarioTemplate) | Parent template |
| label | str | Display label (e.g. "地市") |
| hierarchy_level | str | city, district, grid |
| role | str | row, grouping |
| binding_status | str | unbound, pending, confirmed |
| binding_id | UUID \| null (FK→SemanticBinding) | Resolved binding |

### FilterSlot

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| template_id | UUID (FK→ScenarioTemplate) | Parent template |
| label | str | Display label (e.g. "统计月份") |
| data_type | str | date, string, enum, number |
| required | bool | Whether mandatory |
| default_value | object \| null | Default filter value |
| option_source | str \| null | Where options come from (e.g. "dim_province") |
| binding_status | str | unbound, pending, confirmed |
| binding_id | UUID \| null (FK→SemanticBinding) | Resolved binding |

### BusinessCaliber

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| template_id | UUID (FK→ScenarioTemplate) | Parent template |
| natural_language | text | User's original NL description |
| parsed_dsl | dict | Structured DSL (ops: include/exclude/attribution/dedup/time_range/grain) |
| parse_confidence | float | LLM confidence (0-1) |
| confirmed_by_user | bool | Whether user has confirmed |
| confirmed_at | datetime \| null | Confirmation timestamp |
| status | str | pending, confirmed, rejected |

**Contraint**: `confirmed_by_user` MUST be true before template status can
transition from `semantic_binding_pending` (spec FR-008).

### SemanticBinding

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| template_id | UUID (FK→ScenarioTemplate) | Parent template |
| slot_type | str | metric, dimension, filter |
| slot_id | UUID | FK to the specific slot |
| target_type | str | AtomicMetric, DerivedMetric, Modifier, Dimension, BusinessCaliber, etc. |
| target_id | str | ID in Metric Semantic Registry |
| target_name | str | Display name of target |
| confidence | float | Recommendation confidence |
| alternatives | list[dict] | Candidate list (for UI display) |
| confirmed | bool | User confirmed |
| confirmed_by | str \| null | User identity |
| confirmed_at | datetime \| null | Confirmation timestamp |

### SemanticQueryPlan

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| template_id | UUID (FK→ScenarioTemplate) | Parent template |
| metric_bindings | list[dict] | Resolved metric bindings with aggregation info |
| dimension_bindings | list[dict] | Resolved dimension bindings |
| filter_bindings | list[dict] | Resolved filter conditions |
| caliber_rules | list[dict] | Business caliber rules (DSL) |
| data_model_bindings | list[dict] | Physical table + column references |
| group_by | list[str] | GROUP BY clauses |
| filters | list[dict] | WHERE conditions |
| measures | list[dict] | SELECT measures |
| time_grain | str | Time granularity |
| lineage_preview | dict | Tables and columns that will be accessed |
| created_at | datetime | Creation time |

### QueryTask

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| template_id | UUID (FK→ScenarioTemplate) | Parent template |
| plan_id | UUID (FK→SemanticQueryPlan) | Source plan |
| sql | text | Compiled SQL |
| bind_params | dict | Runtime parameters |
| status | str | pending, running, succeeded, failed |
| started_at | datetime | Execution start |
| finished_at | datetime \| null | Execution completion |
| duration_ms | int | Wall-clock duration |
| row_count | int \| null | Returned row count |
| error_message | str \| null | Error details on failure |

### TemplatePreview

| Field | Type | Description |
|---|---|---|
| id | UUID (PK) | Primary key |
| template_id | UUID (FK→ScenarioTemplate) | Parent template |
| plan_id | UUID (FK→SemanticQueryPlan) | Source plan |
| query_task_id | UUID (FK→QueryTask) | Source execution |
| result_rows | list[dict] | Preview data |
| result_columns | list[dict] | Column metadata |
| sql_summary | text | Abbreviated SQL for display |
| plan_summary | dict | Abbreviated plan for display |
| data_sources | list[str] | Tables accessed |
| duration_ms | int | Total execution time |
| warning_messages | list[str] | Data quality warnings |
| created_at | datetime | Preview generation time |

## State Machine (P0)

```
draft → semantic_binding_pending → binding_confirmed
                                            ↓
                                     preview_ready ←→ preview_failed
                                            ↓
                                       archived
```

| Transition | From → To | Trigger | Validation |
|---|---|---|---|
| T1 | draft → semantic_binding_pending | User submits slots + NL caliber | All required slots exist; NL submitted |
| T2 | semantic_binding_pending → binding_confirmed | User confirms all bindings | All slots confirmed; DSL confirmed |
| T3 | binding_confirmed → preview_ready | Preview execution succeeds | Plan generated; SQL compiled; Doris returns data |
| T4 | binding_confirmed → preview_failed | Preview execution fails | Error captured; plan/sql retained |
| T5 | preview_failed → binding_confirmed | User modifies bindings | (back to editing state) |
| T6 | preview_ready → archived | User archives | No executing preview |
| T7 | preview_failed → archived | User archives | No executing preview |
