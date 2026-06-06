# DataBuddy-BI v0.1 · 新增 Entry 3 场景化分析模板

| 字段 | 值 |
|---|---|
| 文档代号 | ENTRY-3 |
| 创建日期 | 2026-06-06 |
| 编写 | Claude |
| 状态 | **已签字** (4 轮审过,无改动) |
| 签字日期 | 2026-06-06 |
| 父文档 | `2026-06-06-databuddy-bi-v0.1-design.md` (v0.1 薄切片,已签字冻结) |
| 关联 | Sprint 1 已完成 LLM Gateway / Caliber / Query Engine 三块底层 |
| 范围 | **仅设计**第 3 类入口;1、2 类入口**不重新设计** |

> 本文不重述 1+2 入口,直接假定其存在(见 spec §3、§5.1)。

---

## 0. 一句话定位

> **场景化分析模板中心** —— 业务人员在线定义、试算、治理、复用"业务场景 × 报表样式 × 指标语义 × 业务口径 × 查询计划"的一站式分析模板;**不是**普通报表设计器,是"模板沉淀与治理"。

**它解决的痛点**(为什么 1+2 不够):
- 1 (自然语言) 是即时问答,**无法沉淀**为"每月 1 号的固定跑数"
- 2 (固定报表表样) 是**已有 Excel 解析**,无法在线新建
- 业务人员**每次都得问分析师**,没有一个"我司专属模板库"
- 口径散落在各人脑里 / Excel 批注,**没有审计、版本、复用**

---

## 1. 三类入口的关系

### 1.1 三角关系图

```
                  ┌──────────────────────────────┐
                  │   业务场景                    │
                  │  收入分析/客户离网/服务质量 │
                  └─────────────┬────────────────┘
                                │
            ┌───────────────────┼───────────────────┐
            │                   │                   │
            ▼                   ▼                   ▼
   ┌────────────────┐  ┌────────────────┐  ┌──────────────────┐
   │ Entry 1 NLQ    │  │ Entry 2 表样   │  │ Entry 3 场景模板 │
   │                │  │                │  │ ★ 本文重点        │
   │ 即时问答       │  │ 解析已有 Excel │  │ 在线设计+沉淀+治理│
   │ 探索式分析     │  │ 自动取数+回填  │  │ 复用+版本+审核     │
   │                │  │                │  │                    │
   │ 一次性产出     │  │ 一次性产出     │  │ 可沉淀为正式模板   │
   └────────┬───────┘  └────────┬───────┘  └──────────┬─────────┘
            │                   │                     │
            └───────────────────┴─────────────────────┘
                                │
                  ┌─────────────▼────────────────┐
                  │ Caliber 指标语义层            │
                  │ (31 KPI + 口径库 + 修饰词)   │
                  │ ← Sprint 1 已建              │
                  └─────────────┬────────────────┘
                                │
                  ┌─────────────▼────────────────┐
                  │ Doris + Excel/PDF 执行出口  │
                  └──────────────────────────────┘
```

### 1.2 三个入口的本质区别

| 维度 | Entry 1 NLQ | Entry 2 表样 | **Entry 3 场景模板** |
|---|---|---|---|
| 入口形态 | 自然语言问句 | 已有 Excel 文件 | 场景选择 / 在线设计 |
| 输出生命周期 | 一次性 (无版本) | 一次性 (回填原 Excel) | **可沉淀、可治理、可复用** |
| 设计能力 | 无 (LLM 即时拼) | 无 (只解析已有) | **在线设计 + 试算 + 审核** |
| 口径治理 | 隐式 (随问随走) | 隐式 (解析自 Excel) | **显式 (Caliber 绑定 + 审核)** |
| 业务自助 | 半自助 (要分析师协助) | 半自助 (要分析师) | **强自助 (拖拽 + 试算即可跑通)** |
| 复用 | 无 | 无 (每次重传) | **模板库 (按场景分类)** |
| 版本 | 无 | 无 (回填的 Excel 改名) | **TemplateVersion (可回滚)** |
| 治理 | 无 | 无 | **draft/published/archived + 审核流** |
| 状态机 | 无 | 无 | **完整 (10 态)** |
| 报表样式 | 后端 SQL 即时渲染 | 沿用上传的 Excel 样式 | **可设计 (多级表头/小计/合并/备注)** |
| 业务口径 | LLM 自由生成 | 从 Excel 批注抽取 | **结构化 DSL + 自然语言互转** |

### 1.3 Entry 3 是否同时支持"模板运行"和"模板设计"

**是,而且必须。** 模板设计 + 模板运行是同一对象的两个动作面:

- **设计(Designer)**:创建者视角,定义"这个模板长什么样、用什么指标、什么口径"
- **运行(Runner)**:使用者视角,选模板 + 填参数 + 跑出结果

两者共享同一个 `ScenarioTemplate` 对象,只是 UI 视图不同。

### 1.4 产品导航命名

**推荐:`场景化分析模板中心`**(放在主导航第一级 "智能 BI" 下)

