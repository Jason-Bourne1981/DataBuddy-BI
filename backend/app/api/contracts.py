"""POST /api/contracts/upload  +  POST /api/contracts/{id}/parse

Sprint 2 Task 2.5.

upload:  multipart file → save to disk → create Contract{status=DRAFT}
parse:   read saved file → run RuleExtractor → store cards in payload
         → transition status DRAFT → REVIEW
"""
from __future__ import annotations

import logging
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import insert, select, update

from app.db.models import Contract
from app.db.session import SessionLocal
from app.modules.parser.reader import ExcelReader
from app.modules.parser.rules import RuleExtractor
from app.modules.contract.repository import ContractRepository, ContractNotFound

log = logging.getLogger(__name__)
router = APIRouter()

# Where uploaded files live. Created by the deploy step.
UPLOAD_DIR = Path(__file__).resolve().parents[3] / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_CONTENT_TYPES = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
}
ALLOWED_EXTENSIONS = {".xlsx", ".xlsm"}
MAX_BYTES = 50 * 1024 * 1024  # 50 MB per spec §2.3


class ContractOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    status: str
    industry: str
    payload: dict
    locked_at: str | None = None
    locked_signature: str | None = None


def _save_upload(file: UploadFile) -> tuple[Path, str]:
    """Save the uploaded file to disk. Returns (path, original_filename).

    Validates extension and content-type. Reads up to MAX_BYTES.
    """
    # 1) extension check (filename might be misleading; use suffix)
    orig = file.filename or "upload.xlsx"
    suffix = Path(orig).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"unsupported extension {suffix!r}; allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )
    # 2) content-type check
    if file.content_type and file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"unsupported content-type {file.content_type!r}",
        )
    # 3) read with size cap
    data = file.file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"file too large ({len(data)} bytes); max {MAX_BYTES}",
        )
    # 4) save with a UUID-prefixed name to avoid collisions
    stored_name = f"{uuid.uuid4().hex}{suffix}"
    dest = UPLOAD_DIR / stored_name
    dest.write_bytes(data)
    return dest, orig


@router.post("/api/contracts/upload", response_model=ContractOut, status_code=201)
async def upload_contract(
    file: UploadFile = File(...),
    industry: str = Form("telecom"),
) -> ContractOut:
    """Accept an .xlsx file, save it, and create a Contract{status=DRAFT}.

    Returns 201 with the new contract id. The client then calls
    /api/contracts/{id}/parse to extract cards.
    """
    try:
        path, orig_name = _save_upload(file)
    except HTTPException:
        raise

    payload = {
        "source_file": str(path),
        "original_filename": orig_name,
        "cards": [],
    }

    try:
        async with SessionLocal() as session:
            stmt = insert(Contract).values(
                version=1,
                status="DRAFT",
                industry=industry,
                payload=payload,
            ).returning(Contract.id)
            r = await session.execute(stmt)
            new_id = r.scalar_one()
            await session.commit()
    except Exception as e:
        log.exception("upload_contract: DB insert failed: %s", e)
        raise HTTPException(status_code=503, detail=f"DB unavailable: {e}")

    return ContractOut(
        id=str(new_id),
        version=1,
        status="DRAFT",
        industry=industry,
        payload=payload,
    )


