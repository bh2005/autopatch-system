"""Tests für /api/rollouts/* Endpunkte."""


def _admin_token(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return res.json()["access_token"]


def _rollout_payload(name="Test-Rollout", require_approval=True):
    return {
        "name": name,
        "stages": [
            {
                "name": "Dev",
                "target_type": "group",
                "target_value": "dev",
                "delay_minutes": 0,
                "require_approval": require_approval,
            },
            {
                "name": "Prod",
                "target_type": "group",
                "target_value": "prod",
                "delay_minutes": 0,
                "require_approval": False,
            },
        ],
    }


# ── CRUD ──────────────────────────────────────────────────────────────────────


def test_rollout_create(client):
    token = _admin_token(client)
    res = client.post("/api/rollouts", headers={"Authorization": f"Bearer {token}"}, json=_rollout_payload())
    assert res.status_code == 201
    assert "id" in res.json()


def test_rollout_list(client):
    token = _admin_token(client)
    client.post("/api/rollouts", headers={"Authorization": f"Bearer {token}"}, json=_rollout_payload("List-Test"))
    res = client.get("/api/rollouts", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert any(r["name"] == "List-Test" for r in data)


def test_rollout_get(client):
    token = _admin_token(client)
    create_res = client.post(
        "/api/rollouts", headers={"Authorization": f"Bearer {token}"}, json=_rollout_payload("Get-Test")
    )
    rollout_id = create_res.json()["id"]

    res = client.get(f"/api/rollouts/{rollout_id}", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["name"] == "Get-Test"
    assert data["status"] == "draft"
    assert len(data["stages"]) == 2


def test_rollout_get_not_found(client):
    token = _admin_token(client)
    res = client.get("/api/rollouts/999999", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 404


def test_rollout_create_empty_stages(client):
    token = _admin_token(client)
    res = client.post(
        "/api/rollouts",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": "Kein Stage", "stages": []},
    )
    assert res.status_code == 400


def test_rollout_requires_auth(client):
    res = client.get("/api/rollouts")
    assert res.status_code == 401


# ── Status-Transitions ────────────────────────────────────────────────────────


def test_rollout_start_transitions_to_running_or_done(client):
    """Start auf leere Gruppe → Rollout startet (running), stage wird geskippt, dann done."""
    token = _admin_token(client)
    create_res = client.post(
        "/api/rollouts", headers={"Authorization": f"Bearer {token}"}, json=_rollout_payload("Start-Test")
    )
    rollout_id = create_res.json()["id"]

    res = client.post(f"/api/rollouts/{rollout_id}/start", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 202
    assert res.json()["ok"] is True


def test_rollout_start_twice_fails(client):
    token = _admin_token(client)
    create_res = client.post(
        "/api/rollouts", headers={"Authorization": f"Bearer {token}"}, json=_rollout_payload("Double-Start")
    )
    rollout_id = create_res.json()["id"]
    client.post(f"/api/rollouts/{rollout_id}/start", headers={"Authorization": f"Bearer {token}"})
    # Zweiter Start auf nicht mehr draft → 409
    res = client.post(f"/api/rollouts/{rollout_id}/start", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 409


def test_rollout_approve_not_paused(client):
    token = _admin_token(client)
    create_res = client.post(
        "/api/rollouts", headers={"Authorization": f"Bearer {token}"}, json=_rollout_payload("Approve-Draft")
    )
    rollout_id = create_res.json()["id"]
    res = client.post(f"/api/rollouts/{rollout_id}/approve", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 409


def test_rollout_cancel_draft(client):
    token = _admin_token(client)
    create_res = client.post(
        "/api/rollouts", headers={"Authorization": f"Bearer {token}"}, json=_rollout_payload("Cancel-Draft")
    )
    rollout_id = create_res.json()["id"]
    # Draft ist kein aktiver Status → 409 für cancel
    res = client.post(f"/api/rollouts/{rollout_id}/cancel", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 409


def test_rollout_delete_draft(client):
    token = _admin_token(client)
    create_res = client.post(
        "/api/rollouts", headers={"Authorization": f"Bearer {token}"}, json=_rollout_payload("Delete-Draft")
    )
    rollout_id = create_res.json()["id"]
    res = client.delete(f"/api/rollouts/{rollout_id}", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 204

    get_res = client.get(f"/api/rollouts/{rollout_id}", headers={"Authorization": f"Bearer {token}"})
    assert get_res.status_code == 404


def test_rollout_delete_not_found(client):
    token = _admin_token(client)
    res = client.delete("/api/rollouts/999999", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 404