| 候选名 | 评估 |
|---|---|
| `场景分析模板中心` | 短了"化",失去"在线设计"含义 |
| `分析模板中心` | 太通用,像 Power BI 的报告中心 |
| **`场景化分析模板中心`** ✅ | 完整传达:场景(业务) + 化(在线设计) + 分析模板(对象) + 中心(治理枢纽) |
| `场景模板` | 短得只剩标签,无"分析"含义 |

> 命名锁定:**`场景化分析模板中心`**。一级菜单(与"自然语言查询""报表表样"并列)。

---

## 2. 核心能力边界(10 项已对齐,补设计细节)

### 2.1 场景选择
- 8 个预置场景类别:`收入分析 / 客户离网 / 渠道质量 / 产品订购 / 服务质量 / 装维及时率 / 投诉根因 / 营销效果`
- 场景可订阅、可自定义(高级)
- 每个场景有"推荐模板"卡片(v0.1 推荐 1-3 个)
- **不在 MVP**:自定义场景分类

### 2.2 模板运行
- 选模板 → 填参数(统计月份、区域、产品、客户群等)→ 跑
- 输出三件套:**报表回填 / 图表 / 摘要**
- 摘要由 LLM 基于报表+元数据生成(3-5 句)
- 参数保存为"运行参数集",可复用

### 2.3 在线模板设计(报表样式)
**这是 Entry 3 与普通报表设计器的本质区别 —— 不只是画表,是"画带语义的表"。**

支持维度(用 Entry 3 的话说):
- 多级表头(行表头 + 列表头)
- 行维度位置(左侧 / 顶部)
- 列指标位置(顶部 / 右侧)
- 合计行 / 小计行
- 数据区 / 备注区 / 口径说明区
- 单元格合并(维度相同合并)

> **重要**:样式是"画布",不是"数据"。样式信息存为 `ReportLayout`(JSONB),渲染时由后端从 SQL 结果映射到画布坐标。**不直接编辑 Excel 字节**,只编辑样式描述 + 绑定语义槽位。

### 2.4 指标与维度配置
- **行维度槽位**:左侧(默认)或顶部,可拖拽层级
- **列指标槽位**:顶部(默认)或右侧
- 修饰词槽位:同环比/累计/排名 TopN
- 数据格式槽位:百分比 / 整数 / 2 位小数

### 2.5 业务口径定义
业务人员**用自然语言**写,例如:
> "离网客户数不含欠费停机客户,按主宽带账号归属地统计,主账号合并按身份证去重。"

AI 解析为结构化规则(详见 §2.7 DSL)。

### 2.6 指标语义绑定
每个 `MetricSlot / DimensionSlot / FilterSlot` 必须**显式绑定**到 Caliber 库中的标准对象,包括:
- 原子指标 / 派生指标 / 修饰词 / 维度 / 业务口径 / 数据模型 / 统计周期 / 过滤条件

**不绑定 = 不可试算**。

### 2.7 语义查询计划生成
生成的不是 SQL,而是 **`SemanticQueryPlan`**(结构化中间表示),由后端查询编译器转为 Doris SQL。

理由(同 Sprint 1 §6.1 Layer 2-3 拆分):
- LLM 不直接产 SQL(可控性)
- 同一计划可编译到 Doris / Postgres / Spark(可移植)
- 计划可审计、可对比、可 diff

### 2.8 试算预览
**模板"通过" = 试算过一次**。试算页必须展示:

| 区块 | 内容 | 强制 |
|---|---|---|
| 报表回填 | ReportLayout 渲染后的报表 | ✅ |
| 指标口径 | 每个指标槽位的 Caliber 链接 + 口径文本 | ✅ |
| 语义查询计划 | Plan JSON (可视化树) | ✅ |
| SQL 摘要 | 编译后 SQL,带行数 / 耗时 / 命中表 | ✅ |
| 数据来源 | 哪些 Doris 表,分区,最后更新时间 | ✅ |
| 数据质量 | NULL 比例、零值、离群值 | ✅ |
| 异常 | 字段不存在 / 口径冲突 / 性能超阈值 | ✅ |
| 图表 | 至少 1 个 (柱/折/堆叠/TopN) | ✅ |
| 摘要 | LLM 生成的 3-5 句分析说明 | ✅ |

### 2.9 治理审核
模板生命周期四级:
- **草稿(draft)**:创建者个人,只自己看
- **个人模板**:可分享给同部门
- **团队模板**:团队负责人审核,内部使用
- **正式模板(published)**:指标管理员 / 数据负责人审核,进模板库全公司可见

**任何模板必须经过 7 项校验才能升到"正式"**:
1. 指标绑定校验(每个槽位都有合法 Caliber 绑定)
2. 维度绑定校验
3. 口径规则校验(DSL 语法 + 语义)
4. 权限校验(发布范围)
5. SQL 校验(sqlglot parse + EXPLAIN + 列名)
6. 性能校验(SQL 预估耗时 / 扫描行数)
7. 数据质量校验(试算结果 NULL 比例 / 零值比例)

