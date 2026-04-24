import json
from typing import Any, Optional, Tuple

import asyncpg

from ..database import get_pool
from ..models import DbEventRow


class TenantMismatchError(Exception):
    pass


async def insert_event(
    conn: asyncpg.Connection,
    *,
    event_id: str,
    tenant_id: str,
    user_id: str,
    event_type: str,
    timestamp,
    properties: dict[str, Any],
    session_id: Optional[str],
) -> Tuple[bool, Optional[str]]:
    row = await conn.fetchrow(
        """
        INSERT INTO events (event_id, tenant_id, user_id, event_type, "timestamp", properties, session_id)
        VALUES ($1::uuid, $2, $3, $4, $5, $6::jsonb, $7)
        ON CONFLICT (event_id) DO NOTHING
        RETURNING id::text
        """,
        event_id,
        tenant_id,
        user_id,
        event_type,
        timestamp,
        json.dumps(properties or {}),
        session_id,
    )
    if row and row["id"]:
        return True, row["id"]

    dup = await conn.fetchrow(
        "SELECT id::text, tenant_id FROM events WHERE event_id = $1::uuid LIMIT 1",
        event_id,
    )
    if dup is None:
        return False, None
    if dup["tenant_id"] != tenant_id:
        raise TenantMismatchError("event_id already ingested for a different tenant")
    return False, dup["id"]


def _normalize_json_value(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    if isinstance(value, dict):
        return value
    return {}


async def list_user_events(tenant_id: str, user_id: str, limit: int = 50) -> list[DbEventRow]:
    pool = await get_pool()
    rows = await pool.fetch(
        """
        SELECT event_id::text, event_type, "timestamp", properties, session_id
        FROM events
        WHERE tenant_id = $1 AND user_id = $2
        ORDER BY "timestamp" DESC
        LIMIT $3
        """,
        tenant_id,
        user_id,
        limit,
    )
    return [
        DbEventRow(
            event_id=row["event_id"],
            event_type=row["event_type"],
            timestamp=row["timestamp"],
            properties=_normalize_json_value(row["properties"]),
            session_id=row["session_id"],
        )
        for row in rows
    ]


async def count_user_events(tenant_id: str, user_id: str) -> int:
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT COUNT(*)::text AS c FROM events WHERE tenant_id = $1 AND user_id = $2",
        tenant_id,
        user_id,
    )
    return int(row["c"] if row else 0)
