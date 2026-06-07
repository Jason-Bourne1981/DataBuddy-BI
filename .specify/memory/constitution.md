<!--
SYNC IMPACT REPORT
==================
Version: 0.1.0 (initial ratification)
Ratified: 2026-06-07
Last Amended: 2026-06-07
Authoritative source: 15 原则 are the highest-level governance for DataBuddy-BI
Generated: /speckit-constitution invocation

Modified principles: ALL 15 (initial ratification, no prior version)
Added sections: ALL 15 (§一 through §十五)
Removed sections: none
Templates requiring updates:
  ✅ .specify/templates/plan-template.md  — add Constitution Check gates
                                       listing 5 hard rules (below)
  ⚠ .specify/templates/spec-template.md  — already uses MUST-style; no
                                       structural change needed
  ⚠ .specify/templates/tasks-template.md — phase structure is generic;
                                       no change needed for sprint-based work
  ✅ .specify/extensions.yml              — before_constitution hook
                                       (speckit.git.initialize) is
                                       satisfied (git already initialized)

Deferred: none (all 15 principles ratified)
-->

# DataBuddy-BI Constitution

> **Project**: DataBuddy-BI — 面向运营商行业的智能 BI 自助分析工具
> **Position**: 不是普通 ChatBI,也不是传统报表平台,而是支持"自然语言问数 / 固定报表表样解析 / 场景化分析模板"三类入口,并通过指标语义层、语义查询计划、受控 SQL 编译器、执行引擎、报表输出和治理审计,完成**可信、可复用、可追溯**的数据分析。
> **Authority**: 本宪法约束所有后续 spec、plan、task、review 和 acceptance。

---

## 一、产品主线原则(Main Spine)

**唯一合法主线**:

```
业务输入
  → 语义理解
  → 指标语义绑定
  → SemanticQueryPlan
  → QueryCompiler
  → SQL
  → 执行引擎
  → 报表 / 图表 / 摘要输出
  → 审计 / 血缘 / 治理反馈
```

任何功能设计 MUST 沿此主线演进。系统 MUST NOT 退化为以下形态:

1. 普通 ChatBI(无指标语义层、无治理闭环)
2. 普通报表设计器(无业务口径 DSL、无试算审核流)
3. 大模型直接写 SQL 的工具(违反 §四)
4. 无治理的自助造指标平台(违反 §五)
5. 只做 Excel 上传和回填的小工具(缺 NLQ 与场景化模板入口)

---

## 二、三类分析入口原则(Three Entries)

系统 MUST 同时支持三类入口,但三类入口 MUST 复用统一底座。

| 入口 | 用途 | 设计能力 |
|---|---|---|
| **Entry 1 · 自然语言入口** | 即时问答 / 探索式分析 | 无设计能力,LLM 即时拼 |
| **Entry 2 · 固定报表表样入口** | 已有 Excel/Word/PDF/图片表样解析 + 回填 | 无设计能力,只解析已有 |
| **Entry 3 · 场景化分析模板入口** | 在线定义 / 试算 / 治理 / 复用 | **完整设计器 + 治理闭环** |

**共享底座**(三类入口 MUST 复用,不得各自新建):

- Metric Semantic Registry(原 Caliber Library 升级版)
- SemanticBinding
- SemanticQueryPlan
- QueryCompiler
- Query Engine
- Execution Engine
- Report Generator
- Audit / Lineage 体系

> **禁止**:Entry 3 单独新建另一套 Query Engine、Report Engine 或审计体系。

---

## 三、语义优先原则(Semantics-First)

所有分析需求 MUST 先转成语义结构,再生成 SQL。

**正确路径**:

```
业务问题 / 报表槽位 / 场景模板
  → 指标、维度、修饰词、口径绑定
  → SemanticQueryPlan
  → QueryCompiler
  → SQL
```

**禁止路径**:

```
自然语言 / 报表描述 / 业务口径
  → LLM 直接生成最终 SQL
```

**LLM 可参与**:

- 自然语言理解
- 报表结构解析
- 业务口径解析
- 指标候选推荐
- 维度候选推荐
- SemanticQueryPlan 辅助生成
- 执行错误解释
- 分析摘要生成

