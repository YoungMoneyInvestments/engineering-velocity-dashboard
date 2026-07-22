# Methodology — AI-Native Engineering Scorecard

Version: **0.1** (2026-07)  
Status: open reference method + open-source reference implementation

---

## 1. Purpose

Provide a **reproducible scorecard** for AI-augmented software engineering that:

1. Rewards **shipping** and **system depth**, not raw token spend or LOC.
2. Separates **capability growth** (harder products) from **thrash** (retries, swarm overhead).
3. Gives individuals and teams a shareable evidence packet for hiring, investors, and tooling evaluation.

This measures **AI-native engineering effectiveness**. It is not a general intelligence score.

---

## 2. Data sources

| Source | Used for |
|--------|----------|
| Local `git log` (shortstat) | Velocity, Feature Points, shipping heuristics |
| Month-end `git ls-tree` snapshots | Architecture stock → Depth Index |
| Tags / migration adds / curated ships | Production Ship Index + ledger |
| [CodeBurn](https://www.npmjs.com/package/codeburn) session metering | API-equivalent $ and billable tokens |

**Billable tokens** = `input + output + cacheWrite` (excludes `cacheRead`, which dominates at high cache-hit rates and drowns ratios).

**Dollars** in ratios are **API list-price equivalents** unless you override cash subscription assumptions. Flat Max/Pro plans usually cost far less cash than API-eq implies.

---

## 3. Core metrics

### 3.1 Feature Points (FP)

Weighted commit-subject heuristics on **core repos** only:

```
FP = 1.0·feat + 0.75·refactor + 0.5·test + 0.35·fix
   + 0.2·docs + 0.05·(chore|other)
```

**Why:** Intentional engineering work; downweights drive-by churn.  
**Caveat:** Subject lines are noisy. Treat FP as a directional signal, not ground truth.

### 3.2 Net New Modules (NNM)

Month-over-month growth in architecture stock:

```
NNM = max(0, Δpy) + max(0, Δts/tsx) + 0.5·max(0, Δtests)
```

**Why:** Durable surface area, not rewrite churn.

### 3.3 Production Ship Index (PSI)

```
PSI = 3·git_tags + 1·max(0, ΔCI_workflows) + 0.25·migration_adds + 0.1·feat
```

**Why:** Closer to “shipped / productionized” than LOC.

### 3.4 Composite Output Score (COS)

```
COS = FP + 0.15·NNM + 2.0·PSI
```

Single shipping score for leverage ratios. Weights keep FP dominant on typical months while rewarding releases and module growth.

### 3.5 Project Depth Index (PDI)

**Stock** complexity of systems (not MoM churn), indexed to a baseline month (= 1.0):

- Log-scaled counts of Python / TS / tests / docs  
- CI workflow count  
- Test density (`tests / max(py, 1)`)  
- Full-stack bonus when both backend and UI surfaces exist  
- Mild portfolio breadth factor  

**Why this exists:** Volume metrics miss the shift from shallow scripts → deep multi-surface products. PDI answers: *how much deeper are these systems than before?*

### 3.6 Depth-Adjusted Output (DCOS)

```
DCOS = COS × PDI
```

A feature landed on a production-grade system counts more than the same commit pattern on a prototype.

### 3.7 Leverage ratios

| Ratio | Formula |
|-------|---------|
| COS / 1M tokens | `COS / (billable_tokens / 1e6)` |
| COS / $1k | `COS / (api_eq_usd / 1000)` |
| DCOS / 1M tokens | depth-adjusted |
| DCOS / $1k | depth-adjusted |

Months with **cost logging gaps** (suspiciously low metered $ vs huge commit volume) are excluded from leverage — incomplete metering must not invent efficiency.

---

## 4. Effectiveness Index (0–100)

A transparent period score for comparison (default: last 3 months with data).

```
EI = 100 × clip01(
      0.35 · depth_growth_norm
    + 0.30 · leverage_norm          # prefers DCOS/$ when available
    + 0.20 · shipping_norm          # mean COS vs method reference
    + 0.15 · consistency_norm       # active days / calendar days
)
```

Where:

- `depth_growth_norm` = `log1p(PDI_latest) / log1p(PDI_ref)` clipped, with `PDI_ref` default **16.0**  
- `leverage_norm` = `log1p(mean DCOS/$1k) / log1p(8000)` clipped  
- `shipping_norm` = `mean COS / 1200` clipped  
- `consistency_norm` = mean `active_days / days_in_month`

Scores in the **80s** are strong; **90+** is exceptional under these references. Fork and change weights/refs — but publish them if you claim a score.

---

## 5. Human-equivalent FTE (model)

Conservative estimate for last quarter:

```
FTE ≈ 0.7 · (FP/mo / 80) + 0.3 · (NNM/mo / 40)
```

Upper bound also mixes commits (AI commit granularity inflates vs human norms).  
Assumes senior fully loaded **$200k/yr** unless overridden.

This is an **equivalence model**, not payroll reality.

---

## 6. Framing: capability frontier vs Jevons

| Frame | Claim | When it fits |
|-------|-------|--------------|
| **Capability frontier (primary)** | AI raises the feasible complexity ceiling; spend rises because work got harder | Depth ↑, real products, CI/tests/packages |
| **Jevons (secondary)** | Cheaper unit cost → more of the *same* work → total usage ↑ | Same class of tasks, higher volume |

**Anti-pattern:** spend ↑ while COS flat/down *and* depth flat — thrash, not frontier.

**Healthy pattern:** spend ↑, depth ↑, DCOS/$ holds better than raw COS/$ — buying harder engineering.

---

## 7. Shipping ledger

Major outcomes tied to **repos + commit refs** (tags, migrations, major feats, optional curated ships).  
Public exports anonymize titles/labels. **Do not use LOC as the ship proof.**

---

## 8. Adoption guide

1. Copy `config.example.yaml` → `config.yaml`.  
2. Point `repos` at your checkouts; set `core_repos` + `architecture_repos`.  
3. Set `baseline_month` to an early AI-heavy month in your history.  
4. Run `velocity` (after `pip install -e .`), or `scripts/refresh.sh` from a source checkout.  
5. Share **public** one-pager + evidence packet; keep private dashboard local.  
6. If you publish scores, cite **Methodology v0.1** (or your fork version) and your EI weights.

---

## 9. What not to do

- Don’t treat raw token spend as skill.  
- Don’t optimize only for commits.  
- Don’t compare EI across orgs with different weights without disclosure.  
- Don’t commit `config.yaml` or `data/` with private paths/metrics.  
- Don’t claim the method measures “who is the best engineer” in absolute terms.

---

## 10. Changelog

| Version | Notes |
|---------|-------|
| 0.1 | Initial open methodology: FP, NNM, PSI, COS, PDI, DCOS, leverage, EI, FTE model |
