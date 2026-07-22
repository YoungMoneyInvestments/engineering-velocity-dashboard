"""AI usage collector via CodeBurn CLI."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any

from velocity import config as cfg


def empty_payload() -> dict[str, Any]:
    """Written when codeburn is unavailable — AI metrics render as absent, not crash."""
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "billable_tokens_total": 0,
        "monthly": {},
        "overview": {},
        "models": [],
        "activities": [],
        "daily": [],
    }


def summarize_codeburn(payload: dict[str, Any]) -> dict[str, Any]:
    """Pure transform of a codeburn JSON report into monthly buckets."""
    overview = payload.get("overview") or {}
    tokens = overview.get("tokens") or {}
    billable = int(tokens.get("input", 0)) + int(tokens.get("output", 0)) + int(
        tokens.get("cacheWrite", 0)
    )

    monthly: dict[str, dict[str, Any]] = {}
    for row in payload.get("daily") or []:
        mo = str(row.get("date") or "")[:7]
        if not mo:
            continue
        bucket = monthly.setdefault(
            mo,
            {
                "cost": 0.0,
                "calls": 0,
                "turns": 0,
                "edit_turns": 0,
                "oneshot_turns": 0,
                "days": 0,
            },
        )
        bucket["cost"] += float(row.get("cost") or 0)
        bucket["calls"] += int(row.get("calls") or 0)
        bucket["turns"] += int(row.get("turns") or 0)
        bucket["edit_turns"] += int(row.get("editTurns") or 0)
        bucket["oneshot_turns"] += int(row.get("oneShotTurns") or 0)
        bucket["days"] += 1

    total_cost = sum(v["cost"] for v in monthly.values()) or 1.0
    for _mo, bucket in monthly.items():
        share = bucket["cost"] / total_cost
        bucket["tokens_billable"] = int(share * billable)
        bucket["tokens_all"] = int(share * sum(int(v or 0) for v in tokens.values()))
        if bucket["edit_turns"]:
            bucket["oneshot_pct"] = round(
                100.0 * bucket["oneshot_turns"] / bucket["edit_turns"], 1
            )
        else:
            bucket["oneshot_pct"] = None

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "period": payload.get("period"),
        "period_key": payload.get("periodKey"),
        "overview": overview,
        "billable_token_definition": "input + output + cacheWrite (excludes cacheRead)",
        "billable_tokens_total": billable,
        "monthly": monthly,
        "models": payload.get("models") or [],
        "activities": payload.get("activities") or [],
        "daily": payload.get("daily") or [],
    }


def collect_codeburn() -> dict[str, Any]:
    binary = shutil.which("codeburn")
    if not binary:
        print(
            "WARNING: codeburn not on PATH (npm i -g codeburn) — AI cost/token "
            "metrics will be empty.",
            file=sys.stderr,
        )
        out = empty_payload()
        cfg.DATA_RAW.mkdir(parents=True, exist_ok=True)
        (cfg.DATA_RAW / "codeburn.json").write_text(json.dumps(out, indent=2))
        return out

    proc = subprocess.run(
        [binary, "report", "-p", cfg.CODEBURN_PERIOD, "--format", "json"],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"codeburn failed: {proc.stderr[:500]}")

    out = summarize_codeburn(json.loads(proc.stdout))
    cfg.DATA_RAW.mkdir(parents=True, exist_ok=True)
    (cfg.DATA_RAW / "codeburn.json").write_text(json.dumps(out, indent=2))
    (cfg.DATA_RAW / "codeburn_full.json").write_text(proc.stdout)
    return out
