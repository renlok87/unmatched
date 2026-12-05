# Iteration-0 Adversarial Review Scorecard — All 29 Unmatched Maps

- **Date:** 2026-12-05 (Iteration 0 Baseline)
- **Reviewers:** Independent Adversarial Game Designer + Art Director (`review-iter0-w1`, `review-iter0-w2`, `review-iter0-w3a`, `review-iter0-w3b`)
- **Calibrated Gold Anchors:** `marmoreal` (**9.22**, GD PASS) & `sarpedon` (**9.05**, GD PASS)
- **Release Target Gate:** Overall **8.80–9.50**, every Art Director axis **>= 8.5**, Game Designer verdict **PASS**
- **Rubric Weights:** `A1 Playfield Craft 25%` · `A2 Diorama Composition 25%` · `A3 Lighting & Atmosphere 20%` · `A4 Material Realism 15%` · `A5 Thematic Cohesion 15%`
- **Machine-Readable Outputs:** [`review-summary.json`](./review-summary.json) · [`iter-01-rework-checklist.json`](../iter-01-rework-checklist.json)

## Executive KPI Summary

| Metric | All 29 Maps | Passing Anchors (2) | Requiring Iter-1 Overhaul (27) |
|---|---:|---:|---:|
| **Map Count** | **29** | **2** (`2/29` = 6.9%) | **27** (`27/29` = 93.1%) |
| **Game Designer PASS / FAIL** | 2 PASS / 27 FAIL | 2 PASS / 0 FAIL | 0 PASS / 27 FAIL |
| **Mean Overall Score** | **5.81** | **9.14** | **5.57** |
| **Min Overall Score** | `point-pleasant` (4.98) | `sarpedon` (9.05) | `point-pleasant` (4.98) |
| **Max Overall Score** | `marmoreal` (9.22) | `marmoreal` (9.22) | `soho` (6.13) |
| **Mean A1 — Playfield Craft (25%)** | 5.94 | 9.35 | 5.69 |
| **Mean A2 — Diorama Composition (25%)** | 5.62 | 9.05 | 5.37 |
| **Mean A3 — Lighting & Atmosphere (20%)** | 5.90 | 8.95 | 5.67 |
| **Mean A4 — Material Realism (15%)** | 5.80 | 9.00 | 5.57 |
| **Mean A5 — Thematic Cohesion (15%)** | 5.82 | 9.30 | 5.57 |
| **Board Size Split (`std` / `compact` / `lg`)** | 20 / 7 / 2 | 2 / 0 / 0 | **18 / 7 / 2** |

## Per-Wave Breakdown

| Shard | Wave | Maps | Passing | GD PASS | Mean A1 | Mean A2 | Mean A3 | Mean A4 | Mean A5 | Mean Overall | Min | Max |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `w1` | Wave 0/1 | 5 | 2/5 | 2/5 | 7.04 | 7.02 | 7.18 | 7.08 | 7.22 | **7.10** (non-anchor: 5.74) | `sherwood-forest` (5.23) | `marmoreal` (9.22) |
| `w2` | Wave 2 | 10 | 0/10 | 0/10 | 5.75 | 5.59 | 6.07 | 5.92 | 5.82 | **5.81** | `venice` (5.67) | `raptor-paddock` (5.96) |
| `w3a` | Wave 3a (Marvel + Witcher) | 9 | 0/9 | 0/9 | 5.74 | 5.02 | 5.33 | 5.23 | 5.27 | **5.33** | `naglfar` (5.08) | `hells-kitchen` (5.55) |
| `w3b` | Wave 3b/4 (Buffy + Holiday + Co-op T2-LG) | 5 | 0/5 | 0/5 | 5.56 | 5.36 | 5.28 | 5.32 | 5.44 | **5.40** | `point-pleasant` (4.98) | `sunnydale-high` (5.75) |

## Full 29/29 Map Scorecard (Sorted by Wave & Slug)

