# Iteration-1 Adversarial Review Scorecard — All 29 Unmatched Maps

- **Date:** 2026-12-05 (Iteration 1 Post-Overhaul Review)
- **Reviewers:** Fresh Independent Adversarial Game Designer + Art Director (`review-iter1-w1`, `review-iter1-w2`, `review-iter1-w3a`, `review-iter1-w3b`)
- **Calibrated Gold Anchors:** `marmoreal` (**9.22**, GD PASS) & `sarpedon` (**9.05**, GD PASS)
- **Release Target Gate:** Overall **8.80–9.50**, every Art Director axis **>= 8.5**, Game Designer verdict **PASS**
- **Rubric Weights:** `A1 Playfield Craft 25%` · `A2 Diorama Composition 25%` · `A3 Lighting & Atmosphere 20%` · `A4 Material Realism 15%` · `A5 Thematic Cohesion 15%`
- **Machine-Readable Outputs:** [`review-summary.json`](./review-summary.json) · [`../iter-00/review-summary.md`](../iter-00/review-summary.md) · [`metrics.json`](./metrics.json)

## Executive KPI Progression (Iter-0 -> Iter-1)

> **Headline Result:** Passing maps jumped **6×** from **2/29 (6.9%) -> 12/29 (41.4%)** (+10 newly passing maps), Game Designer verdicts surged from **2/29 -> 22/29 PASS (+20 flipped)**, and the exact 29-map arithmetic mean climbed **`5.81 -> 8.77` (`+2.96`)** (`254.44 / 29 = 8.7738`; non-anchor 27-map mean **`5.57 -> 8.75`, `+3.18`**). Fifteen maps (`15/29`) already score `>= 8.80`; **17 maps** enter targeted Iteration-2 surgical fixes (11 playfield updates + 10 ConceptPaste/outpaint fixes + localized lighting tweaks; 12 passing maps stay locked).

| Metric | Iter-0 (All 29) | Iter-1 (All 29) | Δ (All 29) | Non-Anchors (27) Iter-0 -> Iter-1 | Passing (12) | Entering Iter-2 (17) |
|---|---:|---:|---:|---|---:|---:|
| **Passing Release Target** | **2/29** (6.9%) | **12/29** (41.4%) | **+10** | 0/27 -> **10/27** (37.0%) | **12/12** | **0/17** |
| **Overall >= 8.80** | 2/29 | **15/29** (51.7%) | **+13** | 0/27 -> **13/27** (48.1%) | 12/12 | 3/17 (`t-rex`, `raptor`, `the-raft`) |
| **Game Designer PASS / FAIL** | 2 / 27 | **22 / 7** | **+20 PASS** | 0/27 -> **20/27** PASS | **12 / 0** | **10 / 7** |
| **Mean Overall Score** | **5.81** | **8.77** | **+2.96** | **5.57 -> 8.75** (`+3.18`) | **9.02** | **8.60** (`+3.03` vs 5.57) |
| **Min Overall Score** | `point-pleasant` (4.98) | `mcminnville-or` (8.06) | +3.08 | `point-pleasant` (4.98) -> `mcminnville-or` (8.06) | `azuchi-castle` (8.90) | `mcminnville-or` (8.06) |
| **Max Overall Score** | `marmoreal` (9.22) | `marmoreal` (9.22) | +0.00 | `soho` (6.13) -> `venice` / `kaer-morhen` (**9.12**) | `marmoreal` (9.22) | `t-rex-paddock` (8.93) |
| **Mean A1 — Playfield Craft (25%)** | 5.94 | **8.80** | **+2.86** | 5.69 -> 8.76 (`+3.07`) | 9.03 | 8.64 |
| **Mean A2 — Diorama Composition (25%)** | 5.62 | **8.64** | **+3.02** | 5.37 -> 8.61 (`+3.24`) | 9.03 | 8.38 |
| **Mean A3 — Lighting & Atmosphere (20%)** | 5.90 | **8.64** | **+2.74** | 5.67 -> 8.61 (`+2.94`) | 8.90 | 8.45 |
| **Mean A4 — Material Realism (15%)** | 5.80 | **8.85** | **+3.05** | 5.57 -> 8.84 (`+3.27`) | 8.99 | 8.75 |
| **Mean A5 — Thematic Cohesion (15%)** | 5.82 | **9.05** | **+3.23** | 5.57 -> 9.03 (`+3.46`) | 9.19 | 8.95 |
| **Board Size Split (`std` / `compact` / `lg`)** | 20 / 7 / 2 | 20 / 7 / 2 | — | 18 / 7 / 2 | 9 / 3 / 0 | **11 / 4 / 2** |

