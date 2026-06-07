# Contract: Template CRUD

## Endpoints

### GET /api/scenarios

List templates.

**Query Parameters**: `?category=revenue&status=draft&page=1&limit=20`

**Response 200**:
```json
{
  "items": [
    {
      "id": "uuid",
      "name": "客户离网分析",
      "category_id": "churn",
      "category_name": "客户离网分析",
      "owner": "zhang",
      "status": "draft",
      "time_grain": "month",
      "created_at": "2026-06-07T10:00:00Z",
      "last_preview_at": null,
      "can_preview": false
    }
  ],
  "total": 42,
  "page": 1,
  "limit": 20
}
```

### POST /api/scenarios

Create template.

**Request**:
```json
{
  "name": "客户离网分析",
  "category_id": "churn",
  "description": "月度客户离网趋势分析",
  "time_grain": "month",
  "default_filters": {
    "time_range": {"start": "2026-05-01", "end": "2026-05-31"},
    "region": "all"
  }
}
```

**Response 201**: ScenarioTemplate object with status `draft`.

### GET /api/scenarios/{id}

Get template detail including all slots, calibers, bindings, latest preview.

### PATCH /api/scenarios/{id}

Update template basic info (name, description, time_grain, default_filters).

**Constraints**: Only allowed in `draft` status. 409 otherwise.

### POST /api/scenarios/{id}/archive

Archive template. Transitions status to `archived` from `preview_ready`
or `preview_failed`. 409 if in invalid state.
