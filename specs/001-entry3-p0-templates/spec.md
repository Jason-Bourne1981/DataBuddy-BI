# Feature Specification: Entry3-P0 场景化分析模板入口

**Feature Branch**: `entry3-p0-templates`

**Created**: 2026-06-07

**Status**: Draft

**Input**: User description: "Entry3-P0 场景化分析模板入口最小可运行闭环"

## Constitution Alignment

This specification is governed by the DataBuddy-BI Constitution
(`.specify/memory/constitution.md` v0.1.0). The following hard rules
have been verified against the feature scope:

| Hard Rule | Constitution § | P0 Compliance |
|---|---|---|
| Semantics-First | §三 (语义优先) | ✅ SemanticQueryPlan + QueryCompiler as sole SQL path |
| SQL-Compiler-Only | §四 (SQL 生成) | ✅ LLM never directly generates SQL |
| Caliber-Bound | §五 (指标注册中心) | ✅ All slots bound via Metric Semantic Registry |
| Caliber-DSL-Whitelisted | §六 (业务口径 DSL) | ✅ DSL uses whitelisted ops only |
| Audit-Trail-Required | §十一 (可追溯) | ✅ Every preview records Plan + SQL + data hash |

**Constitution Check Result**: PASS — all gates cleared.

---

## 1. Feature Background & Positioning

DataBuddy-BI supports three analysis entry points:

- **Entry 1** (Natural Language) — instant Q&A and exploratory analysis.
- **Entry 2** (Fixed Report Template) — parse existing Excel/Word templates.
- **Entry 3** (Scenario Analysis Template) — **NEW** — online definition,
  preview, governance, and reuse of analysis templates. This spec covers
  the P0 thin slice of Entry 3.

### Positioning

Entry3-P0 is **not** a report designer. It validates the pipeline:

```
Business Scenario
  → Template Definition
  → Slot Configuration (Metric / Dimension / Filter)
  → Business Caliber DSL (NL → structured rules)
  → Semantic Binding (slot → Metric Semantic Registry)
  → SemanticQueryPlan
  → QueryCompiler
  → SQL
  → Doris Execution
  → Simple Table Preview
```

Value: prove that a "scenario analysis template" can go from business
definition to executable query, forming the foundation for governance
and advanced report designer (P1/P2).

### Three-Entry Relationship

| Entry | Lifecycle | Design Capability | Governance | Reuse |
|---|---|---|---|---|
| 1 NLQ | One-shot | None (LLM assembles) | None | None |
| 2 Report Template | One-shot backfill | None (parse only) | None | None |
| 3 Scenario Template | **Persistent** | **Online design + preview** | **State machine + scope for P1** | **Template library** |

---

## 2. User Scenarios & Testing

All user stories are P1 (critical for MVP) unless otherwise noted.

### User Story 1 — Create Scenario Template (Priority: P1)

**As a** business analyst,
**I want** to select a scenario category and create a new analysis
template,
**so that** I can formalize and reuse common analysis workflows.

**Independent Test**: Can create a "churn analysis" template with name
and description, verify status is `draft`.

**Acceptance Scenarios**:
1. **Given** the user is on the template list page,
   **When** they click "New Template",
   **Then** they see a form with: name, scenario category
   (8 pre-set categories), description, default time grain,
   default time range, default region range.
2. **Given** the user submits the form,
   **When** the system creates the template,
   **Then** the template status is `draft` and appears in
   "My Templates" list.

### User Story 2 — Configure Slots (Priority: P1)

**As a** business analyst,
**I want** to add metric slots, dimension slots, and filter slots,
**so that** I can define what to measure, how to group, and
what to filter.

**Independent Test**: Can add 2 metric slots, 1 dimension slot,
2 filter conditions; status shows correct binding state.

**Acceptance Scenarios**:
1. **Given** a template in `draft` status,
   **When** the user adds a MetricSlot with label, metric type,
   aggregation, format, and `need_compare` flag,
   **Then** the slot is saved and shows `unbound` binding status.
2. **Given** multiple slots of all 3 types,
   **When** the user edits or deletes any slot,
   **Then** the slot list updates correctly.
3. **Given** required slots exist but are all `unbound`,
   **When** the user attempts to trigger preview,
   **Then** the system prevents it (FR-011).

### User Story 3 — Define Business Caliber (Priority: P1)

**As a** business analyst,
**I want** to describe business rules in natural language,
**so that** the system can understand my counting rules.

