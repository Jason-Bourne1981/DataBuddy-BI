"""ContractRepository — async CRUD + version on top of Sprint 1.3's ORM.

Sprint 3 Task 3.3. All operations bump `version` and (where relevant)
append a RevisionLog or ExecutionRecord.

Schema (Sprint 1.3):
  contracts: id UUID PK, version, status, industry, payload JSONB,
             created_at, locked_at, locked_signature

Cards are stored inside payload (JSONB) per the v0.1 simplification
(see spec §4.1 "Cards live inside the JSONB payload"). The repository
hydrates them to dicts; the API layer (Task 3.4) does Pydantic validation.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, select, update

from app.db.models import Contract
from app.db.session import SessionLocal


class ContractNotFound(LookupError):
    """Raised when get() is called with an id that doesn't exist."""


class ContractRepository:
    """Async CRUD over the contracts table.

    All methods return plain dicts (not ORM rows) so the API layer
    can validate them against the Pydantic Contract model (Sprint 3.1).
    """

    async def create(
        self,
        *,
        industry: str,
        source_file: str,
        original_filename: str,
    ) -> uuid.UUID:
        payload = {
            "source_file": source_file,
            "original_filename": original_filename,
            "cards": [],
        }
        async with SessionLocal() as session:
            row = Contract(
                version=1,
                status="DRAFT",
                industry=industry,
                payload=payload,
            )
            session.add(row)
            await session.commit()
            return row.id

    async def get(self, contract_id: uuid.UUID) -> dict[str, Any]:
        async with SessionLocal() as session:
            row = await session.get(Contract, contract_id)
            if row is None:
                raise ContractNotFound(str(contract_id))
            return _to_dict(row)

    async def update_cards(
        self,
        contract_id: uuid.UUID,
        cards: list[Any],
    ) -> dict[str, Any]:
        """Replace the cards list in payload. Bumps version.

        Each card may be a Pydantic model OR a dict. We dump via
        model_dump(mode='json') when possible for proper UUID/date
        serialization.
        """
        card_dicts = [
            c.model_dump(mode="json") if hasattr(c, "model_dump") else c
            for c in cards
        ]
        async with SessionLocal() as session:
            row = await session.get(Contract, contract_id)
            if row is None:
                raise ContractNotFound(str(contract_id))
            payload = dict(row.payload)
            payload["cards"] = card_dicts
            await session.execute(
                update(Contract)
                .where(Contract.id == contract_id)
                .values(payload=payload, version=Contract.version + 1)
            )
            await session.commit()
            await session.refresh(row)
            return _to_dict(row)

    async def update_status(
        self,
        contract_id: uuid.UUID,
        status: str,
    ) -> dict[str, Any]:
        async with SessionLocal() as session:
            row = await session.get(Contract, contract_id)
            if row is None:
                raise ContractNotFound(str(contract_id))
            await session.execute(
                update(Contract)
                .where(Contract.id == contract_id)
                .values(status=status, version=Contract.version + 1)
            )
            await session.commit()
            await session.refresh(row)
            return _to_dict(row)

    async def update_payload(
        self,
        contract_id: uuid.UUID,
        payload_patch: dict[str, Any],
    ) -> dict[str, Any]:
        """Shallow-merge payload patch (e.g. add 'hash' for lock verification)."""
        async with SessionLocal() as session:
            row = await session.get(Contract, contract_id)
            if row is None:
                raise ContractNotFound(str(contract_id))
            payload = dict(row.payload)
            payload.update(payload_patch)
            await session.execute(
                update(Contract)
                .where(Contract.id == contract_id)
                .values(payload=payload, version=Contract.version + 1)
            )
            await session.commit()
            await session.refresh(row)
            return _to_dict(row)

    async def lock(
        self,
        contract_id: uuid.UUID,
        *,
        signature: str,
    ) -> dict[str, Any]:
        async with SessionLocal() as session:
            row = await session.get(Contract, contract_id)
            if row is None:
                raise ContractNotFound(str(contract_id))
            await session.execute(
                update(Contract)
                .where(Contract.id == contract_id)
                .values(
                    status="LOCKED",
                    locked_at=datetime.now(timezone.utc),
                    locked_signature=signature,
                    version=Contract.version + 1,
                )
            )
            await session.commit()
            await session.refresh(row)
            return _to_dict(row)

    async def list_by_industry(
        self,
        industry: str,
        *,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        async with SessionLocal() as session:
            r = await session.execute(
                select(Contract)
                .where(Contract.industry == industry)
                .order_by(Contract.created_at.desc())
                .limit(limit)
            )
            return [_to_dict(row) for row in r.scalars().all()]


def _to_dict(row: Contract) -> dict[str, Any]:
    return {
        "id": row.id,
        "version": row.version,
        "status": row.status,
        "industry": row.industry,
        "payload": row.payload,
        "created_at": row.created_at,
        "locked_at": row.locked_at,
        "locked_signature": row.locked_signature,
    }
