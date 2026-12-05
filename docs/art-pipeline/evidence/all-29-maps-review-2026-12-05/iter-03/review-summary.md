# Iteration-3 Final Adversarial Review Scorecard — All 29 Unmatched Maps

- **Date:** 2026-12-05 (Iteration 3 Post-Upgrade Adversarial Review)
- **Reviewer:** Fresh Independent Adversarial Game Designer + Art Director (`review-iter3-final`) auditing the final 5 upgraded maps (`sanctum-sanctorum`, `mcminnville-or`, `globe-theatre`, `yukon-1900`, `hanging-gardens`) merged with 24 locked passing maps from [`../iter-02/review-summary.json`](../iter-02/review-summary.json)
- **Calibrated Gold Anchors:** `marmoreal` (**9.22**, GD PASS) & `sarpedon` (**9.05**, GD PASS)
- **Release Target Gate:** Overall **8.80–9.50**, every Art Director axis **>= 8.5**, Game Designer verdict **PASS**
- **Rubric Weights:** `A1 Playfield Craft 25%` · `A2 Diorama Composition 25%` · `A3 Lighting & Atmosphere 20%` · `A4 Material Realism 15%` · `A5 Thematic Cohesion 15%`
- **Machine-Readable Outputs:** [`shard-final5.json`](./shard-final5.json) · [`review-summary.json`](./review-summary.json) · [`../iter-02/review-summary.md`](../iter-02/review-summary.md) · [`../iter-01/review-summary.md`](../iter-01/review-summary.md) · [`../iter-00/review-summary.md`](../iter-00/review-summary.md) · [`metrics.json`](./metrics.json)

## Executive KPI Progression (Iter-0 -> Iter-1 -> Iter-2 -> Iter-3)

> **Headline Result:** Passing maps rose from **2/29 (6.9%) -> 12/29 (41.4%) -> 24/29 (82.8%) -> 27/29 (93.1%)** (**+3 newly passing in Iter-3:** `hanging-gardens` **9.04**, `yukon-1900` **8.97**, `sanctum-sanctorum` **8.97**), **Game Designer PASS hit 29/29 (100.0%!)** (`hanging-gardens` flipped cleanly `FAIL -> PASS` with `0.0%` figure/map clip), **29/29 playfields (`A1 >= 8.7`) and 29/29 lighting profiles (`A3 >= 8.6`) now clear target**, and the exact 29-map arithmetic mean climbed **`5.81 -> 8.77 -> 8.91 -> 8.98`** (`260.29 / 29 = 8.9755`, **`+0.07`** vs Iter-2 / **`+3.16`** vs Iter-0; non-anchor 27-map mean **`5.57 -> 8.75 -> 8.89 -> 8.96`**, **`+3.40`**). Under zero-grade-inflation adversarial inspection, **2 maps are held strictly for a surgical K2x1.6 UV-clamp outpaint extension in Iter-4** (ZERO playfield edits, ZERO lighting edits, ZERO K1 layout changes): `mcminnville-or` (**8.75**, `A2=8.3` — `79px` full-width north sky star-streak UV clamp in K2x1p6) and `globe-theatre` (**8.71**, `A2=8.0`/`A4=8.3` — `25.6%` / `531k px` south & east UV-clamped smear in K2x1p6).

