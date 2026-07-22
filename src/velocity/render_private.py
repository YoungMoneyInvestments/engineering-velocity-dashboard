"""Private HTML dashboard renderer."""
from __future__ import annotations

import html
import json
from datetime import datetime
from typing import Any

from velocity import config as cfg


def render_private(
    metrics: dict[str, Any],
    ledger: dict[str, Any],
    charts: dict[str, str],
) -> str:
    human = metrics["human_equivalent"]
    cons = metrics["consistency"]
    monthly = metrics["monthly"]
    defs = metrics["definitions"]
    depth = metrics.get("depth") or {}
    depth_sum = depth.get("summary") or {}
    ei = metrics.get("effectiveness_index") or {}

    def img(key: str) -> str:
        if key not in charts:
            return ""
        return f'<img class="chart" alt="{key}" src="data:image/png;base64,{charts[key]}" />'

    api_roi = human.get("api_eq_roi_multiple")
    api_roi_txt = f"~{api_roi}×" if api_roi is not None else "n/a (no metered cost data)"
    cash_roi = human.get("cash_roi_multiple")
    cash_roi_txt = f"~{cash_roi}×" if cash_roi is not None else "n/a"

    rows = []
    for m in monthly:
        if m["month"] < cfg.BASELINE_MONTH:
            continue
        gap = " ⚠" if m.get("cost_logging_gap") else ""
        rows.append(
            "<tr>"
            f"<td>{m['month']}</td>"
            f"<td>{m['commits']:,}</td>"
            f"<td>{m['active_days']}</td>"
            f"<td>{m.get('depth_index', '—')}</td>"
            f"<td>{m['repos_touched']}</td>"
            f"<td>{m['fp']}</td>"
            f"<td>{m['nnm']}</td>"
            f"<td>{m['psi']}</td>"
            f"<td>{m['cos']}</td>"
            f"<td>{m.get('dcos', '—')}</td>"
            f"<td>${m['ai_cost_api_eq']:,.0f}{gap}</td>"
            f"<td>{m['cos_per_k_usd'] if m['cos_per_k_usd'] is not None else '—'}</td>"
            f"<td>{m['dcos_per_k_usd'] if m.get('dcos_per_k_usd') is not None else '—'}</td>"
            "</tr>"
        )

    ledger_rows = []
    for e in ledger.get("major_outcomes") or []:
        if e["date"] < f"{cfg.BASELINE_MONTH}-01":
            continue
        ledger_rows.append(
            "<tr>"
            f"<td>{html.escape(e['date'])}</td>"
            f"<td>{html.escape(e['kind'])}</td>"
            f"<td>{html.escape(e['repo'])}</td>"
            f"<td>{html.escape(e['title'])}</td>"
            f"<td><code>{html.escape(str(e.get('commit_ref','')))}</code></td>"
            "</tr>"
        )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Engineering Velocity — Private</title>
