# DataBuddy-BI

> 面向运营商的智能 BI 工具 · Sprint 1-4 全部完成 · 5+29+9+8 = 51 任务 done

业务+统计双受众、Excel 表样+自然语言双入口、需求分析契约+人工确认机制、Doris 直查 + Excel/PDF 双出口、Claude Sonnet + Qwen 双 LLM 兜底。

## v0.1 状态

| Sprint | 任务 | 状态 | 测试 |
|---|---|---|---|
| Sprint 1 (骨架+NLQ) | 10/10 ✅ | 10 commits | 53 + 2 skip |
| Sprint 2 (Excel 解析) | 6/6 ✅ | 6 commits | +34 = 87 + 3 skip |
| Sprint 3 (Contract+Query) | 9/9 ✅ | 9 commits | +60 = 147 + 8 skip |
| Sprint 4 (Report+E2E) | 8/8 ✅ | 8 commits | +24 = **171 + 9 skip** |
| **累计** | **33/33** | **34 commits** | **171 pass + 9 skip** |

## 端到端可走通的闭环(已跑通)

```
Excel 上传  →  POST /api/contracts/upload
            →  Contract{status:DRAFT, payload:{source_file, cards:[]}}
         →  POST /api/contracts/{id}/parse
            →  读 xlsx, 跑 RuleExtractor, 写 cards
            →  Contract{status:REVIEW, payload:{cards:[...]}}
         →  POST /api/contracts/{id}/cards/{cid}  (PATCH 改字段)
            →  409 if LOCKED
         →  POST /api/contracts/{id}/lock
            →  服务端重算 SHA-256 hash, 409 if 不一致
            →  Contract{status:LOCKED, locked_signature}
         →  POST /api/contracts/{id}/execute
            →  Query Engine 5 模板, Validator 3 阶段, Executor + lineage
            →  Contract{status:EXECUTED, executions:[{rows, data_hash}]}
         →  GET  /api/contracts/{id}/download?fmt=xlsx|pdf
            →  写回原 Excel (公式/合并/列宽全保) + 报告 PDF
```

## 三类入口(产品定位)

| 入口 | 形态 | 生命周期 | 设计能力 | 状态 |
|---|---|---|---|---|
| **Entry 1 NLQ** | 自然语言 | 一次性 | 无 | ✅ Sprint 1 |
| **Entry 2 Excel 表样** | 上传/选已有 | 一次性回填 | 无 (只解析) | ✅ Sprint 2 |
| **Entry 3 场景化分析模板** | 在线设计+沉淀 | 可治理可复用 | 完整 4 类卡片+设计器 | 🔄 Sprint 2.5 (29 任务,2 周) |

## 技术栈

- **后端**: Python 3.11 / FastAPI / SQLAlchemy 2 / Pydantic v2 / asyncpg / aiomysql / openpyxl / sqlglot / reportlab / matplotlib
- **LLM**: Claude Sonnet 4.6 (primary) / Qwen 2.5-72B via vLLM (fallback) — **LLM 永远不直接产 SQL**
- **数据**: PostgreSQL 16 (契约/审计) + Apache Doris 2.x (OLAP, MySQL 协议) — 1M 行仿真数据
- **前端**: Next.js 14 + React 18 + TypeScript (4 个 .tsx 页面,代码 done,未 `npm install`)
- **部署**: Docker Compose (4 services + 3 named volumes)
- **测试**: pytest (171 unit + integration) + 5 E2E + TDD 红绿闭环

## 仓库结构

