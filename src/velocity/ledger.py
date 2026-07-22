"""Feature-shipping ledger: major outcomes tied to commits/repos (not LOC)."""
from __future__ import annotations

import json
import re
import subprocess
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from velocity import config as cfg


def _ship_keyword_re() -> re.Pattern[str]:
    # Word-start match so "partnership"/"ownership" don't fire "ship"; short
    # keywords ("ci") additionally require a word end so "circuit" doesn't fire.
    parts = [
        rf"\b{re.escape(k)}\b" if len(k) <= 3 else rf"\b{re.escape(k)}"
        for k in cfg.SHIP_KEYWORDS
    ]
    return re.compile("|".join(parts))


def _tags(repo: Path) -> list[dict[str, str]]:
    try:
        out = subprocess.check_output(
            [
                "git",
                "-C",
                str(repo),
                "tag",
                "-l",
                "--sort=creatordate",
                "--format=%(creatordate:short)\t%(refname:short)\t%(subject)",
            ],
            text=True,
            errors="replace",
            timeout=120,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return []
    rows = []
    for line in out.splitlines():
        parts = line.split("\t", 2)
        if len(parts) < 2:
            continue
        date, tag = parts[0], parts[1]
        subj = parts[2] if len(parts) > 2 else ""
        if date >= cfg.GIT_SINCE[:10]:
            rows.append({"date": date, "tag": tag, "subject": subj})
    return rows


def _migration_adds(repo: Path) -> list[dict[str, str]]:
    try:
        out = subprocess.check_output(
            [
                "git",
                "-C",
                str(repo),
                "log",
                f"--since={cfg.GIT_SINCE}",
                *[f"--author={a}" for a in cfg.AUTHORS],
                "--diff-filter=A",
                "--name-only",
                "--format=COMMIT\t%aI\t%h\t%s",
                "--",
                "*migration*",
                "*alembic*",
            ],
            text=True,
            errors="replace",
            timeout=120,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return []
    rows = []
    cur: dict[str, Any] | None = None
    for line in out.splitlines():
        if line.startswith("COMMIT\t"):
            if cur and cur.get("files"):
                rows.append(cur)
            _, iso, h, subj = line.split("\t", 3)
            cur = {
                "date": iso[:10],
                "month": iso[:7],
                "hash": h,
                "subject": subj,
                "files": [],
            }
            continue
        if cur is not None and line.strip():
            cur["files"].append(line.strip())
    if cur and cur.get("files"):
        rows.append(cur)
    return rows


def _major_feat_commits(repo: Path, limit_scan: int = 5000) -> list[dict[str, str]]:
    try:
        out = subprocess.check_output(
            [
                "git",
                "-C",
                str(repo),
                "log",
                f"--since={cfg.GIT_SINCE}",
                *[f"--author={a}" for a in cfg.AUTHORS],
                "--format=%aI\t%h\t%s",
                f"-n{limit_scan}",
            ],
            text=True,
            errors="replace",
            timeout=120,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
        return []
    rows = []
    kw = _ship_keyword_re()
    for line in out.splitlines():
        parts = line.split("\t", 2)
        if len(parts) < 3:
            continue
        iso, h, subj = parts
        low = subj.lower()
        if not (low.startswith(("feat", "feature", "release")) or kw.search(low)):
            continue
        if len(subj) < 24:
            continue
        rows.append(
            {"date": iso[:10], "month": iso[:7], "hash": h, "subject": subj[:160]}
        )
    return rows


def build_ledger() -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    monthly_counts: dict[str, dict[str, int]] = defaultdict(
        lambda: {"tags": 0, "migrations": 0, "major_feats": 0, "ci_delta": 0}
    )

    arch = json.loads((cfg.DATA_RAW / "architecture.json").read_text())
    for month, delta in (arch.get("deltas") or {}).items():
        monthly_counts[month]["ci_delta"] = max(0, int(delta.get("workflows") or 0))

    for name in cfg.CORE_REPOS:
        path = cfg.REPOS[name]
        if not (path / ".git").exists():
            continue

        for t in _tags(path):
            entries.append(
                {
                    "kind": "release_tag",
                    "date": t["date"],
                    "month": t["date"][:7],
                    "repo": name,
                    "public_repo": cfg.PUBLIC_ALIASES.get(name, "Project"),
                    "title": t["tag"],
                    "detail": t.get("subject") or "",
                    "commit_ref": t["tag"],
                }
            )
            monthly_counts[t["date"][:7]]["tags"] += 1

        for m in _migration_adds(path):
            entries.append(
                {
                    "kind": "schema_migration",
                    "date": m["date"],
                    "month": m["month"],
                    "repo": name,
                    "public_repo": cfg.PUBLIC_ALIASES.get(name, "Project"),
                    "title": m["subject"][:120],
                    "detail": f"{len(m['files'])} migration file(s)",
                    "commit_ref": m["hash"],
                }
            )
            monthly_counts[m["month"]]["migrations"] += 1

        feats = _major_feat_commits(path)
        by_mo: dict[str, list] = defaultdict(list)
        for f in feats:
            by_mo[f["month"]].append(f)
        for mo, items in by_mo.items():
            items.sort(key=lambda x: len(x["subject"]), reverse=True)
            for f in items[:8]:
                entries.append(
                    {
                        "kind": "major_feature",
                        "date": f["date"],
                        "month": f["month"],
                        "repo": name,
                        "public_repo": cfg.PUBLIC_ALIASES.get(name, "Project"),
                        "title": f["subject"],
                        "detail": "",
                        "commit_ref": f["hash"],
                    }
                )
                monthly_counts[mo]["major_feats"] += 1

    for ship in cfg.CURATED_SHIPS:
        repo = str(ship.get("repo") or "")
        date = str(ship.get("date") or "")[:10]
        if not date:
            continue
        entries.append(
            {
                "kind": "curated_ship",
                "date": date,
                "month": date[:7],
                "repo": repo,
                "public_repo": cfg.PUBLIC_ALIASES.get(repo, "Project"),
                "title": str(ship.get("title") or "Ship event"),
                "detail": ship.get("detail") or "",
                "commit_ref": ship.get("commit_ref") or "",
            }
        )

    entries.sort(key=lambda e: (e["date"], e["repo"], e["kind"]))

    feat_by_month: dict[str, int] = {}
    git = json.loads((cfg.DATA_RAW / "git_commits.json").read_text())
    for day, vals in git.get("core_daily", {}).items():
        mo = day[:7]
        feat_by_month[mo] = feat_by_month.get(mo, 0) + int(vals.get("feat", 0))

    monthly_psi = []
    for month in sorted(monthly_counts):
        c = monthly_counts[month]
        feat = feat_by_month.get(month, 0)
        psi = (
            3.0 * c["tags"]
            + 1.0 * c["ci_delta"]
            + 0.25 * c["migrations"]
            + 0.1 * feat
        )
        monthly_psi.append(
            {
                "month": month,
                "tags": c["tags"],
                "migrations": c["migrations"],
                "major_feats_sampled": c["major_feats"],
                "ci_delta": c["ci_delta"],
                "feat": feat,
                "psi": round(psi, 2),
            }
        )

    major = [
        e
        for e in entries
        if e["kind"] in ("curated_ship", "release_tag")
        or (e["kind"] == "major_feature" and _is_major_title(e["title"]))
    ]
    major = sorted(major, key=lambda e: e["date"])

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "entries": entries,
        "major_outcomes": major,
        "monthly_psi": monthly_psi,
        "counts": {
            "total_entries": len(entries),
            "major_outcomes": len(major),
            "release_tags": sum(1 for e in entries if e["kind"] == "release_tag"),
            "migrations": sum(1 for e in entries if e["kind"] == "schema_migration"),
        },
    }
    cfg.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    (cfg.DATA_PROCESSED / "shipping_ledger.json").write_text(json.dumps(payload, indent=2))
    return payload


def _is_major_title(title: str) -> bool:
    return bool(_ship_keyword_re().search(title.lower()))
