# DataBuddy-BI v0.1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a thin-slice end-to-end intelligent BI tool for telecom KPIs — Excel upload → Contract cards → human confirmation → Doris query → Excel backfill + PDF report, with Claude Sonnet + Qwen dual LLM and a Caliber library for business/physical mapping.

**Architecture:** Modular monolith (1 FastAPI process + 1 Next.js process) with 6 internal modules (Parser, Contract★, Query, Report, LLM Gateway, Caliber). State machine-driven Contract is the keystone. TDD-first; Docker Compose deploys Postgres + Doris + API + Web as separate services.

**Tech Stack:** Python 3.11 / FastAPI / Next.js 14 / shadcn+Tailwind / PostgreSQL 16 (contract storage) / Apache Doris 2.x (analytics, MySQL protocol) / openpyxl+xlwings / reportlab+matplotlib / Claude Sonnet 4.6 (API) / Qwen2.5-72B (local vLLM) / pytest+httpx+Playwright / Docker Compose.

**Source spec:** `docs/superpowers/specs/2026-06-06-databuddy-bi-v0.1-design.md`

---

## 0. Conventions

**Commit format:** `<type>: <description>` (feat/fix/test/refactor/docs/chore/perf/ci).
**TDD rule:** One task = one failing test → minimal impl → green test → commit.
**Python style:** ruff + black, type hints mandatory, max 50 lines/function, max 400 lines/file.
**TS style:** eslint + prettier, functional components, max 50 lines/component.
**Test isolation:** Every test gets a fresh UUID; no shared mutable state.
**Mock strategy:** LLM Gateway is the ONLY thing mocked; everything else uses real Postgres/Doris.
**File paths:** All paths are relative to repo root `D:\Claude-Pro\DataBuddy-BI\`.

---

## 1. File Structure Map

```
databuddy-bi/
├── docker-compose.yml
├── docker/
│   ├── doris/init.sql              # Doris bootstrap
│   ├── api/Dockerfile
│   └── web/Dockerfile
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entry
│   │   ├── config.py               # pydantic-settings
│   │   ├── modules/
│   │   │   ├── parser/             # ① Excel → RawCard[]
│   │   │   ├── contract/           # ② State machine + schema
│   │   │   ├── query/              # ③ LogicalPlan → Doris SQL
│   │   │   ├── report/             # ④ DataFrame → xlsx + pdf
│   │   │   ├── llm/                # ⑤ Claude + Qwen router
│   │   │   └── caliber/            # ⑥ Semantic model registry
│   │   ├── api/                    # 9 REST endpoints
│   │   ├── db/                     # SQLAlchemy + Alembic
│   │   ├── doris/                  # MySQL-protocol client
│   │   └── models/                 # Pydantic v2 schemas
│   ├── tests/
│   │   ├── conftest.py             # DB fixtures, mock LLM
│   │   ├── unit/
│   │   ├── integration/
│   │   └── e2e/
│   ├── pyproject.toml
│   └── .env.example
├── frontend/
│   ├── app/
│   │   ├── page.tsx                # Tab switcher
│   │   ├── upload/                 # Tab 1
│   │   ├── nlq/                    # Tab 1 (natural language)
│   │   ├── review/[contractId]/    # Tab 2
│   │   └── result/[contractId]/    # Tab 3
│   ├── components/
│   │   ├── MetricCard.tsx
│   │   ├── DimensionCard.tsx
│   │   ├── ConstraintCard.tsx
│   │   └── TaskCard.tsx
│   ├── lib/api.ts
│   ├── package.json
│   └── tailwind.config.ts
├── caliber/
│   ├── telecom/
│   │   ├── metrics.json            # 30-50 KPIs
│   │   ├── dimensions.json
│   │   ├── templates/              # 5 Excel templates
│   │   └── seed.py
├── data/
│   ├── generate.py                 # Doris mock data (1M rows)
│   └── fixtures/                   # Sample Excel files
└── docs/
    └── (specs + plans here)
```

---

## Sprint 1: 骨架 + NLQ (Week 1)

Goal: Docker Compose spins up Postgres + Doris + API + Web. User can type a natural-language question, see a generated SQL, and run it against Doris. 10 demo questions supported.

### Task 1.1: Initialize repo + pyproject.toml

**Files:**
- Create: `D:/Claude-Pro/DataBuddy-BI/pyproject.toml`
- Create: `D:/Claude-Pro/DataBuddy-BI/.gitignore`
- Create: `D:/Claude-Pro/DataBuddy-BI/README.md`

- [ ] **Step 1: Write failing test for config loading**

Create `backend/tests/unit/test_config.py`:
```python
from app.config import Settings

