# Contract: Caliber & Binding

## NL → DSL Parse

### POST /api/scenarios/{id}/caliber/parse

Parse natural language → structured DSL.

**Request**:
```json
{
  "natural_language": "离网客户数不含欠费停机客户，按主宽带账号归属地统计，同一客户当月多次离网只计一次。"
}
```

**Response 200**:
```json
{
  "id": "uuid",
  "natural_language": "...",
  "parsed_dsl": {
    "subject": "broadband_customer",
    "metric": "churn_count",
    "include_events": ["broadband_cancel", "broadband_uninstall"],
    "exclude_events": ["arrearage_suspend"],
    "attribution": {"region": "main_account_region"},
    "deduplication": {"key": "customer_id", "method": "count_distinct"},
    "time": {"column_role": "event_time", "grain": "month"}
  },
  "parse_confidence": 0.85,
  "status": "pending"
}
```

**Error 422**: LLM response failed schema validation — returns structured
error with details.

## Confirm DSL

### POST /api/scenarios/{id}/caliber/confirm

**Request**: `{"caliber_id": "uuid"}`

**Response 200**: `{"status": "confirmed", "confirmed_at": "..."}`

## Binding

### GET /api/scenarios/{id}/bindings/candidates

Get candidate bindings for all unbound slots.

**Response 200**:
```json
{
  "slots": [
    {
      "slot_id": "uuid",
      "slot_type": "metric",
      "slot_label": "本月离网客户数",
      "candidates": [
        {
          "target_id": "tel:churn_count",
          "target_name": "离网客户数",
          "target_type": "AtomicMetric",
          "caliber": "统计月内携号转出的用户总数",
          "confidence": 0.85,
          "data_model": "dwd_churn_di",
          "owner": "数据架构师",
          "status": "published"
        }
      ]
    }
  ]
}
```

### POST /api/scenarios/{id}/bindings

Confirm a binding.

**Request**:
```json
{
  "slot_id": "uuid",
  "slot_type": "metric",
  "target_id": "tel:churn_count",
  "target_type": "AtomicMetric"
}
```

**Response 200**: SemanticBinding object with confirmed=true.