**LLM MUST NOT**:

- 直接生成最终可执行 SQL
- 绕过 QueryCompiler
- 绕过指标语义绑定
- 自动修改用户业务口径
- 静默修复查询逻辑
- 创建正式指标

---

## 四、SQL 生成原则(SQL via Compiler Only)

系统 MUST 只存在**一条正式 SQL 生成路径**:

```
SemanticQueryPlan
  → QueryCompiler
  → SQL
  → SQL 校验(sqlglot parse + EXPLAIN + 列名核对)
  → 执行引擎
```

**QueryCompiler 是唯一合法 SQL 生成点。**

SQL 生成 MUST 满足:

1. SQL 由受控代码生成,NOT 由大模型直接生成
2. SQL MUST 经过语法校验(sqlglot)
3. SQL MUST 经过字段、表、权限、性能校验
4. SQL MUST 记录血缘(tables_used / columns_used)
5. SQL MUST 可追踪到 SemanticQueryPlan
6. SQL MUST 可追踪到指标、维度、口径绑定
7. SQL 执行失败时 MUST 回弹到可解释错误,NOT 静默修改用户原意

---

## 五、指标语义注册中心原则(Metric Semantic Registry)

原 Caliber Library MUST 升级为 **Metric Semantic Registry**(指标语义注册中心)。

至少管理以下对象:

- `AtomicMetric` — 原子指标
- `DerivedMetric` — 派生指标
- `Modifier` — 修饰词(同环比、TopN 等)
- `Dimension` — 维度
- `BusinessCaliber` — 业务口径
- `DataModelBinding` — 数据模型绑定
- `TimeGrain` — 统计周期
- `FilterDefinition` — 过滤条件定义
- `MetricVersion` — 指标版本
- `MetricOwner` — 指标负责人
- `MetricStatus` — 草稿 / 已发布 / 废弃

**所有入口 MUST 通过 Metric Semantic Registry 进行指标和维度绑定。**

**业务人员 MUST NOT 直接创建正式指标**。业务人员只能:

1. 选择已有标准指标
2. 提出指标需求(走独立需求流程)
3. 创建模板级临时口径
4. 提交指标管理员审核

**正式指标 MUST 由指标管理员发布。**

---

## 六、业务口径 DSL 原则(Caliber DSL)

业务人员可以用自然语言定义业务口径,但系统内部 MUST 转换成受控 DSL。

**业务口径 DSL MUST 满足**:

1. 只能引用 Metric Semantic Registry 中已注册的对象
2. NOT 允许自由 SQL 表达式
3. NOT 允许业务人员直接输入表名、字段名或 SQL 片段
4. `include` / `exclude` / `attribution` / `deduplication` / `time_range` / `grain` 等规则 MUST 使用注册中心中的枚举值
5. AI 解析出的 DSL MUST 经过 schema 校验
6. DSL MUST 人工确认(无 3.25 静默通过)
7. DSL 与已发布指标口径冲突时 MUST 进入治理审核
8. DSL 编译失败时 MUST 回弹到人工确认

**示例 DSL**:

```yaml
business_caliber:
  subject: broadband_customer
  metric: broadband_churn_customer_count
  include_events:
    - broadband_cancel
    - broadband_uninstall
  exclude_events:
    - arrearage_suspend
  attribution:
    region: main_broadband_account_region
  deduplication:
    key: customer_id
    method: count_distinct
  time:
    column_role: event_time
    grain: month
```

DSL 的目标是生成 **SemanticQueryPlan**,NOT 直接生成 SQL。

---

## 七、场景化分析模板原则(ScenarioTemplate)

Entry 3 的核心对象是 `ScenarioTemplate`。

`ScenarioTemplate` 管理**模板定义生命周期**,NOT 管理一次执行。

至少包括:

- 场景分类
- 报表布局
- 指标槽位
- 维度槽位
- 筛选条件槽位
- 业务口径
- 语义绑定
- 查询计划
- 试算结果
- 审核状态
- 模板版本

**已发布模板每次运行时 MUST 生成 `RunContract` 或 `ExecutionContract`。**

关系链:

```
ScenarioTemplate
  → TemplateVersion
  → RunContract / ExecutionContract
  → SemanticQueryPlan
  → QueryTask
  → ExecutionResult
  → ReportOutput
  → Audit / Lineage
```

---

## 八、Contract 原则(Contract Lifecycle)

`Contract` 管理**一次分析需求确认与执行生命周期**。

**Entry 1 / Entry 2**:Contract 记录用户需求 → 解析结果 → 人工确认 → 锁定 → 执行 → 导出。

**Entry 3**:已发布 `ScenarioTemplate` 每次运行 MUST 生成 `RunContract` / `ExecutionContract`,记录:

- 模板版本
- 运行参数
- SemanticQueryPlan
- SQL
- 执行结果
- 数据 hash
- 报表输出
- 图表输出
- 摘要输出
- 执行日志
- 操作人
- 审计信息

**Contract / RunContract 是可追溯执行的核心凭证。**

---

## 九、治理原则(Governance)

系统 MUST 区分五级模板/契约:

| 等级 | 适用范围 | 审核强度 |
|---|---|---|
| 草稿 (Draft) | 仅创建者 | 无需审核 |
| 个人模板 | 显式分享对象 | 轻审核或无需 |
| 团队模板 | 团队成员 | 团队负责人审核 |
| 正式模板 | 全公司 | 业务负责人 + 指标管理员 + 数据负责人 联合审核 |
| 高敏模板 | 涉及敏感数据 | 增加权限管理员审核 |

**正式模板发布前 MUST 经过 10 项治理校验**:

1. 指标绑定校验
2. 维度绑定校验
3. 业务口径 DSL 校验
4. 权限校验
5. SQL 编译校验
6. SQL 执行计划校验
7. 性能校验
8. 数据质量校验
9. 血缘校验
10. 审计记录校验

(其中 1-5 阻塞,6-10 警告但可发布,带标记)

---

## 十、安全原则(Security)

系统 MUST 内置安全约束。

1. **文件上传安全** — 限制文件类型(`.xlsx` / `.xlsm` / `.pdf` 等白名单)、大小(≤ 50MB)、宏隔离(剥离 VBA)、病毒扫描(可选)、解析隔离(临时目录)
2. **Prompt Injection 防护** — 报表文本、Excel 批注、口径说明中可能包含恶意提示词,不能直接信任;所有 LLM 输入 MUST 经过 sanitizer
3. **DSL 白名单校验** — AI 输出的 DSL MUST 经过 schema、枚举、注册中心三类校验
4. **SQL 注入防护** — 用户 MUST NOT 输入 SQL 片段;SQL 只能由 QueryCompiler 生成
5. **权限控制** — 执行前 MUST 校验用户对指标、维度、区域、客户群、明细数据的权限
6. **数据脱敏** — 敏感字段(身份证号、手机号、地址)MUST 脱敏;导出文件 MUST 记录脱敏策略
7. **导出审计** — Excel / PDF 下载 MUST 记录操作人、时间、模板版本、参数、数据 hash
8. **运行审计** — 每次运行 MUST 记录 SemanticQueryPlan、SQL、执行日志、数据来源、行数、耗时、异常

---

## 十一、可追溯原则(Traceability)

**系统的每一次输出 MUST 可解释、可追踪、可复现。**

任何报表结果、图表结果、摘要结论,MUST 能追踪到:

- 用户输入
- 入口类型(NLQ / Excel / ScenarioTemplate)
- 指标语义绑定
- 业务口径
- SemanticQueryPlan
- SQL
- 数据源表
- 数据源字段
- 执行时间
- 执行人
- 模板版本
- 数据 hash
- 输出文件

> **没有审计链路的结果不能作为正式结果发布。**

---

## 十二、MVP 收敛原则(Thin-Slice)

后续开发 MUST 坚持薄切片原则,NOT 一次性做成完整平台。

**Entry 3 分期**(不可跳期):

### Entry3-P0 · 最小可运行闭环

只做:

- 场景模板列表
- 新建模板
- 指标 / 维度 / 筛选条件槽位配置
- 自然语言业务口径输入
- AI 解析为受控 DSL
- 人工确认语义绑定
- 生成 SemanticQueryPlan
- QueryCompiler 编译 SQL
- Doris 试算
- 简单表格预览
- 保存草稿
- 状态流转到 `preview_ready`

