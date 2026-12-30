-- ============================================================================
-- Talentra — Job Search & Demand Management Platform
-- Northbridge Workforce Systems
-- Phase 3 Schema: Notifications, Compliance Audit & Analytics Mart (MOD-09 to MOD-11)
--   MOD-09: Workflow Notifications
--   MOD-10: Compliance & Audit Events
--   MOD-11: Analytics Data Warehouse Star Schema Mart (dw_fact_application)
-- Idempotent: Safe to re-run.
-- ============================================================================

DROP TABLE IF EXISTS dw_fact_application CASCADE;
DROP TABLE IF EXISTS dw_dim_status CASCADE;
DROP TABLE IF EXISTS dw_dim_organisation CASCADE;
DROP TABLE IF EXISTS audit_event CASCADE;
DROP TABLE IF EXISTS notification_log CASCADE;
DROP FUNCTION IF EXISTS refresh_dw_fact_application() CASCADE;

-- MOD-09: Notification Log
CREATE TABLE notification_log (
    id              SERIAL PRIMARY KEY,
    recipient_email VARCHAR(255) NOT NULL,
    channel         VARCHAR(20)  NOT NULL DEFAULT 'EMAIL'
        CHECK (channel IN ('EMAIL', 'IN_APP', 'SMS')),
    subject         VARCHAR(200) NOT NULL,
    sent_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE notification_log IS 'MOD-09: Outbound workflow notifications sent to recruiters and candidates.';

-- MOD-10: Audit Event Log
CREATE TABLE audit_event (
    id          SERIAL PRIMARY KEY,
    module_code VARCHAR(10)  NOT NULL,
    entity_name VARCHAR(80)  NOT NULL,
    entity_id   INTEGER,
    action_type VARCHAR(40)  NOT NULL,
    details     TEXT         NOT NULL,
    recorded_at TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_event_module ON audit_event (module_code);

COMMENT ON TABLE audit_event IS 'MOD-10: Compliance and operational audit trail across platform modules.';

-- MOD-11: Star Schema Dimension — Organisation
CREATE TABLE dw_dim_organisation (
    employer_organisation_id INTEGER PRIMARY KEY,
    company_name             VARCHAR(150) NOT NULL,
    industry                 VARCHAR(100) NOT NULL,
    loaded_at                TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- MOD-11: Star Schema Dimension — Application Status
CREATE TABLE dw_dim_status (
    status_code   VARCHAR(20) PRIMARY KEY
        CHECK (status_code IN (
            'APPLIED',
            'SHORTLISTED',
            'INTERVIEWED',
            'OFFERED',
            'JOINED',
            'REJECTED'
        )),
    stage_order   SMALLINT    NOT NULL UNIQUE,
    stage_label   VARCHAR(60) NOT NULL
);

-- MOD-11: Analytics Star Schema Fact Table — Applications Aggregated by Status & Org
CREATE TABLE dw_fact_application (
    id                       SERIAL PRIMARY KEY,
    employer_organisation_id INTEGER     NOT NULL
        REFERENCES dw_dim_organisation(employer_organisation_id) ON DELETE CASCADE,
    status_code              VARCHAR(20) NOT NULL
        REFERENCES dw_dim_status(status_code) ON DELETE RESTRICT,
    application_count        INTEGER     NOT NULL CHECK (application_count >= 0),
    refreshed_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_dw_fact_org_status UNIQUE (employer_organisation_id, status_code)
);

CREATE INDEX idx_dw_fact_status ON dw_fact_application (status_code);
CREATE INDEX idx_dw_fact_org ON dw_fact_application (employer_organisation_id);

COMMENT ON TABLE dw_fact_application IS 'MOD-11: Star schema analytics mart aggregating application counts by status_code and employer_organisation_id.';

-- MOD-11: Reusable ETL Refresh Function
CREATE OR REPLACE FUNCTION refresh_dw_fact_application()
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO dw_dim_status (status_code, stage_order, stage_label)
    VALUES
        ('APPLIED',     1, 'Applied'),
        ('SHORTLISTED', 2, 'Shortlisted'),
        ('INTERVIEWED', 3, 'Interviewed'),
        ('OFFERED',     4, 'Offered'),
        ('JOINED',      5, 'Joined'),
        ('REJECTED',    6, 'Rejected')
    ON CONFLICT (status_code) DO UPDATE
        SET stage_order = EXCLUDED.stage_order,
            stage_label = EXCLUDED.stage_label;

    INSERT INTO dw_dim_organisation (employer_organisation_id, company_name, industry, loaded_at)
    SELECT id, company_name, industry, NOW()
    FROM employer_organisation
    ON CONFLICT (employer_organisation_id) DO UPDATE
        SET company_name = EXCLUDED.company_name,
            industry     = EXCLUDED.industry,
            loaded_at    = NOW();

    DELETE FROM dw_fact_application;

    INSERT INTO dw_fact_application (
        employer_organisation_id,
        status_code,
        application_count,
        refreshed_at
    )
    SELECT
        jr.employer_organisation_id,
        a.status_code,
        COUNT(*)::INTEGER AS application_count,
        NOW()
    FROM application a
    INNER JOIN job_requirement jr
        ON jr.id = a.job_id
    GROUP BY jr.employer_organisation_id, a.status_code
    ORDER BY jr.employer_organisation_id, a.status_code;
END;
$$;
