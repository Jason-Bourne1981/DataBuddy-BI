# DataBuddy-BI v0.1 设计文档

| 字段 | 值 |
|---|---|
| 项目代号 | DataBuddy-BI |
| 版本 | v0.1 (薄切片) |
| 创建日期 | 2026-06-06 |
| 状态 | 待签字 |
| 编写 | Claude (brainstorming skill) |
| 复核人 | (待签字) |
| 关联研究 | `research/ai-analyst.json`, `research/talk-to-data.json` |
| 目标对齐 | 对标/超越 Promethium AI Insights Fabric |

---

## 0. 一句话定位

> **一个面向运营商的智能 BI 工具，特色是：业务+统计双受众、Excel 表样+自然语言双入口、需求分析契约+人工确认机制、Doris 直查 + Excel/PDF 双出口、Claude Sonnet + Qwen 双 LLM 兜底。**

---

## 1. 范围与边界

### 1.1 v0.1 在做（薄切片）

```
Excel 上传 → 解析 → 需求契约卡片 → 人工确认 → 锁定
   → Doris 查询 → Excel 回填 (原样式) + PDF 报告 → 下载
```

### 1.2 v0.1 不做（推到 v2）

| v0.1 不做 | v2 计划 | 备注 |
|---|---|---|
| 跨源联邦查询（多 Doris 实例） | ✅ | v0.1 单一 Doris 集群 |
| T 检验 / 方差 / 回归 | ✅ | v0.1 只做描述+同环比 |
| Python 沙箱 | ✅ | v0.1 SQL 内计算 |
| Insights Context Graph（图数据库）| ✅ | v0.1 轻量 JSON+向量 |
| 多租户 SaaS | ✅ | v0.1 私有部署 |
| 钉钉/飞书推送 | ✅ | v0.1 手动下载 |
| 实时数据接入 | ✅ | v0.1 T+1 离线 |

---

## 2. 关键决策记录

| # | 决策 | 选项 | 选择 | 理由 |
|---|---|---|---|---|
| 1 | 范围 | 端到端薄切片 / 契约+卡片层 / 全平台 / Sprint1 骨架 | **端到端薄切片** | 颗粒度最小、可签字、4 周出 v0.1 |
| 2 | 演示场景 | 零售 / 互联网产品 / 金融 / 运营商 | **运营商 KPI** | 口径重、报表多、出口杂 |
| 3 | 数据源 | Postgres / PGS+文件 / PGS+MySQL / DuckDB | **Apache Doris** | 国产 OLAP、MySQL 协议、信创友好 |
| 4 | Excel 输入 | 预置模板 / 双模 / 自由 / 仅指标卡 | **指标卡+报表回填双模** | 双模 = 杀手锏 |
| 5 | 契约后动作 | Excel 回填 / 网页 / Excel+PDF / Excel+IM | **Excel 回填+PDF 报告** | 硬闭环 |
| 6 | LLM | Claude / 单一 / 多模型 / 全本地 | **Claude Sonnet 主+Qwen 兜底** | 成本+质量+扩展平衡 |
| 7 | 统计深度 | 纯描述 / 描述+同环比 / +回归 / +自动方法 | **描述+同环比** | 80% 业务覆盖、不上沙箱 |
| 8 | 部署 | Docker Compose / K8s / SaaS / 裸机 | **Docker Compose** | 私有化能签 |
| 9 | 架构 | 模块化单体 / 微服务 / 前后端一体 | **模块化单体** | 4-5 周出 v0.1、可演进 |

---

## 3. 系统架构

### 3.1 顶层图

```
┌──────────────────────────────────────────────────────────┐
│                   用户层 (Web/Next.js)                     │
│   上传页 / 契约审阅页 / 结果下载页                          │
└────────────────────────┬─────────────────────────────────┘
                         │ REST/JSON
┌────────────────────────┴─────────────────────────────────┐
│                FastAPI (模块化单体)                         │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐              │
│  │ Parser │→│Contract│→│ Query  │→│ Report │              │
│  │        │ │ Engine │ │ Engine │ │ Gen.   │              │
│  └────┬───┘ └───┬────┘ └───┬────┘ └───┬────┘              │
│       └────────┴────────┴────────────┘                     │
│              ↓                            ↓                 │
│  ┌──────────────┐                ┌──────────────┐         │
│  │ LLM Gateway  │                │ Caliber Lib  │         │
│  │ Claude+Qwen  │                │ 语义模型库    │         │
│  └──────────────┘                └──────────────┘         │
└──────────────────────────────────────────────────────────┘
                │                                    │
                ↓                                    ↓
         ┌────────────┐                       ┌──────────┐
         │ Doris      │                       │ Postgres │
         │ (业务数据)  │                       │ (契约/审计)│
         └────────────┘                       └──────────┘
```

