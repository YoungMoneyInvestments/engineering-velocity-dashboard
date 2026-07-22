"""Public anonymized one-pager + evidence packet."""
from __future__ import annotations

import html
import json
from typing import Any

from velocity import config as cfg


JEVONS_PUBLIC = """
Classic Jevons Paradox says: when unit cost falls, you do more of the same work, so total
usage rises. That only partially describes AI-augmented engineering. The stronger pattern
here is capability-frontier expansion — systems become qualitatively deeper (tests, CI,
multi-surface products, modular architectures) than were feasible before. Spend can rise
because the work itself got harder, not merely because you repeated cheap tasks. Measure
both raw shipping leverage (COS/$) and depth-adjusted leverage (DCOS/$ = COS × Project
Depth Index). If depth rises faster than raw COS/$ falls, you are buying harder engineering,
not just burning tokens.
""".strip()


CAPABILITY_PUBLIC = """
Project Depth Index tracks stock complexity (source modules, UI surfaces, tests, CI
workflows, test density), indexed to an early baseline. It answers: “how much deeper are
these systems than before?” — independent of commit volume. Depth-adjusted output (DCOS)
multiplies shipping scores by that depth so a feature landed on a production-grade desk
counts more than the same commit pattern on a shallow prototype.
""".strip()


def _fmt(x: Any) -> Any:
    """Display placeholder only for missing data — 0.0 is data."""
    return "—" if x is None else x


