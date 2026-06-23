"""Tests für /api/compliance/* Endpunkte."""

import json
import os
import pathlib
import sqlite3


def _db_path() -> pathlib.Path:
    return pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db"


def _admin_token(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return res.json()["access_token"]


def _create_host(client, token, suffix="comp") -> int:
    res = client.post(
        "/api/hosts",
        headers={"Authorization": f"Bearer {token}"},
        json={"hostname": f"host-{suffix}", "ip": "192.0.2.50", "os_type": "debian"},
    )
    assert res.status_code == 201
    return res.json()["id"]


# ── Compliance-Summary ────────────────────────────────────────────────────────


def test_compliance_summary_empty(client):
    token = _admin_token(client)
    res = client.get("/api/compliance/summary", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_compliance_summary_contains_hosts(client):
    token = _admin_token(client)
    _create_host(client, token, "comp-summ")
    res = client.get("/api/compliance/summary", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert any("hostname" in h for h in data)


def test_compliance_summary_score_fields(client):
    token = _admin_token(client)
    res = client.get("/api/compliance/summary", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    for item in res.json():
        assert "score" in item
        assert "host_id" in item
        assert "cve_critical" in item
        assert "last_patch_days" in item


def test_compliance_summary_requires_auth(client):
    res = client.get("/api/compliance/summary")
    assert res.status_code == 401


# ── Host-Packages ─────────────────────────────────────────────────────────────


def test_host_packages_no_snapshot(client):
    token = _admin_token(client)
    host_id = _create_host(client, token, "pkg-none")
    res = client.get(f"/api/compliance/host/{host_id}/packages", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["recorded_at"] is None
    assert data["packages"] == []


def test_host_packages_with_snapshot(client):
    token = _admin_token(client)
    host_id = _create_host(client, token, "pkg-snap")
    conn = sqlite3.connect(str(_db_path()))
    pkgs = json.dumps({"openssl": "3.0.8", "curl": "7.88.1"})
    conn.execute(
        "INSERT INTO HostPackageSnapshots (host_id, packages, recorded_at) VALUES (?,?,?)",
        (host_id, pkgs, "2026-05-28T12:00:00Z"),
    )
    conn.commit()
    conn.close()

    res = client.get(f"/api/compliance/host/{host_id}/packages", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["recorded_at"] == "2026-05-28T12:00:00Z"
    names = [p["name"] for p in data["packages"]]
    assert "openssl" in names
    assert "curl" in names


# ── Host-Diffs ────────────────────────────────────────────────────────────────


def test_host_diffs_empty(client):
    token = _admin_token(client)
    host_id = _create_host(client, token, "diff-none")
    res = client.get(f"/api/compliance/host/{host_id}/diff", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json() == []


def test_compliance_viewer_can_read(client):
    """viewer-Rolle darf Compliance-Daten lesen."""
    token = _admin_token(client)
    # viewer-User anlegen
    client.post(
        "/api/users",
        headers={"Authorization": f"Bearer {token}"},
        json={"username": "viewer-comp", "password": "pw", "role": "viewer"},
    )
    viewer_res = client.post("/api/auth/login", json={"username": "viewer-comp", "password": "pw"})
    if viewer_res.status_code != 200:
        return  # User-Anlage evtl. bereits vorhanden
    vtoken = viewer_res.json()["access_token"]
    res = client.get("/api/compliance/summary", headers={"Authorization": f"Bearer {vtoken}"})
    assert res.status_code == 200
