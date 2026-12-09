# Hero Rapid-Prototype Brief: Angel (`ASSET-ANGEL-001`)

- **Roster Key / Fighter Name:** `Angel` / `"Angel"` (slug `angel`, `isHero: true`, index `#04` in `S08HeroesV2.json`)
- **Reference Sheet:** [`art/imagegen/concept-angel-codex/sheet-angel.png`](../../imagegen/concept-angel-codex/sheet-angel.png)
- **Asset Card:** [`art/pipeline-candidates/ASSET-ANGEL-001/asset-card.yaml`](../../pipeline-candidates/ASSET-ANGEL-001/asset-card.yaml)
- **UE5 Content Root:** `/Game/Experiments/AngelModular/`
- **Pipeline Mode:** **Hybrid Roster-Sculpt Modular Kit (`tools/art/rapid_modular/tripo_modular_kit.py`) + Fab.com Free `NoAI: No` + Fresh MPFB2 CC0 Anatomy + CC0 Raw PBR** — **0% reuse** of geometry, baked textures, or animations from any other project hero (`Sherlock`, `Jekyll`, `Beowulf`, `Sinbad`, `Dracula`). Exact 1:1 likeness for Angel's face, tall 6 cm spiky hair, structured popped-collar men's leather trench coat, and diamond-crossguard broadsword is extracted automatically from Angel's own segmented `h2-tripo` GLB (`~29s` Blender + `~56s` UE5), combined with a clean 69-bone UE5 rig, 5-finger MPFB2 hands, full 360° Fab Shirt/Trousers/Boots (for Coatless 360°), and 7 retargeted Fab combat clips.

## Textual Description (From Reference Sheet)
Brooding pale male vampire (~182 cm, lean-athletic build), clean-shaven with sharp masculine jawline, dark brooding brows, dark eyes, and short raven-black swept/spiky hair (`#1A1514`). Wears an open-front calf-length black pebbled leather trench coat (`#1C1A1C`) over a dark slate-grey button-up dress shirt (`#4A4A50`), black trousers (`#1E1C20`), and heavy black combat boots (`#161517`). Wields a gleaming European silver-steel broadsword (`#B8BEC4`) with dark grip in his **RIGHT hand**, standing on a dark stone miniature pedestal (`46.6 cm` radius).

## External Asset Provenance (100% Free, `NoAI: No` / CC0)

