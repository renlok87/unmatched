# All 29 Unmatched Maps — Adversarial Game Designer & Art Director Review Archive (2026-12-05)

Live **Unreal Engine 5.9** (Win64 Development, DX12 SM6 High Lumen TSR 100%) 4-iteration visual & gameplay sign-off archive upgrading all **27 non-anchor boards** to the collector's-edition painted 3D-relief diorama parity of the two locked gold anchors **`marmoreal` (9.22)** and **`sarpedon` (9.05)**.

> **Final Sign-Off (Iteration 4):** **29 / 29 PASS (100.0%)** · **29 / 29 Game Designer PASS (100.0%)** · **Mean Overall `9.00`** (`260.86 / 29 = 8.9952`, min `8.85` `fayrlund-forest`, max `9.22` `marmoreal`, non-anchor max `9.12` `venice` / `kaer-morhen`) · **92 / 92 UE 5.9 S08 Automation Tests PASS** · **0 Iter-5 rework required**.

![All 29 Unmatched Maps — Iteration 4 Grand Finale (K1 Live UE 5.9)](./iter-04/sheet_iter4_all29.jpg)

---

## Release Gate & Adversarial Rubric

- **Calibrated Gold Anchors (never overwritten):** `marmoreal` (`9.22`, GD PASS) and `sarpedon` (`9.05`, GD PASS).
- **Release Target Gate:** `8.80 <= overall <= 9.50`, every Art Director axis `>= 8.5`, and `gameDesigner.verdict == "PASS"`.
- **Art Director Weighted Rubric:** `A1 Playfield Craft (25%)` + `A2 Diorama Composition (25%)` + `A3 Lighting & Atmosphere (20%)` + `A4 Material Realism (15%)` + `A5 Thematic Cohesion (15%)`.
- **Quantitative Live UE 5.9 Gates:** `K1 ΔE76 >= 23.2`, `K1 ΔL* >= 30.0`, `Map Clip% <= 0.50%`, `Jaccard < 0.500`, `missingMeshes = 0`, `missingFx = 0`, `0px` K1/K2×1.6 UV clamp.

---

## Iteration-by-Iteration Progression (`Iter-0 -> Iter-4`)

| Iteration | Passing Target (`8.80–9.50` + GD PASS) | Game Designer PASS | Mean Overall (All 29) | Non-Anchor Mean (27) | Min / Max Overall | Key Milestone & Artifacts |
|---|---:|---:|---:|---:|---|---|
| **Iter-0 (Baseline)** | **2 / 29** (6.9%) | 2 / 29 | **5.81** | 5.57 | `4.98` / `9.22` | Pre-upgrade baseline audit ([summary](./iter-00/review-summary.md) · [json](./iter-00/review-summary.json)) |
| **Iter-1 (Universal ConceptPaste + 4K Playfields)** | **12 / 29** (41.4%) | 22 / 29 | **8.77** | 8.75 | `8.06` / `9.22` | 3 shared relief FBXs + 27 ConceptPaste surrounds + 27 4K Mondo playfields ([summary](./iter-01/review-summary.md) · [metrics](./iter-01/metrics.md) · [sheet](./iter-01/sheet_iter1_all29.jpg)) |
| **Iter-2 (Zero-Mirror Outpaint + Playfield Polish)** | **24 / 29** (82.8%) | 28 / 29 | **8.91** | 8.89 | `8.32` / `9.22` | Eliminated PlateB mirror-fold reflections, locked 29/29 playfields (`A1 >= 8.7`) ([summary](./iter-02/review-summary.md) · [metrics](./iter-02/metrics.md) · [sheet](./iter-02/sheet_iter2_all29.jpg)) |
| **Iter-3 (Anti-Scorch Lights + Highlight Soft-Knee)** | **27 / 29** (93.1%) | **29 / 29** (100%) | **8.98** | 8.96 | `8.71` / `9.22` | Resolved `hanging-gardens` HG03 & `globe-theatre` GT02/03 spotlight clip (`0.0%`), tamed `sanctum-sanctorum` K2 glare (`p99=199.6`), upgraded `yukon-1900` ([summary](./iter-03/review-summary.md) · [metrics](./iter-03/metrics.md) · [sheet](./iter-03/sheet_iter3_all29.jpg)) |
| **Iter-4 (Grand Finale — 0px K2×1.6 Clamp)** | **29 / 29** (100.0%) | **29 / 29** (100%) | **9.00** | **8.98** | **`8.85` / `9.22`** | Eliminated final K2×1.6 UV clamp on `mcminnville-or` (`+320px` starry sky, `8.96`) & `globe-theatre` (`v4` interior, `9.07`) ([summary](./iter-04/review-summary.md) · [metrics](./iter-04/metrics.md) · [sheet](./iter-04/sheet_iter4_all29.jpg)) |

---

## Final Iteration-4 Deliverables & Contact Sheets

- **Final Executive Review:** [`iter-04/review-summary.md`](./iter-04/review-summary.md) · [`iter-04/review-summary.json`](./iter-04/review-summary.json) · [`iter-04/shard-final2.json`](./iter-04/shard-final2.json)
- **Live UE 5.9 Quantitative Gate Report (29/29):** [`iter-04/metrics.md`](./iter-04/metrics.md) · [`iter-04/metrics.json`](./iter-04/metrics.json)
- **Contact Sheets:**
  - All 29 boards (K1): [`iter-04/sheet_iter4_all29.jpg`](./iter-04/sheet_iter4_all29.jpg)
  - Iteration-4 updated pair (K1 & K2×1.6): [`iter-04/sheet_iter4_2updated.jpg`](./iter-04/sheet_iter4_2updated.jpg) · [`iter-04/sheet_iter4_2updated_K2.jpg`](./iter-04/sheet_iter4_2updated_K2.jpg)
  - Iteration-3 updated 5-map pair: [`iter-03/sheet_iter3_5updated.jpg`](./iter-03/sheet_iter3_5updated.jpg) · [`iter-03/sheet_iter3_5updated_K2.jpg`](./iter-03/sheet_iter3_5updated_K2.jpg)
  - Iteration-2 updated 17-map pair: [`iter-02/sheet_iter2_17updated.jpg`](./iter-02/sheet_iter2_17updated.jpg) · [`iter-02/sheet_iter2_17updated_K2.jpg`](./iter-02/sheet_iter2_17updated_K2.jpg)
- **Per-Board Live Renders:** `iter-04/<slug>/bench-K1-1920x1080.jpg`, `iter-04/<slug>/bench-K2x1p6-1920x1080.jpg` (plus `bench-K2x2p5-1920x1080.jpg` on Wave-0/1 boards `marmoreal`, `sarpedon`, `soho`, `baskerville-manor`, `sherwood-forest`), synced to all 29 `docs/art-pipeline/map-kits/<slug>/map.json` Art Hub manifests.
