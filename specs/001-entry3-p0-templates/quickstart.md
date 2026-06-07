# Quickstart: Entry3-P0 场景化分析模板

This guide validates the Entry3-P0 feature end-to-end. Prerequisites:
Postgres running (`make up-db`), migrations applied (`make migrate`).

## Validation Scenarios

### Scenario 1: Create & Configure Template

```bash
# 1. Create template
curl -X POST http://localhost:8000/api/scenarios \
  -H "Content-Type: application/json" \
  -d '{"name":"客户离网分析","category_id":"churn","description":"月度离网趋势","time_grain":"month","default_filters":{"time_range":{"start":"2026-05-01","end":"2026-05-31"}}}'

# Expected: 201, status = "draft"

# 2. Add metric slots
curl -X POST http://localhost:8000/api/scenarios/{id}/metrics \
  -H "Content-Type: application/json" \
  -d '{"label":"本月离网客户数","metric_type":"atomic","aggregation":"count_distinct","format":"int"}'

# 3. Add dimension slot
curl -X POST http://localhost:8000/api/scenarios/{id}/dimensions \
  -H "Content-Type: application/json" \
  -d '{"label":"地市","hierarchy_level":"city","role":"row"}'

# 4. Add filter slot
curl -X POST http://localhost:8000/api/scenarios/{id}/filters \
  -H "Content-Type: application/json" \
  -d '{"label":"统计月份","data_type":"date","required":true}'

# Verify: slots returned with binding_status="unbound"
```

### Scenario 2: NL → DSL Parse & Confirm

```bash
# 5. Parse NL caliber
curl -X POST http://localhost:8000/api/scenarios/{id}/caliber/parse \
  -H "Content-Type: application/json" \
  -d '{"natural_language":"离网客户数不含欠费停机客户，按主宽带账号归属地统计，同一客户当月多次离网只计一次。"}'

# Expected: parsed_dsl with structured rules

# 6. Confirm DSL
curl -X POST http://localhost:8000/api/scenarios/{id}/caliber/confirm \
  -H "Content-Type: application/json" \
  -d '{"caliber_id":"<id_from_step_5>"}'

# Expected: {"status": "confirmed"}
```

### Scenario 3: Bind & Preview

```bash
# 7. Get binding candidates
curl http://localhost:8000/api/scenarios/{id}/bindings/candidates

# Expected: candidate list per slot

# 8. Confirm binding for each slot
curl -X POST http://localhost:8000/api/scenarios/{id}/bindings \
  -H "Content-Type: application/json" \
  -d '{"slot_id":"<metric_slot_id>","slot_type":"metric","target_id":"tel:churn_count","target_type":"AtomicMetric"}'

# 9. Generate plan
curl -X POST http://localhost:8000/api/scenarios/{id}/plan

# Expected: plan with lineage_preview

# 10. Preview
curl -X POST http://localhost:8000/api/scenarios/{id}/preview

# Expected: preview table with data (or preview_failed with error if Doris down)
```

### Scenario 4: Verify Guards

```bash
# 11. Unbound slot → preview blocked
# Delete one binding then try /preview
# Expected: 409 "unbound slots remain"

# 12. Invalid DSL → rejected
# POST caliber/parse with SQL injection text
# Expected: 422 schema validation error

# 13. Draft → edit allowed; Archived → edit blocked
# PATCH template name after archival
# Expected: 409
```

## Expected Outcomes

| Step | Status | Evidence |
|---|---|---|
| Template created | ✅ 201 | status=draft |
| Slots configured | ✅ 200 | binding_status=unbound |
| NL→DSL parsed | ✅ 200 | DSL with whitelisted ops |
| DSL confirmed | ✅ 200 | status=confirmed |
| Bindings recommended | ✅ 200 | ≥1 candidate per slot |
| Bindings confirmed | ✅ 200 | confirmed=true |
| Plan generated | ✅ 200 | lineage_preview populated |
| Preview executed | ✅ 200/⚠️ 502 | table data or Doris-unavailable banner |
| Unbound preview blocked | ✅ 409 | "unbound slots remain" |
| Invalid DSL rejected | ✅ 422 | schema error |
| Archived edit blocked | ✅ 409 | state conflict |

## Rollback

```bash
# Delete test templates
curl -X DELETE http://localhost:8000/api/scenarios/{id}
```
