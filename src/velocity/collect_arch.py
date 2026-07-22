"""Architecture snapshots for Net New Modules (NNM)."""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from velocity import config as cfg

_TEST_FILE = re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.(py|ts|tsx|js|go|rs)$|(^|/)tests?/[^/]*\.(py|ts|tsx|js|go|rs)$")

PATTERNS: dict[str, Callable[[str], bool]] = {
    "py": lambda f: f.endswith(".py"),
    "ts_tsx": lambda f: f.endswith((".ts", ".tsx")),
    "tests": lambda f: bool(_TEST_FILE.search(f)),
    "workflows": lambda f: f.startswith(".github/workflows/")
    and f.endswith((".yml", ".yaml")),
    "docs": lambda f: f.endswith(".md"),
    "total_files": lambda _f: True,
}


def _month_end_commits(repo: Path, since: str) -> dict[str, str]:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo), "log", f"--since={since}", "--format=%H %aI", "--reverse"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=120,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return {}
    last: dict[str, str] = {}
    for line in out.splitlines():
        h, iso = line.split(" ", 1)
        last[iso[:7]] = h
    return last


def _counts_at(repo: Path, ref: str) -> dict[str, int] | None:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", ref],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        return None
    files = out.splitlines()
    return {name: sum(1 for f in files if pred(f)) for name, pred in PATTERNS.items()}


def collect_architecture() -> dict[str, Any]:
    series: dict[str, dict[str, dict[str, int]]] = {}
    for name in cfg.ARCH_REPOS:
        path = cfg.REPOS[name]
        if not (path / ".git").exists():
            continue
        ends = _month_end_commits(path, cfg.GIT_SINCE)
        series[name] = {}
        for month, ref in ends.items():
            c = _counts_at(path, ref)
            if c:
                series[name][month] = c

    months = sorted({m for s in series.values() for m in s})
    deltas: dict[str, dict[str, int]] = {}
    prev_totals: dict[str, int] | None = None
    for month in months:
        totals = {k: 0 for k in PATTERNS}
        for name in series:
            snap = series[name].get(month)
            if not snap:
                earlier = sorted(m for m in series[name] if m <= month)
                if earlier:
                    snap = series[name][earlier[-1]]
                else:
                    continue
            for k, v in snap.items():
                totals[k] += v
        if prev_totals is None:
            deltas[month] = {k: 0 for k in PATTERNS}
        else:
            deltas[month] = {k: totals[k] - prev_totals[k] for k in PATTERNS}
        prev_totals = totals

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "series": series,
        "deltas": deltas,
    }
    cfg.DATA_RAW.mkdir(parents=True, exist_ok=True)
    (cfg.DATA_RAW / "architecture.json").write_text(json.dumps(payload, indent=2))
    return payload
