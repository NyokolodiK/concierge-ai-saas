# SA Hotel & Lodge AI Concierge SaaS

Multi-tenant, channel-agnostic AI Concierge & Direct Booking Agent for South African hotels, guesthouses, and safari lodges.

## Monorepo Layout

- `apps/api`: Python 3.12+, FastAPI, Pydantic v2, `uv`, `asyncpg`, Redis, `pgvector`
- `apps/widget`: Preact + `@preact/signals` + TypeScript + Vite (IIFE Shadow DOM Web Component `<hotel-concierge-widget>`)
- `apps/admin`: Next.js App Router + React + TypeScript + Tailwind CSS (Property Admin Portal)

## Quickstart

1. Copy `.env.example` to `.env` and configure secrets.
2. Start PostgreSQL (`pgvector`) and Redis:
   ```bash
   docker compose up -d
   ```
3. Set up the API environment:
   ```bash
   cd apps/api && uv sync
   ```