### 3.2 6 大模块职责

| 模块 | 输入 | 输出 | 关键 API |
|---|---|---|---|
| **Excel Parser** | .xlsx 文件 | RawCard[] | `parse_indicator_card(file)`, `parse_report_template(file)` |
| **Contract Engine ★** | RawCard[] | Contract{status} | `create_contract()`, `update_card()`, `lock_contract()` |
| **Query Engine** | Contract{LOCKED} | DataFrame+SQL+lineage | `generate_sql()`, `execute()` |
| **Report Generator** | DataFrame+template | .xlsx+.pdf | `fill_excel()`, `render_pdf()` |
| **LLM Gateway** | task+prompt | response+token_count | `chat(task_type, prompt)` |
| **Caliber Library** | 业务名 | 标准名+物理映射 | `normalize()`, `get_caliber()` |

### 3.3 技术栈

| 层 | 选型 | 版本 | 理由 |
|---|---|---|---|
| 后端 | FastAPI | Python 3.11 | AI 生态最密、async 原生 |
| 前端 | Next.js + shadcn/ui + Tailwind | 14 | 出活快、SSR 友好 |
| 数据源 | Apache Doris | 2.x | 国产 OLAP、MySQL 协议、列存 |
| 契约存储 | PostgreSQL | 16 | JSONB 存契约、关系存审计 |
| Excel 引擎 | openpyxl + xlwings | latest | 公式识别+原样式保留 |
| PDF 引擎 | reportlab + matplotlib | latest | 纯 Python、模板灵活 |
| LLM 主 | Claude Sonnet 4.6 | API | 复杂推理、SQL 生成强 |
| LLM 兜底 | Qwen2.5-72B | 本地 vLLM | 同义词/重复任务降本 |
| 部署 | Docker Compose | latest | 单机一键起 |

---

## 4. 需求分析契约 (Contract Schema) — 系统宪法

### 4.1 顶层对象

```python
class Contract:
    id: UUID
    version: int                   # 修订递增
    status: Enum                   # DRAFT/REVIEW/REVISED/LOCKED/EXECUTED
    industry: str                  # "telecom"
    created_by: User
    created_at: datetime
    locked_by: User
    locked_at: datetime
    locked_signature: str          # 内容 hash
    source_file_id: UUID           # 原始 Excel
    excel_template_id: UUID        # 报表回填目标
    pdf_template_id: UUID          # PDF 渲染模板
    cards: List[Union[
        MetricCard, DimensionCard, ConstraintCard, TaskCard
    ]]
    revisions: List[RevisionLog]   # 修订历史
    executions: List[ExecutionRecord]  # 执行历史
```

### 4.2 四类卡片

#### MetricCard (指标卡)

```python
{
  "id": UUID,
  "name": str,                    # 业务名
  "caliber": str,                 # 业务口径描述
  "formula": str,                 # SQL 表达式或函数
  "unit": str,                    # 元/人/% 等
  "synonyms": List[str],          # 同义词
  "confidence": float,            # 0-1
  "source_ref": SourceRef,        # 单元格溯源
  "linked_dims": List[UUID]       # 关联维度
}
```

#### DimensionCard (维度卡)

```python
{
  "id": UUID,
  "name": str,
  "hierarchy": str,               # 全国/省/市
  "type": Enum,                   # enum/continuous/date/geo
  "value_range": str,             # 枚举值或范围
  "confidence": float,
  "source_ref": SourceRef,
  "linked_metrics": List[UUID]
}
```

#### ConstraintCard (约束卡)

```python
{
  "id": UUID,
  "filter": str,                  # SQL WHERE
  "time_window": {
    "start": datetime,
    "end": datetime,
    "granularity": Enum           # day/week/month/quarter/year
  },
  "sample_limit": int,
  "confidence": float,
  "source_ref": SourceRef
}
```

#### TaskCard (任务卡)

```python
{
  "id": UUID,
  "type": Enum,                   # describe/compare_mom/compare_same/rank/topn
  "method": str,                  # 具体方法
  "output_format": Enum,          # value/table/chart
  "confidence": float,
  "source_ref": SourceRef,
  "linked_metrics": List[UUID]
}
```

### 4.3 卡片间关系

```
MetricCard  ──uses──→  DimensionCard
MetricCard  ──boundby─→ ConstraintCard
TaskCard    ──produces─→ MetricCard
TaskCard    ──uses──→ ConstraintCard
```

