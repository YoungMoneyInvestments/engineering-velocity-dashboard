"""Velocity, leverage, and human-equivalent metrics."""
from __future__ import annotations

import json
import os
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any

from velocity import config as cfg
from velocity.collect_ai import empty_payload as _empty_ai
from velocity.collect_git import feature_points_for_counts
from velocity.depth import build_depth_series
from velocity.effectiveness import compute_effectiveness_index, effective_days_in_month


def _load(name: str) -> dict[str, Any]:
    return json.loads((cfg.DATA_RAW / name).read_text())


def _compute_ei(months: list[dict[str, Any]]) -> dict[str, Any]:
    e = cfg.EFFECTIVENESS
    return compute_effectiveness_index(
        months,
        window=int(e.get("window") or 3),
        weights=e.get("weights"),
        refs=e.get("refs"),
    )


def build_metrics() -> dict[str, Any]:
    git = _load("git_commits.json")
    # codeburn is optional (--skip-codeburn / binary absent): degrade, don't crash.
    ai = (
        _load("codeburn.json")
        if (cfg.DATA_RAW / "codeburn.json").is_file()
        else _empty_ai()
    )
    arch = _load("architecture.json")

    # --- Daily velocity ---
    daily = git["daily"]
    active_days = {d["date"] for d in daily if d["commits"] > 0}

    # --- Monthly rollup ---
    monthly: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "commits": 0,
            "added": 0,
            "deleted": 0,
            "files": 0,
            "active_days": set(),
            "repos": set(),
            "feat": 0,
            "fix": 0,
            "refactor": 0,
            "test": 0,
            "docs": 0,
            "chore": 0,
            "other": 0,
        }
    )
    for d in daily:
        m = monthly[d["month"]]
        m["commits"] += d["commits"]
        m["added"] += d["added"]
        m["deleted"] += d["deleted"]
        m["files"] += d["files"]
        m["active_days"].add(d["date"])
        m["repos"].update(d["repos_touched"])
        for k in ("feat", "fix", "refactor", "test", "docs", "chore", "other"):
            m[k] += d[k]

    # Core FP from core_daily
    core_month_counts: dict[str, dict[str, int]] = defaultdict(
        lambda: {k: 0 for k in ("feat", "fix", "refactor", "test", "docs", "chore", "other", "commits")}
    )
    for day, vals in git.get("core_daily", {}).items():
        mo = day[:7]
        c = core_month_counts[mo]
        for k in ("feat", "fix", "refactor", "test", "docs", "chore", "other", "commits"):
            c[k] += int(vals.get(k, 0))

    ai_monthly = ai.get("monthly") or {}
    arch_deltas = arch.get("deltas") or {}
    total_cost = sum(v["cost"] for v in ai_monthly.values()) or 1.0
    billable_total = int(ai.get("billable_tokens_total") or 0)

    repo_counts = {mo: len(monthly[mo]["repos"]) for mo in monthly}
    depth = build_depth_series(
        arch,
        monthly_repo_counts=repo_counts,
        baseline_month=cfg.BASELINE_MONTH,
    )
    depth_by_month = {p["month"]: p for p in depth.get("portfolio") or []}

    months_out = []
    for month in sorted(set(list(monthly) + list(ai_monthly) + list(arch_deltas))):
        m = monthly.get(month)
        if not m:
            continue
        core = core_month_counts.get(month, {})
        fp = feature_points_for_counts(core)
        delta = arch_deltas.get(month) or {}
        nnm = (
            max(0, int(delta.get("py", 0)))
            + max(0, int(delta.get("ts_tsx", 0)))
            + 0.5 * max(0, int(delta.get("tests", 0)))
        )
        # PSI filled later by ledger merge; placeholder from arch CI + feat
        psi_base = 1.0 * max(0, int(delta.get("workflows", 0))) + 0.1 * core.get("feat", 0)

        ai_m = ai_monthly.get(month) or {}
        cost = float(ai_m.get("cost") or 0)
        tokens = int(ai_m.get("tokens_billable") or 0)
        if not tokens and cost > 0 and billable_total:
            tokens = int((cost / total_cost) * billable_total)

        cos = fp + 0.15 * nnm + 2.0 * psi_base
        drow = depth_by_month.get(month) or {}
        depth_index = float(drow.get("depth_index") or 1.0)
        # Depth-weighted output: same shipping activity on a deeper system counts more.
        dcos = cos * depth_index
        cost_gap = any(
            cost < max_cost and m["commits"] > min_commits
            for max_cost, min_commits in cfg.COST_GAP_RULES
        )

        row = {
            "month": month,
            "commits": m["commits"],
            "added": m["added"],
            "deleted": m["deleted"],
            "net": m["added"] - m["deleted"],
            "files": m["files"],
            "active_days": len(m["active_days"]),
            "repos_touched": len(m["repos"]),
            "repos": sorted(m["repos"]),
            "consistency_pct": round(
                100.0 * len(m["active_days"]) / max(effective_days_in_month(month), 1), 1
            ),
            "core_commits": core.get("commits", 0),
            "fp": round(fp, 1),
            "nnm": round(nnm, 1),
            "psi": round(psi_base, 1),
            "cos": round(cos, 1),
            "depth_index": round(depth_index, 3),
            "dcos": round(dcos, 1),
            "arch_py": drow.get("py"),
            "arch_ts": drow.get("ts_tsx"),
            "arch_tests": drow.get("tests"),
            "arch_workflows": drow.get("workflows"),
            "arch_test_density": drow.get("test_density"),
            "ai_cost_api_eq": round(cost, 2),
            "ai_tokens_billable": tokens,
            "ai_calls": int(ai_m.get("calls") or 0),
            "oneshot_pct": ai_m.get("oneshot_pct"),
            "cost_logging_gap": cost_gap,
            "cos_per_m_tok": round(cos / (tokens / 1_000_000), 2)
            if tokens >= cfg.MIN_TOKENS_FOR_RATIO and not cost_gap
            else None,
            "fp_per_m_tok": round(fp / (tokens / 1_000_000), 2)
            if tokens >= cfg.MIN_TOKENS_FOR_RATIO and not cost_gap
            else None,
            "cos_per_k_usd": round(cos / (cost / 1000), 2) if cost >= 1 and not cost_gap else None,
            "fp_per_k_usd": round(fp / (cost / 1000), 2) if cost >= 1 and not cost_gap else None,
            "dcos_per_m_tok": round(dcos / (tokens / 1_000_000), 2)
            if tokens >= cfg.MIN_TOKENS_FOR_RATIO and not cost_gap
            else None,
            "dcos_per_k_usd": round(dcos / (cost / 1000), 2)
            if cost >= 1 and not cost_gap
            else None,
        }
        months_out.append(row)

    # Human-equivalent for last complete-ish quarter
    human = estimate_human_equivalent(months_out)
    effectiveness = _compute_ei(months_out)

    # Consistency summary
    consistency = {
        "total_active_days": len(active_days),
        "total_commits": sum(d["commits"] for d in daily),
        "date_start": daily[0]["date"] if daily else None,
        "date_end": daily[-1]["date"] if daily else None,
        "avg_commits_per_active_day": round(
            sum(d["commits"] for d in daily) / max(len(active_days), 1), 1
        ),
    }

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "methodology_version": "0.1",
        "product": "AI-Native Engineering Scorecard",
        "definitions": {
            "FP": "1.0*feat + 0.75*refactor + 0.5*test + 0.35*fix + 0.2*docs + 0.05*(chore|other) on core repos",
            "NNM": "max(0,d_py)+max(0,d_ts)+0.5*max(0,d_tests) across architecture repos",
            "PSI": "3*tags + 1*max(0,d_ci) + 0.25*migrations + 0.1*feat (merged from ledger)",
            "COS": "FP + 0.15*NNM + 2.0*PSI",
            "PDI": depth.get("definition"),
            "DCOS": "COS × depth_index — complexity-adjusted output (capability frontier)",
            "EI": effectiveness.get("method"),
            "tokens": "API-eq billable = input+output+cacheWrite (excludes cacheRead)",
            "dollars": "CodeBurn API list-price equivalent USD (not cash subscription)",
            "framing": (
                "Primary frame = capability-frontier expansion (deeper systems than were "
                "feasible before). Classic Jevons (more of the same work) is secondary and "
                "only partially present."
            ),
        },
        "daily": daily,
        "monthly": months_out,
        "depth": depth,
        "consistency": consistency,
        "human_equivalent": human,
        "effectiveness_index": effectiveness,
        "ai_overview": ai.get("overview"),
        "assumptions": cfg.HUMAN_ASSUMPTIONS,
    }
    cfg.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    (cfg.DATA_PROCESSED / "metrics.json").write_text(json.dumps(payload, indent=2, default=_ser))
    return payload


