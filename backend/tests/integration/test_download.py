"""Integration test for GET /api/contracts/{id}/download?fmt=xlsx|pdf.

Sprint 4 Task 4.4. Streams the file with Content-Disposition so the
browser triggers a download with a sensible filename.
"""
import os
import tempfile
import pytest
import pytest_asyncio
from pathlib import Path
from httpx import AsyncClient, ASGITransport
from sqlalchemy import delete

from app.main import app
from app.db.session import SessionLocal, engine
from app.db.models import Contract


@pytest_asyncio.fixture(autouse=True)
async def _dispose_engine():
    yield
    await engine.dispose()


@pytest.mark.asyncio
async def test_download_unknown_contract_returns_404():
    import uuid
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get(f"/api/contracts/{uuid.uuid4()}/download?fmt=xlsx")
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_download_unknown_format_returns_400():
    import uuid
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get(f"/api/contracts/{uuid.uuid4()}/download?fmt=docx")
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 400


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="needs PG")
async def test_download_returns_pdf_bytes_when_execution_exists():
    """Seed a contract with an execution record pointing to a real PDF,
    then GET /download?fmt=pdf should return the bytes."""
    from app.modules.contract.repository import ContractRepository
    repo = ContractRepository()
    cid = await repo.create(industry="test_dl", source_file="x.xlsx", original_filename="x.xlsx")

    # Make a real PDF
    pdf_path = Path(tempfile.gettempdir()) / f"databuddy-test-{cid}.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n%fake test pdf\n%%EOF\n")

    payload_patch = {
        "executions": [{
            "exec_id": "exec-1",
            "by_user": "test",
            "at": "2026-06-06T12:00:00",
            "sql": "SELECT 1",
            "row_count": 1,
            "exec_ms": 100,
            "data_hash": "abc",
            "download_paths": ["", str(pdf_path)],
        }],
        "source_file": "x.xlsx",
    }
    await repo.update_payload(cid, payload_patch)

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            r = await c.get(f"/api/contracts/{cid}/download?fmt=pdf")
        if r.status_code == 503:
            pytest.skip("DB unavailable")
        assert r.status_code == 200
        assert r.headers["content-type"] == "application/pdf"
        assert "attachment" in r.headers["content-disposition"]
        assert pdf_path.name in r.headers["content-disposition"]
        # Body is the file content
        assert r.content == pdf_path.read_bytes()
    finally:
        async with SessionLocal() as s:
            await s.execute(delete(Contract).where(Contract.id == cid))
            await s.commit()
        if pdf_path.exists():
            pdf_path.unlink()


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="needs PG")
async def test_download_when_no_execution_yet_returns_404():
    """A contract that hasn't been executed has no download files yet."""
    from app.modules.contract.repository import ContractRepository
    repo = ContractRepository()
    cid = await repo.create(industry="test_dl_nox", source_file="x.xlsx", original_filename="x.xlsx")
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            r = await c.get(f"/api/contracts/{cid}/download?fmt=pdf")
        if r.status_code == 503:
            pytest.skip("DB unavailable")
        assert r.status_code == 404
        assert "no execution" in r.json()["detail"].lower() or "not found" in r.json()["detail"].lower()
    finally:
        async with SessionLocal() as s:
            await s.execute(delete(Contract).where(Contract.id == cid))
            await s.commit()