_Arithmetic note: Exact 29-map sum progressed `168.60 -> 254.44`, yielding exact arithmetic mean `5.8138 -> 8.7738` (`5.81 -> 8.77`, `+2.96`; coordinator's quick estimate in `#222/#223` cited `8.79`)._

## Per-Wave Progression Breakdown

| Shard | Wave | Maps | Passing | GD PASS | Iter-0 Mean | Iter-1 Mean | Δ | Mean A1 | Mean A2 | Mean A3 | Mean A4 | Mean A5 | Min | Max |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `w1` | Wave 0/1 | 5 | **3/5** | 4/5 | 7.10 | **8.90** (non-anchor: 5.74 -> 8.75) | **+1.81** | 9.02 | 8.88 | 8.68 | 8.82 | 9.12 | `soho` (8.49) | `marmoreal` (9.22) |
| `w2` | Wave 2 | 10 | **4/10** | 8/10 | 5.81 | **8.83** | **+3.02** | 8.93 | 8.54 | 8.75 | 8.94 | 9.12 | `yukon-1900` (8.46) | `venice` (9.12) |
| `w3a` | Wave 3a (Marvel + Witcher) | 9 | **4/9** | 8/9 | 5.33 | **8.80** | **+3.46** | 8.84 | 8.71 | 8.53 | 8.87 | 9.13 | `fayrlund-forest` (8.44) | `kaer-morhen` (9.12) |
| `w3b` | Wave 3b/4 (Buffy + Holiday + Co-op T2-LG) | 5 | **1/5** | 2/5 | 5.40 | **8.50** | **+3.10** | 8.24 | 8.50 | 8.56 | 8.66 | 8.68 | `mcminnville-or` (8.06) | `santas-workshop` (8.96) |

## Full 29/29 Map Iter-0 -> Iter-1 Progression Scorecard (Sorted by Wave & Slug)

_`ΔE76` values marked `*` are true unoccupied measurements verified by `review-iter1-w3a` (bypassing the `render_all_29_boards_ue5.py:454` fighter-regex bug); `!` marks sub-23.2 warning (`zoneDE23Pass=false`), `FAIL` marks `<20.0` (`zoneDEPass=false`). Bold axis scores indicate `< 8.5` subscore gate misses._

| # | Wave | Slug | Size | Iter-0 | Iter-1 | Δ | GD | A1 | A2 | A3 | A4 | A5 | Target | K1 `mapY` / `sur/map` | K2 `sur/map` | Min `ΔE76` (K1 / K2) | Status / Top Iter-2 Action |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `w1` | `baskerville-manor` | `std` | 5.85 | **8.75** | +2.90 | **FAIL** | 8.6 | 9.0 | **8.4** | 8.8 | 9.0 | ITER-2 | 101.0 / 0.676 | **0.861** | 42.6 / 39.5 | **ITER-2 (GD FAIL, A3=8.4):** K1 `D4edge=1.1391 < 1.15`; Arthur hides `B16` brown half; hedge crosses `B02-B08`; K2 `sur/map=0.861` & K2.5 hot yellow (`mapY=121.2`). |
| 2 | `w1` | `marmoreal` | `std` | 9.22 | **9.22** | +0.00 | **PASS** | 9.4 | 9.0 | 9.3 | 9.0 | 9.4 | **PASS** | 111.5 / 0.634 | 0.736 | 23.0! / 25.6 | **PASS (Gold Anchor)** — unchanged; jaccard now `0.452` PASS (opt P2: K1 `ΔE76=23.04`, NW K2 stretch). |
| 3 | `w1` | `sarpedon` | `std` | 9.05 | **9.05** | +0.00 | **PASS** | 9.3 | 9.1 | 8.6 | 9.0 | 9.2 | **PASS** | 105.3 / 0.376 | 0.514 | 24.2 / 22.9! | **PASS (Gold Anchor)** — unchanged (opt P1: K1 `sur/map=0.376`, 4 bbox intrusions, K2 `ΔE76=22.94`). |
| 4 | `w1` | `sherwood-forest` | `std` | 5.23 | **9.00** | +3.77 | **PASS** | 8.9 | 9.2 | 8.8 | 8.9 | 9.2 | **PASS** | 99.1 / 0.682 | 0.773 | 25.3 / 49.7 | **PASS (+3.77, biggest jump!)** — all gates PASS (`intrusions=0`, `D4edge=1.22`, crisp hollow oak & starts `1`/`2`). |
| 5 | `w1` | `soho` | `std` | 6.13 | **8.49** | +2.36 | **PASS** | 8.9 | **8.1** | **8.3** | **8.4** | 8.8 | ITER-2 | 92.1 / 0.717 | **1.027** | 32.1 / 40.2 | **ITER-2 (GD PASS; A2=8.1, A3=8.3, A4=8.4):** K2 left ConceptPaste mirror seam (`x=0..280`, ghost postbox); zoom glare (`K2=1.027`, `K2.5=1.012`); SE frame sliver. |
| 6 | `w2` | `azuchi-castle` | `compact` | 5.96 | **8.90** | +2.94 | **PASS** | 9.0 | 8.6 | 9.0 | 8.9 | 9.1 | **PASS** | 100.1 / 0.632 | 0.610 | 34.0 / 25.1 | **PASS (+2.94)** — all gates PASS (`ΔE76=34.0/25.1`, `ringDL50=42.8/35.2`, `0%` clip, clean seams). |
| 7 | `w2` | `globe-theatre` | `std` | 5.87 | **8.79** | +2.92 | **PASS** | 9.2 | **8.1** | 8.9 | 8.8 | 9.1 | ITER-2 | 104.5 / 0.655 | 0.632 | 23.1! / 23.8 | **ITER-2 (GD PASS; A2=8.1, Ov=8.79):** K2 bottom 18%/right 20% mirror-pad reflects brazier upside-down + smears rafters (K1 bottom 4% mirror); opt K1 `ΔE76=23.05`. |
| 8 | `w2` | `hanging-gardens` | `std` | 5.83 | **8.66** | +2.83 | **PASS** | 9.1 | **7.7** | 8.8 | 8.9 | 9.1 | ITER-2 | 103.2 / 0.641 | 0.516 | 21.5! / 34.4 | **ITER-2 (GD PASS; A2=7.7):** Massive 75–100px carved brown double wooden frame on all 4 sides in K1 & K2; K1 `yellow-yellow-light ΔE76=21.53`; upright `HG06->11 +1`. |
| 9 | `w2` | `heorot` | `compact` | 5.82 | **8.98** | +3.16 | **PASS** | 9.1 | 8.7 | 9.0 | 9.0 | 9.2 | **PASS** | 99.0 / 0.693 | 0.655 | 29.8 / 29.9 | **PASS (+3.16)** — all 4 open Norse doorways & 10 `doorEdges` clean, zero red bars/debug labels, `sur/map=0.693/0.655`. |
| 10 | `w2` | `king-solomons-mine` | `compact` | 5.94 | **9.02** | +3.08 | **PASS** | 9.1 | 8.9 | 9.0 | 9.0 | 9.1 | **PASS** | 91.3 / 0.624 | 0.593 | 33.8 / 36.7 | **PASS (+3.08)** — all 6 external keyholes clear (`KS02` clear of ring), lifted `mapY=91.3`, K2 `ringDL50=35.8`, clean seams. |
| 11 | `w2` | `raptor-paddock` | `compact` | 5.96 | **8.83** | +2.87 | **FAIL** | **8.4** | 9.0 | 8.8 | 9.0 | 9.1 | ITER-2 | 99.5 / 0.655 | 0.797 | 24.2 / 30.9 | **ITER-2 (GD FAIL, A1=8.4; Ov=8.83):** `RP18->RP10` one-way chevron STILL occluded behind Arthur's crown in K1 -> shift toward `RP10`/east + safety-orange. |
| 12 | `w2` | `t-rex-paddock` | `compact` | 5.70 | **8.93** | +3.23 | **PASS** | 8.9 | 9.2 | **8.3** | 9.1 | 9.2 | ITER-2 | 96.0 / 0.697 | **0.847** | 32.0 / 41.1 | **ITER-2 (GD PASS; A3=8.3; Ov=8.93):** K2x1.6 upper-left lightning mist glare pushes `sur/map=0.847` (`>0.80`) -> dim glare ~15–20% for instant `9.1+`. |
| 13 | `w2` | `venice` | `std` | 5.67 | **9.12** | +3.45 | **PASS** | 9.2 | 9.1 | 9.0 | 9.1 | 9.2 | **PASS** | 104.0 / 0.609 | 0.735 | 26.1 / 40.2 | **PASS (+3.45, tied #1 non-anchor 9.12!)** — `VN05-10`/`VN06-10` restored, 3 crisp overpasses, `ΔE76=26.1/40.2`, 0 seams. |
| 14 | `w2` | `yukon` | `compact` | 5.68 | **8.59** | +2.91 | **PASS** | 8.9 | **7.9** | 8.6 | 8.8 | 9.0 | ITER-2 | 89.8 / 0.756 | 0.747 | 23.7 / 21.9! | **ITER-2 (GD PASS; A2=7.9):** ~50px brown wooden double frame on K1 left edge + K1 bottom 5% river mirror; K2 `ΔE76=21.93` (`brown-ligt-yellow`); K1 `mapClip=0.454%`. |
| 15 | `w2` | `yukon-1900` | `compact` | 5.69 | **8.46** | +2.77 | **FAIL** | **8.4** | **8.2** | **8.1** | 8.8 | 9.1 | ITER-2 | 114.2 / 0.595 | 0.782 | 19.1 FAIL / 15.6 FAIL | **ITER-2 (GD FAIL; A1=8.4, A2=8.2, A3=8.1):** `brown-ligt-yellow` FAILS `ΔE76` (`19.05` K1 / `15.60` K2); K1 Arthur `figClip=0.514%`; K1 bottom 7% bridge/barrel mirror. |
| 16 | `w3a` | `fayrlund-forest` | `std` | 5.11 | **8.44** | +3.33 | **PASS** | 8.8 | **8.1** | **7.8** | 8.7 | 9.0 | ITER-2 | 98.6 / 0.683 | **1.071** | 25.9 / 34.4* | **ITER-2 (GD PASS; A2=8.1, A3=7.8):** Illegal `FF20-21` bridge GONE (`true ΔE76=29.3/34.4`), but K2 glare `sur/map=1.071` + K1 bottom leaf mirror & K2 right pinch. |
| 17 | `w3a` | `helicarrier` | `std` | 5.39 | **8.96** | +3.57 | **PASS** | 8.7 | 9.2 | 8.7 | 9.1 | 9.2 | **PASS** | 94.3 / 0.653 | 0.745 | 34.1 / 27.2 | **PASS (+3.57)** — solid riveted flight deck under `HC21`/`HC27`, 6 crisp medallions, `0%` clip, `sur/map=0.653/0.745`. |
| 18 | `w3a` | `hells-kitchen` | `std` | 5.55 | **8.50** | +2.95 | **PASS** | 8.9 | **7.8** | 8.5 | 8.5 | 9.0 | ITER-2 | 91.2 / 0.747 | 0.648 | 29.7 / 30.1 | **ITER-2 (GD PASS; A2=7.8):** `HK21` token fixed, but severe 180px K2 bottom storm-grate mirror-fold (`y~900..1080`) + K1 margins + hot orange grate/neon. |
| 19 | `w3a` | `kaer-morhen` | `std` | 5.47 | **9.12** | +3.65 | **PASS** | 9.1 | 9.2 | 9.0 | 9.1 | 9.2 | **PASS** | 100.6 / 0.646 | 0.567 | 23.3* / 26.4* | **PASS (+3.65, tied #1 non-anchor 9.12!)** — 13/13 drops verified, true unoccupied `ΔE76=23.33/26.40` (`blue-medium/gray=35.57`); harness regex bug only. |
| 20 | `w3a` | `naglfar` | `std` | 5.08 | **8.63** | +3.55 | **PASS** | 9.0 | **8.1** | 8.5 | 8.6 | 9.1 | ITER-2 | 106.6 / 0.606 | 0.715 | 29.1 / 25.5 | **ITER-2 (GD PASS; A2=8.1):** 4 runic connectors (`NG04`/`NG15`) & Norse divider fixed, but K2 far-right mast X-mirror (`x~1840..1920`) + K1 bottom ice mirror; K1 `figClip=0.258%`. |
| 21 | `w3a` | `navy-pier` | `std` | 5.35 | **8.91** | +3.56 | **PASS** | 8.9 | 9.0 | 8.6 | 8.9 | 9.2 | **PASS** | 101.2 / 0.662 | **0.848** | 27.3 / 32.7 | **PASS (+3.56)** — both `NP20` non-junction overpasses crisp at 2x crop, `NP01` clear, `0%` fig clip (opt P2: K2 `sur/map=0.848`). |
| 22 | `w3a` | `sanctum-sanctorum` | `std` | 5.30 | **8.76** | +3.46 | **PASS** | 9.0 | 8.7 | **8.1** | 8.9 | 9.2 | ITER-2 | 91.4 / 0.626 | **0.941** | 25.5 / 35.6* | **ITER-2 (GD PASS; A3=8.1, Ov=8.76):** K2 `sur/map=0.941` from blown-out rose window + 5 oil lamps; P1 K1 bottom-left 55px mirror + doorways `SS11-12`/`SS23-18` (true K2 `ΔE76=35.59`). |
| 23 | `w3a` | `streets-of-novigrad` | `std` | 5.49 | **9.03** | +3.54 | **PASS** | 8.8 | 9.2 | 9.0 | 9.0 | 9.2 | **PASS** | 96.6 / 0.712 | 0.695 | 32.2 / 31.8 | **PASS (+3.54)** — `figClip` `1.148%->0.064%`, canal/roof fixes clean, `sur/map=0.712/0.695`, 0 seams (opt P2: `SN01-02` eave). |
| 24 | `w3a` | `the-raft` | `std` | 5.26 | **8.81** | +3.55 | **FAIL** | **8.4** | 9.1 | 8.6 | 9.0 | 9.1 | ITER-2 | 100.8 / 0.684 | 0.747 | 20.0! / 35.5 | **ITER-2 (GD FAIL, A1=8.4; Ov=8.81):** Solid steel deck & giant `'5'` fixed, 9.1 diorama, but genuine unoccupied K1 `blue` vs `blue-light` `ΔE76=20.02` (`<23.2`). |
| 25 | `w3b` | `mcminnville-or` | `lg` | 5.56 | **8.06** | +2.50 | **PASS** | **8.3** | **7.5** | **7.8** | **8.4** | 8.6 | ITER-2 | 94.6 / 0.714 | **0.974** | 33.1 / 37.0 | **ITER-2 (GD PASS; A1=8.3, A2=7.5, A3=7.8, A4=8.4 — lowest 8.06):** T2-LG double wooden frame (15–25px all 4 sides) + top-cropped UFO; K2 glare `sur/map=0.974`; roads slice 7/8 Alien Fields. |
| 26 | `w3b` | `point-pleasant` | `lg` | 4.98 | **8.61** | +3.63 | **FAIL** | **7.8** | 9.2 | 8.6 | 9.0 | 8.6 | ITER-2 | 94.9 / 0.729 | **0.846** | 33.0 / 41.4 | **ITER-2 (GD FAIL, A1=7.8; 9.2 surround):** Catastrophic bridge/river inversion — 0/4 bridges over water while river cuts 10 non-bridge edges (`PP22-29..PP35-42`); K2 `sur/map=0.846`. |
| 27 | `w3b` | `santas-workshop` | `std` | 5.38 | **8.96** | +3.58 | **PASS** | 8.9 | 9.1 | 8.8 | 8.9 | 9.1 | **PASS** | 99.9 / 0.668 | 0.565 | 34.9 / 38.6 | **PASS (+3.58)** — golden conveyor `SW16->34` + catapult + loft ladders vs 6 drops, zero SW cream bar, `sur/map=0.668/0.565`. |
| 28 | `w3b` | `sunnydale-high` | `std` | 5.75 | **8.26** | +2.51 | **FAIL** | **8.3** | **7.6** | 8.9 | **8.2** | 8.5 | ITER-2 | 101.7 / 0.654 | 0.674 | 43.3 / 44.1 | **ITER-2 (GD FAIL; A1=8.3, A2=7.6, A4=8.2):** East ConceptPaste flat `#000000` cutaway roof slab & pillar; unbroken walls across `SH02-03`, `SH03-06`, `SH02/05-10`, `SH21-25`, west arcade. |
| 29 | `w3b` | `the-bronze` | `std` | 5.33 | **8.60** | +3.27 | **FAIL** | **7.9** | 9.1 | 8.7 | 8.8 | 8.6 | ITER-2 | 90.3 / 0.672 | 0.768 | 37.2 / 59.4 | **ITER-2 (GD FAIL, A1=7.9; 9.1 surround):** Bare floor across non-adjacent voids (`TB17-24/18`, `TB13-24`, `TB14-19`, `TB26-33`, pink/green) + solid wall corners `TB30-31`/`TB28-29`. |

## Locked Passing Maps — 12/29 Clearing Release Target (`8.90–9.22 + GD PASS`)

These **12 maps** meet every Game Designer and Art Director gate (`overall 8.80–9.50`, every axis `>= 8.5`, `GD PASS`) and are **locked** (copied verbatim from `iter-01/` into `iter-02/` with zero art rework; `kaer-morhen` clears `metrics.json` automatically once the 1-line harness regex bug is fixed):

- **Locked Gold Anchors (2):** `marmoreal` (`9.22`), `sarpedon` (`9.05`)
- **Newly Passing in Iter-1 (10 — mean `5.57 -> 9.00`, `+3.43`):**
  - `w1` (1): `sherwood-forest` (`5.23 -> 9.00`, **`+3.77`**)
  - `w2` (4): `venice` (`5.67 -> 9.12`, `+3.45`), `king-solomons-mine` (`5.94 -> 9.02`, `+3.08`), `heorot` (`5.82 -> 8.98`, `+3.16`), `azuchi-castle` (`5.96 -> 8.90`, `+2.94`)
  - `w3a` (4): `kaer-morhen` (`5.47 -> 9.12`, `+3.65`), `streets-of-novigrad` (`5.49 -> 9.03`, `+3.54`), `helicarrier` (`5.39 -> 8.96`, `+3.57`), `navy-pier` (`5.35 -> 8.91`, `+3.56`)
  - `w3b` (1): `santas-workshop` (`5.38 -> 8.96`, `+3.58`)

## Exact List of 17 Maps Entering Iteration 2 Surgical Rework

All **17** maps below failed at least one release gate (`GD FAIL`, `overall < 8.80`, or an axis `< 8.5`). Three maps (`t-rex-paddock` `8.93`, `raptor-paddock` `8.83`, `the-raft` `8.81`) already exceed `8.80` overall and need only a single targeted surgical fix.

| # | Shard | Slug | Size | Iter-0 -> Iter-1 (Δ) | Failing Gate(s) | Workstream(s) | Exact Surgical Iter-2 Fix |
|---:|---|---|---|---|---|---|---|
| 1 | `w1` | `baskerville-manor` | `std` | 5.85 -> **8.75** (+2.90) | GD_FAIL; OVERALL<8.80 (8.75); SUBSCORE<8.5 (A3=8.4) | playfield, lighting | Rotate `B16` dual-zone split vertical/diagonal; open yew-hedge path on `B02-B08`; boost `heroLight` so K1 `D4edge >= 1.17`; dim NW cobbles (`K2 sur/map <= 0.75`) & trim K2.5 yellow `mapY`. |
| 2 | `w1` | `soho` | `std` | 6.13 -> **8.49** (+2.36) | OVERALL<8.80 (8.49); SUBSCORE<8.5 (A2=8.1, A3=8.3, A4=8.4) | conceptPaste, lighting | Regenerate/outpaint west ConceptPaste margin (remove K2 chevron mirror + ghost postbox) & SE frame artifact; lower surround gain + lift playfield so `K2/K2.5 sur/map <= 0.78` (`mapY 95–105`). |
| 3 | `w2` | `globe-theatre` | `std` | 5.87 -> **8.79** (+2.92) | OVERALL<8.80 (8.79); SUBSCORE<8.5 (A2=8.1) | conceptPaste, playfield-optional | Eliminate K2x1.6 bottom-18%/right-20% mirror-pad (upside-down brazier + smeared rafters) & K1 bottom-4% mirror; optional K1 `blue-green-dark ΔE76 23.05 -> >=24.5`. |
| 4 | `w2` | `hanging-gardens` | `std` | 5.83 -> **8.66** (+2.83) | OVERALL<8.80 (8.66); SUBSCORE<8.5 (A2=7.7) | conceptPaste, playfield | Remove 75–100px carved brown double wooden frame on all 4 sides in K1 & K2 (+ K1 bottom mirror); separate `yellow` vs `yellow-light` (`K1 ΔE76 21.53 -> >=26.0`); keep `HG06->11 +1` upright. |
| 5 | `w2` | `raptor-paddock` | `compact` | 5.96 -> **8.83** (+2.87) | GD_FAIL; SUBSCORE<8.5 (A1=8.4) | playfield, conceptPaste-minor, lighting-minor | Reposition `RP18->RP10` one-way chevron east/toward `RP10` 100% clear of Arthur's head in K1 & recolor all 6 chevrons to safety-orange (`#FF6B1A`); trim K1 bottom mirror & K2 `sur/map 0.797 -> <=0.74`. |
| 6 | `w2` | `t-rex-paddock` | `compact` | 5.70 -> **8.93** (+3.23) | SUBSCORE<8.5 (A3=8.3) | lighting | Apply highlight soft-knee + dim upper-left lightning mist/parapet glare ~15–20% so K2x1.6 `sur/map` drops `0.847 -> ~0.70` (playfield & diorama already 8.9–9.2). |
| 7 | `w2` | `yukon` | `compact` | 5.68 -> **8.59** (+2.91) | OVERALL<8.80 (8.59); SUBSCORE<8.5 (A2=7.9) | conceptPaste, playfield, lighting | Remove ~50px brown wooden double frame along K1 left edge + K1 bottom-5% river mirror; separate `brown-ligt` vs `yellow` (`K2 ΔE76 21.93 -> >=26.0`); lower `mapGrade.lift` (`K1 mapClip 0.454% -> <=0.08%`). |
| 8 | `w2` | `yukon-1900` | `compact` | 5.69 -> **8.46** (+2.77) | GD_FAIL; OVERALL<8.80 (8.46); SUBSCORE<8.5 (A1=8.4, A2=8.2, A3=8.1) | playfield, conceptPaste, lighting | Strongly separate `brown-ligt` vs `yellow` (`K1 19.05` / `K2 15.60 -> >=28.0`); lower `heroLight` over `YK02` (`K1 figClip 0.514% -> <=0.10%`); eliminate K1 bottom-7% bridge/barrel mirror. |
| 9 | `w3a` | `fayrlund-forest` | `std` | 5.11 -> **8.44** (+3.33) | OVERALL<8.80 (8.44); SUBSCORE<8.5 (A2=8.1, A3=7.8) | conceptPaste, lighting | Eliminate K1 bottom leaf/fern mirror & K2 right-edge mirror pinch; tame glaring east white-teal mist/water reflection so K2x1.6 `sur/map` drops `1.071 -> <=0.75`. |
| 10 | `w3a` | `hells-kitchen` | `std` | 5.55 -> **8.50** (+2.95) | OVERALL<8.80 (8.50); SUBSCORE<8.5 (A2=7.8) | conceptPaste, lighting | Eliminate 180px K2x1.6 bottom storm-grate mirror-fold (`y~900..1080`) & K1 side/bottom mirrors with continuous wet NYC street; tame hot orange grate & top-right neon (`K1 sur/map 0.747 -> ~0.66`). |
| 11 | `w3a` | `naglfar` | `std` | 5.08 -> **8.63** (+3.55) | OVERALL<8.80 (8.63); SUBSCORE<8.5 (A2=8.1) | conceptPaste, lighting | Eliminate K2x1.6 far-right mast X-mirror (`x~1840..1920`) & K1 bottom ice mirror (`y~1025..1080`); trim `heroLight` specular (`K1 figClip 0.258% -> <=0.10%`). |
| 12 | `w3a` | `sanctum-sanctorum` | `std` | 5.30 -> **8.76** (+3.46) | OVERALL<8.80 (8.76); SUBSCORE<8.5 (A3=8.1) | lighting, conceptPaste, playfield | Apply highlight soft-knee & dim rose window + 5 right-desk oil lamps (`K2 sur/map 0.941 -> <=0.75`); clean K1 bottom-left 55px mirror; carve doorway thresholds under `SS11-12` & `SS23-18`. |
| 13 | `w3a` | `the-raft` | `std` | 5.26 -> **8.81** (+3.55) | GD_FAIL; SUBSCORE<8.5 (A1=8.4) | playfield | Strongly separate `blue` (deep Atlantic cobalt) vs `blue-light` (glacial sky-cyan) on `RF04`/`RF10` so unoccupied K1 `ΔE76` rises `20.02 -> >=28.0` (surround already 9.1). |
| 14 | `w3b` | `mcminnville-or` | `lg` | 5.56 -> **8.06** (+2.50) | OVERALL<8.80 (8.06); SUBSCORE<8.5 (A1=8.3, A2=7.5, A3=7.8, A4=8.4) | conceptPaste, lighting, playfield | Eliminate T2-LG double wooden frame (15–25px on all 4 sides) & lower/weather top-cropped UFO; dim UFO cyan mist/silo (`K2 sur/map 0.974 -> <=0.74`); re-composite `v2` terrain with 8 clean fenced Alien Fields. |
| 15 | `w3b` | `point-pleasant` | `lg` | 4.98 -> **8.61** (+3.63) | GD_FAIL; OVERALL<8.80 (8.61); SUBSCORE<8.5 (A1=7.8) | playfield, lighting | Re-composite `v2` playfield so water passes EXCLUSIVELY beneath the 4 riveted bridges (`PP12-13`, `PP28-35`, `PP26-32`, `PP23-30`) with ZERO water on non-bridge edges (`PP22-29..PP35-42`); soften Silver Bridge mist (`K2 sur/map 0.846 -> <=0.74`). |
| 16 | `w3b` | `sunnydale-high` | `std` | 5.75 -> **8.26** (+2.51) | GD_FAIL; OVERALL<8.80 (8.26); SUBSCORE<8.5 (A1=8.3, A2=7.6, A4=8.2) | conceptPaste, playfield | Repaint east ConceptPaste apron to remove flat `#000000` cutaway roof slab & pillar top; paint sunlit arched doorways/steps under `SH02-03`, `SH03-06`, `SH02/05-10`, `SH21-25`, and west corridor (`SH08-04/13`, `SH13-17`). |
| 17 | `w3b` | `the-bronze` | `std` | 5.33 -> **8.60** (+3.27) | GD_FAIL; OVERALL<8.80 (8.60); SUBSCORE<8.5 (A1=7.9) | playfield, lighting-minor | Re-composite `v2` playfield with physical club barriers/props across non-adjacent voids (`TB17-24/18`, `TB13-24`, `TB14-19`, `TB26-33`, pink vs green) & open doorways at `TB30-31`, `TB28-29` (keep 9.1 surround). |

### Exact 17 Iter-2 Slugs (Grouped by Ownership)

- **11 Playfield Updates (`@playfield-compositor`):** `baskerville-manor`, `yukon`, `yukon-1900`, `hanging-gardens`, `raptor-paddock`, `the-raft`, `sunnydale-high`, `sanctum-sanctorum` (8 immediate) + `the-bronze`, `mcminnville-or`, `point-pleasant` (3 on `v2` terrain).
- **6 ConceptPaste / Lighting-Only Maps (playfields already PASS `A1 >= 8.8` & `GD PASS`):** `soho`, `globe-theatre`, `t-rex-paddock`, `hells-kitchen`, `fayrlund-forest`, `naglfar`.
- **Total Iter-2 UE5 Re-Import & Re-Render Scope:** Exact **17 maps** (`11 std`, `4 compact`, `2 lg`); the **12 passing maps** remain untouched.

## Systemic Iter-2 Patterns & Metrics Harness Bug

1. **ConceptPaste Mirror-Fold Outpaint Seams (`A2 < 8.5` on 7 maps):** Reflect-padding on `PlateB` creates obvious upside-down or X-mirrored objects in K2x1.6/K1 margins (`soho`, `globe-theatre`, `yukon`, `yukon-1900`, `hells-kitchen`, `fayrlund-forest`, `naglfar`, plus minor K1 edge on `sanctum-sanctorum`). Replace mirror-padding with wide-margin `v2` surrounds + smooth dark atmospheric clamp/vignette.
2. **Double Wooden Frame Protrusion & Cutaway Slab (`A2 < 8.5` on 4 maps):** Painted brown wood borders extend outside `SM_MapFrame002` / `SM_MapFrame002_LG` on `hanging-gardens`, `yukon`, and `mcminnville-or`; `sunnydale-high` has a flat `#000000` east cutaway roof slab.
3. **Localized K2x1.6 Surround Glare & Hero-Light Balance (`A3 < 8.5` on 6 maps):** While **29/29** maps now pass K1 `surroundOverMap <= 0.756`, K2x1.6 still exceeds `0.80` on 7 Iter-2 maps (`fayrlund-forest` `1.071`, `soho` `1.027`, `mcminnville-or` `0.974`, `sanctum-sanctorum` `0.941`, `baskerville-manor` `0.861`, `t-rex-paddock` `0.847`, `point-pleasant` `0.846`; plus optional polish on passing `navy-pier` `0.848`). Apply Reinhard highlight soft-knee compression (`L > 0.68`) + per-map gain/hero-light trims (`baskerville-manor` `D4edge 1.1391 -> >=1.17`, `yukon-1900` `figClip 0.514% -> <=0.10%`, `naglfar` `figClip 0.258% -> <=0.10%`, `yukon` `mapClip 0.454% -> <=0.08%`).
4. **Critical Metrics Harness Bug (`tools/art/map_surface/render_all_29_boards_ue5.py:454`):** Regex `r"SHOT fighter id=(\S+)"` misses `SHOT fighter f-0-hero pos=...` (no `id=`), leaving occupied single-zone circles unskipped and sampling grey 3D miniatures as zone colors on `kaer-morhen` (reported `11.29/9.46` vs true unoccupied `35.57` `blue-medium/gray` and min `23.33/26.40`), `fayrlund-forest` K2 (reported `20.54` vs true `34.42`), and `sanctum-sanctorum` K2 (reported `22.54` vs true `35.59`). Changing the regex to `r"SHOT fighter (?:id=)?(\S+)"` fixes all three false-fails immediately (whereas `the-raft` K1 `20.02` and `yukon-1900` `19.05/15.60` ARE genuine unoccupied failures).

## Quantitative Metric Gate Progress (Iter-0 -> Iter-1)

- **Non-Anchor Perimeter Intrusions (`intrusions > 0`):** `3 -> 0` (**27/27** non-anchor maps now `intrusions = 0`; only locked anchor `sarpedon` retains `4`).
- **Under-Lit Playfields (`K1 mapY < 75`):** `13 -> 0` (**29/29** maps now `89.8–114.2`).
- **K1 Surround Glare (`K1 surroundOverMap > 0.80`):** `4 -> 0` (**29/29** maps now `<= 0.756`).
- **Ring Contrast (`ringDL50` Pass in K1 & K2x1.6):** `27/29 -> 29/29` (**100% PASS**; `33.1–50.2` K1, `32.7–54.9` K2x1.6).
- **Jaccard Gate:** `28/29 -> 29/29` (**100% PASS**, including `marmoreal = 0.452`).
- **Genuine Unoccupied `ΔE76` Failures (`< 23.2`, non-anchors):** Hard FAIL (`< 20.0` or GD FAIL) = `yukon-1900` (`19.05/15.60`), `the-raft` (`20.02` K1); Sub-23.2 advisory = `hanging-gardens` (`21.53` K1), `yukon` (`21.93` K2), `globe-theatre` (`23.05` K1).
- **Hero / Map Highlight Clipping Outliers:** `yukon-1900` K1 `figClip = 0.514%` (FAIL), `yukon` K1 `mapClip = 0.454%`, `naglfar` K1 `figClip = 0.258%`, `baskerville-manor` K1 `figClip = 0.234%` + `D4edge = 1.1391 < 1.15` (FAIL).
