-- ============================================================================
-- Talentra — Job Search & Demand Management Platform
-- Northbridge Workforce Systems
-- Phase 1 Schema: Core Recruitment & Demand Modules (MOD-01 to MOD-04)
--   MOD-01: Employer Organisation Registry
--   MOD-02: Job Requirements & Demand Management (BR-03, BR-04)
--   MOD-03: Candidate Profiles
--   MOD-04: Application Pipeline Tracking
-- Idempotent: Safe to re-run (drops dependent objects via CASCADE).
-- ============================================================================

DROP TABLE IF EXISTS application CASCADE;
DROP TABLE IF EXISTS job_requirement CASCADE;
DROP TABLE IF EXISTS candidate_profile CASCADE;
DROP TABLE IF EXISTS employer_organisation CASCADE;

-- MOD-01: Employer Organisation
CREATE TABLE employer_organisation (
    id              SERIAL PRIMARY KEY,
    company_name    VARCHAR(150) NOT NULL UNIQUE,
    industry        VARCHAR(100) NOT NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE employer_organisation IS 'MOD-01: Registered employer organisations on Talentra.';

-- MOD-02: Job Requirement (BR-03 org scoping, BR-04 consultant visibility)
CREATE TABLE job_requirement (
    id                       SERIAL PRIMARY KEY,
    employer_organisation_id INTEGER      NOT NULL
        REFERENCES employer_organisation(id) ON DELETE CASCADE,
    title                    VARCHAR(180) NOT NULL,
    open_positions           INTEGER      NOT NULL DEFAULT 1
        CHECK (open_positions > 0),
    min_salary               NUMERIC(14, 2) NOT NULL
        CHECK (min_salary >= 0),
    max_salary               NUMERIC(14, 2) NOT NULL
        CHECK (max_salary >= min_salary),
    currency_code            CHAR(3)      NOT NULL DEFAULT 'INR',
    is_open_to_consultants   BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at               TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_job_requirement_org
    ON job_requirement (employer_organisation_id);

CREATE INDEX idx_job_requirement_consultants
    ON job_requirement (is_open_to_consultants);

COMMENT ON TABLE job_requirement IS 'MOD-02: Open job requisitions scoped to employer organisations (BR-03) and consultant visibility flag (BR-04).';

-- MOD-03: Candidate Profile
CREATE TABLE candidate_profile (
    id          SERIAL PRIMARY KEY,
    full_name   VARCHAR(150) NOT NULL,
    email       VARCHAR(255) NOT NULL UNIQUE,
    summary     TEXT         NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE candidate_profile IS 'MOD-03: Candidate profiles searchable by recruiters subject to BR-05 block rules.';

-- MOD-04: Application Pipeline
CREATE TABLE application (
    id            SERIAL PRIMARY KEY,
    job_id        INTEGER     NOT NULL
        REFERENCES job_requirement(id) ON DELETE CASCADE,
    candidate_id  INTEGER     NOT NULL
        REFERENCES candidate_profile(id) ON DELETE CASCADE,
    status_code   VARCHAR(20) NOT NULL
        CHECK (status_code IN (
            'APPLIED',
            'SHORTLISTED',
            'INTERVIEWED',
            'OFFERED',
            'JOINED',
            'REJECTED'
        )),
    applied_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_application_job_candidate UNIQUE (job_id, candidate_id)
);

CREATE INDEX idx_application_job_id ON application (job_id);
CREATE INDEX idx_application_candidate_id ON application (candidate_id);
CREATE INDEX idx_application_status_code ON application (status_code);

COMMENT ON TABLE application IS 'MOD-04: Tracks candidate applications across the six hiring lifecycle stages.';
