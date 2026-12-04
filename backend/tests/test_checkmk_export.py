"""Tests für Quellpaket-Abfrage und Checkmk-Export. OSV und CISA werden nicht aufgerufen."""

import asyncio
import json
import os
import pathlib
import sqlite3

import checkmk_export
import cve_osv
from app.config import config


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def test_parse_dpkg_uses_source_packages():
    raw = "\n".join(
        [
            "ii \topenssh-server\topenssh\t1:9.2p1-2+deb12u3",
            "ii \topenssh-client\topenssh\t1:9.2p1-2+deb12u3",
            "rc \toldpkg\toldpkg\t1.0",
            "ii \tlinux-image-6.1.0-25-amd64\tlinux-signed-amd64\t6.1.106+3",
        ]
    )
    packages, count = cve_osv.parse_packages("debian", raw)
    assert count == 3
    assert packages[("openssh", "1:9.2p1-2+deb12u3")] == ["openssh-server", "openssh-client"]
    assert ("linux", "6.1.106-3") in packages
    assert not any(name == "oldpkg" for name, _ in packages)


def test_only_running_kernel_counts():
    raw = "\n".join(
        [
            "ii \tlinux-image-6.1.1-amd64\tlinux-signed-amd64\t6.1.1+1",
            "ii \tlinux-image-6.1.2-amd64\tlinux-signed-amd64\t6.1.2+1",
            "ii \tbash\tbash\t5.2",
        ]
    )
    packages, count = cve_osv.parse_packages("debian", raw + "\nRUNNING_KERNEL 6.1.2-amd64")
    assert count == 3
    assert sorted(packages) == [("bash", "5.2"), ("linux", "6.1.2-1")]
    # Container: laufender Kernel gehört nicht zum System
    packages, _ = cve_osv.parse_packages("debian", raw + "\nRUNNING_KERNEL 6.8.0-pve")
    assert len([k for k in packages if k[0] == "linux"]) == 2


def test_debian_unimportant():
    def entry(package, urgency):
        return {"package": {"name": package, "ecosystem": "Debian:13"}, "ecosystem_specific": {"urgency": urgency}}

    vuln = {"id": "X", "affected": [entry("nodejs", "unimportant"), entry("brotli", "not yet assigned")]}
    item = cve_osv.finding("X", vuln, "nodejs", "1", ["nodejs"], "CRITICAL", "Debian:13")
    assert (item["severity"], item["cvss_severity"]) == ("UNIMPORTANT", "CRITICAL")
    assert cve_osv.finding("X", vuln, "brotli", "1", ["b"], "CRITICAL", "Debian:13")["severity"] == "CRITICAL"
    assert cve_osv.finding("X", vuln, "nodejs", "1", ["n"], "CRITICAL", "Debian:12")["severity"] == "CRITICAL"


def test_unimportant_does_not_alarm():
    rows = [
        {"cve_id": "CVE-A", "package": "openssh", "severity": "UNIMPORTANT"},
        {"cve_id": "CVE-B", "package": "nodejs", "severity": "UNIMPORTANT"},
        {"cve_id": "CVE-B", "package": "brotli", "severity": "CRITICAL"},
    ]
    row = {"results_json": json.dumps(rows), "checked_at": "2026-12-04T02:00:00Z", "total_packages": 3}
    data = checkmk_export._host_data(row, {"CVE-A", "CVE-B"})
    assert (data["kev"], data["kev_unimportant"], data["unimportant"], data["critical"]) == (1, 1, 1, 1)


def test_query_follows_pages():
    calls = []

    class Response:
        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    class Client:
        async def post(self, url, json):
            calls.append(json["queries"])
            if "page_token" in json["queries"][0]:
                return Response({"results": [{"vulns": [{"id": "B"}]}]})
            return Response({"results": [{"vulns": [{"id": "A"}], "next_page_token": "t"}, {}]})

    ids = _run(cve_osv.query_vuln_ids(Client(), "u", [("linux", "1"), ("bash", "2")], "Debian:12"))
    assert ids == [["A", "B"], []]
    assert len(calls) == 2


def test_cve_id_from_debian_entry():
    assert cve_osv.cve_id({"upstream": ["CVE-2025-1"]}, "DEBIAN-CVE-2025-1") == "CVE-2025-1"
    assert cve_osv.cve_id({}, "DEBIAN-CVE-2025-2") == "CVE-2025-2"
    assert cve_osv.finding("X", {"id": "X"}, "a", "1", ["a"], "UNKNOWN")["detail_missing"]


def _seed():
    findings = [
        {"cve_id": "CVE-1", "package": "openssh", "version": "1", "severity": "CRITICAL"},
        {"cve_id": "CVE-1", "package": "other", "version": "1", "severity": "LOW"},
        {"cve_id": "CVE-2", "package": "bash", "version": "1", "severity": "UNKNOWN", "detail_missing": True},
    ]
    with sqlite3.connect(str(pathlib.Path(os.environ["DATA_DIR"]) / "autopatch.db")) as c:
        c.execute("DELETE FROM CVEChecks WHERE host_id IN (SELECT id FROM Hosts WHERE hostname LIKE 'cmk-%')")
        for name, ip in (("cmk-a", "10.9.9.1"), ("cmk-new", "10.9.9.2")):
            c.execute("INSERT OR IGNORE INTO Hosts(hostname, ip, os_type) VALUES (?,?,'debian')", (name, ip))
        host = c.execute("SELECT id FROM Hosts WHERE hostname='cmk-a'").fetchone()[0]
        c.execute(
            "INSERT INTO CVEChecks(host_id, ecosystem, total_packages, critical_count, high_count,"
            " medium_count, low_count, results_json, checked_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (host, "Debian:12", 500, 1, 0, 0, 1, json.dumps(findings), "2026-12-04T02:00:00Z"),
        )


def _section(text, host):
    lines = text.splitlines()
    return json.loads(lines[lines.index(f"<<<<{host}>>>>") + 2])


def test_endpoint(client, monkeypatch, tmp_path):
    _seed()

    async def kev(_path):
        return {"CVE-1"}, False

    monkeypatch.setattr(checkmk_export, "load_kev", kev)
    monkeypatch.setattr(config, "checkmk_token", "")
    assert client.get("/api/cve/checkmk").status_code == 503
    monkeypatch.setattr(config, "checkmk_token", "geheim-token")
    assert client.get("/api/cve/checkmk").status_code == 401
    assert client.get("/api/cve/checkmk", headers={"Authorization": "Bearer falsch"}).status_code == 401

    resp = client.get("/api/cve/checkmk", headers={"Authorization": "Bearer geheim-token"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/plain")
    data = _section(resp.text, "cmk-a")
    assert (data["critical"], data["low"], data["unrated"], data["kev"], data["failed"]) == (1, 0, 1, 1, 1)
    assert "<<<<cmk-new>>>>" not in resp.text
    run = json.loads(resp.text.splitlines()[1])
    assert run["unchecked"] >= 1


def test_kev_unavailable(monkeypatch, tmp_path):
    async def fail():
        raise OSError("proxy")

    monkeypatch.setattr(checkmk_export, "_download_kev", fail)
    assert _run(checkmk_export.load_kev(tmp_path / "kev.json")) == (None, True)
    cache = tmp_path / "old.json"
    cache.write_text(json.dumps({"vulnerabilities": [{"cveID": "CVE-9"}]}))
    os.utime(cache, (0, 0))
    assert _run(checkmk_export.load_kev(cache)) == ({"CVE-9"}, True)