| Metric | Iter-0 | Iter-1 | Iter-2 | **Iter-3** | Δ (2->3 / 0->3) | Passing (27) | Held Iter-4 (2) |
|---|---:|---:|---:|---:|---|---:|---:|
| **Passing Release Target** | **2/29** (6.9%) | **12/29** (41.4%) | **24/29** (82.8%) | **27/29** (93.1%) | **+3 / +25** | **27/27** | **0/2** |
| **Game Designer PASS / FAIL** | 2 / 27 | 22 / 7 | 28 / 1 | **29 / 0** (100%) | **+1 / +27 PASS** | **27 / 0** | **2 / 0** |
| **Playfields Locked (`A1 >= 8.7`)** | 2/29 | 20/29 | 29/29 | **29/29** (100%) | +0 / +27 | **27/27** | **2/2** (`A1` 8.9 / 9.2) |
| **Lighting Clear (`A3 >= 8.6`)** | 2/29 | 19/29 | 24/29 | **29/29** (100%) | **+5 / +27** | **27/27** | **2/2** (`A3` 8.9 / 9.0) |
| **Mean Overall Score (All 29)** | **5.81** | **8.77** | **8.91** | **8.98** | **+0.07 / +3.16** | **8.99** | **8.73** |
| **Mean Overall (27 Non-Anchors)** | 5.57 | 8.75 | 8.89 | **8.96** | **+0.07 / +3.40** | — | — |
| **Min Overall Score** | `point-pleasant` (4.98) | `mcminnville-or` (8.06) | `yukon-1900` (8.32) | **`globe-theatre` (8.71)** | **+0.39 / +3.73** | `fayrlund-forest` (8.85) | `globe-theatre` (8.71) |
| **Max Overall Score** | `marmoreal` (9.22) | `marmoreal` (9.22) | `marmoreal` (9.22) | **`marmoreal` (9.22)** | +0.00 / +0.00 | `marmoreal` (9.22) | `mcminnville-or` (8.75) |
| **Mean A1 — Playfield Craft (25%)** | 5.94 | 8.80 | 9.02 | **9.02** | +0.00 / +3.08 | 9.01 | 9.05 |
| **Mean A2 — Diorama Composition (25%)** | 5.62 | 8.64 | 8.84 | **8.94** | **+0.10 / +3.32** | 9.00 | **8.15** |
| **Mean A3 — Lighting & Atmosphere (20%)** | 5.90 | 8.64 | 8.74 | **8.88** | **+0.14 / +2.98** | 8.88 | 8.95 |
| **Mean A4 — Material Realism (15%)** | 5.80 | 8.85 | 8.84 | **8.89** | **+0.05 / +3.09** | 8.92 | 8.50 |
| **Mean A5 — Thematic Cohesion (15%)** | 5.82 | 9.05 | 9.10 | **9.16** | **+0.06 / +3.34** | 9.16 | 9.10 |

_Arithmetic note: Exact 29-map score sum progressed `168.60 -> 254.44 -> 258.31 -> 260.29`, yielding exact arithmetic means `5.8138 -> 8.7738 -> 8.9072 -> 8.9755`. Across the 5 Iter-3 reviewed maps, mean surged `8.49 -> 8.89` (`+0.40`, with ZERO regressions)._

## Iteration-3 Audited 5-Map Spotlight (`shard-final5.json`)

