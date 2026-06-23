"""CRUD tests for Playbooks endpoint."""


def _token(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return res.json()["access_token"]


_YAML = "---\n- name: test\n  hosts: all\n  tasks: []\n"


def test_playbook_crud_lifecycle(client):
    token = _token(client)
    auth = {"Authorization": f"Bearer {token}"}

    # Create
    res = client.post(
        "/api/playbooks",
        headers=auth,
        json={"name": "test-playbook", "content": _YAML, "description": "unit test", "tags": "test"},
    )
    assert res.status_code == 201
    pb_id = res.json()["id"]
    assert isinstance(pb_id, int)

    # List
    res = client.get("/api/playbooks", headers=auth)
    assert res.status_code == 200
    assert any(p["id"] == pb_id for p in res.json())

    # Get
    res = client.get(f"/api/playbooks/{pb_id}", headers=auth)
    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "test-playbook"
    assert body["description"] == "unit test"

    # Update
    res = client.put(
        f"/api/playbooks/{pb_id}",
        headers=auth,
        json={"description": "updated"},
    )
    assert res.status_code == 200

    res = client.get(f"/api/playbooks/{pb_id}", headers=auth)
    assert res.json()["description"] == "updated"

    # Delete
    res = client.delete(f"/api/playbooks/{pb_id}", headers=auth)
    assert res.status_code == 204

    res = client.get(f"/api/playbooks/{pb_id}", headers=auth)
    assert res.status_code == 404


def test_playbook_requires_admin(client):
    import os
    import pathlib
    import sqlite3

    import auth as auth_mod

    db_path = pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO Users (username, password_hash, role) VALUES (?,?,?)",
            ("viewer-pb", auth_mod.hash_password("pw"), "viewer"),
        )
        conn.commit()

    res = client.post("/api/auth/login", json={"username": "viewer-pb", "password": "pw"})
    assert res.status_code == 200
    viewer_token = res.json()["access_token"]

    res = client.get("/api/playbooks", headers={"Authorization": f"Bearer {viewer_token}"})
    assert res.status_code == 403


def test_playbook_lint_not_found(client):
    token = _token(client)
    res = client.post("/api/playbooks/999999/lint", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 404


def test_playbook_lint_valid_yaml(client):
    token = _token(client)
    auth = {"Authorization": f"Bearer {token}"}
    create_res = client.post("/api/playbooks", headers=auth, json={"name": "lint-valid", "content": _YAML})
    pb_id = create_res.json()["id"]

    res = client.post(f"/api/playbooks/{pb_id}/lint", headers=auth)
    assert res.status_code == 200
    data = res.json()
    # ansible-lint kann nicht installiert sein → rc=-1 ist auch ok
    assert "ok" in data
    assert "rc" in data
    assert "output" in data


def test_playbook_name_unique(client):
    token = _token(client)
    auth = {"Authorization": f"Bearer {token}"}

    client.post("/api/playbooks", headers=auth, json={"name": "unique-pb", "content": _YAML})
    res = client.post("/api/playbooks", headers=auth, json={"name": "unique-pb", "content": _YAML})
    assert res.status_code in (409, 422, 400)
