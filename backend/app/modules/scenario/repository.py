"""ScenarioRepository — async CRUD for scenario templates (Entry3-P0 T006).

Implements a "business-model agnostic" repository pattern:
- Takes a session as a constructor argument (so tests can mock it)
- Returns plain dicts (the API layer validates via Pydantic models)
- Uses raw SQLAlchemy Core text() for queries — no ORM mapping
  (the Pydantic business models in app.models.scenario are the
  single source of truth for entity shape).

Schema (003_scenario.sql):
  scenario_templates: id UUID PK, name, description, category_id, owner_id,
                      status, time_grain, default_filters JSONB,
                      latest_preview_id, created_at, updated_at
  scenario_categories: id, name, description, sort_order, enabled, created_at
"""
from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal


class ScenarioNotFound(LookupError):
    """Raised when get/update/archive is called with an id that doesn't exist."""


class ScenarioRepository:
    """Async CRUD over scenario_templates.

    Usage:
        async with SessionLocal() as session:
            repo = ScenarioRepository(session=session)
            template_id = await repo.create_template(...)
    """

    def __init__(self, session: AsyncSession | None = None) -> None:
        # Allow injection for tests; default to a fresh SessionLocal
        self._session = session
        self._owns_session = session is None

    async def _get_session(self) -> AsyncSession:
        if self._session is not None:
            return self._session
        self._session = SessionLocal()
        return self._session

    async def __aenter__(self) -> "ScenarioRepository":
        await self._get_session()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None

    # -----------------------------------------------------------------
    # create_template
    # -----------------------------------------------------------------
    async def create_template(
        self,
        *,
        name: str,
        category_id: UUID,
        owner_id: UUID,
        description: str | None = None,
        time_grain: str = "month",
        default_filters: dict | None = None,
    ) -> UUID:
        new_id = uuid4()
        sql = text(
            "INSERT INTO scenario_templates "
            "(id, name, description, category_id, owner_id, status, time_grain, default_filters) "
            "VALUES (:id, :name, :description, :category_id, :owner_id, :status, :time_grain, "
            "CAST(:default_filters AS JSONB))"
        )
        session = await self._get_session()
        await session.execute(sql, {
            "id": new_id,
            "name": name,
            "description": description,
            "category_id": category_id,
            "owner_id": owner_id,
            "status": "DRAFT",
            "time_grain": time_grain,
            "default_filters": default_filters or {},
        })
        await session.commit()
        return new_id

    # -----------------------------------------------------------------
    # get_template
    # -----------------------------------------------------------------
    async def get_template(self, template_id: UUID) -> dict[str, Any]:
        sql = text(
            "SELECT id, name, description, category_id, owner_id, status, time_grain, "
            "default_filters, latest_preview_id, created_at, updated_at "
            "FROM scenario_templates WHERE id = :id"
        )
        session = await self._get_session()
        result = await session.execute(sql, {"id": template_id})
        row = result.first()
        if row is None:
            raise ScenarioNotFound(f"scenario_templates[{template_id}] not found")
        return _row_to_dict(row)

    # -----------------------------------------------------------------
    # update_template  (partial update)
    # -----------------------------------------------------------------
    async def update_template(
        self,
        template_id: UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        time_grain: str | None = None,
        default_filters: dict | None = None,
    ) -> dict[str, Any]:
        # Verify exists first
        await self.get_template(template_id)

        sets: list[str] = []
        params: dict[str, Any] = {"id": template_id}
        if name is not None:
            sets.append("name = :name")
            params["name"] = name
        if description is not None:
            sets.append("description = :description")
            params["description"] = description
        if time_grain is not None:
            sets.append("time_grain = :time_grain")
            params["time_grain"] = time_grain
        if default_filters is not None:
            sets.append("default_filters = CAST(:default_filters AS JSONB)")
            params["default_filters"] = default_filters

        if sets:
            sets.append("updated_at = now()")
            sql = text(
                f"UPDATE scenario_templates SET {', '.join(sets)} WHERE id = :id"
            )
            session = await self._get_session()
            await session.execute(sql, params)
            await session.commit()

        # Re-fetch
        return await self.get_template(template_id)

    # -----------------------------------------------------------------
    # list_templates  (with optional filters)
    # -----------------------------------------------------------------
    async def list_templates(
        self,
        *,
        category_id: UUID | None = None,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        where_clauses: list[str] = []
        params: dict[str, Any] = {"limit": limit, "offset": offset}
        if category_id is not None:
            where_clauses.append("category_id = :category_id")
            params["category_id"] = category_id
        if status is not None:
            where_clauses.append("status = :status")
            params["status"] = status
        where_sql = f" WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        sql = text(
            "SELECT id, name, description, category_id, owner_id, status, time_grain, "
            "default_filters, latest_preview_id, created_at, updated_at "
            f"FROM scenario_templates{where_sql} "
            "ORDER BY created_at DESC LIMIT :limit OFFSET :offset"
        )
        session = await self._get_session()
        result = await session.execute(sql, params)
        return [_row_to_dict(row) for row in result]

    # -----------------------------------------------------------------
    # archive_template  (soft delete — status=ARCHIVED)
    # -----------------------------------------------------------------
    async def archive_template(self, template_id: UUID) -> dict[str, Any]:
        # Verify exists
        await self.get_template(template_id)

        sql = text(
            "UPDATE scenario_templates SET status = 'ARCHIVED', updated_at = now() "
            "WHERE id = :id"
        )
        session = await self._get_session()
        await session.execute(sql, {"id": template_id})
        await session.commit()
        return await self.get_template(template_id)


# ---------------------------------------------------------------------------
# Row → dict helper
# ---------------------------------------------------------------------------

def _row_to_dict(row: Any) -> dict[str, Any]:
    """Convert a SQLAlchemy Row to a plain dict (compatible with Pydantic v2)."""
    if hasattr(row, "_mapping"):
        mapping = row._mapping
    else:
        # Already a dict
        mapping = row
    result: dict[str, Any] = {}
    for key, value in mapping.items():
        # Normalize UUID and datetime for JSON round-trip
        if isinstance(value, UUID):
            result[key] = str(value)
        elif isinstance(value, dict):
            result[key] = dict(value)
        else:
            result[key] = value
    return result