| # | Slug | Size | Iter-0 | Iter-1 | Iter-2 | **Iter-3** | Δ (2->3) | GD | A1 | A2 | A3 | A4 | A5 | Verdict | K1 `sur/map` / `warm` | K2 `sur/map` / `warm` | Clip (K1 / K2) | Forensic Audit Summary |
|---:|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `sanctum-sanctorum` | `std` | 5.30 | 8.76 | 8.84 | **8.97** | +0.13 | **PASS** | 9.1 | 8.8 | 8.9 | 8.9 | 9.2 | **PASS** | 0.481 / 0.145 | 0.734 / 0.248 | 0.0%/0.0% · 0.0%/0.0% | **NEW PASS (+0.13):** K2 `sur/map` `0.804->0.734`, `p99` `243.4->199.6`, `>220` `3.77%->0.00%`, `K1 sur/map=0.481`, `0%` clip, carved doorways clean. |
| 2 | `mcminnville-or` | `lg` | 5.56 | 8.06 | 8.39 | **8.75** | +0.36 | **PASS** | 8.9 | **8.3** | 8.9 | 8.7 | 9.1 | **ITER-4** | 0.515 / 0.041 | 0.714 / 0.044 | 0.0%/0.0% · 0.0%/0.0% | **ITER-4 (GD PASS; ONLY K2 TOP CLAMP A2=8.3):** K1 UFO/silo/lights fixed (`warmFrac=0.041/0.044`), BUT K2 exposes `79px` (`7.3%`) full-width UV-clamped star streaks (`y=0..79`) above UFO -> extend north sky `+120px`. |
| 3 | `globe-theatre` | `std` | 5.87 | 8.79 | 8.54 | **8.71** | +0.17 | **PASS** | 9.2 | **8.0** | 9.0 | **8.3** | 9.1 | **ITER-4** | 0.628 / 0.113 | 0.678 / 0.056 | 0.0%/0.0% · 0.0%/0.0% | **ITER-4 (GD PASS; ONLY K2 SE CLAMP A2=8.0, A4=8.3):** K1 interior amphitheatre & `0%` clip fixed (`warmFrac=0.113/0.056`), BUT K2 exposes **25.6% (`531k px`)** bottom/right UV smear (`y=965..1080` + `x=1391..1920`) -> outpaint SE bounds. |
| 4 | `yukon-1900` | `compact` | 5.69 | 8.46 | 8.32 | **8.97** | +0.65 | **PASS** | 9.1 | 9.0 | 8.8 | 8.8 | 9.1 | **PASS** | 0.528 / 0.030 | 0.659 / 0.049 | 0.0%/0.0% · 0.0%/0.0% | **NEW PASS (+0.65):** Full 4-sided Klondike camp (cabins/headframe N, trestle/cart W, saloon/barrels E, bridge/lantern S), `warmFrac=0.030/0.049`, `0%` clip, `0px` K2 clamp. |
| 5 | `hanging-gardens` | `std` | 5.83 | 8.66 | 8.37 | **9.04** | +0.67 | **PASS** | 9.2 | 9.1 | 8.9 | 8.7 | 9.2 | **PASS** | 0.603 / 0.293 | 0.636 / 0.313 | 0.0%/0.0% · 0.0%/0.0% | **NEW PASS (+0.67; SOLE GD FAIL->PASS!):** `HG03` Harpy 1 blowout obliterated (`figClip` `1.962%/1.651%->0.0%`), Ishtar Gate/braziers/waterfall/Lamassu/lotus pool crisp, `DE76=24.5/26.25`, `0px` clamp. |

## Per-Wave Progression Breakdown (All 29 Maps)

| Wave | Maps | Passing | GD PASS | Iter-0 | Iter-1 | Iter-2 | **Iter-3** | Δ (2->3 / 0->3) | A1 | A2 | A3 | A4 | A5 | Min | Max |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---|
| `w1` Wave 0/1 | 5 | **5/5** | **5/5** | 7.10 | 8.90 | 9.06 | **9.06** | +0.00 / +1.97 | 9.14 | 9.08 | 8.92 | 8.92 | 9.22 | `soho` (8.97) | `marmoreal` (9.22) |
| `w2` Wave 2 | 10 | **9/10** | **10/10** | 5.81 | 8.83 | 8.82 | **8.97** | +0.15 / +3.16 | 9.10 | 8.83 | 8.92 | 8.89 | 9.14 | `globe-theatre` (8.71) | `venice` (9.12) |
| `w3a` Wave 3a (Marvel + Witcher) | 9 | **9/9** | **9/9** | 5.33 | 8.80 | 8.95 | **8.97** | +0.01 / +3.63 | 8.94 | 9.03 | 8.80 | 8.91 | 9.17 | `fayrlund-forest` (8.85) | `kaer-morhen` (9.12) |
| `w3b` Wave 3b/4 (Buffy + Holiday + Co-op T2-LG) | 5 | **4/5** | **5/5** | 5.40 | 8.50 | 8.84 | **8.91** | +0.07 / +3.51 | 8.86 | 8.86 | 8.92 | 8.84 | 9.12 | `mcminnville-or` (8.75) | `the-bronze` (8.96) |

## Full 29/29 Map Iter-0 -> Iter-1 -> Iter-2 -> Iter-3 Progression Scorecard

_All metrics reflect live UE 5.9 renders in `iter-03/metrics.json`. Bold axis cells indicate `< 8.5` subscore holds; `Src` denotes `lock-1` (locked from Iter-1), `lock-2` (locked from Iter-2), or `iter-3` (freshly audited in `shard-final5.json`)._

