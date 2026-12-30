#!/usr/bin/env bash
# Talentra — Job Search & Demand Management Platform
# Northbridge Workforce Systems
# Sets up Python venv, installs packages, resets PostgreSQL DB `talentra`,
# applies all 3 phase schemas, seeds sample data, and prints run commands.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

DB_NAME="${PGDATABASE:-talentra}"
VENV_DIR="${SCRIPT_DIR}/.venv"

echo "=== [1/5] Checking required tools ==="
command -v python3 >/dev/null 2>&1 || { echo "Error: python3 is required." >&2; exit 1; }
command -v psql >/dev/null 2>&1 || { echo "Error: psql (PostgreSQL client) is required." >&2; exit 1; }
command -v dropdb >/dev/null 2>&1 || { echo "Error: dropdb is required." >&2; exit 1; }
command -v createdb >/dev/null 2>&1 || { echo "Error: createdb is required." >&2; exit 1; }

echo "=== [2/5] Setting up Python virtual environment ==="
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"
python -m pip install --upgrade pip
python -m pip install -r "${SCRIPT_DIR}/requirements.txt"

echo "=== [3/5] Creating / resetting PostgreSQL database '${DB_NAME}' ==="
dropdb --if-exists "$DB_NAME"
createdb "$DB_NAME"

echo "=== [4/5] Applying phase schemas (MOD-01 through MOD-11) ==="
psql -v ON_ERROR_STOP=1 -d "$DB_NAME" -f "${SCRIPT_DIR}/phase1_schema.sql"
psql -v ON_ERROR_STOP=1 -d "$DB_NAME" -f "${SCRIPT_DIR}/phase2_schema.sql"
psql -v ON_ERROR_STOP=1 -d "$DB_NAME" -f "${SCRIPT_DIR}/phase3_schema.sql"

echo "=== [5/5] Seeding sample data ==="
python "${SCRIPT_DIR}/seed_talentra.py"

cat <<EOF

====================================================================
Talentra setup complete!
Database '${DB_NAME}' is initialized and seeded.

Start the FastAPI backend (Terminal 1, port 8001):
  source "${VENV_DIR}/bin/activate"
  uvicorn talentra_api:app --reload --port 8001

Start the Streamlit dashboard (Terminal 2, port 8501):
  source "${VENV_DIR}/bin/activate"
  streamlit run talentra_app.py --server.port 8501

Optional: run business rule verification queries (BR-11 UPDATE is expected to fail):
  psql -d "${DB_NAME}" -f "${SCRIPT_DIR}/test_queries.sql"
====================================================================
EOF
