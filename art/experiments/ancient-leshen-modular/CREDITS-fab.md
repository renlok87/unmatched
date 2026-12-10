# External Free Asset Credits & Provenance — Ancient Leshen Modular (`ASSET-ANCIENT-LESHEN-001`)

All external assets below were downloaded via `browser-mcp-worker` (`Model: "flash"`) from **Fab.com** (`Free`, `NoAI: No` verified on each listing page) and paired strictly with Ancient Leshen's own H2 Tripo sculpt, fresh 69-bone MPFB2 CC0 UE5 rig, and local CC0 2K PBR maps (`art/material-library/cc0-raw/`). **0% assets borrowed from any other project hero.**

## Fab.com Free `NoAI: No` Assets Consumed in Build (2 Assets — Tracked in `external_sources/`)

| # | Asset Title | Creator | Listing URL | License & AI Flag | Local Path | Role in Ancient Leshen |
|---|---|---|---|---|---|---|
| 1 | **Game ready crow** | Charlie catling | https://www.fab.com/listings/21cd62fa-246d-41e6-a94f-55b8a8d962c7 | **Standard License (Free)** · **NoAI: No** (Not created with AI) | `external_sources/crow/game_ready_crow.glb` (`5.00 MB`) | Clean feathered black crow (baked at perched frame 180, tucked wings, Sobel feather-barb Normal & satin Roughness derived from BaseColor) mounted on `Socket_ShoulderL_Crow`, `Socket_ForearmR_Crow`, and `Socket_ForearmL_Crow` |
| 2 | **Mossy Tree Branch** | Quixel Megascans | https://www.fab.com/listings/cb05c66b-0e28-418d-a0d2-e827b8771bfe | **Fab Standard License (Free)** · **NoAI: No** (Not created with AI) | `external_sources/mossy_branch/mossy_tree_branch_qdups_mid.glb` (`12.82 MB`) | Organic gnarled mossy tree branch segments integrated into `SK_AncientLeshen_ShoulderBranches` |

> **Recon Evaluation Note (Not Shipped):** During Phase 1 recon, Kolopow Studios' *Magic Animations Pack Vol. 1* (`https://www.fab.com/listings/75f0d9dd-7290-4a89-b6d4-c3090a8c573c`, CC BY 4.0) was downloaded for pose reference, then removed without inclusion in the build — all 7 combat animations @ 24 fps (`Idle`, `WalkCycle`, `LungeAttack`, `HitReact`, `DefenseBlock`, `DeathSettle`, `Victory`) are authored procedurally in `scripts/01_build_ancient_leshen_blender.py` to enforce Ancient Leshen's 12-gate crow, antler, and root-plinth clearance constraints.

## Local CC0 & Hero-Own Sources (Zero Cross-Hero Reuse)

- **Hero's Own Tripo H2 Sculpt (8 parts extracted):** `art/pipeline-candidates/ASSET-ANCIENT-LESHEN-001/20261013-h2-tripo/source/ancient-leshen-h2-tripo-fd1d4e21-tex8k-pbr.glb` (4K trunk/roots, 2K L/R arms, 1K deer skull, 2K L/R antlers, 2K L/R clawed hands, right elbow spur).
- **69-Bone UE5 Skeleton Base:** Fresh MPFB2 CC0 rig (`ARM_Hero_Master`, human mannequin deleted immediately after armature generation — 0% human geometry retained).
- **Local CC0 2K PBR Library (`art/material-library/cc0-raw/`):** `Bark012`, `Moss002`, `Wood051`, `Wood066`, `Rock058` (desaturated slate pedestal rim + dark forest-soil cap), `Fabric061` (fine plumage/cord micro-normal). All CC0 1.0 Universal (AmbientCG).