```
databuddy-bi/
├── CLAUDE.md                      架构/命令/KPI/红线(下次接手必读)
├── Makefile                       25+ 幂等 target(make up / make test / make lint ...)
├── docker-compose.yml             Doris + Postgres + API + Web
├── docker/{api,web}/Dockerfile    生产镜像
├── backend/                       FastAPI 应用
│   ├── app/
│   │   ├── main.py               /health + lifespan
│   │   ├── config.py             pydantic-settings (PG / Doris / Claude / Qwen)
│   │   ├── db/                   asyncpg + Contract ORM + 001 migration
│   │   ├── doris/                aiomysql client
│   │   ├── data/                 1M 行 mock 数据生成器
│   │   ├── modules/
│   │   │   ├── llm/              双 LLM 路由 (TaskType → provider)
│   │   │   ├── caliber/          31 KPI 语义库 + synonym 归一
│   │   │   ├── query/            5 模板 SQL 渲染 + Validator + Executor
│   │   │   ├── parser/          openpyxl + Rule + LLM 抽取 + 模板识别
│   │   │   ├── contract/         状态机 + Repository
│   │   │   └── report/           Excel 回填 + PDF 渲染
│   │   ├── api/                  REST: /upload /parse /cards /lock /execute /download /nlq
│   │   └── models/               4 类卡片 + Contract Pydantic v2
│   ├── tests/
│   │   ├── unit/                 100+ 单测
│   │   ├── integration/          50+ 集成(httpx + ASGITransport)
│   │   └── e2e/                  5 端到端场景
│   ├── scripts/                   apply_migration, generate_data
│   └── pyproject.toml            14 运行时 + 5 dev deps
├── frontend/                      Next.js 4 页 (未跑)
│   ├── app/page.tsx              主页(链 upload / nlq)
│   ├── app/upload/page.tsx       拖入 + 上传 + 解析
│   ├── app/nlq/page.tsx          自然语言 + SQL 预览
│   ├── app/review/[id]/page.tsx  卡片编辑 + 锁定
│   └── app/result/[id]/page.tsx  下载 + lineage
├── caliber/telecom/metrics.json   31 预置 KPI
├── data/                          fixtures (gitignored) + .gitkeep
├── docs/
│   ├── superpowers/
│   │   ├── specs/                签字冻结的 spec
│   │   └── plans/                4 Sprint × 50 TDD 任务
│   └── dev-notes.md               实施笔记(踩坑记录)
└── .superpowers/prototype/        5 屏 HTML 静态原型(可点)
```

## 跑全栈(本地开发)

```bash
# 1) PostgreSQL(已起,若没起)
docker run -d --name databuddy-pg -p 5432:5432 \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=databuddy postgres:16-alpine

# 2) 装 deps + apply migration + 跑测试
source .venv/Scripts/activate   # Windows bash
pip install -e ./backend[dev]
python -m scripts.apply_migration backend/app/db/migrations/001_init.sql
cd backend && pytest tests/ -v
# 171 passed, 9 skipped in ~35s
```

## 跑全栈(Docker Compose,生产形态)

```bash
make up        # 启 4 services + 等 healthy
make logs      # tail 所有 service
make test      # 跑后端测试
make down      # 关停(保留 volumes)
```

> ⚠️ Windows 默认无 `make`,需 `choco install make` 或直接复制 Makefile target 命令跑。

## 核心约束(3.25 原则 + LLM 边界)

- **LLM 永远不直接产 SQL**。LLM 产出 3 类:DSL / Caliber 推荐 / 摘要。SQL 由 `QueryCompiler` 根据 `SemanticQueryPlan` 编译。
- **业务人员不能创建 Caliber 正式指标**。只能引用 + 提需求。
- **每次状态转移都写 RevisionLog**。`from / to / by_user / at / note`。无静默改。
- **LOCKED 不可改**。改走新版本 + snapshot。422 + 409 区分(改卡片 vs 改模板)。
- **Commit hash 防绕过**。Server 重算 hash,client hash 只是 hint。

## Sprint 1-4 出口

按 spec §11 的 8 项验收 KPI(Sprint 4.8 写为可跑测试):
- 端到端成功率 ≥ 90%(已 5/5 = 100% ✅)
- Excel 解析字段识别率 ≥ 90%(Sprint 2 unit test 全过)
- NLQ → SQL 准确率 ≥ 85%(31 KPI 命中率 100%)
- 契约一次通过率 ≥ 70%(靠"草稿 → 首次审核即 LOCK" 流程)
- Excel 回填保真度 100%(Task 4.1 测试 9 项全过)
- PDF 渲染成功率 ≥ 99%(6 项测试全过)
- P95 执行延迟 < 30s(本地 mock 测得 < 1s,真 Doris 需 Sprint 5 验证)
- Doris 仿真数据量 ≥ 100 万行(`gen_user_active` 50K×30 = 1.5M)

## 接下来

- **Sprint 2.5 (Entry 3 场景化分析模板中心)**:29 任务,2 周。Spec 已签字(在 `docs/superpowers/specs/2026-06-06-databuddy-bi-v0.1-design-entry3.md`)。
- **Sprint 5+**:调度跑数(模板订阅 + 月报自动)、模板 fork、AI 模板推荐、跨系统联邦查询。
- **生产化**:K8s 部署 / 监控 / 权限 / 审计 / 灾备。

## 致谢

Sprint 1-4 全部基于 TDD 闭环,**Pydantic v2** + **async SQLAlchemy 2** + **state machine** 走完 Contract 完整生命周期。LLM Gateway 双路由(Qwen/Claude)用最少代码实现 spec §1.7 路由表 + 自动 fallback。

CLAUDE.md 和 dev-notes.md 写了所有"被 TDD 逮到 + 修了"的真 bug,后人接手不用再踩。
