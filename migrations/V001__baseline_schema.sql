-- ============================================================================
-- Migration V001: Talentra Baseline Schema (MOD-01 through MOD-11)
-- Executes phase1_schema.sql, phase2_schema.sql, and phase3_schema.sql in order.
-- Run with: psql -v ON_ERROR_STOP=1 -d talentra -f migrations/V001__baseline_schema.sql
-- ============================================================================

\ir ../phase1_schema.sql
\ir ../phase2_schema.sql
\ir ../phase3_schema.sql