def render_public(
    metrics: dict[str, Any],
    ledger: dict[str, Any],
    charts: dict[str, str],
) -> dict[str, str]:
    human = metrics["human_equivalent"]
    monthly = [m for m in metrics["monthly"] if m["month"] >= cfg.BASELINE_MONTH]
    reliable = [m for m in monthly if m.get("cos_per_k_usd") is not None]
    depth = metrics.get("depth") or {}
    depth_sum = depth.get("summary") or {}
    ei = metrics.get("effectiveness_index") or {}

    # Anonymize ledger. Raw commit subjects can leak client/product names, so
    # they are published only with an explicit publish_commit_subjects opt-in;
    # curated_ships (operator-authored) always publish their titles.
    public_ledger = []
    for e in ledger.get("major_outcomes") or []:
        if e["date"] < f"{cfg.BASELINE_MONTH}-01":
            continue
        if e["kind"] == "curated_ship" or cfg.PUBLISH_COMMIT_SUBJECTS:
            title = _anonymize_title(e["title"])
        else:
            title = {
                "release_tag": "Version release",
                "schema_migration": "Schema migration",
            }.get(e["kind"], "Major feature shipped")
        public_ledger.append(
            {
                "date": e["date"][:7],  # month precision for privacy
                "kind": e["kind"],
                "project": e.get("public_repo")
                or cfg.PUBLIC_ALIASES.get(e["repo"], "Project"),
                "outcome": title,
            }
        )

    # Evidence packet (numbers only, no paths/secrets)
    evidence = {
        "title": "AI-Native Engineering Scorecard — Evidence Packet",
        "methodology_version": metrics.get("methodology_version", "0.1"),
        "product": metrics.get("product", "AI-Native Engineering Scorecard"),
        "generated_at": metrics.get("generated_at"),
        "disclaimer": (
            "Anonymized. API-equivalent costs from local session metering (CodeBurn). "
            "Cash subscription costs are modeled, not invoice extracts. "
            "Feature Points use commit-subject heuristics. No source code included. "
            "Methodology: open AI-Native Engineering Scorecard v"
            + str(metrics.get("methodology_version", "0.1"))
        ),
        "effectiveness_index": ei,
        "definitions": metrics["definitions"],
        "consistency": {
            "active_days": metrics["consistency"]["total_active_days"],
            "total_commits": metrics["consistency"]["total_commits"],
            "avg_commits_per_active_day": metrics["consistency"]["avg_commits_per_active_day"],
            "window_start": metrics["consistency"]["date_start"],
            "window_end": metrics["consistency"]["date_end"],
        },
        "monthly": [
            {
                "month": m["month"],
                "commits": m["commits"],
                "active_days": m["active_days"],
                "consistency_pct": m["consistency_pct"],
                "repos_touched": m["repos_touched"],
                "lines_added": m["added"],
                "lines_deleted": m["deleted"],
                "feature_points": m["fp"],
                "net_new_modules": m["nnm"],
                "production_ship_index": m["psi"],
                "composite_output_score": m["cos"],
                "depth_index": m.get("depth_index"),
                "depth_adjusted_output": m.get("dcos"),
                "ai_cost_api_eq_usd": m["ai_cost_api_eq"],
                "ai_tokens_billable": m["ai_tokens_billable"],
                "cos_per_million_tokens": m["cos_per_m_tok"],
                "cos_per_thousand_usd": m["cos_per_k_usd"],
                "dcos_per_million_tokens": m.get("dcos_per_m_tok"),
                "dcos_per_thousand_usd": m.get("dcos_per_k_usd"),
                "oneshot_pct": m.get("oneshot_pct"),
                "cost_logging_gap": m.get("cost_logging_gap"),
                "arch_py": m.get("arch_py"),
                "arch_tests": m.get("arch_tests"),
                "arch_workflows": m.get("arch_workflows"),
                "arch_test_density": m.get("arch_test_density"),
            }
            for m in monthly
        ],
        "project_depth": {
            "baseline_month": depth_sum.get("baseline_month"),
            "latest_month": depth_sum.get("latest_month"),
            "latest_depth_index": depth_sum.get("latest_depth_index"),
            "depth_multiple_vs_baseline": depth_sum.get("depth_multiple_vs_baseline"),
            "baseline_py": depth_sum.get("baseline_py"),
            "latest_py": depth_sum.get("latest_py"),
            "baseline_tests": depth_sum.get("baseline_tests"),
            "latest_tests": depth_sum.get("latest_tests"),
            "baseline_workflows": depth_sum.get("baseline_workflows"),
            "latest_workflows": depth_sum.get("latest_workflows"),
            "definition": depth.get("definition"),
            "framing": metrics.get("definitions", {}).get("framing"),
        },
        "human_equivalent_last_quarter": {
            "months": human.get("quarter_months"),
            "fte_blended": human.get("fte_blended"),
            "fte_range": [human.get("range_low"), human.get("range_high")],
            "components": {
                "fp": human.get("fte_from_fp"),
                "commits": human.get("fte_from_commits"),
                "nnm": human.get("fte_from_nnm"),
            },
            "assumptions": human.get("assumptions"),
            "method": human.get("method"),
            "cash_roi_multiple": human.get("cash_roi_multiple"),
            "api_eq_roi_multiple": human.get("api_eq_roi_multiple"),
        },
        "shipping_ledger_anonymized": public_ledger[:80],
        "jevons_paradox": JEVONS_PUBLIC,
        "capability_frontier": CAPABILITY_PUBLIC,
        "headline_findings": _headlines(reliable, human, depth_sum, ei),
    }

    def img(key: str) -> str:
        if key not in charts:
            return ""
        return f'<img class="chart" alt="{key}" src="data:image/png;base64,{charts[key]}" />'

    leverage_rows = "".join(
        f"<tr><td>{m['month']}</td>"
        f"<td>{m.get('depth_index', '—')}</td>"
        f"<td>{m['cos']}</td><td>{m.get('dcos', '—')}</td>"
        f"<td>${m['ai_cost_api_eq']:,.0f}</td>"
        f"<td>{m['cos_per_k_usd'] if m['cos_per_k_usd'] is not None else '—'}</td>"
        f"<td>{m['dcos_per_k_usd'] if m.get('dcos_per_k_usd') is not None else '—'}</td></tr>"
        for m in reliable
    )

    ship_rows = "".join(
        f"<tr><td>{html.escape(e['date'])}</td><td>{html.escape(e['project'])}</td>"
        f"<td>{html.escape(e['kind'])}</td><td>{html.escape(e['outcome'])}</td></tr>"
        for e in public_ledger[:40]
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>AI Engineering Velocity — One Pager</title>
<style>
  :root {{
    --bg: #0b1020; --panel: #121826; --text: #eef2ff; --muted: #94a3b8;
    --accent: #38bdf8; --line: #1f2937; --good: #34d399;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; color: var(--text);
    font-family: "Source Serif 4", "Iowan Old Style", Georgia, serif;
    background:
      radial-gradient(900px 500px at 85% 0%, #1d4ed855 0%, transparent 55%),
      radial-gradient(700px 400px at 0% 20%, #0ea5e933 0%, transparent 50%),
      var(--bg);
  }}
  .wrap {{ max-width: 980px; margin: 0 auto; padding: 2rem 1.25rem 3rem; }}
  h1 {{
    font-size: clamp(1.8rem, 4vw, 2.6rem); line-height: 1.1; margin: 0 0 0.5rem;
    letter-spacing: -0.03em; font-weight: 700;
  }}
  .eyebrow {{
    font-family: "IBM Plex Sans", system-ui, sans-serif; text-transform: uppercase;
    letter-spacing: 0.14em; font-size: 0.72rem; color: var(--accent); margin-bottom: 0.6rem;
  }}
  .lede {{
    font-size: 1.08rem; color: var(--muted); max-width: 62ch; margin: 0 0 1.4rem;
  }}
  .stats {{
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.8rem; margin: 1.2rem 0 1.6rem;
    font-family: "IBM Plex Sans", system-ui, sans-serif;
  }}
  .stat {{
    background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 1rem;
  }}
  .stat b {{ display: block; font-size: 1.7rem; margin: 0.2rem 0; }}
  .stat span {{ color: var(--muted); font-size: 0.82rem; }}
  h2 {{
    font-size: 1.15rem; margin: 1.6rem 0 0.6rem; font-family: "IBM Plex Sans", system-ui, sans-serif;
  }}
  .panel {{
    background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 1rem;
    margin: 0.8rem 0;
  }}
  .chart {{ width: 100%; height: auto; border-radius: 12px; }}
  p {{ color: #cbd5e1; }}
  table {{
    width: 100%; border-collapse: collapse; font-family: "IBM Plex Sans", system-ui, sans-serif;
    font-size: 0.84rem;
  }}
  th, td {{ padding: 0.4rem 0.45rem; border-bottom: 1px solid var(--line); text-align: left; }}
  th {{ color: var(--muted); font-weight: 600; }}
  .footnote {{ color: var(--muted); font-size: 0.8rem; margin-top: 1.5rem; }}
  @media (max-width: 720px) {{ .stats {{ grid-template-columns: 1fr; }} }}
  @media print {{
    body {{ background: white; color: black; }}
    .panel, .stat {{ break-inside: avoid; border-color: #ddd; background: #fff; }}
    p, .lede, span, th {{ color: #333 !important; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="eyebrow">Open methodology · AI-Native Engineering Scorecard v{html.escape(str(metrics.get('methodology_version','0.1')))}</div>
  <h1>AI-native engineering — measured</h1>
  <p class="lede">
    An open scorecard for shipping rate, system depth, and token/dollar leverage.
    Skill shows up in the curve: raising depth without letting leverage collapse.
  </p>

  <div class="stats">
    <div class="stat"><span>Effectiveness Index (0–100)</span>
      <b>{ei.get('score', '—')}</b>
      <span>{', '.join(ei.get('window_months') or [])} · weights disclosed in methodology</span></div>
    <div class="stat"><span>Project depth vs baseline</span>
      <b>{_fmt(depth_sum.get('latest_depth_index'))}×</b>
      <span>{_fmt(depth_sum.get('depth_multiple_vs_baseline'))}× deeper · {_fmt(depth_sum.get('baseline_month'))}→{_fmt(depth_sum.get('latest_month'))}</span></div>
    <div class="stat"><span>Human-equivalent (model)</span>
      <b>{_fmt(human.get('fte_blended'))} FTE</b>
      <span>Range {_fmt(human.get('range_low'))}–{_fmt(human.get('range_high'))} · depth-adj peak {_peak(reliable, 'dcos_per_k_usd')} DCOS/$1k</span></div>
  </div>

  <div class="panel">
    <h2 style="margin-top:0">Velocity &amp; consistency</h2>
    {img('monthly_consistency')}
    {img('repos_monthly')}
  </div>

  <div class="panel">
    <h2 style="margin-top:0">Leverage — raw vs depth-adjusted</h2>
    {img('leverage_ratio')}
    {img('depth_leverage')}
    <table>
      <thead><tr><th>Month</th><th>Depth</th><th>COS</th><th>DCOS</th><th>API-eq $</th><th>COS/$1k</th><th>DCOS/$1k</th></tr></thead>
      <tbody>{leverage_rows}</tbody>
    </table>
  </div>

  <div class="panel">
    <h2 style="margin-top:0">Capability frontier (primary) · Jevons (secondary)</h2>
    {img('jevons')}
    <p>{html.escape(CAPABILITY_PUBLIC)}</p>
    <p>{html.escape(JEVONS_PUBLIC)}</p>
    <p style="font-family:'IBM Plex Sans',system-ui,sans-serif;font-size:0.9rem;color:#94a3b8">
      Stock evidence: py modules {depth_sum.get('baseline_py')}→{depth_sum.get('latest_py')},
      tests {depth_sum.get('baseline_tests')}→{depth_sum.get('latest_tests')},
      CI workflows {depth_sum.get('baseline_workflows')}→{depth_sum.get('latest_workflows')}.
    </p>
  </div>

  <div class="panel">
    <h2 style="margin-top:0">Shipping ledger (anonymized)</h2>
    <p>Outcomes tied to projects and release events — not lines of code.</p>
    <table>
      <thead><tr><th>Month</th><th>Project</th><th>Kind</th><th>Outcome</th></tr></thead>
      <tbody>{ship_rows}</tbody>
    </table>
  </div>

  <div class="panel">
    <h2 style="margin-top:0">Assumptions behind the FTE estimate</h2>
    <p style="font-family:'IBM Plex Sans',system-ui,sans-serif; font-size:0.92rem">
      {html.escape(human.get('method',''))}
      Senior fully loaded salary modeled at $200k/year. Cash AI subscriptions modeled at
      ~${human.get('cash_subscription_assumed_usd',0):,.0f}/mo (operator-reported stack mid-estimate).
      API-equivalent dollars come from local session metering and overstate cash cost under flat subscriptions.
    </p>
  </div>

  <p class="footnote">
    Evidence packet: <code>evidence_packet.json</code> alongside this page.
    No repository paths, customer data, or source code included.
    Generated for investors, hiring conversations, and AI tooling evaluations.
  </p>
</div>
</body>
</html>
"""
    cfg.OUT_PUBLIC.mkdir(parents=True, exist_ok=True)
    html_path = cfg.OUT_PUBLIC / "one_pager.html"
    json_path = cfg.OUT_PUBLIC / "evidence_packet.json"
    html_path.write_text(page)
    json_path.write_text(json.dumps(evidence, indent=2))
    return {"html": str(html_path), "evidence": str(json_path)}


def _anonymize_title(title: str) -> str:
    out = title
    for a, b in cfg.PUBLIC_TITLE_REPLACEMENTS:
        out = out.replace(a, b)
    return out[:140]


def _peak(rows: list[dict], key: str) -> str:
    if not rows:
        return "—"
    best = max(rows, key=lambda r: r.get(key) or 0)
    val = best.get(key)
    return f"{val:g}" if val is not None else "—"


def _headlines(reliable: list[dict], human: dict, depth_sum: dict, ei: dict | None = None) -> list[str]:
    ei = ei or {}
    out = [f"AI-Native Engineering Scorecard methodology v{ei.get('methodology_version', '0.1')}."]
    if ei.get("score") is not None:
        out.append(
            f"Effectiveness Index: {ei['score']} / 100 "
            f"({', '.join(ei.get('window_months') or [])})."
        )
    if depth_sum.get("latest_depth_index") is not None:
        out.append(
            f"Project Depth Index {depth_sum['latest_depth_index']}× vs baseline "
            f"{_fmt(depth_sum.get('baseline_month'))} "
            f"({_fmt(depth_sum.get('depth_multiple_vs_baseline'))}× deeper systems)."
        )
    if human.get("fte_blended") is not None:
        out.append(
            f"Last-quarter blended human-equivalent: {human['fte_blended']} senior FTE "
            f"(range {_fmt(human.get('range_low'))}–{_fmt(human.get('range_high'))})."
        )
    out.append("Primary framing: capability-frontier expansion; classic Jevons is secondary.")
    if len(reliable) >= 2:
        peak = max(reliable, key=lambda r: r.get("dcos_per_k_usd") or r.get("cos_per_k_usd") or 0)
        peak_val = peak.get("dcos_per_k_usd")
        if peak_val is not None:
            out.append(
                f"Peak depth-adjusted leverage {peak['month']}: "
                f"{peak_val} DCOS per $1k "
                f"(raw COS/$1k {peak.get('cos_per_k_usd')})."
            )
        for a, b in zip(reliable, reliable[1:]):
            if b["ai_cost_api_eq"] > a["ai_cost_api_eq"] and (b.get("cos_per_k_usd") or 0) > (
                a.get("cos_per_k_usd") or 0
            ):
                out.append(
                    f"{b['month']}: spend rose while raw COS/$ improved "
                    f"({a['cos_per_k_usd']} → {b['cos_per_k_usd']})."
                )
                break
    return out
