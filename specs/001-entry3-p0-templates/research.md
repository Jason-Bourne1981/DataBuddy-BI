# Research: Entry3-P0 场景化分析模板

**Decision Record**: All NEEDS CLARIFICATION resolved (0 markers in spec).

## Existing Module Compatibility

| Module | Sprint | Status | Reuse Strategy |
|---|---|---|---|
| CaliberRegistry | 1.8 | ✅ Reuse | Enhancement: add binding candidate query methods |
| LLM Gateway | 1.7 | ✅ Reuse | NL→DSL via existing Qwen route |
| Query Templates | 1.9 + 3.6 | ✅ Reuse | DESCRIBE template for preview SQL |
| SQL Validator | 3.7 | ✅ Reuse | No changes needed |
| Query Executor | 3.8 | ✅ Reuse | No changes needed |
| Doris Client | 1.4 | ✅ Reuse | No changes needed |
| Postgres Session | 1.3 | ✅ Reuse | No changes needed |
| Contract State Machine | 3.2 | ✅ Reuse | Reference implementation for scenario state machine |

## New Module Requirements

| Module | Reason | Notes |
|---|---|---|
| ScenarioTemplate ORM | New entity table | 6 new DB tables (templates, categories, slots, calibers, bindings, previews) |
| DS L Schema Validator | FR-021 | Whitelist: 6 ops only (include/exclude/attribution/dedup/time_range/grain) |
| NL→DSL Parser | FR-007 | Uses LLMGateway (Qwen primary), adds schema validation post-LLM |
| SemanticBinding Engine | FR-009 | CaliberRegistry enhancement: slot → candidates matching |
| SemanticQueryPlan Generator | FR-012 | Produces structured plan JSON, reusable by QueryCompiler |
| ScenarioStateMachine | FR-023 | 6 states, modeled after ContractStateMachine (Sprint 3.2) |
| ScenarioRepository | FR-002 | CRUD for templates + slots + bindings |

## Performance Estimate

| Flow | Backend | Frontend | LLM | Total |
|---|---|---|---|---|
| List templates | < 200ms | < 300ms | — | < 1s ✅ |
| Create template | < 200ms | < 200ms | — | < 1s ✅ |
| Parse NL→DSL | < 100ms | < 200ms | < 3s | < 4s ✅ |
| SemanticBinding (5 slots) | < 500ms | < 500ms | < 2s | < 5s ✅ |
| Plan generation | < 500ms | — | — | < 2s ✅ |
| Preview (Doris) | < 10s | < 2s | — | < 30s ✅ |

All P95 targets from spec NFR-005 through NFR-009 are achievable with
existing infrastructure.

## Decision: No New Infrastructure

As per Constitution §十三 (Reuse Over Rebuild), Entry 3 reuses:
- Query Engine (Sprint 1.9)
- SQL Validator (Sprint 3.7)
- Query Executor (Sprint 3.8)
- LLM Gateway (Sprint 1.7)
- Caliber Registry (Sprint 1.8)
- Postgres + Doris Clients (Sprint 1.3, 1.4)
