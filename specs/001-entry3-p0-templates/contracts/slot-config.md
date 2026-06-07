# Contract: Slot Configuration

All endpoints scoped by `{template_id}`. Slots are only editable when
template status is `draft` or `semantic_binding_pending`.

## Metric Slots

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/scenarios/{id}/metrics` | Create MetricSlot |
| PUT | `/api/scenarios/{id}/metrics/{mid}` | Update MetricSlot |
| DELETE | `/api/scenarios/{id}/metrics/{mid}` | Delete MetricSlot |

**POST Request**:
```json
{
  "label": "本月离网客户数",
  "metric_type": "atomic",
  "aggregation": "count_distinct",
  "format": "int",
  "need_compare": true
}
```

## Dimension Slots

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/scenarios/{id}/dimensions` | Create DimensionSlot |
| PUT | `/api/scenarios/{id}/dimensions/{did}` | Update DimensionSlot |
| DELETE | `/api/scenarios/{id}/dimensions/{did}` | Delete DimensionSlot |

**POST Request**:
```json
{
  "label": "地市",
  "hierarchy_level": "city",
  "role": "row"
}
```

## Filter Slots

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/scenarios/{id}/filters` | Create FilterSlot |
| PUT | `/api/scenarios/{id}/filters/{fid}` | Update FilterSlot |
| DELETE | `/api/scenarios/{id}/filters/{fid}` | Delete FilterSlot |

**POST Request**:
```json
{
  "label": "统计月份",
  "data_type": "date",
  "required": true,
  "default_value": "2026-05"
}
```

**Common Response**: Slot object with id, binding_status="unbound".
