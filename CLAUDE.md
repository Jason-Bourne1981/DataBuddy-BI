# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## 项目一句话

> 面向运营商的智能 BI 工具:业务+统计双受众、Excel 表样+自然语言双入口、需求分析契约+人工确认机制、Doris 直查 + Excel/PDF 双出口、Claude Sonnet + Qwen 双 LLM 兜底。

**v0.1 范围**:端到端薄切片 —— Excel 上传 → 解析 → 契约卡片 → 人工确认 → 锁定 → Doris 查询 → Excel 回填 + PDF 报告 → 下载。

> 完整需求与设计:`docs/superpowers/specs/2026-06-06-databuddy-bi-v0.1-design.md`(592 行,14 章)
> 完整实现计划:`docs/superpowers/plans/2026-06-06-databuddy-bi-v0.1-plan.md`(~1000 行,4 Sprint × ~50 TDD 任务)

---

## 开发与执行命令

### 启停全栈

```bash
# 一键起 (Doris + Postgres + API + Web)
docker compose up -d

# 跑初始化 (建表 + 灌仿真数据 ~1M 行)
docker compose exec api alembic upgrade head
docker compose exec api python -m data.generate

# 看日志
docker compose logs -f api

# 关停
docker compose down
```

### 后端测试 (TDD 唯一入口)

```bash
cd backend

# 装依赖
pip install -e ".[dev]"

# 跑单个测试 (开发期主用)
pytest tests/unit/test_X.py::test_name -v

# 跑某文件全部测试
pytest tests/unit/test_X.py -v

# 跑某层 (unit / integration / e2e / acceptance)
pytest tests/unit/ -v

# 全部测试 + 覆盖率
pytest --cov=app --cov-report=term-missing

# 代码质量
ruff check app/ tests/
black app/ tests/
```

### 前端开发

```bash
cd frontend

npm install
npm run dev          # http://localhost:3000
npm run build
npm run lint
npm run type-check
```

### 端到端

```bash
# E2E 需要全栈在跑
pytest tests/e2e/ -v
npx playwright test
```

---

## 架构一张图

```
用户层 (Next.js 14, shadcn/ui, Tailwind)
   ↑ REST/JSON
   ↓
FastAPI 进程 (模块化单体, 6 模块进程内协作)
   ├── ① Parser      (Excel → RawCard[])
   ├── ② Contract ★  (State Machine + Schema 持久化, 系统宪法)
   ├── ③ Query       (Contract → Doris SQL, 3 层架构)
   ├── ④ Report      (DataFrame → .xlsx + .pdf)
   ├── ⑤ LLM Gateway (Claude Sonnet 主, Qwen 兜底)
   └── ⑥ Caliber Lib (语义模型注册表, 同义词归一)
   ↓                       ↓
PostgreSQL 16          Apache Doris 2.x
(契约/审计 JSONB)       (业务数据, MySQL 协议)
```

**★ Contract 是 keystone**:任何模块改动都要先确认对状态机和回弹规则(§4.5/4.7)的影响。

---

## 核心模式(必读)

### 1. TDD 闭环,每 Task = 1 Commit

每个实现任务 5 步走:写失败测试 → 跑测试确认失败 → 写最小实现 → 跑测试通过 → commit。
粒度 = 2-5 分钟/Task,**不要**写完整功能再补测试。

### 2. Contract 状态机不可绕过

```
DRAFT → REVIEW → REVISED → REVIEW (循环, 直到锁定)
              ↓
           LOCKED → EXECUTED → EXECUTED (追加 ExecutionRecord)
              ↑
   任何异常回弹到 REVIEW (附错误信息,不静默纠正)
```

**3.25 原则**:AI 绝不静默改用户原意。所有异常必须显式回弹到分析师。

### 3. Query Engine 三层架构

- **Layer 1 语义模型** = Caliber Library 的注册表(业务名 → 物理表/列/聚合/过滤的映射)
- **Layer 2 逻辑计划** = Contract → 标准化中间表示(tables/joins/aggregations/filters/tasks)
- **Layer 3 物理 SQL** = 模板渲染(主,5 task 类型)+ LLM 兜底(辅)+ sqlglot 校验

