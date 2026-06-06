"""E2E happy-path scenarios — Sprint 4 Task 4.6.

We use httpx AsyncClient to drive the full API end-to-end, which gives
us ~80% of the value of a real Playwright test (no JS rendering) but
runs in CI without a browser.

When Playwright is installed + the Next.js dev server is up, the
optional Playwright tests in test_e2e_playwright.py will run additional
DOM-level checks.

Scenarios:
  E1: NLQ happy path — POST /api/nlq with metric → SQL preview
  E2: Excel upload → parse → LOCK → EXECUTE → download (full Contract lifecycle)
  E3: 409 on double-lock
  E4: 409 on PATCH card when LOCKED
  E5: 404 on download without prior execution
"""
import io
import os
import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from openpyxl import Workbook
from sqlalchemy import delete

from app.main import app
from app.db.session import SessionLocal, engine
from app.db.models import Contract


def _uu(s: str):
    """Helper to parse uuid strings (file uses short form for readability)."""
    return uuid.UUID(s)


PG_REQUIRED = "DATABASE_URL not set; docker run databuddy-pg first"


@pytest_asyncio.fixture(autouse=True)
async def _dispose_engine():
    yield
    await engine.dispose()


def _build_xlsx_bytes() -> bytes:
    wb = Workbook(); ws = wb.active
    ws["A1"] = "指标"; ws["B1"] = "MAU"
    ws["A2"] = "口径"; ws["B2"] = "登录去重"
    ws["A3"] = "单位"; ws["B3"] = "人"
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return buf.getvalue()


# ============================================================================
# E1: NLQ happy path
# ============================================================================

@pytest.mark.asyncio
async def test_e1_nlq_returns_sql_for_known_metric():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/nlq", json={
            "question": "MAU",
            "time_window": {"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"},
        })
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["metric"] == "月活用户数"
    assert "COUNT(DISTINCT user_id)" in body["sql"]


# ============================================================================
# E2: Excel upload → parse → LOCK → EXECUTE → download
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_e2_full_contract_lifecycle():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        # 1) upload
        files = {"file": ("ind.xlsx", _build_xlsx_bytes(),
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r1 = await c.post("/api/contracts/upload", files=files, data={"industry": "telecom"})
        assert r1.status_code == 201, r1.text
        cid = r1.json()["id"]
        try:
            # 2) parse
            r2 = await c.post(f"/api/contracts/{cid}/parse")
            assert r2.status_code == 200, r2.text
            assert r2.json()["status"] == "REVIEW"
            assert len(r2.json()["payload"]["cards"]) >= 1

            # 3) lock
            card = r2.json()["payload"]["cards"][0]
            # compute client-side hash (here we trust the server's own
            # check by sending the hash of the current payload.cards)
            import hashlib, json
            canonical = json.dumps([card], sort_keys=True, ensure_ascii=False, default=str)
            sig = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            r3 = await c.post(f"/api/contracts/{cid}/lock", json={"signature": sig})
            assert r3.status_code == 200, r3.text
            assert r3.json()["status"] == "LOCKED"

            # 4) execute
            r4 = await c.post(f"/api/contracts/{cid}/execute",
                            json={"time_window": {"start": "2026-05-01",
                                                  "end": "2026-05-31",
                                                  "granularity": "month"}})
            # 200 (Doris up) or 502 (Doris down with surface error)
            assert r4.status_code in (200, 502), r4.text
            if r4.status_code == 200:
                body = r4.json()
                assert body["status"] == "EXECUTED"
                assert "downloads" in body
                assert "pdf" in body["downloads"]
                # 5) download pdf
                r5 = await c.get(f"/api/contracts/{cid}/download?fmt=pdf")
                # 200 if file exists, 410 if gone, 404 if no execution
                # (we just executed, so should be 200 or 410)
                assert r5.status_code in (200, 410), r5.text
        finally:
            # cleanup
            from app.db.session import SessionLocal
            import uuid as uu
            async with SessionLocal() as s:
                await s.execute(delete(Contract).where(Contract.id == _uu(cid)))
                await s.commit()


# ============================================================================
# E3: double-lock → 409
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_e3_double_lock_returns_409():
    import hashlib, json
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        files = {"file": ("ind.xlsx", _build_xlsx_bytes(),
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r1 = await c.post("/api/contracts/upload", files=files, data={"industry": "telecom"})
        cid = r1.json()["id"]
        try:
            await c.post(f"/api/contracts/{cid}/parse")
            # get the card
            r_g = await c.get(f"/api/contracts/{cid}")
            card = r_g.json()["payload"]["cards"][0]
            canonical = json.dumps([card], sort_keys=True, ensure_ascii=False, default=str)
            sig = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            # first lock → 200
            r2 = await c.post(f"/api/contracts/{cid}/lock", json={"signature": sig})
            assert r2.status_code == 200
            # second lock → 409
            r3 = await c.post(f"/api/contracts/{cid}/lock", json={"signature": sig})
            assert r3.status_code == 409
        finally:
            async with SessionLocal() as s:
                await s.execute(delete(Contract).where(Contract.id == _uu(cid)))
                await s.commit()


# ============================================================================
# E4: PATCH card on LOCKED → 409
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_e4_patch_card_on_locked_returns_409():
    import hashlib, json
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        files = {"file": ("ind.xlsx", _build_xlsx_bytes(),
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r1 = await c.post("/api/contracts/upload", files=files, data={"industry": "telecom"})
        cid = r1.json()["id"]
        try:
            await c.post(f"/api/contracts/{cid}/parse")
            r_g = await c.get(f"/api/contracts/{cid}")
            card = r_g.json()["payload"]["cards"][0]
            canonical = json.dumps([card], sort_keys=True, ensure_ascii=False, default=str)
            sig = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            await c.post(f"/api/contracts/{cid}/lock", json={"signature": sig})
            # now try to PATCH a card → 409
            r2 = await c.patch(f"/api/contracts/{cid}/cards/{card['id']}",
                             json={"name": "Y"})
            assert r2.status_code == 409
        finally:
            import uuid as uu
            async with SessionLocal() as s:
                await s.execute(delete(Contract).where(Contract.id == _uu(cid)))
                await s.commit()


# ============================================================================
# E5: download without execution → 404
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_e5_download_without_execution_returns_404():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        files = {"file": ("ind.xlsx", _build_xlsx_bytes(),
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r1 = await c.post("/api/contracts/upload", files=files, data={"industry": "telecom"})
        cid = r1.json()["id"]
        try:
            r2 = await c.get(f"/api/contracts/{cid}/download?fmt=pdf")
            assert r2.status_code == 404
        finally:
            import uuid as uu
            async with SessionLocal() as s:
                await s.execute(delete(Contract).where(Contract.id == _uu(cid)))
                await s.commit()