| # | Wave | Slug | Size | Src | Iter-0 | Iter-1 | Iter-2 | **Iter-3** | Δ (2->3) | Δ (0->3) | GD | A1 | A2 | A3 | A4 | A5 | Target | K1 `mapY` / `sur/map` | K2 `sur/map` | Min `ΔE76` (K1 / K2) | Status / Iter-3 Outcome |
|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `w1` | `baskerville-manor` | `std` | `lock-2` | 5.85 | 8.75 | 9.07 | **9.07** | +0.00 | +3.22 | **PASS** | 9.1 | 9.1 | 9.0 | 8.9 | 9.2 | **PASS** | 90.3 / 0.568 | 0.720 | 49.9 / 52.3 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 2 | `w1` | `marmoreal` | `std` | `lock-1` | 9.22 | 9.22 | 9.22 | **9.22** | +0.00 | +0.00 | **PASS** | 9.4 | 9.0 | 9.3 | 9.0 | 9.4 | **PASS** | 111.5 / 0.634 | 0.736 | 25.9 / 27.1 | **LOCKED PASS (Gold Anchor)** — unchanged. |
| 3 | `w1` | `sarpedon` | `std` | `lock-1` | 9.05 | 9.05 | 9.05 | **9.05** | +0.00 | +0.00 | **PASS** | 9.3 | 9.1 | 8.6 | 9.0 | 9.2 | **PASS** | 105.3 / 0.376 | 0.514 | 26.7 / 27.6 | **LOCKED PASS (Gold Anchor)** — unchanged. |
| 4 | `w1` | `sherwood-forest` | `std` | `lock-1` | 5.23 | 9.00 | 9.00 | **9.00** | +0.00 | +3.77 | **PASS** | 8.9 | 9.2 | 8.8 | 8.9 | 9.2 | **PASS** | 99.1 / 0.682 | 0.773 | 42.3 / 48.7 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 5 | `w1` | `soho` | `std` | `lock-2` | 6.13 | 8.49 | 8.97 | **8.97** | +0.00 | +2.84 | **PASS** | 9.0 | 9.0 | 8.9 | 8.8 | 9.1 | **PASS** | 97.6 / 0.627 | 0.752 | 34.4 / 37.1 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 6 | `w2` | `azuchi-castle` | `compact` | `lock-1` | 5.96 | 8.90 | 8.90 | **8.90** | +0.00 | +2.94 | **PASS** | 9.0 | 8.6 | 9.0 | 8.9 | 9.1 | **PASS** | 100.1 / 0.632 | 0.610 | 43.0 / 44.8 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 7 | `w2` | `globe-theatre` | `std` | `iter-3` | 5.87 | 8.79 | 8.54 | **8.71** | +0.17 | +2.84 | **PASS** | 9.2 | **8.0** | 9.0 | **8.3** | 9.1 | **ITER-4** | 95.0 / 0.628 | 0.678 | 27.6 / 30.6 | **ITER-4 (GD PASS; ONLY K2 SE CLAMP A2=8.0, A4=8.3):** K1 interior amphitheatre & `0%` clip fixed (`warmFrac=0.113/0.056`), BUT K2 exposes **25.6% (`531k px`)** bottom/right UV smear (`y=965..1080` + `x=1391..1920`) -> outpaint SE bounds. |
| 8 | `w2` | `hanging-gardens` | `std` | `iter-3` | 5.83 | 8.66 | 8.37 | **9.04** | +0.67 | +3.21 | **PASS** | 9.2 | 9.1 | 8.9 | 8.7 | 9.2 | **PASS** | 99.3 / 0.603 | 0.636 | 24.5 / 26.2 | **NEW PASS (+0.67; SOLE GD FAIL->PASS!):** `HG03` Harpy 1 blowout obliterated (`figClip` `1.962%/1.651%->0.0%`), Ishtar Gate/braziers/waterfall/Lamassu/lotus pool crisp, `DE76=24.5/26.25`, `0px` clamp. |
| 9 | `w2` | `heorot` | `compact` | `lock-1` | 5.82 | 8.98 | 8.98 | **8.98** | +0.00 | +3.16 | **PASS** | 9.1 | 8.7 | 9.0 | 9.0 | 9.2 | **PASS** | 99.0 / 0.693 | 0.655 | 29.0 / 29.9 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 10 | `w2` | `king-solomons-mine` | `compact` | `lock-1` | 5.94 | 9.02 | 9.02 | **9.02** | +0.00 | +3.08 | **PASS** | 9.1 | 8.9 | 9.0 | 9.0 | 9.1 | **PASS** | 91.3 / 0.624 | 0.593 | 31.2 / 35.9 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 11 | `w2` | `raptor-paddock` | `compact` | `lock-2` | 5.96 | 8.83 | 8.86 | **8.86** | +0.00 | +2.90 | **PASS** | 9.0 | 8.6 | 8.7 | 9.0 | 9.1 | **PASS** | 99.4 / 0.656 | 0.800 | 24.2 / 56.8 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 12 | `w2` | `t-rex-paddock` | `compact` | `lock-2` | 5.70 | 8.93 | 9.10 | **9.10** | +0.00 | +3.40 | **PASS** | 9.0 | 9.2 | 9.0 | 9.1 | 9.2 | **PASS** | 94.0 / 0.585 | 0.693 | 31.0 / 40.8 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 13 | `w2` | `venice` | `std` | `lock-1` | 5.67 | 9.12 | 9.12 | **9.12** | +0.00 | +3.45 | **PASS** | 9.2 | 9.1 | 9.0 | 9.1 | 9.2 | **PASS** | 104.0 / 0.609 | 0.735 | 26.1 / 51.8 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 14 | `w2` | `yukon` | `compact` | `lock-2` | 5.68 | 8.59 | 9.03 | **9.03** | +0.00 | +3.35 | **PASS** | 9.1 | 9.1 | 8.8 | 9.0 | 9.1 | **PASS** | 84.1 / 0.630 | 0.563 | 31.9 / 31.3 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 15 | `w2` | `yukon-1900` | `compact` | `iter-3` | 5.69 | 8.46 | 8.32 | **8.97** | +0.65 | +3.28 | **PASS** | 9.1 | 9.0 | 8.8 | 8.8 | 9.1 | **PASS** | 109.0 / 0.528 | 0.659 | 33.2 / 32.7 | **NEW PASS (+0.65):** Full 4-sided Klondike camp (cabins/headframe N, trestle/cart W, saloon/barrels E, bridge/lantern S), `warmFrac=0.030/0.049`, `0%` clip, `0px` K2 clamp. |
| 16 | `w3a` | `fayrlund-forest` | `std` | `lock-2` | 5.11 | 8.44 | 8.85 | **8.85** | +0.00 | +3.74 | **PASS** | 8.9 | 8.9 | 8.8 | 8.5 | 9.1 | **PASS** | 97.1 / 0.621 | 0.758 | 28.0 / 34.6 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 17 | `w3a` | `helicarrier` | `std` | `lock-1` | 5.39 | 8.96 | 8.96 | **8.96** | +0.00 | +3.57 | **PASS** | 8.7 | 9.2 | 8.7 | 9.1 | 9.2 | **PASS** | 94.3 / 0.653 | 0.745 | 36.5 / 37.7 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 18 | `w3a` | `hells-kitchen` | `std` | `lock-2` | 5.55 | 8.50 | 8.92 | **8.92** | +0.00 | +3.37 | **PASS** | 8.9 | 9.0 | 8.7 | 8.9 | 9.1 | **PASS** | 88.8 / 0.691 | 0.660 | 34.4 / 40.0 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 19 | `w3a` | `kaer-morhen` | `std` | `lock-1` | 5.47 | 9.12 | 9.12 | **9.12** | +0.00 | +3.65 | **PASS** | 9.1 | 9.2 | 9.0 | 9.1 | 9.2 | **PASS** | 100.6 / 0.646 | 0.567 | 23.3 / 26.4 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 20 | `w3a` | `naglfar` | `std` | `lock-2` | 5.08 | 8.63 | 8.96 | **8.96** | +0.00 | +3.88 | **PASS** | 9.1 | 8.9 | 8.8 | 8.8 | 9.2 | **PASS** | 102.8 / 0.594 | 0.728 | 28.8 / 36.5 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 21 | `w3a` | `navy-pier` | `std` | `lock-1` | 5.35 | 8.91 | 8.91 | **8.91** | +0.00 | +3.56 | **PASS** | 8.9 | 9.0 | 8.6 | 8.9 | 9.2 | **PASS** | 101.2 / 0.662 | **0.848** | 32.8 / 32.7 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 22 | `w3a` | `sanctum-sanctorum` | `std` | `iter-3` | 5.30 | 8.76 | 8.84 | **8.97** | +0.13 | +3.67 | **PASS** | 9.1 | 8.8 | 8.9 | 8.9 | 9.2 | **PASS** | 96.1 / 0.481 | 0.734 | 38.3 / 35.3 | **NEW PASS (+0.13):** K2 `sur/map` `0.804->0.734`, `p99` `243.4->199.6`, `>220` `3.77%->0.00%`, `K1 sur/map=0.481`, `0%` clip, carved doorways clean. |
| 23 | `w3a` | `streets-of-novigrad` | `std` | `lock-1` | 5.49 | 9.03 | 9.03 | **9.03** | +0.00 | +3.54 | **PASS** | 8.8 | 9.2 | 9.0 | 9.0 | 9.2 | **PASS** | 96.6 / 0.712 | 0.695 | 28.6 / 28.7 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 24 | `w3a` | `the-raft` | `std` | `lock-2` | 5.26 | 8.81 | 8.98 | **8.98** | +0.00 | +3.72 | **PASS** | 9.0 | 9.1 | 8.7 | 9.0 | 9.1 | **PASS** | 98.0 / 0.703 | 0.789 | 29.8 / 32.9 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 25 | `w3b` | `mcminnville-or` | `lg` | `iter-3` | 5.56 | 8.06 | 8.39 | **8.75** | +0.36 | +3.19 | **PASS** | 8.9 | **8.3** | 8.9 | 8.7 | 9.1 | **ITER-4** | 96.0 / 0.515 | 0.714 | 28.3 / 38.3 | **ITER-4 (GD PASS; ONLY K2 TOP CLAMP A2=8.3):** K1 UFO/silo/lights fixed (`warmFrac=0.041/0.044`), BUT K2 exposes `79px` (`7.3%`) full-width UV-clamped star streaks (`y=0..79`) above UFO -> extend north sky `+120px`. |
| 26 | `w3b` | `point-pleasant` | `lg` | `lock-2` | 4.98 | 8.61 | 8.94 | **8.94** | +0.00 | +3.96 | **PASS** | 8.9 | 8.8 | 9.0 | 8.9 | 9.2 | **PASS** | 94.2 / 0.610 | 0.643 | 34.2 / 40.4 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 27 | `w3b` | `santas-workshop` | `std` | `lock-1` | 5.38 | 8.96 | 8.96 | **8.96** | +0.00 | +3.58 | **PASS** | 8.9 | 9.1 | 8.8 | 8.9 | 9.1 | **PASS** | 99.9 / 0.668 | 0.565 | 36.2 / 39.6 | **LOCKED PASS (Iter-1)** — carried verbatim. |
| 28 | `w3b` | `sunnydale-high` | `std` | `lock-2` | 5.75 | 8.26 | 8.94 | **8.94** | +0.00 | +3.19 | **PASS** | 8.8 | 9.0 | 9.0 | 8.8 | 9.1 | **PASS** | 98.2 / 0.594 | 0.650 | 44.4 / 44.3 | **LOCKED PASS (Iter-2)** — carried verbatim. |
| 29 | `w3b` | `the-bronze` | `std` | `lock-2` | 5.33 | 8.60 | 8.96 | **8.96** | +0.00 | +3.63 | **PASS** | 8.8 | 9.1 | 8.9 | 8.9 | 9.1 | **PASS** | 91.1 / 0.592 | 0.697 | 38.9 / 81.5 | **LOCKED PASS (Iter-2)** — carried verbatim. |