### 2.10 模板发布与复用
- 正式模板进入"模板库",可被订阅
- 订阅后,可设为"周期性跑数"(月报/周报/日报),由调度系统自动跑
- **不在 MVP**:调度跑数(Sprint 4+)

---

## 3. 完整业务流程(20 步,带状态跃迁)

```
[业务人员]                              [系统]                              [审核人]
   │                                       │                                   │
   │  ① 选业务场景                          │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │ 显示 8 个预置场景                  │
   │  ② 选"新建模板"                       │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │ 创建 ScenarioTemplate {status: draft}
   │                                       │ 跳转 模板设计器                    │
   │  ③ 拖拽定义报表样式                    │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │ 实时预览 ReportLayout              │
   │  ④ 加行维度槽位                        │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │ 每个槽位标 unbound                 │
   │  ⑤ 加列指标槽位                        │                                   │
   ├──────────────────────────────────────►│                                   │
   │  ⑥ 加筛选条件槽位 (时间/区域/产品...)  │                                   │
   ├──────────────────────────────────────►│                                   │
   │  ⑦ 选统计周期 (月/周/日)                │                                   │
   ├──────────────────────────────────────►│                                   │
   │  ⑧ 用自然语言写业务口径                 │                                   │
   │   "离网客户数不含欠费停机客户..."      │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │ ⑨ LLM 解析自然语言 → DSL          │
   │                                       │ 展示"AI 理解的规则"卡片           │
   │  ⑩ 确认/修改 DSL                       │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │ ⑪ 绑定 Caliber 库                 │
   │                                       │  每个槽位 → 候选指标(LLM 排序)    │
   │  ⑫ 人工确认每个绑定                    │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │  状态: draft → semantic_binding_pending
   │                                       │           → binding_confirmed      │
   │                                       │ ⑬ 生成 SemanticQueryPlan          │
   │                                       │ ⑭ 编译为 SQL (Compiler)           │
   │                                       │ ⑮ 试算: 调 Doris 执行              │
   │                                       │ ⑯ 回填 ReportLayout                │
   │                                       │ ⑰ 生成图表 + LLM 摘要              │
   │  ⑱ 试算预览页: 确认 / 修改 / 重试     │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │  状态: → preview_ready             │
   │  ⑲ 提交审核                           │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │  状态: → review_pending            │
   │                                       │            通知审核人               │
   │                                       │  (指标管理员 / 数据负责人)         │
   │                                       │                                   │
   │                                       │  7 项校验: 指标/维度/口径/权限/    │
   │                                       │  SQL/性能/数据质量                 │
   │                                       │                                   │
   │                                       │   通过? ─┬─ 是 ─→ approved        │
   │                                       │         │                         │
   │                                       │         └─ 否 ─→ rejected         │
   │                                       │              ↓ 提示原因,回到       │
   │                                       │              binding_confirmed    │
   │                                       │                                   │
   │                                       │  ⑳ 审核通过 → published            │
   │                                       │  生成 TemplateVersion v1.0.0      │
   │                                       │  模板上线到模板库                  │
   │                                       │                                   │
   │═══════════════════════════════════════════════════════════════════════════│
   │  ↓ 后续: 别的用户(可能是别人)订阅并运行                                  │
   │═══════════════════════════════════════════════════════════════════════════│
   │                                       │                                   │
   │  选模板 → 填参数 → 跑                  │                                   │
   ├──────────────────────────────────────►│                                   │
   │                                       │ 读 TemplateVersion,按参数执行     │
   │                                       │ 返回 报表+图表+摘要               │
```

---

## 4. 核心对象模型(15 个对象)

### 4.1 类图骨架(Pydantic v2 表达)

