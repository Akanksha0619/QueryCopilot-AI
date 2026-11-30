CREATE TABLE conversations (
    id uuid PRIMARY KEY,
    thread_id uuid NOT NULL UNIQUE,
    title varchar(200) NOT NULL,
    status varchar(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_conversations_updated_at ON conversations (updated_at DESC);

CREATE TABLE messages (
    id uuid PRIMARY KEY,
    seq bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    conversation_id uuid NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    role varchar(20) NOT NULL CHECK (role IN ('user', 'assistant')),
    content text NOT NULL,
    requested_output varchar(10) CHECK (requested_output IN ('sql', 'python')),
    generated_code text,
    validation_status varchar(20),
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_code_only_when_approved
        CHECK (generated_code IS NULL OR (validation_status IS NOT NULL AND validation_status = 'approved'))
);
CREATE INDEX ix_messages_conversation_seq ON messages (conversation_id, seq);

CREATE TABLE audit_logs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id uuid REFERENCES conversations (id) ON DELETE SET NULL,
    event_type varchar(60) NOT NULL,
    policy_decision varchar(20) NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    request_id varchar(64) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_logs_conversation ON audit_logs (conversation_id);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE TABLE chat_requests (
    idempotency_key varchar(64) PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    payload_hash char(64) NOT NULL,
    status varchar(20) NOT NULL CHECK (status IN ('in_progress', 'completed')),
    response jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_one_active_request_per_conversation
    ON chat_requests (conversation_id) WHERE status = 'in_progress';
