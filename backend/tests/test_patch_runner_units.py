"""Unit-Tests für reine Hilfsfunktionen in patch_runner.py (kein Ansible nötig)."""

from patch_runner import (
    _compute_diff,
    _parse_diffs,
    _parse_pkg_list,
    _parse_snapshots,
)

# ── _parse_pkg_list ───────────────────────────────────────────────────────────


def test_parse_pkg_list_basic():
    raw = "openssl 3.0.8\ncurl 7.88.1\nbash 5.2.15\n"
    result = _parse_pkg_list(raw)
    assert result["openssl"] == "3.0.8"
    assert result["curl"] == "7.88.1"
    assert result["bash"] == "5.2.15"


def test_parse_pkg_list_strips_arch():
    raw = "openssl:amd64 3.0.8\n"
    result = _parse_pkg_list(raw)
    assert "openssl" in result


def test_parse_pkg_list_empty():
    assert _parse_pkg_list("") == {}


def test_parse_pkg_list_malformed_lines():
    raw = "onlyname\nopenssl 3.0.8\n  \n"
    result = _parse_pkg_list(raw)
    assert "openssl" in result
    assert "onlyname" not in result


# ── _compute_diff ─────────────────────────────────────────────────────────────


def test_compute_diff_upgraded():
    before = "openssl 3.0.2\ncurl 7.80.0\n"
    after = "openssl 3.0.8\ncurl 7.80.0\n"
    diff = _compute_diff(before, after)
    upgraded = [d for d in diff if d["action"] == "upgraded"]
    assert len(upgraded) == 1
    assert upgraded[0]["pkg"] == "openssl"
    assert upgraded[0]["from"] == "3.0.2"
    assert upgraded[0]["to"] == "3.0.8"


def test_compute_diff_added():
    before = "curl 7.80.0\n"
    after = "curl 7.80.0\nnginx 1.24.0\n"
    diff = _compute_diff(before, after)
    added = [d for d in diff if d["action"] == "added"]
    assert any(d["pkg"] == "nginx" for d in added)


def test_compute_diff_removed():
    before = "curl 7.80.0\ntelnet 0.17\n"
    after = "curl 7.80.0\n"
    diff = _compute_diff(before, after)
    removed = [d for d in diff if d["action"] == "removed"]
    assert any(d["pkg"] == "telnet" for d in removed)


def test_compute_diff_no_changes():
    pkgs = "openssl 3.0.8\ncurl 7.88.1\n"
    diff = _compute_diff(pkgs, pkgs)
    assert diff == []


def test_compute_diff_empty_before():
    diff = _compute_diff("", "openssl 3.0.8\n")
    assert any(d["action"] == "added" and d["pkg"] == "openssl" for d in diff)


# ── _parse_diffs ──────────────────────────────────────────────────────────────

_DIFF_LOG = (
    "AUTOPATCH_DIFF "
    '{"host": "server1", "before": "openssl 3.0.2\\n", "after": "openssl 3.0.8\\n"}\n'
    "some other line\n"
    "AUTOPATCH_DIFF "
    '{"host": "server2", "before": "curl 7.80.0\\n", "after": "curl 7.80.0\\n"}\n'
)


def test_parse_diffs_finds_all_hosts():
    result = _parse_diffs(_DIFF_LOG)
    assert "server1" in result
    assert "server2" in result


def test_parse_diffs_correct_diff():
    result = _parse_diffs(_DIFF_LOG)
    upgraded = [d for d in result["server1"] if d["action"] == "upgraded"]
    assert upgraded[0]["pkg"] == "openssl"
    assert upgraded[0]["from"] == "3.0.2"
    assert upgraded[0]["to"] == "3.0.8"


def test_parse_diffs_no_changes():
    result = _parse_diffs(_DIFF_LOG)
    assert result["server2"] == []


def test_parse_diffs_empty_log():
    assert _parse_diffs("") == {}


def test_parse_diffs_malformed_json_skipped():
    log = "AUTOPATCH_DIFF {not valid json}\nAUTOPATCH_DIFF " '{"host": "ok", "before": "", "after": "curl 7.80.0\\n"}\n'
    result = _parse_diffs(log)
    assert "ok" in result
    assert len(result) == 1


# ── _parse_snapshots ──────────────────────────────────────────────────────────


def test_parse_snapshots_basic():
    log = (
        "AUTOPATCH_DIFF " '{"host": "snap1", "before": "openssl 3.0.2\\n", "after": "openssl 3.0.8\\ncurl 7.88.1\\n"}\n'
    )
    result = _parse_snapshots(log)
    assert "snap1" in result
    assert result["snap1"]["openssl"] == "3.0.8"
    assert result["snap1"]["curl"] == "7.88.1"


def test_parse_snapshots_empty_log():
    assert _parse_snapshots("") == {}


def test_parse_snapshots_missing_after_key():
    log = 'AUTOPATCH_DIFF {"host": "h1", "before": "openssl 3.0.2\\n"}\n'
    result = _parse_snapshots(log)
    assert "h1" not in result