| Slot / UE5 Asset | External Source | Seller / Library | License | Polycount (Tris) | Notes |
|---|---|---|---|---:|---|
| `SK_Angel_Body` + `ARM_Hero_Master` (69 bones) | Angel `h2-tripo` `tripo_part_4` (Face+Neck+Glossy Eyes, 2K PBR) + Catmull-Clark Subsurf L1 MPFB2 5-finger hands/nape/69-bone rig | `tripo_modular_kit.py` + MPFB2 CC0 | Project + **CC0** | 21,690 (3 slots: Head / Eye / Hands) | Exact 1:1 brooding Angel likeness (cleaned chin/jawline/neck BC+N seams, corneal eye catchlights, CC0 micro-pores) + subdivided 5-finger hands (`0` cross-side weights) |
| `SK_Angel_Coat` | Angel `h2-tripo` `tripo_part_0` (4K PBR popped-collar torso/flared A-line skirt, 3,826 shard faces cleaned) + mirrored `tripo_part_5` (2K PBR straight A-pose sleeves + sealed dark-leather inner lining & closed cuff return lip) | `tripo_modular_kit.py` + CC0 `Leather030` | Project + **CC0** | 71,600 (2 slots: Body 4K / Sleeves 2K) | Structured men's matte-satin black pebbled leather trench coat, smoothed shoulders/collar rim, unified shirt/coat weights (`vis_poke_l=0, vis_poke_r=0` on Idle & Lunge, `0.0%` inverted sleeve normals) |
| `SK_Angel_Shirt` | [Realistic Dress Shirt](https://www.fab.com/listings/95e30826-a782-4aa2-b4ec-b36282f79c7b) | MotionstudioArts (Fab.com) | **CC BY 4.0** (`NoAI: No`) | 22,500 | Full 360° dark charcoal V-neck dress shirt (pocket-free chest, rolled V-neck & bottom hem, 6 raised placket buttons, closed tailored cuffs) |
| `SK_Angel_Trousers` | [Black Pants](https://www.fab.com/listings/29f624ea-0165-4f64-99f0-9bb21a437cc2) | Shedmon (Fab.com) | **CC BY 4.0** (`NoAI: No`) | 11,256 | Subsurf L1 + 3D sculpted leather fly/seams/knee/ankle folds + CC0 `Leather030` grain (`FlatNormal` -> zero calf moiré) |
| `SK_Angel_Boots` | [combat boots](https://www.fab.com/listings/b7d00d62-f2b0-4c1c-8a7e-9cfc3afefaeb) | marko1937 (Fab.com) | **CC BY 4.0** (`NoAI: No`) | 3,120 | Per-side L/R weights + desaturated black combat leather + original 4K Fab Normal/Roughness/Metalness |
| `SK_Angel_Hair` | Angel `h2-tripo` `tripo_part_4` (tall spiky crown) + Subsurf L2 sculpted multi-lock tapered nape hair (`96x96` real hair-strand UV patch) | `tripo_modular_kit.py` | Project | 30,850 | Exact 1:1 tall 6 cm spiky crown + full 360° sculpted dark-brown tapered nape hair (`NapeHairCheck` PASS) |
| `SM_Angel_Prop_Sword` | Procedural smooth-beveled European broadsword + CC0 `Metal049A` brushed steel & `Leather026` grip | Local Blender script + CC0 | Project + **CC0** | 2,918 (2 slots: BladeGuard / Grip) | 1.06 m `wide_x` compass, smooth concave fuller + sharp split-edge bevels, 16-pt beveled diamond crossguard, 32-seg turned scent-stopper pommel, cross-wrapped leather grip (`Socket_HandR_Sword` `0.0 cm` readback error, `max_dorsal_dot=0.0098`) |
| `SM_Angel_Pedestal` | Procedural beveled Unmatched stone pedestal + neutral desaturated CC0 `Rock058` slate | Local Blender script + CC0 | Project + **CC0** | 636 | 46.6 cm radius, wide chamfered rim, distortion-free cylindrical side + radial planar cap UVs, matte dark charcoal weathered slate |
| **Total** | | | | **183,560** | 6 LOD0-locked SKs + 2 SMs + 46 `never_stream=True` textures (10/10 Blender QA gates PASS) |

## Animations (7 Combat Clips @ 24 FPS)

| UE5 Clip | Source | Retarget Notes |
|---|---|---|
| `Anim_Angel_Idle` | Fab `Free Animation Pack` — `A_Sword_idle.fbx` | 48f smooth cross-faded loop, grounded sword stance + curled 5-finger right fist (`IdleSwordCheck`, `SwordThumbCheck`, `SwordHandPokeCheck`, `FULL_ARM_CLIP_CHECK 0/0` PASS) |
| `Anim_Angel_Victory` | Fab `Free Animation Pack` — `A_Guard_idle.fbx` | 36f heroic guard stance |
| `Anim_Angel_LungeAttack` | Fab `Motifect Combat Motion Pack` — `cross_right.fbx` | 24f T->A retargeted diagonal slash with counter-balancing left guard arm & `US08ContactAnimNotify` @ frame 8 (`0.3333s`), `LungeSilhouetteCheck`/`LungeFootCheck`/`LungeLeftHandCheck`/`FULL_ARM_CLIP_CHECK 0/0` PASS |
| `Anim_Angel_HitReact` | Fab `Motifect Combat Motion Pack` — `hit_react_chest.fbx` | 20f T->A retargeted chest stagger |
| `Anim_Angel_DefenseBlock` | Fab `Motifect Combat Motion Pack` — `block_high.fbx` | 24f T->A retargeted high guard block |
| `Anim_Angel_DeathSettle` | Fab `Motifect Combat Motion Pack` — `knockdown_fall.fbx` | 32f T->A retargeted defeat fall |
| `Anim_Angel_WalkCycle` | Grounded procedural bipedal stride | 24f loop (neither Fab pack includes a pure walk cycle; sword held steady at right side) |

## Curated Skins (Native CPD 12 `HitTint` + CPD 13/14 `AshDissolve`)
1. **`classic`** (*Sunnydale Trench*): Matte-satin pebbled black leather trench coat, pocket-free dark slate-grey dress shirt with 6 raised placket buttons, sculpted black leather trousers, combat boots, CC0 `Metal049A` brushed-steel European broadsword.
2. **`angelus_noir`** (*Angelus Blood Noir*): Rich blood-crimson leather trench coat, obsidian dress shirt, charcoal trousers, dark forged steel broadsword with crimson leather grip.
3. **`street_coatless`** (*L.A. Investigations*): Coat hidden (`hiddenParts: ["Coat"]`), slate-grey button-up dress shirt, black leather trousers, combat boots, brushed-steel broadsword.

## Independent Blind Visual QA Trajectory (Zero-Hint Pro Reviewer)
- **Review #1 (Pass 4):** `NO-SHIP — 3.0 / 10` (11 P0s: inverted normals, sword/hand clip, bald nape, sleeve clip, harsh red HitTint, flat waist dissolve).
- **Review #2 (Pass 5):** `NO-SHIP — 4.8 / 10` (7 P0s: remaining bicep clip, ear-back seams, thumb crease, plinth stretching).
- **Review #3 (Pass 6):** `NO-SHIP — 5.2 / 10` (6 P0s: elbow pokethrough, back-of-head gap, flat dissolve, plinth UV seam).
- **Review #4 (Pass 7):** `NO-SHIP — 4.0 / 10` (6 P0s: left bicep & right cuff clip, bald horizontal nape cutoff, right-hand thumb-web tear, Coatless ragged cuffs/hem/pocket, flat waist dissolve & neon HitTint, tire-tread plinth).
- **Review #5 (Pass 8B):** `NO-SHIP — 4.0 / 10` (7 P0s: smooth dark nape patch, Tripo coat shoulder spikes & hollow right cuff, right-hand spikes & flat-shaded sword, Coatless forearm rips, chin seam speckles, crimson sleeve dots, bottom-up floating-torso AshDissolve).
- **Review #6 (Pass 9):** `NO-SHIP — 5.4 / 10` (4 P0s: solid sword next to dissolved right arm, Coatless forearm pinholes, remaining deltoid spikes, crossguard-into-hand offset).
- **Review #7 (Pass 10B — Current):** `NO-SHIP — 5.2 / 10` (Face/Hair `6.5`, Silhouette `6.0`, Combat/CPD `6.0`, Sword/Hand `5.5`, Marmoreal `5.5`, Materials/Plinth `4.5`, Garments `3.5`). Major breakthroughs verified across `01`–`06`: strong facial & hair likeness, clean smooth-beveled broadsword, attractive matte slate plinths, grounded vampire AshDissolve with solid sword in solid right fist, readable Fresnel HitTint, and `0/0` coat-sleeve-over-shirt clipping. Remaining limitations stem primarily from the rapid AI-scan coat cuffs/lapels (`tripo_part_0/5`), bare forearm skin extending into the Coatless cuff band in `04`, and inner lapel overlap on the bright crimson Skin 2 coat in `01`.
