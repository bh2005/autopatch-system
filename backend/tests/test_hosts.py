import os
import pathlib


def _db_path() -> pathlib.Path:
    return pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db"


def _admin_token(client):
    res = client.post("/api/auth/login", json={"username": "admin", "password": "admin"})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_host_crud_lifecycle(client):
    token = _admin_token(client)

    create_res = client.post(
        "/api/hosts",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "hostname": "host-crud-1",
            "ip": "192.0.2.10",
            "os_type": "ubuntu",
            "os_version": "22.04",
            "ssh_user": "ansible",
            "ssh_port": 22,
            "group_name": "testgroup",
            "enabled": 1,
        },
    )
    assert create_res.status_code == 201
    host_id = create_res.json()["id"]
    assert isinstance(host_id, int)

    get_res = client.get(f"/api/hosts/{host_id}", headers={"Authorization": f"Bearer {token}"})
    assert get_res.status_code == 200
    host_data = get_res.json()
    assert host_data["hostname"] == "host-crud-1"
    assert host_data["ip"] == "192.0.2.10"
    assert host_data["os_type"] == "ubuntu"
    assert host_data["group_name"] == "testgroup"

    list_res = client.get("/api/hosts", headers={"Authorization": f"Bearer {token}"})
    assert list_res.status_code == 200
    assert any(h["id"] == host_id for h in list_res.json())

    update_res = client.put(
        f"/api/hosts/{host_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"group_name": "updated-group", "ssh_port": 2222},
    )
    assert update_res.status_code == 200
    assert update_res.json()["ok"] is True

    get_res = client.get(f"/api/hosts/{host_id}", headers={"Authorization": f"Bearer {token}"})
    assert get_res.status_code == 200
    assert get_res.json()["group_name"] == "updated-group"
    assert get_res.json()["ssh_port"] == 2222

    delete_res = client.delete(f"/api/hosts/{host_id}", headers={"Authorization": f"Bearer {token}"})
    assert delete_res.status_code == 204

    get_res = client.get(f"/api/hosts/{host_id}", headers={"Authorization": f"Bearer {token}"})
    assert get_res.status_code == 404


def test_host_vars_create_and_read(client):
    token = _admin_token(client)
    host_vars = {"proxy_env": {"http_proxy": "http://proxy:8080"}, "ansible_become_user": "root"}
    res = client.post(
        "/api/hosts",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "hostname": "host-vars-test",
            "ip": "192.0.2.77",
            "os_type": "debian",
            "host_vars": host_vars,
        },
    )
    assert res.status_code == 201
    host_id = res.json()["id"]

    get_res = client.get(f"/api/hosts/{host_id}", headers={"Authorization": f"Bearer {token}"})
    assert get_res.status_code == 200
    returned = get_res.json().get("host_vars")
    assert returned == host_vars


def test_host_vars_update(client):
    token = _admin_token(client)
    res = client.post(
        "/api/hosts",
        headers={"Authorization": f"Bearer {token}"},
        json={"hostname": "host-vars-upd", "ip": "192.0.2.78", "os_type": "ubuntu"},
    )
    host_id = res.json()["id"]

    upd = client.put(
        f"/api/hosts/{host_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"host_vars": {"ansible_port": 2222}},
    )
    assert upd.status_code == 200

    get_res = client.get(f"/api/hosts/{host_id}", headers={"Authorization": f"Bearer {token}"})
    assert get_res.json()["host_vars"] == {"ansible_port": 2222}


def test_host_vars_null_allowed(client):
    token = _admin_token(client)
    res = client.post(
        "/api/hosts",
        headers={"Authorization": f"Bearer {token}"},
        json={"hostname": "host-vars-null", "ip": "192.0.2.79", "os_type": "debian", "host_vars": None},
    )
    assert res.status_code == 201
