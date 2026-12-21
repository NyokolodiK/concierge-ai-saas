-- ==============================================================================
-- 001_initial_schema.sql
-- Multi-tenant PostgreSQL + pgvector schema with strict Row-Level Security (RLS)
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- Non-superuser application role so PostgreSQL RLS policies are always enforced
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'concierge_app') THEN
        CREATE ROLE concierge_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
    END IF;
END
$$;

-- Fail-closed tenant context helper: returns NULL if unset, matching 0 rows under RLS
CREATE OR REPLACE FUNCTION app_current_property_id()
RETURNS UUID
LANGUAGE sql
STABLE
AS $$
    SELECT NULLIF(current_setting('app.current_property_id', true), '')::UUID;
$$;

-- ------------------------------------------------------------------------------
-- 1. Properties (Tenant Registry)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS properties (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    tagline TEXT,
    timezone TEXT NOT NULL DEFAULT 'Africa/Johannesburg',
    currency TEXT NOT NULL DEFAULT 'ZAR',
    whatsapp_number TEXT,
    whatsapp_phone_number_id TEXT,
    reservations_manager_name TEXT NOT NULL DEFAULT 'Reservations Desk',
    reservations_email TEXT,
    deposit_percentage INT NOT NULL DEFAULT 50 CHECK (deposit_percentage BETWEEN 10 AND 100),
    supported_languages TEXT[] NOT NULL DEFAULT ARRAY['en', 'af', 'zu', 'xh', 'de', 'fr', 'nl', 'pt'],
    widget_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    pms_provider TEXT NOT NULL DEFAULT 'standalone' CHECK (pms_provider IN ('standalone', 'nightsbridge', 'ical')),
    pms_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------------------------
-- 2. Rooms & Rate Overrides
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rooms (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    max_guests INT NOT NULL CHECK (max_guests > 0),
    total_units INT NOT NULL DEFAULT 1 CHECK (total_units > 0),
    base_rate_zar_cents BIGINT NOT NULL CHECK (base_rate_zar_cents > 0),
    weekend_rate_zar_cents BIGINT NOT NULL CHECK (weekend_rate_zar_cents > 0),
    perks TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    image_url TEXT,
    ical_import_url TEXT,
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (property_id, code)
);

CREATE INDEX IF NOT EXISTS idx_rooms_property_active ON rooms (property_id, is_active);

CREATE TABLE IF NOT EXISTS room_rate_overrides (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    room_id UUID NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    stay_date DATE NOT NULL,
    rate_zar_cents BIGINT CHECK (rate_zar_cents IS NULL OR rate_zar_cents > 0),
    blocked_units INT NOT NULL DEFAULT 0 CHECK (blocked_units >= 0),
    source TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'ical', 'nightsbridge')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (room_id, stay_date)
);

CREATE INDEX IF NOT EXISTS idx_room_rate_overrides_lookup
    ON room_rate_overrides (property_id, room_id, stay_date);

-- ------------------------------------------------------------------------------
-- 3. Quotes & Bookings
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS quotes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    session_id TEXT NOT NULL,
    room_id UUID NOT NULL REFERENCES rooms(id) ON DELETE RESTRICT,
    check_in DATE NOT NULL,
    check_out DATE NOT NULL,
    guests INT NOT NULL CHECK (guests > 0),
    nights INT NOT NULL CHECK (nights > 0),
    subtotal_zar_cents BIGINT NOT NULL CHECK (subtotal_zar_cents > 0),
    deposit_zar_cents BIGINT NOT NULL CHECK (deposit_zar_cents > 0),
    currency TEXT NOT NULL DEFAULT 'ZAR',
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'payment_initiated', 'paid', 'expired', 'cancelled')),
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (check_out > check_in)
);

CREATE INDEX IF NOT EXISTS idx_quotes_property_session ON quotes (property_id, session_id);

