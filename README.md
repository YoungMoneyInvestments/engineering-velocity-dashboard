# AI-Native Engineering Scorecard

**Open methodology** for measuring AI-augmented engineering effectiveness — not vanity LOC, not token bragging rights.

This repository is the reference implementation of a scorecard for **AI-native engineering**: shipping rate, system depth, and leverage (output per dollar and per million tokens) over time.

> Skill in the AI era is not “who burns the most tokens.”  
> It’s who **raises system depth** while **keeping leverage from collapsing**.

---

## Quick start

```bash
python3 -m venv venv && source venv/bin/activate
pip install -e .
npm i -g codeburn   # optional; enables AI cost/token metrics (pipeline degrades gracefully without it)

cp config.example.yaml config.yaml
# edit config.yaml → point repos at your local git checkouts

velocity
```

`velocity` finds `config.yaml` in the current directory (or `--config` / `VELOCITY_CONFIG`)
and writes `data/` and `output/` beside it. The old `PYTHONPATH=src python -m velocity.run`
invocation still works from a source checkout.

Outputs:

| File | Audience |
|------|----------|
| `output/private/dashboard.html` | You — full detail |
| `output/public/one_pager.html` | Hiring / investors / tooling vendors |
| `output/public/evidence_packet.json` | Machine-readable anonymized evidence |

`config.yaml`, `data/`, and `output/` are gitignored — never commit personal paths or private metrics.

---

## The scorecard (at a glance)

| Signal | What it answers |
|--------|-----------------|
| **Velocity** | Commits/day, active days, repos touched, consistency |
| **Shipping (COS)** | Meaningful engineering shipped (not LOC) |
| **Depth (PDI)** | How much *harder* your systems are than baseline |
| **Leverage** | COS and DCOS per $1k and per 1M billable tokens |
| **Effectiveness Index** | Transparent 0–100 blend for period comparison |
| **Human-equivalent** | FTE-senior model with printed assumptions |

Full definitions: **[METHODOLOGY.md](./docs/METHODOLOGY.md)**

---

## What this is / isn’t

**Is:** an open, reproducible method to quantify AI-native production work.  
**Isn’t:** an IQ test, a LeetCode replacement, or a claim that tokens == skill.

Primary frame: **capability-frontier expansion** (deeper systems than were feasible before).  
Secondary frame: classic Jevons (cheaper units → more of the same work) — only partially applies.

---

## Privacy

- Checkout paths stay in local `config.yaml` only.
- Public renderer uses `public_aliases` + `public_title_replacements`.
- Share `one_pager.html` + `evidence_packet.json` — not `data/raw/`.

## License

MIT — use it, fork it, critique it, improve the method.
