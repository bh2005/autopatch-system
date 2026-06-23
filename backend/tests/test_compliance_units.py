"""Unit-Tests für Compliance-Score-Berechnung (keine DB nötig)."""

from datetime import (
    datetime,
    timedelta,
    timezone,
)

from routers.compliance import (
    _calc_score,
    _patch_age,
)

# ── _calc_score ───────────────────────────────────────────────────────────────


def test_score_f_critical():
    assert _calc_score(critical=1, high=0, last_patch_days=0) == "F"


def test_score_f_critical_overrides_high():
    assert _calc_score(critical=2, high=5, last_patch_days=0) == "F"


def test_score_d_high():
    assert _calc_score(critical=0, high=3, last_patch_days=10) == "D"


def test_score_a_clean_recent():
    assert _calc_score(critical=0, high=0, last_patch_days=5) == "A"


def test_score_b_30_to_90_days():
    assert _calc_score(critical=0, high=0, last_patch_days=60) == "B"


def test_score_c_over_90_days():
    assert _calc_score(critical=0, high=0, last_patch_days=100) == "C"


def test_score_unknown_no_patch_data():
    assert _calc_score(critical=0, high=0, last_patch_days=None) == "UNKNOWN"


def test_score_boundary_30_days_still_a():
    # exakt 30 Tage → noch "A" (Schwelle ist > 30)
    assert _calc_score(critical=0, high=0, last_patch_days=30) == "A"


def test_score_boundary_31_days_is_b():
    assert _calc_score(critical=0, high=0, last_patch_days=31) == "B"


def test_score_boundary_90_days_is_b():
    # exakt 90 Tage → noch "B" (Schwelle ist > 90)
    assert _calc_score(critical=0, high=0, last_patch_days=90) == "B"


def test_score_boundary_91_days_is_c():
    assert _calc_score(critical=0, high=0, last_patch_days=91) == "C"


# ── _patch_age ────────────────────────────────────────────────────────────────


def test_patch_age_none():
    assert _patch_age(None) is None


def test_patch_age_empty_string():
    assert _patch_age("") is None


def test_patch_age_recent():
    ts = (datetime.now(timezone.utc) - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    age = _patch_age(ts)
    assert age is not None
    assert 4 <= age <= 6


def test_patch_age_old():
    ts = (datetime.now(timezone.utc) - timedelta(days=100)).strftime("%Y-%m-%dT%H:%M:%SZ")
    age = _patch_age(ts)
    assert age is not None
    assert age >= 99


def test_patch_age_invalid_format():
    assert _patch_age("not-a-date") is None
