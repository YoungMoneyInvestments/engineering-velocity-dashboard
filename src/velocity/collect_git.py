"""Git history collectors — daily and monthly velocity."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from velocity import config as cfg


# Imperative verbs that open a feat/test/docs subject, in any tense.
_VERB = r"(add(s|ed)?|implement(s|ed)?|creat(e|es|ed))"


def classify(subject: str) -> str:
    m = (subject or "").lower().strip()
    # Order matters: specific categories before the generic feat-verb catch-all.
    if m.startswith(("revert", "style", "chore", "ci", "build:", "release", "bump", "merge")):
        return "chore"
    if m.startswith(("docs", "doc:", "readme")) or re.match(
        rf"^{_VERB}\b[^,;]*\b(docs?|documentation|readme|changelog)\b", m
    ):
        return "docs"
    if "refactor" in m[:60] or m.startswith(("perf", "clean")):
        return "refactor"
    if re.match(r"^test(s|ing)?\b", m) or re.match(rf"^{_VERB}\b[^,;]*\btests?\b", m):
        return "test"
    if re.match(r"^(fix|bug|hotfix|security)\b", m) or re.search(r"\bfix(es|ed)?\b", m[:50]):
        return "fix"
    if m.startswith(("feat", "feature")) or re.match(rf"^{_VERB}\b", m):
        return "feat"
    return "other"


def _git_log(repo: Path) -> str:
    return subprocess.check_output(
        [
            "git",
            "-C",
            str(repo),
            "log",
            f"--since={cfg.GIT_SINCE}",
            *[f"--author={a}" for a in cfg.AUTHORS],
            "--shortstat",
            "--format=COMMIT\t%aI\t%an\t%s",
        ],
        text=True,
        errors="replace",
        timeout=120,
    )


def collect_commits() -> dict[str, Any]:
    daily: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "commits": 0,
            "added": 0,
            "deleted": 0,
            "files": 0,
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
    core_daily: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "commits": 0,
            "added": 0,
            "deleted": 0,
            "feat": 0,
            "fix": 0,
            "refactor": 0,
            "test": 0,
            "docs": 0,
            "chore": 0,
            "other": 0,
        }
    )

    scanned = []
    for name, path in cfg.REPOS.items():
        if not (path / ".git").exists():
            continue
        try:
            out = _git_log(path)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
            print(f"WARNING: git log failed for '{name}': {exc}", file=sys.stderr)
            continue
        scanned.append(name)

        cur: dict[str, Any] | None = None
        for line in out.splitlines():
            if line.startswith("COMMIT\t"):
                if cur:
                    _flush(daily, core_daily, name, cur)
                parts = line.split("\t", 3)
                if len(parts) < 4:
                    cur = None
                    continue
                _, iso, _author, subj = parts
                try:
                    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
                except ValueError:
                    cur = None
                    continue
                cur = {
                    "day": dt.strftime("%Y-%m-%d"),
                    "month": dt.strftime("%Y-%m"),
                    "cat": classify(subj),
                    "subj": subj,
                    "added": 0,
                    "deleted": 0,
                    "files": 0,
                }
                continue
            if cur is None:
                continue
            mf = re.search(r"(\d+) files? changed", line)
            ma = re.search(r"(\d+) insertions?", line)
            md = re.search(r"(\d+) deletions?", line)
            if mf:
                cur["files"] = int(mf.group(1))
            if ma:
                cur["added"] = int(ma.group(1))
            if md:
                cur["deleted"] = int(md.group(1))
        if cur:
            _flush(daily, core_daily, name, cur)

    daily_out = []
    for day in sorted(daily):
        d = daily[day]
        daily_out.append(
            {
                "date": day,
                "month": day[:7],
                "commits": d["commits"],
                "added": d["added"],
                "deleted": d["deleted"],
                "net": d["added"] - d["deleted"],
                "files": d["files"],
                "repos_touched": sorted(d["repos"]),
                "repo_count": len(d["repos"]),
                "feat": d["feat"],
                "fix": d["fix"],
                "refactor": d["refactor"],
                "test": d["test"],
                "docs": d["docs"],
                "chore": d["chore"],
                "other": d["other"],
            }
        )

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "since": cfg.GIT_SINCE,
        "authors_filter": list(cfg.AUTHORS),
        "repos_scanned": scanned,
        "core_repos": list(cfg.CORE_REPOS),
        "daily": daily_out,
        "core_daily": {day: dict(vals) for day, vals in sorted(core_daily.items())},
    }
    cfg.DATA_RAW.mkdir(parents=True, exist_ok=True)
    (cfg.DATA_RAW / "git_commits.json").write_text(
        json.dumps(payload, indent=2, default=_json_default)
    )
    return payload


def _flush(daily, core_daily, name: str, cur: dict[str, Any]) -> None:
    day = cur["day"]
    d = daily[day]
    d["commits"] += 1
    d["added"] += cur["added"]
    d["deleted"] += cur["deleted"]
    d["files"] += cur["files"]
    d["repos"].add(name)
    d[cur["cat"]] += 1

    if name in cfg.CORE_REPOS:
        c = core_daily[day]
        c["commits"] += 1
        c["added"] += cur["added"]
        c["deleted"] += cur["deleted"]
        c[cur["cat"]] += 1


def _json_default(obj: Any) -> Any:
    if isinstance(obj, set):
        return sorted(obj)
    raise TypeError(type(obj))


def feature_points_for_counts(counts: dict[str, int]) -> float:
    return sum(float(counts.get(k) or 0) * w for k, w in cfg.FP_WEIGHTS.items())