## Locked Passing Catalog — 27/29 Clearing Release Target (`8.85–9.22 + GD PASS`)

- **Gold Anchors (2 — mean `9.14`):** `marmoreal` (`9.22`), `sarpedon` (`9.05`)
- **Locked from Iter-1 (10 — mean `9.00`):** `venice` (`9.12`), `kaer-morhen` (`9.12`), `streets-of-novigrad` (`9.03`), `king-solomons-mine` (`9.02`), `sherwood-forest` (`9.00`), `heorot` (`8.98`), `helicarrier` (`8.96`), `santas-workshop` (`8.96`), `navy-pier` (`8.91`), `azuchi-castle` (`8.90`)
- **Locked from Iter-2 (12 — mean `8.97`):** `t-rex-paddock` (`9.10`), `baskerville-manor` (`9.07`), `yukon` (`9.03`), `the-raft` (`8.98`), `soho` (`8.97`), `naglfar` (`8.96`), `the-bronze` (`8.96`), `point-pleasant` (`8.94`), `sunnydale-high` (`8.94`), `hells-kitchen` (`8.92`), `raptor-paddock` (`8.86`), `fayrlund-forest` (`8.85`)
- **Newly Passing in Iter-3 (3 — mean `8.51 -> 8.99`, `+0.48` vs Iter-2):**
  - `hanging-gardens` (`8.37 -> 9.04`, **`+0.67`**, **GD FAIL -> PASS** — `HG03` Harpy 1 clip `1.962%/1.651% -> 0.0%/0.0%`, crisp Ishtar Gate / waterfall / Lamassu / braziers / lotus pool, `0px` clamp)
  - `yukon-1900` (`8.32 -> 8.97`, **`+0.65`** — full 4-sided Klondike camp restored, `warmFrac` `0.001/0.0 -> 0.030/0.049`, `0%` clip, `0px` clamp)
  - `sanctum-sanctorum` (`8.84 -> 8.97`, **`+0.13`** — K2 `sur/map` `0.804 -> 0.734`, `p99` `243.4 -> 199.6`, `>220` `3.77% -> 0.00%`, `K1 sur/map=0.481`, `0px` K2 clamp)

