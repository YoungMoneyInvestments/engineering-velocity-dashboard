"""Project depth / complexity index — capability frontier, not just volume."""
from __future__ import annotations

import math
from typing import Any


def _stock_for_month(
    series: dict[str, dict[str, dict[str, int]]],
    month: str,
) -> dict[str, dict[str, int]]:
    """Carry-forward last known snapshot per repo up to month."""
    out: dict[str, dict[str, int]] = {}
    for repo, snaps in series.items():
        earlier = sorted(m for m in snaps if m <= month)
        if earlier:
            out[repo] = snaps[earlier[-1]]
    return out


def depth_components(snap: dict[str, int]) -> dict[str, float]:
    py = max(0, int(snap.get("py") or 0))
    ts = max(0, int(snap.get("ts_tsx") or 0))
    tests = max(0, int(snap.get("tests") or 0))
    workflows = max(0, int(snap.get("workflows") or 0))
    docs = max(0, int(snap.get("docs") or 0))
    total = max(0, int(snap.get("total_files") or 0))
    density = tests / max(py, 1)
    fullstack = 1.0 if py > 0 and ts > 0 else 0.0
    # Log dampens raw file inflation; weights favor tests + CI (production depth).
    score = (
        1.0 * math.log1p(py)
        + 1.1 * math.log1p(ts)
        + 1.6 * math.log1p(tests)
        + 3.0 * workflows
        + 0.35 * math.log1p(docs)
        + 2.0 * density
        + 1.5 * fullstack
        + 0.15 * math.log1p(total)
    )
    return {
        "py": py,
        "ts_tsx": ts,
        "tests": tests,
        "workflows": workflows,
        "docs": docs,
        "total_files": total,
        "test_density": round(density, 3),
        "fullstack": fullstack,
        "raw_score": round(score, 3),
    }


def build_depth_series(
    architecture: dict[str, Any],
    monthly_repo_counts: dict[str, int] | None = None,
    *,
    baseline_month: str,
) -> dict[str, Any]:
    """
    Project Depth Index (PDI): stock complexity of systems, not MoM churn.

    Why this exists:
      Volume metrics (commits, LOC, even COS) understate the shift from shallow
      scripts → deep multi-surface products (desktop + CI + packages + gates).
      That is capability-frontier expansion — related to, but not the same as,
      classic Jevons (more of the *same* work because unit cost fell).
    """
    series = architecture.get("series") or {}
    months = sorted({m for snaps in series.values() for m in snaps})
    if not months:
        return {"baseline_month": baseline_month, "months": [], "by_repo": {}, "portfolio": []}

    if baseline_month not in months:
        baseline_month = months[0]

    by_repo: dict[str, list[dict[str, Any]]] = {}
    portfolio: list[dict[str, Any]] = []

    baseline_stocks = _stock_for_month(series, baseline_month)
    baseline_scores = {
        repo: depth_components(snap)["raw_score"] for repo, snap in baseline_stocks.items()
    }
    # Repos that appear after the baseline month enter the index at their own
    # first-seen score — adding a repo to config must not inflate PDI by itself.
    first_scores = {
        repo: depth_components(snaps[min(snaps)])["raw_score"]
        for repo, snaps in series.items()
        if snaps
    }

    for month in months:
        stocks = _stock_for_month(series, month)
        repo_rows = []
        port_raw = 0.0
        port_base = 0.0
        for repo, snap in stocks.items():
            comp = depth_components(snap)
            base = baseline_scores.get(repo) or first_scores.get(repo) or comp["raw_score"] or 1.0
            indexed = comp["raw_score"] / base
            row = {
                "month": month,
                "repo": repo,
                **comp,
                "depth_index": round(indexed, 3),
            }
            repo_rows.append(row)
            by_repo.setdefault(repo, []).append(row)
            port_raw += comp["raw_score"]
            port_base += base

        breadth = float((monthly_repo_counts or {}).get(month) or len(stocks))
        # Slight portfolio bonus for operating more systems in parallel.
        breadth_factor = 1.0 + 0.04 * max(0.0, breadth - 1.0)
        pdi = (port_raw / (port_base or 1.0)) * breadth_factor

        portfolio.append(
            {
                "month": month,
                "raw_score": round(port_raw, 3),
                "depth_index": round(pdi, 3),
                "repos_in_index": len(stocks),
                "repos_touched_portfolio": breadth,
                "breadth_factor": round(breadth_factor, 3),
                "py": sum(int(s.get("py") or 0) for s in stocks.values()),
                "ts_tsx": sum(int(s.get("ts_tsx") or 0) for s in stocks.values()),
                "tests": sum(int(s.get("tests") or 0) for s in stocks.values()),
                "workflows": sum(int(s.get("workflows") or 0) for s in stocks.values()),
                "test_density": round(
                    sum(int(s.get("tests") or 0) for s in stocks.values())
                    / max(sum(int(s.get("py") or 0) for s in stocks.values()), 1),
                    3,
                ),
            }
        )

    # Improvement vs baseline for narrative
    latest = portfolio[-1] if portfolio else None
    base = next((p for p in portfolio if p["month"] == baseline_month), portfolio[0])
    return {
        "baseline_month": baseline_month,
        "definition": (
            "PDI aggregates log-scaled py/ts/tests/docs/total-files + CI workflows "
            "+ test density + fullstack bonus across core systems, indexed to the "
            "baseline month, with a small multi-repo breadth bonus (baseline may "
            "read slightly above 1.0 when it spans multiple repos). "
            "Measures depth/stock complexity, not commit volume."
        ),
        "by_repo": by_repo,
        "portfolio": portfolio,
        "summary": {
            "baseline_month": baseline_month,
            "baseline_depth_index": base["depth_index"],
            "latest_month": latest["month"] if latest else None,
            "latest_depth_index": latest["depth_index"] if latest else None,
            "depth_multiple_vs_baseline": round(
                (latest["depth_index"] / (base["depth_index"] or 1.0)) if latest else 0, 2
            ),
            "baseline_tests": base.get("tests"),
            "latest_tests": latest.get("tests") if latest else None,
            "baseline_workflows": base.get("workflows"),
            "latest_workflows": latest.get("workflows") if latest else None,
            "baseline_py": base.get("py"),
            "latest_py": latest.get("py") if latest else None,
        },
    }