```python
from pydantic import BaseModel, Field
from typing import Any, Literal
from uuid import UUID, uuid4
from datetime import datetime
from enum import Enum


# ===== 枚举 =====

class TemplateStatus(str, Enum):
    DRAFT = "draft"
    SEMANTIC_BINDING_PENDING = "semantic_binding_pending"
    BINDING_CONFIRMED = "binding_confirmed"
    PREVIEW_READY = "preview_ready"
    PREVIEW_FAILED = "preview_failed"
    REVIEW_PENDING = "review_pending"
    APPROVED = "approved"
    PUBLISHED = "published"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class SlotKind(str, Enum):
    METRIC = "metric"
    DIMENSION = "dimension"
    FILTER = "filter"


class CaliberOp(str, Enum):
    INCLUDE = "include"
    EXCLUDE = "exclude"
    ATTRIBUTION = "attribution"
    DEDUPLICATION = "deduplication"
    TIME_RANGE = "time_range"
    GRAIN = "grain"
    COALESCE = "coalesce"


# ===== 对象 =====

class ScenarioCategory(BaseModel):
    id: str                                # "revenue" / "churn" / ...
    name: str                              # "收入分析"
    icon: str | None
    description: str | None
    recommended_templates: list[UUID] = []  # 推荐模板 IDs


class ScenarioTemplate(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    category_id: str
    name: str
    description: str | None
    status: TemplateStatus = TemplateStatus.DRAFT
    visibility: Literal["private", "team", "public"] = "private"
    owner_id: UUID
    team_id: UUID | None
    industry: str = "telecom"
    layout: "ReportLayout"
    metric_slots: list["MetricSlot"]
    dimension_slots: list["DimensionSlot"]
    filter_slots: list["FilterSlot"]
    business_calibers: list["BusinessCaliber"]
    bindings: list["SemanticBinding"]
    current_version: int = 0
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None = None
    archived_at: datetime | None = None


class ReportLayout(BaseModel):
    """画布描述,非 Excel 字节。渲染时映射到样式。"""
    page_size: Literal["A4", "A3", "letter"] = "A4"
    orientation: Literal["landscape", "portrait"] = "landscape"
    header_rows: int = 1                  # 表头行数
    row_dimensions_axis: Literal["left", "top"] = "left"
    column_metrics_axis: Literal["top", "right"] = "top"
    has_subtotal_row: bool = True
    has_grand_total_row: bool = True
    has_caliber_note_section: bool = True
    has_remark_section: bool = True
    cell_merges: list[dict] = []          # [{r1, c1, r2, c2}]
    column_widths: list[int] = []         # 像素
    style_overrides: dict[str, Any] = {}  # cell_ref → {bold, color, ...}


class MetricSlot(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    label: str                            # "本月离网客户数"
    position: dict                        # {row, col} 在画布上的位置
    aggregation: Literal["value", "ratio", "rank", "topn", "yoy", "mom"]
    format: Literal["int", "decimal2", "pct", "currency"] = "int"
    show_delta: bool = False              # 是否带同环比
    binding_id: UUID | None               # → SemanticBinding.id
    notes: str | None


class DimensionSlot(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    label: str                            # "地市"
    hierarchy: list[str] = []             # ["全国", "省", "地市"]
    position: dict
    binding_id: UUID | None


class FilterSlot(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    label: str                            # "统计月份"
    data_type: Literal["date", "string", "enum", "number"]
    default_value: Any | None
    required: bool = True
    options: list[Any] | None = None      # for enum
    binding_id: UUID | None


class CaliberRule(BaseModel):
    """DSL 单条规则。"""
    op: CaliberOp
    target: str                           # "metric:M001" / "dim:D03" / ...
    args: dict[str, Any]                  # op-specific: {"exclude_if": "is_overdue=true"}


class BusinessCaliber(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    natural_language: str                 # 业务人员写的原文
    rules: list[CaliberRule]              # 解析后的 DSL
    confidence: float                     # 0-1, LLM 自评
    confirmed_by_user: bool = False
    confirmed_at: datetime | None = None
    source_ref: dict | None = None        # 出处溯源


class SemanticBinding(BaseModel):
    """一个槽位 → Caliber 库标准对象的绑定。"""
    id: UUID = Field(default_factory=uuid4)
    slot_kind: SlotKind
    slot_id: UUID
    target_type: Literal[
        "atomic_metric",      # 原子指标
        "derived_metric",     # 派生指标
        "modifier",           # 修饰词
        "dimension",          # 维度
        "business_caliber",   # 业务口径
        "data_model",         # 数据模型 (Doris table)
        "time_granularity",   # 统计周期
        "filter_condition",   # 过滤条件
    ]
    target_id: str                        # 在 Caliber 库中的 ID
    target_name: str
    confidence: float                     # LLM 推荐置信度
    alternatives: list[dict] = []         # 候选 (用于 UI dropdown)
    confirmed: bool = False


class SemanticQueryPlan(BaseModel):
    """结构化查询计划,LLM 生成,SQL Compiler 翻译。"""
    template_id: UUID
    sources: list[dict]                   # 涉及的 Caliber 对象
    measures: list[dict]                  # 指标槽位展开
    dimensions: list[dict]                # 维度槽位展开
    filters: list[dict]                   # 过滤槽位展开
    group_by: list[str] = []
    order_by: list[dict] = []
    limit: int | None = None
    caliber_overrides: list[CaliberRule] = []
    lineage: dict = {}                    # tables_used, columns_used


class QueryTask(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    plan_id: UUID
    sql: str
    bind_params: dict
    doris_query_id: str | None
    started_at: datetime
    finished_at: datetime | None
    row_count: int | None
    data_hash: str | None


class ExecutionResult(BaseModel):
    task_id: UUID
    rows: list[dict]
    column_meta: list[dict]
    duration_ms: int
    data_hash: str
    data_freshness: dict                  # {table: last_update_time}


class TemplatePreview(BaseModel):
    template_id: UUID
    layout_rendered: dict                  # 渲染后的 ReportLayout JSON (含数据)
    plan: SemanticQueryPlan
    sql_text: str
    execution: ExecutionResult
    chart_specs: list[dict]
    summary: str                          # LLM 生成的 3-5 句
    data_quality_warnings: list[str] = []
    rendered_at: datetime


class GovernanceReview(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    template_id: UUID
    reviewer_id: UUID
    decision: Literal["pending", "approved", "rejected"]
    checks_passed: dict[str, bool]        # 7 项校验
    comment: str
    reviewed_at: datetime | None
    proposed_changes: list[str] = []      # 驳回时要改的点


class TemplateVersion(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    template_id: UUID
    version: str                          # semver: "1.2.3"
    snapshot: dict                        # ScenarioTemplate 全量快照
    published_at: datetime
    published_by: UUID
    is_frozen: bool = True                # 发布后不可改,只能新版本
    parent_version: str | None
    changelog: str
```

