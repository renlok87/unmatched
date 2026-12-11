# Muhammad Ali — Next-Level Modular Hero (`ASSET-MUHAMMAD-ALI-001`)

- **Roster Key:** `MuhammadAli` (`ownerHeroSlug: "muhammad-ali"`, `#09`)
- **UE 5.9 Content Root:** `/Game/Experiments/MuhammadAliModular`
- **Tripo3D Full-Body / Statue Reuse:** **0%** (LLM-authored anatomical brief [`BLENDER_CHARACTER_BRIEF.md`](BLENDER_CHARACTER_BRIEF.md) + 100% real UE 5.9 MetaHuman body & face)
- **Cross-Hero Asset Reuse:** **0%** (dedicated master materials `M_MuhammadAliPBR_V2` / `M_MuhammadAliSkin_SSS`, Burley SSS profile `SSP_MuhammadAli_Skin`, dedicated textures, rigs, animations, and VFX)

## Production Stack
1. **Real UE 5.9 MetaHuman Body & Face (`00_export_metahuman_ue5.py` + `01_build_body_face_hair.py`):**
   - Authentic `MHC_AliBoxer_Body_LOD0` + `Head_LOD1` (watertight 92/92 collar weld, 69-bone `ARM_Hero_Master` UE5 humanoid rig, 5-finger articulated hands, 3D eyes/eyelids/lashes, `Lookdev_UHM` 4K dermal pore & region-noise maps, Cycles OptiX 2K HP→LP normal/AO bake, real UE 5.9 `MSM_SUBSURFACE_PROFILE` Burley SSS).
2. **Real Hair Library (`01_build_body_face_hair.py`):**
   - Blender 5.2 Essentials Procedural Hair Nodes (`Generate Hair Curves` + `Curl Hair Curves` + `Frizz Hair Curves`) generating volumetric 4C tightly-coiled hair cards with squared barbershop shape-up, smooth feathered temple/sideburn skin-fade, 64 directional 3D eyebrow strand cards, and upper eyelash ribbons.
3. **Fab.com Motifect Humanoid Boxing Animations (`02_animate_body_fab.py`):**
   - 7 combat clips @ 24 fps (`Idle` 2.50s, `WalkCycle` 1.00s, `LungeAttack` 0.6667s w/ `US08ContactAnimNotify` @ 0.2917s, `HitReact` 0.8333s, `DefenseBlock` 1.00s, `DeathSettle` 1.3333s, `Victory` 1.50s), orthodox boxing guard, plinth-grounded across every frame.
4. **Modular Gear, Cloth-Sim & 3 Skins (`03_dress_and_export_blender.py` + `04_ue5_import_and_render.py`):**
   - **Classic (`The Greatest — Classic Ring`):** Warm ivory Everlast satin boxing trunks w/ 5-row gathered elastic waistband & bold front-visible black stripes, pebbled crimson Everlast leather gloves w/ double white piping & underside wrist laces, tall calf-hugging laced white leather boxing boots, two-tier dark slate pedestal (`Z=[0, +21.0cm]`).
   - **Rumble in the Jungle (`Championship Gold`):** Jet-black satin trunks w/ metallic 24K gold stripes, metallic championship gold gloves, black/gold boots, and real Blender Cloth-Sim draped plush terrycloth championship ring towel (`SK_MuhammadAli_Towel`, 83,968 polys, verified live `Idle` zero-clipping clearance).
   - **5th Street Gym (`Sparring`):** Cobalt/crimson satin trunks & boots, gloves hidden to expose 5-finger MetaHuman fists wrapped in 100% symmetric conformal MetaHuman-cloned woven cotton gauze hand wraps (`SK_MuhammadAli_HandWraps`, 16,234 polys, live `Idle` LBS-verified).
5. **UE 5.9 Look-Dev, Native Combat CPD 12/13/14 & Live Marmoreal 55° Board (`04..07`):**
   - 8 LOD0-locked meshes (`SK_Body`, `SK_Hair`, `SK_Trunks`, `SK_Gloves`, `SK_Boots`, `SK_Towel`, `SK_HandWraps`, `SM_Pedestal`), `hand.R` socket verified at `0.0 cm` error, `47/47` textures `never_stream=True`, native CPD 12 (`HitTint`), CPD 13 (`Dissolve`), CPD 14 (`DissolveStyle`) verified by material graph, and live 55° Marmoreal board integration (`modular_scale: 0.4111`, strictly read-only `S08Arena.umap`).

## Final QA & Blind Visual Sign-Off (V42b — 2026-12-11)
- **Blender Strict Audit (`work/blend_qa_audit.json`):** `PASS` (`0 P0`, 69 bones, 0 NaN/ngons/zero-weight verts)
- **UE 5.9 Live Audit (`work/ue5_qa_audit.json`):** `PASS` (`0 P0`, `0` missing uasset refs, `protected_clean: true`, all 3 skins + CPD 12/13/14 runtime-verified)
- **Cold Zero-Hint Blind AAA Art Director Review (R38):** **`8.94 / 10.00` — `SHIP` (`0 P0`)**
  - Face, Likeness & Hair (25%): `8.6 / 10.0`
  - Body Anatomy, Skin Shading & Plinth (20%): `9.1 / 10.0`
  - Boxing Gear, Fabrics & Hands (15%): `8.7 / 10.0`
  - Animations & Silhouette Readability (15%): `9.2 / 10.0`
  - Modular Skins & Variety (10%): `9.0 / 10.0`
  - Combat VFX & Marmoreal 55° Board Integration (15%): `9.2 / 10.0`

## Live UE 5.9 Renders
- `renders/01_turnaround_4views.png` (`1920x1080`)
- `renders/02_closeup_head_hands.png` (`1920x1920`)
- `renders/03_animations_strip.png` (`2048x620`)
- `renders/04_skins_strip.png` (`1920x1080`)
- `renders/05_combat_vfx_hittint_dissolve.png` (`1920x1080`)
- `renders/06_marmoreal_board_55deg.png` (`1920x1080`)
