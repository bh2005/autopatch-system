import os
import pathlib
import sqlite3


def _admin_token(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_settings_read_and_update(client):
    token = _admin_token(client)

    get_res = client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    assert get_res.status_code == 200
    settings = get_res.json()
    assert "ansible_inventory" in settings

    update_res = client.put(
        "/api/settings/max_parallel_hosts",
        headers={"Authorization": f"Bearer {token}"},
        json={"value": "3"},
    )
    assert update_res.status_code == 200
    assert update_res.json()["ok"] is True

    with sqlite3.connect(pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db") as conn:
        row = conn.execute("SELECT value FROM Settings WHERE key='max_parallel_hosts'").fetchone()
    assert row is not None
    assert row[0] == "3"


def test_settings_unknown_key(client):
    token = _admin_token(client)
    res = client.put(
        "/api/settings/does_not_exist",
        headers={"Authorization": f"Bearer {token}"},
        json={"value": "x"},
    )
    assert res.status_code == 404


def test_settings_proxy_keys_present(client):
    token = _admin_token(client)
    res = client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    settings = res.json()
    assert "proxy_enabled" in settings
    assert "proxy_http" in settings
    assert "proxy_https" in settings
    assert "proxy_no_proxy" in settings


def test_settings_cve_alert_keys_present(client):
    token = _admin_token(client)
    res = client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    settings = res.json()
    assert "cve_alert_enabled" in settings
    assert "cve_alert_severity" in settings


def test_proxy_test_no_proxy_configured(client):
    token = _admin_token(client)
    # proxy_http und proxy_https sind leer → 400
    res = client.post("/api/settings/proxy/test", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 400


def test_proxy_enable_and_disable(client):
    token = _admin_token(client)
    auth = {"Authorization": f"Bearer {token}"}

    client.put("/api/settings/proxy_enabled", headers=auth, json={"value": "true"})
    res = client.get("/api/settings", headers=auth)
    assert res.json()["proxy_enabled"] == "true"

    client.put("/api/settings/proxy_enabled", headers=auth, json={"value": "false"})
    res = client.get("/api/settings", headers=auth)
    assert res.json()["proxy_enabled"] == "false"


def test_settings_requires_admin(client):
    res = client.get("/api/settings")
    assert res.status_code == 401