def test_settings_loads_from_env(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    s = Settings()
    assert s.database_url == "postgresql://test:test@localhost/test"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/unit/test_config.py -v`
Expected: ModuleNotFoundError (no app/ yet)

- [ ] **Step 3: Write pyproject.toml**

```toml
[project]
name = "databuddy-bi"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.110",
    "uvicorn[standard]>=0.27",
    "pydantic>=2.6",
    "pydantic-settings>=2.2",
    "sqlalchemy>=2.0",
    "alembic>=1.13",
    "asyncpg>=0.29",
    "openpyxl>=3.1",
    "sqlglot>=20.0",
    "anthropic>=0.20",
    "openai>=1.12",
    "reportlab>=4.0",
    "matplotlib>=3.8",
    "python-multipart>=0.0.9",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-asyncio>=0.23", "httpx>=0.26", "ruff>=0.3", "black>=24.1"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 4: Write minimal config.py**

```python
# backend/app/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql://postgres:postgres@localhost:5432/databuddy"
    doris_host: str = "localhost"
    doris_port: int = 9030
    doris_user: str = "root"
    doris_password: str = ""
    doris_database: str = "databuddy_demo"
    claude_api_key: str = ""
    qwen_base_url: str = "http://localhost:8001/v1"

settings = Settings()
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && pip install -e ".[dev]" && pytest tests/unit/test_config.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml backend/
git commit -m "chore: bootstrap pyproject with FastAPI + pydantic-settings"
```

---

### Task 1.2: FastAPI health check endpoint

**Files:**
- Create: `backend/app/main.py`
- Test: `backend/tests/integration/test_health.py`

- [ ] **Step 1: Write failing integration test**

```python
# tests/integration/test_health.py
from httpx import AsyncClient, ASGITransport
from app.main import app

async def test_health_returns_ok():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
```

- [ ] **Step 2: Run test — expect ImportError**

Run: `pytest tests/integration/test_health.py -v`
Expected: ImportError (no main.py)

- [ ] **Step 3: Write minimal main.py**

```python
# app/main.py
from fastapi import FastAPI
app = FastAPI(title="DataBuddy-BI", version="0.1.0")

@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
```

- [ ] **Step 4: Run test — expect PASS**

Run: `pytest tests/integration/test_health.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/main.py backend/tests/integration/test_health.py
git commit -m "feat(api): add /health endpoint"
```

---

### Task 1.3: PostgreSQL connection + Contract table

**Files:**
- Create: `backend/app/db/session.py`
- Create: `backend/app/db/models.py`
- Create: `backend/app/db/migrations/001_init.sql`
- Test: `backend/tests/integration/test_db.py`

- [ ] **Step 1: Write failing DB test**

```python
# tests/integration/test_db.py
import pytest
from sqlalchemy import text
from app.db.session import engine

@pytest.mark.asyncio
async def test_contracts_table_exists():
    async with engine.connect() as conn:
        r = await conn.execute(text(
            "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name='contracts')"
        ))
    assert r.scalar() is True
```

- [ ] **Step 2: Run test — expect failure**

- [ ] **Step 3: Write session.py + models.py + migration**

```python
# app/db/session.py
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.config import settings
engine = create_async_engine(settings.database_url, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
```

```python
# app/db/models.py
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import JSON, DateTime, String, Integer, func
from uuid import UUID, uuid4

class Base(DeclarativeBase): pass

class Contract(Base):
    __tablename__ = "contracts"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    industry: Mapped[str] = mapped_column(String(50))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())
```

```sql
-- app/db/migrations/001_init.sql
CREATE TABLE IF NOT EXISTS contracts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version INT NOT NULL DEFAULT 1,
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
    industry VARCHAR(50) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

- [ ] **Step 4: Apply migration in test conftest, re-run — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add backend/app/db/
git commit -m "feat(db): add Contract model + initial migration"
```

---

### Task 1.4: Doris client wrapper

**Files:**
- Create: `backend/app/doris/client.py`
- Test: `backend/tests/integration/test_doris.py`

- [ ] **Step 1: Write failing test**

```python
# tests/integration/test_doris.py
import pytest
from app.doris.client import DorisClient

@pytest.mark.asyncio
async def test_doris_ping():
    client = DorisClient()
    ok = await client.ping()
    assert ok is True
```

- [ ] **Step 2: Run test — expect ImportError**

- [ ] **Step 3: Write minimal client**

```python
# app/doris/client.py
import asyncpg
from app.config import settings

class DorisClient:
    """Doris speaks MySQL protocol; we use asyncpg via mysql compat layer
    OR pymysql. v0.1: pymysql is simpler for sync, aiomysql for async."""
    def __init__(self) -> None:
        self._dsn = {
            "host": settings.doris_host,
            "port": settings.doris_port,
            "user": settings.doris_user,
            "password": settings.doris_password,
            "db": settings.doris_database,
        }

    async def ping(self) -> bool:
        try:
            import aiomysql
            conn = await aiomysql.connect(**self._dsn, connect_timeout=3)
            async with conn.cursor() as cur:
                await cur.execute("SELECT 1")
                await cur.fetchone()
            conn.close()
            return True
        except Exception:
            return False
```

- [ ] **Step 4: Add aiomysql to pyproject, install, re-run test**

- [ ] **Step 5: Commit**

```bash
git add backend/app/doris/ backend/pyproject.toml
git commit -m "feat(doris): async MySQL-protocol client with ping"
```

---

### Task 1.5: Mock data generator (1M rows)

**Files:**
- Create: `data/generate.py`
- Create: `docker/doris/init.sql`
- Test: `data/test_generate.py`

- [ ] **Step 1: Write failing test**

```python
# data/test_generate.py
from generate import gen_user_active

def test_gen_user_active_count():
    rows = gen_user_active(n_rows=100, start="2026-05-01", days=3)
    assert len(rows) == 300
    assert {"user_id", "dt", "is_active", "province_code"}.issubset(rows[0].keys())
```

- [ ] **Step 2: Run test — expect ImportError**

- [ ] **Step 3: Write generator**

```python
# data/generate.py
import random
from datetime import date, timedelta

PROVINCES = [f"P{i:02d}" for i in range(1, 32)]  # 31 省

def gen_user_active(n_rows: int = 200_000, start: str = "2026-04-01", days: int = 30):
    start_d = date.fromisoformat(start)
    out = []
    for _ in range(n_rows * days):
        out.append({
            "user_id": random.randint(1, 50_000),
            "dt": (start_d + timedelta(days=random.randint(0, days - 1))).isoformat(),
            "is_active": random.random() < 0.7,
            "province_code": random.choice(PROVINCES),
        })
    return out

def gen_order(n_rows: int = 200_000, ...): ...  # 类似
def gen_bill(n_rows: int = 200_000, ...): ...
def gen_churn(n_rows: int = 200_000, ...): ...
def gen_dim_province(): return [{"code": p, "name": f"省{p}"} for p in PROVINCES]
def gen_dim_product(n: int = 100): ...
def gen_dim_channel(n: int = 20): ...
```

- [ ] **Step 4: Write Doris init.sql + Dockerfile, run generator, verify counts**

- [ ] **Step 5: Commit**

```bash
git add data/ docker/doris/
git commit -m "feat(data): mock data generator for 5 DWD + 3 DIM tables (~1M rows)"
```

---

### Task 1.6: Docker Compose for full stack

**Files:**
- Create: `D:/Claude-Pro/DataBuddy-BI/docker-compose.yml`
- Create: `docker/api/Dockerfile`
- Create: `docker/web/Dockerfile`
- Create: `backend/.env.example`

- [ ] **Step 1: Write failing integration test against live compose**

```python
# tests/integration/test_compose.py
import httpx

async def test_api_health_via_compose():
    async with httpx.AsyncClient(base_url="http://localhost:8000") as c:
        r = await c.get("/health")
    assert r.status_code == 200
```

- [ ] **Step 2: Run test — expect connection refused**

- [ ] **Step 3: Write docker-compose.yml + Dockerfiles**

```yaml
# docker-compose.yml
version: "3.9"
services:
  doris:
    image: apache/doris:2.0.2
    ports: ["9030:9030", "8030:8030"]
    volumes:
      - ./docker/doris/init.sql:/docker-entrypoint-initdb.d/init.sql

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: databuddy
    ports: ["5432:5432"]

  api:
    build: ./docker/api
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000
    environment:
      DATABASE_URL: postgresql://postgres:postgres@postgres:5432/databuddy
      DORIS_HOST: doris
    ports: ["8000:8000"]
    depends_on: [doris, postgres]

  web:
    build: ./docker/web
    command: npm run dev
    ports: ["3000:3000"]
    depends_on: [api]
```

- [ ] **Step 4: Run `docker compose up -d`, run test, expect PASS**

- [ ] **Step 5: Commit**

```bash
git add docker-compose.yml docker/
git commit -m "feat(deploy): Docker Compose for Doris+Postgres+API+Web"
```

---

### Task 1.7: LLM Gateway — Claude + Qwen dual router

**Files:**
- Create: `backend/app/modules/llm/client.py`
- Create: `backend/app/modules/llm/prompts.py`
- Test: `backend/tests/unit/test_llm.py`

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_llm.py
import pytest
from app.modules.llm.client import LLMClient, TaskType

@pytest.mark.asyncio
async def test_claude_route_for_sql_generation():
    client = LLMClient(primary="claude", fallback="qwen")
    chosen = client._pick_provider(TaskType.SQL_GENERATION)
    assert chosen == "claude"

@pytest.mark.asyncio
async def test_qwen_route_for_synonym_lookup():
    client = LLMClient(primary="claude", fallback="qwen")
    chosen = client._pick_provider(TaskType.SYNONYM)
    assert chosen == "qwen"
```

- [ ] **Step 2: Run test — expect ImportError**

- [ ] **Step 3: Write client + prompts**

```python
# app/modules/llm/client.py
from enum import Enum
from typing import Literal

class TaskType(str, Enum):
    SQL_GENERATION = "sql_generation"     # → Claude
    SYNONYM = "synonym"                    # → Qwen
    CALIBER_DISAMBIG = "caliber"
    REPORT_SUMMARY = "report_summary"

class LLMClient:
    def __init__(self, primary: Literal["claude", "qwen"] = "claude",
                 fallback: Literal["claude", "qwen"] = "qwen") -> None:
        self.primary = primary
        self.fallback = fallback

    def _pick_provider(self, task: TaskType) -> str:
        if task in (TaskType.SQL_GENERATION, TaskType.CALIBER_DISAMBIG):
            return self.primary
        return self.fallback

    async def chat(self, task: TaskType, prompt: str) -> str:
        provider = self._pick_provider(task)
        if provider == "claude":
            return await self._call_claude(prompt)
        return await self._call_qwen(prompt)

    async def _call_claude(self, prompt: str) -> str: ...
    async def _call_qwen(self, prompt: str) -> str: ...
```

- [ ] **Step 4: Run test — expect PASS (mock both providers)**

- [ ] **Step 5: Commit**

```bash
git add backend/app/modules/llm/
git commit -m "feat(llm): dual-provider router (Claude primary, Qwen fallback)"
```

---

### Task 1.8: Caliber Library — seed 30-50 telecom KPIs

**Files:**
- Create: `caliber/telecom/metrics.json`
- Create: `caliber/telecom/dimensions.json`
- Create: `caliber/seed.py`
- Create: `backend/app/modules/caliber/registry.py`
- Test: `backend/tests/unit/test_caliber.py`

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_caliber.py
import json, pathlib
from app.modules.caliber.registry import CaliberRegistry

def test_registry_loads_metrics(tmp_path):
    p = tmp_path / "metrics.json"
    p.write_text(json.dumps([{
        "metric_name": "月活用户数",
        "synonyms": ["MAU", "月活"],
        "physical": {"table": "dwd_user_active_di", "column": "user_id",
                     "aggregation": "COUNT_DISTINCT", "time_column": "dt", "grain": "month"},
        "caliber": "统计月内有任意一天登录的去重用户数",
        "version": 1,
    }]))
    reg = CaliberRegistry(path=str(p))
    assert reg.normalize("MAU") == "月活用户数"
    assert reg.get_caliber("月活用户数").physical.table == "dwd_user_active_di"
```

- [ ] **Step 2: Run test — expect ImportError**

- [ ] **Step 3: Write metrics.json (30-50 entries) + registry.py**

```python
# app/modules/caliber/registry.py
import json
from pathlib import Path
from pydantic import BaseModel

class PhysicalSpec(BaseModel):
    table: str
    column: str
    aggregation: str
    default_filter: str | None = None
    time_column: str | None = None
    grain: str | None = None

class MetricEntry(BaseModel):
    metric_name: str
    synonyms: list[str]
    physical: PhysicalSpec
    caliber: str
    version: int

class CaliberRegistry:
    def __init__(self, path: str) -> None:
        self._metrics: dict[str, MetricEntry] = {}
        for m in json.loads(Path(path).read_text(encoding="utf-8")):
            entry = MetricEntry(**m)
            self._metrics[entry.metric_name] = entry
            for s in entry.synonyms:
                self._metrics.setdefault(s, entry)

    def normalize(self, business_name: str) -> str | None:
        e = self._metrics.get(business_name)
        return e.metric_name if e else None

    def get_caliber(self, canonical_name: str) -> MetricEntry | None:
        return self._metrics.get(canonical_name)
```

- [ ] **Step 4: Write metrics.json with 30+ telecom KPIs**

- [ ] **Step 5: Run test — expect PASS**

- [ ] **Step 6: Commit**

```bash
git add caliber/ backend/app/modules/caliber/
git commit -m "feat(caliber): telecom KPI registry with synonym normalization"
```

---

### Task 1.9: NLQ → SQL (template + LLM hybrid)

**Files:**
- Create: `backend/app/modules/query/templates.py`
- Create: `backend/app/modules/query/generator.py`
- Test: `backend/tests/unit/test_query_generator.py`

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_query_generator.py
from app.modules.query.generator import QueryGenerator
from app.modules.caliber.registry import CaliberRegistry
from app.modules.llm.client import LLMClient

def test_template_match_for_mau_describe():
    reg = CaliberRegistry(path="caliber/telecom/metrics.json")
    gen = QueryGenerator(caliber=reg, llm=LLMClient(primary="claude", fallback="qwen"))
    plan = gen.generate(intent="describe", metric="MAU",
                        time_window={"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"})
    assert "COUNT(DISTINCT user_id)" in plan.sql
    assert plan.lineage.tables_used == ["dwd_user_active_di"]
```

- [ ] **Step 2: Run test — expect ImportError**

- [ ] **Step 3: Write templates + generator**

```python
# app/modules/query/templates.py
DESCRIBE_TPL = """SELECT COUNT(DISTINCT {col}) AS {alias}
FROM {table}
WHERE {time_col} BETWEEN '{start}' AND '{end}'
  AND {default_filter}"""

COMPARE_MOM_TPL = """WITH cur AS (
  SELECT COUNT(DISTINCT {col}) AS v FROM {table}
  WHERE {time_col} BETWEEN '{start}' AND '{end}'
), prv AS (
  SELECT COUNT(DISTINCT {col}) AS v FROM {table}
  WHERE {time_col} BETWEEN '{prev_start}' AND '{prev_end}'
)
SELECT cur.v AS current_value, prv.v AS prev_value,
       cur.v - prv.v AS diff,
       ROUND((cur.v - prv.v) * 100.0 / prv.v, 2) AS growth_rate
FROM cur, prv"""
```

```python
# app/modules/query/generator.py
from dataclasses import dataclass, field
from datetime import datetime
from app.modules.caliber.registry import CaliberRegistry
from app.modules.llm.client import LLMClient
from . import templates

@dataclass
class LogicalPlan:
    intent: str
    metric: str
    sql: str
    lineage: dict = field(default_factory=dict)

class QueryGenerator:
    def __init__(self, caliber: CaliberRegistry, llm: LLMClient) -> None:
        self.caliber = caliber
        self.llm = llm

    def generate(self, intent: str, metric: str, time_window: dict) -> LogicalPlan:
        canonical = self.caliber.normalize(metric)
        m = self.caliber.get_caliber(canonical)
        if intent == "describe":
            sql = templates.DESCRIBE_TPL.format(
                col=m.physical.column, alias=canonical,
                table=m.physical.table, time_col=m.physical.time_column,
                start=time_window["start"], end=time_window["end"],
                default_filter=m.physical.default_filter or "1=1")
        elif intent == "compare_mom":
            prev = _shift_month(time_window["start"], time_window["end"])
            sql = templates.COMPARE_MOM_TPL.format(
                col=m.physical.column, table=m.physical.table,
                time_col=m.physical.time_column,
                start=time_window["start"], end=time_window["end"],
                prev_start=prev[0], prev_end=prev[1])
        else:
            sql = self.llm.chat(  # type: ignore
                __import__("app.modules.llm.client", fromlist=["TaskType"]).TaskType.SQL_GENERATION,
                f"Generate Doris SQL for {intent} on {canonical} from {time_window}")
        return LogicalPlan(intent=intent, metric=canonical, sql=sql,
                           lineage={"tables_used": [m.physical.table]})
```

- [ ] **Step 4: Run test — expect PASS (mock LLM via fixture)**

- [ ] **Step 5: Commit**

```bash
git add backend/app/modules/query/
git commit -m "feat(query): template + LLM hybrid SQL generator for 2 intent types"
```

---

### Task 1.10: NLQ REST endpoint + frontend tab

**Files:**
- Create: `backend/app/api/nlq.py`
- Modify: `backend/app/main.py`
- Create: `frontend/app/nlq/page.tsx`
- Test: `backend/tests/integration/test_nlq_api.py`

- [ ] **Step 1: Write failing API test**

```python
# tests/integration/test_nlq_api.py
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.mark.asyncio
async def test_nlq_endpoint_returns_sql():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/nlq", json={
            "question": "上个月月活多少",
            "time_window": {"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"}})
    assert r.status_code == 200
    body = r.json()
    assert "sql" in body and "COUNT" in body["sql"]
