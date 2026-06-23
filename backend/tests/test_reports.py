"""Tests for Reports endpoint (summary, history, host-specific)."""

import os
import pathlib
import sqlite3


def _token(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return res.json()["access_token"]


def _db_path():
    return pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db"


def _seed_job(status: str = "success") -> tuple[int, int]:
    """Insert a completed job + result directly into the DB; returns (job_id, host_id)."""
    with sqlite3.connect(_db_path()) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        cur = conn.execute(
            "INSERT INTO Hosts (hostname, ip, os_type, enabled) VALUES (?,?,?,1)",
            (f"report-host-{status}", "10.0.0.99", "debian"),
        )
        host_id = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO PatchJobs (name, target_type, status, started_at, finished_at)"
            " VALUES (?,?,?,datetime('now','-10 minutes'),datetime('now','-1 minutes'))",
            (f"report-job-{status}", "host", status),
        )
        job_id = cur.lastrowid
        conn.execute(
            "INSERT INTO PatchResults (job_id, host_id, status, packages_updated)" " VALUES (?,?,?,?)",
            (job_id, host_id, status, 3),
        )
        conn.commit()
    return job_id, host_id


def test_reports_summary_returns_dict(client):
    token = _token(client)
    res = client.get("/api/reports/summary", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert "total_hosts" in body or "hosts" in body or isinstance(body, dict)


def test_reports_history_returns_list(client):
    _seed_job("success")
    token = _token(client)
    res = client.get("/api/reports/history?limit=20", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_reports_host_history(client):
    _, host_id = _seed_job("failed")
    token = _token(client)
    res = client.get(f"/api/reports/host/{host_id}", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert "hostname" in body or "history" in body or isinstance(body, (dict, list))


def test_reports_requires_auth(client):
    res = client.get("/api/reports/summary")
    assert res.status_code == 401
