# Hero Rapid-Prototype Brief: Angel (`ASSET-ANGEL-001`)

- **Roster Key / Fighter Name:** `Angel` / `"Angel"` (slug `angel`, `isHero: true`, index `#04` in `S08HeroesV2.json`)
- **Reference Sheet:** [`art/imagegen/concept-angel-codex/sheet-angel.png`](../../imagegen/concept-angel-codex/sheet-angel.png)
- **Asset Card:** [`art/pipeline-candidates/ASSET-ANGEL-001/asset-card.yaml`](../../pipeline-candidates/ASSET-ANGEL-001/asset-card.yaml)
- **UE5 Content Root:** `/Game/Experiments/AngelModular/`
- **Pipeline Mode:** **Zero-Blur Collector Hybrid Modular Kit (`angel_tripo_hero_hybrid.py` + `angel_tailored_garments.py`) + Fab.com Free `NoAI: No` + Fresh MPFB2 CC0 Anatomy + CC0 Raw PBR** — **0% reuse** of geometry, baked textures, or animations from any other project hero (`Sherlock`, `Jekyll`, `Beowulf`, `Sinbad`, `Dracula`). Preserves 1:1 concept fidelity for Angel's face, spiky hair, popped-collar leather trench coat, buttoned charcoal shirt front, straight-cut leather trousers, and combat boots from Angel's own segmented `h2-tripo` 8K-PBR GLB with exact analytical 2-bone statue IK + inverse LBS back to symmetric A-pose on a 69-bone MPFB2 UE5 rig, paired with a dedicated Coatless tailored shirt (`SK_Angel_Shirt_Coatless`), a 0.88 m procedural battle-forged European broadsword (`SM_Angel_Prop_Sword`), rising ash/ember cloud (`SM_Angel_AshEmbers`), and 7 combat clips @ 24 fps.

## Textual Description (From Reference Sheet)
Brooding pale male vampire (~182 cm, lean-athletic build), clean-shaven with sharp masculine jawline, dark brooding brows, dark hooded eyes, and short raven-black swept/spiky hair (`#1A1514`). Wears an open-front calf-length weathered dark-brown/black pebbled leather trench coat (`#1C1A1C`) over a dark charcoal-slate button-up dress shirt (`#4A4A50`), black straight-cut leather trousers (`#1E1C20`), and heavy black combat boots (`#161517`). Wields a 0.88 m European forged steel broadsword (`#B8BEC4`) with faceted diamond crossguard and cross-wrapped dark leather grip in his **RIGHT hand**, standing on a wide dark basalt/slate miniature plinth (`48.5 cm` radius).

## Modular Asset Inventory (Pass 46 — Commit `f48807d82`)

| Slot / UE5 Asset | Source | License | Notes |
|---|---|---|---|
| `SK_Angel_Body` + `ARM_Hero_Master` (69 bones) | Angel `h2-tripo` `tripo_part_4` (Face+Neck, UV-seam welded, full-height ear rounding, symmetric 3D hooded eyeballs) + Catmull-Clark Subsurf L1 MPFB2 5-finger hands (`0` cross-side weights) | Project + **CC0** | 3 slots (`Head`, `Eye`, `Hands`), `HandNormalCheck` PASS, `has_custom_normals=False` |
| `SK_Angel_Hair` | Angel `h2-tripo` `tripo_part_4` spiky crown + 165 golden-angle 3D back nape locks | Project | Full 360° tapered barber nape (`NapeHairCheck` PASS) |
| `SK_Angel_Coat` | Angel `h2-tripo` `tripo_part_0` (4K body, upper-lapel UV weld + Taubin fairing, double-wall lower skirt preserved) + `tripo_part_5/6` (2K sleeves + buckled cuffs) + CC0 `Leather030` | Project + **CC0** | 3 slots (`CoatBody`, `CoatSleeveL`, `CoatSleeveR`), armhole-unified weights, `vis_poke_l=0, vis_poke_r=0` on Idle & Lunge |
| `SK_Angel_Shirt` | Angel `h2-tripo` `tripo_part_9` (UV-seam welded single shell, gutter-dilated `#4A4A50` fine-weave charcoal cotton) | Project + **CC0** | Classic & Angelus Crimson inner buttoned shirt front (`CoatFrontOverlapCheck=0`) |
| `SK_Angel_Shirt_Coatless` | Procedural pure-quad Savile Row tailored dress shirt (`angel_tailored_garments.py`) + 3D front placket, 7 dark horn buttons, spread collar, barrel cuffs, V-split front hem | Project + **CC0** | 2 slots (`ShirtFabric`, `ShirtButtons`), `CoatlessForearmSkinClipCheck=0` on Idle & Lunge |
| `SK_Angel_Trousers` | Angel `h2-tripo` `tripo_part_2/3` (2K straight-cut leather trousers + back-thigh pebbled BC/N/R synthesis & hamstring fairing) | Project + **CC0** | 2 slots (`TrousersR`, `TrousersL`), matte-satin weathered leather (`rmin=0.52, rmax=0.86`) |
| `SK_Angel_Boots` | Angel `h2-tripo` `tripo_part_8/10` (1K laced combat boots, flat `z=0.000m` soles) | Project + **CC0** | 2 slots (`BootL`, `BootR`), weathered matte leather |
| `SM_Angel_Prop_Sword` | Procedural 0.88 m forged European broadsword (`01_build_angel_blender.py`) + weathered steel BC/N/R & diagonal criss-cross grip wrap | Project + **CC0** | 2 slots (`BladeGuard`, `Grip`), `Socket_HandR_Sword` `0.0000 cm` readback error, `SteelBounce=0.34` |
| `SM_Angel_Pedestal` | Procedural 96-seg architectural basalt/slate plinth (`48.5 cm` top radius, `9.5 cm` height) + CC0 `Rock058` | Project + **CC0** | Isotropic 1:1 cylindrical & planar UVs |
| `SM_Angel_AshEmbers` | Procedural 420-flake rising ember & ash cloud for `AshDissolve` | Project | `M_Angel_AshEmbers` emissive embers + charcoal flakes |
| **Total** | **7 LOD0-locked SKs + 3 SMs + 7 Anims + 93 `never_stream=True` textures** | | **234,804 tris, 69 bones, 100% Blender QA gates + 59/59 UE5 live refs + UE5 Automation PASS** |