## Surgical 2-Map Iteration-4 Queue (K2x1.6 UV-Clamp Outpaint Extension ONLY)

Both remaining maps are **already GD PASS (`29/29`), playfield-locked (`A1 = 8.9 / 9.2`), lighting-locked (`A3 = 8.9 / 9.0`, `0.0%` clip, `warmFrac >= 0.041`), and K1-complete** (`0px` clamp in K1). Their sole remaining blocker is the exact same technical canvas-size shortfall when the K2x1.6 camera zooms toward an outer corner:

| # | Slug | Size | Iter-0 -> 1 -> 2 -> 3 | Failing Gate(s) | Exact Measured K2x1.6 UV-Clamp Defect | Surgical Iter-4 Fix (No Playfield / Lighting / K1 Redesign) |
|---:|---|---|---|---|---|---|
| 1 | `mcminnville-or` | `lg` | 5.56 -> 8.06 -> 8.39 -> **8.75** (+0.36) | `OVERALL<8.80 (8.75)`; `A2=8.3` | `y=0..79` (`79px` / `7.3%` height across full `1920px` width = `~152k px`): sharp horizontal UV seam dragging ~15 bright edge stars diagonally upward directly above the UFO dome. | Outpaint dark starry Oregon night sky `>= +120px` northward past K2x1p6 top frustum -> `0px` clamp, `A2 >= 8.9`, overall `~8.97+`. |
| 2 | `globe-theatre` | `std` | 5.87 -> 8.79 -> 8.54 -> **8.71** (+0.17) | `OVERALL<8.80 (8.71)`; `A2=8.0`, `A4=8.3` | **25.6% of entire K2x1p6 frame (`531,071 px`)** smeared: `115px` full-width vertical bottom stripes (`y=965..1080`) + `129–529px` wide blurred brown void along entire right/SE edge (`x=1391..1920`). | Outpaint outer Tudor gallery rafters/timber roof eaves/dim foyer `>= +160px` south & `>= +560px` east past K2x1p6 SE frustum -> `0px` clamp, `A2 >= 8.9`, `A4 >= 8.8`, overall `~9.05+`. |
