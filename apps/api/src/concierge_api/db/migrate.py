"""CLI runner to apply SQL migrations and optional seed data."""

import argparse
import asyncio
from pathlib import Path

import asyncpg

from concierge_api.config import get_settings

DB_DIR = Path(__file__).resolve().parents[3] / "db"
MIGRATIONS_DIR = DB_DIR / "migrations"
SEEDS_DIR = DB_DIR / "seeds"


async def apply_sql_directory(conn: asyncpg.Connection, directory: Path) -> list[str]:
    """Execute all .sql files in sorted filename order inside transactions."""
    if not directory.exists():
        return []

    applied: list[str] = []
    for sql_file in sorted(directory.glob("*.sql")):
        sql = sql_file.read_text(encoding="utf-8")
        async with conn.transaction():
            await conn.execute(sql)
        applied.append(sql_file.name)
    return applied


async def run_migrations(dsn: str, seed: bool = False) -> tuple[list[str], list[str]]:
    """Run all migrations and optionally apply seed scripts."""
    conn = await asyncpg.connect(dsn=dsn)
    try:
        migrations = await apply_sql_directory(conn, MIGRATIONS_DIR)
        seeds = await apply_sql_directory(conn, SEEDS_DIR) if seed else []
        return migrations, seeds
    finally:
        await conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply Concierge SaaS database migrations.")
    parser.add_argument("--seed", action="store_true", help="Also apply seed data.")
    args = parser.parse_args()

    settings = get_settings()
    migrations, seeds = asyncio.run(run_migrations(settings.database_url, seed=args.seed))
    print(f"Applied migrations: {migrations}")
    if args.seed:
        print(f"Applied seeds: {seeds}")


if __name__ == "__main__":
    main()
