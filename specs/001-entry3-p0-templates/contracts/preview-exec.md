# Contract: Preview & Execution

## Plan Generation

### POST /api/scenarios/{id}/plan

Generate SemanticQueryPlan from confirmed bindings.

**Constraints**: All required slots MUST have `confirmed=true` bindings
and BusinessCaliber MUST be confirmed. Returns 409 otherwise.

**Response 200**:
```json
{
  "plan_id": "uuid",
  "metric_bindings": [...],
  "dimension_bindings": [...],
  "filter_bindings": [...],
  "caliber_rules": [...],
  "group_by": ["province_code"],
  "filters": [{"field": "dt", "op": "between", "value": ["2026-05-01", "2026-05-31"]}],
  "measures": [{"name": "churn_count", "aggregation": "count_distinct"}],
  "lineage_preview": {"tables": ["dwd_churn_di"], "columns": ["user_id", "dt", "province_code"]}
}
```

## SQL Compilation

### POST /api/scenarios/{id}/compile

Compile SemanticQueryPlan → SQL via QueryCompiler.

**Response 200**:
```json
{
  "sql": "SELECT province_code, COUNT(DISTINCT user_id) AS churn_count FROM dwd_churn_di WHERE dt BETWEEN '2026-05-01' AND '2026-05-31' GROUP BY province_code",
  "plan_id": "uuid",
  "validation": {"parse_ok": true, "column_check_ok": true}
}
```

## Preview Execution

### POST /api/scenarios/{id}/preview

Execute preview against Doris.

**Request** (optional — overrides defaults):
```json
{
  "time_window": {"start": "2026-05-01", "end": "2026-05-31"},
  "region": "all"
}
```

**Response 200**: TemplatePreview object (result_rows, sql_summary,
plan_summary, data_sources, duration_ms, warnings).

**Response 422**: Required filters missing.

**Response 500**: Execution error — status set to `preview_failed`.

### GET /api/scenarios/{id}/preview

Get latest preview (cached; no new execution).
