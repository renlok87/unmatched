# `#05 Ancient Leshen` (`ASSET-ANCIENT-LESHEN-001`) — Hybrid Rapid-Modular Hero

Production-verified modular 3D hero miniature built for **Unmatched** (`UE 5.9` + `Blender 5.2`) under `/Game/Experiments/AncientLeshenModular/` with **0% reuse** from any other project hero.

## Summary & Speedup vs 40h Manual Baseline
- **Initial zero-to-verified hero build:** **37m 03s** (`64.8×` faster than 40h baseline; `2m 41s` active compute)
- **Repeatable per-hero build + render compute:** **2m 31s** (`54.49s` Blender 12-gate build + `70.61s` UE5 Import & 5 Studio Sheets + `26.24s` Read-Only Marmoreal 55° Capture — **`951.5×` repeatable compute speedup**)
- **Blind Visual QA Streak:** **8 consecutive independent zero-hint `SHIP` verdicts** (`R20–R27`, peak **`9.1 / 10.0 SHIP`**, **0 P0 blockers**, Concept Fidelity up to **`9.5 / 10.0`**)
- **UE 5.9 & Formal Verification:** `12/12` Blender QA gates, `79/79` `S08HeroesV2.json` `.uasset` refs (`76` unique, `0` missing), `47/47` textures `never_stream=True`, `8/8` SKs `LOD0`-locked, `0.0 cm` socket readback across `hand.R` + 3 crow sockets, `US08ContactAnimNotify` @ `0.3333s` (frame 8 @ 24fps), `Unmatched.S08.Modular.Registry` & `CombatLifecycle` **`Success`**, formal state-machine proof `leshen-lifecycle` (`holds`, exhaustive, **98.7% mutation kill rate 296/300**).

## Pipeline & Files
- **Brief & Provenance:** [`HERO_BRIEF.md`](HERO_BRIEF.md), [`CREDITS-fab.md`](CREDITS-fab.md) (3 Free `NoAI: No` Fab.com assets + CC0 AmbientCG 2K PBR + fresh 69-bone MPFB2 CC0 rig + Ancient Leshen's own Tripo H2 sculpt)
- **4-Script Architecture (`scripts/`):**
  1. [`01_build_ancient_leshen_blender.py`](scripts/01_build_ancient_leshen_blender.py) — Headless Blender 5.2 modular builder (8 SKs, 4 SMs, 69 bones, Dual-UV, 7 clips @ 24fps, 12 fail-fast QA gates)
  2. [`02_ue5_import_and_render.py`](scripts/02_ue5_import_and_render.py) — UE 5.9 CM FBX import, `never_stream=True`, `LOD0`-lock, `M_LeshenPBR_V2` (CPD 12 `HitTint`, CPD 13/14 `AshDissolve`, `IceCrystalMode`), 3 curated skins (`classic`, `frostwood`, `ashen_blight`), 5 studio sheets (`01`..`05`)
  3. [`03_ue5_marmoreal_board_capture.py`](scripts/03_ue5_marmoreal_board_capture.py) — **Read-only** 55° Marmoreal tabletop capture (`06_marmoreal_board_55deg.png`, never saves `S08Arena.umap`)
  4. [`04_verify_ancient_leshen_live_ue5.py`](scripts/04_verify_ancient_leshen_live_ue5.py) + [`sync_s08_heroes_v2.py`](scripts/sync_s08_heroes_v2.py) + [`run_all.ps1`](scripts/run_all.ps1) — Live UE 5.9 verification, `S08HeroesV2.json` sync, and UE5 Automation runner
- **Formal Contract Verification:** [`scripts/leshen_contract.mjs`](scripts/leshen_contract.mjs) & [`verify/leshen-contract-check.mjs`](verify/leshen-contract-check.mjs)
- **Metrics & Renders:** [`metrics.json`](metrics.json) and `renders/01_turnaround_4views.png` .. `renders/06_marmoreal_board_55deg.png`

## Run End-to-End
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "art\experiments\ancient-leshen-modular\scripts\run_all.ps1"
```
