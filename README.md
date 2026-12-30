# SA Hotel & Lodge AI Concierge SaaS

Multi-tenant, channel-agnostic AI Concierge & Direct Booking Agent for South African hotels, guesthouses, and safari lodges. Built for commission-free direct ZAR bookings across **Web Widget** and **WhatsApp Cloud API**.

## Architecture Diagram

```mermaid
flowchart TB
    subgraph Channels["Guest & Staff Channels"]
        W["Web Widget<br/>Preact Shadow DOM (&lt;hotel-concierge-widget&gt;)"]
        WA["WhatsApp Cloud API<br/>(Graph API v26.0 + HMAC)"]
        ADM["Property Admin Portal<br/>Next.js App Router (X-Admin-Key)"]
    end

    subgraph API["FastAPI Backend (apps/api)"]
        SSE["SSE Streaming & Chat Routes<br/>(/api/v1/concierge/chat, /chat/stream, /history, /book)"]
        WH["Webhooks<br/>(/webhooks/whatsapp, /webhooks/payfast/itn)"]
        ADMR["Admin API<br/>(/api/v1/admin/*)"]
        GR["Pre-LLM Guardrails & POPIA<br/>(13-digit SA ID Redaction + Injection Block)"]
        ENG["Bounded Concierge Engine<br/>(Max 4 Tool Steps + History Persistence)"]
        RAG["Hybrid RAG Retriever<br/>(70% pgvector + 30% Postgres FTS)"]
        TOOLS["5 Whitelisted Pydantic Tools<br/>(search_knowledge, check_availability,<br/>calculate_quote, create_payment_link, escalate)"]
    end

    subgraph External["AI, PMS & Payments"]
        GEM["Google Gemini Free Tier<br/>(gemini-3.5-flash-lite + text-embedding-004)"]
        PMS["PMS Adapters<br/>(Standalone, NightsBridge v5 / Sample, iCal)"]
        PF["PayFast ZAR Gateway<br/>(Signed Deposit Links + ITN)"]
    end

    subgraph Data["Data & Cache Layer"]
        PG[("PostgreSQL 16 + pgvector<br/>Multi-Tenant RLS (property_id)")]
        RD[("Redis<br/>WhatsApp Webhook Dedup")]
    end

    W -->|"SSE + REST + localStorage session"| SSE
    WA -->|"HMAC-SHA256 Webhook"| WH
    ADM -->|"X-Admin-Key"| ADMR

    SSE --> GR --> ENG
    WH --> RD
    WH --> GR
    ENG <-->|"Multi-turn history & tool calls"| PG
    ENG <-->|"Function calling + thoughtSignature"| GEM
    ENG --> TOOLS
    TOOLS --> RAG
    RAG <-->|"1536-d HNSW + GIN FTS"| PG
    RAG --> GEM
    TOOLS --> PMS
    PMS <--> PG
    TOOLS --> PF
    WH -->|"PayFast ITN confirm"| PG
    ADMR <-->|"RLS-scoped queries"| PG
```

## Monorepo Layout

- `apps/api`: Python 3.12+, FastAPI, Pydantic v2, `uv`, `asyncpg`, Redis, `pgvector`
- `apps/widget`: Preact + `@preact/signals` + TypeScript + Vite (IIFE Shadow DOM Web Component `<hotel-concierge-widget>`) with SSE streaming, XSS-safe Markdown rendering, `localStorage` session continuity, and inline automated booking
- `apps/admin`: Next.js App Router + React + TypeScript + Tailwind CSS (Property Admin Portal with `ADMIN_API_KEY` sign-in, Overview, Live Inbox, Bookings & PMS, Knowledge Base, Channels, and Guardrails)

## Quickstart

1. Copy `.env.example` to `.env` and configure secrets (`GEMINI_API_KEY`, `ADMIN_API_KEY`, etc.).
2. Start PostgreSQL (`pgvector`) and Redis:
   ```bash
   docker compose up -d
   ```
3. Set up the API environment, migrate, and seed demo properties:
   ```bash
   cd apps/api && uv sync --extra dev
   make migrate && make seed
   ```
4. Run tests, lint, and offline/live Gemini evals:
   ```bash
   make api-test
   make eval-offline
   make eval-live   # requires GEMINI_API_KEY
   ```
5. Start the local stack:
   ```bash
   make api-dev
   make admin-dev
   make widget-dev
   ```
