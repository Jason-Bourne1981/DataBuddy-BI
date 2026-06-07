# Implementation Plan: Entry3-P0 场景化分析模板

**Branch**: `entry3-p0-templates` | **Date**: 2026-06-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-entry3-p0-templates/spec.md`

---

## Summary

Entry3-P0 validates the "scenario analysis template" pipeline: business scenario
→ template definition → slot configuration → NL business caliber → DSL →
semantic binding → SemanticQueryPlan → QueryCompiler → SQL → Doris execution →
simple table preview. It does NOT implement a full report designer, governance
review, or template versioning (deferred to P1/P2).

The feature reuses existing Sprint 1-4 infrastructure (LLM Gateway, Caliber
Library, Doris Client, Query Executor, SQL Validator, Postgres) — no new
parallel stacks are built.

## Technical Context

| Field | Value |
|---|---|
| **Language/Version** | Python 3.11 + FastAPI (backend), Next.js 14 (frontend) |
| **Primary Dependencies** | Pydantic v2, SQLAlchemy 2, aiomysql, openpyxl, sqlglot |
| **Storage** | PostgreSQL 16 (templates, slots, bindings, previews) |
| **Testing** | pytest (unit + integration), httpx (E2E) |
| **Target Platform** | Linux server, Docker Compose (Windows development) |
| **Project Type** | Web application (backend API + React frontend) |
| **Performance Goals** | List P95 < 1s, Plan gen P95 < 5s, SQL compile P95 < 2s, Doris P95 < 30s |
| **Constraints** | See Constitution Check below — 5 hard rules |
| **Scale/Scope** | P0 thin slice: 8 pre-set categories, 6-state machine, 25 endpoints, 10 entities |

All technical unknowns are resolved in the feature spec. No NEEDS CLARIFICATION
markers remain.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**5 Hard Rules (from `.specify/memory/constitution.md` v0.1.0):**

1. **Semantics-First (§三)** — ✅ Spec FR-012/FR-013: SemanticQueryPlan
   generation → QueryCompiler → SQL. No shortcuts.
2. **SQL-Compiler-Only (§四)** — ✅ Spec FR-014: "System SHALL forbid LLM from
   generating final executable SQL." QueryCompiler is sole SQL source.
3. **Caliber-Bound (§五)** — ✅ Spec FR-009/FR-010: All slots bind via Metric
   Semantic Registry. FR-021: DSL forbids raw SQL.
4. **Caliber-DSL-Whitelisted (§六)** — ✅ Spec FR-007/FR-008: LLM outputs
   whitelisted DSL ops only (include/exclude/attribution/dedup/time_range/grain).
   User MUST confirm before proceeding.
5. **Audit-Trail-Required (§十一)** — ✅ Spec NFR-004/FR-017: Every preview
   records plan, SQL, data hash, operator, timestamp.

**Result**: ✅ PASS — all gates cleared. No complexity tracking needed.

---

## Project Structure

### Documentation (this feature)

```text
specs/001-entry3-p0-templates/
├── spec.md              # Feature specification (/speckit-specify output)
├── plan.md              # This file (/speckit-plan output)
├── research.md          # Phase 0 output (NEEDS CLARIFICATION resolved)
├── data-model.md        # Phase 1 output (entity definitions + relationships)
├── quickstart.md        # Phase 1 output (validation guide)
├── contracts/           # Phase 1 output (API contract files)
│   ├── template-crud.md
│   ├── slot-config.md
│   ├── caliber-bind.md
│   └── preview-exec.md
└── checklists/
    └── requirements.md  # Quality checklist
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── models/
│   │   ├── cards.py          # Sprint 3 — 4 card types (unchanged)
│   │   ├── scenario.py       # NEW — ScenarioTemplate + 10 entity models
│   │   └── contract.py       # Sprint 3 — Contract (unchanged)
│   ├── modules/
│   │   ├── caliber/
│   │   │   ├── registry.py   # Sprint 1 — CaliberRegistry (enhanced for binding)
│   │   │   └── dsl.py        # NEW — DSL schema + whitelist validator
│   │   ├── scenario/         # NEW — Scenario module
│   │   │   ├── repository.py # CRUD for templates + slots + bindings
│   │   │   ├── state_machine.py  # 6-state machine (draft → archived)
│   │   │   ├── plan_generator.py # SemanticQueryPlan generation
│   │   │   ├── preview.py    # Preview execution orchestrator
│   │   │   └── caliber_nl.py # NL → DSL via LLM Gateway
│   │   └── query/
│   │       ├── generator.py  # Sprint 1 — reused for preview
│   │       ├── validator.py  # Sprint 3 — reused for SQL validation
│   │       └── executor.py   # Sprint 3 — reused for Doris execution
│   └── api/
│       └── scenarios.py      # NEW — all Entry 3 endpoints
├── tests/
│   ├── unit/
│   │   ├── test_scenario_state_machine.py
│   │   ├── test_caliber_dsl.py
│   │   ├── test_semantic_binding.py
│   │   ├── test_plan_generator.py
│   │   └── test_scenario_repo.py
│   ├── integration/
│   │   └── test_scenario_lifecycle.py
│   └── e2e/
│       └── test_scenario_p0.py

frontend/
├── app/
│   ├── scenarios/
│   │   ├── page.tsx          # Template list page
│   │   ├── new/page.tsx      # New template wizard
│   │   └── [id]/
│   │       ├── page.tsx      # Template detail (overview tab)
│   │       ├── slots/page.tsx    # Slot configuration page
│   │       ├── caliber/page.tsx  # NL caliber + DSL confirm
│   │       ├── binding/page.tsx  # Semantic binding candidates
│   │       └── preview/page.tsx  # Preview results
│   └── components/
│       ├── ScenarioCard.tsx
│       ├── MetricSlotEditor.tsx
│       ├── DimensionSlotEditor.tsx
│       ├── FilterSlotEditor.tsx
│       ├── CaliberCard.tsx
│       ├── BindingCandidate.tsx
│       └── PreviewTable.tsx
```

## Phase 0: Research

Since the feature spec contains zero [NEEDS CLARIFICATION] markers, Phase 0
is consolidated to validating existing module compatibility and confirming
no new infrastructure is needed.

**Decision**: All unknowns resolved. See `research.md`.

## Phase 1: Design Artifacts

Generated artifacts:
- `data-model.md` — 10 entity definitions, field listing, relationships, invariants
- `contracts/` — 4 contract files covering the 25 API endpoints
- `quickstart.md` — validation guide for running the full E2E flow

## Complexity Tracking

No complexity violations — all constitution gates are clean, no architectural
exceptions needed.