<style>
  :root {{
    --bg: #0c0c0c; --panel: #161616; --text: #e8e6e3; --muted: #a8a29e;
    --accent: #38bdf8; --good: #34d399; --warn: #fbbf24; --bad: #fb7185;
    --line: #292524;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
    background: radial-gradient(1200px 600px at 10% -10%, #1e293b 0%, var(--bg) 55%);
    color: var(--text); line-height: 1.45;
  }}
  header {{
    padding: 2.2rem 2rem 1rem; border-bottom: 1px solid var(--line);
  }}
  header h1 {{ margin: 0 0 .35rem; font-size: 1.75rem; letter-spacing: -0.02em; }}
  header p {{ margin: 0; color: var(--muted); max-width: 70ch; }}
  main {{ padding: 1.25rem 2rem 3rem; display: grid; gap: 1.25rem; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.9rem; }}
  .card {{
    background: var(--panel); border: 1px solid var(--line); border-radius: 14px;
    padding: 1rem 1.1rem;
  }}
  .card .label {{ color: var(--muted); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.06em; }}
  .card .value {{ font-size: 1.55rem; font-weight: 650; margin-top: 0.25rem; }}
  .card .sub {{ color: var(--muted); font-size: 0.85rem; margin-top: 0.2rem; }}
  section h2 {{ margin: 0 0 0.75rem; font-size: 1.15rem; }}
  .chart {{ width: 100%; height: auto; border-radius: 10px; border: 1px solid var(--line); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; }}
  th, td {{ padding: 0.45rem 0.5rem; border-bottom: 1px solid var(--line); text-align: right; }}
  th:first-child, td:first-child, td:nth-child(2), td:nth-child(3), td:nth-child(4) {{ text-align: left; }}
  th {{ color: var(--muted); font-weight: 560; }}
  code {{ font-family: "IBM Plex Mono", ui-monospace, monospace; font-size: 0.8rem; color: #cbd5e1; }}
  .prose {{ color: var(--muted); max-width: 85ch; }}
  .prose strong {{ color: var(--text); }}
  .two {{ display: grid; grid-template-columns: 1.2fr 1fr; gap: 1rem; }}
  @media (max-width: 980px) {{
    .grid {{ grid-template-columns: 1fr 1fr; }}
    .two {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<header>
  <h1>AI-Native Engineering Scorecard</h1>
  <p>Private · Methodology v{html.escape(str(metrics.get('methodology_version','0.1')))} ·
     Generated {html.escape(metrics.get('generated_at',''))} ·
     Window {html.escape(str(cons.get('date_start')))} → {html.escape(str(cons.get('date_end')))} ·
     {cons.get('total_commits',0):,} commits across {cons.get('total_active_days',0)} active days.</p>
</header>
<main>
  <div class="grid">
    <div class="card"><div class="label">Effectiveness Index</div>
      <div class="value">{ei.get('score', '—')}</div>
      <div class="sub">0–100 · {', '.join(ei.get('window_months') or [])} · see METHODOLOGY.md</div></div>
    <div class="card"><div class="label">Project Depth Index</div>
      <div class="value">{depth_sum.get('latest_depth_index', '—')}×</div>
      <div class="sub">vs {depth_sum.get('baseline_month','baseline')} · {depth_sum.get('depth_multiple_vs_baseline')}× deeper</div></div>
    <div class="card"><div class="label">Peak DCOS / $1k</div>
      <div class="value">{_peak_leverage(monthly, 'dcos_per_k_usd')}</div>
      <div class="sub">Depth-adjusted leverage (raw peak {_peak_leverage(monthly, 'cos_per_k_usd')})</div></div>
    <div class="card"><div class="label">Human-equivalent FTE</div>
      <div class="value">{human.get('fte_blended','—')}</div>
      <div class="sub">Range {human.get('range_low')}–{human.get('range_high')} · {', '.join(human.get('quarter_months') or [])}</div></div>
  </div>

  <section class="card">
    <h2>Daily &amp; monthly velocity</h2>
    {img('commits_daily')}
    <div class="two" style="margin-top:1rem">
      <div>{img('monthly_consistency')}</div>
      <div>{img('repos_monthly')}</div>
    </div>
    <div style="margin-top:1rem">{img('loc_monthly')}</div>
  </section>

  <section class="card">
    <h2>AI leverage + project depth</h2>
    <p class="prose"><strong>Primary frame: capability-frontier expansion</strong> — systems are
    qualitatively deeper than before (tests, CI, multi-surface apps, modular packages), not merely
    higher commit volume. <strong>DCOS = COS × Depth Index</strong>. 
    {html.escape(str(defs.get('PDI') or ''))}</p>
    {img('leverage_ratio')}
    {img('jevons')}
    {img('depth_leverage')}
    <div style="overflow:auto; margin-top:1rem">
      <table>
        <thead><tr>
          <th>Month</th><th>Commits</th><th>Active days</th><th>Depth</th><th>Repos</th>
          <th>FP</th><th>NNM</th><th>PSI</th><th>COS</th><th>DCOS</th>
          <th>API $</th><th>COS/k$</th><th>DCOS/k$</th>
        </tr></thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </div>
  </section>

  <section class="card two">
    <div>
      <h2>Human-equivalent estimate</h2>
      <p class="prose">Blended FTE for {', '.join(human.get('quarter_months') or [])}:
      <strong>{human.get('fte_blended')}</strong> senior engineers.
      FP-based {human.get('fte_from_fp')}, commit-based {human.get('fte_from_commits')},
      NNM-based {human.get('fte_from_nnm')}.</p>
      <p class="prose"><strong>Assumptions:</strong> {html.escape(human.get('method',''))}</p>
      <p class="prose">Implied team monthly cost ~${human.get('implied_team_monthly_cost_usd',0):,.0f}.
      API-eq ROI {api_roi_txt} · cash ROI {cash_roi_txt}.</p>
    </div>
    <div>
      <h2>Capability frontier vs Jevons</h2>
      <p class="prose"><strong>Your critique is correct:</strong> classic Jevons is “cheaper units →
      more of the <em>same</em> work.” That under-describes this portfolio. The stronger signal is
      <em>depth</em>: Project Depth Index is <strong>{depth_sum.get('latest_depth_index')}</strong>
      vs baseline 1.0 ({depth_sum.get('baseline_month')}) — about
      <strong>{depth_sum.get('depth_multiple_vs_baseline')}×</strong> deeper system stock
      (py {depth_sum.get('baseline_py')}→{depth_sum.get('latest_py')},
      tests {depth_sum.get('baseline_tests')}→{depth_sum.get('latest_tests')},
      CI workflows {depth_sum.get('baseline_workflows')}→{depth_sum.get('latest_workflows')}).</p>
      <p class="prose">Jevons still explains <em>why total spend can rise</em> when unit cost falls,
      but the ROI story here is capability unlock: work that previously wasn’t feasible
      (packaged desktop product, notarization/CI, modular execution platform, multi-agent ops).
      Raw COS/$ can fall while DCOS/$ stays healthier — because each unit of shipping is happening
      on a harder substrate.</p>
    </div>
  </section>

  <section class="card">
    <h2>Feature-shipping ledger</h2>
    <p class="prose">Major outcomes tied to repos and commit refs — not lines of code.
    {ledger.get('counts',{}).get('major_outcomes',0)} major rows ·
    {ledger.get('counts',{}).get('release_tags',0)} tags ·
    {ledger.get('counts',{}).get('migrations',0)} migrations.</p>
    <div style="overflow:auto; max-height: 520px">
      <table>
        <thead><tr><th>Date</th><th>Kind</th><th>Repo</th><th>Outcome</th><th>Ref</th></tr></thead>
        <tbody>{''.join(ledger_rows)}</tbody>
      </table>
    </div>
  </section>
</main>
</body>
</html>
"""
    cfg.OUT_PRIVATE.mkdir(parents=True, exist_ok=True)
    path = cfg.OUT_PRIVATE / "dashboard.html"
    path.write_text(page)
    (cfg.OUT_PRIVATE / "metrics_snapshot.json").write_text(json.dumps(metrics, indent=2))
    (cfg.OUT_PRIVATE / "ledger_snapshot.json").write_text(json.dumps(ledger, indent=2))
    return str(path)


def _peak_leverage(monthly: list[dict], key: str) -> str:
    vals = [(m["month"], m.get(key)) for m in monthly if m.get(key) is not None]
    if not vals:
        return "—"
    month, val = max(vals, key=lambda x: x[1])
    return f"{val:g} ({month})"
