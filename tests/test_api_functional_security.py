"""Steps 40, 41 · Functional, Contract, End-to-End & OWASP Security API Tests."""

from __future__ import annotations


def test_tc_api_01_health_and_organisations(api_client) -> None:
    """TC-API-01: Root health contract and organisation listing."""
    health = api_client.get("/")
    assert health.status_code == 200
    assert health.json() == {"project": "Talentra", "status": "running"}

    orgs = api_client.get("/organisations")
    assert orgs.status_code == 200
    data = orgs.json()
    assert len(data) == 5
    assert data[0]["company_name"] == "Chadha Traders Pvt. Ltd."


def test_tc_br03_br04_jobs_endpoint(api_client) -> None:
    """TC-BR03-02 / TC-BR04-02: /jobs enforces org scoping and consultant flag filters."""
    all_jobs = api_client.get("/jobs").json()
    assert len(all_jobs) == 10

    org1_jobs = api_client.get("/jobs", params={"org_id": 1}).json()
    assert len(org1_jobs) == 2
    assert all(j["employer_organisation_id"] == 1 for j in org1_jobs)

    consultant_jobs = api_client.get("/jobs", params={"open_to_consultants": True}).json()
    assert len(consultant_jobs) == 4
    assert all(j["is_open_to_consultants"] is True for j in consultant_jobs)

    both = api_client.get("/jobs", params={"org_id": 1, "open_to_consultants": True}).json()
    assert len(both) == 1


def test_tc_api_02_candidates_and_analytics_contract(api_client) -> None:
    """TC-API-02 / TC-API-03: Candidate baseline and MOD-11 analytics contract."""
    cands = api_client.get("/candidates").json()
    assert len(cands) == 20

    analytics = api_client.get("/analytics/applications-by-status").json()
    assert len(analytics) == 6
    assert sum(row["application_count"] for row in analytics) == 30

    # Org filter preserves all 6 stages even when count is 0
    org1_analytics = api_client.get("/analytics/applications-by-status", params={"org_id": 1}).json()
    assert len(org1_analytics) == 6


def test_tc_br05_live_block_lifecycle_e2e(api_client) -> None:
    """TC-BR05-02..04: POST /blocks -> duplicate 409 -> excluded -> DELETE /blocks -> restored -> 404."""
    payload = {"blocker_candidate_id": 1, "blocked_organisation_id": 1}

    before = api_client.get("/candidates", params={"viewer_org_id": 1}).json()
    assert len(before) == 17
    assert any(c["id"] == 1 for c in before)

    created = api_client.post("/blocks", json=payload)
    assert created.status_code == 201

    try:
        dup = api_client.post("/blocks", json=payload)
        assert dup.status_code == 409

        during = api_client.get("/candidates", params={"viewer_org_id": 1}).json()
        assert len(during) == 16
        assert all(c["id"] != 1 for c in during)
    finally:
        deleted = api_client.request("DELETE", "/blocks", json=payload)
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True

    after = api_client.get("/candidates", params={"viewer_org_id": 1}).json()
    assert len(after) == 17
    assert any(c["id"] == 1 for c in after)

    missing = api_client.request("DELETE", "/blocks", json=payload)
    assert missing.status_code == 404


def test_tc_sec_01_validation_and_owasp_sqli_resistance(api_client) -> None:
    """TC-SEC-01: Invalid types, boundary IDs, and SQL injection attempts rejected cleanly."""
    assert api_client.get("/jobs", params={"org_id": "1 OR 1=1"}).status_code == 422
    assert api_client.get("/jobs", params={"org_id": 0}).status_code == 422
    assert api_client.get("/candidates", params={"viewer_org_id": -5}).status_code == 422
    assert api_client.post("/blocks", json={"blocker_candidate_id": 99999, "blocked_organisation_id": 1}).status_code == 404
    assert api_client.request("DELETE", "/blocks").status_code == 400
    assert api_client.get("/jobs", params={"org_id": 9999}).json() == []