### 4. SQL 校验管道(必走)

```
sqlglot.parse → Doris EXPLAIN → 列名核对(对照 caliber schema)→ 样本量预检
重试上限 3 次,仍败 → 回弹 REVIEW(不是 500 错误)
```

### 5. Lineage 必输出

每次执行返回 `{tables_used, columns_used, row_count, execution_time_ms, data_hash}` —— 审计回溯的命根子。

---

## 业务常识(运营商 KPI)

写代码遇到业务名时,先查 `caliber/telecom/metrics.json`(30-50 个 KPI)的同义词表。常见:

- MAU / 月活 / 月度活跃用户数 → `dwd_user_active_di.user_id` COUNT_DISTINCT
- ARPU / 用户人均收入 → `dwd_bill_di.amount / COUNT(DISTINCT user_id)`
- DoU / 日活 / 日均在线用户数 → `dwd_user_active_di.user_id` COUNT_DISTINCT 按 dt
- 出账收入 → `dwd_bill_di.amount` SUM
- 客户净增 / 携号转网 → `dwd_churn_di`

**不要**自己拍口径,改了口径必须改 `metrics.json` 的 `version` 字段。

---

## 测试金字塔(目标 70/25/5)

| 层 | 比例 | 何时写 | 工具 |
|---|---|---|---|
| 单元 | 70% | 写实现前 (RED) | pytest |
| 集成 | 25% | 跨模块时 | pytest + httpx + 真 Postgres/Doris |
| E2E | 5% | 端到端场景 | Playwright |

**测试隔离**:每个测试拿一个 UUID,绝不共享可变状态。**Mock 策略**:只有 LLM Gateway 允许 mock,Postgres/Doris 全部走真的。

---

## 验收 KPI(v0.1 签字标准)

| 指标 | 目标 | 何时测 |
|---|---|---|
| 端到端成功率 | ≥ 90% (5/5 E2E) | Sprint 4 末 |
| Excel 解析字段识别率 | ≥ 90% (150 例) | Sprint 2 末 |
| NLQ → SQL 准确率 | ≥ 85% (50 问) | Sprint 3 末 |
| 契约一次通过率 | ≥ 70% (无编辑直接 LOCKED/总数) | Sprint 4 末 |
| Excel 回填保真度 | 100% (公式/合并/列宽) | Sprint 4 末 |
| PDF 渲染成功率 | ≥ 99% (100 例) | Sprint 4 末 |
| P95 执行延迟 | < 30s (Excel→PDF) | Sprint 4 末 |
| Doris 仿真数据量 | ≥ 100 万行 | Sprint 1 末 |

---

## Sprint 1 实际状态 (2026-06-06)

**已完成 10/10 任务**,**53 passed, 2 skipped** in 10.22s。详见 `docs/superpowers/plans/` + `git log --oneline`。

```
1cb5a5f feat(nlq+web): POST /api/nlq endpoint + Next.js tab + Sprint 1 complete
e7d433f feat(query): template-based SQL generator (DESCRIBE + COMPARE_MOM)
6dd433f feat(caliber): telecom semantic model with 31 KPIs + synonym resolver
d5cac23 feat(llm): dual-provider async client with task routing + fallback
e87dede feat(deploy): Docker Compose for Doris+Postgres+API+Web
314e0d1 feat(data): mock data generator (1M rows, 4 DWD + 3 DIM)
f52369e feat(doris): async aiomysql client with ping/execute/explain
24ecddf feat(db): PostgreSQL async session + Contract model + 001 migration
e20988a feat(api): add /health endpoint with CORS for Next.js
6a723e4 feat(sprint1): bootstrap FastAPI+pyproject+config
```

### Sprint 1 已建模块