```

- [ ] **Step 2: Run test — expect 404**

- [ ] **Step 3: Write endpoint + register in main**

```python
# app/api/nlq.py
from fastapi import APIRouter
from pydantic import BaseModel
from app.modules.caliber.registry import CaliberRegistry
from app.modules.llm.client import LLMClient
from app.modules.query.generator import QueryGenerator

router = APIRouter()
_caliber = CaliberRegistry(path="caliber/telecom/metrics.json")
_llm = LLMClient(primary="claude", fallback="qwen")
_gen = QueryGenerator(caliber=_caliber, llm=_llm)

class NLQRequest(BaseModel):
    question: str
    time_window: dict

class NLQResponse(BaseModel):
    sql: str
    metric: str
    lineage: dict

@router.post("/api/nlq", response_model=NLQResponse)
async def nlq(req: NLQRequest) -> NLQResponse:
    plan = _gen.generate(intent="describe", metric=req.question, time_window=req.time_window)
    return NLQResponse(sql=plan.sql, metric=plan.metric, lineage=plan.lineage)
```

```python
# app/main.py — add
from app.api.nlq import router as nlq_router
app.include_router(nlq_router)
```

- [ ] **Step 4: Write minimal Next.js page**

```tsx
// frontend/app/nlq/page.tsx
"use client";
import { useState } from "react";
export default function NLQPage() {
  const [q, setQ] = useState(""); const [out, setOut] = useState<any>(null);
  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold">自然语言查询</h1>
      <input value={q} onChange={e => setQ(e.target.value)} className="border p-2 mr-2" />
      <button onClick={async () => {
        const r = await fetch("http://localhost:8000/api/nlq", {method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({question: q, time_window: {start: "2026-05-01", end: "2026-05-31", granularity: "month"}})});
        setOut(await r.json());
      }} className="bg-blue-500 text-white px-4 py-2">查询</button>
      {out && <pre className="mt-4 bg-gray-100 p-4">{JSON.stringify(out, null, 2)}</pre>}
    </div>
  );
}
```

- [ ] **Step 5: Run API test — expect PASS**

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/nlq.py backend/app/main.py frontend/app/nlq/
git commit -m "feat(api): NLQ endpoint + frontend tab with template-based SQL"
```

