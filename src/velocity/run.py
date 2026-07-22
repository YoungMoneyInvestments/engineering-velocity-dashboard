"""CLI entrypoint: collect → measure → ledger → charts → render."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Support `python src/velocity/run.py` from a source checkout; no-op when installed.
_src = Path(__file__).resolve().parents[1]
if (_src / "velocity").is_dir() and str(_src) not in sys.path:
    sys.path.insert(0, str(_src))

from velocity import config as cfg  # noqa: E402
from velocity.charts import generate_all_charts  # noqa: E402
from velocity.collect_ai import collect_codeburn  # noqa: E402
from velocity.collect_arch import collect_architecture  # noqa: E402
from velocity.collect_git import collect_commits  # noqa: E402
from velocity.ledger import build_ledger  # noqa: E402
from velocity.metrics import build_metrics, merge_psi_into_metrics  # noqa: E402
from velocity.render_private import render_private  # noqa: E402
from velocity.render_public import render_public  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Engineering velocity + AI leverage dashboard"
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to config.yaml (default: ./config.yaml or VELOCITY_CONFIG)",
    )
    parser.add_argument(
        "--skip-collect",
        action="store_true",
        help="Reuse data/raw artifacts (faster iteration on render)",
    )
    parser.add_argument(
        "--skip-codeburn",
        action="store_true",
        help="Skip CodeBurn collection (git/arch only; AI metrics may be empty)",
    )
    args = parser.parse_args(argv)

    cfg_path = cfg.load_config(args.config)
    print(f"Config: {cfg_path}")

    if not args.skip_collect:
        print("Collecting git…")
        collect_commits()
        print("Collecting architecture snapshots…")
        collect_architecture()
        if args.skip_codeburn:
            print("Skipping CodeBurn…")
        else:
            print("Collecting CodeBurn AI usage…")
            collect_codeburn()

    print("Computing metrics…")
    build_metrics()
    print("Building shipping ledger…")
    ledger = build_ledger()
    print("Merging PSI into metrics…")
    metrics = merge_psi_into_metrics(ledger)

    print("Rendering charts…")
    charts = generate_all_charts(metrics)

    print("Writing private dashboard…")
    private_path = render_private(metrics, ledger, charts)
    print("Writing public one-pager + evidence packet…")
    public_paths = render_public(metrics, ledger, charts)

    summary = {
        "private_dashboard": private_path,
        "public_one_pager": public_paths["html"],
        "evidence_packet": public_paths["evidence"],
        "human_equivalent_fte": metrics["human_equivalent"].get("fte_blended"),
        "quarter": metrics["human_equivalent"].get("quarter_months"),
        "metrics_json": str(cfg.DATA_PROCESSED / "metrics.json"),
        "ledger_json": str(cfg.DATA_PROCESSED / "shipping_ledger.json"),
    }
    print(json.dumps(summary, indent=2))
    print(f"\nPrivate: {cfg.OUT_PRIVATE / 'dashboard.html'}")
    print(f"Public:  {cfg.OUT_PUBLIC / 'one_pager.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