P0 不做复杂报表设计器。

### Entry3-P1 · 模板沉淀与治理

- 草稿 / 待审核 / 已发布状态机(完整 10 态)
- 治理审核(7 项阻塞 + 2 警告)
- 模板版本(semver + snapshot)
- 模板运行页
- RunContract
- 执行记录
- Excel / PDF 导出

### Entry3-P2 · 高级报表设计器

- 多级表头
- 合并单元格 / 动态行列
- 小计 / 合计
- 复杂样式
- 图表配置
- 周期调度
- 模板订阅
- 模板协作
- 模板复制 / fork

---

## 十三、架构复用原则(Reuse Over Rebuild)

任何新功能 MUST 优先复用已有模块。

**不得重复建设**:

- Query Engine
- QueryCompiler
- Report Generator
- LLM Gateway
- Metric Semantic Registry
- ExecutionRecord
- Audit / Lineage
- 权限控制
- 文件存储
- 导出服务

如需扩展,MUST 以插件式、模块化方式扩展,NOT 旁路实现。

---

## 十四、验收原则(Acceptance)

每个阶段验收 MUST 回答:

1. ✅ 是否仍然遵守"语义优先、SQL 受控生成"的主线
2. ✅ 是否所有指标和维度都完成语义绑定
3. ✅ 是否没有 LLM 直接生成最终 SQL
4. ✅ 是否没有业务人员直接创建正式指标
5. ✅ 是否每次执行都有审计和血缘
6. ✅ 是否输出结果可解释、可追踪、可复现
7. ✅ 是否遵守 MVP 范围,没有过度开发
8. ✅ 是否通过单元测试、集成测试和端到端测试

**任何一条不满足,MUST 判定为不通过。**

---

## 十五、禁止事项(Forbidden)

以下行为在本项目中**明确禁止**:

1. 禁止 LLM 直接生成最终 SQL 并执行
2. 禁止绕过 Metric Semantic Registry
3. 禁止未绑定指标口径就执行查询
4. 禁止 AI 静默修改用户业务口径
5. 禁止业务人员直接创建正式指标
6. 禁止未审核模板发布为正式模板
7. 禁止没有审计记录的结果导出
8. 禁止 Entry 3 独立建设另一套查询、报表或审计体系
9. 禁止在 P0 阶段开发复杂报表设计器
10. 禁止为了演示效果牺牲架构主线

---

## Governance

本宪法:

- **优先于**所有其他开发实践、code style、PR review 默认行为。
- **修订流程**:任何修改 MUST 由产品 Owner + 技术负责人 + 指标管理员联合签字;MUST 写入 `docs/governance/constitution-amendments.md` 并 bump 版本号。
- **版本策略**:Semantic Versioning (MAJOR.MINOR.PATCH)。
  - **MAJOR**:删除或重新定义任何原则(backward-incompatible)
  - **MINOR**:新增原则或实质性扩展现有原则的指导
  - **PATCH**:澄清、文字修正、typo、不影响语义的小调整
- **合规审查**:每个 PR / sprint review MUST 逐条对照本宪法核对;任何违反 MUST 阻断合并,直至纠正。
- **运行时指导**:本项目用 `CLAUDE.md`(Agent 入口) + `docs/dev-notes.md`(实施笔记)承载运行时开发指导。宪法是最高原则,运行时文档 MUST 与宪法一致。

**Version**: 0.1.0 | **Ratified**: 2026-06-07 | **Last Amended**: 2026-06-07

<!--
Constitution 颁布后,5 hard rules for plan-template.md "Constitution Check" gate:
  1. Semantics-First (§三) — 必须 SemanticQueryPlan → Compiler → SQL
  2. SQL-Compiler-Only (§四) — LLM 永不直接产 SQL
  3. Caliber-Bound (§五) — 所有指标/维度经 Metric Semantic Registry 绑定
  4. Caliber-DSL-Whitelisted (§六) — 业务口径必须 DSL,禁自由 SQL
  5. Audit-Trail-Required (§十一) — 每次执行必须可追溯到 Plan + SQL + 数据 hash
-->
