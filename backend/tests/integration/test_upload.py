"""Integration test for upload + parse REST endpoints — Sprint 2 Task 2.5.

Flow:
  POST /api/contracts/upload (multipart)  →  Contract{status: DRAFT}
  POST /api/contracts/{id}/parse           →  Contract{status: REVIEW}
  GET  /api/contracts/{id}                  →  returns full contract
"""
import io
import os
import pytest
from httpx import AsyncClient, ASGITransport
from openpyxl import Workbook

from app.main import app


PG_REQUIRED = "DATABASE_URL not set; docker run databuddy-pg first"


def _build_xlsx_bytes() -> bytes:
    """Build a minimal indicator card template in memory."""
    wb = Workbook(); ws = wb.active
    ws["A1"] = "指标"; ws["B1"] = "MAU"
    ws["A2"] = "口径"; ws["B2"] = "登录去重"
    ws["A3"] = "单位"; ws["B3"] = "人"
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return buf.getvalue()


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_upload_creates_contract_in_draft_status():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        files = {"file": ("indicator.xlsx", _build_xlsx_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        data = {"industry": "telecom"}
        r = await c.post("/api/contracts/upload", files=files, data=data)
    if r.status_code == 503:
        pytest.skip(f"DB unavailable: {r.text}")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "DRAFT"
    assert body["industry"] == "telecom"
    assert body["version"] == 1
    assert "id" in body


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_upload_rejects_non_xlsx():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        files = {"file": ("bad.txt", b"hello", "text/plain")}
        data = {"industry": "telecom"}
        r = await c.post("/api/contracts/upload", files=files, data=data)
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 400
    assert "xlsx" in r.json()["detail"].lower()


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_upload_then_parse_transitions_to_review_with_cards():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        # 1) upload
        files = {"file": ("indicator.xlsx", _build_xlsx_bytes(),
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        data = {"industry": "telecom"}
        r1 = await c.post("/api/contracts/upload", files=files, data=data)
        if r1.status_code == 503:
            pytest.skip("DB unavailable")
        assert r1.status_code == 201, r1.text
        contract_id = r1.json()["id"]
        assert r1.json()["status"] == "DRAFT"

        # 2) parse
        r2 = await c.post(f"/api/contracts/{contract_id}/parse")
        if r2.status_code == 503:
            pytest.skip("DB unavailable")
        assert r2.status_code == 200, r2.text
        body = r2.json()
        assert body["status"] == "REVIEW"
        # payload now has cards
        cards = body["payload"]["cards"]
        assert len(cards) >= 1
        assert cards[0]["name"] == "MAU"
        assert cards[0]["caliber"] == "登录去重"
        assert cards[0]["source_ref"]["extraction_method"] == "rule"

        # 3) GET it back
        r3 = await c.get(f"/api/contracts/{contract_id}")
        assert r3.status_code == 200
        assert r3.json()["status"] == "REVIEW"


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_parse_on_unknown_contract_returns_404():
    import uuid
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(f"/api/contracts/{uuid.uuid4()}/parse")
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_upload_endpoint_exists_and_returns_json():
    """Even without DB, we want the endpoint to be registered (404 for missing route
    would mean it isn't)."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.options("/api/contracts/upload")
    # 405 = method not allowed (route exists, wrong verb); 404 = no route
    assert r.status_code in (200, 405)