### 4.2 对象关系图

```
ScenarioCategory (1) ──── (N) ScenarioTemplate
                                  │
                                  │ 1
                                  ▼
                              ReportLayout
                                  │
                                  │ M
                                  ▼
                  ┌───────────────┼───────────────┐
                  ▼               ▼               ▼
            MetricSlot    DimensionSlot   FilterSlot
                  │               │               │
                  │ M             │ M             │ M
                  └───────────────┼───────────────┘
                                  ▼
                          SemanticBinding (M) ──────► Caliber 库
                                                      (Sprint 1 已建)
                                  │
                                  │ M
                                  ▼
                          BusinessCaliber
                                  │
                                  │ M
                                  ▼
                          CaliberRule[] (DSL)
                                  │
                                  │ M
                                  ▼
                          SemanticQueryPlan
                                  │
                                  │ 1
                                  ▼
                              QueryTask
                                  │
                                  │ 1
                                  ▼
                          ExecutionResult
                                  │
                                  │ 1
                                  ▼
                          TemplatePreview

ScenarioTemplate (1) ── (N) TemplateVersion
ScenarioTemplate (1) ── (M) GovernanceReview
```

### 4.3 关键不变量(写代码时要 enforce)

- 槽位的 `binding_id` 必须指向一个 `SemanticBinding` 且 `confirmed=True`,否则 `status` 不能从 `binding_confirmed` 跃迁
- `published` 状态的模板不可改,只能新 `TemplateVersion`
- `BusinessCaliber.rules` 非空才允许 confirm
- `SemanticQueryPlan` 必须可被 Compiler 翻译成功(否则回弹到 `preview_failed`)
- `published` 模板对应的 `TemplateVersion` 的 snapshot 是该版本的"冻结点"

---

## 5. 状态机(10 态)

### 5.1 状态转移图

```
                    ┌─────────┐
                    │  DRAFT  │  ← 创建模板
                    └────┬────┘
                         │ 用户定义完所有槽位 + 提交"开始绑定"
                         ▼
            ┌───────────────────────────┐
            │ SEMANTIC_BINDING_PENDING │  ← LLM 正在推荐绑定
            └────────────┬──────────────┘
                         │ 用户逐个确认
                         ▼
                 ┌─────────────────┐
                 │BINDING_CONFIRMED│  ← 全部绑定已确认
                 └────┬─────────┬──┘
                      │         │ 用户撤销绑定 → 回 DRAFT
                      │         └──────────┐
                      ▼ (请求试算)           │
              ┌──────────────┐               │
              │ PREVIEW_READY│               │
              └────┬─────┬───┘               │
                   │     │ 试算失败          │
                   │     ▼                   │
                   │  ┌────────────────┐     │
                   │  │PREVIEW_FAILED  │     │
                   │  └────┬───────────┘     │
                   │       │ 用户修           │
                   │       └────►BINDING_CONFIRMED
                   ▼ (用户提交审核)
              ┌──────────────┐
              │REVIEW_PENDING│
              └────┬─────┬───┘
                   │     │ 审核驳回
                   │     ▼
                   │  ┌──────────┐
                   │  │REJECTED  │──► 回到 BINDING_CONFIRMED
                   │  └──────────┘
                   │ 审核通过
                   ▼
                ┌─────────┐
                │APPROVED│
                └────┬────┘
                     │ 自动发布
                     ▼
                ┌──────────┐
                │PUBLISHED │  ← 冻结,只能新版本
                └────┬─────┘
                     │ 长期不用
                     ▼
                ┌─────────┐
                │ARCHIVED │
                └─────────┘
```

### 5.2 各状态允许的操作

| 状态 | 允许的操作 | 触发事件 |
|---|---|---|
| DRAFT | 编辑样式 / 增删槽位 / 删除模板 | 用户操作 |
| SEMANTIC_BINDING_PENDING | 编辑槽位标签 / 触发 LLM 重推荐 | 用户操作 / 槽位变更 |
| BINDING_CONFIRMED | 编辑绑定 / 触发试算 / 撤销到 DRAFT | 用户操作 |
| PREVIEW_READY | 编辑样式 / 重试试算 / 提交审核 / 撤销到 DRAFT | 用户操作 |
| PREVIEW_FAILED | 修改绑定 / 重试 | 系统报告失败 |
| REVIEW_PENDING | 撤回(管理员未审) | 用户撤回 |
| APPROVED | 自动跳到 PUBLISHED | 系统自动 |
| PUBLISHED | 只能创建新 TemplateVersion / 归档 | 用户升级 / 弃用 |
| REJECTED | 修改后回到 BINDING_CONFIRMED | 用户接受反馈 |
| ARCHIVED | 恢复为 DRAFT(新版本) | 用户恢复 |

