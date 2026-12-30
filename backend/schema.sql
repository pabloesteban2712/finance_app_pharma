CREATE TABLE companies (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL,
    tax_id TEXT NOT NULL UNIQUE,
    country_code CHAR(2) NOT NULL,
    industry TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE clients (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id BIGINT NOT NULL REFERENCES companies (id),
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    country_code CHAR(2) NOT NULL,
    risk_level TEXT NOT NULL DEFAULT 'LOW' CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE products (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    unit_cost NUMERIC(12, 2) NOT NULL CHECK (unit_cost >= 0),
    currency CHAR(3) NOT NULL DEFAULT 'EUR',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE transactions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_id BIGINT NOT NULL REFERENCES clients (id),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    currency CHAR(3) NOT NULL DEFAULT 'EUR',
    channel TEXT NOT NULL CHECK (channel IN ('WEB', 'MOBILE', 'POS', 'API')),
    payment_method TEXT NOT NULL CHECK (payment_method IN ('CARD', 'BANK_TRANSFER', 'WALLET')),
    country_code CHAR(2) NOT NULL,
    ip_address INET,
    device_id TEXT,
    occurred_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    source TEXT NOT NULL DEFAULT 'LIVE' CHECK (source IN ('LIVE', 'HISTORICAL')),
    external_id TEXT UNIQUE,
    request_hash TEXT,
    order_status TEXT NOT NULL DEFAULT 'PENDING_SCREENING'
      CHECK (order_status IN ('HISTORICAL', 'PENDING_SCREENING', 'NORMAL', 'HELD_FOR_REVIEW', 'BLOCKED', 'RELEASED')),
    CHECK ((source = 'HISTORICAL' AND order_status = 'HISTORICAL')
      OR (source = 'LIVE' AND order_status <> 'HISTORICAL'))
);

CREATE TABLE transaction_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id BIGINT NOT NULL REFERENCES transactions (id) ON DELETE CASCADE,
    product_id BIGINT NOT NULL REFERENCES products (id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    UNIQUE (transaction_id, product_id)
);

CREATE TABLE industry_categories (
    industry TEXT NOT NULL,
    category TEXT NOT NULL,
    PRIMARY KEY (industry, category)
);

CREATE INDEX idx_clients_company ON clients (company_id);
CREATE INDEX idx_transactions_client_time ON transactions (client_id, occurred_at DESC);
CREATE INDEX idx_transactions_occurred_at ON transactions (occurred_at);
CREATE INDEX idx_items_product ON transaction_items (product_id);

CREATE TABLE fraud_evaluations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id BIGINT NOT NULL UNIQUE REFERENCES transactions (id),
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED', 'PENDING_RETRY')),
    decision TEXT CHECK (decision IN ('FRAUD', 'NO_FRAUD')),
    decision_source TEXT CHECK (decision_source IN ('RULES', 'LLM')),
    signals JSONB NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(signals) = 'array'),
    evidence_codes JSONB NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(evidence_codes) = 'array'),
    explanation TEXT,
    model_name TEXT,
    rule_version TEXT NOT NULL DEFAULT 'rules-v1',
    prompt_version TEXT,
    error_message TEXT,
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((status = 'COMPLETED' AND decision IS NOT NULL AND decision_source IS NOT NULL
      AND explanation IS NOT NULL AND length(trim(explanation)) > 0)
      OR (status <> 'COMPLETED' AND decision IS NULL)),
    UNIQUE (id, transaction_id)
);

CREATE TABLE internal_users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('READER', 'REVIEWER', 'ADMIN')),
    department TEXT NOT NULL CHECK (department IN ('FRAUD', 'CUSTOMER_CARE', 'COMPLIANCE', 'FINANCE')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE tickets (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id BIGINT NOT NULL UNIQUE REFERENCES transactions (id),
    evaluation_id BIGINT NOT NULL UNIQUE REFERENCES fraud_evaluations (id),
    status TEXT NOT NULL CHECK (status IN ('OPEN', 'IN_REVIEW', 'WAITING_ON_DEPARTMENT', 'RESOLVED')),
    current_department TEXT NOT NULL CHECK (current_department IN ('FRAUD', 'CUSTOMER_CARE', 'COMPLIANCE')),
    current_assignee_id BIGINT REFERENCES internal_users (id),
    fraud_owner_id BIGINT REFERENCES internal_users (id),
    resolution TEXT CHECK (resolution IN ('CONFIRMED_FRAUD', 'FALSE_ALARM')),
    resolution_note TEXT,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ,
    CHECK ((status = 'RESOLVED' AND resolution IS NOT NULL AND resolved_at IS NOT NULL)
      OR (status <> 'RESOLVED' AND resolution IS NULL AND resolved_at IS NULL)),
    CHECK ((status = 'OPEN' AND current_department = 'FRAUD'
        AND current_assignee_id IS NULL AND fraud_owner_id IS NULL)
      OR (status = 'IN_REVIEW' AND current_department = 'FRAUD'
        AND current_assignee_id IS NOT NULL AND fraud_owner_id IS NOT NULL)
      OR (status = 'WAITING_ON_DEPARTMENT'
        AND current_department IN ('CUSTOMER_CARE', 'COMPLIANCE') AND fraud_owner_id IS NOT NULL)
      OR (status = 'RESOLVED' AND current_department = 'FRAUD'
        AND current_assignee_id IS NULL AND fraud_owner_id IS NOT NULL)),
    FOREIGN KEY (evaluation_id, transaction_id)
      REFERENCES fraud_evaluations (id, transaction_id)
);

CREATE INDEX idx_tickets_queue ON tickets (status, current_department, created_at);

CREATE TABLE ticket_requests (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES tickets (id),
    from_department TEXT NOT NULL CHECK (from_department IN ('FRAUD', 'CUSTOMER_CARE', 'COMPLIANCE')),
    to_department TEXT NOT NULL CHECK (to_department IN ('CUSTOMER_CARE', 'COMPLIANCE')),
    question TEXT NOT NULL CHECK (length(trim(question)) > 0),
    answer TEXT,
    asked_by BIGINT NOT NULL REFERENCES internal_users (id),
    answered_by BIGINT REFERENCES internal_users (id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    answered_at TIMESTAMPTZ,
    CHECK ((answer IS NULL AND answered_by IS NULL AND answered_at IS NULL)
      OR (answer IS NOT NULL AND length(trim(answer)) > 0
        AND answered_by IS NOT NULL AND answered_at IS NOT NULL)),
    CHECK (from_department <> to_department)
);

CREATE UNIQUE INDEX idx_one_open_request_per_ticket ON ticket_requests (ticket_id) WHERE answer IS NULL;

CREATE TABLE ticket_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES tickets (id),
    actor_id BIGINT REFERENCES internal_users (id),
    event_type TEXT NOT NULL,
    comment TEXT,
    from_status TEXT,
    to_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_ticket_events_ticket_time ON ticket_events (ticket_id, created_at, id);

CREATE VIEW live_transaction_facts AS
SELECT t.id AS transaction_id, t.client_id, c.company_id,
       co.name AS company_name, c.full_name AS client_name,
       t.amount, t.currency, t.channel, t.country_code, t.occurred_at,
       t.order_status, e.decision, tk.resolution
FROM transactions t
JOIN clients c ON c.id = t.client_id
JOIN companies co ON co.id = c.company_id
LEFT JOIN fraud_evaluations e ON e.transaction_id = t.id
LEFT JOIN tickets tk ON tk.transaction_id = t.id
WHERE t.source = 'LIVE';
