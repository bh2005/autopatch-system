"""CRUD tests for Scheduler endpoint."""


def _token(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_scheduler_crud_lifecycle(client):
    token = _token(client)
    auth = {"Authorization": f"Bearer {token}"}

    # Create
    res = client.post(
        "/api/scheduler",
        headers=auth,
        json={"name": "nightly-all", "cron_expr": "0 2 * * *", "target_type": "all", "enabled": 1},
    )
    assert res.status_code == 201
    body = res.json()
    sj_id = body["id"]
    assert isinstance(sj_id, int)
    assert body["cron_expr"] == "0 2 * * *"
    # next_run should be computed on creation
    assert body.get("next_run") is not None

    # List
    res = client.get("/api/scheduler", headers=auth)
    assert res.status_code == 200
    assert any(j["id"] == sj_id for j in res.json())

    # Update — change cron and disable
    res = client.put(
        f"/api/scheduler/{sj_id}",
        headers=auth,
        json={"cron_expr": "0 3 * * 0", "enabled": 0},
    )
    assert res.status_code == 200

    res = client.get("/api/scheduler", headers=auth)
    updated = next(j for j in res.json() if j["id"] == sj_id)
    assert updated["cron_expr"] == "0 3 * * 0"
    assert updated["enabled"] == 0

    # Delete
    res = client.delete(f"/api/scheduler/{sj_id}", headers=auth)
    assert res.status_code == 204

    res = client.get("/api/scheduler", headers=auth)
    assert all(j["id"] != sj_id for j in res.json())


def test_scheduler_invalid_cron(client):
    token = _token(client)
    res = client.post(
        "/api/scheduler",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "bad-cron", "cron_expr": "NOT_A_CRON", "target_type": "all"},
    )
    assert res.status_code in (400, 422)


def test_scheduler_requires_admin(client):
    import os
    import pathlib
    import sqlite3

    import auth as auth_mod

    db_path = pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO Users (username, password_hash, role) VALUES (?,?,?)",
            ("viewer-sched", auth_mod.hash_password("pw"), "viewer"),
        )
        conn.commit()

    res = client.post("/api/auth/login", json={"username": "viewer-sched", "password": "pw"})
    viewer_token = res.json()["access_token"]

    res = client.get("/api/scheduler", headers={"Authorization": f"Bearer {viewer_token}"})
    assert res.status_code == 403