### 5.3 与 v0.1 Contract 状态机的关系

`ScenarioTemplate.status` 和 v0.1 `Contract.status` 是**两套**状态机:
- `Contract`:管"需求契约"生命周期(DRAFT→REVIEW→LOCKED→EXECUTED)
- `ScenarioTemplate.status`:管"分析模板"生命周期(10 态)

Entry 2 上传 Excel → 创建 Contract(REVIEW) → 锁定 → 跑 SQL → 回填。  
Entry 3 选场景 → 创建 ScenarioTemplate → 试算 → 审核 → 发布。**两者不冲突**,但也不共用。Template 可以反过来引用 Contract 的执行结果(未来)。

---

## 6. 关键设计约束(8 项已对齐,补我的立场)

### 6.1 业务人员能否直接创建新指标?
**不能。** 业务人员只能:
- 在 `BusinessCaliber` 里写自然语言口径
- 在 `MetricSlot` 里**引用已有 Caliber 指标**
- 提"指标需求"(创建 `MetricProposal`,独立对象,**不在 MVP 范围**)

创建正式指标是 `数据架构师 / 指标管理员` 的职责,通过 `指标中台` 走独立流程,不属于 v0.1 Entry 3 范围。

### 6.2 非标准业务口径能否发布?
**不能。** `BusinessCaliber` 解析出的 DSL 必须经过审核(状态机 `REVIEW_PENDING` → `APPROVED`),审核要点:
- DSL 语法合法(本系统能编译)
- DSL 涉及的字段/表/操作 Caliber 库支持
- 不与已发布指标冲突
- 性能预估(扫描行数 / 耗时)

驳回后必须由指标管理员或数据负责人改写,业务人员不能强制通过。

### 6.3 AI 解析的业务口径是否必须人工确认?
**必须。** 任何 `BusinessCaliber` 在 `confirmed_by_user=False` 时,模板状态不能跃迁到 `BINDING_CONFIRMED`。

业务人员的确认动作 = "我看懂了 AI 写出的 DSL,这些规则是我要的"。这是 3.25 原则的体现 —— AI 不静默改用户原意。

### 6.4 SQL 是否允许大模型直接生成?
**不允许。** 整个系统只有 **1 个 SQL 生成点**:`QueryCompiler`(受控代码,根据 `SemanticQueryPlan` 编译)。

LLM 的产出边界(明确):
- 自然语言 → `BusinessCaliber` (DSL 规则)
- 槽位 → Caliber 库推荐 (`SemanticBinding.alternatives`)
- 报表数据 → 分析摘要 (自然语言)

LLM **永不直接产 SQL**。这条规则 100% 不破例(Sprint 1 已是这个原则,Entry 3 强化)。

### 6.5 指标口径冲突如何处理?
- 编译时,`QueryCompiler` 检测到 DSL 里的规则与已发布指标的 Caliber 不一致时,抛出 `CaliberConflict`
- UI 展示冲突源(已发布指标名 + 当前 DSL 规则 + diff)
- 三种处置:采纳新口径(需要管理员审核) / 保持已发布(放弃当前模板) / 创建新指标(走指标中台)

### 6.6 草稿模板和正式模板如何区分?

| 维度 | 草稿 (DRAFT/BINDING_CONFIRMED/PREVIEW_*) | 正式 (PUBLISHED) |
|---|---|---|
| 可见范围 | 仅 owner / 显式分享 | 模板库全公司可见 |
| 可改 | 任意改 | **冻结,只读**,改走新版本 |
| 可引用 Caliber | 任意引用(含未发布) | 只能引用已发布的 Caliber 版本 |
| 可被订阅运行 | 否 | 是 |
| 可作月报 | 否 | 是 |
| 跑数日志 | 简要 | 完整 (审计级) |

### 6.7 模板发布前需要的 7 项校验

| # | 校验 | 失败时 |
|---|---|---|
| 1 | 指标绑定校验(每个 MetricSlot 都有合法 Caliber 绑定) | 列出 unbound 槽位 |
| 2 | 维度绑定校验 | 列出 unbound 维度 |
| 3 | 口径规则校验(DSL 语法 + 字段都存在) | 列出非法规则 |
| 4 | 权限校验(发布范围 = public 时 owner 角色达标) | 权限拒绝 |
| 5 | SQL 校验(sqlglot parse + EXPLAIN + 列名核对) | 回弹 + 错误明细 |
| 6 | 性能校验(SQL EXPLAIN 扫描行数 < 阈值) | 警告但允许 |
| 7 | 数据质量校验(试算 NULL 比例 < 30%、零值比例 < 50%) | 警告但允许 |