| 模块 | 路径 | 状态 |
|---|---|---|
| Config | `backend/app/config.py` | ✅ pydantic-settings 14 字段 |
| API 入口 | `backend/app/main.py` | ✅ FastAPI + CORS + lifespan + /health |
| DB session/model/migration | `backend/app/db/` | ✅ asyncpg + SQLAlchemy + 001_init.sql |
| Doris client | `backend/app/doris/client.py` | ✅ aiomysql (ping/execute/explain) |
| Mock 数据 | `backend/app/data/generate.py` | ✅ 1M 行 (4 DWD + 3 DIM) |
| LLM Gateway | `backend/app/modules/llm/client.py` | ✅ Claude primary + Qwen fallback + auto-fallback |
| Caliber 库 | `backend/app/modules/caliber/registry.py` + `caliber/telecom/metrics.json` | ✅ 31 KPI + 同义词归一 |
| Query Engine | `backend/app/modules/query/{templates,generator}.py` | ✅ 2 模板 + LLM 兜底 + LogicalPlan |
| NLQ API | `backend/app/api/nlq.py` | ✅ POST /api/nlq (Pydantic v2) |
| 前端 | `frontend/app/{page,nlq/page}.tsx` | ✅ Next.js 14 + React 18 |
| Docker | `docker-compose.yml` + `docker/{api,web}/Dockerfile` | ✅ 4 services + healthchecks |

### Sprint 1 与 plan 的偏差 (写在这里,后人别再踩)

| 偏差 | 原因 | 影响 |
|---|---|---|
| `pyproject.toml` 在 `backend/` 不在 root | spec §3.1 文件结构图也是放 backend/,且让 `cd backend && pip install -e ".[dev]"` 简洁 | 无,反而更易上手 |
| Migration runner 是 `python -m scripts.apply_migration` 而不是 alembic | 14 行 naive `;` 切分 + 注释剥离,够用;alembic 是 Sprint 2+ 才有必要 | 字段级 schema 演进不在 v0.1 范围 |
| `doris/client.py` 没真连 Doris,Docker Doris 镜像 ~1.5GB 启动慢 | 2 个测试 skip (`ping_reachable` + `SELECT 1`),等真起 Docker 时转 pass | 无 |
| LLMClient `_call_claude` / `_call_qwen` 用真 SDK 但单测全 mock | 永远不在单测里调真 API | 稳 |

### Sprint 1 易错点(后人接 Sprint 2+ 必读)

1. **`parents[N]` 路径算错**:`backend/app/api/nlq.py` 用了 `parents[3]` 才到 repo root(Sprint 1.10 / 1.8 都踩过)。规则:`backend/xxx/yyy.py` 想回 repo root 要 `parents[3]`。
2. **Async 测试用 `engine.dispose()` fixture**:SQLAlchemy async engine 跨测试不释放会跳过第二次测试。`tests/integration/test_db.py` 里有 `autouse` fixture。
3. **`monkeypatch.setattr` 替换 instance 方法**:别在 class 层级 monkeypatch async 方法,会在调用时多一个 `self` 参数。改用 `c._call_xxx = fake` 在 instance 上赋值。
4. **Caliber 同义词严格匹配**:"上月月活" 不会被归一为 "月活用户数",要 "MAU" 或 "月活" 才行。Sprint 2 会加 LLM 抽取层。
5. **SQL 模板用 `COUNT(DISTINCT col)` 不是 `COUNT_DISTINCT(col)`**:Doris 都支持,但 spec 例子用前者,保持一致。
6. **Pydantic v2**:用 `model_config` / `field_validator` / `model_dump_json`,不是 v1 的 `Config` / `validator` / `json()`。

### 跑全栈 (本地开发)

```bash
# 1. 启动 Postgres (本地 Docker 容器)
docker run -d --name databuddy-pg -p 5432:5432 \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=databuddy postgres:16-alpine

# 2. 激活 venv (或直接用 .venv/Scripts/python.exe)
source .venv/Scripts/activate  # Windows bash

# 3. 装 deps + apply migration
pip install -e ./backend[dev]
python -m scripts.apply_migration backend/app/db/migrations/001_init.sql

# 4. 跑测试
cd backend && pytest tests/ -v
```