**Independent Test**: Can input NL description, see system-returned
DSL, and confirm it.

**Acceptance Scenarios**:
1. **Given** a template with configured slots,
   **When** the user enters "离网客户数不含欠费停机客户…"
   and submits,
   **Then** the system calls LLM and returns a structured DSL
   (with include/exclude/attribution/dedup rules).
2. **Given** the DSL is displayed,
   **When** the user has not yet clicked "confirm",
   **Then** the system must not transition to `binding_confirmed`,
   must not generate SemanticQueryPlan, and must not allow preview.
3. **Given** the LLM returns an unparseable response,
   **When** the DSL schema validation fails,
   **Then** the system shows the error to the user.

### User Story 4 — Confirm Semantic Binding (Priority: P1)

**As a** business analyst,
**I want** the system to recommend semantic binding candidates
**so that** I can confirm the template uses standard metrics.

**Independent Test**: System shows at least one binding candidate
per slot; user can confirm each.

**Acceptance Scenarios**:
1. **Given** all slots exist,
   **When** the user triggers "recommend bindings",
   **Then** for each slot the system shows candidates (from
   Metric Semantic Registry) with name, type, caliber, confidence,
   data model, owner, and status.
2. **Given** candidates are shown,
   **When** the user selects and confirms each,
   **Then** the system stores the SemanticBinding with `confirmed=true`.
3. **Given** all required slots are confirmed,
   **When** the last slot is bound,
   **Then** the template status transitions to `binding_confirmed`.

### User Story 5 — Generate Plan & Preview (Priority: P1)

**As a** business analyst,
**I want** the system to generate a SemanticQueryPlan and execute a
preview,
**so that** I can verify the template produces correct results.

**Independent Test**: Can generate plan, compile SQL, execute
against Doris, and see simple table results.

**Acceptance Scenarios**:
1. **Given** all bindings are confirmed,
   **When** the user triggers "generate plan",
   **Then** the system creates a SemanticQueryPlan with
   metric_slots, dimension_slots, filter_slots, caliber_rules,
   data_model_bindings, group_by, filters, measures.
2. **Given** the plan is generated,
   **When** QueryCompiler compiles to SQL,
   **Then** the SQL can be traced back to the SemanticQueryPlan.
3. **Given** SQL is compiled,
   **When** the execution engine runs it on Doris,
   **Then** results are returned as rows with column metadata.
4. **Given** execution succeeds,
   **When** results are returned,
   **Then** status becomes `preview_ready`.
5. **Given** execution fails,
   **When** an error occurs,
   **Then** status becomes `preview_failed` and the error is
   displayed with details.

### User Story 6 — View Preview Results (Priority: P2)

**As a** business analyst,
**I want** to see a simple table with results,
**so that** I can assess the template is usable.

**Acceptance Scenarios**:
1. **Given** a `preview_ready` template,
   **When** the user opens the preview page,
   **Then** they see: table data, metric columns, dimension columns,
   SQL summary, SemanticQueryPlan summary, data sources,
   execution duration, warnings.

### Edge Cases

- **EC-001**: LLM DS L output is invalid schema → show error, do not
  allow confirm.
- **EC-002**: Slot deleted after binding confirmed → reset binding
  status to unbound for all related slots.
- **EC-003**: Doris unreachable during preview → show "Doris
  unavailable" banner, set status to `preview_failed`.
- **EC-004**: User navigates away mid-configuration → prompt to
  save draft.
- **EC-005**: Same slot label used twice → system warns but allows
  (the Metric Registry will disambiguate at binding time).

---

## 3. Requirements

### Functional Requirements

