import json
from typing import Optional

from ..database import get_pool
from ..models import UserContextRecord


async def upsert_user_context(tenant_id: str, user_id: str, context: UserContextRecord) -> None:
    pool = await get_pool()
    await pool.execute(
        """
        INSERT INTO user_contexts (tenant_id, user_id, persona, segment, confidence_score, context_data, generated_at)
        VALUES ($1, $2, $3, $4, $5, $6::jsonb, NOW())
        ON CONFLICT (tenant_id, user_id)
        DO UPDATE SET
          persona = EXCLUDED.persona,
          segment = EXCLUDED.segment,
          confidence_score = EXCLUDED.confidence_score,
          context_data = EXCLUDED.context_data,
          generated_at = NOW()
        """,
        tenant_id,
        user_id,
        context.persona,
        context.segment,
        context.confidence_score,
        json.dumps(context.model_dump()),
    )


async def get_latest_user_context(tenant_id: str, user_id: str) -> Optional[UserContextRecord]:
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT context_data FROM user_contexts WHERE tenant_id = $1 AND user_id = $2 LIMIT 1",
        tenant_id,
        user_id,
    )
    if row is None:
        return None
    value = row["context_data"]
    if isinstance(value, str):
        value = json.loads(value)
    return UserContextRecord.model_validate(value)
