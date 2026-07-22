"""Chart generation for private + public dashboards."""
from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from velocity import config as cfg


def _save(fig: plt.Figure, name: str) -> tuple[Path, str]:
    cfg.OUT_CHARTS.mkdir(parents=True, exist_ok=True)
    path = cfg.OUT_CHARTS / name
    fig.savefig(path, dpi=140, bbox_inches="tight", facecolor=fig.get_facecolor())
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=140, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return path, b64


def _style(ax, title: str) -> None:
    ax.set_title(title, fontsize=12, pad=10, color="#e8e6e3")
    ax.set_facecolor("#161616")
    ax.tick_params(colors="#a8a29e")
    ax.spines["bottom"].set_color("#44403c")
    ax.spines["left"].set_color("#44403c")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="#292524", linewidth=0.8)


def generate_all_charts(metrics: dict[str, Any], public: bool = False) -> dict[str, str]:
    """Return map of chart_id -> base64 PNG."""
    daily = metrics["daily"]
    monthly = metrics["monthly"]
    charts: dict[str, str] = {}

    # 1) Commits per day
    fig, ax = plt.subplots(figsize=(10, 3.2))
    fig.patch.set_facecolor("#0c0c0c")
    dates = [d["date"] for d in daily]
    commits = [d["commits"] for d in daily]
    ax.fill_between(range(len(dates)), commits, color="#38bdf8", alpha=0.35)
    ax.plot(range(len(dates)), commits, color="#38bdf8", linewidth=1.0)
    step = max(len(dates) // 8, 1)
    ax.set_xticks(range(0, len(dates), step))
    ax.set_xticklabels([dates[i][5:] for i in range(0, len(dates), step)], rotation=0)
    _style(ax, "Commits / day" + (" (anonymized portfolio)" if public else ""))
    ax.set_ylabel("Commits", color="#a8a29e")
    _, b64 = _save(fig, "commits_daily.png")
    charts["commits_daily"] = b64

    # 2) Monthly consistency (active days + commits)
    fig, ax1 = plt.subplots(figsize=(9, 3.4))
    fig.patch.set_facecolor("#0c0c0c")
    months = [m["month"] for m in monthly if m["month"] >= "2025-11"]
    act = [next(x["active_days"] for x in monthly if x["month"] == mo) for mo in months]
    com = [next(x["commits"] for x in monthly if x["month"] == mo) for mo in months]
    x = np.arange(len(months))
    ax1.bar(x - 0.2, act, width=0.4, color="#34d399", label="Active days")
    ax2 = ax1.twinx()
    ax2.bar(x + 0.2, com, width=0.4, color="#818cf8", label="Commits")
    ax1.set_xticks(x)
    ax1.set_xticklabels([m[2:] for m in months])
    _style(ax1, "Monthly consistency — active days vs commits")
    ax2.tick_params(colors="#a8a29e")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_color("#44403c")
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, facecolor="#1c1917", labelcolor="#e8e6e3", fontsize=8)
    _, b64 = _save(fig, "monthly_consistency.png")
    charts["monthly_consistency"] = b64

    # 3) LOC add/del monthly
    fig, ax = plt.subplots(figsize=(9, 3.4))
    fig.patch.set_facecolor("#0c0c0c")
    added = [next(x["added"] for x in monthly if x["month"] == mo) / 1000 for mo in months]
    deleted = [next(x["deleted"] for x in monthly if x["month"] == mo) / 1000 for mo in months]
    ax.bar(x - 0.2, added, width=0.4, color="#4ade80", label="+LOC (k)")
    ax.bar(x + 0.2, deleted, width=0.4, color="#fb7185", label="-LOC (k)")
    ax.set_xticks(x)
    ax.set_xticklabels([m[2:] for m in months])
    _style(ax, "Lines added / deleted by month (thousands)")
    ax.legend(facecolor="#1c1917", labelcolor="#e8e6e3", fontsize=8)
    _, b64 = _save(fig, "loc_monthly.png")
    charts["loc_monthly"] = b64

    # 4) AI leverage ratios (reliable months only)
    reliable = [
        m
        for m in monthly
        if m.get("cos_per_k_usd") is not None and not m.get("cost_logging_gap")
    ]
    if reliable:
        fig, ax = plt.subplots(figsize=(9, 3.6))
        fig.patch.set_facecolor("#0c0c0c")
        rm = [m["month"][2:] for m in reliable]
        cos_k = [m["cos_per_k_usd"] for m in reliable]
        cos_t = [m["cos_per_m_tok"] or 0 for m in reliable]
        xr = np.arange(len(rm))
        ax.plot(xr, cos_k, marker="o", color="#fbbf24", linewidth=2, label="COS / $1k API-eq")
        ax2 = ax.twinx()
        ax2.plot(xr, cos_t, marker="s", color="#22d3ee", linewidth=2, label="COS / 1M tokens")
        ax.set_xticks(xr)
        ax.set_xticklabels(rm)
        _style(ax, "AI leverage ratio — output per $ and per million tokens")
        ax2.tick_params(colors="#a8a29e")
        ax2.spines["top"].set_visible(False)
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, facecolor="#1c1917", labelcolor="#e8e6e3", fontsize=8)
        _, b64 = _save(fig, "leverage_ratio.png")
        charts["leverage_ratio"] = b64

    # 5) Repos touched monthly
    fig, ax = plt.subplots(figsize=(9, 3.0))
    fig.patch.set_facecolor("#0c0c0c")
    repos = [next(x["repos_touched"] for x in monthly if x["month"] == mo) for mo in months]
    ax.bar(x, repos, color="#c084fc", width=0.6)
    ax.set_xticks(x)
    ax.set_xticklabels([m[2:] for m in months])
    _style(ax, "Repos touched / month")
    _, b64 = _save(fig, "repos_monthly.png")
    charts["repos_monthly"] = b64

    # 6) Capability frontier — depth index vs spend (not classic Jevons alone)
    if reliable:
        fig, ax = plt.subplots(figsize=(9, 3.6))
        fig.patch.set_facecolor("#0c0c0c")
        # Prefer full monthly depth series when available
        depth_months = [m for m in monthly if m["month"] >= "2025-11" and m.get("depth_index")]
        if depth_months:
            xd = np.arange(len(depth_months))
            depths = [m["depth_index"] for m in depth_months]
            ax.plot(xd, depths, marker="o", color="#a3e635", linewidth=2.2, label="Project Depth Index")
            ax.set_xticks(xd)
            ax.set_xticklabels([m["month"][2:] for m in depth_months])
            costs = [m["ai_cost_api_eq"] for m in depth_months]
            ax2 = ax.twinx()
            ax2.bar(xd, costs, color="#f97316", alpha=0.35, label="API-eq $ spend")
            _style(ax, "Capability frontier — systems get deeper; spend follows difficulty")
            ax2.tick_params(colors="#a8a29e")
            lines1, labels1 = ax.get_legend_handles_labels()
            lines2, labels2 = ax2.get_legend_handles_labels()
            ax.legend(
                lines1 + lines2,
                labels1 + labels2,
                facecolor="#1c1917",
                labelcolor="#e8e6e3",
                fontsize=8,
            )
            _, b64 = _save(fig, "jevons.png")  # keep filename for renderer compat
            charts["jevons"] = b64
            charts["depth"] = b64

        # Depth-adjusted vs raw leverage
        fig, ax = plt.subplots(figsize=(9, 3.6))
        fig.patch.set_facecolor("#0c0c0c")
        rm = [m["month"][2:] for m in reliable]
        cos_k = [m["cos_per_k_usd"] for m in reliable]
        dcos_k = [m.get("dcos_per_k_usd") or 0 for m in reliable]
        xr = np.arange(len(rm))
        ax.plot(xr, cos_k, marker="o", color="#fbbf24", linewidth=2, label="COS / $1k (raw)")
        ax.plot(xr, dcos_k, marker="s", color="#a3e635", linewidth=2, label="DCOS / $1k (depth-adjusted)")
        ax.set_xticks(xr)
        ax.set_xticklabels(rm)
        _style(ax, "Raw vs depth-adjusted leverage — harder systems credit more output")
        ax.legend(facecolor="#1c1917", labelcolor="#e8e6e3", fontsize=8)
        _, b64 = _save(fig, "depth_leverage.png")
        charts["depth_leverage"] = b64

    return charts
