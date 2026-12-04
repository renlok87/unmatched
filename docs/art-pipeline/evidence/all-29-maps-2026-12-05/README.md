# All 29 Unmatched Boards — Live UE 5.9 Marmoreal-Parity Evidence (2026-12-05)

Live DX12 SM6 (`-S08RenderPreset=High`, Lumen, TSR 100%, 1920×1080) verification of all **29 playable boards** in Unreal Engine 5.9 across Stages A, B, C, D, and E (`Marmoreal` gold reference + 4 Wave 1 + 5 Wave 2 + 17 Wave 3 + 2 Wave 4 `T2-LG` Large Co-op boards).

## Master Gallery & Contact Sheets

- **All 29/29 Live UE 5.9 Boards (`K1`):** [sheet_all_29_boards.jpg](final/sheet_all_29_boards.jpg)
- **Gold Reference + Wave 1 (`marmoreal`, `soho`, `baskerville-manor`, `sherwood-forest`, `sarpedon`):** [sheet_final_wave1.jpg](final/sheet_final_wave1.jpg) · Baseline: [sheet_phase1_wave1.jpg](baseline/sheet_phase1_wave1.jpg)
- **Wave 2 (`azuchi-castle`, `venice`, `globe-theatre`, `yukon`, `yukon-1900`):** [sheet_final_wave2.jpg](final/sheet_final_wave2.jpg) · Baseline: [sheet_phase1_wave2.jpg](baseline/sheet_phase1_wave2.jpg)
- **Wave 3a (9 boards: `heorot`..`sanctum-sanctorum`):** [sheet_final_wave3a.jpg](final/sheet_final_wave3a.jpg)
- **Wave 3b + Wave 4 `T2-LG` (10 boards: `the-raft`..`point-pleasant`):** [sheet_final_wave3b_4.jpg](final/sheet_final_wave3b_4.jpg)

## Key Deliverables Verified

1. **UE 5.9 Content Imports (0 errors):**
   - Wave 1/2: **115/115** verified CC0/Blender FBXs (`/Game/EnvKit/MapKitLibrary/Wave12/`) + **5/5** themed 4-layer `MI_EnvGround_*` materials (`docs/art-pipeline/map-kits/wave12-ue5-import-report.json`).
   - Wave 3/4 + Stage E `T2-LG`: **91/91** verified CC0/NASA/Blender FBXs (`/Game/EnvKit/MapKitLibrary/Wave34/`) + **`SM_MapFrame002_LG`** & **`SM_EnvTray_T2_LG`** + **19/19** themed 4-layer `MI_EnvGround_*` materials (`docs/art-pipeline/map-kits/wave34-ue5-import-report.json`).
   - All **29/29 `MI_*_MapBoard`** material instances synced to `S08ArtBoardProfiles.json` `mapGrade` (`tools/art/map_surface/sync_mapboard_mis.py`).
2. **Scene Upgrades & Configuration:**
   - Wave 1/2: `tools/art/map_surface/upgrade_wave12_scenes.py` — removed mismatched StarterCC0 suburban placeholder houses (`soho`) and straight-row `shrub_01` (`sherwood-forest`), replaced bare Wave 2 slabs with custom themed `MI_EnvGround_*` + 2-layer atmospheric `backdrop` + Niagara FX + bespoke `SM_W12_*` landmarks.
   - Wave 3/4 + `T2-LG`: `tools/art/map_surface/upgrade_wave34_scenes.py` — upgraded all 19 Wave 3/4 boards with custom themed `MI_EnvGround_*`, 2-layer `backdrop`, Niagara FX, bespoke `SM_W34_*` landmarks, and Stage E `frameAsset`/`trayAsset`/`trayPreset: "T2-LG"` on `mcminnville-or` & `point-pleasant`.
   - Art Hub: all **29/29** `docs/art-pipeline/map-kits/<slug>/map.json` updated with live UE 5.9 `K1` / `K2×1.6` (/ `K2×2.5`) JPEG frames (`tools/art/map_surface/update_all_29_map_json_frames.py`).
3. **Validation & UE 5.9 Automation Test Suite (`92/92 PASS`, 0 failures):**
   - `python -B tools/art/env_kit/layout_check.py --check-tray-all`: **29/29 OK**
   - `python -B tools/art/art_board_fixtures.py check`: **PASS**
   - UBT `UnmatchedEditor Win64 Development`: **Succeeded**
   - UE 5.9 Headless Automation (`automation_all29_final.log`):
     - `Unmatched.S08.BoardArt`: **25/25 PASS** (including `MapAssets` on all 29 synced MIs)
     - `Unmatched.S08.BoardGraph`: **8/8 PASS**
     - `Unmatched.S08.BoardMechanics`: **8/8 PASS** (Secret Passages, Heorot Doors, One-Way Paths, High Ground, Marvel Items, Santa's Workshop Conveyors, `T2-LG` Frame/Tray)
     - `Unmatched.S08.ConceptPaste`: **13/13 PASS**
     - `Unmatched.S08.Diorama`: **9/9 PASS**
     - `Unmatched.S08.EnvLayout` (+ `EnvGround`): **23/23 PASS** (`GroundShipped` on all 29 boards)
     - `Unmatched.S08.HeroLight`: **4/4 PASS**
     - `Unmatched.S08.Hud.Screens.Lobby`: **2/2 PASS**

## Wave 1 Paired HeroLight Gates (`On` vs `-NoHeroLight`)

| Board | K1 D3 Clip% (`<= 0.5%`) | K2×1.6 D3 Clip% (`<= 0.5%`) | K1 D4edge (`>= 1.15`) | K2×1.6 D4edge (`>= 1.15`) |
|---|---:|---:|---:|---:|
| `soho` | `0.036%` (PASS) | `0.036%` (PASS) | `1.207` (PASS) | `1.199` (PASS) |
| `baskerville-manor` | `0.000%` (PASS) | `0.000%` (PASS) | `1.203` (PASS) | `1.258` (PASS) |
| `sherwood-forest` | `0.000%` (PASS) | `0.000%` (PASS) | `1.162` (PASS) | `1.160` (PASS) |
| `sarpedon` | `0.000%` (PASS) | `0.000%` (PASS) | `1.212` (PASS) | `1.212` (PASS) |

## Full 29/29 Quantitative Gate Summary

Full machine-readable measurements: [final/metrics.json](final/metrics.json) · Markdown table: [final/metrics.md](final/metrics.md).

- **29/29** live UE 5.9 captures with `Ref=OK` and `missingMeshes=0 / missingFx=0` (all 24 Wave 2/3/4 boards `intrusions=0`).
- **29/29** pass `ΔL* >= 30.0` (`32.1` to `64.8`, vs gold `marmoreal` `34.9`).
- **28/28** upgraded boards pass `Jaccard < 0.5` (`0.219` to `0.435`).
- **29/29** pass `Map Clip% <= 0.50%` (`0.00%`–`0.46%` on K1; `0.00%`–`0.45%` on K2×1.6).
- **26/29** pass `minAdjZoneDE76 >= 23.2` (`23.5` to `52.0`, incl. `hanging-gardens` `23.5`; `fayrlund-forest` `17.4` brown-medium/orange; `venice` `13.6` & `kaer-morhen` `5.7` reflect fighter silhouette occlusion on pure `violet`/`blue-medium` spawn spaces while all other adjacent zone pairs measure `31.1–138.0`).
