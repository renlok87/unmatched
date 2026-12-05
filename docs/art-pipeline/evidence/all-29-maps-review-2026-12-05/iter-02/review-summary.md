# Iteration-2 Adversarial Review Scorecard — All 29 Unmatched Maps

- **Date:** 2026-12-05 (Iteration 2 Post-Rework Review)
- **Reviewers:** Fresh Independent Adversarial Game Designer + Art Director (`review-iter2-a`, `review-iter2-b`, `review-iter2-c`) for all 17 reworked maps + 12 locked Iter-1 passing maps carried verbatim from [`../iter-01/review-summary.json`](../iter-01/review-summary.json)
- **Calibrated Gold Anchors:** `marmoreal` (**9.22**, GD PASS) & `sarpedon` (**9.05**, GD PASS)
- **Release Target Gate:** Overall **8.80–9.50**, every Art Director axis **>= 8.5**, Game Designer verdict **PASS**
- **Rubric Weights:** `A1 Playfield Craft 25%` · `A2 Diorama Composition 25%` · `A3 Lighting & Atmosphere 20%` · `A4 Material Realism 15%` · `A5 Thematic Cohesion 15%`
- **Machine-Readable Outputs:** [`review-summary.json`](./review-summary.json) · [`../iter-01/review-summary.md`](../iter-01/review-summary.md) · [`../iter-00/review-summary.md`](../iter-00/review-summary.md) · [`metrics.json`](./metrics.json)

## Executive KPI Progression (Iter-0 -> Iter-1 -> Iter-2)

> **Headline Result:** Passing maps doubled again from **2/29 (6.9%) -> 12/29 (41.4%) -> 24/29 (82.8%)** (**+12 newly passing in Iter-2**, +22 total since Iter-0), Game Designer verdicts surged to **28/29 PASS (96.6%)** (all **7/7** Iter-1 GD FAILs flipped cleanly to PASS; sole remaining GD FAIL is a new Iter-2 spotlight clip regression on `hanging-gardens`), and the exact 29-map arithmetic mean climbed **`5.81 -> 8.77 -> 8.91`** (`258.31 / 29 = 8.9072`, `+0.13` vs Iter-1, **`+3.09`** vs Iter-0; non-anchor 27-map mean **`5.57 -> 8.75 -> 8.89`, `+3.32`**). **ALL 29/29 playfields are now LOCKED** (`A1 >= 8.7` everywhere; mean `A1 = 9.02` overall and `9.10` across the 5 remaining maps; **29/29** pass K1 & K2x1.6 unoccupied `ΔE76 >= 23.2`). Only **5 maps** enter our surgical **Iteration 3 Finale** (ZERO playfield edits — 1 highlight soft-knee compression + 4 `v3` surrounds + 2 spotlight-clip fixes): `sanctum-sanctorum`, `mcminnville-or`, `globe-theatre`, `yukon-1900`, `hanging-gardens`.

