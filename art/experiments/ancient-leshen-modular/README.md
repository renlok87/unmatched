# `#05 Ancient Leshen` (`ASSET-ANCIENT-LESHEN-001`) — Hybrid Rapid-Modular Hero

Production-verified modular 3D hero miniature built for **Unmatched** (`UE 5.9` + `Blender 5.2`) under `/Game/Experiments/AncientLeshenModular/` with **0% reuse** from any other project hero.

> **In-Game Activation Note:** Modular miniatures activate in Unmatched via **Graphics → Next Level models** or the `-S08ModularNextLevel` launch flag (`S08HeroesV2::ModularEnabled()`). When disabled, `S08HeroesV2.json`'s legacy `stage: "TabletopMetal"` (`SK_AncientLeshen_TabletopMetal` + 4 `H2Anim` clips, verified via `Unmatched.S08.HeroesV2.Registry+Assets+Actor`) remains the active default fallback.

## Summary & Speedup vs 40h Manual Baseline
- **Initial zero-to-verified hero build:** **37m 03s** (`64.8×` faster than 40h baseline; `2m 41s` active compute)
- **Repeatable per-hero build + render compute:** **2m 31s** (`57.48s` Blender 12-gate build + `67.67s` UE5 Import & 5 Studio Sheets + `26.18s` Read-Only Marmoreal 55° Capture — **`951.6×` repeatable compute speedup**)
- **Blind Visual QA Streak:** **8 consecutive independent zero-hint `SHIP` verdicts** (`R20–R27`, peak **`9.1 / 10.0 SHIP`**, **0 P0 blockers**, Concept Fidelity up to **`9.5 / 10.0`**)
- **Live Gameplay & UE 5.9 Verification:** `12/12` Blender QA gates, pedestal seated natively at `Z = [0.0, +11.8 cm]` (`figureTopUU = 191.8`, `boundsTopUU = 253.38`, `ModularScale = 0.4473`) verified visually in real `AS08FighterActor` Marmoreal `-Bench -S08ModularNextLevel` (`modular=1`, `parts=7`, `props=3`, `clips=7/7`), `79/79` `S08HeroesV2.json` `.uasset` refs (`76` unique, `0` missing), `49/49` unique textures `never_stream=True` (including derived feather-barb Normal & satin Roughness maps for Fab crows), `12/12` meshes (`8 SK + 4 SM`) `LOD0`-locked via UE5 Subsystems with zero fallbacks, `0.0 cm` live socket readback across `hand.R` + 3 crow sockets, live `US08ContactAnimNotify` @ `0.3333s` (frame 8 @ 24fps), `Unmatched.S08.Modular.Registry` & `CombatLifecycle` **`Success`**, formal state-machine proof `leshen-lifecycle` (`holds`, exhaustive, **98.7% mutation kill rate 296/300**).

## Pipeline & Files
- **Brief & Provenance:** [`HERO_BRIEF.md`](HERO_BRIEF.md), [`CREDITS-fab.md`](CREDITS-fab.md) (2 consumed Free `NoAI: No` Fab.com assets tracked in `external_sources/` + CC0 AmbientCG 2K PBR + fresh 69-bone MPFB2 CC0 rig + Ancient Leshen's own Tripo H2 sculpt)
- **4-Script Architecture (`scripts/`):**
  1. [`01_build_ancient_leshen_blender.py`](scripts/01_build_ancient_leshen_blender.py) — Headless Blender 5.2 modular builder (source preflight, mtime-aware texture extraction + Fab crow Normal/Roughness generation, 8 SKs, 4 SMs, 69 bones, Dual-UV, 7 clips @ 24fps, 12 fail-fast QA gates, native `+11.8 cm` pedestal Z lift)
  2. [`02_ue5_import_and_render.py`](scripts/02_ue5_import_and_render.py) — UE 5.9 CM FBX import, `49/49` `never_stream=True`, `LOD0`-lock, `M_LeshenPBR_V2` (CPD 12 `HitTint`, CPD 13/14 `AshDissolve`, `IceCrystalMode`), 3 curated skins (`classic`, `frostwood`, `ashen_blight`), 5 studio sheets (`01`..`05`)
  3. [`03_ue5_marmoreal_board_capture.py`](scripts/03_ue5_marmoreal_board_capture.py) — **Read-only** 55° Marmoreal tabletop capture spawned natively at `Z = 0.0` (`06_marmoreal_board_55deg.png`, never saves `S08Arena.umap`)
  4. [`04_verify_ancient_leshen_live_ue5.py`](scripts/04_verify_ancient_leshen_live_ue5.py) + [`sync_s08_heroes_v2.py`](scripts/sync_s08_heroes_v2.py) + [`run_all.ps1`](scripts/run_all.ps1) — Zero-fallback UE 5.9 live verifier, live `AS08FighterActor` Marmoreal `-Bench` test, `S08HeroesV2.json` sync, backup log pruning, and UE5 Automation runner (supports optional `$env:BLENDER_EXE` / `$env:UE_ROOT`)
- **Formal Contract Verification:** [`scripts/leshen_contract.mjs`](scripts/leshen_contract.mjs) & [`verify/leshen-contract-check.mjs`](verify/leshen-contract-check.mjs)
- **Metrics & Renders:** [`metrics.json`](metrics.json) and `renders/01_turnaround_4views.png` .. `renders/06_marmoreal_board_55deg.png`

## Run End-to-End
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "art\experiments\ancient-leshen-modular\scripts\run_all.ps1"
```
> Generated intermediates (`export/`, `textures/`, `work/`) are gitignored via `.gitignore`; re-running `run_all.ps1` regenerates tracked reference sheets under `renders/01..06_*.png` with minor GPU raster variance.
