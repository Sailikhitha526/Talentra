-- ============================================================================
-- Migration V002: Application State Machine (BR-12) & Quarantine Tables (Step 25)
-- Idempotent and safely reversible via migrations/rollback_V002.sql.
-- ============================================================================

-- Step 08 / BR-12: Enforce legal hiring-funnel status transitions on UPDATE
CREATE OR REPLACE FUNCTION enforce_application_state_transition()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    is_legal BOOLEAN := FALSE;
BEGIN
    -- No-op updates keep the row unchanged.
    IF NEW.status_code = OLD.status_code THEN
        RETURN NEW;
    END IF;

    is_legal := CASE OLD.status_code
        WHEN 'APPLIED'     THEN NEW.status_code IN ('SHORTLISTED', 'REJECTED')
        WHEN 'SHORTLISTED' THEN NEW.status_code IN ('INTERVIEWED', 'REJECTED')
        WHEN 'INTERVIEWED' THEN NEW.status_code IN ('OFFERED', 'REJECTED')
        WHEN 'OFFERED'     THEN NEW.status_code IN ('JOINED', 'REJECTED')
        WHEN 'JOINED'      THEN FALSE
        WHEN 'REJECTED'    THEN FALSE
        ELSE FALSE
    END;

    IF NOT is_legal THEN
        RAISE EXCEPTION 'Illegal application state transition from % to % (BR-12)',
            OLD.status_code, NEW.status_code;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_application_state_transition ON application;
CREATE TRIGGER trg_application_state_transition
    BEFORE UPDATE OF status_code ON application
    FOR EACH ROW
    EXECUTE FUNCTION enforce_application_state_transition();

-- Step 25: Ingestion Run tracking (reconciliation audit)
CREATE TABLE IF NOT EXISTS ingestion_run (
    id                SERIAL PRIMARY KEY,
    source_name       VARCHAR(150) NOT NULL,
    target_table      VARCHAR(80)  NOT NULL,
    source_count      INTEGER      NOT NULL DEFAULT 0 CHECK (source_count >= 0),
    loaded_count      INTEGER      NOT NULL DEFAULT 0 CHECK (loaded_count >= 0),
    quarantined_count INTEGER      NOT NULL DEFAULT 0 CHECK (quarantined_count >= 0),
    status            VARCHAR(20)  NOT NULL DEFAULT 'RUNNING'
        CHECK (status IN ('RUNNING', 'COMPLETED', 'FAILED')),
    started_at        TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    finished_at       TIMESTAMPTZ
);

COMMENT ON TABLE ingestion_run IS 'Step 25: Reconciliation metadata for batch ingestion runs.';

-- Step 25: Ingestion Quarantine (rejected rows with explicit reason codes)
CREATE TABLE IF NOT EXISTS ingestion_quarantine (
    id           SERIAL PRIMARY KEY,
    run_id       INTEGER     NOT NULL
        REFERENCES ingestion_run(id) ON DELETE CASCADE,
    target_table VARCHAR(80) NOT NULL,
    row_number   INTEGER     NOT NULL CHECK (row_number > 0),
    reason_code  VARCHAR(60) NOT NULL,
    reason_detail TEXT       NOT NULL,
    raw_payload  JSONB       NOT NULL,
    recorded_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ingestion_quarantine_run
    ON ingestion_quarantine (run_id);

COMMENT ON TABLE ingestion_quarantine IS 'Step 25: Quarantined inbound records rejected during validate-transform-load.';
