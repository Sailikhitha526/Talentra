"""Step 28 · Automated NFR Tests (Latency, Concurrency)."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from talentra_api import app


def test_tc_nfr_01_jobs_and_candidates_latency(api_client) -> None:
    """TC-NFR-01: Core operational reads respond well within 250ms target."""
    for path in ("/jobs", "/candidates"):
        start = time.perf_counter()
        resp = api_client.get(path)
        elapsed_ms = (time.perf_counter() - start) * 1000
        assert resp.status_code == 200
        assert elapsed_ms <= 250, f"{path} took {elapsed_ms:.1f}ms (> 250ms)"


def test_tc_nfr_02_analytics_latency(api_client) -> None:
    """TC-NFR-02: dw_fact_application aggregation responds within 150ms target."""
    start = time.perf_counter()
    resp = api_client.get("/analytics/applications-by-status")
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert resp.status_code == 200
    assert elapsed_ms <= 150, f"analytics took {elapsed_ms:.1f}ms (> 150ms)"


def test_tc_nfr_09_concurrent_reads_zero_errors() -> None:
    """TC-NFR-09: 10 concurrent API read requests succeed without 5xx errors."""
    def fetch_jobs(_: int) -> int:
        with TestClient(app) as client:
            return client.get("/jobs", params={"open_to_consultants": True}).status_code

    with ThreadPoolExecutor(max_workers=10) as pool:
        statuses = list(pool.map(fetch_jobs, range(10)))

    assert all(code == 200 for code in statuses)