| # | Wave | Slug | Size | GD | A1 | A2 | A3 | A4 | A5 | Overall | Target | K1 `mapY` / `sur/map` | Min `ΔE76` (K1 / K2) | Top Iteration-0 Blocker / Defect |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| 1 | `w1` | `baskerville-manor` | `std` | FAIL | 5.5 | 6.0 | 6.1 | 5.7 | 6.0 | **5.85** | FAIL | 66.3 / 0.66 | 49.7 / 42.6 | Invisible 4 Secret Passages (`B01/B06/B17/B26`); frame-piercing bookcases (`intrusions=1`); 51px circle dual-zone occlusion; K2 `sur/map=0.935` |
| 2 | `w1` | `marmoreal` | `std` | **PASS** | 9.4 | 9.0 | 9.3 | 9.0 | 9.4 | **9.22** | **PASS** | 111.5 / 0.63 | 23.0 / 25.6 | **PASS (Gold Anchor)** — optional P2: north `portal-glow` jaccard 0.50 & K1 blue-violet `ΔE76=23.04` |
| 3 | `w1` | `sarpedon` | `std` | **PASS** | 9.3 | 9.1 | 8.6 | 9.0 | 9.2 | **9.05** | **PASS** | 105.3 / 0.38 | 24.2 / 22.9 | **PASS (Gold Anchor)** — optional P1: lift K1 `sur/map=0.376->0.55+` & nudge 4 perimeter bbox `intrusions->0` |
| 4 | `w1` | `sherwood-forest` | `std` | FAIL | 5.0 | 5.2 | 5.3 | 5.6 | 5.2 | **5.23** | FAIL | 59.3 / 0.49 | 28.7 / 28.6 | 51px circle occlusion swallows `S04`/`S23`; blank starts; bare mud void (`mapY=59.3`, `coolFrac=0.0`); `intrusions=1` |
| 5 | `w1` | `soho` | `std` | FAIL | 6.0 | 5.8 | 6.6 | 6.1 | 6.3 | **6.13** | FAIL | 62.9 / 0.66 | 26.5 / 26.8 | Split-brain invisible 4 Secret Passages (`SO02/SO09/SO17/SO25`); blank starts; 51px occlusion; south pier clips frame (`intrusions=1`) |
| 6 | `w2` | `azuchi-castle` | `compact` | FAIL | 5.8 | 5.6 | 6.4 | 6.2 | 6.0 | **5.96** | FAIL | 88.6 / 0.75 | 28.8 / 17.9 FAIL | K2 `ringDL50=22.7` & `ΔE76=17.91` FAIL + `figClip=0.839`; occluded starts; floating slab & 4 outdoor shoji screens |
| 7 | `w2` | `globe-theatre` | `std` | FAIL | 6.0 | 5.5 | 6.2 | 5.9 | 5.8 | **5.87** | FAIL | 75.7 / 0.49 | 28.9 / 31.1 | Occluded starts `1`/`2`; bleached `GT03` & K2 `figClip=0.583`; floating grass slab over black void + cloned boxes/statues |
| 8 | `w2` | `hanging-gardens` | `std` | FAIL | 5.9 | 5.7 | 5.8 | 5.8 | 6.0 | **5.83** | FAIL | 108.2 / 0.77 | 23.5 / 39.9 | Microscopic K1-illegible `+1` High Ground badges on flat non-tiered board; occluded starts; mirrored Lego arches & neon bushes |
| 9 | `w2` | `heorot` | `compact` | FAIL | 5.7 | 5.6 | 6.2 | 5.9 | 5.8 | **5.82** | FAIL | 82.9 / 0.72 | 37.7 / 33.6 | **CRITICAL:** 4 red closed bars + debug labels `D1–D4` contradict 3-portable-doors start-OPEN rules; K2 `sur/map=0.912`; recycled sand tray |
| 10 | `w2` | `king-solomons-mine` | `compact` | FAIL | 5.8 | 5.8 | 6.2 | 6.1 | 5.9 | **5.94** | FAIL | 60.5 / 0.63 | 42.2 / 37.5 | K2 `ringDL50=29.2` FAIL; UE ring clips `KS02` keyhole; dark playfield (`mapY=56.6`); outdoor ocean surf in underground mine |
| 11 | `w2` | `raptor-paddock` | `compact` | FAIL | 5.9 | 5.7 | 6.2 | 6.0 | 6.1 | **5.96** | FAIL | 81.0 / 0.48 | 29.2 / 34.9 | **CRITICAL:** Arthur on `RP18` hides `RP18->RP10` drop in K1; hazard pit box excludes `RP10`; occluded starts; floating slab & fence stubs |
| 12 | `w2` | `t-rex-paddock` | `compact` | FAIL | 5.6 | 5.5 | 5.9 | 5.8 | 5.8 | **5.70** | FAIL | 64.4 / 0.43 | 27.2 / 48.8 | Adjacent spans vary `1.83x` (`150–274px`) breaking 2-space Large Fighter fit; dark (`mapY=64.4`, `surY=27.7`); recycled raptor tray |
| 13 | `w2` | `venice` | `std` | FAIL | 5.5 | 5.4 | 6.1 | 5.9 | 5.6 | **5.67** | FAIL | 96.5 / 0.68 | 13.6 FAIL / 41.4 | **CATASTROPHIC:** `VN10` has 0 printed edges (`VN05-VN10`/`VN06-VN10` missing); K1 `ΔE76=13.56` FAIL; bridge on dry stone & dry-land ship |
| 14 | `w2` | `yukon` | `compact` | FAIL | 5.6 | 5.6 | 5.9 | 5.8 | 5.5 | **5.68** | FAIL | 91.8 / 0.87 | 29.7 / 27.4 | Surround glare (`sur/map=0.866/0.974`); occluded starts; poker-chip rock circles; wrong rippled white beach-sand biome + dry piers |
| 15 | `w2` | `yukon-1900` | `compact` | FAIL | 5.7 | 5.5 | 5.8 | 5.8 | 5.7 | **5.69** | FAIL | 96.9 / 0.86 | 25.4 / 24.1 | Surround glare (`sur/map=0.858/0.919`); zigzag river collides with yellow spaces; occluded starts; trestle clips right tent on beach sand |
| 16 | `w3a` | `fayrlund-forest` | `std` | FAIL | 5.5 | 4.8 | 5.1 | 5.0 | 5.1 | **5.11** | FAIL | 80.0 / 0.63 | 17.4 FAIL / 30.0 | **CRITICAL:** False bridge painted on unconnected `FF20-FF21`; K1 `ΔE76=17.35` FAIL (`brown-medium-orange`); neon-green monoliths |
| 17 | `w3a` | `helicarrier` | `std` | FAIL | 5.8 | 5.0 | 5.5 | 5.3 | 5.3 | **5.39** | FAIL | 67.7 / 0.78 | 39.2 / 30.1 | `HC21`/`HC27` sit over open turbine rotors without catwalks; green mossy cliff edges under flying carrier; monochrome cyan (`cool=0.548`) |
| 18 | `w3a` | `hells-kitchen` | `std` | FAIL | 5.8 | 5.3 | 5.7 | 5.4 | 5.5 | **5.55** | FAIL | 70.4 / 0.53 | 33.9 / 34.1 | `HK21` scheme token collides with `HK20-HK27` edge; all 11 landmarks missing; green cliff skirt under NYC; red water-tower spotlight |
| 19 | `w3a` | `kaer-morhen` | `std` | FAIL | 5.9 | 5.2 | 5.3 | 5.4 | 5.5 | **5.47** | FAIL | 84.5 / 0.72 | 5.7 FAIL / 15.6 FAIL | **CRITICAL:** `blue-medium-gray` `ΔE76` FAIL (`5.73` K1 / `15.62` K2); K2 `sur/map=1.054`; flat cobbles lack parapets for 13 one-way drops |
| 20 | `w3a` | `naglfar` | `std` | FAIL | 5.6 | 4.7 | 5.1 | 5.0 | 4.9 | **5.08** | FAIL | 67.2 / 0.86 | 26.2 / 34.9 | **CRITICAL:** `NG04` cross-teal connector half-clipped & `NG15` burst-orange hits edge; raw UI divider text; K2 `sur/map=0.923`; green cliff skirt |
| 21 | `w3a` | `navy-pier` | `std` | FAIL | 5.7 | 5.0 | 5.5 | 5.3 | 5.2 | **5.35** | FAIL | 86.0 / 0.57 | 30.4 / 36.6 | **CRITICAL:** Both non-junction X-crossings around `NP20` lack overpass break-gaps; `NP01` token crowded; blue containers & green cliff in lake |
| 22 | `w3a` | `sanctum-sanctorum` | `std` | FAIL | 5.8 | 5.1 | 5.0 | 5.2 | 5.3 | **5.30** | FAIL | 60.3 / 0.71 | 33.4 / 29.4 | Harsh diagonal shadow seam across board; missing interior walls/landmarks; neon pink/purple corner blobs & green outdoor moss indoors |
| 23 | `w3a` | `streets-of-novigrad` | `std` | FAIL | 5.8 | 5.2 | 5.6 | 5.4 | 5.4 | **5.49** | FAIL | 78.6 / 0.51 | 33.8 / 37.9 | Edges `SN01-SN02`/`SN26-SN27` cross building roofs; 7+ canal edges lack bridges; K1 `figClip=1.148%` (worst); 7 cloned toy houses |
| 24 | `w3a` | `the-raft` | `std` | FAIL | 5.8 | 4.9 | 5.2 | 5.1 | 5.2 | **5.26** | FAIL | 68.2 / 0.47 | 41.8 / 42.5 | Giant yellow `5` beside Start `1` (`RF25`) mimics start badge; ocean waves under `RF01/14/19`; K1 `figClip=0.448%`; green cliff in Atlantic |
| 25 | `w3b` | `mcminnville-or` | `lg` | FAIL | 5.6 | 5.6 | 5.4 | 5.4 | 5.8 | **5.56** | FAIL | 70.9 / 0.60 | 28.4 / 33.5 | Alien Field borders detach from rule `perimeterSpaces` (`MC01/21/25/38`); weak Villain `5` crest; K2 `sur/map=0.908` & `figClip=0.529%` |
| 26 | `w3b` | `point-pleasant` | `lg` | FAIL | 5.2 | 4.8 | 4.9 | 5.0 | 5.0 | **4.98** | FAIL | 58.2 / 0.49 | 39.9 / 51.2 | **LOWEST (4.98):** River bands cross non-bridge edges; Bridge `1–4` icons match Villain `5`; severe darkness (`mapY=48.4` K2); broken twin Mothman tray |
| 27 | `w3b` | `santas-workshop` | `std` | FAIL | 5.7 | 5.4 | 5.0 | 5.2 | 5.5 | **5.38** | FAIL | 84.2 / 0.97 | 44.9 / 48.1 | Cream scroll line mimics edges across `SW21/22/28/29`; K2 `sur/map=1.022`; no loft stairs vs drops; mint snow puddle & confetti snow |
| 28 | `w3b` | `sunnydale-high` | `std` | FAIL | 5.8 | 5.7 | 5.9 | 5.6 | 5.7 | **5.75** | FAIL | 99.0 / 0.75 | 52.0 / 49.9 | Solid library walls unbroken across `SH16-SH22`/`SH03`; K2 `sur/map=0.938`; floating biscuit slab & twin purple UFO fountains |
| 29 | `w3b` | `the-bronze` | `std` | FAIL | 5.5 | 5.3 | 5.2 | 5.4 | 5.2 | **5.33** | FAIL | 54.0 / 0.56 | 50.2 / 63.3 | Edges pierce solid club walls without doors; severely dark (`mapY=54.0` K1 / `53.4` K2); 4 outdoor bar counters + raw RGB disco puddles |

