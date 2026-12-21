"""Tests for multi-tenant RLS schema, seed files, and tenant_connection helper."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from concierge_api.db.pool import tenant_connection

DB_DIR = Path(__file__).resolve().parents[1] / "db"
MIGRATION_FILE = DB_DIR / "migrations" / "001_initial_schema.sql"
SEED_FILE = DB_DIR / "seeds" / "001_bushveld_sanctuary.sql"


def test_migration_enables_rls_on_all_tenant_tables() -> None:
    sql = MIGRATION_FILE.read_text(encoding="utf-8")
    assert "CREATE EXTENSION IF NOT EXISTS vector;" in sql
    assert "CREATE OR REPLACE FUNCTION app_current_property_id()" in sql
    for table in (
        "rooms",
        "room_rate_overrides",
        "quotes",
        "bookings",
        "conversations",
        "messages",
        "knowledge_chunks",
        "guardrail_audit_logs",
    ):
        assert f"'{table}'" in sql
    assert "FORCE ROW LEVEL SECURITY" in sql
    assert "USING (property_id = app_current_property_id())" in sql


def test_seed_contains_bushveld_sanctuary_and_second_tenant() -> None:
    sql = SEED_FILE.read_text(encoding="utf-8")
    assert "Bushveld Sanctuary Lodge" in sql
    assert "Cape Winelands Manor" in sql
    assert "11111111-1111-1111-1111-111111111111" in sql
    assert "22222222-2222-2222-2222-222222222222" in sql
    assert "#BS-9041" in sql


@pytest.mark.asyncio
async def test_tenant_connection_sets_role_and_property_id() -> None:
    mock_conn = MagicMock()
    mock_conn.execute = AsyncMock()
    tx_cm = MagicMock()
    tx_cm.__aenter__ = AsyncMock(return_value=None)
    tx_cm.__aexit__ = AsyncMock(return_value=None)
    mock_conn.transaction.return_value = tx_cm

    acquire_cm = MagicMock()
    acquire_cm.__aenter__ = AsyncMock(return_value=mock_conn)
    acquire_cm.__aexit__ = AsyncMock(return_value=None)

    mock_pool = MagicMock()
    mock_pool.acquire.return_value = acquire_cm

    prop_id = "11111111-1111-1111-1111-111111111111"
    async with tenant_connection(prop_id, pool=mock_pool) as conn:
        assert conn is mock_conn

    mock_conn.execute.assert_any_call("SET LOCAL ROLE concierge_app")
    mock_conn.execute.assert_any_call(
        "SELECT set_config('app.current_property_id', $1, true)",
        prop_id,
    )


@pytest.mark.asyncio
async def test_tenant_connection_rejects_invalid_uuid() -> None:
    mock_pool = MagicMock()
    with pytest.raises(ValueError):
        async with tenant_connection("not-a-uuid", pool=mock_pool):
            pass
