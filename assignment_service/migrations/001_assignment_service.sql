-- Run only after the shared base tables (shelters, needs, organizations,
-- assignments and deliveries) have been created successfully.

-- Add the request/review states used by the shelter-manager approval workflow.
DO $$
DECLARE
    check_row RECORD;
BEGIN
    FOR check_row IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'assignments'::regclass
          AND contype = 'c'
          AND pg_get_constraintdef(oid) ILIKE '%status%'
    LOOP
        EXECUTE format('ALTER TABLE assignments DROP CONSTRAINT %I', check_row.conname);
    END LOOP;
END $$;

ALTER TABLE assignments
    ALTER COLUMN status SET DEFAULT 'PENDING';

ALTER TABLE assignments
    ADD CONSTRAINT assignments_status_check
    CHECK (status IN (
        'PENDING',
        'ASSIGNED',
        'IN_PROGRESS',
        'FULFILLED',
        'CANCELLED',
        'REJECTED'
    ));

-- Only one active assignment may exist for a need.
-- PENDING requests may coexist until the shelter manager approves one.
CREATE UNIQUE INDEX IF NOT EXISTS uq_assignments_one_active_per_need
    ON assignments (need_id)
    WHERE status IN ('ASSIGNED', 'IN_PROGRESS');

-- Store Idempotency-Key records in the same transaction as the request.
CREATE TABLE IF NOT EXISTS assignment_idempotency_keys (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    assignment_id BIGINT NOT NULL REFERENCES assignments(assignment_id),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_assignment_idempotency_user_key UNIQUE (user_id, idempotency_key)
);

-- Transactional outbox: the database change and its event are committed together.
CREATE TABLE IF NOT EXISTS assignment_outbox (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP WITH TIME ZONE,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT
);

CREATE INDEX IF NOT EXISTS ix_assignment_outbox_pending
    ON assignment_outbox (event_id)
    WHERE published_at IS NULL;
