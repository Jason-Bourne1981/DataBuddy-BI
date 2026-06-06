# DataBuddy-BI · 实施笔记

> 跑实施过程中遇到的真问题、修法和原因,后人接 Sprint 2+ 必读。

## 2026-06-06 · Sprint 1 收尾

### 环境层

| 问题 | 解决 | 教训 |
|---|---|---|
| 机上 `python` 默认指向 Claude Code 自带 hermes venv | `python -m venv .venv`,自建独立 venv 给 DataBuddy | 别污染 harness 自己的 venv,出 bug 难定位 |
| Docker 5432 端口占用名检查 | 用 `docker ps -a --format '{{.Names}}'` 而非 `docker ps \| grep`,容错空 | shell `grep` 在 MingW 上行为不一致 |

### 代码层

#### `parents[N]` 路径算错(踩了 2 次)

`backend/app/api/nlq.py` 想回 repo root 写 `parents[2]`,实际是 `parents[3]`。

```python
# backend/app/api/nlq.py
# __file__ = backend/app/api/nlq.py
# parents[0] = backend/app/api/
# parents[1] = backend/app/
# parents[2] = backend/        ← 错,这是 backend 不是 repo root
# parents[3] = repo root        ← 对
```

规则:从 `backend/xxx/yyy.py` 回 repo root,**永远是 `parents[3]`**。

#### `engine.dispose()` 必须有(踩了 1 次)

SQLAlchemy async engine 是 module-level 单例,跨测试不释放。第二次测试连 PG 时第一次的连接还卡在 `Connection._cancel` 协程里,pytest 报 "coroutine was never awaited" 警告 + 第二次连接超时被 skip。

修:`tests/integration/test_db.py` 加了 `autouse` fixture 在每次测试后 `await engine.dispose()`。

#### `monkeypatch.setattr` 替换 async 方法要小心

```python
# WRONG: 改 class 属性,会传多余的 self
monkeypatch.setattr(LLMClient, "_call_claude", fake_async_fn)
# fake_async_fn(self, prompt) 收到 self
# self._call_claude(prompt) 实际变成 fake_async_fn(self, prompt)
# → TypeError: takes 1 positional argument but 2 were given

# RIGHT: 改 instance 属性,不传 self
c = LLMClient(...)
c._call_claude = fake_async_fn  # noqa: SLF001
# self._call_claude(prompt) 调用 fake_async_fn(prompt)
```

#### LLMClient 必须有 `chat_sync()` 包装

`QueryGenerator.generate()` 是个同步函数(测试方便),但它要调 `LLMClient.chat()`(async)。不能让 generator 整个变 async 把测试都污染了。解法:`chat_sync()` 内部用 `asyncio.run()` 包,如果有正在跑的 event loop 就 raise 提示用 `await chat()`。

#### `COUNT_DISTINCT` 不能直接进 SQL

Caliber 物理 spec 用 `COUNT_DISTINCT` 是个 sentinel 标签(因为 SQL 关键字含 `_`),需要 `_agg_expr()` 翻译成 `COUNT(DISTINCT col)`。这是 spec 的口径约定,不能省。

### 测试层

#### TDD 总是逮到真 bug

- Task 1.5:`_rng_name` 拼写错(本想 `_rng_name`,用到的是 `rng_name`)
- Task 1.5:`all_tables(scale=0.01)` 把 `n_days` 算成 `int(0.3)=0`,生成空表
- Task 1.7:`chat()` 误调用不存在的 `chat_sync()`
- Task 1.9:模板一开始用 `COUNT_DISTINCT(col)` 不是 `COUNT(DISTINCT col)`
- Task 1.10:path `parents[2]` 算错

每个都是 TDD 在生产前 5 分钟抓到的。如果直接写实现,这些 bug 会溜到 Docker 部署阶段才被发现。

#### Skip 是有用的,不是失败

Doris 不可达时 `test_doris_ping_when_reachable` skip 而不是 fail。这是 TDD 的 OK 状态:写完测试 → 它当前是 skip(环境缺) → 等 Docker 起来自动变 pass。如果写成 fail,本地开发会被红一片。

### 提交层

#### 1 task = 1 commit 效果显著

10 个 commit 各自独立可跑,任何一个回滚都不破其他。`git log --oneline` 是一份自解释的"做了什么、为什么做"时间线。

#### commit message 风格保持一致

```
<type>(scope): <subject>

[Plan §Task X.Y] <一句话说明>

- file1: 干了啥
- file2: 干了啥

<关键证据,比如测试结果>
```

这样后人 `git log --oneline` 看到的是任务粒度,不是噪音。

### Sprint 2 衔接

Sprint 2 第一个任务 (2.1) 会读 `app/doris/client.py` 写 parser 用的 SQL 校验。Sprint 2 完成后,Sprint 3 接 Contract 状态机时会复用 1.3 的 `Contract` ORM + 1.8 的 `CaliberRegistry` 做"卡片编辑"校验。

依赖图:
```
Sprint 1 (now)                Sprint 2                   Sprint 3
  app/doris/client.py ────────→ parser/llm_extract.py ──→ contract/state_machine.py
  app/modules/caliber/  ──────→ (Pydantic cards) ────────→ repo.py
  app/api/nlq.py ─────────────→ upload/parse endpoints ─→ execute endpoint
```

### Docker Compose 已知问题

`docker compose config --quiet` 在我机上 OK,但真起 `docker compose up` 时 Doris 健康检查要等 60s+,期间 API 容器会卡在 `depends_on: condition: service_healthy`。Sprint 4 E2E 测试要把这个 wait 时间算进 timeout。

### Windows 下的 Makefile

`make` 默认不装。两条路:
1. 装 make:`choco install make` 或 `scoop install make`
2. 直接看 `Makefile` 把命令复制出来跑(都是一行 `docker` / `python` / `pytest` 命令,可读)

`make help` / `make test` / `make up` 等命令设计为幂等,可重复执行。
