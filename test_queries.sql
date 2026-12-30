-- ============================================================================
-- Talentra — Verification & Business Rules Test Queries
-- Northbridge Workforce Systems
-- Run with: psql -d talentra -f test_queries.sql
-- Note: Do NOT pass ON_ERROR_STOP=1 if you want all statements reported in one
--       run; the final BR-11 UPDATE statement is intentionally expected to FAIL.
-- ============================================================================

\echo '--- BR-04: Jobs open to consultants only (expect 4 rows) ---'
SELECT
    j.id,
    o.company_name,
    j.title,
    j.open_positions,
    j.min_salary,
    j.max_salary,
    j.currency_code,
    j.is_open_to_consultants
FROM job_requirement j
INNER JOIN employer_organisation o
    ON o.id = j.employer_organisation_id
WHERE j.is_open_to_consultants = TRUE
ORDER BY j.id;

\echo '--- BR-03: Recruiter-scoped jobs for employer_organisation_id = 1 (expect 2 rows) ---'
SELECT
    j.id,
    j.employer_organisation_id,
    o.company_name,
    j.title,
    j.open_positions,
    j.is_open_to_consultants
FROM job_requirement j
INNER JOIN employer_organisation o
    ON o.id = j.employer_organisation_id
WHERE j.employer_organisation_id = 1
ORDER BY j.id;

\echo '--- BR-05: Candidates visible to organisation #1 (excluding blockers) ---'
SELECT
    c.id,
    c.full_name,
    c.email
FROM candidate_profile c
WHERE NOT EXISTS (
    SELECT 1
    FROM user_block ub
    WHERE ub.blocker_candidate_id = c.id
      AND ub.blocked_organisation_id = 1
)
ORDER BY c.id;

\echo '--- MOD-11: Analytics summary from dw_fact_application grouped by status_code ---'
SELECT
    f.status_code,
    s.stage_order,
    SUM(f.application_count) AS total_applications
FROM dw_fact_application f
INNER JOIN dw_dim_status s
    ON s.status_code = f.status_code
GROUP BY f.status_code, s.stage_order
ORDER BY s.stage_order;

\echo '--- BR-11: Immutability test (EXPECTED TO FAIL with append-only trigger error) ---'
UPDATE wallet_ledger SET amount = 999 WHERE id = 1;