### 4.4 SourceRef (单元格溯源)

```python
{
  "sheet_name": str,
  "cell_address": str,            # "B3"
  "raw_value": Any,
  "extraction_method": Enum,      # rule/llm/manual
  "extracted_at": datetime
}
```

### 4.5 状态机

```
DRAFT ─→ REVIEW ─→ REVISED ─→ REVIEW  (循环,直到锁定)
              ↓
           LOCKED ─→ EXECUTED ─→ EXECUTED (追加 ExecutionRecord)
              ↑
              │ 任何异常回弹 (AI 不静默纠正)
              ↓
            REVIEW (附错误信息)
```

| 状态 | 可编辑 | 修订追溯 | 关键事件 |
|---|---|---|---|
| DRAFT | 全部 | 否 | Parser 刚生成 |
| REVIEW | 全部 | 否 | 进入分析师确认 |
| REVISED | 全部 | 是 | 分析师驳回 |
| LOCKED | **否** | 是 | 签字确认,内容冻结+hash |
| EXECUTED | 否 | 是 | 至少执行过一次 |

### 4.6 编辑操作

- 行内改文本（字段级）
- 加卡片
- 删卡片（标记 deleted，保留审计）
- 加备注
- 加绑定关系（卡间关联）

### 4.7 回弹规则

| 触发条件 | 回弹状态 | 提示 |
|---|---|---|
| SQL 语法错 | REVIEW | 附错误明细 |
| 样本量 < 阈值 | REVIEW | 建议改约束 |
| 同环比数据缺失 | (不回弹) | 标记 N/A |
| 锁定时 hash 不一致 | 拒锁定 | 重新加载 |

> **3.25 原则**：任何"AI 静默改用户原意"的行为都不允许。所有异常必须**显式回弹到分析师**。

---

## 5. 端到端数据流

### 5.1 Happy Path 7 步

```
Step 1:  用户上传 Excel
         ↓
Step 2:  Parser (openpyxl + Claude 兜底) → RawCard[]
         ↓
Step 3:  Contract Engine 创建 Contract{REVIEW}
         + Caliber Library 同义词归一
         ↓
Step 4:  分析师审阅/编辑/确认 → Contract{LOCKED} (冻结+hash)
         ↓
Step 5:  Query Engine: Contract → Doris SQL → 执行 → DataFrame
         ↓
Step 6:  Report Generator: DataFrame → 写回原 Excel (按 cell_address 定位)
         + reportlab 渲染 PDF
         ↓
Step 7:  下载 .xlsx + .pdf,带时间戳 + 契约 hash
```

### 5.2 错误处理矩阵

| 阶段 | 异常 | 行为 | 回弹? |
|---|---|---|---|
| Parse | Excel 格式无法解析 | 400 + 错误明细 | 否 |
| Parse | AI 抽取置信度 < 60% | 标低置信度,等人审 | 否 |
| Contract | 卡片冲突 | 提示分析师裁决 | 否 |
| Contract | 锁定时 hash 不一致 | 拒锁定 | 否 |
| Query | SQL 语法错 | 回弹 REVIEW | **是** |
| Query | 样本量 < 阈值 | 回弹 REVIEW | **是** |
| Query | 同环比数据缺失 | 标 N/A + 警告 | 否 |
| Report | 写回公式冲突 | 标记失败单元格 | 否 |
| Report | PDF 渲染失败 | 重试 1 次,占位返回 | 否 |

---

## 6. Query Engine 详细设计

### 6.1 三层架构

```
Layer 1: 语义模型 (Semantic Model)
  = Caliber Library 的"注册表"
  = 业务名 → 物理表/列/聚合/过滤的映射
  
Layer 2: 逻辑计划 (Logical Plan)
  = Contract → 标准化中间表示
  = tables/joins/aggregations/filters/tasks

Layer 3: 物理 SQL (Dialect-aware)
  = 模板渲染 (主) / LLM 兜底 (辅)
  = 校验 / 执行 / lineage
```

### 6.2 语义模型示例

```json
{
  "metric_name": "月度活跃用户数",
  "synonyms": ["MAU", "月活", "活跃用户"],
  "physical": {
    "table": "dwd_user_active_di",
    "column": "user_id",
    "aggregation": "COUNT_DISTINCT",
    "default_filter": "is_active = true",
    "time_column": "dt",
    "grain": "month"
  },
  "caliber": "在统计月内有任意一天登录的去重用户数",
  "version": 3
}
```

**预置量**：30-50 个运营商 KPI 指标 (ARPU/DoU/出账收入/客户净增/携号转网/VoLTE 占比...)