## Systemic Root Causes (Why 27/29 Maps Missed Target)

1. Playfield Craft (A1, non-anchor mean 5.69 vs anchors 9.35): All 27 non-anchor boards use flat procedural PIL vector diagrams and loud opaque/checkerboard space discs instead of collector-grade hand-illustrated Mondo terrain with textured translucent zone washes, crisp double-bevel ink rings, and architectural walls/obstacles matching non-adjacencies.
2. Diorama Surround Composition (A2, non-anchor mean 5.37 vs anchors 9.05): Nearly all 27 non-anchor surrounds sit on visibly clipped floating rectangular trays over dark void (often with inappropriate green mossy cliff skirts on urban, indoor, ocean, or stratospheric maps) and suffer heavy 100% bilateral mirror cloning of prop kits and misplaced/colliding props.
3. Lighting & Exposure Hierarchy (A3, non-anchor mean 5.67 vs anchors 8.95): Unmotivated neon/RGB point-light puddles (magenta, radioactive green, crimson, cyan) paired with inverted brightness hierarchy (K1/K2 surroundOverMap > 0.80 on baskerville-manor, yukon, yukon-1900, heorot, kaer-morhen, fayrlund-forest, naglfar, sunnydale-high, santas-workshop, mcminnville-or) or severely crushed dark playfields (K1 mapY < 75 on soho, baskerville-manor, sherwood-forest, king-solomons-mine, t-rex-paddock, hells-kitchen, helicarrier, sanctum-sanctorum, the-raft, naglfar, the-bronze, mcminnville-or, point-pleasant).
4. Game Designer Topology & Mechanic Breaks (27/27 non-anchor GD FAIL): Critical playable-rule defects include Venice missing printed edges VN05-VN10 & VN06-VN10; invisible Secret Passages on Soho & Baskerville Manor; Heorot displaying 4 red closed bars + debug labels D1-D4 contradicting 3-portable-doors start-OPEN rules; Fayrlund Forest false painted bridge on unconnected FF20-FF21; Navy Pier un-separated non-junction X-crossings; Raptor Paddock occluded RP18->RP10 one-way drop; Naglfar clipped/colliding deck connectors NG04/NG15; McMinnville misaligned Alien Field borders; Point Pleasant river stripes crossing non-bridge edges; failing adjacent-zone DE76 on Kaer Morhen, Venice, Fayrlund Forest, and Azuchi Castle; and occluded start-space badges on Wave 1/2 maps.

