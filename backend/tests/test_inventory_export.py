"""Unit-Tests für inventory_export.generate_inventory()."""

import json
import os
import pathlib
import sqlite3

import yaml

from inventory_export import generate_inventory


def _db_path() -> pathlib.Path:
    return pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db"


def _insert_host(hostname, ip, os_type, host_vars=None, group_name=None, os_version=None):
    conn = sqlite3.connect(str(_db_path()))
    conn.execute(
        "INSERT OR IGNORE INTO Hosts"
        " (hostname, ip, os_type, os_version, group_name, enabled, host_vars)"
        " VALUES (?,?,?,?,?,1,?)",
        (hostname, ip, os_type, os_version, group_name, json.dumps(host_vars) if host_vars else None),
    )
    conn.commit()
    conn.close()


def _gen(tmp_path) -> dict:
    inv_file = str(tmp_path / "hosts.yml")
    generate_inventory(inv_file)
    return yaml.safe_load(pathlib.Path(inv_file).read_text())


def test_generate_inventory_basic(tmp_path):
    _insert_host("inv-host-1", "10.0.0.1", "debian")
    inv = _gen(tmp_path)
    all_hosts = {}
    for group in inv["all"]["children"].values():
        if isinstance(group, dict) and group.get("hosts"):
            all_hosts.update(group["hosts"])
    assert "inv-host-1" in all_hosts
    assert all_hosts["inv-host-1"]["ansible_host"] == "10.0.0.1"


def test_generate_inventory_host_vars_merged(tmp_path):
    hvars = {"proxy_env": {"http_proxy": "http://proxy:8080"}, "ansible_become_user": "root"}
    _insert_host("inv-host-vars", "10.0.0.2", "debian", host_vars=hvars)
    inv = _gen(tmp_path)
    all_hosts = {}
    for group in inv["all"]["children"].values():
        if isinstance(group, dict) and group.get("hosts"):
            all_hosts.update(group["hosts"])
    h = all_hosts.get("inv-host-vars", {})
    assert h.get("proxy_env") == {"http_proxy": "http://proxy:8080"}
    assert h.get("ansible_become_user") == "root"


def test_generate_inventory_ubuntu_group(tmp_path):
    _insert_host("inv-ubuntu-1", "10.0.0.3", "ubuntu", os_version="22.04")
    inv = _gen(tmp_path)
    ubuntu = inv["all"]["children"].get("ubuntu_hosts", {})
    assert ubuntu.get("hosts") and "inv-ubuntu-1" in ubuntu["hosts"]


def test_generate_inventory_suse_group(tmp_path):
    _insert_host("inv-suse-1", "10.0.0.4", "suse")
    inv = _gen(tmp_path)
    suse = inv["all"]["children"].get("suse_hosts", {})
    assert suse.get("hosts") and "inv-suse-1" in suse["hosts"]


def test_generate_inventory_custom_ssh_port(tmp_path):
    conn = sqlite3.connect(str(_db_path()))
    conn.execute(
        "INSERT OR IGNORE INTO Hosts (hostname, ip, os_type, ssh_port, enabled) VALUES (?,?,?,?,1)",
        ("inv-port-2222", "10.0.0.5", "debian", 2222),
    )
    conn.commit()
    conn.close()
    inv = _gen(tmp_path)
    all_hosts = {}
    for group in inv["all"]["children"].values():
        if isinstance(group, dict) and group.get("hosts"):
            all_hosts.update(group["hosts"])
    assert all_hosts.get("inv-port-2222", {}).get("ansible_port") == 2222


def test_generate_inventory_returns_count(tmp_path):
    inv_file = str(tmp_path / "count.yml")
    count = generate_inventory(inv_file)
    assert isinstance(count, int)
    assert count >= 0


def test_generate_inventory_no_hosts(tmp_path):
    """Deaktivierte Hosts erscheinen nicht im Inventory."""
    conn = sqlite3.connect(str(_db_path()))
    conn.execute(
        "INSERT OR IGNORE INTO Hosts (hostname, ip, os_type, enabled) VALUES (?,?,?,0)",
        ("inv-disabled", "10.0.0.9", "debian"),
    )
    conn.commit()
    conn.close()
    inv = _gen(tmp_path)
    all_hosts = {}
    for group in inv["all"]["children"].values():
        if isinstance(group, dict) and group.get("hosts"):
            all_hosts.update(group.get("hosts") or {})
    assert "inv-disabled" not in all_hosts
