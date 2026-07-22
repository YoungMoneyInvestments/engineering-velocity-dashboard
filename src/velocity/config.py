"""Load operator config from YAML (no hardcoded personal paths)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
OUT_PRIVATE = ROOT / "output" / "private"
OUT_PUBLIC = ROOT / "output" / "public"
OUT_CHARTS = ROOT / "output" / "charts"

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

# Populated by load_config()
REPOS: dict[str, Path] = {}
CORE_REPOS: tuple[str, ...] = ()
ARCH_REPOS: tuple[str, ...] = ()
PUBLIC_ALIASES: dict[str, str] = {}
PUBLIC_TITLE_REPLACEMENTS: list[tuple[str, str]] = []
CURATED_SHIPS: list[dict[str, Any]] = []
GIT_SINCE = "2025-07-01"
CODEBURN_PERIOD = "all"
BASELINE_MONTH = "2025-11"
_CONFIG_PATH: Path | None = None


def _resolve(path_str: str, base: Path) -> Path:
    p = Path(path_str).expanduser()
    if not p.is_absolute():
        p = (base / p).resolve()
    return p


def load_config(path: Path | None = None) -> Path:
    """Load config.yaml (or VELOCITY_CONFIG / --config). Raises if missing."""
    global REPOS, CORE_REPOS, ARCH_REPOS, PUBLIC_ALIASES
    global PUBLIC_TITLE_REPLACEMENTS, CURATED_SHIPS
    global GIT_SINCE, CODEBURN_PERIOD, BASELINE_MONTH, _CONFIG_PATH
    global HUMAN_ASSUMPTIONS

    env = os.environ.get("VELOCITY_CONFIG")
    candidates = []
    if path:
        candidates.append(Path(path))
    if env:
        candidates.append(Path(env))
    candidates.extend([ROOT / "config.yaml", ROOT / "config.example.yaml"])

    cfg_path = next((p for p in candidates if p.is_file()), None)
    if cfg_path is None:
        raise FileNotFoundError(
            "No config found. Copy config.example.yaml → config.yaml and edit repo paths."
        )

    raw = yaml.safe_load(cfg_path.read_text()) or {}
    base = cfg_path.parent

    repos_raw = raw.get("repos") or {}
    if not repos_raw:
        raise ValueError(f"{cfg_path}: 'repos' must list at least one checkout")

    REPOS = {str(k): _resolve(str(v), base) for k, v in repos_raw.items()}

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
    for k in REPOS:
        PUBLIC_ALIASES.setdefault(k, f"Project {k}")

    repl = raw.get("public_title_replacements") or {}
    PUBLIC_TITLE_REPLACEMENTS = [(str(a), str(b)) for a, b in repl.items()]

    CURATED_SHIPS = list(raw.get("curated_ships") or [])
    GIT_SINCE = str(raw.get("git_since") or GIT_SINCE)
    CODEBURN_PERIOD = str(raw.get("codeburn_period") or CODEBURN_PERIOD)
    BASELINE_MONTH = str(raw.get("baseline_month") or BASELINE_MONTH)

    cash = raw.get("cash_subscription_usd_month")
    if cash is not None:
        HUMAN_ASSUMPTIONS = {
            **HUMAN_ASSUMPTIONS,
            "cash_subscription_usd_month": float(cash),
        }

    _CONFIG_PATH = cfg_path
    return cfg_path