## Critical Metric & Mechanic Failure Rollup (27 Overhaul Maps)

- **Failing Adjacent-Zone `ΔE76` Gate:** K1 = `venice`, `fayrlund-forest`, `kaer-morhen`; K2x1.6 = `azuchi-castle`, `kaer-morhen`
- **Failing K2x1.6 `ringDL50` Gate:** `azuchi-castle`, `king-solomons-mine`
- **Over-Bright Surround (`surroundOverMap > 0.80` in K1 or K2):** 10 maps — `baskerville-manor`, `heorot`, `yukon`, `yukon-1900`, `fayrlund-forest`, `kaer-morhen`, `naglfar`, `mcminnville-or`, `santas-workshop`, `sunnydale-high`
- **Under-Lit Playfield (`K1 mapY < 75`):** 13 maps — `baskerville-manor`, `sherwood-forest`, `soho`, `king-solomons-mine`, `t-rex-paddock`, `helicarrier`, `hells-kitchen`, `naglfar`, `sanctum-sanctorum`, `the-raft`, `mcminnville-or`, `point-pleasant`, `the-bronze`
- **Non-Zero Perimeter Intrusions (`intrusions > 0`):** `baskerville-manor`, `sherwood-forest`, `soho` (plus optional anchor polish on `sarpedon` = 4)
- **Elevated Hero Specular Clipping (`figApproxClipPct > 0.20%`):** `azuchi-castle`, `globe-theatre`, `venice`, `navy-pier`, `streets-of-novigrad`, `the-raft`, `mcminnville-or`, `point-pleasant`, `santas-workshop`
- **Small 51px Space Radius (Pedestal Occlusion):** `baskerville-manor`, `sherwood-forest`, `soho`