CREATE TABLE IF NOT EXISTS bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    booking_ref TEXT NOT NULL,
    quote_id UUID REFERENCES quotes(id) ON DELETE SET NULL,
    room_id UUID NOT NULL REFERENCES rooms(id) ON DELETE RESTRICT,
    channel TEXT NOT NULL CHECK (channel IN ('web_widget', 'whatsapp', 'admin_manual')),
    guest_name TEXT NOT NULL,
    guest_email TEXT,
    guest_phone TEXT,
    check_in DATE NOT NULL,
    check_out DATE NOT NULL,
    guests INT NOT NULL CHECK (guests > 0),
    total_zar_cents BIGINT NOT NULL CHECK (total_zar_cents >= 0),
    deposit_zar_cents BIGINT NOT NULL CHECK (deposit_zar_cents >= 0),
    deposit_paid BOOLEAN NOT NULL DEFAULT false,
    payfast_payment_id TEXT,
    status TEXT NOT NULL DEFAULT 'pending_deposit'
        CHECK (status IN ('pending_deposit', 'confirmed', 'cancelled', 'checked_in', 'completed')),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (property_id, booking_ref),
    CHECK (check_out > check_in)
);

CREATE INDEX IF NOT EXISTS idx_bookings_property_dates
    ON bookings (property_id, room_id, check_in, check_out);

-- ------------------------------------------------------------------------------
-- 4. Conversations & Messages (Channel-Agnostic)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    session_id TEXT NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('web_widget', 'whatsapp')),
    sender_id TEXT NOT NULL,
    guest_name TEXT,
    language TEXT NOT NULL DEFAULT 'en',
    status TEXT NOT NULL DEFAULT 'ai_active'
        CHECK (status IN ('ai_active', 'needs_human', 'human_takeover', 'resolved')),
    escalation_reason TEXT,
    escalation_urgency TEXT CHECK (escalation_urgency IS NULL OR escalation_urgency IN ('low', 'medium', 'high')),
    internal_notes TEXT,
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (property_id, session_id)
);

CREATE INDEX IF NOT EXISTS idx_conversations_property_status
    ON conversations (property_id, status, last_message_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('guest', 'assistant', 'staff', 'system')),
    content TEXT NOT NULL,
    tool_calls JSONB NOT NULL DEFAULT '[]'::jsonb,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_created
    ON messages (conversation_id, created_at ASC);

-- ------------------------------------------------------------------------------
-- 5. Knowledge Base Chunks (Multi-Tenant RAG with pgvector + FTS)
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    category TEXT NOT NULL
        CHECK (category IN ('policies', 'check_in', 'load_shedding', 'dining', 'activities')),
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    token_count INT NOT NULL DEFAULT 0,
    embedding vector(1536),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_property_category
    ON knowledge_chunks (property_id, category);

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding_hnsw
    ON knowledge_chunks USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_fts
    ON knowledge_chunks USING gin (to_tsvector('english', title || ' ' || content));

-- ------------------------------------------------------------------------------
-- 6. Guardrail & POPIA Audit Logs
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS guardrail_audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES conversations(id) ON DELETE SET NULL,
    channel TEXT NOT NULL CHECK (channel IN ('web_widget', 'whatsapp', 'system')),
    event_type TEXT NOT NULL CHECK (
        event_type IN (
            'prompt_injection_blocked',
            'popia_redaction',
            'tool_loop_cap',
            'discount_blocked',
            'validation_error'
        )
    ),
    severity TEXT NOT NULL DEFAULT 'medium' CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    redacted_snippet TEXT,
    action_taken TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_guardrail_audit_property_created
    ON guardrail_audit_logs (property_id, created_at DESC);

-- ------------------------------------------------------------------------------
-- 7. Row-Level Security (RLS) Policies Scoped by property_id
-- ------------------------------------------------------------------------------
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'rooms',
        'room_rate_overrides',
        'quotes',
        'bookings',
        'conversations',
        'messages',
        'knowledge_chunks',
        'guardrail_audit_logs'
    ]
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('DROP POLICY IF EXISTS tenant_isolation_policy ON %I;', tbl);
        EXECUTE format(
            'CREATE POLICY tenant_isolation_policy ON %I
             USING (property_id = app_current_property_id())
             WITH CHECK (property_id = app_current_property_id());',
            tbl
        );
    END LOOP;
END
$$;

-- Grant least-privilege table access to concierge_app
GRANT USAGE ON SCHEMA public TO concierge_app;
GRANT SELECT ON properties TO concierge_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON
    rooms,
    room_rate_overrides,
    quotes,
    bookings,
    conversations,
    messages,
    knowledge_chunks,
    guardrail_audit_logs
TO concierge_app;
