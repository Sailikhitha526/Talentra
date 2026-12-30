-- ============================================================================
-- Talentra — Job Search & Demand Management Platform
-- Northbridge Workforce Systems
-- Phase 2 Schema: Governance, Privacy, Collaboration & Ledger (MOD-05 to MOD-08)
--   MOD-05: Candidate Privacy & Employer Blocking (BR-05)
--   MOD-06: Consultant Engagement Sharing (BR-04 extension)
--   MOD-07: Interview & Offer Coordination
--   MOD-08: Append-Only Wallet Ledger (BR-11)
-- Idempotent: Safe to re-run.
-- ============================================================================

DROP TABLE IF EXISTS offer_record CASCADE;
DROP TABLE IF EXISTS interview_schedule CASCADE;
DROP TABLE IF EXISTS consultant_engagement CASCADE;
DROP TABLE IF EXISTS wallet_ledger CASCADE;
DROP TABLE IF EXISTS user_block CASCADE;
DROP FUNCTION IF EXISTS prevent_ledger_modification() CASCADE;

-- MOD-05: User Block (BR-05 candidate-to-organisation visibility restriction)
CREATE TABLE user_block (
    id                      SERIAL PRIMARY KEY,
    blocker_candidate_id    INTEGER     NOT NULL
        REFERENCES candidate_profile(id) ON DELETE CASCADE,
    blocked_organisation_id INTEGER     NOT NULL
        REFERENCES employer_organisation(id) ON DELETE CASCADE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_block_pair UNIQUE (blocker_candidate_id, blocked_organisation_id)
);

CREATE INDEX idx_user_block_blocked_org
    ON user_block (blocked_organisation_id);

COMMENT ON TABLE user_block IS 'MOD-05 (BR-05): Candidates blocking specific employer organisations from viewing their profiles.';

-- MOD-06: Consultant Engagement (tracks external consultant agency assignments)
CREATE TABLE consultant_engagement (
    id                SERIAL PRIMARY KEY,
    job_id            INTEGER      NOT NULL
        REFERENCES job_requirement(id) ON DELETE CASCADE,
    consultant_agency VARCHAR(150) NOT NULL,
    commission_pct    NUMERIC(5, 2) NOT NULL DEFAULT 8.33
        CHECK (commission_pct >= 0 AND commission_pct <= 100),
    is_active         BOOLEAN      NOT NULL DEFAULT TRUE,
    assigned_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_consultant_job_agency UNIQUE (job_id, consultant_agency)
);

COMMENT ON TABLE consultant_engagement IS 'MOD-06: Agency engagements linked to consultant-open job requirements (BR-04).';

-- MOD-07: Interview Schedule
CREATE TABLE interview_schedule (
    id              SERIAL PRIMARY KEY,
    application_id  INTEGER      NOT NULL
        REFERENCES application(id) ON DELETE CASCADE,
    round_name      VARCHAR(80)  NOT NULL,
    interviewer     VARCHAR(150) NOT NULL,
    scheduled_at    TIMESTAMPTZ  NOT NULL,
    outcome         VARCHAR(30)  NOT NULL DEFAULT 'PENDING'
        CHECK (outcome IN ('PENDING', 'PASSED', 'FAILED', 'RESCHEDULED'))
);

COMMENT ON TABLE interview_schedule IS 'MOD-07: Interview rounds tied to active applications.';

-- MOD-07: Offer Record
CREATE TABLE offer_record (
    id               SERIAL PRIMARY KEY,
    application_id   INTEGER        NOT NULL UNIQUE
        REFERENCES application(id) ON DELETE CASCADE,
    offered_salary   NUMERIC(14, 2) NOT NULL CHECK (offered_salary >= 0),
    currency_code    CHAR(3)        NOT NULL DEFAULT 'INR',
    offer_status     VARCHAR(30)    NOT NULL DEFAULT 'EXTENDED'
        CHECK (offer_status IN ('EXTENDED', 'ACCEPTED', 'DECLINED', 'WITHDRAWN')),
    extended_at      TIMESTAMPTZ    NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE offer_record IS 'MOD-07: Formal compensation offers issued for shortlisted/interviewed candidates.';

-- MOD-08: Wallet Ledger (BR-11 Append-Only Immutable Financial Ledger)
CREATE TABLE wallet_ledger (
    id              SERIAL PRIMARY KEY,
    organisation_id INTEGER        NOT NULL
        REFERENCES employer_organisation(id) ON DELETE RESTRICT,
    amount          NUMERIC(14, 2) NOT NULL,
    txn_type        VARCHAR(20)    NOT NULL
        CHECK (txn_type IN ('CREDIT', 'DEBIT', 'REFUND', 'ADJUSTMENT')),
    description     TEXT           NOT NULL,
    created_at      TIMESTAMPTZ    NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_wallet_ledger_org
    ON wallet_ledger (organisation_id);

COMMENT ON TABLE wallet_ledger IS 'MOD-08 (BR-11): Immutable append-only credit/debit ledger per employer organisation.';

-- BR-11 Trigger Function: Block all UPDATE and DELETE operations on wallet_ledger
CREATE OR REPLACE FUNCTION prevent_ledger_modification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'wallet_ledger is append-only; updates and deletes are not allowed';
END;
$$;

CREATE TRIGGER trg_wallet_ledger_immutable
    BEFORE UPDATE OR DELETE ON wallet_ledger
    FOR EACH ROW
    EXECUTE FUNCTION prevent_ledger_modification();
