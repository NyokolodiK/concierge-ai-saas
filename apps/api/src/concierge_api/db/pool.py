"""Async PostgreSQL connection pool and fail-closed RLS tenant context."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

import asyncpg

from concierge_api.config import get_settings

_pool: asyncpg.Pool | None = None


async def init_db_pool(dsn: str | None = None) -> asyncpg.Pool:
    """Initialize the global asyncpg connection pool."""
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = await asyncpg.create_pool(
            dsn=dsn or settings.database_url,
            min_size=2,
            max_size=20,
        )
    return _pool


def get_db_pool() -> asyncpg.Pool:
    """Return the initialized asyncpg pool or raise if uninitialized."""
    if _pool is None:
        raise RuntimeError("Database pool has not been initialized. Call init_db_pool() first.")
    return _pool


async def close_db_pool() -> None:
    """Close the global asyncpg connection pool."""
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


@asynccontextmanager
async def tenant_connection(
    property_id: UUID | str,
    pool: asyncpg.Pool | None = None,
) -> AsyncIterator[asyncpg.Connection]:
    """Acquire a connection scoped to a single property_id via PostgreSQL RLS.

    Switches to the non-superuser `concierge_app` role and sets
    `app.current_property_id` for the duration of the transaction so that all
    RLS policies are strictly enforced and automatically reset on exit.
    """
    target_pool = pool or get_db_pool()
    normalized_id = str(UUID(str(property_id)))

    async with target_pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("SET LOCAL ROLE concierge_app")
            await conn.execute(
                "SELECT set_config('app.current_property_id', $1, true)",
                normalized_id,
            )
            yield conn
