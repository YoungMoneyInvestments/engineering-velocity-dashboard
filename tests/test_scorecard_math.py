"""Pure-function checks for the published scorecard math. Run: pytest"""
from datetime import date

import pytest

from velocity.collect_arch import PATTERNS
from velocity.collect_git import classify, feature_points_for_counts
from velocity.depth import build_depth_series, depth_components, _stock_for_month
from velocity.effectiveness import (
    compute_effectiveness_index,
    days_in_month,
    effective_days_in_month,
)


# --- classify: category routing drives all FP/COS numbers ---
@pytest.mark.parametrize(
    "subject,expected",
    [
        ("feat: add billing", "feat"),
        ("Add tests for parser", "test"),
        ("Added new endpoint", "feat"),
        ("Creates the table", "feat"),
        ("refactor: fix typo", "refactor"),
        ("perf: speed up loop", "refactor"),
        ("fix: crash on empty input", "fix"),
        ("fixture loader cleanup", "other"),  # word boundary: not "fix"
        ("docs: update readme", "docs"),
        ("add documentation for API", "docs"),
        ("revert: feat: add thing", "chore"),
        ("style: reformat", "chore"),
        ("Merge branch 'main'", "chore"),
        ("security: patch CVE", "fix"),
        ("", "other"),
    ],
)
def test_classify(subject, expected):
    assert classify(subject) == expected


def test_feature_points_tolerates_bad_counts():
    assert feature_points_for_counts({}) == 0.0
    assert feature_points_for_counts({"feat": None}) == 0.0
    assert feature_points_for_counts({"feat": 2}) == 2.0


# --- arch test-file pattern: feeds PDI and NNM ---
@pytest.mark.parametrize(
    "path,is_test",
    [
        ("tests/test_app.py", True),
        ("src/app_test.py", True),
        ("src/latest_prices.py", False),
        ("contest.py", False),
        ("tests/fixture.json", False),
    ],
)
def test_test_file_pattern(path, is_test):
    assert PATTERNS["tests"](path) is is_test


# --- depth ---
def test_depth_components_clamps_negatives():
    comp = depth_components({"py": -10, "tests": -1})
    assert comp["py"] == 0 and comp["raw_score"] >= 0


def test_stock_for_month_uses_latest_not_insertion_order():
    series = {"r": {"2026-03": {"py": 300}, "2026-01": {"py": 100}}}
    assert _stock_for_month(series, "2026-03") == {"r": {"py": 300}}


def test_new_repo_does_not_inflate_pdi():
    arch = {
        "series": {
            "a": {"2026-01": {"py": 10}, "2026-02": {"py": 10}},
            "b": {"2026-02": {"py": 1000, "tests": 900}},
        }
    }
    out = build_depth_series(arch, baseline_month="2026-01")
    feb = out["portfolio"][1]
    # b enters at its own first-seen score → ratio stays ~1, not ~9.5
    assert feb["depth_index"] < 1.5


def test_depth_zero_baseline_no_crash():
    arch = {"series": {"a": {"2026-01": {}, "2026-02": {"py": 5}}}}
    out = build_depth_series(arch, baseline_month="2026-01")
    assert out["summary"]["depth_multiple_vs_baseline"] is not None


# --- effectiveness ---
def test_ei_zero_month_scores_zero_without_depth_data():
    months = [{"month": "2026-01", "cos": 0, "active_days": 0}]
    assert compute_effectiveness_index(months)["score"] == 0.0


def test_ei_rejects_bad_window():
    with pytest.raises(ValueError):
        compute_effectiveness_index([{"month": "2026-01"}], window=0)


def test_ei_weight_overrides():
    months = [{"month": "2026-01", "cos": 1200, "active_days": 31}]
    out = compute_effectiveness_index(
        months, weights={"shipping": 1.0, "depth_growth": 0, "leverage": 0, "consistency": 0}
    )
    assert out["score"] == 100.0


# --- calendar helpers ---
def test_days_in_month():
    assert days_in_month("2026-02") == 28
    assert days_in_month("2024-02") == 29
    assert days_in_month("2026-12") == 31


def test_effective_days_partial_month():
    assert effective_days_in_month("2026-07", today=date(2026, 7, 10)) == 10
    assert effective_days_in_month("2026-06", today=date(2026, 7, 10)) == 30


# --- codeburn parse (pure) ---
def test_summarize_codeburn():
    from velocity.collect_ai import summarize_codeburn

    payload = {
        "period": "all",
        "overview": {"tokens": {"input": 600, "output": 300, "cacheWrite": 100, "cacheRead": 9000}},
        "daily": [
            {"date": "2026-01-05", "cost": 30.0, "calls": 10, "turns": 5, "editTurns": 4, "oneShotTurns": 3},
            {"date": "2026-02-01", "cost": 10.0, "calls": 2, "turns": 1, "editTurns": 0, "oneShotTurns": 0},
            {"cost": 99.0},  # malformed row: no date → skipped
        ],
    }
    out = summarize_codeburn(payload)
    assert out["billable_tokens_total"] == 1000  # cacheRead excluded
    jan = out["monthly"]["2026-01"]
    assert jan["cost"] == 30.0
    assert jan["tokens_billable"] == 750  # 30/40 cost share of 1000
    assert jan["oneshot_pct"] == 75.0
    assert out["monthly"]["2026-02"]["oneshot_pct"] is None
    assert len(out["monthly"]) == 2