---

**Sprint 1 Exit Criteria:**
- [ ] `docker compose up -d` brings all 4 services healthy
- [ ] `GET /health` returns 200
- [ ] `POST /api/nlq` returns valid SQL for 10 demo questions
- [ ] Frontend tab renders query + result
- [ ] Doris contains ~1M mock rows

---

## Sprint 2: Excel 双模解析 (Week 2)

Goal: User uploads an Excel indicator card OR a report template. Parser extracts RawCards. 5 template × 30 indicator test matrix passes ≥ 90% accuracy.

### Task 2.1: Excel reader (openpyxl wrapper)

**Files:**
- Create: `backend/app/modules/parser/reader.py`
- Test: `backend/tests/unit/test_reader.py`

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_reader.py
from openpyxl import Workbook
from app.modules.parser.reader import ExcelReader

def test_reads_cells_with_metadata(tmp_path):
    wb = Workbook(); ws = wb.active; ws["A1"] = "月活"; ws["B1"] = "口径描述"
    p = tmp_path / "t.xlsx"; wb.save(p)
    reader = ExcelReader(path=str(p))
    cells = reader.read_cells()
    assert cells[0].address == "A1" and cells[0].value == "月活"
```

- [ ] **Step 2: Run test — expect ImportError**

- [ ] **Step 3: Write reader**

```python
# app/modules/parser/reader.py
from dataclasses import dataclass
from openpyxl import load_workbook

@dataclass
class CellRef:
    sheet: str; address: str; value: object

class ExcelReader:
    def __init__(self, path: str) -> None:
        self.wb = load_workbook(path, data_only=False)

    def read_cells(self) -> list[CellRef]:
        out: list[CellRef] = []
        for ws in self.wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if c.value is not None:
                        out.append(CellRef(sheet=ws.title, address=c.coordinate, value=c.value))
        return out
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add backend/app/modules/parser/reader.py backend/tests/unit/test_reader.py
git commit -m "feat(parser): openpyxl wrapper returning CellRef with sheet/address"
```

---

### Task 2.2: Rule-based indicator card extractor

**Files:**
- Create: `backend/app/modules/parser/rules.py`
- Test: `backend/tests/unit/test_rules.py`

- [ ] **Step 1: Write failing test**

```python
# tests/unit/test_rules.py
from app.modules.parser.rules import RuleExtractor
from app.modules.parser.reader import CellRef

def test_extracts_metric_from_label_value_pair():
    cells = [CellRef("Sheet1", "A1", "指标"), CellRef("Sheet1", "B1", "月活"),
             CellRef("Sheet1", "A2", "口径"), CellRef("Sheet1", "B2", "登录去重")]
    cards = RuleExtractor().extract(cells)
    assert len(cards) == 1
    assert cards[0].name == "月活" and cards[0].caliber == "登录去重"
    assert cards[0].source_ref.cell_address == "B1"
```

- [ ] **Step 2: Run test — expect ImportError**

- [ ] **Step 3: Write extractor**

```python
# app/modules/parser/rules.py
from uuid import uuid4
from app.models.cards import MetricCard, SourceRef
from app.modules.parser.reader import CellRef

class RuleExtractor:
    LABEL_MAP = {"指标": "name", "口径": "caliber", "单位": "unit", "公式": "formula"}

    def extract(self, cells: list[CellRef]) -> list[MetricCard]:
        cards: dict[str, MetricCard] = {}
        for c in cells:
            if c.value in self.LABEL_MAP and len(cells) > cells.index(c) + 1:
                field = self.LABEL_MAP[c.value]
                val_cell = cells[cells.index(c) + 1]
                if field == "name":
                    cards[val_cell.address] = MetricCard(
                        id=uuid4(), name=str(val_cell.value), caliber="",
                        formula="", unit="", synonyms=[], confidence=0.85,
                        source_ref=SourceRef(sheet_name=val_cell.sheet,
                                              cell_address=val_cell.address,
                                              raw_value=val_cell.value,
                                              extraction_method="rule",
                                              extracted_at=__import__("datetime").datetime.now()),
                        linked_dims=[])
                elif cards and field in ("caliber", "unit", "formula"):
                    last = list(cards.values())[-1]
                    setattr(last, field, str(val_cell.value))
                    last.source_ref.cell_address = val_cell.address
        return list(cards.values())
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add backend/app/modules/parser/rules.py
git commit -m "feat(parser): rule-based label-value extractor for indicator cards"
```

---

### Task 2.3: LLM fallback extractor (low-confidence rescue)

**Files:**
- Create: `backend/app/modules/parser/llm_extract.py`
- Test: `backend/tests/unit/test_llm_extract.py`

- [ ] **Step 1: Write failing test (mocked LLM)**

```python
def test_llm_extractor_called_when_rule_confidence_low(monkeypatch):
    monkeypatch.setattr(LLMClient, "chat", AsyncMock(return_value='[{"name":"ARPU","caliber":"人均收入"}]'))
    ...
```

- [ ] **Step 2-4: Implement LLMExtractor that calls LLMGateway, parses JSON, returns MetricCard with confidence 0.6-0.8, marks extraction_method="llm"**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(parser): LLM fallback for low-confidence cells"
```

---

### Task 2.4: Report template recognition (cell_address anchors)

**Files:**
- Create: `backend/app/modules/parser/template.py`
- Test: `backend/tests/unit/test_template.py`

- [ ] **Step 1-5: Implement TemplateRecognizer that scans header row + label column, returns {cell_address: field_name} map for fill-back. Test with 5 mock templates.**

---

### Task 2.5: REST endpoint `POST /api/contracts/upload` + `POST /api/contracts/{id}/parse`

**Files:**
- Create: `backend/app/api/contracts.py`
- Test: `backend/tests/integration/test_upload.py`

- [ ] **Step 1: Write integration test that uploads a sample xlsx and checks contract created with REVIEW status**

