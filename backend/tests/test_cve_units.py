"""Unit-Tests für reine Hilfsfunktionen in cve_runner.py (kein SSH/HTTP nötig)."""

from cve_runner import (
    _cvss3_score,
    _ecosystem,
    _severity,
)

# ── _cvss3_score ──────────────────────────────────────────────────────────────


def test_cvss3_critical():
    # AV:N AC:L PR:N UI:N S:U C:H I:H A:H → 9.8 (CRITICAL)
    score = _cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")
    assert score is not None
    assert score >= 9.0


def test_cvss3_high():
    # AV:N AC:L PR:L UI:N S:U C:H I:H A:H → ~8.8
    score = _cvss3_score("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H")
    assert score is not None
    assert 7.0 <= score < 9.0


def test_cvss3_medium():
    score = _cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:U/C:L/I:L/A:N")
    assert score is not None
    assert 4.0 <= score < 7.0


def test_cvss3_invalid_prefix():
    assert _cvss3_score("CVE-2024-1234") is None


def test_cvss3_none_input():
    assert _cvss3_score(None) is None


def test_cvss3_empty_string():
    assert _cvss3_score("") is None


def test_cvss3_zero_impact():
    # C:N I:N A:N → ISC=0 → score 0.0
    score = _cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N")
    assert score == 0.0


# ── _severity ─────────────────────────────────────────────────────────────────


def test_severity_from_cvss_critical():
    vuln = {"severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]}
    assert _severity(vuln) == "CRITICAL"


def test_severity_from_numeric():
    vuln = {"severity": [{"type": "CVSS_V3", "score": "9.8"}]}
    assert _severity(vuln) == "CRITICAL"


def test_severity_high():
    vuln = {"severity": [{"type": "CVSS_V3", "score": "7.5"}]}
    assert _severity(vuln) == "HIGH"


def test_severity_medium():
    vuln = {"severity": [{"type": "CVSS_V3", "score": "5.0"}]}
    assert _severity(vuln) == "MEDIUM"


def test_severity_low():
    vuln = {"severity": [{"type": "CVSS_V3", "score": "2.0"}]}
    assert _severity(vuln) == "LOW"


def test_severity_from_database_specific():
    vuln = {
        "severity": [],
        "database_specific": {"severity": "HIGH"},
    }
    assert _severity(vuln) == "HIGH"


def test_severity_from_ecosystem_specific():
    vuln = {
        "severity": [],
        "ecosystem_specific": {"urgency": "CRITICAL"},
    }
    assert _severity(vuln) == "CRITICAL"


def test_severity_unimportant_maps_to_low():
    vuln = {
        "severity": [],
        "database_specific": {"severity": "UNIMPORTANT"},
    }
    assert _severity(vuln) == "LOW"


def test_severity_no_data():
    assert _severity({}) == "UNKNOWN"


def test_severity_empty_severity_list():
    assert _severity({"severity": []}) == "UNKNOWN"


# ── _ecosystem ────────────────────────────────────────────────────────────────


def test_ecosystem_debian_12():
    assert _ecosystem("debian", "12") == "Debian:12"


def test_ecosystem_debian_bookworm():
    assert _ecosystem("debian", "bookworm") == "Debian:12"


def test_ecosystem_ubuntu_22():
    assert _ecosystem("ubuntu", "22.04") == "Ubuntu:22.04 LTS"


def test_ecosystem_suse_unsupported():
    result = _ecosystem("suse", "15.5")
    assert result == ""


def test_ecosystem_unknown_version():
    result = _ecosystem("debian", "99")
    assert "Debian" in result