| ID | Description | Priority | Verification |
|---|---|---|---|
| FR-001 | System SHALL support a scenario template list page showing all 8 pre-set categories | P1 | List renders, each category has a card |
| FR-002 | System SHALL allow creating a ScenarioTemplate with name, category, description, time_grain, default time range, default region | P1 | POST creates draft template |
| FR-003 | System SHALL support MetricSlot configuration (add/edit/delete) with fields: label, metric_type, aggregation, format, need_compare, binding_status | P1 | CRUD on slots, unbound shown |
| FR-004 | System SHALL support DimensionSlot configuration with fields: label, hierarchy_level, role, binding_status | P1 | CRUD on dimension slots |
| FR-005 | System SHALL support FilterSlot configuration with fields: label, data_type, required, default_value, option_source, binding_status | P1 | CRUD on filter slots |
| FR-006 | System SHALL accept natural-language business caliber input (textarea) | P1 | User types NL, submits |
| FR-007 | System SHALL call LLM to parse NL → structured DSL with whitelisted ops only (include/exclude/attribution/dedup/time_range/grain) | P1 | LLM returns valid DSL |
| FR-008 | System SHALL require user to confirm DSL before progressing; MUST NOT transition to binding_confirmed without confirmation | P1 | DSL must be confirmed |
| FR-009 | System SHALL recommend semantic binding candidates from Metric Semantic Registry for each slot | P1 | Candidates shown per slot |
| FR-010 | System SHALL allow user to confirm each SemanticBinding | P1 | confirmed=true saved |
| FR-011 | System SHALL forbid preview if any required slot is unbound | P1 | Preview blocked with message |
| FR-012 | System SHALL generate a SemanticQueryPlan when all required bindings are confirmed | P1 | Plan JSON created |
| FR-013 | System SHALL compile SQL from SemanticQueryPlan via QueryCompiler | P1 | SQL traceable to plan |
| FR-014 | System SHALL forbid LLM from generating final executable SQL (constitution §四) | P1 | No LLM→SQL path exists |
| FR-015 | System SHALL execute preview queries against Doris execution engine | P1 | Doris returns data |
| FR-016 | System SHALL display TemplatePreview with table, SQL summary, plan summary, data sources, duration | P2 | Preview page renders |
| FR-017 | System SHALL record each preview execution as a QueryTask with plan_id, sql, status, duration, row_count, error | P1 | QueryTask persisted |
| FR-018 | System SHALL record execution log with data sources and operator | P1 | Logged per run |
| FR-019 | System SHALL transition status to `preview_failed` on error and display error reason | P1 | Error shown, status set |
| FR-020 | System SHALL support archiving a template (status → `archived`) | P2 | Archive action available |
| FR-021 | System SHALL validate DSL schema before allowing user confirmation (reject free SQL, table names, field names) | P1 | Schema validation blocks |
| FR-022 | System SHALL provide binding candidates sorted by confidence descending | P2 | Candidates sorted |
| FR-023 | System SHALL support the state machine: draft → semantic_binding_pending → binding_confirmed → preview_ready / preview_failed → archived | P1 | State transitions enforced |
| FR-024 | System SHALL reject SemanticQueryPlan generation when BusinessCaliber is not user-confirmed | P1 | Plan blocked |
| FR-025 | System SHALL scope all slot operations to a single template (no cross-template contamination) | P1 | Slot scoped by template_id |

### Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-001 | Security | User MUST NOT be able to input raw SQL; all queries go through QueryCompiler |
| NFR-002 | Security | DSL output by LLM MUST pass schema + enumeration + registry whitelist validation |
| NFR-003 | Security | Every preview execution SHALL record operator identity |
| NFR-004 | Traceability | Every preview SHALL record: template_id, SemanticQueryPlan, SQL, QueryTask, execution summary, data sources, operator, timestamp, error |
| NFR-005 | Performance | Template list API P95 < 1s |
| NFR-006 | Performance | Template detail API P95 < 1s |
| NFR-007 | Performance | SemanticQueryPlan generation P95 < 5s |
| NFR-008 | Performance | SQL compilation P95 < 2s |
| NFR-009 | Performance | Doris preview execution P95 < 30s |
| NFR-010 | Extensibility | Object model SHALL reserve fields/statuses for P1: governance review, template version, Excel/PDF export, advanced designer, run audit, scheduling |
| NFR-011 | Audit | Every state transition SHALL be logged with user, timestamp, and reason |
| NFR-012 | Error Handling | LLM parsing failures SHALL display human-readable error; system MUST NOT fall back to direct LLM-generated SQL |

### Key Entities

The following core objects define the Entry 3 data model:

- **ScenarioTemplate**: Analysis template with name, category, status,
  slots, calibers, bindings, preview references.
- **ScenarioCategory**: Pre-set category (8 types: revenue, churn,
  channel quality, product ordering, service quality, installation
  timeliness, complaint root cause, marketing effectiveness).
- **MetricSlot**: Indicator slot with label, type (atomic/derived),
  aggregation, format, compare-need, binding status.
- **DimensionSlot**: Dimension slot with label, hierarchy, role
  (row/grouping), binding status.
- **FilterSlot**: Filter condition with label, data type, default,
  required flag, option source, binding status.