| Metric | Iter-0 (All 29) | Iter-1 (All 29) | Iter-2 (All 29) | Δ (1->2 / 0->2) | Non-Anchors (27) Iter-0 -> 1 -> 2 | Passing (24) | Entering Iter-3 (5) |
|---|---:|---:|---:|---|---:|---:|---:|
| **Passing Release Target** | **2/29** (6.9%) | **12/29** (41.4%) | **24/29** (82.8%) | **+12 / +22** | 0/27 -> 10/27 -> **22/27** (81.5%) | **24/24** | **0/5** |
| **Overall >= 8.80** | 2/29 | 15/29 (51.7%) | **25/29** (86.2%) | **+10 / +23** | 0/27 -> 13/27 -> **23/27** (85.2%) | 24/24 | 1/5 (`sanctum-sanctorum` 8.84) |
| **Game Designer PASS / FAIL** | 2 / 27 | 22 / 7 | **28 / 1** | **+6 / +26 PASS** | 0/27 -> 20/27 -> **26/27** PASS | **24 / 0** | **4 / 1** (`hanging-gardens` clip) |
| **Playfields Locked (`A1 >= 8.7`)** | 2/29 | 20/29 | **29/29** (100%) | **+9 / +27** | 0/27 -> 18/27 -> **27/27** (100%) | **24/24** | **5/5** (`A1` mean **9.10**) |
| **Mean Overall Score** | **5.81** | **8.77** | **8.91** | **+0.13 / +3.09** | **5.57 -> 8.75 -> 8.89** (`+3.32`) | **8.99** | **8.49** (`-0.05` vs 8.55) |
| **Min Overall Score** | `point-pleasant` (4.98) | `mcminnville-or` (8.06) | `yukon-1900` (8.32) | +0.26 / +3.34 | 4.98 -> 8.06 -> **8.32** | `fayrlund-forest` (8.85) | `yukon-1900` (8.32) |
| **Max Overall Score** | `marmoreal` (9.22) | `marmoreal` (9.22) | `marmoreal` (9.22) | +0.00 / +0.00 | `soho` (6.13) -> `venice`/`kaer-morhen` (**9.12**) | `marmoreal` (9.22) | `sanctum-sanctorum` (8.84) |
| **Mean A1 — Playfield Craft (25%)** | 5.94 | 8.80 | **9.02** | **+0.22 / +3.08** | 5.69 -> 8.76 -> **8.99** | 9.00 | **9.10** |
| **Mean A2 — Diorama Composition (25%)** | 5.62 | 8.64 | **8.84** | **+0.20 / +3.22** | 5.37 -> 8.61 -> **8.83** | 9.00 | **8.06** |
| **Mean A3 — Lighting & Atmosphere (20%)** | 5.90 | 8.64 | **8.74** | **+0.10 / +2.84** | 5.67 -> 8.61 -> **8.73** | 8.88 | **8.08** |
| **Mean A4 — Material Realism (15%)** | 5.80 | 8.85 | **8.84** | **-0.01 / +3.04** | 5.57 -> 8.84 -> **8.83** | 8.94 | **8.40** |
| **Mean A5 — Thematic Cohesion (15%)** | 5.82 | 9.05 | **9.10** | **+0.05 / +3.28** | 5.57 -> 9.03 -> **9.09** | 9.16 | **8.82** |
| **Board Size Split (`std` / `compact` / `lg`)** | 20 / 7 / 2 | 20 / 7 / 2 | 20 / 7 / 2 | — | 18 / 7 / 2 | 17 / 6 / 1 | **3 / 1 / 1** |

_Arithmetic note: Exact 29-map sum progressed `168.60 -> 254.44 -> 258.31`, yielding exact arithmetic means `5.8138 -> 8.7738 -> 8.9072` (`5.81 -> 8.77 -> 8.91`). Among the 17 reworked maps, mean climbed `8.60 -> 8.83` (`+0.23`), with the 12 newly passing maps surging `8.62 -> 8.97` (`+0.35`)._

## Per-Wave & Per-Shard Progression Breakdown

### By Wave (All 29 Maps)

| Wave Shard | Wave | Maps | Passing | GD PASS | Iter-0 | Iter-1 | Iter-2 | Δ (1->2 / 0->2) | A1 | A2 | A3 | A4 | A5 | Min | Max |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---|
| `w1` | Wave 0/1 | 5 | **5/5** | 5/5 | 7.10 | 8.90 | **9.06** (non-anchor: 8.75 -> 9.01) | +0.16 / +1.97 | 9.14 | 9.08 | 8.92 | 8.92 | 9.22 | `soho` (8.97) | `marmoreal` (9.22) |
| `w2` | Wave 2 | 10 | **7/10** | 9/10 | 5.81 | 8.83 | **8.82** | +0.00 / +3.01 | 9.10 | 8.59 | 8.62 | 8.77 | 9.06 | `yukon-1900` (8.32) | `venice` (9.12) |
| `w3a` | Wave 3a (Marvel + Witcher) | 9 | **8/9** | 9/9 | 5.33 | 8.80 | **8.95** | +0.16 / +3.62 | 8.94 | 9.03 | 8.73 | 8.90 | 9.17 | `sanctum-sanctorum` (8.84) | `kaer-morhen` (9.12) |
| `w3b` | Wave 3b/4 (Buffy + Holiday + Co-op T2-LG) | 5 | **4/5** | 5/5 | 5.40 | 8.50 | **8.84** | +0.34 / +3.44 | 8.86 | 8.76 | 8.82 | 8.82 | 8.96 | `mcminnville-or` (8.39) | `santas-workshop` (8.96) |

### By Iteration-2 Review Shard

| Iter-2 Shard | Reviewer | Maps | Passing | GD PASS | Iter-0 | Iter-1 | Iter-2 | Δ (1->2) | Min | Max |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `shard-a` | `review-iter2-a` | 6 | **3/6** | 5/6 | 5.84 | 8.62 | **8.72** | +0.09 | `yukon-1900` (8.32) | `baskerville-manor` (9.07) |
| `shard-b` | `review-iter2-b` | 6 | **5/6** | 6/6 | 5.48 | 8.71 | **8.92** | +0.21 | `sanctum-sanctorum` (8.84) | `t-rex-paddock` (9.10) |
| `shard-c` | `review-iter2-c` | 5 | **4/5** | 5/5 | 5.34 | 8.43 | **8.84** | +0.41 | `mcminnville-or` (8.39) | `naglfar` (8.96) |
| `locked-iter1` | `locked-from-iter1` | 12 | **12/12** | 12/12 | 6.16 | 9.02 | **9.02** | +0.00 | `azuchi-castle` (8.90) | `marmoreal` (9.22) |