### 6.3 模板渲染示例 (月环比)

```sql
WITH current_period AS (
  SELECT COUNT(DISTINCT user_id) AS M1_月活
  FROM dwd_user_active_di
  WHERE dt BETWEEN '2026-05-01' AND '2026-05-31'
    AND is_active = true
),
prev_period AS (
  SELECT COUNT(DISTINCT user_id) AS M1_月活
  FROM dwd_user_active_di
  WHERE dt BETWEEN '2026-04-01' AND '2026-04-30'
    AND is_active = true
)
SELECT
  c.M1_月活 AS current_value,
  p.M1_月活 AS prev_value,
  c.M1_月活 - p.M1_月活 AS diff,
  ROUND((c.M1_月活 - p.M1_月活) * 100.0 / p.M1_月活, 2) AS growth_rate
FROM current_period c, prev_period p;
```

### 6.4 任务类型 SQL 模式

| 类型 | SQL 模式 | 关键点 |
|---|---|---|
| DESCRIBE | SELECT ... GROUP BY ... | 基础聚合 |
| COMPARE_MOM | 2 CTE 拼差值 | 当前期 + 上期 |
| COMPARE_SAME_PERIOD | 2 CTE 拼差值 (跨年同月) | 当前年同月 + 去年同月 |
| RANK | OVER (ORDER BY ... DESC) | 同一指标排名 |
| TOPN | ORDER BY ... LIMIT N | 截断 |

### 6.5 LLM 兜底校验流程

```
1. SQL 解析 (sqlglot.parse)     ← 语法错 → 重试
2. EXPLAIN (Doris 预编译)        ← 语义错 → 回弹 REVIEW
3. 列名核对 (vs caliber schema) ← 拼写错 → 自动纠正
4. 样本量预检 (EXPLAIN rows)     ← 数据少 → 警告
5. 重试上限 3 次,仍败则回弹 REVIEW
```

### 6.6 Lineage 输出

```json
{
  "contract_id": "uuid",
  "execution_id": "uuid",
  "sql": "SELECT ...",
  "tables_used": ["dwd_user_active_di", "dim_province"],
  "columns_used": {
    "M1_月活": ["dwd_user_active_di.user_id"],
    "D1_省份": ["dwd_user_active_di.province_code", "dim_province.code"]
  },
  "row_count": 12345,
  "execution_time_ms": 234,
  "data_hash": "sha256:abc..."
}
```

---

## 7. REST API 设计

```
POST   /api/contracts/upload              # 上传 Excel
POST   /api/contracts/{id}/parse          # 触发 Parser
GET    /api/contracts/{id}                # 读取 Contract
PATCH  /api/contracts/{id}/cards/{cid}     # 编辑卡片
POST   /api/contracts/{id}/lock           # 锁定
POST   /api/contracts/{id}/execute        # 执行 (Query + Report)
GET    /api/contracts/{id}/download       # 下载 .xlsx/.pdf
GET    /api/caliber/normalize?name=X      # 同义词查询
GET    /api/caliber/templates             # 行业模板列表
```

---

## 8. 项目结构

```
databuddy-bi/
├── docker-compose.yml
├── docker/
│   ├── doris/                      # Doris 配置 + 启动 SQL
│   ├── api/Dockerfile
│   └── web/Dockerfile
├── backend/                        # FastAPI
│   ├── app/
│   │   ├── main.py
│   │   ├── modules/
│   │   │   ├── parser/
│   │   │   ├── contract/           # ★
│   │   │   ├── query/
│   │   │   ├── report/
│   │   │   ├── llm/
│   │   │   └── caliber/
│   │   ├── api/
│   │   ├── db/                     # Postgres (Contract 持久化)
│   │   ├── doris/                  # Doris client
│   │   └── models/                 # Pydantic schema
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── e2e/
│   └── pyproject.toml
├── frontend/                       # Next.js
│   ├── app/
│   │   ├── page.tsx
│   │   ├── upload/
│   │   ├── review/[contractId]/
│   │   └── result/[contractId]/
│   ├── components/
│   │   ├── MetricCard.tsx
│   │   ├── DimensionCard.tsx
│   │   ├── ConstraintCard.tsx
│   │   └── TaskCard.tsx
│   └── package.json
├── caliber/                        # 预置语义模型
│   ├── telecom/
│   │   ├── metrics.json            # 30-50 个 KPI
│   │   ├── dimensions.json
│   │   └── templates/              # 5 个 Excel 模板
│   └── seed.py
├── data/                           # 仿真数据
│   └── generate.py
└── docs/
    └── specs/
        └── 2026-06-06-databuddy-bi-v0.1-design.md   ← 本文档
```