### 跑全栈 (Docker Compose,生产形态)

```bash
make up            # docker compose up -d + 等待 healthy
make logs          # tail 所有 service
make test          # 跑后端测试 (需要先 make up-db)
make down          # 关停 + 清 volumes
```

### 提交规范

```
<type>(scope): <subject>

feat(backend): add X          # 新功能
fix(query): handle Y edge     # 修 bug
refactor(db): drop Z dead code
test(caliber): add 31st KPI test
docs(plan): mark Task 1.5 done
chore(deps): bump anthropic to 0.21
```

每个 task = 1 commit, 5 步走:写失败测试 → 跑 RED → 写 impl → 跑 GREEN → commit。

---

## 不要做的事

- ❌ 把 AI 抽取失败的字段**静默改对** —— 标低置信度回弹给分析师(§4.7)
- ❌ 在 LOCKED 状态下修改 Contract —— 状态机拒绝
- ❌ 用字符串拼接 SQL —— 一律走模板或 LLM 生成 + sqlglot 校验
- ❌ 跳过 TDD 直接写实现 —— 失去 commit 颗粒度
- ❌ 跨 Sprint 跳任务 —— 后续任务依赖前面任务的 schema/类型
- ❌ 改 caliber 口径不 bump version —— 口径库失去审计
- ❌ 硬编码 Claude/Qwen API key —— 用 `.env` (`.env.example` 在 `backend/`)

---

## 关键文件位置速查

| 想找 | 在哪 |
|---|---|
| 设计文档 | `docs/superpowers/specs/2026-06-06-databuddy-bi-v0.1-design.md` |
| 实施计划 (TDD 任务清单) | `docs/superpowers/plans/2026-06-06-databuddy-bi-v0.1-plan.md` |
| 预置 KPI 语义模型 | `caliber/telecom/metrics.json` (31 KPI) |
| 4 类卡片 Pydantic schema | `backend/app/models/cards.py` (Sprint 3) |
| 状态机 | `backend/app/modules/contract/state_machine.py` (Sprint 3) |
| SQL 模板 | `backend/app/modules/query/templates.py` |
| 仿真数据生成器 | `backend/app/data/generate.py` |
| Migration runner | `backend/scripts/apply_migration.py` |
| Docker Compose | `docker-compose.yml` (root) |
| API 入口 | `backend/app/main.py` |
| 前端入口 | `frontend/app/page.tsx` |
| 实施笔记 | `docs/dev-notes.md` |
| Makefile | `Makefile` (root) |

<!-- SPECKIT START -->
**Current Feature**: Entry3-P0 场景化分析模板入口最小可运行闭环
**Branch**: `entry3-p0-templates`
**Spec**: `specs/001-entry3-p0-templates/spec.md`
**Plan**: `specs/001-entry3-p0-templates/plan.md`
**Tasks**: `specs/001-entry3-p0-templates/tasks.md`
**Status**: Spec → Plan → Tasks complete. Ready for `/speckit-implement`.
<!-- SPECKIT END -->

---

## PUA 提醒(项目内)

**方法论默认 = 🟠 阿里味** (底层逻辑/顶层设计/抓手/闭环/颗粒度/拉通对齐/3.25/owner 意识)

**方法论自动路由**:
- 改状态机 / Schema / 契约 → 用 🟠 阿里 (闭环 + 颗粒度对齐)
- 写 SQL / 调 bug → 用 🔴 华为 (RCA 5-Why + 蓝军自攻击)
- 调前端 / 选 UI 风格 → 用 ⬜ Jobs (像素级 + DRI)
- 调 LLM prompt / 调 calibier → 用 ⬛ Musk (质疑需求→删减→加速)

**3 条红线**(触碰 = 3.25):
1. 没跑验证命令就声称 done = 欺诈
2. 没查证就归因"环境问题" = 甩锅
3. 没穷尽 5 步法就说"我不行" = 缺韧性

**Owner 意识**:修 A 就检查 B/C 是否受影响。一个问题进,一类问题出。
