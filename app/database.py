from contextlib import asynccontextmanager
from typing import Optional

import asyncpg

from .config import get_settings
from .logger import logger

pool: Optional[asyncpg.Pool] = None

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  event_id UUID NOT NULL UNIQUE,
  tenant_id VARCHAR(255) NOT NULL,
  user_id VARCHAR(255) NOT NULL,
  event_type VARCHAR(50) NOT NULL,
  "timestamp" TIMESTAMPTZ NOT NULL,
  properties JSONB NOT NULL DEFAULT '{}'::jsonb,
  session_id VARCHAR(255),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_events_tenant_user_time
  ON events (tenant_id, user_id, "timestamp" DESC);

CREATE INDEX IF NOT EXISTS idx_events_tenant_user
  ON events (tenant_id, user_id);

CREATE TABLE IF NOT EXISTS user_contexts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id VARCHAR(255) NOT NULL,
  user_id VARCHAR(255) NOT NULL,
  persona TEXT,
  segment VARCHAR(100),
  confidence_score DOUBLE PRECISION,
  context_data JSONB NOT NULL,
  generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT uq_user_contexts_tenant_user UNIQUE (tenant_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_user_contexts_tenant_user
  ON user_contexts (tenant_id, user_id);

CREATE TABLE IF NOT EXISTS processing_audit (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  event_id UUID NOT NULL,
  worker_id VARCHAR(255) NOT NULL DEFAULT 'context-worker',
  processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  status VARCHAR(50) NOT NULL,
  retry_count INT NOT NULL DEFAULT 0,
  CONSTRAINT uq_processing_audit UNIQUE (event_id, worker_id)
);
"""


async def get_pool() -> asyncpg.Pool:
    global pool
    if pool is None:
        settings = get_settings()
        pool = await asyncpg.create_pool(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            database=settings.DB_NAME,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            min_size=1,
            max_size=settings.DB_POOL_MAX,
            timeout=5,
        )
    return pool


async def initialize_database() -> None:
    db = await get_pool()
    async with db.acquire() as conn:
        await conn.execute(SCHEMA_SQL)
    logger.info("Database schema ensured")


async def close_database() -> None:
    global pool
    if pool is not None:
        await pool.close()
        pool = None


@asynccontextmanager
async def transaction():
    db = await get_pool()
    async with db.acquire() as conn:
        tx = conn.transaction()
        await tx.start()
        try:
            yield conn
            await tx.commit()
        except Exception:
            await tx.rollback()
            raise