1-5 是**阻塞**的,6-7 是**警告**的(允许通过但打标记)。

### 6.8 如何保证可追溯?
每次模板运行必须记录(`ExecutionResult` 扩展):
- `template_version_id`(用哪个快照)
- `template_version_string`(v1.2.3)
- 用户的实际运行参数
- 生成的 `SemanticQueryPlan`(完整 JSON)
- 编译后的 SQL
- 实际数据(行数 + data_hash)
- 数据来源表 + 分区
- 执行时间 + 计划 ID
- 操作人 + 时间戳

存储到 Postgres 的 `template_runs` 表,可按 `template_id` + `user_id` + 时间窗口查询。

---

## 7. 页面与导航建议

### 7.1 导航结构

```
主导航: 智能 BI  (top-level menu)
├── ① 自然语言查询
├── ② 报表表样上传
└── ③ 场景化分析模板中心   ★ Entry 3
    ├── 首页 (/)
    ├── 模板列表 (/templates)
    │   ├── 按场景分类
    │   ├── 按状态
    │   └── 我的 / 团队 / 全部
    ├── 模板详情 (/templates/[id])
    │   ├── 概览 tab
    │   ├── 设计 tab  (Designer)
    │   ├── 绑定 tab  (SemanticBinding)
    │   ├── 试算 tab  (Preview)
    │   ├── 版本 tab  (Version)
    │   └── 审核 tab  (Review)  (仅审核人可见)
    └── 模板运行 (/templates/[id]/run)
        ├── 选参数
        ├── 报表 + 图表 + 摘要
        └── 导出 .xlsx / .pdf / 订阅
```

### 7.2 各页面要点

| 页面 | 关键功能 | 关键交互 |
|---|---|---|
| **首页** | 8 个场景卡片 + 推荐模板 + 最近运行 + 我的草稿 + 待审核 | 场景卡片点击进模板列表;待审核显示数 |
| **模板列表** | 表格 + 筛选(场景/状态/创建人/时间) | 双行卡片,首行预览报表骨架,次行 metadata |
| **模板运行** | 选参数 → 跑 → 报表/图表/摘要 | 摘要可"再生成一次";导出 |
| **模板设计器** | 画布 + 槽位 + DSL 编辑 | 拖拽添加槽位,实时预览样式,AI 辅助配置 |
| **语义绑定页** | 槽位 → 候选 Caliber 列表(LLM 排序) | 选 binding → 标 confirmed |
| **试算预览** | 报表 + 计划 + SQL + 来源 + 异常 | 重试 / 修改 / 提交审核 |
| **治理审核** | 7 项校验 + 备注 + 决策 | 批准 / 驳回(附原因) / 修改建议 |
| **版本页** | 时间线 + diff + 回滚 | 选版本 → 看 snapshot → 回滚确认 |

### 7.3 独立菜单 vs 挂在"智能 BI"下?

**挂在"智能 BI"下作为第三个子项。** 理由:
- 三类入口是**并列关系**,不是包含关系
- 但都是"BI 自助分析"的子能力,统一在 BI 大类下更易理解
- 未来如果加第 4 类(数据探查 / 数据建模)也好挂

```
顶部主导航:  数据开发  |  智能 BI  ▼  |  系统管理
              智能 BI 子项:
                ├── ① 自然语言查询
                ├── ② 报表表样上传
                └── ③ 场景化分析模板中心
```

---

## 8. MVP 范围(11 项已对齐,明确收口)

### 8.1 在 v0.1 Entry 3 MVP

| # | 能力 | 状态 |
|---|---|---|
| 1 | 场景模板列表(8 个预置场景) | ✅ |
| 2 | 新建场景模板 | ✅ |
| 3 | 简单报表布局配置(单层表头,行/列维,合计,小计) | ✅ |
| 4 | 指标槽位配置 | ✅ |
| 5 | 维度槽位配置 | ✅ |
| 6 | 筛选条件槽位配置 | ✅ |
| 7 | 自然语言业务口径输入 | ✅ |
| 8 | AI 解析口径为 DSL(基础 ops:include/exclude/attribution/dedup/grain/time_range) | ✅ |
| 9 | 人工确认语义绑定 | ✅ |
| 10 | 生成 SemanticQueryPlan + 编译 SQL + 试算 | ✅ |
| 11 | 状态机: draft → binding_confirmed → preview_ready → review_pending → approved → published → archived | ✅ |

### 8.2 明确**不在** MVP

- ❌ Excel 字节级导入(走 Entry 2)
- ❌ 多级表头(2 层以上)的样式设计
- ❌ 复杂图表(动态配置图表类型,只做 4 种固定)
- ❌ 调度跑数(月报/周报自动跑)
- ❌ 复杂权限继承(只看 owner 是不是管理员)
- ❌ 跨系统联邦查询
- ❌ 自定义场景分类(只用 8 个预置)
- ❌ 模板复制 / fork
- ❌ 模板评论 / 协作
- ❌ AI 自动推荐模板
- ❌ 业务人员提"指标需求"通道(走单独流程)

