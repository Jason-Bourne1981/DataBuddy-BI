---

description: "Task list for Entry3-P0 场景化分析模板 implementation"
---

# Tasks: Entry3-P0 场景化分析模板

**Input**: Design documents from `/specs/001-entry3-p0-templates/`

**Prerequisites**: plan.md, spec.md, data-model.md (required), contracts/, research.md, quickstart.md

**User Stories (from spec.md)**:
- US1 (P1): Create Scenario Template
- US2 (P1): Configure Metric/Dimension/Filter Slots
- US3 (P1): Define & Confirm Business Caliber (NL→DSL)
- US4 (P1): Confirm Semantic Binding
- US5 (P1): Generate Plan & Execute Preview
- US6 (P2): View Preview Results

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and Entity model setup

- [ ] T001 Create ScenarioTemplate ORM model + scenario_categories table in `backend/app/db/migrations/003_scenario.sql`
- [ ] T002 [P] Create MetricSlot, DimensionSlot, FilterSlot ORM models
- [ ] T003 [P] Create BusinessCaliber, SemanticBinding ORM models
- [ ] T004 [P] Create SemanticQueryPlan, QueryTask, TemplatePreview ORM models
- [ ] T005 Create seed data for 8 ScenarioCategories in `backend/scripts/seed_scenarios.py`
- [ ] T006 Create ScenarioRepository (CRUD: create/get/update/list/archive) in `backend/app/modules/scenario/repository.py`
- [ ] T007 [P] Create ScenarioStateMachine (6-state) in `backend/app/modules/scenario/state_machine.py`
- [ ] T008 Create migration runner for 003_scenario.sql in `backend/scripts/apply_migration.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [ ] T009 Create CaliberDSL schema validator (whitelist: include/exclude/attribution/dedup/time_range/grain) in `backend/app/modules/caliber/dsl.py`
- [ ] T010 Create NL→DSL parser (LLM Gateway wrapper) in `backend/app/modules/scenario/caliber_nl.py`
- [ ] T011 Create SemanticQueryPlan generator (plan from bindings) in `backend/app/modules/scenario/plan_generator.py`
- [ ] T012 Create ScenarioException and error handling framework in `backend/app/modules/scenario/exceptions.py`
- [ ] T013 Create API base router + Pydantic request/response models for scenarios in `backend/app/api/scenarios.py`

**Checkpoint**: Foundation ready - user story implementation can now begin

---

## Phase 3: User Story 1 - Create Scenario Template (Priority: P1) 🎯 MVP

**Goal**: User can create a template with name/category/description and see it in a list

**Independent Test**: POST /api/scenarios → 201 with status=draft; GET /api/scenarios → item in list

### Implementation for User Story 1

- [ ] T014 [US1] Implement POST /api/scenarios (create template) in `backend/app/api/scenarios.py`
- [ ] T015 [US1] Implement GET /api/scenarios (list with category/status filters) in `backend/app/api/scenarios.py`
- [ ] T016 [US1] Implement GET /api/scenarios/{id} (detail) in `backend/app/api/scenarios.py`
- [ ] T017 [P] [US1] Implement frontend template list page in `frontend/app/scenarios/page.tsx`
- [ ] T018 [P] [US1] Implement frontend new template form in `frontend/app/scenarios/new/page.tsx`
- [ ] T019 [US1] Implement frontend template detail page (overview tab) in `frontend/app/scenarios/[id]/page.tsx`

**Checkpoint**: User can create and browse templates

---

## Phase 4: User Story 2 - Configure Slots (Priority: P1)

**Goal**: User can add/edit/delete MetricSlots, DimensionSlots, FilterSlots

**Independent Test**: POST /api/scenarios/{id}/metrics → 200 with slot; DELETE → slot removed

### Implementation for User Story 2

- [ ] T020 [P] [US2] Implement CRUD for MetricSlots (POST/PUT/DELETE) in `backend/app/api/scenarios.py`
- [ ] T021 [P] [US2] Implement CRUD for DimensionSlots (POST/PUT/DELETE) in `backend/app/api/scenarios.py`
- [ ] T022 [P] [US2] Implement CRUD for FilterSlots (POST/PUT/DELETE) in `backend/app/api/scenarios.py`
- [ ] T023 [P] [US2] Implement frontend MetricSlotEditor component in `frontend/app/components/MetricSlotEditor.tsx`
- [ ] T024 [P] [US2] Implement frontend DimensionSlotEditor component in `frontend/app/components/DimensionSlotEditor.tsx`
- [ ] T025 [P] [US2] Implement frontend FilterSlotEditor component in `frontend/app/components/FilterSlotEditor.tsx`
- [ ] T026 [US2] Implement frontend slot configuration page (wizard step 2) in `frontend/app/scenarios/[id]/slots/page.tsx`

**Checkpoint**: User can configure all 3 slot types, see unbound status

---

## Phase 5: User Story 3 - Define Business Caliber (Priority: P1)

**Goal**: User enters NL 口径, system returns structured DSL, user confirms

**Independent Test**: POST /api/scenarios/{id}/caliber/parse → DSL with whitelisted ops

### Implementation for User Story 3

- [ ] T027 [US3] Implement POST /api/scenarios/{id}/caliber/parse in `backend/app/api/scenarios.py`
- [ ] T028 [US3] Implement POST /api/scenarios/{id}/caliber/confirm in `backend/app/api/scenarios.py`
- [ ] T029 [US3] Wire NL→DSL parser to LLM Gateway (Qwen route) in `backend/app/modules/scenario/caliber_nl.py`
- [ ] T030 [US3] Implement CaliberDSL schema validation (whitelist 6 ops) in `backend/app/modules/caliber/dsl.py`
- [ ] T031 [P] [US3] Implement frontend CaliberEditor (NL textarea + DSL card) in `frontend/app/components/CaliberEditor.tsx`
- [ ] T032 [US3] Implement frontend caliber page (wizard step 3) in `frontend/app/scenarios/[id]/caliber/page.tsx`

**Checkpoint**: User can input NL, see parsed DSL, confirm it; blocked if unconfirmed

---

## Phase 6: User Story 4 - Confirm Semantic Binding (Priority: P1)

**Goal**: System recommends binding candidates, user confirms each

**Independent Test**: GET /api/scenarios/{id}/bindings/candidates → ≥1 candidate per slot

### Implementation for User Story 4

- [ ] T033 [US4] Implement GET /api/scenarios/{id}/bindings/candidates in `backend/app/api/scenarios.py`
- [ ] T034 [US4] Implement POST /api/scenarios/{id}/bindings in `backend/app/api/scenarios.py`
- [ ] T035 [US4] Add binding candidate query methods to CaliberRegistry in `backend/app/modules/caliber/registry.py`
- [ ] T036 [P] [US4] Implement frontend BindingCandidate component in `frontend/app/components/BindingCandidate.tsx`
- [ ] T037 [US4] Implement frontend binding page (wizard step 4) in `frontend/app/scenarios/[id]/binding/page.tsx`

**Checkpoint**: All slots bound, status transitions to binding_confirmed

---

## Phase 7: User Story 5 - Generate Plan & Execute Preview (Priority: P1)

**Goal**: System generates SemanticQueryPlan, compiles SQL, executes against Doris

**Independent Test**: POST /api/scenarios/{id}/plan → plan JSON; POST /api/scenarios/{id}/preview → table data

### Implementation for User Story 5

- [ ] T038 [US5] Implement POST /api/scenarios/{id}/plan in `backend/app/api/scenarios.py`
- [ ] T039 [US5] Implement POST /api/scenarios/{id}/compile in `backend/app/api/scenarios.py`
- [ ] T040 [US5] Implement POST /api/scenarios/{id}/preview in `backend/app/api/scenarios.py`
- [ ] T041 [US5] Implement SemanticQueryPlan generator (bindings → plan) in `backend/app/modules/scenario/plan_generator.py`
- [ ] T042 [US5] Wire QueryCompiler (Sprint 1.9) for plan→SQL compilation in `backend/app/modules/query/generator.py`
- [ ] T043 [US5] Wire QueryExecutor (Sprint 3.8) for Doris execution in `backend/app/modules/query/executor.py`
- [ ] T044 [US5] Wire SQLValidator (Sprint 3.7) for compiled SQL validation in `backend/app/modules/query/validator.py`
- [ ] T045 [US5] Implement preview orchestration (plan→compile→execute→record) in `backend/app/modules/scenario/preview.py`
- [ ] T046 [US5] Implement state transitions: binding_confirmed → preview_ready / preview_failed in `backend/app/modules/scenario/state_machine.py`

**Checkpoint**: Preview executes, status transitions correctly

---

## Phase 8: User Story 6 - View Preview Results (Priority: P2)

**Goal**: User sees preview table, SQL/plan summaries, data sources, warnings

**Independent Test**: GET /api/scenarios/{id}/preview → full TemplatePreview JSON

### Implementation for User Story 6

- [ ] T047 [US6] Implement GET /api/scenarios/{id}/preview (latest) in `backend/app/api/scenarios.py`
- [ ] T048 [US6] Implement frontend PreviewTable component in `frontend/app/components/PreviewTable.tsx`
- [ ] T049 [US6] Implement frontend preview page (wizard step 5) in `frontend/app/scenarios/[id]/preview/page.tsx`
- [ ] T050 [US6] Implement frontend ScenarioCard component (for list page) in `frontend/app/components/ScenarioCard.tsx`

**Checkpoint**: Full E2E flow complete - preview display with all metadata

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Validation, testing, edge cases

- [ ] T051 [P] Write unit tests: ScenarioStateMachine (6 states × transitions) in `backend/tests/unit/test_scenario_state_machine.py`
- [ ] T052 [P] Write unit tests: CaliberDSL schema validation in `backend/tests/unit/test_caliber_dsl.py`
- [ ] T053 [P] Write unit tests: SemanticQueryPlan generation in `backend/tests/unit/test_plan_generator.py`
- [ ] T054 [P] Write unit tests: ScenarioRepository CRUD in `backend/tests/unit/test_scenario_repo.py`
- [ ] T055 Write integration tests: Full lifecycle (create→slots→caliber→bind→plan→preview) in `backend/tests/integration/test_scenario_lifecycle.py`
- [ ] T056 Write integration tests: Edge cases (unbound blocked, invalid DSL, double-confirm) in `backend/tests/integration/test_scenario_edge_cases.py`
- [ ] T057 [P] Write backend-style E2E via httpx: Full P0 flow in `backend/tests/e2e/test_scenario_p0.py`
- [ ] T058 Add scenario nav to frontend home page in `frontend/app/page.tsx`
- [ ] T059 Update CLAUDE.md with Entry3-P0 module map
- [ ] T060 Clean up: validate 0 regressions on Sprint 1-4 tests

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 - BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Phase 2 - Template CRUD
- **US2 (Phase 4)**: Depends on US1 (template must exist to add slots)
- **US3 (Phase 5)**: Depends on US1 (template must exist), no slot dependency
- **US4 (Phase 6)**: Depends on US2 + US3 (slots + caliber must exist to bind)
- **US5 (Phase 7)**: Depends on US4 (bindings must be confirmed)
- **US6 (Phase 8)**: Depends on US5 (preview must execute)

### User Story Dependencies

- **US1 (P1)**: Can start after Foundational - No dependencies on other stories
- **US2 (P1)**: Depends on US1 - Slots need template
- **US3 (P1)**: Depends on US1 - Caliber needs template only
- **US4 (P1)**: Depends on US2 + US3 - Need slots + caliber to bind
- **US5 (P1)**: Depends on US4 - Need confirmed bindings
- **US6 (P2)**: Depends on US5 - Need preview results to display

### Parallel Opportunities

- T001-T008 (Phase 1): All [P] tasks can run in parallel
- T009, T010, T011 (Phase 2): Can be parallelized
- T017, T018 (US1 frontend): Can be parallelized with backend tasks
- T020, T021, T022 (US2 backend): Independent, can run in parallel
- T023, T024, T025 (US2 frontend): Independent, can run in parallel
- T031 (US3 frontend): Can run in parallel with US3 backend
- T036 (US4 frontend): Can run in parallel with US4 backend
- T048-T050 (US6 frontend): Can be parallelized
- T051-T054 (Tests): All [P] tests can run in parallel

---

## Implementation Strategy

### MVP First (US1-US5, P1 only)

1. Complete Phase 1: Setup (T001-T008)
2. Complete Phase 2: Foundational (T009-T013)
3. Complete Phase 3: US1 (T014-T019) → Template CRUD done
4. Complete Phase 4: US2 (T020-T026) → Slots done
5. Complete Phase 5: US3 (T027-T032) → NL→DSL done
6. Complete Phase 6: US4 (T033-T037) → Binding done
7. Complete Phase 7: US5 (T038-T046) → Plan + Preview done
8. **MVP complete**: Full E2E "create→preview" flow works

### Incremental Delivery

1. US1 + US2 → User can create template with configured slots
2. US3 → User can define and confirm DSL
3. US4 → User can bind slots to registry
4. US5 → User can execute preview
5. US6 → (P2) User can view detailed preview

### Parallel Team Strategy

With one developer: Sequential (US1 → US2 → US3 → US4 → US5 → US6)
With two developers:
- Dev A: Backend (Phases 1-8 sequential)
- Dev B: Frontend (can start T017 T018 after Phase 2, then follow same story order)

---

## Summary

| Phase | Story | Tasks | Parallel | Dependent On |
|---|---|---|---|---|
| 1 | Setup | T001-T008 | 4 [P] | None |
| 2 | Foundational | T009-T013 | 2 [P] | Phase 1 |
| 3 | US1 (P1) | T014-T019 | 2 [P] | Phase 2 |
| 4 | US2 (P1) | T020-T026 | 6 [P] | US1 |
| 5 | US3 (P1) | T027-T032 | 1 [P] | US1 |
| 6 | US4 (P1) | T033-T037 | 1 [P] | US2+US3 |
| 7 | US5 (P1) | T038-T046 | 0 | US4 |
| 8 | US6 (P2) | T047-T050 | 0 | US5 |
| 9 | Polish | T051-T060 | 4 [P] | All |

**Total**: 60 tasks | **MVP**: 46 tasks (US1-US5) | **P2**: 4 tasks (US6) | **Polish**: 10 tasks