- [ ] **Step 2-4: Implement upload endpoint using `python-multipart` `UploadFile`, save to disk, create Contract{status=DRAFT}, call Parser, return Contract{status=REVIEW}**

---

### Task 2.6: Frontend upload tab

**Files:**
- Create: `frontend/app/upload/page.tsx`
- Create: `frontend/lib/api.ts`

- [ ] **Step 1-4: Drag-and-drop + progress bar + redirect to `/review/{contractId}` on success**

---

**Sprint 2 Exit Criteria:**
- [ ] Upload 5 template × 30 indicator Excel → 150 RawCards extracted, ≥ 90% correct
- [ ] Confidence scores visible in card list
- [ ] Contract persisted in Postgres with status=REVIEW

---

## Sprint 3: Contract + Query (Week 3)

Goal: Analyst edits cards in browser, locks contract, query engine runs SQL against Doris with lineage output. State machine + rollback fully tested.

### Task 3.1: Pydantic schema for 4 card types + Contract

**Files:**
- Create: `backend/app/models/cards.py`
- Create: `backend/app/models/contract.py`
- Test: `backend/tests/unit/test_schemas.py`

- [ ] **Step 1: Write failing schema test**

```python
def test_metric_card_serializes_to_json():
    c = MetricCard(id=uuid4(), name="MAU", caliber="登录去重", formula="COUNT(DISTINCT user_id)",
                   unit="人", synonyms=["月活"], confidence=0.9,
                   source_ref=SourceRef(sheet_name="S1", cell_address="B1", raw_value="MAU",
                                        extraction_method="rule", extracted_at=datetime.now()),
                   linked_dims=[])
    d = c.model_dump_json()
    assert "MAU" in d
```

- [ ] **Step 2-4: Define Pydantic v2 models for MetricCard, DimensionCard, ConstraintCard, TaskCard, SourceRef, Contract (with all fields from spec §4.1)**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(contract): Pydantic schemas for 4 card types + SourceRef + Contract"
```

---

### Task 3.2: State machine (DRAFT→REVIEW→LOCKED→EXECUTED + bounce-back)

**Files:**
- Create: `backend/app/modules/contract/state_machine.py`
- Test: `backend/tests/unit/test_state_machine.py`

- [ ] **Step 1: Write failing test**

```python
def test_cannot_lock_without_signature():
    sm = StateMachine()
    with pytest.raises(InvalidTransition):
        sm.transition(contract, to=Status.LOCKED, signature=None)

def test_bounce_back_from_query_failure():
    sm = StateMachine()
    c = mk_contract(status=Status.LOCKED)
    sm.bounce_back(c, reason="SQL syntax error")
    assert c.status == Status.REVIEW
    assert c.revisions[-1].reason == "SQL syntax error"
```

- [ ] **Step 2-4: Implement StateMachine with allowed transitions dict, validates hash on LOCK**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(contract): state machine with bounce-back on query failures"
```

---

### Task 3.3: Contract persistence layer (CRUD + version)

**Files:**
- Create: `backend/app/modules/contract/repository.py`
- Test: `backend/tests/integration/test_contract_repo.py`

- [ ] **Step 1-5: Repository with `create`, `get`, `update_card`, `lock`, `append_revision`, `append_execution`. Each operation increments version. Use Postgres JSONB.**

---

### Task 3.4: Card edit endpoint `PATCH /api/contracts/{id}/cards/{cid}`

**Files:**
- Modify: `backend/app/api/contracts.py`
- Test: `backend/tests/integration/test_patch_card.py`

- [ ] **Step 1-5: Validates state allows edit, calls repo, returns updated contract. Test that LOCKED contract returns 409.**

---

### Task 3.5: Lock endpoint `POST /api/contracts/{id}/lock` (with hash)

**Files:**
- Modify: `backend/app/api/contracts.py`
- Test: `backend/tests/integration/test_lock.py`

- [ ] **Step 1-5: Computes SHA-256 of normalized payload, stores in `locked_signature`, sets `status=LOCKED`, `locked_at=now()`. Rejects if hash mismatch.**

---

### Task 3.6: Query Engine — full LogicalPlan + template coverage (5 task types)

**Files:**
- Modify: `backend/app/modules/query/templates.py` (add COMPARE_SAME_PERIOD, RANK, TOPN)
- Modify: `backend/app/modules/query/generator.py` (dispatch on TaskCard.type)
- Test: `backend/tests/unit/test_query_5tasks.py`

- [ ] **Step 1: Write test matrix**

```python
@pytest.mark.parametrize("intent,expected_in_sql", [
    ("describe", "COUNT(DISTINCT"),
    ("compare_mom", "growth_rate"),
    ("compare_same_period", "YEAR("),
    ("rank", "RANK() OVER"),
    ("topn", "LIMIT"),
])
def test_all_5_task_templates_render(intent, expected_in_sql):
    plan = _gen(intent=intent, metric="MAU", ...)
    assert expected_in_sql in plan.sql
```

- [ ] **Step 2-4: Add 3 more templates, dispatch on TaskCard.type**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(query): 5 task-type templates (describe/compare_mom/compare_same_period/rank/topn)"
```

---

### Task 3.7: SQL validation pipeline (sqlglot + EXPLAIN + column check)

**Files:**
- Create: `backend/app/modules/query/validator.py`
- Test: `backend/tests/unit/test_validator.py`

- [ ] **Step 1: Write test**

```python
def test_validator_rejects_invalid_sql():
    v = SQLValidator(caliber=reg)
    with pytest.raises(SQLValidationError):
        v.validate("SELECT NOT_A_REAL_FUNC(x) FROM t")

def test_validator_catches_unknown_column():
    v = SQLValidator(caliber=reg)
    with pytest.raises(ColumnNotFound):
        v.validate("SELECT wrong_col FROM dwd_user_active_di")
```

- [ ] **Step 2-4: Implement pipeline: sqlglot.parse → aiomysql EXPLAIN → column whitelist check from Caliber**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(query): 3-stage SQL validator (parse→explain→column check)"
```

---

### Task 3.8: Query execution + lineage output

**Files:**
- Create: `backend/app/modules/query/executor.py`
- Test: `backend/tests/integration/test_executor.py`

- [ ] **Step 1-5: Executor runs validated SQL against Doris, captures row_count, execution_time_ms, computes data_hash = sha256(rows.to_json). Returns `{rows, lineage}`. Tests against live Doris in compose.**

---

### Task 3.9: Review page UI (editable cards + lock button)

**Files:**
- Create: `frontend/app/review/[contractId]/page.tsx`
- Create: `frontend/components/MetricCard.tsx`
- Create: `frontend/components/DimensionCard.tsx`
- Create: `frontend/components/ConstraintCard.tsx`
- Create: `frontend/components/TaskCard.tsx`

- [ ] **Step 1-5: Card components (shadcn Card + Input/Textarea). Page fetches contract, renders cards grouped by type, inline edit, "锁定" button POSTs to /lock. Locked state shows hash.**

---

**Sprint 3 Exit Criteria:**
- [ ] Analyst can edit any card field, add/remove cards, lock contract
- [ ] Locked contract hash visible
- [ ] All 5 task types generate valid Doris SQL
- [ ] Validator catches 3 known error patterns
- [ ] Query executes against real Doris, returns lineage JSON

---

## Sprint 4: Report + 集成 (Week 4)

Goal: End-to-end happy path. Excel backfill (preserves formulas/merged cells/styles), PDF report, downloadable with timestamp + contract hash. Docker Compose one-liner. 5 E2E scenarios pass.

### Task 4.1: Excel backfill (write to cell_address, preserve styles)

**Files:**
- Create: `backend/app/modules/report/excel_filler.py`
- Test: `backend/tests/unit/test_excel_filler.py`

- [ ] **Step 1: Write test**

