"""Apache Doris async client (MySQL protocol via aiomysql).

Doris speaks MySQL wire protocol on port 9030, so aiomysql works as-is.
For v0.1, we keep this thin — connection per call. v0.2 can add a pool.
"""
from __future__ import annotations

import logging
from typing import Any

import aiomysql

from app.config import settings

log = logging.getLogger(__name__)


class DorisClient:
    """Thin async wrapper for Doris over MySQL protocol.

    Usage:
        c = DorisClient()
        if await c.ping():
            rows = await c.execute("SELECT COUNT(*) FROM dwd_user_active_di")
    """

    def __init__(self) -> None:
        self._host = settings.doris_host
        self._port = settings.doris_port
        self._user = settings.doris_user
        self._password = settings.doris_password
        self._db = settings.doris_database
        self._connect_timeout: int = 3  # seconds — fail fast

    async def _connect(self) -> aiomysql.Connection:
        return await aiomysql.connect(
            host=self._host,
            port=self._port,
            user=self._user,
            password=self._password,
            db=self._db,
            connect_timeout=self._connect_timeout,
            autocommit=True,
        )

    async def ping(self) -> bool:
        """Returns True if Doris responds to SELECT 1, False on any error."""
        try:
            conn = await self._connect()
        except Exception as e:
            log.debug("Doris ping connect failed: %s", e)
            return False
        try:
            async with conn.cursor() as cur:
                await cur.execute("SELECT 1")
                row = await cur.fetchone()
                return row is not None and row[0] == 1
        except Exception as e:
            log.debug("Doris ping query failed: %s", e)
            return False
        finally:
            conn.close()

    async def execute(self, sql: str, params: tuple | list | None = None) -> list[tuple]:
        """Execute a SELECT and return all rows as a list of tuples.

        For non-SELECT statements, returns [] and lets caller check rowcount
        via execute_write().
        """
        conn = await self._connect()
        try:
            async with conn.cursor() as cur:
                await cur.execute(sql, params or ())
                if sql.lstrip().upper().startswith("SELECT") or sql.lstrip().upper().startswith("SHOW") or sql.lstrip().upper().startswith("WITH"):
                    return list(await cur.fetchall())
                return []
        finally:
            conn.close()

    async def execute_write(self, sql: str, params: tuple | list | None = None) -> int:
        """Execute an INSERT/UPDATE/DELETE/CREATE. Returns affected rowcount."""
        conn = await self._connect()
        try:
            async with conn.cursor() as cur:
                await cur.execute(sql, params or ())
                return cur.rowcount
        finally:
            conn.close()

    async def explain(self, sql: str) -> list[dict[str, Any]]:
        """Run EXPLAIN on a SQL, return rows as list of dicts (best-effort).

        Note: Doris EXPLAIN output schema varies by version. We normalize
        column names to lowercase and coerce values to str.
        """
        conn = await self._connect()
        try:
            async with conn.cursor() as cur:
                await cur.execute(f"EXPLAIN {sql}")
                cols = [d[0].lower() for d in cur.description] if cur.description else []
                rows = await cur.fetchall()
                return [dict(zip(cols, [str(v) for v in r])) for r in rows]
        finally:
            conn.close()
