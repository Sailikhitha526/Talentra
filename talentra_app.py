"""Streamlit dashboard for Talentra — Job Search & Demand Management Platform.

Northbridge Workforce Systems
Consumes live data from the FastAPI backend at http://127.0.0.1:8001.
Run with: streamlit run talentra_app.py --server.port 8501
"""

from __future__ import annotations

import os
from typing import Any

import pandas as pd
import requests
import streamlit as st

API_BASE_URL = os.getenv("TALENTRA_API_URL", "http://127.0.0.1:8001").rstrip("/")
REQUEST_TIMEOUT_SECONDS = 8


def api_get(path: str, params: dict[str, Any] | None = None) -> tuple[Any | None, str | None]:
    """Perform a GET request against the Talentra FastAPI backend with clean errors."""
    url = f"{API_BASE_URL}{path}"
    try:
        response = requests.get(url, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json(), None
    except requests.exceptions.ConnectionError:
        return None, (
            f"Unable to reach the Talentra API at `{API_BASE_URL}`. "
            "Start it with: `uvicorn talentra_api:app --reload --port 8001`"
        )
    except requests.exceptions.Timeout:
        return None, f"Timed out while waiting for `{url}`."
    except requests.exceptions.HTTPError as exc:
        detail = exc.response.text if exc.response is not None else str(exc)
        return None, f"API returned HTTP {exc.response.status_code if exc.response else 'error'}: {detail}"
    except requests.exceptions.RequestException as exc:
        return None, f"Request failed: {exc}"


def api_mutate(method: str, path: str, payload: dict[str, Any]) -> tuple[bool, str]:
    """Perform POST or DELETE against the Talentra API for live BR-05 block testing."""
    url = f"{API_BASE_URL}{path}"
    try:
        response = requests.request(method, url, json=payload, timeout=REQUEST_TIMEOUT_SECONDS)
        if response.ok:
            return True, "Updated successfully."
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text
        return False, f"HTTP {response.status_code}: {detail}"
    except requests.exceptions.RequestException as exc:
        return False, f"Request failed: {exc}"


def main() -> None:
    st.set_page_config(
        page_title="Talentra — Demand & Talent Platform",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.title("Talentra — Job Search & Demand Management Platform")
    st.caption("Northbridge Workforce Systems  |  Live API-backed operational & analytics dashboard")

    # Sidebar status & refresh
    with st.sidebar:
        st.header("Connection")
        st.code(API_BASE_URL, language="text")
        if st.button("Refresh Live Data", use_container_width=True):
            st.rerun()
        st.markdown("---")
        st.markdown(
            "**Verified Business Rules**\n"
            "- **BR-03**: Organisation-scoped jobs\n"
            "- **BR-04**: Consultant-open job filter\n"
            "- **BR-05**: Candidate block filtering\n"
            "- **BR-11**: Append-only wallet ledger\n"
            "- **MOD-11**: Star schema analytics mart"
        )

    # Health check before loading sections
    health, health_err = api_get("/")
    if health_err or not health:
        st.error(health_err or "Talentra API health check failed.")
        st.info(
            "Make sure PostgreSQL is running and seeded, then launch the backend in a terminal:\n\n"
            "```bash\n"
            "uvicorn talentra_api:app --reload --port 8001\n"
            "```"
        )
        st.stop()

    st.sidebar.success(f"API Status: {health.get('status', 'running')}")

    # Load baseline datasets for KPIs
    all_jobs, jobs_err = api_get("/jobs")
    consultant_jobs, cjobs_err = api_get("/jobs", params={"open_to_consultants": True})
    all_candidates, cand_err = api_get("/candidates")
    analytics, analytics_err = api_get("/analytics/applications-by-status")
    organisations, orgs_err = api_get("/organisations")

    for err in (jobs_err, cjobs_err, cand_err, analytics_err, orgs_err):
        if err:
            st.error(err)
            st.stop()

    all_jobs = all_jobs or []
    consultant_jobs = consultant_jobs or []
    all_candidates = all_candidates or []
    analytics = analytics or []
    organisations = organisations or []

    total_applications = sum(int(row.get("application_count", 0)) for row in analytics)

    # 1. Top KPI Row
    kpi_cols = st.columns(4)
    kpi_cols[0].metric("Total Jobs", len(all_jobs))
    kpi_cols[1].metric("Consultant-Open Jobs (BR-04)", len(consultant_jobs))
    kpi_cols[2].metric("Active Candidates", len(all_candidates))
    kpi_cols[3].metric("Total Applications (MOD-11)", total_applications)

    st.divider()

    # 2. Applications by Status (MOD-11 dw_fact_application)
    st.subheader("Applications by Status (MOD-11 — `dw_fact_application`)")
    if analytics:
        analytics_df = pd.DataFrame(analytics)
        display_df = analytics_df[["stage_order", "status_code", "stage_label", "application_count"]].copy()
        display_df = display_df.sort_values("stage_order").reset_index(drop=True)

        chart_col, table_col = st.columns([3, 2])
        with chart_col:
            chart_series = display_df.set_index("status_code")["application_count"]
            st.bar_chart(chart_series, use_container_width=True)
        with table_col:
            st.dataframe(
                display_df.rename(
                    columns={
                        "stage_order": "Stage #",
                        "status_code": "Status Code",
                        "stage_label": "Stage",
                        "application_count": "Applications",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
    else:
        st.info("No analytics rows found in `dw_fact_application`.")

    st.divider()

    # 3. Interactive Job Requirements Section (BR-03 & BR-04)
    st.subheader("Job Requirements (BR-03 Organisation Scope & BR-04 Consultant Filter)")
    org_options: dict[str, int | None] = {"All Organisations": None}
    for org in organisations:
        label = f"#{org['id']} — {org['company_name']}"
        org_options[label] = int(org["id"])

    filter_col1, filter_col2 = st.columns([2, 1])
    with filter_col1:
        selected_org_label = st.selectbox(
            "Organisation (BR-03)",
            options=list(org_options.keys()),
            index=0,
        )
    with filter_col2:
        st.write("")
        st.write("")
        only_consultants = st.checkbox("Consultant-Open Jobs Only (BR-04)", value=False)

    job_params: dict[str, Any] = {}
    selected_org_id = org_options[selected_org_label]
    if selected_org_id is not None:
        job_params["org_id"] = selected_org_id
    if only_consultants:
        job_params["open_to_consultants"] = True

    filtered_jobs, fjobs_err = api_get("/jobs", params=job_params)
    if fjobs_err:
        st.error(fjobs_err)
    elif filtered_jobs:
        jobs_df = pd.DataFrame(filtered_jobs)
        jobs_df = jobs_df[
            [
                "id",
                "company_name",
                "title",
                "open_positions",
                "min_salary",
                "max_salary",
                "currency_code",
                "is_open_to_consultants",
            ]
        ].rename(
            columns={
                "id": "Job ID",
                "company_name": "Organisation",
                "title": "Title",
                "open_positions": "Openings",
                "min_salary": "Min Salary",
                "max_salary": "Max Salary",
                "currency_code": "Currency",
                "is_open_to_consultants": "Open to Consultants",
            }
        )
        st.caption(f"Showing {len(jobs_df)} matching job requirement(s).")
        st.dataframe(jobs_df, use_container_width=True, hide_index=True)
    else:
        st.info("No job requirements match the selected BR-03 / BR-04 filters.")

    st.divider()

    # 4. Candidates Section with Live BR-05 Block-Checked View
    st.subheader("Candidates (BR-05 Block-Checked Visibility View)")
    cand_ctrl_col, cand_info_col = st.columns([1, 2])
    with cand_ctrl_col:
        viewer_org_id = st.number_input(
            "Viewer Organisation ID (0 = Unrestricted Admin)",
            min_value=0,
            max_value=max([int(o["id"]) for o in organisations], default=100),
            value=1,
            step=1,
        )

    cand_params = {"viewer_org_id": int(viewer_org_id)} if viewer_org_id > 0 else None
    visible_candidates, vcand_err = api_get("/candidates", params=cand_params)

    if vcand_err:
        st.error(vcand_err)
    else:
        visible_candidates = visible_candidates or []
        hidden_count = max(0, len(all_candidates) - len(visible_candidates))
        with cand_info_col:
            st.write("")
            if viewer_org_id > 0:
                org_match = next((o["company_name"] for o in organisations if int(o["id"]) == int(viewer_org_id)), None)
                org_label = f"#{int(viewer_org_id)} ({org_match})" if org_match else f"#{int(viewer_org_id)}"
                st.info(
                    f"Viewing as Organisation **{org_label}**: **{len(visible_candidates)}** visible, "
                    f"**{hidden_count}** hidden by `user_block` (BR-05)."
                )
            else:
                st.info(f"Unrestricted view: showing all **{len(visible_candidates)}** candidate profiles.")

        if visible_candidates:
            cand_df = pd.DataFrame(visible_candidates)[["id", "full_name", "email", "summary"]].rename(
                columns={
                    "id": "Candidate ID",
                    "full_name": "Full Name",
                    "email": "Email",
                    "summary": "Profile Summary",
                }
            )
            st.dataframe(cand_df, use_container_width=True, hide_index=True)
        else:
            st.warning("No candidates are visible for this organisation.")

    # Interactive BR-05 Block Tester
    with st.expander("Test BR-05 Live Block Controls (`POST /blocks` & `DELETE /blocks`)"):
        active_blocks, blocks_err = api_get("/blocks")
        if not blocks_err and active_blocks:
            st.dataframe(
                pd.DataFrame(active_blocks)[
                    ["blocker_candidate_id", "candidate_name", "blocked_organisation_id", "organisation_name"]
                ].rename(
                    columns={
                        "blocker_candidate_id": "Candidate ID",
                        "candidate_name": "Candidate",
                        "blocked_organisation_id": "Blocked Org ID",
                        "organisation_name": "Blocked Organisation",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )
        b_col1, b_col2, b_col3, b_col4 = st.columns([1, 1, 1, 1])
        with b_col1:
            block_cand_id = st.number_input("Candidate ID", min_value=1, value=1, step=1, key="blk_cand")
        with b_col2:
            block_org_id = st.number_input("Organisation ID", min_value=1, value=1, step=1, key="blk_org")
        with b_col3:
            st.write("")
            if st.button("Add Block", use_container_width=True):
                ok, msg = api_mutate(
                    "POST",
                    "/blocks",
                    {
                        "blocker_candidate_id": int(block_cand_id),
                        "blocked_organisation_id": int(block_org_id),
                    },
                )
                if ok:
                    st.success(f"Block added (Candidate #{int(block_cand_id)} -> Org #{int(block_org_id)}).")
                    st.rerun()
                else:
                    st.error(msg)
        with b_col4:
            st.write("")
            if st.button("Remove Block", use_container_width=True):
                ok, msg = api_mutate(
                    "DELETE",
                    "/blocks",
                    {
                        "blocker_candidate_id": int(block_cand_id),
                        "blocked_organisation_id": int(block_org_id),
                    },
                )
                if ok:
                    st.success(f"Block removed (Candidate #{int(block_cand_id)} -> Org #{int(block_org_id)}).")
                    st.rerun()
                else:
                    st.error(msg)


if __name__ == "__main__":
    main()