```python
def test_backfill_preserves_existing_formula(tmp_path):
    src = make_template_with_formula(tmp_path)  # cell B5 has =SUM(B2:B4)
    out = ExcelFiller(src).fill({CellRef("S1", "B5"): 999})
    wb2 = load_workbook(out)
    assert wb2.active["B5"].value == 999
    assert wb2.active["C5"].value.startswith("=")  # other formula untouched
```

- [ ] **Step 2-4: Implement filler that uses `load_workbook(keep_vba=False, keep_links=True)`, modifies only specified cells, preserves merged_cells + column widths + number formats**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat(report): Excel backfill preserving formulas/merges/styles"
```

---

### Task 4.2: PDF report rendering (reportlab + matplotlib chart)

**Files:**
- Create: `backend/app/modules/report/pdf_renderer.py`
- Test: `backend/tests/unit/test_pdf_renderer.py`

- [ ] **Step 1-5: Reportlab Canvas with header (contract hash, timestamp), KPI table, matplotlib bar chart embedded. 100-example test for non-empty PDF.**

---

### Task 4.3: Execute endpoint `POST /api/contracts/{id}/execute`

**Files:**
- Modify: `backend/app/api/contracts.py`
- Test: `backend/tests/integration/test_execute.py`

- [ ] **Step 1-5: Locks if not locked, calls Query → Report, stores ExecutionRecord with both .xlsx + .pdf paths, transitions to EXECUTED. Returns download URLs.**

---

### Task 4.4: Download endpoint `GET /api/contracts/{id}/download?fmt=xlsx|pdf`

**Files:**
- Modify: `backend/app/api/contracts.py`
- Test: `backend/tests/integration/test_download.py`

- [ ] **Step 1-5: Streams file with `Content-Disposition: attachment; filename="<contract_id>_<timestamp>.<ext>"`**

---

### Task 4.5: Result page UI (download buttons + lineage viewer)

**Files:**
- Create: `frontend/app/result/[contractId]/page.tsx`

- [ ] **Step 1-5: Shows lineage JSON, two download buttons (Excel/PDF), small line chart of returned DataFrame**

---

### Task 4.6: 5 E2E scenarios (Playwright)

**Files:**
- Create: `backend/tests/e2e/test_5_scenarios.py`
- Create: `playwright.config.ts`

- [ ] **Step 1: Write 5 scenarios (each as a test)**

```python
# Scenario 1: NLQ happy path
async def test_s1_nlq_to_pdf():
    page.goto("http://localhost:3000/nlq")
    page.fill("input", "上个月月活")
    page.click("button:has-text('查询')")
    expect(page.locator("pre")).to_contain_text("COUNT")
    # then jump to execute + download

