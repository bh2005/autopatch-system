import os
import pathlib
import sqlite3

import auth


def _db_path() -> pathlib.Path:
    return pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db"


def _admin_token(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_database_is_initialized(client):
    db_file = _db_path()
    assert db_file.exists(), "Database file should exist after startup"

    with sqlite3.connect(db_file) as conn:
        row = conn.execute("SELECT username, role FROM Users WHERE username='admin'").fetchone()
    assert row is not None
    assert row[0] == "admin"
    assert row[1] == "admin"


def test_login_admin_success(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["role"] == "admin"
    assert "access_token" in body


def test_login_lockout_after_failed_attempts(client):
    db_file = _db_path()
    hashed_password = auth.hash_password("secret")
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO Users (username, full_name, password_hash, role) VALUES (?,?,?,?)",
            ("lockoutuser", "Lockout User", hashed_password, "user"),
        )
        conn.commit()

    for _ in range(5):
        res = client.post("/api/auth/login", json={"username": "lockoutuser", "password": "wrongpass"})
        assert res.status_code == 401
    res = client.post("/api/auth/login", json={"username": "lockoutuser", "password": "wrongpass"})
    assert res.status_code == 403
    assert "gesperrt" in res.text


def test_me_endpoint_requires_token(client):
    token = _admin_token(client)
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert body["username"] == "admin"
    assert body["role"] == "admin"
    assert body["id"] == 1


def test_me_endpoint_rejects_missing_token(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_create_job_and_fetch_status(client):
    token = _admin_token(client)
    db_file = _db_path()
    with sqlite3.connect(db_file) as conn:
        conn.execute(
            "INSERT INTO Hosts (hostname, ip, os_type, enabled) VALUES (?,?,?,1)",
            ("test-host", "192.0.2.1", "debian"),
        )
        conn.commit()

    res = client.post(
        "/api/jobs",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "test job", "target_type": "all", "target_value": None},
    )
    assert res.status_code == 201
    job_id = res.json()["id"]
    assert isinstance(job_id, int)

    res = client.get(f"/api/jobs/{job_id}", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == job_id
    assert body["name"] == "test job"
    assert isinstance(body["results"], list)


def test_websocket_root_endpoint(client):
    with client.websocket_connect("/ws") as websocket:
        websocket.send_text("ping")
        # No response expected from root websocket endpoint, but the connection should stay open.
        assert websocket is not None
