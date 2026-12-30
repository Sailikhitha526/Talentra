-- ============================================================================
-- Rollback for Migration V002 (Step 45 rehearsed rollback)
-- Drops BR-12 trigger/function and Step 25 ingestion tables cleanly without
-- affecting MOD-01..MOD-11 core tables or BR-11 wallet_ledger immutability.
-- ============================================================================

DROP TRIGGER IF EXISTS trg_application_state_transition ON application;
DROP FUNCTION IF EXISTS enforce_application_state_transition();
DROP TABLE IF EXISTS ingestion_quarantine CASCADE;
DROP TABLE IF EXISTS ingestion_run CASCADE;