- **BusinessCaliber**: Natural language description + parsed DSL
  (include/exclude/attribution/dedup/time_range/grain ops).
- **SemanticBinding**: Links a slot to a Metric Semantic Registry
  object (AtomicMetric, DerivedMetric, Modifier, Dimension, etc.).
- **SemanticQueryPlan**: Structured query plan (template_id,
  metric_slots, dimension_slots, filter_slots, caliber_rules,
  data_model_bindings, time_grain, group_by, filters, measures,
  lineage_preview).
- **QueryTask**: Execution task with plan_id, SQL, status, duration,
  row_count, error_message.
- **TemplatePreview**: Preview result with result_rows, sql_summary,
  plan_summary, data_sources, warnings.

### State Machine (P0)

```
draft → semantic_binding_pending → binding_confirmed
                                          ↓
                                   preview_ready ←→ preview_failed
                                          ↓
                                     archived
```

| State | Allowed Operations | Prohibited Operations |
|---|---|---|
| `draft` | Edit name/description/category/slots/caliber/DSL | Preview, generate plan, transition to binding_confirmed without DSL confirm |
| `semantic_binding_pending` | View binding candidates, confirm bindings | Preview, generate plan before all bindings confirmed |
| `binding_confirmed` | Generate SemanticQueryPlan, compile SQL, execute preview | Edit slot definitions (MUST go back to draft) |
| `preview_ready` | View preview table, regenerate plan, archive | Edit slots, edit caliber (MUST go back to draft) |
| `preview_failed` | View errors, modify bindings, retry preview | Publish, approve (not in P0 scope) |
| `archived` | View only | Any edit or execution |

### Page Requirements (P0)

Wizard-style workflow (no complex canvas):

1. **Template List Page** — 8 scenario category cards, table with
   name/category/creator/status/preview-time/action buttons
2. **New Template Page** — Form: name, category, description,
   time grain, default time range, default region
3. **Template Detail Page** — Overview with status pill, slot counts,
   binding state
4. **Slot Configuration Page** — Add/edit/delete Metric/Dimension/
   Filter slots; shows binding status per slot
5. **Business Caliber Page** — NL textarea + parsed DSL card +
   confirm button
6. **Semantic Binding Page** — For each slot: list of candidates
   (name, type, caliber, confidence) + confirm action
7. **Preview Page** — Simple table, SQL summary, plan summary,
   data sources, duration, warnings

Wizard flow:

```
Basic Info → Slot Config → Caliber → Binding → Plan → Preview
```

### API Requirements (High-Level)

| Endpoint | Method | Description |
|---|---|---|
| `/api/scenarios` | GET | List templates |
| `/api/scenarios` | POST | Create template |
| `/api/scenarios/{id}` | GET | Get template detail |
| `/api/scenarios/{id}` | PATCH | Update template basic info |
| `/api/scenarios/{id}/metrics` | POST | Create MetricSlot |
| `/api/scenarios/{id}/metrics/{mid}` | PUT/PATCH | Update MetricSlot |
| `/api/scenarios/{id}/metrics/{mid}` | DELETE | Delete MetricSlot |
| `/api/scenarios/{id}/dimensions` | POST | Create DimensionSlot |
| `/api/scenarios/{id}/dimensions/{did}` | PUT/PATCH | Update DimensionSlot |
| `/api/scenarios/{id}/dimensions/{did}` | DELETE | Delete DimensionSlot |
| `/api/scenarios/{id}/filters` | POST | Create FilterSlot |
| `/api/scenarios/{id}/filters/{fid}` | PUT/PATCH | Update FilterSlot |
| `/api/scenarios/{id}/filters/{fid}` | DELETE | Delete FilterSlot |
| `/api/scenarios/{id}/caliber/parse` | POST | Parse NL → DSL |
| `/api/scenarios/{id}/caliber/confirm` | POST | Confirm DSL |
| `/api/scenarios/{id}/bindings/recommend` | GET | Get binding candidates for all unbound slots |
| `/api/scenarios/{id}/bindings` | POST | Confirm a SemanticBinding |
| `/api/scenarios/{id}/plan` | POST | Generate SemanticQueryPlan |
| `/api/scenarios/{id}/compile` | POST | Compile plan to SQL |
| `/api/scenarios/{id}/preview` | POST | Execute preview |
| `/api/scenarios/{id}/preview` | GET | Get latest preview |
| `/api/scenarios/{id}/archive` | POST | Archive template |

