"""AI-Native Engineering Effectiveness Index (0–100)."""
from __future__ import annotations

import math
from typing import Any


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _days_in_month(month: str) -> int:
    from datetime import datetime

    y, m = map(int, month.split("-"))
    if m == 12:
        nxt = datetime(y + 1, 1, 1)
    else:
        nxt = datetime(y, m + 1, 1)
    return (nxt - datetime(y, m, 1)).days


def compute_effectiveness_index(
    months: list[dict[str, Any]],
    *,
    window: int = 3,
) -> dict[str, Any]:
    """
    Transparent 0–100 score for the last `window` months.

    EI = 100 * (
        0.35 * depth_growth_norm
      + 0.30 * leverage_norm
      + 0.20 * shipping_norm
      + 0.15 * consistency_norm
    )
    """
    weights = {
        "depth_growth": 0.35,
        "leverage": 0.30,
        "shipping": 0.20,
        "consistency": 0.15,
    }
    refs = {
        "pdi_ref": 16.0,  # multi-system production depth stretch target
        "dcos_per_k_ref": 8000.0,  # exceptional depth-adjusted leverage
        "cos_ref": 1200.0,  # very high shipping quarter
    }

    if not months:
        return {"error": "no months", "weights": weights, "references": refs}

    recent = months[-window:]
    usable = [m for m in recent if not m.get("cost_logging_gap")]

    # Depth: prefer latest available PDI in window
    pdis = [float(m.get("depth_index") or 0) for m in recent if m.get("depth_index")]
    pdi_latest = pdis[-1] if pdis else 1.0
    depth_growth_norm = _clip01(math.log1p(pdi_latest) / math.log1p(refs["pdi_ref"]))

    # Leverage: mean DCOS/$1k if present else COS/$1k
    lev_vals = []
    for m in usable:
        v = m.get("dcos_per_k_usd")
        if v is None:
            v = m.get("cos_per_k_usd")
        if v is not None:
            lev_vals.append(float(v))
    mean_lev = sum(lev_vals) / len(lev_vals) if lev_vals else 0.0
    leverage_norm = _clip01(math.log1p(mean_lev) / math.log1p(refs["dcos_per_k_ref"]))

    # Shipping: mean COS
    cos_vals = [float(m.get("cos") or 0) for m in recent]
    mean_cos = sum(cos_vals) / len(cos_vals) if cos_vals else 0.0
    shipping_norm = _clip01(mean_cos / refs["cos_ref"])

    # Consistency: active days / calendar days
    cons_vals = []
    for m in recent:
        dim = _days_in_month(m["month"])
        cons_vals.append(float(m.get("active_days") or 0) / max(dim, 1))
    mean_cons = sum(cons_vals) / len(cons_vals) if cons_vals else 0.0
    consistency_norm = _clip01(mean_cons)

    ei = 100.0 * (
        weights["depth_growth"] * depth_growth_norm
        + weights["leverage"] * leverage_norm
        + weights["shipping"] * shipping_norm
        + weights["consistency"] * consistency_norm
    )

    return {
        "score": round(ei, 1),
        "window_months": [m["month"] for m in recent],
        "components": {
            "depth_growth_norm": round(depth_growth_norm, 3),
            "leverage_norm": round(leverage_norm, 3),
            "shipping_norm": round(shipping_norm, 3),
            "consistency_norm": round(consistency_norm, 3),
            "pdi_latest": round(pdi_latest, 3),
            "mean_dcos_or_cos_per_k": round(mean_lev, 2),
            "mean_cos": round(mean_cos, 1),
            "mean_active_day_fraction": round(mean_cons, 3),
        },
        "weights": weights,
        "references": refs,
        "method": (
            "EI = 100 * (0.35*depth + 0.30*leverage + 0.20*shipping + 0.15*consistency); "
            "see METHODOLOGY.md §4. Fork weights must be disclosed when publishing scores."
        ),
        "methodology_version": "0.1",
    }