## Iteration-1 Handoff (`iter-01-rework-checklist.json`)

All **27** maps scoring `< 8.80` are exported with verbatim `gameDesigner.defects`, `artDirector.reworkOrders`, reconciled `topology.json` + `graph.json` special mechanics, landmarks, and owner action flags in [`../iter-01-rework-checklist.json`](../iter-01-rework-checklist.json):

- **For `@playfield-compositor` (`build_collector_playfields.py`):** 27 collector-grade 4K playfields with textured translucent Mondo circles (`ΔE76 >= 25`, `ringDL50 >= 35`, `mapY 88–112`), outer-rim start badges (`1–4` + crimson Villain `5` on `mcminnville-or` & `point-pleasant`), authoritative edges from `topology.json` (restoring `venice` `VN05-VN10`/`VN06-VN10`), non-junction overpass breaks (`venice`, `navy-pier`), and 100% mechanic signposting across `secretPassages` (3 maps: `baskerville-manor`, `soho`, `king-solomons-mine`), `doors` (`heorot`), `highGroundArrows` (`hanging-gardens`), `oneWayEdges` (3 maps: `kaer-morhen`, `raptor-paddock`, `santas-workshop`), `deckConnectors` (`naglfar`), `conveyorTrack` (`santas-workshop`: `SW16->SW24->SW31->SW32->SW33->SW34`), `itemTokens` (5 Marvel maps), `alienFields` (`mcminnville-or`), `bridges` (`point-pleasant`), `largeFighterSupport` (`t-rex-paddock`), and `variantShortcuts` (`yukon-1900`).
- **For `@cp-pipeline-eng` (`build_universal_concept_paste.py` + UE5 import):** 27 painted 3D-relief `ConceptPaste` surrounds across **18 `std`** (`1337x866`), **7 `compact`** (`1337x742`), and **2 `lg`** (`1637x1131`) boards, auto-calibrated to `sur/map` in `0.55–0.75`, `intrusions = 0`, zero floating slabs/green cliff skirts, zero bilateral mirror cloning, and motivated warm-vs-cool cinema lighting (`figApproxClipPct < 0.10%`).