---

## 4. Success Criteria

### Measurable Outcomes

| ID | Criterion | Measurement | Target |
|---|---|---|---|
| SC-001 | User can create a churn-analysis template with 2 metric slots, 1 dimension slot, 2 filter conditions | E2E test step count | ≤ 12 clicks |
| SC-002 | NL → DSL parse returns valid structured DSL for ≥ 80% of test inputs | Unit test pass rate | ≥ 80% |
| SC-003 | Semantic binding candidates cover ≥ 90% of slot types | Slot type coverage | ≥ 90% |
| SC-004 | Template list loads in under 2 seconds on 100-template dataset | Performance test | P95 < 2s |
| SC-005 | SemanticQueryPlan → SQL compilation succeeds with 100% of valid plans | Unit test pass rate | 100% |
| SC-006 | Preview execution records contain full audit trail (plan, SQL, hash, operator, timestamp) | Integration test assertion | 100% of runs |
| SC-007 | Unbound template preview is correctly blocked | E2E test | 100% blocked |
| SC-008 | Preview failure transitions correctly to `preview_failed` with error message | E2E test | 100% |

### Out of Scope (P0 Explicitly Excludes)

1. ❌ Complex Excel-level report designer
2. ❌ Multi-level headers (≥ 2 levels)
3. ❌ Merged cells
4. ❌ Dynamic row/column layouts
5. ❌ Subtotal / grand total complex layouts
6. ❌ Chart configuration (only 4 fixed chart types allowed)
7. ❌ Scheduled execution
8. ❌ Template subscription
9. ❌ Template collaboration
10. ❌ Template fork/copy
11. ❌ Full governance review & approval (statuses `review_pending`,
    `approved`, `published`, `rejected` deferred to P1)
12. ❌ Template version management
13. ❌ Cross-system federated queries
14. ❌ Business users creating official metrics
15. ❌ LLM directly generating SQL (constitution §四)
16. ❌ Temporary binding bypassing Metric Semantic Registry
17. ❌ Complex permission inheritance
18. ❌ Formal Excel/PDF export

---

## 5. Testing Strategy

### Unit Tests

| Area | Tests | Coverage |
|---|---|---|
| State machine (6 states × transitions) | ≥ 12 | Every valid + invalid path |
| DSL schema validation | ≥ 8 | Valid DSL, invalid DSL, empty, malicious |
| SemanticBinding validation | ≥ 6 | Confirm, revoke, invalid target |
| SemanticQueryPlan generation | ≥ 6 | Plan from valid bindings, missing bindings |
| QueryCompiler compilation | ≥ 6 | Valid plan → SQL, invalid plan → structured error |

### Integration Tests

| Scenario | Tests |
|---|---|
| Create template → configure slots → confirm DSL → confirm bindings (full flow) | 1 |
| Binding confirmed → generate plan → compile → preview (full flow) | 1 |
| Preview failure → preview_failed state → retry | 1 |
| Unbound template → preview blocked | 1 |
| Invalid DSL (contains table name / field name / SQL) → rejected | 1 |

### E2E Tests

At least **one** full end-to-end scenario:

```
Create churn analysis template
  → Configure 2 metric slots (churn count, churn rate)
  → Configure 1 dimension slot (city/district)
  → Configure 2 filter conditions (month, region)
  → Enter NL business caliber
  → AI parses to DSL
  → User confirms DSL
  → System recommends binding candidates
  → User confirms all bindings
  → System generates SemanticQueryPlan
  → QueryCompiler compiles SQL
  → Doris preview executes
  → Simple table rendered with results
```

---

## 6. Risks & Open Questions

| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| LLM parsing accuracy for NL→DSL < 80% | High — users won't trust the system | Medium | Provide manual DSL override; log failures to improve prompts |
| Doris down during preview | Medium — users see error instead of results | Low (local dev) | Show "Doris unavailable" banner with cached/SQL-only fallback |
| Binding candidate quality low (wrong metric linked) | High — leads to wrong results | Medium | Show multiple candidates sorted by confidence; require user confirm |
| Constitution hard rules bypassed during implementation | Critical — architecture drift | Low | Constitution Check gate in plan-template.md blocks non-compliant plans |
| P0 scope creep into P1 features (report designer / governance) | Medium — extends delivery time | Medium | Out-of-scope checklist enforced during sprint review |

### Open Questions

No open questions remain — all design decisions have been documented
in this specification or governed by the constitution.
