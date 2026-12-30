"""FastAPI backend for Talentra — Job Search & Demand Management Platform.

Northbridge Workforce Systems
Run with: uvicorn talentra_api:app --reload --port 8001
"""

from __future__ import annotations

import os
from typing import Annotated, Any

import psycopg2
import psycopg2.errors
from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from psycopg2.extras import RealDictCursor
from pydantic import BaseModel, Field

app = FastAPI(
    title="Talentra API",
    description=(
        "Job Search & Demand Management Platform API for Northbridge Workforce Systems. "
        "Enforces BR-03 (org scoping), BR-04 (consultant visibility), "
        "BR-05 (candidate block filtering), and exposes MOD-11 analytics."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BlockPayload(BaseModel):
    blocker_candidate_id: int = Field(..., gt=0, description="Candidate profile ID placing the block.")
    blocked_organisation_id: int = Field(..., gt=0, description="Employer organisation ID being blocked.")


def get_db_connection() -> psycopg2.extensions.connection:
    """Open a PostgreSQL connection to `talentra` using libpq defaults / env vars."""
    conn_kwargs: dict[str, Any] = {
        "dbname": os.getenv("PGDATABASE", "talentra"),
        "cursor_factory": RealDictCursor,
    }
    for env_key, kwarg in (
        ("PGUSER", "user"),
        ("PGHOST", "host"),
        ("PGPORT", "port"),
    ):
        value = os.getenv(env_key)
        if value:
            conn_kwargs[kwarg] = value
    try:
        return psycopg2.connect(**conn_kwargs)
    except psycopg2.Error as exc:
        raise HTTPException(status_code=503, detail=f"Database connection failed: {exc}") from exc


@app.get("/", tags=["Health"])
def root() -> dict[str, str]:
    """Service health endpoint."""
    return {"project": "Talentra", "status": "running"}


@app.get("/organisations", tags=["MOD-01 Organisations"])
def list_organisations() -> list[dict[str, Any]]:
    """List all employer organisations (used for recruiter scoping dropdowns)."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, company_name, industry, created_at
                FROM employer_organisation
                ORDER BY id;
                """
            )
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


@app.get("/jobs", tags=["MOD-02 Jobs (BR-03, BR-04)"])
def list_jobs(
    org_id: int | None = Query(
        default=None,
        gt=0,
        description="Filter jobs by employer_organisation_id (BR-03).",
    ),
    open_to_consultants: bool | None = Query(
        default=None,
        description="Filter by is_open_to_consultants flag (BR-04).",
    ),
) -> list[dict[str, Any]]:
    """Fetch job requirements with optional BR-03 org and BR-04 consultant filters."""
    clauses: list[str] = []
    params: list[Any] = []

    if org_id is not None:
        clauses.append("j.employer_organisation_id = %s")
        params.append(org_id)

    if open_to_consultants is not None:
        clauses.append("j.is_open_to_consultants = %s")
        params.append(open_to_consultants)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    sql = f"""
        SELECT
            j.id,
            j.employer_organisation_id,
            o.company_name,
            o.industry,
            j.title,
            j.open_positions,
            j.min_salary,
            j.max_salary,
            j.currency_code,
            j.is_open_to_consultants,
            j.created_at
        FROM job_requirement j
        INNER JOIN employer_organisation o
            ON o.id = j.employer_organisation_id
        {where_sql}
        ORDER BY j.id;
    """

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = []
            for row in cur.fetchall():
                item = dict(row)
                item["min_salary"] = float(item["min_salary"])
                item["max_salary"] = float(item["max_salary"])
                rows.append(item)
            return rows
    finally:
        conn.close()


@app.get("/candidates", tags=["MOD-03 Candidates (BR-05)"])
def list_candidates(
    viewer_org_id: int | None = Query(
        default=None,
        gt=0,
        description="Exclude candidates who blocked this organisation ID (BR-05).",
    ),
) -> list[dict[str, Any]]:
    """Fetch candidate profiles, applying BR-05 NOT EXISTS block check when viewer_org_id is provided."""
    params: list[Any] = []
    where_sql = ""
    if viewer_org_id is not None:
        where_sql = """
            WHERE NOT EXISTS (
                SELECT 1
                FROM user_block ub
                WHERE ub.blocker_candidate_id = c.id
                  AND ub.blocked_organisation_id = %s
            )
        """
        params.append(viewer_org_id)

    sql = f"""
        SELECT c.id, c.full_name, c.email, c.summary, c.created_at
        FROM candidate_profile c
        {where_sql}
        ORDER BY c.id;
    """

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


@app.get("/analytics/applications-by-status", tags=["MOD-11 Analytics"])
def applications_by_status(
    org_id: int | None = Query(
        default=None,
        gt=0,
        description="Optional employer_organisation_id filter on dw_fact_application.",
    ),
) -> list[dict[str, Any]]:
    """Return aggregated application counts by status_code from dw_fact_application (MOD-11)."""
    params: list[Any] = []
    if org_id is not None:
        params.append(org_id)

    sql = f"""
        SELECT
            s.status_code,
            s.stage_label,
            s.stage_order,
            COALESCE(SUM(f.application_count), 0)::INTEGER AS application_count
        FROM dw_dim_status s
        LEFT JOIN dw_fact_application f
            ON f.status_code = s.status_code
            {"AND f.employer_organisation_id = %s" if org_id is not None else ""}
        GROUP BY s.status_code, s.stage_label, s.stage_order
        ORDER BY s.stage_order;
    """

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


@app.get("/blocks", tags=["MOD-05 Privacy Blocks (BR-05)"])
def list_blocks(
    org_id: int | None = Query(
        default=None,
        gt=0,
        description="Optional blocked_organisation_id filter.",
    ),
) -> list[dict[str, Any]]:
    """List active candidate-to-organisation blocks."""
    params: list[Any] = []
    where_sql = ""
    if org_id is not None:
        where_sql = "WHERE ub.blocked_organisation_id = %s"
        params.append(org_id)

    sql = f"""
        SELECT
            ub.id,
            ub.blocker_candidate_id,
            c.full_name AS candidate_name,
            ub.blocked_organisation_id,
            o.company_name AS organisation_name,
            ub.created_at
        FROM user_block ub
        INNER JOIN candidate_profile c
            ON c.id = ub.blocker_candidate_id
        INNER JOIN employer_organisation o
            ON o.id = ub.blocked_organisation_id
        {where_sql}
        ORDER BY ub.id;
    """

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


@app.post("/blocks", status_code=201, tags=["MOD-05 Privacy Blocks (BR-05)"])
def create_block(payload: BlockPayload) -> dict[str, Any]:
    """Create a BR-05 user_block preventing an organisation from viewing a candidate."""
    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO user_block (blocker_candidate_id, blocked_organisation_id)
                VALUES (%s, %s)
                RETURNING id, blocker_candidate_id, blocked_organisation_id, created_at;
                """,
                (payload.blocker_candidate_id, payload.blocked_organisation_id),
            )
            return dict(cur.fetchone())
    except psycopg2.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=409,
            detail="This candidate has already blocked the specified organisation.",
        ) from exc
    except psycopg2.errors.ForeignKeyViolation as exc:
        raise HTTPException(
            status_code=404,
            detail="Candidate ID or Organisation ID does not exist.",
        ) from exc
    finally:
        conn.close()


@app.delete("/blocks", tags=["MOD-05 Privacy Blocks (BR-05)"])
def delete_block(
    payload: Annotated[BlockPayload | None, Body()] = None,
    blocker_candidate_id: int | None = Query(default=None, gt=0),
    blocked_organisation_id: int | None = Query(default=None, gt=0),
) -> dict[str, Any]:
    """Remove a BR-05 user_block. Accepts either a JSON body or query parameters."""
    candidate_id = payload.blocker_candidate_id if payload else blocker_candidate_id
    org_id = payload.blocked_organisation_id if payload else blocked_organisation_id

    if candidate_id is None or org_id is None:
        raise HTTPException(
            status_code=400,
            detail="Provide blocker_candidate_id and blocked_organisation_id via JSON body or query params.",
        )

    conn = get_db_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                    DELETE FROM user_block
                    WHERE blocker_candidate_id = %s
                      AND blocked_organisation_id = %s
                    RETURNING id, blocker_candidate_id, blocked_organisation_id;
                    """,
                (candidate_id, org_id),
            )
            deleted = cur.fetchone()
            if not deleted:
                raise HTTPException(
                    status_code=404,
                    detail="No matching block record found.",
                )
            return {"deleted": True, **dict(deleted)}
    finally:
        conn.close()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("talentra_api:app", host="127.0.0.1", port=8001, reload=True)
