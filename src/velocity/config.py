"""Load operator config from YAML (no hardcoded personal paths)."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

# Workspace root = the directory holding config.yaml (set by load_config).
# Falls back to the source checkout for the PYTHONPATH=src workflow; a
# pip-installed console script must never write into site-packages.
ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
OUT_PRIVATE = ROOT / "output" / "private"
OUT_PUBLIC = ROOT / "output" / "public"
OUT_CHARTS = ROOT / "output" / "charts"


def _set_workspace(root: Path) -> None:
    global ROOT, DATA_RAW, DATA_PROCESSED, OUT_PRIVATE, OUT_PUBLIC, OUT_CHARTS
    ROOT = root
    DATA_RAW = root / "data" / "raw"
    DATA_PROCESSED = root / "data" / "processed"
    OUT_PRIVATE = root / "output" / "private"
    OUT_PUBLIC = root / "output" / "public"
    OUT_CHARTS = root / "output" / "charts"

FP_WEIGHTS = {
    "feat": 1.0,
    "refactor": 0.75,
    "test": 0.5,
    "fix": 0.35,
    "docs": 0.2,
    "chore": 0.05,
    "other": 0.05,
}

HUMAN_ASSUMPTIONS = {
    "senior_fully_loaded_usd_year": 200_000,
    "senior_eng_hours_per_month": 140,
    "senior_meaningful_fp_per_month": 80.0,
    "senior_commits_per_month": 120.0,
    "senior_nnm_per_month": 40.0,
    "cash_subscription_usd_month": 1_250.0,
}

# Commit-subject vocabulary marking "production ship" events (ledger + major filter).
SHIP_KEYWORDS = (
    "ship",
    "release",
    "launch",
    "notar",
    "stripe",
    "oauth",
    "package",
    "modular",
    "ci",
    "workflow",
    "patent",
    "guardian",
    "proposal",
    "desktop",
    "tauri",
    "deploy",
    "production",
)

# Populated by load_config()
REPOS: dict[str, Path] = {}
CORE_REPOS: tuple[str, ...] = ()
ARCH_REPOS: tuple[str, ...] = ()
PUBLIC_ALIASES: dict[str, str] = {}
PUBLIC_TITLE_REPLACEMENTS: list[tuple[str, str]] = []
CURATED_SHIPS: list[dict[str, Any]] = []
AUTHORS: tuple[str, ...] = ()
PUBLISH_COMMIT_SUBJECTS = False
MIN_TOKENS_FOR_RATIO = 1_000_000
# Flag a month as "cost logging gap" when cost < $a but commits > b (metering
# clearly missed sessions). Tune per operator volume via cost_gap_rules.
COST_GAP_RULES: list[tuple[float, int]] = [(100.0, 400), (200.0, 2000)]
EFFECTIVENESS: dict[str, Any] = {}
GIT_SINCE = "2025-07-01"
CODEBURN_PERIOD = "all"
BASELINE_MONTH = "2025-11"


def _resolve(path_str: str, base: Path) -> Path:
    p = Path(path_str).expanduser()
    if not p.is_absolute():
        p = (base / p).resolve()
    return p


def load_config(path: Path | None = None) -> Path:
    """Load config.yaml (or VELOCITY_CONFIG / --config). Raises if missing."""
    global REPOS, CORE_REPOS, ARCH_REPOS, PUBLIC_ALIASES
    global PUBLIC_TITLE_REPLACEMENTS, CURATED_SHIPS, AUTHORS
    global PUBLISH_COMMIT_SUBJECTS, MIN_TOKENS_FOR_RATIO, EFFECTIVENESS, COST_GAP_RULES
    global GIT_SINCE, CODEBURN_PERIOD, BASELINE_MONTH
    global HUMAN_ASSUMPTIONS, SHIP_KEYWORDS

    env = os.environ.get("VELOCITY_CONFIG")
    candidates = []
    if path:
        candidates.append(Path(path))
    if env:
        candidates.append(Path(env))
    candidates.extend([Path.cwd() / "config.yaml", ROOT / "config.yaml"])

    cfg_path = next((p for p in candidates if p.is_file()), None)
    if cfg_path is None:
        raise FileNotFoundError(
            "No config found. Copy config.example.yaml → config.yaml and edit repo paths."
        )

    cfg_path = cfg_path.resolve()
    # All artifacts (data/, output/) live beside the config file.
    _set_workspace(cfg_path.parent)

    raw = yaml.safe_load(cfg_path.read_text()) or {}
    base = cfg_path.parent

    repos_raw = raw.get("repos") or {}
    if not repos_raw:
        raise ValueError(f"{cfg_path}: 'repos' must list at least one checkout")

    REPOS = {str(k): _resolve(str(v), base) for k, v in repos_raw.items()}
    missing = [f"{k} → {v}" for k, v in REPOS.items() if not (v / ".git").exists()]
    if missing:
        print(
            f"WARNING: {len(missing)} configured repo(s) have no .git and will be "
            "skipped:\n  " + "\n  ".join(missing),
            file=sys.stderr,
        )

    core = raw.get("core_repos") or list(REPOS.keys())
    arch = raw.get("architecture_repos") or list(REPOS.keys())
    for name in list(core) + list(arch):
        if name not in REPOS:
            raise ValueError(f"{cfg_path}: unknown repo id '{name}'")

    CORE_REPOS = tuple(core)
    ARCH_REPOS = tuple(arch)
    PUBLIC_ALIASES = {
        str(k): str(v) for k, v in (raw.get("public_aliases") or {}).items()
    }
    # Fail closed: never leak the operator's repo id into public output.
    for i, k in enumerate(sorted(REPOS)):
        PUBLIC_ALIASES.setdefault(k, f"Project {i + 1}")

    repl = raw.get("public_title_replacements") or {}
    PUBLIC_TITLE_REPLACEMENTS = [(str(a), str(b)) for a, b in repl.items()]

    CURATED_SHIPS = list(raw.get("curated_ships") or [])
    AUTHORS = tuple(str(a) for a in (raw.get("authors") or []))
    PUBLISH_COMMIT_SUBJECTS = bool(raw.get("publish_commit_subjects", False))
    if raw.get("min_tokens_for_ratio") is not None:
        MIN_TOKENS_FOR_RATIO = int(raw["min_tokens_for_ratio"])
    if raw.get("cost_gap_rules") is not None:
        COST_GAP_RULES = [(float(a), int(b)) for a, b in raw["cost_gap_rules"]]
    EFFECTIVENESS = dict(raw.get("effectiveness") or {})
    GIT_SINCE = str(raw.get("git_since") or GIT_SINCE)
    CODEBURN_PERIOD = str(raw.get("codeburn_period") or CODEBURN_PERIOD)
    BASELINE_MONTH = str(raw.get("baseline_month") or BASELINE_MONTH)
    # Date-window logic slices/compares these as ISO strings — relative git
    # dates like "6 months ago" would silently break tag/ledger filtering.
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", GIT_SINCE):
        raise ValueError(f"{cfg_path}: git_since must be YYYY-MM-DD, got '{GIT_SINCE}'")
    if not re.fullmatch(r"\d{4}-\d{2}", BASELINE_MONTH):
        raise ValueError(f"{cfg_path}: baseline_month must be YYYY-MM, got '{BASELINE_MONTH}'")

    if raw.get("ship_keywords"):
        SHIP_KEYWORDS = tuple(str(k).lower() for k in raw["ship_keywords"])

    overrides = {
        k: float(raw[k]) for k in HUMAN_ASSUMPTIONS if raw.get(k) is not None
    }
    # Back-compat: top-level cash_subscription_usd_month already matches its key.
    if overrides:
        HUMAN_ASSUMPTIONS = {**HUMAN_ASSUMPTIONS, **overrides}

    return cfg_path