---

## 9. 后续开发: 前后端模块优先级

### 9.1 后端模块(预计 7-10 天)

**Phase A: 数据模型 + Caliber DSL (Day 1-2)**
1. `app/models/scenario.py` — 15 个 Pydantic v2 模型(本 spec §4)
2. `app/modules/caliber/dsl.py` — DSL parser(支持 6 个 op:include/exclude/attribution/dedup/grain/time_range)
3. `app/modules/caliber/parser.py` — 自然语言 → DSL(LLM 驱动,Qwen 主,Claude 兜底)
4. SQL migration: `002_scenario_templates.sql` — 6 张新表

**Phase B: 模板 CRUD + 状态机 (Day 3-4)**
5. `app/modules/scenario/repository.py` — CRUD + 版本快照
6. `app/modules/scenario/state_machine.py` — 10 态状态机(本 spec §5)
7. `app/modules/scenario/governance.py` — 7 项校验(本 spec §6.7)
8. `app/api/scenarios.py` — REST: POST/GET/PATCH /api/scenarios/{id}/...

**Phase C: 试算 + 报告 (Day 5-6)**
9. `app/modules/scenario/preview.py` — 调用 Query Engine + Doris 试算
10. `app/modules/scenario/runner.py` — 用发布版本跑数 + 完整审计
11. `app/api/scenario_run.py` — POST /api/scenarios/{id}/run,GET /api/scenario_runs/{id}

**Phase D: 治理 + 版本 (Day 7-8)**
12. `app/modules/scenario/review.py` — 审核流(写 Postgres)
13. `app/modules/scenario/versioning.py` — 快照 + 回滚(semver 1.2.3)
14. `app/api/governance.py` + `app/api/versions.py`

**Phase E: 测试 + 文档 (Day 9-10)**
15. 单元 + 集成 + E2E 测试(50+)
16. 文档更新(CLAUDE.md / dev-notes.md)

### 9.2 前端模块(预计 7-10 天,跟后端并行)

**Phase A: 列表 + 详情骨架 (Day 1-2)**
1. `app/page.tsx` — 智能 BI 主页(三个入口卡片)
2. `app/scenarios/page.tsx` — 模板列表(8 场景分类 + 筛选)
3. `app/scenarios/[id]/page.tsx` — 模板详情容器(5 个 tab)

**Phase B: 模板设计器 (Day 3-5,最复杂)**
4. `components/scenario/CanvasDesigner.tsx` — 画布 + 槽位拖拽
5. `components/scenario/MetricSlotEditor.tsx`
6. `components/scenario/DimensionSlotEditor.tsx`
7. `components/scenario/FilterSlotEditor.tsx`
8. `components/scenario/CaliberEditor.tsx` — 自然语言输入 + DSL 双向

**Phase C: 试算 + 绑定 (Day 6-7)**
9. `components/scenario/SemanticBinding.tsx` — 候选 Caliber 列表 + 确认
10. `components/scenario/Preview.tsx` — 报表 + 计划 + SQL + 异常

**Phase D: 审核 + 版本 (Day 8-9)**
11. `components/scenario/Governance.tsx` — 7 项校验
12. `components/scenario/VersionTimeline.tsx`

**Phase E: 联调 (Day 10)**
13. 与后端联调,加 Playwright E2E

### 9.3 依赖顺序

```
[后端] Phase A (Pydantic + DSL)
   ↓
[后端] Phase B (状态机 + 治理)  ←──→  [前端] Phase A (列表 + 详情)
   ↓
[后端] Phase C (试算)              ←──→  [前端] Phase B (设计器)
   ↓
[后端] Phase D (版本)              ←──→  [前端] Phase D (审核 + 版本)
   ↓
[两边] Phase E (测试)
```

---

## 10. 最终交付摘要

| # | 交付物 | 落地位置 |
|---|---|---|
| 1 | 场景化分析模板中心定位 | 本 spec §0 |
| 2 | 三入口关系 + Entry 3 命名(场景化分析模板中心) | 本 spec §1 |
| 3 | 10 项核心能力边界 | 本 spec §2 |
| 4 | 20 步完整业务流程 | 本 spec §3 |
| 5 | 15 个核心对象 + 类图 | 本 spec §4 |
| 6 | 10 态状态机 | 本 spec §5 |
| 7 | 8 项设计约束 | 本 spec §6 |
| 8 | 8 页面 + 导航 | 本 spec §7 |
| 9 | MVP 11 项 / 不做 11 项 | 本 spec §8 |
| 10 | 后续开发模块清单(后端 16 个 + 前端 13 个,分 5 phase) | 本 spec §9 |

---

## 签字栏

| 角色 | 姓名 | 日期 | 签字 |
|---|---|---|---|
| 产品 Owner | | | |
| 业务负责人 | | | |
| 指标管理员 | | | |
| 技术负责人 | | | |

> 签字 = Entry 3 spec 冻结,可进入实施(预计 2 周 Sprint 2.5)。