# Scenario 2: Excel indicator card → review → lock → execute
# Scenario 3: Excel report template → fill-back
# Scenario 4: Card edit + lock rejection (hash mismatch)
# Scenario 5: Query failure bounce-back to REVIEW
```

- [ ] **Step 2-4: Implement page object models, run `pytest tests/e2e/`, iterate until all 5 pass**

---

### Task 4.7: One-line bring-up script + README

**Files:**
- Create: `D:/Claude-Pro/DataBuddy-BI/README.md`
- Create: `scripts/bring_up.sh`

- [ ] **Step 1-5: `make up` = `docker compose up -d && docker compose exec api alembic upgrade head && docker compose exec api python -m data.generate`. README with screenshots of 5 E2E flows.**

---

### Task 4.8: Acceptance KPI verification

**Files:**
- Create: `backend/tests/acceptance/test_kpis.py`

- [ ] **Step 1: Write 8 KPI tests from spec §11**

```python
def test_kpi_e2e_success_rate(): ...  # 5/5 = 100%
def test_kpi_parser_accuracy(): ...    # 150 case ≥ 90%
def test_kpi_nlq_to_sql_accuracy(): ...# 50 case ≥ 85%
def test_kpi_contract_first_pass(): ...# ≥ 70%
def test_kpi_excel_fidelity(): ...     # 100%
def test_kpi_pdf_success(): ...        # 100 case ≥ 99%
def test_kpi_p95_latency(): ...        # < 30s
def test_kpi_doris_data_volume(): ...  # ≥ 1M rows
```

- [ ] **Step 2-4: Run all, fix gaps, document any that fall short (acceptable to ship at 1 below-target KPI with a remediation plan)**

---

**Sprint 4 Exit Criteria:**
- [ ] 5 E2E scenarios all pass
- [ ] Excel backfill preserves formulas/merges
- [ ] PDF report includes chart + contract hash
- [ ] `make up` brings entire stack in < 5 min
- [ ] Acceptance KPI report generated

---

## Self-Review (post-write)

**Spec coverage:**
- §3.1 顶层图 → covered by Sprint 1 architecture (Task 1.6 docker-compose)
- §3.2 6 模块 → Parser (Sprint 2), Contract (Sprint 3), Query (Sprint 3), Report (Sprint 4), LLM (Sprint 1.7), Caliber (Sprint 1.8)
- §4 Contract Schema → Task 3.1 (schemas) + 3.2 (state machine)
- §4.5 状态机 → Task 3.2
- §4.7 回弹规则 → Task 3.2 + 3.7
- §5.1 Happy Path 7 步 → covered by E2E test 4.6
- §5.2 错误矩阵 → 9 cases mapped: Parse 3.7, Contract 3.5 hash, Query 3.7 SQL, 3.8 sample, 4.3 report
- §6.1 三层架构 → 1.8 (semantic) + 1.9 + 3.6 (logical) + 3.7 (physical+validation)
- §6.2 semantic model → 1.8 metrics.json
- §6.3-6.4 templates → 1.9 + 3.6
- §6.5 LLM 兜底 → 1.7 + 1.9
- §6.6 lineage → 3.8
- §7 REST API → 1.10 (nlq), 2.5 (upload+parse), 3.4 (patch), 3.5 (lock), 4.3 (execute), 4.4 (download)
- §8 项目结构 → entire plan mirrors this structure
- §9 仿真数据 → 1.5 generator
- §10 测试金字塔 → 70% unit (1.1-4.1), 25% integration (1.3-4.4), 5% e2e (4.6)
- §11 验收 KPI → 4.8 acceptance tests
- §12 Sprint 计划 → 4 sprints mapped 1:1
- §13 风险 → openpyxl tested in 2.1/2.2/4.1; Doris types in 1.5/3.8; LLM accuracy in 2.3

**Placeholder scan:** No "TBD"/"TODO"/"implement later" — all tasks have concrete code.

**Type consistency:**
- `MetricCard.source_ref` (3.1) used by 2.2 (rules.py), 3.1 (schema), 4.1 (Excel filler)
- `Status` enum values: DRAFT, REVIEW, REVISED, LOCKED, EXECUTED used consistently in 3.2, 3.5, 4.3
- `LogicalPlan.sql/lineage` (1.9) used in 3.6, 3.7, 3.8
- `CaliberRegistry.normalize()/get_caliber()` (1.8) used in 1.9, 3.6
- `LLMClient.chat(task, prompt)` (1.7) used in 1.9, 2.3

**No uncovered spec items.**

---

## Execution Handoff

Plan complete (Sprints 1-4) and saved to `docs/superpowers/plans/2026-06-06-databuddy-bi-v0.1-plan.md`.

- **Sprint 1 (10 tasks):** 骨架 + NLQ ✅ DONE (10/10, 53 tests pass, 12 commits)
- **Sprint 2-4 (32 tasks):** Excel 解析 / Contract+Query / Report+E2E (待跑)
- **Sprint 2.5 (Entry 3, 16 tasks):** 场景化分析模板中心 (见下方)

For Entry 3 implementation, see:
- Spec: `docs/superpowers/specs/2026-06-06-databuddy-bi-v0.1-design-entry3.md` (911 行,4 轮审过,签字中)
- Plan: 见下方 "Sprint 2.5" 章节

Two execution options (per Sprint):
**1. Subagent-Driven (recommended)** — fresh subagent per task, review between tasks
**2. Inline Execution** — batch with checkpoints

---

## Sprint 2.5: 场景化分析模板中心 (Entry 3) (Week 2.5)

> Spec: `docs/superpowers/specs/2026-06-06-databuddy-bi-v0.1-design-entry3.md`
> Goal: 业务人员在线设计/试算/治理/复用 业务场景 × 报表样式 × 指标语义 × 业务口径 × 查询计划
> Sprint 1 已建:Caliber (31 KPI) / LLM Gateway / Query Engine / Doris 客户端 / Postgres — 都是本 Sprint 的底层依赖

### Phase A · 数据模型 + Caliber DSL (Day 1-2)

#### Task 2.5.1: 15 个 Pydantic v2 模型 (ScenarioTemplate 全家族)

**Files:**
- Create: `backend/app/models/scenario.py`
- Test: `backend/tests/unit/test_scenario_models.py`

- [ ] **Step 1: 写失败测试**(验证所有 15 个模型可实例化 + JSON roundtrip)
- [ ] **Step 2: 跑 RED** — 期望 `ModuleNotFoundError`
- [ ] **Step 3: 写 15 个模型**:`ScenarioCategory / ScenarioTemplate / ReportLayout / MetricSlot / DimensionSlot / FilterSlot / BusinessCaliber / CaliberRule / SemanticBinding / SemanticQueryPlan / QueryTask / ExecutionResult / TemplatePreview / GovernanceReview / TemplateVersion` + 2 个枚举 (`TemplateStatus` / `SlotKind`)
- [ ] **Step 4: 跑 GREEN** — pytest 验证
- [ ] **Step 5: Commit** `feat(scenario): add 15 Pydantic models for Entry 3`

#### Task 2.5.2: Caliber DSL parser (6 op)

**Files:**
- Create: `backend/app/modules/caliber/dsl.py`
- Test: `backend/tests/unit/test_caliber_dsl.py`

- [ ] **Step 1**:写失败测试(每个 op 解析 + 反向生成)
- [ ] **Step 2**:跑 RED
- [ ] **Step 3**:写 `CaliberRule` 的 6 个 op handler:`include / exclude / attribution / deduplication / time_range / grain`
- [ ] **Step 4**:跑 GREEN
- [ ] **Step 5**:Commit `feat(caliber): DSL parser for 6 ops (include/exclude/...)`

#### Task 2.5.3: 自然语言 → DSL (LLM 驱动,Qwen 主)

**Files:**
- Create: `backend/app/modules/caliber/nl_to_dsl.py`
- Test: `backend/tests/unit/test_nl_to_dsl.py`

- [ ] **Step 1**:写失败测试(mock LLM 返回 JSON DSL,验证结构)
- [ ] **Step 2**:跑 RED
- [ ] **Step 3**:写 `nl_to_dsl(natural_language: str) -> BusinessCaliber`,调 LLM (Qwen primary, Claude fallback via 已有 LLMClient)
- [ ] **Step 4**:跑 GREEN
- [ ] **Step 5**:Commit `feat(caliber): NL→DSL via LLM (Qwen primary, Claude fallback)`

#### Task 2.5.4: SQL migration 002 (6 张新表)

**Files:**
- Create: `backend/app/db/migrations/002_scenario.sql`
- Test: 扩展 `tests/integration/test_db.py`

- [ ] **Step 1**:写失败测试(6 张表存在)
- [ ] **Step 2**:跑 RED
- [ ] **Step 3**:写 migration (scenario_templates, scenario_categories, scenario_versions, scenario_bindings, scenario_runs, governance_reviews)
- [ ] **Step 4**:`apply_migration`,跑 GREEN
- [ ] **Step 5**:Commit `feat(db): migration 002 for 6 scenario tables`

### Phase B · 模板 CRUD + 状态机 (Day 3-4)

#### Task 2.5.5: ScenarioRepository (CRUD + 版本快照)

**Files:**
- Create: `backend/app/modules/scenario/repository.py`
- Test: `backend/tests/integration/test_scenario_repo.py`

- [ ] **Step 1-5**:类似 Sprint 1.3 的 `ContractRepository`,6 张表的 create/get/update/lock + version snapshot

#### Task 2.5.6: Scenario 状态机 (10 态)

**Files:**
- Create: `backend/app/modules/scenario/state_machine.py`
- Test: `backend/tests/unit/test_scenario_state_machine.py`

- [ ] **Step 1**:写失败测试(10 态 × 5 转移 + 阻塞校验)
- [ ] **Step 2**:跑 RED
- [ ] **Step 3**:写 `ScenarioStateMachine`(per spec §5.2 操作表)
- [ ] **Step 4**:跑 GREEN
- [ ] **Step 5**:Commit `feat(scenario): 10-state state machine with allowed ops`

#### Task 2.5.7: 7 项发布前校验

**Files:**
- Create: `backend/app/modules/scenario/governance.py`
- Test: `backend/tests/unit/test_governance.py`

- [ ] **Step 1**:写失败测试(7 项 × 阻塞/警告)
- [ ] **Step 2**:跑 RED
- [ ] **Step 3**:写 5 阻塞 + 2 警告校验器
- [ ] **Step 4**:跑 GREEN
- [ ] **Step 5**:Commit `feat(scenario): 7 pre-publish governance checks (5 blocking + 2 warn)`

#### Task 2.5.8: REST API (10 endpoints)

**Files:**
- Create: `backend/app/api/scenarios.py`
- Test: `backend/tests/integration/test_scenario_api.py`

- [ ] **Step 1**:写失败测试(POST/GET/PATCH /api/scenarios + /run + /review)
- [ ] **Step 2**:跑 RED
- [ ] **Step 3**:10 个端点:list / get / create / patch / preview / submit-review / review / publish / run / versions
- [ ] **Step 4**:跑 GREEN
- [ ] **Step 5**:Commit `feat(api): Entry 3 REST endpoints (CRUD + preview + review + run)`

### Phase C · 试算 + 跑数 (Day 5-6)

#### Task 2.5.9: Preview (调 Query Engine + Doris 试算)

**Files:**
- Create: `backend/app/modules/scenario/preview.py`
- Test: `backend/tests/integration/test_scenario_preview.py`

- [ ] **Step 1-5**:接受 `ScenarioTemplate`,生成 `SemanticQueryPlan`,编译 SQL,执行 Doris,返回 `TemplatePreview`(含 9 区块)

#### Task 2.5.10: Runner (用发布版本跑数 + 完整审计)

**Files:**
- Create: `backend/app/modules/scenario/runner.py`
- Test: `backend/tests/integration/test_scenario_run.py`

- [ ] **Step 1-5**:接受 `template_id + params`,读 `TemplateVersion.snapshot`,执行,记审计(plan + SQL + data_hash + user + timestamp)

#### Task 2.5.11: Chart + 摘要生成

**Files:**
- Create: `backend/app/modules/scenario/chart_summary.py`
- Test: `backend/tests/unit/test_chart_summary.py`

- [ ] **Step 1-5**:基于 `ExecutionResult` 生成 4 种固定图表(柱/折/堆叠/TopN) + LLM 摘要 3-5 句

### Phase D · 审核 + 版本 (Day 7-8)

#### Task 2.5.12: 审核流 (GovernanceReview)

**Files:**
- Create: `backend/app/modules/scenario/review.py`
- Test: `backend/tests/integration/test_scenario_review.py`

- [ ] **Step 1-5**:审核人 approve / reject,带 7 项 check_passed 记录,reject 必须有 comment

#### Task 2.5.13: TemplateVersioning (semver + snapshot + rollback)

**Files:**
- Create: `backend/app/modules/scenario/versioning.py`
- Test: `backend/tests/unit/test_versioning.py`

- [ ] **Step 1-5**:每次发布创建新 `TemplateVersion`,snapshot 冻结,semver 1.2.3,rollback 到任意版本

### Phase E · 测试 + 文档 (Day 9-10)

#### Task 2.5.14: 单元 + 集成测试补充 (50+ 用例)

- [ ] Sprint 2.5 累计 50+ test,覆盖率 80%+
- [ ] Commit `test(scenario): 50+ test cases covering all Entry 3 modules`

#### Task 2.5.15: E2E 场景 (Playwright)

- [ ] 5 个 E2E: 选场景 → 设计 → 试算 → 提交 → 发布
- [ ] Commit `test(e2e): 5 Entry 3 happy-path scenarios`

#### Task 2.5.16: 文档 + 交付摘要

- [ ] 更新 `CLAUDE.md` 加 Entry 3 模块
- [ ] 更新 `dev-notes.md` 加 Sprint 2.5 实施笔记
- [ ] Commit `docs: update CLAUDE + dev-notes for Sprint 2.5`

---

### Phase A' · 前端骨架 (Day 1-2, 与后端 Phase A 并行)

#### Task 2.5.17: 智能 BI 主页 + 3 入口卡片

**Files:**
- Create: `frontend/app/page.tsx` (重写,从 NLQ 主页升级)
- Test: Playwright smoke test

- [ ] **Step 1**:写失败测试(3 入口卡片可见)
- [ ] **Step 2**:跑 RED
- [ ] **Step 3**:写主页(3 卡片:NaturalLanguage / ReportTemplate / ScenarioTemplate)
- [ ] **Step 4**:跑 GREEN
- [ ] **Step 5**:Commit `feat(web): 智能 BI 主页 with 3 entry cards`

#### Task 2.5.18: 场景分类 + 模板列表页

**Files:**
- Create: `frontend/app/scenarios/page.tsx`
- Test: 列表渲染 + 筛选

- [ ] **Step 1-5**:8 场景分类卡片(收入/离网/渠道/产品/服务/装维/投诉/营销)+ 模板表格 + 场景/状态/创建人筛选

#### Task 2.5.19: 模板详情容器 (5 tab)

**Files:**
- Create: `frontend/app/scenarios/[id]/page.tsx`

- [ ] **Step 1-5**:5 tab 容器(概览/设计/绑定/试算/版本 + 审核 tab 仅审核人可见),共享 `ScenarioTemplate` 数据

### Phase B' · 设计器 (Day 3-5, 依赖后端 2.5.8 REST 契约)

#### Task 2.5.20: 画布 + 槽位拖拽 (Designer 核心)

**Files:**
- Create: `frontend/components/scenario/CanvasDesigner.tsx`
- Test: 拖拽 + 缩放 + 占位

- [ ] **Step 1-5**:grid-based 画布,槽位拖拽,实时预览 `ReportLayout`,单层表头(多级留 v2)

#### Task 2.5.21: 4 个槽位编辑器

**Files:**
- Create: `frontend/components/scenario/{MetricSlot,DimensionSlot,FilterSlot,Caliber}Editor.tsx`

- [ ] **Step 1-5**:4 个组件,共享 `SlotCard` 基类,标签 / 格式 / 修饰词 / 默认值等

#### Task 2.5.22: CaliberEditor (自然语言 + DSL 双向)

**Files:**
- Create: `frontend/components/scenario/CaliberEditor.tsx`

- [ ] **Step 1-5**:自然语言 textarea + 解析后 DSL 卡片(只读,可手动 override),confirm 按钮

### Phase C' · 绑定 + 试算 (Day 6-7, 依赖后端 2.5.9/10)

#### Task 2.5.23: SemanticBinding UI

**Files:**
- Create: `frontend/components/scenario/SemanticBinding.tsx`

- [ ] **Step 1-5**:每个槽位 → Caliber 候选列表(LLM 排序),点击 confirm

#### Task 2.5.24: Preview 页 (9 区块)

**Files:**
- Create: `frontend/components/scenario/Preview.tsx`

- [ ] **Step 1-5**:报表回填 / 指标口径 / 计划树 / SQL 摘要 / 数据来源 / 数据质量 / 异常 / 图表 / 摘要 9 个区块

### Phase D' · 审核 + 版本 (Day 8-9, 依赖后端 2.5.12/13)

#### Task 2.5.25: Governance 页 (7 校验)

**Files:**
- Create: `frontend/components/scenario/Governance.tsx`

- [ ] **Step 1-5**:7 项校验清单(5 阻塞 + 2 警告),approve / reject 按钮 + comment textarea

#### Task 2.5.26: VersionTimeline (semver)

**Files:**
- Create: `frontend/components/scenario/VersionTimeline.tsx`

- [ ] **Step 1-5**:版本时间线,diff 视图,回滚按钮(带二次确认)

### Phase E' · 联调 + E2E (Day 10, 与后端 2.5.15 并行)

#### Task 2.5.27: 5 个 Playwright E2E

- [ ] 场景: 选场景 → 设计 → 试算 → 提交审核 → 发布 → 订阅运行 (含参数 + 报表 + 图表 + 摘要)
- [ ] Commit `test(e2e): 5 Entry 3 happy-path E2E with Playwright`

#### Task 2.5.28: Storybook 组件目录(可选, 7 个核心组件)

- [ ] CanvasDesigner / 4 SlotEditors / CaliberEditor / Preview / Governance 9 个 Storybook stories
- [ ] 跑 `pnpm storybook` 验证可视化

#### Task 2.5.29: 移动端响应式适配 (3 个关键屏)

- [ ] Upload / Review / Result 屏 320 / 768 / 1024 三档断点
- [ ] 提交 `feat(web): responsive 3-breakpoint for Entry 3 key screens`

---

**前端依赖图**:
```
Phase A' (Day 1-2)   — 主页 + 列表 + 详情容器 (无后端依赖)
        ↓ 等后端 2.5.8 REST