## Full 29/29 Map Iter-0 -> Iter-1 -> Iter-2 Progression Scorecard (Sorted by Wave & Slug)

_All metrics below reflect the re-scored `iter-02/metrics.json` (with the `render_all_29_boards_ue5.py:454` fighter-regex fix live — **29/29** boards now pass unoccupied `ΔE76 >= 23.2` in both K1 and K2x1.6). Bold axis scores indicate `< 8.5` subscore gate misses; bold `K2 sur/map` indicates `> 0.80` (`*` marks `allSurroundOverMap > 0.80` on `globe-theatre`)._

| # | Wave | Slug | Size | Src | Iter-0 | Iter-1 | Iter-2 | Δ (1->2) | Δ (0->2) | GD | A1 | A2 | A3 | A4 | A5 | Target | K1 `mapY` / `sur/map` | K2 `sur/map` | Min `ΔE76` (K1 / K2) | Status / Iter-2 Outcome or Top Iter-3 Action |
|---:|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `w1` | `baskerville-manor` | `std` | `s-a` | 5.85 | 8.75 | **9.07** | +0.32 | +3.22 | **PASS** | 9.1 | 9.1 | 9.0 | 8.9 | 9.2 | **PASS** | 90.3 / 0.568 | 0.720 | 49.9 / 52.3 | **NEW PASS (+0.32; GD FAIL->PASS):** K1 `D4edge` `1.1391->1.2441`, vertical `B16` split, carved `B02-B08` hedge path, K2 `sur/map` `0.861->0.720`, `0%` clip. |
| 2 | `w1` | `marmoreal` | `std` | `locked` | 9.22 | 9.22 | **9.22** | +0.00 | +0.00 | **PASS** | 9.4 | 9.0 | 9.3 | 9.0 | 9.4 | **PASS** | 111.5 / 0.634 | 0.736 | 25.9 / 27.1 | **LOCKED PASS (Gold Anchor)** — unchanged; fixed regex confirms `ΔE76=25.9/27.1` PASS. |
| 3 | `w1` | `sarpedon` | `std` | `locked` | 9.05 | 9.05 | **9.05** | +0.00 | +0.00 | **PASS** | 9.3 | 9.1 | 8.6 | 9.0 | 9.2 | **PASS** | 105.3 / 0.376 | 0.514 | 26.7 / 27.6 | **LOCKED PASS (Gold Anchor)** — unchanged; fixed regex confirms `ΔE76=26.7/27.6` PASS. |
| 4 | `w1` | `sherwood-forest` | `std` | `locked` | 5.23 | 9.00 | **9.00** | +0.00 | +3.77 | **PASS** | 8.9 | 9.2 | 8.8 | 8.9 | 9.2 | **PASS** | 99.1 / 0.682 | 0.773 | 42.3 / 48.7 | **LOCKED PASS (Iter-1)** — unchanged (`intrusions=0`, `D4edge=1.22`, `ΔE76=42.3/48.7`). |
| 5 | `w1` | `soho` | `std` | `s-a` | 6.13 | 8.49 | **8.97** | +0.48 | +2.84 | **PASS** | 9.0 | 9.0 | 8.9 | 8.8 | 9.1 | **PASS** | 97.6 / 0.627 | 0.752 | 34.4 / 37.1 | **NEW PASS (+0.48):** West mirror seam & ghost postbox gone, SE sliver removed, `K2/K2.5 sur/map` `1.027/1.012->0.752/0.758`, `D4edge=1.28`. |
| 6 | `w2` | `azuchi-castle` | `compact` | `locked` | 5.96 | 8.90 | **8.90** | +0.00 | +2.94 | **PASS** | 9.0 | 8.6 | 9.0 | 8.9 | 9.1 | **PASS** | 100.1 / 0.632 | 0.610 | 43.0 / 44.8 | **LOCKED PASS (Iter-1)** — unchanged (`ΔE76=43.0/44.8`, `0%` clip, `sur/map=0.632/0.610`). |
| 7 | `w2` | `globe-theatre` | `std` | `s-a` | 5.87 | 8.79 | **8.54** | -0.25 | +2.67 | **PASS** | 9.2 | **8.0** | **8.2** | **8.4** | 8.9 | **ITER-3** | 100.6 / 0.542 | **0.780*** | 26.5 / 30.6 | **ITER-3 (GD PASS; A2=8.0, A3=8.2, A4=8.4):** Playfield `ΔE76=26.5/30.6` LOCKED (`A1=9.2`), BUT exterior plaster wall breaks K2 perspective (`allSur=0.826`) + north clip regressed (`mapClip=0.425%`, `figClip=0.381%`). |
| 8 | `w2` | `hanging-gardens` | `std` | `s-a` | 5.83 | 8.66 | **8.37** | -0.29 | +2.54 | **FAIL** | 9.2 | **8.2** | **7.4** | **8.0** | 8.9 | **ITER-3** | 105.0 / 0.585 | 0.669 | 24.3 / 25.7 | **ITER-3 (SOLE GD FAIL; A2=8.2, A3=7.4, A4=8.0):** Double frame gone & playfield LOCKED (`A1=9.2`, `ΔE76=24.3/25.7`, upright `HG06->11 +1`), BUT spotlight fries Harpy 1 (`HG03` `figClip=1.962%/1.651%`) + soft airbrushed surround. |
| 9 | `w2` | `heorot` | `compact` | `locked` | 5.82 | 8.98 | **8.98** | +0.00 | +3.16 | **PASS** | 9.1 | 8.7 | 9.0 | 9.0 | 9.2 | **PASS** | 99.0 / 0.693 | 0.655 | 29.0 / 29.9 | **LOCKED PASS (Iter-1)** — unchanged (4 open doorways, 10 `doorEdges`, `ΔE76=29.0/29.9`). |
| 10 | `w2` | `king-solomons-mine` | `compact` | `locked` | 5.94 | 9.02 | **9.02** | +0.00 | +3.08 | **PASS** | 9.1 | 8.9 | 9.0 | 9.0 | 9.1 | **PASS** | 91.3 / 0.624 | 0.593 | 31.2 / 35.9 | **LOCKED PASS (Iter-1)** — unchanged (6 clear keyholes, `ΔE76=31.2/35.9`, `sur/map=0.624/0.593`). |
| 11 | `w2` | `raptor-paddock` | `compact` | `s-b` | 5.96 | 8.83 | **8.86** | +0.03 | +2.90 | **PASS** | 9.0 | 8.6 | 8.7 | 9.0 | 9.1 | **PASS** | 99.4 / 0.656 | 0.800 | 24.2 / 56.8 | **NEW PASS (+0.03; GD FAIL->PASS):** `RP18->RP10` unoccluded + all 6 safety-orange (`#E86A17`) drop chevrons crisp; `0%` clip (opt P2: K1 bottom 36px strip). |
| 12 | `w2` | `t-rex-paddock` | `compact` | `s-b` | 5.70 | 8.93 | **9.10** | +0.17 | +3.40 | **PASS** | 9.0 | 9.2 | 9.0 | 9.1 | 9.2 | **PASS** | 94.0 / 0.585 | 0.693 | 31.0 / 40.8 | **NEW PASS (+0.17; #3 non-anchor 9.10!):** K2 lightning glare tamed (`sur/map` `0.847->0.693`), `0%` clip, zero mirror seams. |
| 13 | `w2` | `venice` | `std` | `locked` | 5.67 | 9.12 | **9.12** | +0.00 | +3.45 | **PASS** | 9.2 | 9.1 | 9.0 | 9.1 | 9.2 | **PASS** | 104.0 / 0.609 | 0.735 | 26.1 / 51.8 | **LOCKED PASS (Iter-1, tied #1 non-anchor 9.12!)** — unchanged (`ΔE76=26.1/51.8`, 3 overpasses). |
| 14 | `w2` | `yukon` | `compact` | `s-a` | 5.68 | 8.59 | **9.03** | +0.44 | +3.35 | **PASS** | 9.1 | 9.1 | 8.8 | 9.0 | 9.1 | **PASS** | 84.1 / 0.630 | 0.563 | 31.9 / 31.3 | **NEW PASS (+0.44):** Left double frame & bottom mirror gone, `brown-ligt-yellow` `ΔE76` `21.9->50.1` (`min=31.3`), K1 `mapClip` `0.454%->0.082%`. |
| 15 | `w2` | `yukon-1900` | `compact` | `s-a` | 5.69 | 8.46 | **8.32** | -0.14 | +2.63 | **PASS** | 9.1 | **7.5** | **8.1** | **8.2** | 8.8 | **ITER-3** | 108.8 / 0.574 | 0.648 | 33.2 / 32.7 | **ITER-3 (GD FAIL->PASS; A2=7.5, A3=8.1, A4=8.2):** Playfield LOCKED (`A1=9.1`, `ΔE76=33.2/32.7`, `figClip=0.0%`), BUT `v2` surround stripped 3 sides to bare snow void (`warmFrac=0.001/0.0`). |
| 16 | `w3a` | `fayrlund-forest` | `std` | `s-b` | 5.11 | 8.44 | **8.85** | +0.41 | +3.74 | **PASS** | 8.9 | 8.9 | 8.8 | 8.5 | 9.1 | **PASS** | 97.1 / 0.621 | 0.758 | 28.0 / 34.6 | **NEW PASS (+0.41):** K2 fog glare & leaf/raven mirrors gone (`K2 sur/map` `1.071->0.758`, `0%` clip, `ΔE76=28.0/34.6`). |
| 17 | `w3a` | `helicarrier` | `std` | `locked` | 5.39 | 8.96 | **8.96** | +0.00 | +3.57 | **PASS** | 8.7 | 9.2 | 8.7 | 9.1 | 9.2 | **PASS** | 94.3 / 0.653 | 0.745 | 36.5 / 37.7 | **LOCKED PASS (Iter-1)** — unchanged (`ΔE76=36.5/37.7`, 6 medallions, `sur/map=0.653/0.745`). |
| 18 | `w3a` | `hells-kitchen` | `std` | `s-b` | 5.55 | 8.50 | **8.92** | +0.42 | +3.37 | **PASS** | 8.9 | 9.0 | 8.7 | 8.9 | 9.1 | **PASS** | 88.8 / 0.691 | 0.660 | 34.4 / 40.0 | **NEW PASS (+0.42):** 180px K2 storm-grate mirror & K1 side seams gone, `sur/map=0.691/0.660`, `0%` clip, `ΔE76=34.4/40.0`. |
| 19 | `w3a` | `kaer-morhen` | `std` | `locked` | 5.47 | 9.12 | **9.12** | +0.00 | +3.65 | **PASS** | 9.1 | 9.2 | 9.0 | 9.1 | 9.2 | **PASS** | 100.6 / 0.646 | 0.567 | 23.3 / 26.4 | **LOCKED PASS (Iter-1, tied #1 non-anchor 9.12!)** — fixed regex confirms `ΔE76=23.3/26.4` PASS. |
| 20 | `w3a` | `naglfar` | `std` | `s-c` | 5.08 | 8.63 | **8.96** | +0.33 | +3.88 | **PASS** | 9.1 | 8.9 | 8.8 | 8.8 | 9.2 | **PASS** | 102.8 / 0.594 | 0.728 | 28.8 / 36.5 | **NEW PASS (+0.33):** K2 far-right mast X-mirror & K1 bottom ice mirror gone, `figClip` `0.258%->0.0%`, 4 runic links crisp. |
| 21 | `w3a` | `navy-pier` | `std` | `locked` | 5.35 | 8.91 | **8.91** | +0.00 | +3.56 | **PASS** | 8.9 | 9.0 | 8.6 | 8.9 | 9.2 | **PASS** | 101.2 / 0.662 | **0.848** | 32.8 / 32.7 | **LOCKED PASS (Iter-1)** — unchanged (`ΔE76=32.8/32.7`, both `NP20` overpasses crisp; opt P2: K2 `sur/map=0.848`). |
| 22 | `w3a` | `sanctum-sanctorum` | `std` | `s-b` | 5.30 | 8.76 | **8.84** | +0.08 | +3.54 | **PASS** | 9.1 | 8.8 | **8.3** | 8.8 | 9.2 | **ITER-3** | 96.9 / 0.526 | **0.804** | 38.0 / 35.0 | **ITER-3 (GD PASS; Ov=8.84 >= 8.80; ONLY A3=8.3):** Doorways `SS11-12`/`SS23-18` & K1 mirror fixed (`A1=9.1` LOCKED), but K2 `sur/map=0.804` (`>0.80`, `p99=243`, oil lamps + rose window) -> soft-knee compress. |
| 23 | `w3a` | `streets-of-novigrad` | `std` | `locked` | 5.49 | 9.03 | **9.03** | +0.00 | +3.54 | **PASS** | 8.8 | 9.2 | 9.0 | 9.0 | 9.2 | **PASS** | 96.6 / 0.712 | 0.695 | 28.6 / 28.7 | **LOCKED PASS (Iter-1)** — unchanged (`ΔE76=28.6/28.7`, `sur/map=0.712/0.695`). |
| 24 | `w3a` | `the-raft` | `std` | `s-b` | 5.26 | 8.81 | **8.98** | +0.17 | +3.72 | **PASS** | 9.0 | 9.1 | 8.7 | 9.0 | 9.1 | **PASS** | 98.0 / 0.703 | 0.789 | 29.8 / 32.9 | **NEW PASS (+0.17; GD FAIL->PASS):** `blue` vs `blue-light` `ΔE76` vaulted `20.02->58.54` (`min=29.8/32.9`), solid Panopticon deck, `sur/map=0.703/0.789`. |
| 25 | `w3b` | `mcminnville-or` | `lg` | `s-c` | 5.56 | 8.06 | **8.39** | +0.33 | +2.83 | **PASS** | 8.9 | **7.8** | **8.4** | 8.6 | **8.3** | **ITER-3** | 95.9 / 0.621 | 0.696 | 28.6 / 38.3 | **ITER-3 (GD PASS; A2=7.8, A3=8.4, A5=8.3):** Alien Fields 1-8 & double frame fixed (`A1=8.9` LOCKED, K2 `sur/map` `0.974->0.696`), BUT UFO cropped off top of K1 + silo decapitated + `warmFrac=0.006/0.0`. |
| 26 | `w3b` | `point-pleasant` | `lg` | `s-c` | 4.98 | 8.61 | **8.94** | +0.33 | +3.96 | **PASS** | 8.9 | 8.8 | 9.0 | 8.9 | 9.2 | **PASS** | 94.2 / 0.610 | 0.643 | 34.2 / 40.4 | **NEW PASS (+0.33, +3.96 vs Iter-0 — biggest total jump! GD FAIL->PASS):** 4/4 Mothman bridges over water, 67/67 land links dry, K2 `sur/map` `0.846->0.643`. |
| 27 | `w3b` | `santas-workshop` | `std` | `locked` | 5.38 | 8.96 | **8.96** | +0.00 | +3.58 | **PASS** | 8.9 | 9.1 | 8.8 | 8.9 | 9.1 | **PASS** | 99.9 / 0.668 | 0.565 | 36.2 / 39.6 | **LOCKED PASS (Iter-1)** — unchanged (`ΔE76=36.2/39.6`, conveyor & catapult crisp, `sur/map=0.668/0.565`). |
| 28 | `w3b` | `sunnydale-high` | `std` | `s-c` | 5.75 | 8.26 | **8.94** | +0.68 | +3.19 | **PASS** | 8.8 | 9.0 | 9.0 | 8.8 | 9.1 | **PASS** | 98.2 / 0.594 | 0.650 | 44.4 / 44.3 | **NEW PASS (+0.68 — biggest Iter-2 jump! GD FAIL->PASS):** East `#000000` slab replaced by Mission colonnade + all 8 doorway/step openings fixed. |
| 29 | `w3b` | `the-bronze` | `std` | `s-c` | 5.33 | 8.60 | **8.96** | +0.36 | +3.63 | **PASS** | 8.8 | 9.1 | 8.9 | 8.9 | 9.1 | **PASS** | 91.1 / 0.592 | 0.697 | 38.9 / 81.5 | **NEW PASS (+0.36; GD FAIL->PASS):** All 5 non-adjacent club barriers + 7 doorway/stairway transitions added (`A1 7.9->8.8`), `sur/map=0.592/0.697`. |

## Locked Passing Maps — 24/29 Clearing Release Target (`8.85–9.22 + GD PASS`)

These **24 maps** meet every Game Designer and Art Director gate (`overall 8.80–9.50`, every axis `>= 8.5`, `GD PASS`) and are **LOCKED** (copied verbatim from `iter-02/` into `iter-03/` with zero further art rework):

- **Locked Gold Anchors (2 — mean `9.14`):** `marmoreal` (`9.22`), `sarpedon` (`9.05`)
- **Locked from Iter-1 (10 — mean `9.00`):** `venice` (`9.12`), `kaer-morhen` (`9.12`), `streets-of-novigrad` (`9.03`), `king-solomons-mine` (`9.02`), `sherwood-forest` (`9.00`), `heorot` (`8.98`), `helicarrier` (`8.96`), `santas-workshop` (`8.96`), `navy-pier` (`8.91`), `azuchi-castle` (`8.90`)
- **Newly Passing in Iter-2 (12 — mean `8.62 -> 8.97`, `+0.35` vs Iter-1 / `+3.43` vs Iter-0):**
  - `w1` (2 — **Wave 0/1 now 5/5 100% PASS!**): `baskerville-manor` (`8.75 -> 9.07`, `+0.32`, GD FAIL->PASS), `soho` (`8.49 -> 8.97`, `+0.48`)
  - `w2` (3): `t-rex-paddock` (`8.93 -> 9.10`, `+0.17`), `yukon` (`8.59 -> 9.03`, `+0.44`), `raptor-paddock` (`8.83 -> 8.86`, `+0.03`, GD FAIL->PASS)
  - `w3a` (4 — **Wave 3a now 9/9 100% GD PASS!**): `the-raft` (`8.81 -> 8.98`, `+0.17`, GD FAIL->PASS), `naglfar` (`8.63 -> 8.96`, `+0.33`), `hells-kitchen` (`8.50 -> 8.92`, `+0.42`), `fayrlund-forest` (`8.44 -> 8.85`, `+0.41`)
  - `w3b` (3 — **Wave 3b/4 now 5/5 100% GD PASS!**): `the-bronze` (`8.60 -> 8.96`, `+0.36`, GD FAIL->PASS), `sunnydale-high` (`8.26 -> 8.94`, **`+0.68`**, GD FAIL->PASS), `point-pleasant` (`8.61 -> 8.94`, `+0.33`, **`+3.96` vs Iter-0**, GD FAIL->PASS)

## Exact 5 Maps Entering Final Iteration 3 (ZERO Playfield Edits — All 29 Playfields LOCKED)

Every one of these **5** remaining maps already has a **ship-ready, locked playfield (`A1 = 8.9–9.2`, mean `9.10`)** and clean zone contrast (`ΔE76 = 24.3–38.0`). Four of five already pass Game Designer (`4/5 GD PASS`); `hanging-gardens` is the sole GD FAIL strictly due to an Iter-2 UE5 spotlight blowout over Harpy 1 on `HG03`.

| # | Iter-2 Shard | Slug | Size | Iter-0 -> 1 -> 2 | Failing Gate(s) | Workstream(s) | Exact Laser-Focused Iter-3 Action |
|---:|---|---|---|---|---|---|---|
| 1 | `shard-b` | `sanctum-sanctorum` | `std` | 5.30 -> 8.76 -> **8.84** (+0.08) | SUBSCORE<8.5 (A3=8.3); K2_SURROUND_OVER_MAP>0.80 (0.804) | lighting-highlight-compression | Apply stronger highlight soft-knee (knee=0.56) + ~16% lower gainLinear on existing surround plate -> K2x1p6 sur/map 0.804 -> ~0.68-0.73, p99 < 215, % px > 220 < 0.8%. |
| 2 | `shard-c` | `mcminnville-or` | `lg` | 5.56 -> 8.06 -> **8.39** (+0.33) | OVERALL<8.80 (8.39); SUBSCORE<8.5 (A2=7.8, A3=8.4, A5=8.3) | conceptPaste-v3, lighting | Bake v3 52-55% surround with full uncropped hovering UFO + starry sky/pine ridge + intact grain-silo conical roof + warm barn/porch accents (warmFrac >= 0.03), K1 sur/map 0.60-0.70, K2 <= 0.75. |
| 3 | `shard-a` | `globe-theatre` | `std` | 5.87 -> 8.79 -> **8.54** (-0.25) | OVERALL<8.80 (8.54); SUBSCORE<8.5 (A2=8.0, A3=8.2, A4=8.4) | conceptPaste-v3, lighting-spotlight-clip | Bake v3 grounded interior cobblestone yard + curved balustrade + glowing braziers/props (replacing vertical exterior white-plaster wall; warmFrac >= 0.03, K2 allSur/map <= 0.74) AND attenuate north spotlight / mapGrade.lift over GT02/GT03 -> K1 mapClipPct 0.425% -> <= 0.08%, figApproxClipPct 0.381% -> <= 0.08%. |
| 4 | `shard-a` | `yukon-1900` | `compact` | 5.69 -> 8.46 -> **8.32** (-0.14) | OVERALL<8.80 (8.32); SUBSCORE<8.5 (A2=7.5, A3=8.1, A4=8.2) | conceptPaste-v3, lighting | Bake v3 4-sided 1900 Klondike mining camp surround (timber mine trestle, ore cart, saloon porch, frosted pines, snowy bridge/creek bank outpainted past K2x1p6) + restore warm lantern/window pools (warmFrac 0.001/0.0 -> >= 0.06) while keeping 0.0% clip and sur/map <= 0.72. |
| 5 | `shard-a` | `hanging-gardens` | `std` | 5.83 -> 8.66 -> **8.37** (-0.29) | GD_FAIL; OVERALL<8.80 (8.37); SUBSCORE<8.5 (A2=8.2, A3=7.4, A4=8.0) | lighting-spotlight-clip, conceptPaste-v3 | CRITICAL GD FIX: eliminate harsh point light / heroLight / mapGrade blowout frying Harpy 1 on HG03 and frame rails -> figApproxClipPct 1.962%/1.651% -> <= 0.08%, mapClipPct <= 0.10%; plus bake v3 crisp photoreal Babylonian terraced garden surround (waterfall, palms, twin braziers, crisp Ishtar Gate masonry). |

### Iteration-3 Execution Split (5 Maps Total: `3 std`, `1 compact`, `1 lg`)

- **1 Existing-Surround Highlight Compression Only (NO new art needed):** `sanctum-sanctorum` (already `8.84` overall, GD PASS, `A1=9.1`, `A2=8.8`; apply soft-knee `knee=0.56` + ~16% lower `gainLinear` -> `K2 sur/map 0.804 -> ~0.68–0.73`, `p99 < 215`, `% px > 220 < 0.8%`).
- **4 Crisp `v3` `52–55%` ConceptPaste Surrounds (zero mirror-fold / zero double-frame baker, preserving `warmFrac >= 0.03`):** `mcminnville-or`, `globe-theatre`, `yukon-1900`, `hanging-gardens`.
- **2 Critical UE5 Spotlight-Clip Lighting Fixes:** `hanging-gardens` (`HG03` Harpy 1 `figApproxClipPct 1.962%/1.651% -> <= 0.08%`, `mapClipPct <= 0.10%` — resolves the ONLY GD FAIL across all 29 maps) and `globe-theatre` (north spotlight / `mapGrade.lift` over `GT02`/`GT03` -> `K1 mapClipPct 0.425% -> <= 0.08%`, `figApproxClipPct 0.381% -> <= 0.08%`).
- **24 Passing Maps:** LOCKED and copied untouched from `iter-02/` into `iter-03/` (ZERO playfield edits across all 29 maps).

## Quantitative Metric Gate Progress (Iter-0 -> Iter-1 -> Iter-2)

- **Passing Release Target (`8.80–9.50`, all axes `>= 8.5`, `GD PASS`):** `2/29 -> 12/29 -> 24/29` (**82.8%**).
- **Game Designer PASS:** `2/29 -> 22/29 -> 28/29` (**96.6%**; 7/7 Iter-1 GD FAILs resolved; only `hanging-gardens` spotlight blowout left).
- **Unoccupied Zone Separation (`zoneDE23Pass`, `ΔE76 >= 23.2` in K1 & K2x1.6):** `29/29` (**100% PASS** after fixing `render_all_29_boards_ue5.py:454` fighter regex + Iter-2 zone recolors; min K1 = `23.33` `kaer-morhen`, min K2 = `25.67` `hanging-gardens`).
- **Non-Anchor Perimeter Intrusions (`intrusions = 0`):** `27/27` (**100% PASS**; only locked anchor `sarpedon` retains `4`).
- **Playfield Exposure (`K1 mapY`):** `29/29` in `84.1–111.5` (zero under-lit `< 75` boards).
- **K1 Surround Hierarchy (`K1 surroundOverMap <= 0.80`):** `29/29` (**100% PASS**, max `0.712` on `streets-of-novigrad`).
- **K2x1.6 Surround Hierarchy (`K2 sur/map <= 0.80`):** Reduced from 7 Iter-1 rework failures down to **1** blocking map (`sanctum-sanctorum` `0.804`, plus `globe-theatre` `allSurroundOverMap = 0.826` from exterior white plaster wall; locked passing `navy-pier` retains non-blocking `0.848`).
- **Ring Contrast (`ringDL50` Pass in K1 & K2x1.6):** `29/29` (**100% PASS**; `33.1–49.0` K1, `32.7–54.9` K2x1.6).
- **Jaccard Gate:** `29/29` (**100% PASS**, max `0.452` on `marmoreal`).
- **Paired Hero Light `D4edge >= 1.15` (Wave 0/1 measured boards):** `3/3` (**100% PASS** — `baskerville-manor` `1.1391 -> 1.2441`, `soho` `1.2771`, `sherwood-forest` `1.2217`, `D3 = 0.0%`).
- **Hero / Map Highlight Clipping Outliers (`> 0.15%`):** Eliminated on `yukon-1900` (`0.514% -> 0.0%`), `yukon` (`0.454% -> 0.082%`), `naglfar` (`0.258% -> 0.0%`), and `baskerville-manor` (`0.234% -> 0.0%`); new Iter-2 regressions isolated to `hanging-gardens` (`figClip = 1.962% K1 / 1.651% K2`) and `globe-theatre` (`K1 mapClip = 0.425%`, `figClip = 0.381%`) — both targeted for `<= 0.08%` in Iter-3 (locked `santas-workshop` retains non-blocking `K1 mapClip = 0.385%`, `figClip = 0.0%`).