---

## 9. 仿真数据规模

```
Doris 数据库: databuddy_demo
├── dwd_user_active_di       20 万行 (用户活跃日表)
├── dwd_order_di             20 万行 (订单日表)
├── dwd_bill_di              20 万行 (出账日表)
├── dwd_churn_di             20 万行 (携号转网日表)
├── dim_province             31 行
├── dim_product              100 行
└── dim_channel              20 行
```

> ≈ 真实 1 个省份 1 个月的体量，能跑出非平凡查询计划。

---

## 10. 测试策略

### 10.1 测试金字塔

| 层 | 比例 | 工具 |
|---|---|---|
| 单元测试 | 70% | pytest |
| 集成测试 | 25% | pytest + httpx |
| E2E 测试 | 5% | Playwright |

### 10.2 关键测试场景

| 模块 | 场景 | 指标 |
|---|---|---|
| Parser | 5 模板 × 30 指标 = 150 例 | 抽取准确率 ≥ 90% |
| Parser | 5 模板 × 20 空白 = 100 例 | 定位准确率 ≥ 95% |
| Caliber | 100 业务名 | 命中率 ≥ 90% |
| SQL Renderer | 30 LogicalPlan | 语法 100%, task 全覆盖 |
| Contract | 5 状态 × 20 转换 | 100% 覆盖,含回弹 |
| Query | 20 业务问题 | 数据正确率 ≥ 95% |
| Report | 10 模板回填 | 公式/合并/列宽 100% |
| E2E | 5 端到端场景 | 全过 |

---

## 11. 验收 KPI (v0.1 签字标准)

| 指标 | 目标 | 测量方式 |
|---|---|---|
| 端到端成功率 | ≥ 90% | 5 个 E2E 场景全过 |
| Excel 解析字段识别率 | ≥ 90% | 模板库 200 例 |
| NLQ → SQL 准确率 | ≥ 85% | 50 个业务问题对账 |
| 契约一次通过率 | ≥ 70% | 无编辑直接 LOCKED / 总数 |
| Excel 回填保真度 | 100% | 公式/合并/列宽保留 |
| PDF 渲染成功率 | ≥ 99% | 100 例 |
| P95 执行延迟 | < 30s | Excel→PDF 全流程 |
| Doris 仿真数据量 | ≥ 100 万行 | 5 表 × 20 万 |

---

## 12. 4 周 Sprint 计划

### Sprint 1: 骨架 + NLQ (Week 1)
- FastAPI 单体 + Next.js 双 Tab UI
- LLM Gateway (Claude Sonnet + Qwen 双路由)
- Postgres 存契约
- Doris 仿真数据 100 万行
- 1 个 demo 库 + 10 业务问题

### Sprint 2: Excel 双模解析 (Week 2)
- openpyxl 解析器
- 指标卡抽取 (5 模板 × 30 指标)
- 报表模板识别 (5 模板)
- 回填导出版本
- 预置语义模型 30-50 个 KPI

### Sprint 3: Contract + Query (Week 3)
- Contract 状态机 + 卡片编辑
- Caliber Library 注册
- Query Engine 模板渲染 (5 task 类型)
- LLM 兜底 + 校验
- Lineage 输出

### Sprint 4: Report + 集成 (Week 4)
- Excel 回填 (原样式)
- PDF 渲染 (reportlab)
- 端到端 happy path 5 场景
- Docker Compose 一键起
- 验收 KPI 测试

---

## 13. 风险与缓解

| 风险 | 等级 | 缓解 |
|---|---|---|
| Excel 公式/合并单元格解析错 | 高 | openpyxl 单元测试覆盖 100% 边界 |
| Doris 中文/类型坑 | 中 | 仿真数据阶段发现,文档化 |
| LLM 抽取准确率不达标 | 高 | 双模 (规则+LLM) 兜底,低置信度标记 |
| Claude API 限流/成本 | 中 | Qwen 兜底 + 缓存 + token 计费 |
| 4 周工期紧 | 中 | 范围固定,功能可砍, KPI 不降 |
| 客户实际口径复杂 | 中 | Caliber Library 可扩展 + 锁定后可修订 |

---

## 14. 签字栏

| 角色 | 姓名 | 日期 | 签字 |
|---|---|---|---|
| 产品 Owner | | | |
| 技术负责人 | | | |
| 数据架构师 | | | |
| 测试负责人 | | | |

> **签字 = spec 冻结，进入 implementation 阶段。**