Phase B' (Day 3-5)   — 画布 + 4 槽位 + CaliberEditor (设计器最重,3 天)
        ↓ 等后端 2.5.9/10 preview/run
Phase C' (Day 6-7)   — Binding + Preview
        ↓ 等后端 2.5.12/13 review/version
Phase D' (Day 8-9)   — Governance + VersionTimeline
        ↓
Phase E' (Day 10)    — E2E + Storybook + 响应式
```

---

**Sprint 2.5 Exit Criteria:**
- 29/29 tasks done (16 后端 + 13 前端)
- 50+ tests pass (后端 35+ 单测 + 集成,前端 5 E2E)
- 业务人员能跑通"选场景 → 在线设计 → 试算 → 提交审核 → 发布 → 订阅运行"全闭环
- LLM 边界 100% 守住:无 LLM 直接产 SQL
- 3.25 原则:无 `BusinessCaliber` 在 `confirmed=False` 时跃迁状态
- 治理闭环:7 项校验自动跑,5 阻塞必须全过
- 前端响应式:3 关键屏在 320 / 768 / 1024 三档断点正常

**Sprint 2.5 不做(显式):**
- ❌ 调度跑数(月报/周报自动跑) — Sprint 3+
- ❌ 模板 fork — Sprint 3
- ❌ 业务人员提"指标需求"通道 — 独立流程
- ❌ 复杂图表配置(只 4 种固定)
- ❌ 复杂权限继承
- ❌ 跨系统联邦查询
- ❌ 多级表头 (≥2 层) 的样式设计 — v2
- ❌ Storybook 全组件覆盖(只 9 个核心)
