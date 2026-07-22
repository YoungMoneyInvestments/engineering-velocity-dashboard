# Engineering Velocity Dashboard

Measure **engineering velocity** and **AI leverage** from local git history + [CodeBurn](https://www.npmjs.com/package/codeburn) usage logs.

Produces:

- **Private HTML dashboard** — daily/monthly commits, repos touched, LOC, active days, AI leverage ratios, project depth index, human-equivalent FTE estimate, shipping ledger
- **Public one-pager** — anonymized charts + narrative (safe to share)
- **Evidence packet JSON** — numbers only, no source code or checkout paths

## Why depth matters

Raw “commits per dollar” understates AI-augmented work when systems get *qualitatively deeper* (tests, CI, multi-surface apps, modular packages). This tool tracks:

| Metric | Meaning |
|--------|---------|
| **FP** | Feature Points from commit-subject heuristics |
| **NNM** | Net New Modules (architecture stock deltas) |
| **PSI** | Production Ship Index (tags, CI, migrations) |
| **COS** | Composite output = FP + 0.15·NNM + 2.0·PSI |
| **PDI** | Project Depth Index (stock complexity vs baseline) |
| **DCOS** | Depth-adjusted output = COS × PDI |

Primary framing: **capability-frontier expansion** (harder systems than before). Classic Jevons (more of the same work) is secondary.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Optional but recommended for AI cost/token metrics
npm i -g codeburn

cp config.example.yaml config.yaml
# edit config.yaml — point repos: at your local checkouts
```

`config.yaml` is gitignored. Never commit real paths or private aliases you care about.

## Run

```bash
source venv/bin/activate
export PYTHONPATH=src
python -m velocity.run

# or
./scripts/refresh.sh

# re-render only
./scripts/refresh.sh --skip-collect

# custom config
python -m velocity.run --config /path/to/config.yaml
```

Outputs:

- `output/private/dashboard.html`
- `output/public/one_pager.html`
- `output/public/evidence_packet.json`

## Privacy

- Checkout paths live only in local `config.yaml` (not committed).
- Public renderer replaces titles via `public_title_replacements` and labels via `public_aliases`.
- Generated `data/` and `output/` are gitignored — they may contain private metrics; do not publish them unless you intend to.

## Requirements

- Python 3.10+
- `git` on PATH
- Optional: `codeburn` for AI token/cost collection

## License

MIT