@router.post("/api/contracts/{contract_id}/parse", response_model=ContractOut)
async def parse_contract(contract_id: str) -> ContractOut:
    """Read the saved file, run RuleExtractor, update Contract{status=REVIEW}.

    Status flow: DRAFT → REVIEW (per spec §4.5).
    If the rule extractor finds no cards, the contract stays in REVIEW
    with empty cards (low-confidence cells → LLM fallback is in Task 2.3
    and will be wired in Sprint 4 via a separate `enrich` endpoint).
    """
    # 1) find the contract
    try:
        cid = uuid.UUID(contract_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid contract id")

    try:
        async with SessionLocal() as session:
            existing = await session.execute(
                select(Contract).where(Contract.id == cid)
            )
            row = existing.scalar_one_or_none()
            if row is None:
                raise HTTPException(status_code=404, detail="contract not found")
            payload = dict(row.payload)
            version = row.version

            # 2) run the parser
            src_path = payload.get("source_file")
            if not src_path or not Path(src_path).exists():
                raise HTTPException(
                    status_code=500,
                    detail=f"source file missing: {src_path!r}",
                )
            try:
                cells = ExcelReader(path=src_path).read_cells()
            except Exception as e:
                raise HTTPException(
                    status_code=400,
                    detail=f"failed to read xlsx: {e}",
                )
            cards = RuleExtractor().extract(cells)
            payload["cards"] = [c.model_dump(mode="json") for c in cards]
            payload["extraction_stats"] = {
                "rule_cards": len(cards),
                "total_cells": len(cells),
            }

            # 3) update contract
            await session.execute(
                update(Contract)
                .where(Contract.id == cid)
                .values(status="REVIEW", payload=payload, version=version)
            )
            await session.commit()
    except HTTPException:
        raise
    except Exception as e:
        log.exception("parse_contract: failed: %s", e)
        raise HTTPException(status_code=503, detail=f"DB unavailable: {e}")

    return ContractOut(
        id=str(cid),
        version=version,
        status="REVIEW",
        industry=row.industry,  # type: ignore[union-attr]
        payload=payload,
    )


@router.get("/api/contracts/{contract_id}", response_model=ContractOut)
async def get_contract(contract_id: str) -> ContractOut:
    try:
        cid = uuid.UUID(contract_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid contract id")
    try:
        async with SessionLocal() as session:
            r = await session.execute(select(Contract).where(Contract.id == cid))
            row = r.scalar_one_or_none()
            if row is None:
                raise HTTPException(status_code=404, detail="contract not found")
        return ContractOut(
            id=str(row.id),
            version=row.version,
            status=row.status,
            industry=row.industry,
            payload=row.payload,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"DB unavailable: {e}")


class LockRequest(BaseModel):
    signature: str


@router.post("/api/contracts/{contract_id}/lock", response_model=ContractOut)
async def lock_contract(contract_id: str, req: LockRequest) -> ContractOut:
    """Lock a REVIEW contract. Verifies the client-supplied signature
    against the SHA-256 of the canonical-JSON-serialized cards.

    Spec §4.7: '锁定时 hash 不一致 → 拒锁定'.
    Spec §4.5: LOCKED is a one-way state — double lock → 409.
    """
    import hashlib, json
    from app.models.contract import Contract as PContract, ContractStatus
    from app.modules.contract.state_machine import ContractStateMachine, HashMismatch

    try:
        cid = uuid.UUID(contract_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid contract id")

    repo = ContractRepository()
    try:
        existing = await repo.get(cid)
    except ContractNotFound:
        raise HTTPException(status_code=404, detail="contract not found")

    if existing["status"] != "REVIEW":
        raise HTTPException(
            status_code=409,
            detail=f"cannot lock from {existing['status']} state; must be REVIEW",
        )

    # Compute server-side hash from payload cards
    cards = existing["payload"].get("cards", [])
    canonical = json.dumps(cards, sort_keys=True, ensure_ascii=False, default=str)
    expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if req.signature != expected:
        raise HTTPException(
            status_code=409,
            detail=(
                f"hash mismatch: expected sha256={expected[:16]}… "
                f"got {req.signature[:16]}… — reload the contract and "
                f"recompute the signature from the latest cards"
            ),
        )

    # Persist via repo
    locked = await repo.lock(cid, signature=expected)

    return ContractOut(
        id=str(locked["id"]),
        version=locked["version"],
        status=locked["status"],
        industry=locked["industry"],
        payload=locked["payload"],
        locked_at=locked["locked_at"].isoformat() if locked["locked_at"] else None,
        locked_signature=locked["locked_signature"],
    )


class ExecuteRequest(BaseModel):
    time_window: dict | None = None  # free-form; we record but don't enforce


@router.post("/api/contracts/{contract_id}/execute")
async def execute_contract(contract_id: str, req: ExecuteRequest) -> dict:
    """Execute a LOCKED contract.

    Per spec §4.5: only LOCKED contracts can execute. Each call appends
    an ExecutionRecord to the contract (does NOT re-transition from
    EXECUTED → anything; the state stays EXECUTED after first run).

    Sprint 4 Task 4.3 — minimal viable path:
      - Verify LOCKED state
      - If Doris is up: run Query Engine, generate .xlsx back-fill + .pdf
      - If Doris is down: still return 200 with skipped=True, write a
        placeholder PDF so the user gets *something* to download
    """
    import json
    from datetime import datetime, timezone
    from app.doris.client import DorisClient
    from app.modules.caliber.registry import CaliberRegistry
    from app.modules.query.executor import QueryExecutor
    from app.modules.query.generator import QueryGenerator
    from app.modules.report.excel_filler import ExcelFiller
    from app.modules.report.pdf_renderer import PDFRenderer

    try:
        cid = uuid.UUID(contract_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid contract id")

    repo = ContractRepository()
    try:
        existing = await repo.get(cid)
    except ContractNotFound:
        raise HTTPException(status_code=404, detail="contract not found")

    if existing["status"] != "LOCKED":
        raise HTTPException(
            status_code=409,
            detail=f"cannot execute from {existing['status']} state; must be LOCKED",
        )

    # 1) Build QueryGenerator + Executor + Report
    caliber = CaliberRegistry(path=str(Path(__file__).resolve().parents[3] / "caliber" / "telecom" / "metrics.json"))
    gen = QueryGenerator(caliber=caliber, llm=__import__("app.modules.llm.client", fromlist=["LLMClient"]).LLMClient())
    exec_ = QueryExecutor(caliber=caliber)
    filler = ExcelFiller(template_path=existing["payload"].get("source_file", "x.xlsx"))
    pdf_r = PDFRenderer()

    # 2) Build a representative SQL from the first MetricCard (for v0.1)
    cards = existing["payload"].get("cards", [])
    metric_cards = [c for c in cards if c.get("formula")]
    sql = ""
    rows: list[dict] = []
    line = "Doris unreachable"
    if metric_cards:
        first = metric_cards[0]
        try:
            tw = req.time_window or {"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"}
            plan = gen.generate(
                intent="describe",
                metric=first.get("name", "MAU"),
                time_window=tw,
            )
            if plan:
                sql = plan.sql
        except Exception as e:
            line = f"plan generation failed: {e}"

    # 3) Execute (may skip if Doris down)
    result = await exec_.execute(sql) if sql else None
    if result is not None and not result.doris_skipped:
        rows = result.rows
    if result is None:
        line = "no SQL generated (no metric cards with formula)"
    elif result.doris_skipped:
        line = "Doris unreachable; placeholder outputs only"

    # 4) Excel back-fill (use a minimal write — no original template mapping
    # in v0.1; we just write a 1-cell indicator of execution)
    xlsx_path = ""
    try:
        # Use the first metric as the single "value" cell
        if metric_cards:
            xlsx_path = filler.fill({
                "A1": f"{metric_cards[0].get('name', 'X')} @ {datetime.now(timezone.utc).isoformat()}",
            })
    except Exception as e:
        line += f"; xlsx fill failed: {e}"

    # 5) PDF render
    pdf_bytes = pdf_r.render({
        "title": f"Contract {cid} — Execution {datetime.now(timezone.utc).isoformat()}",
        "kpis": [{"name": c.get("name", ""), "value": rows[0].get(list(rows[0].keys())[0], "") if rows else "—",
                  "unit": "", "delta": ""} for c in metric_cards[:3]] if rows else [],
        "rows": rows,
        "chart": None,
        "metadata": {
            "contract_id": str(cid),
            "contract_hash": existing.get("locked_signature", "—") or "—",
            "data_hash": result.data_hash if result else "",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
    })
    pdf_path = Path(tempfile.gettempdir()) / "databuddy_reports" / f"{cid}-exec.pdf"
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_path.write_bytes(pdf_bytes)

    # 6) Persist ExecutionRecord
    from app.models.contract import ExecutionRecord
    new_exec = {
        "exec_id": str(uuid.uuid4()),
        "by_user": "analyst",
        "at": datetime.now(timezone.utc).isoformat(),
        "sql": sql,
        "row_count": result.row_count if result else 0,
        "exec_ms": result.exec_ms if result else 0,
        "data_hash": result.data_hash if result else "",
        "download_paths": [xlsx_path, str(pdf_path)],
    }
    async with SessionLocal() as session:
        existing_row = await session.get(Contract, cid)
        payload = dict(existing_row.payload)
        executions = list(payload.get("executions", []))
        executions.append(new_exec)
        payload["executions"] = executions
        from sqlalchemy import update as sql_update
        await session.execute(
            sql_update(Contract).where(Contract.id == cid)
            .values(status="EXECUTED", payload=payload, version=Contract.version + 1)
        )
        await session.commit()

    return {
        "id": str(cid),
        "status": "EXECUTED",
        "execution_id": new_exec["exec_id"],
        "sql": sql,
        "row_count": new_exec["row_count"],
        "note": line,
        "downloads": {
            "xlsx": xlsx_path,
            "pdf": str(pdf_path),
        },
    }


@router.patch("/api/contracts/{contract_id}/cards/{card_id}", response_model=ContractOut)
async def patch_card(
    contract_id: str,
    card_id: str,
    patch: dict,
) -> ContractOut:
    """Edit a card's fields. Only allowed in DRAFT/REVIEW/REVISED.

    Per spec §4.5: LOCKED is immutable. Returns 409 if locked.
    Per spec §4.5: first edit transitions DRAFT → REVIEW (via state machine).
    """
    try:
        cid = uuid.UUID(contract_id)
        card_uuid = uuid.UUID(card_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid id")

    repo = ContractRepository()
    try:
        existing = await repo.get(cid)
    except ContractNotFound:
        raise HTTPException(status_code=404, detail="contract not found")

    if existing["status"] in ("LOCKED", "EXECUTED"):
        raise HTTPException(
            status_code=409,
            detail=f"cannot edit card in {existing['status']} state (immutable)",
        )

    # 1) Find the card in payload
    cards = existing["payload"].get("cards", [])
    target_idx = next(
        (i for i, c in enumerate(cards) if c.get("id") == str(card_uuid)),
        None,
    )
    if target_idx is None:
        raise HTTPException(
            status_code=404,
            detail=f"card {card_id} not in contract {contract_id}",
        )

    # 2) Apply patch (shallow-merge; reject unknown keys? v0.1: accept any)
    target = dict(cards[target_idx])
    for k, v in patch.items():
        if k == "id":
            continue  # never let id change
        if k == "source_ref":
            continue  # never overwrite source provenance
        target[k] = v
    cards[target_idx] = target

    # 3) Persist via repo (bumps version)
    updated = await repo.update_cards(cid, cards)

    # 4) State machine: first edit transitions DRAFT → REVIEW
    if existing["status"] == "DRAFT":
        from app.models.contract import Contract as PContract, ContractStatus
        from app.modules.contract.state_machine import ContractStateMachine
        c = PContract(
            id=updated["id"],
            version=updated["version"],
            status=ContractStatus(updated["status"]),
            industry=updated["industry"],
            payload=updated["payload"],
        )
        sm = ContractStateMachine()
        sm.transition(c, to=ContractStatus.REVIEW, by_user="analyst", note="first edit")
        await repo.update_status(cid, "REVIEW")
        updated = await repo.get(cid)

    return ContractOut(
        id=str(updated["id"]),
        version=updated["version"],
        status=updated["status"],
        industry=updated["industry"],
        payload=updated["payload"],
    )


@router.get("/api/contracts/{contract_id}/download")
async def download_contract(contract_id: str, fmt: str = "pdf") -> FileResponse:
    """Stream the latest execution's report (xlsx or pdf).

    Spec §4.4: 'streams file with Content-Disposition'.
    """
    from fastapi.responses import FileResponse  # local import for clarity

    if fmt not in ("xlsx", "pdf"):
        raise HTTPException(status_code=400, detail="fmt must be 'xlsx' or 'pdf'")

    try:
        cid = uuid.UUID(contract_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid contract id")

    repo = ContractRepository()
    try:
        existing = await repo.get(cid)
    except ContractNotFound:
        raise HTTPException(status_code=404, detail="contract not found")

    executions = existing["payload"].get("executions", [])
    if not executions:
        raise HTTPException(
            status_code=404,
            detail="no execution yet for this contract; POST /execute first",
        )
    latest = executions[-1]
    paths = latest.get("download_paths", [])
    # download_paths: [xlsx, pdf] per Task 4.3
    idx = 0 if fmt == "xlsx" else 1
    if idx >= len(paths) or not paths[idx]:
        raise HTTPException(status_code=404, detail=f"no {fmt} generated for this execution")
    file_path = Path(paths[idx])
    if not file_path.exists():
        raise HTTPException(
            status_code=410,
            detail=f"{file_path.name} no longer on disk; re-execute the contract",
        )

    media = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if fmt == "xlsx"
        else "application/pdf"
    )
    return FileResponse(
        path=str(file_path),
        media_type=media,
        filename=file_path.name,
    )