def estimate_human_equivalent(months: list[dict[str, Any]]) -> dict[str, Any]:
    """Estimate FTE seniors to match last quarter output."""
    a = cfg.HUMAN_ASSUMPTIONS
    cash = float(os.environ.get("VELOCITY_CASH_USD_MONTH", a["cash_subscription_usd_month"]))

    # Last 3 complete months (the in-progress month would understate the average)
    if not months:
        return {"error": "no months"}
    current = date.today().strftime("%Y-%m")
    complete = [m for m in months if m["month"] < current] or months
    recent = complete[-3:]
    q_fp = sum(m["fp"] for m in recent)
    q_commits = sum(m["commits"] for m in recent)
    q_nnm = sum(m["nnm"] for m in recent)
    q_cos = sum(m["cos"] for m in recent)
    q_cost = sum(m["ai_cost_api_eq"] for m in recent)
    n_months = len(recent)

    fp_fte = (q_fp / n_months) / a["senior_meaningful_fp_per_month"]
    commit_fte = (q_commits / n_months) / a["senior_commits_per_month"]
    nnm_fte = (q_nnm / n_months) / a["senior_nnm_per_month"]
    # Conservative: ignore raw commits (AI commit granularity inflates vs humans).
    conservative = 0.7 * fp_fte + 0.3 * nnm_fte
    # Upper bound includes commits.
    upper = 0.4 * fp_fte + 0.4 * commit_fte + 0.2 * nnm_fte
    blended = conservative

    salary_month = a["senior_fully_loaded_usd_year"] / 12
    team_cost = blended * salary_month
    # No metered cost data → ROI is unknowable, not astronomical.
    api_roi = round((team_cost * n_months) / q_cost, 1) if q_cost >= 1 else None
    cash_roi = (team_cost * n_months) / max(cash * n_months, 1)

    return {
        "quarter_months": [m["month"] for m in recent],
        "quarter_fp": round(q_fp, 1),
        "quarter_commits": q_commits,
        "quarter_nnm": round(q_nnm, 1),
        "quarter_cos": round(q_cos, 1),
        "quarter_api_cost": round(q_cost, 2),
        "fte_from_fp": round(fp_fte, 2),
        "fte_from_commits": round(commit_fte, 2),
        "fte_from_nnm": round(nnm_fte, 2),
        "fte_blended": round(blended, 2),
        "fte_upper_incl_commits": round(upper, 2),
        "range_low": round(min(fp_fte, nnm_fte), 2),
        "range_high": round(upper, 2),
        "implied_team_monthly_cost_usd": round(team_cost, 0),
        "api_eq_roi_multiple": api_roi,
        "cash_roi_multiple": round(cash_roi, 1),
        "cash_subscription_assumed_usd": cash,
        "assumptions": a,
        "method": (
            "conservative FTE = 0.7*(FP/mo / 80) + 0.3*(NNM/mo / 40); "
            "upper bound also mixes commits/mo / 120 (AI commits are finer-grained than human norms); "
            "senior fully loaded $200k/yr; cash sub mid-estimate $1250/mo unless VELOCITY_CASH_USD_MONTH set"
        ),
    }