## Animations (7 Combat Clips @ 24 FPS)
- `Anim_Angel_Idle` (48f, exact 1:1 concept heroic stance + breathing, zero-phase f12)
- `Anim_Angel_Victory` (36f, heroic stance)
- `Anim_Angel_LungeAttack` (24f, grounded oblique broadsword lunge + `US08ContactAnimNotify` @ f8 `0.3333s`)
- `Anim_Angel_HitReact` (20f, grounded athletic impact recoil stagger, clear outward-low left arm)
- `Anim_Angel_DefenseBlock` (24f, retargeted Fab `block_high.fbx`)
- `Anim_Angel_DeathSettle` (32f, vampire dusting arch & knee-settle)
- `Anim_Angel_WalkCycle` (24f, grounded bipedal stride)

## Curated Skins (Native CPD 12 `HitTint` + CPD 13/14 `AshDissolve`)
1. **`classic`** (*Sunnydale Trench*): Weathered espresso-black pebbled leather trench coat, `#4A4A50` charcoal button-up dress shirt, matte-satin black leather trousers, combat boots, battle-forged European broadsword.
2. **`angelus_noir`** (*Angelus Blood Noir*): Aged oxblood-crimson distressed leather trench coat with dark gunmetal seam piping, cool slate-pewter inner shirt, charcoal trousers, dark forged steel broadsword with crimson grip.
3. **`street_coatless`** (*L.A. Investigations*): Coat hidden (`hiddenParts: ["Coat", "Shirt"]`), standalone `#4A4A50` button-up dress shirt (`SK_Angel_Shirt_Coatless` with 7 dark horn buttons & V-split front hem), matte-satin leather trousers, combat boots, forged broadsword.

## Independent Blind Visual QA Trajectory (Zero-Hint Cold Pro Reviewers)
- **Pre-Overnight (Reviews #1–#7, Passes 4–10B):** `3.0` -> `4.8` -> `5.2` -> `4.0` -> `4.0` -> `5.4` -> `5.2 / 10` (`NO-SHIP`, 5 P0s).
- **Overnight Grind (Reviews #8–#19, Passes 12–46, 12 logged blind audits in `.100x/loops/pass-1..12`):**
  - **QA #8 (`pass-1`):** `4.5 / 10` (`NO-SHIP`)
  - **QA #9 (`pass-2`):** `4.8 / 10` (`NO-SHIP`)
  - **QA #10 (`pass-3`):** `5.0 / 10` (`NO-SHIP`)
  - **QA #11 (`pass-4`):** `4.8 / 10` (`NO-SHIP`)
  - **QA #12 (`pass-5`):** `5.9 / 10` (`NO-SHIP`)
  - **QA #13 (`pass-6`):** `5.9 / 10` (`NO-SHIP`)
  - **QA #14 (`pass-7`):** `5.2 / 10` (`NO-SHIP`)
  - **QA #15 (`pass-8`, commit `95226ec46`):** **`6.2 / 10`** (`NO-SHIP` — peak honest score)
  - **QA #16 (`pass-9`, commit `46a8c2c8e`):** `5.8 / 10` (`NO-SHIP` — lit real Marmoreal cast shadows added; ear spikes & strabismus fixed)
  - **QA #17 (`pass-10`, commit `c75d85312`):** `5.4 / 10` (`NO-SHIP` — 0.88m sword +1.2; shirt `bvh_nk` flap regression caught)
  - **QA #18 (`pass-11`, commit `407e72122`):** `5.6 / 10` (`NO-SHIP` — UV-seam weld killed shirt flaps 100%; Face `6.2`, Anatomy `7.0` highs)
  - **QA #19 (`pass-12`, Pass 46, commit `f48807d82`):** **`6.0 / 10`** (`NO-SHIP`, 5 P0s — Face `6.2`, Anatomy `6.5`, Garments `6.0` (+1.0), Sword `6.3` (+0.3), PBR `6.6` (+0.5), Combat/CPD `5.2` (+0.7), Marmoreal `6.0` (+0.2)).
- **Remaining Honest Visual P0s for Next Sprint:** (1) macro V-neck sawtooth edge & under-ear seam in `03`, (2) standalone Coatless shirt & upper-back trousers sculpting parity in `01`/`04`, (3) organic edge-weighted `AshDissolve` keeping grounded feet without orphan plinth boot shadows in `05`/`06`, (4) `HitTint` blade tint sync & gentler base wash in `05`, (5) crossguard/pommel metallic PBR parity & crisp right-hand grip anatomy in `03`.