def merge_psi_into_metrics(ledger: dict[str, Any]) -> dict[str, Any]:
    """Recompute PSI/COS after ledger is available."""
    metrics = json.loads((cfg.DATA_PROCESSED / "metrics.json").read_text())
    by_month = {e["month"]: e for e in ledger.get("monthly_psi") or []}
    for row in metrics["monthly"]:
        psi_row = by_month.get(row["month"])
        if not psi_row:
            row["psi_source"] = "placeholder"  # published PSI definition needs ledger data
            continue
        row["psi_source"] = "ledger"
        row["psi"] = round(psi_row["psi"], 1)
        row["cos"] = round(row["fp"] + 0.15 * row["nnm"] + 2.0 * row["psi"], 1)
        depth_index = float(row.get("depth_index") or 1.0)
        row["dcos"] = round(row["cos"] * depth_index, 1)
        cost = row["ai_cost_api_eq"]
        tokens = row["ai_tokens_billable"]
        gap = row["cost_logging_gap"]
        row["cos_per_m_tok"] = (
            round(row["cos"] / (tokens / 1_000_000), 2)
            if tokens >= cfg.MIN_TOKENS_FOR_RATIO and not gap
            else None
        )
        row["cos_per_k_usd"] = (
            round(row["cos"] / (cost / 1000), 2) if cost >= 1 and not gap else None
        )
        row["dcos_per_m_tok"] = (
            round(row["dcos"] / (tokens / 1_000_000), 2)
            if tokens >= cfg.MIN_TOKENS_FOR_RATIO and not gap
            else None
        )
        row["dcos_per_k_usd"] = (
            round(row["dcos"] / (cost / 1000), 2) if cost >= 1 and not gap else None
        )
    metrics["human_equivalent"] = estimate_human_equivalent(metrics["monthly"])
    metrics["effectiveness_index"] = _compute_ei(metrics["monthly"])
    metrics["generated_at"] = datetime.now(timezone.utc).isoformat()
    metrics["methodology_version"] = "0.1"
    metrics["product"] = "AI-Native Engineering Scorecard"
    (cfg.DATA_PROCESSED / "metrics.json").write_text(json.dumps(metrics, indent=2, default=_ser))
    return metrics


def _ser(obj: Any) -> Any:
    if isinstance(obj, set):
        return sorted(obj)
    raise TypeError(type(obj))
