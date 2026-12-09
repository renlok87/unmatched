# Hero Rapid-Modular Brief: Ancient Leshen (`ASSET-ANCIENT-LESHEN-001`)

- **Roster Key / Fighter Name:** `AncientLeshen` / `"Ancient Leshen"` (`Древний леший`, slug `ancient-leshen`, `isHero: true`, index `#05` in `S08HeroesV2.json`)
- **Combat Role & Contract:** Ranged woodland magic hero (`HIT_TYPE: "MAGIC"`, `WEAPON_HAND: none`, `WEAPON_SOCKET_BONE: "hand.R"`, `audioKey: "ANCIENTLESHEN"`, `idleSeconds: 2.3333` [56f @ 24fps], `lungeContactFrame: 8` [`0.3333s`])
- **Canonical Proportions:** `figureTopUU: 55.003` (deer skull crown) -> `180.0 cm` canonical build height; `boundsTopUU: 73.5601` (antler tips, ratio `1.3374`) -> `~240.7 cm` canonical antler tips; `budgetUU: 85.8` -> Marmoreal tabletop scale `85.8 / 180.0 = 0.4767`
- **Concept Sheets:** [`sheet-ancient-leshen.png`](../../imagegen/concept-ancient-leshen-codex/sheet-ancient-leshen.png), [`ancient-leshen-front.png`](../../imagegen/concept-ancient-leshen-codex/ancient-leshen-front.png), [`ancient-leshen-side.png`](../../imagegen/concept-ancient-leshen-codex/ancient-leshen-side.png), [`ancient-leshen-back.png`](../../imagegen/concept-ancient-leshen-codex/ancient-leshen-back.png)
- **UE5 Content Root:** `/Game/Experiments/AncientLeshenModular/`
- **Pipeline Mode:** **Hybrid Rapid-Modular Kit (`tools/art/rapid_modular/tripo_modular_kit.py`) + Fresh 69-Bone MPFB2 CC0 UE5 Rig + External Fab.com Free `NoAI: No` Assets + Local CC0 Raw 2K PBR** — **0% reuse** of geometry, baked textures, or animations from any other project hero (`Sherlock`, `Jekyll`, `Beowulf`, `Sinbad`, `Dracula`, `Angel`, `Alice`).

## Visual Anatomy & Silhouette (From Reference Sheets)
- **Overall Silhouette:** Towering, gaunt, eerie ancient forest spirit crafted from tightly intertwined gnarled tree roots and weathered bark (`#5A4030`) rising from a wide flaring root-skirt planted flush onto a beveled dark stone miniature pedestal (`r_top = 44.5 cm`, `r_mid = 46.6 cm`, `h = 16.0 cm`). No legs and no medieval fabric cape — the lower silhouette is a sculptural spiral column of woody roots flaring into the plinth.
- **Head & Antlers:** Bleached pale bone deer skull (`#D9CFB8`) with deep hollow eye sockets, dark nasal cavity, weathered hairline cranial cracks, and beaded coronet burrs crowning a towering, symmetrical, multi-tined stag antler rack sweeping high and wide above the shoulders (warm furrowed antler wood transitioning to pale ivory tips).
- **Arms & Long Clawed Hands:** Long slender bark-and-root arms sloping downward in a gaunt A-pose with gnarled elbow spurs and mossy crevices, terminating in massive, iconic splayed grasping wooden talons with pale bone-ivory curved claw tips (`hand.R` serves as the ranged forest-magic focal socket).
- **Moss & Bark Detail:** Lush dark-olive woodland moss (`#4E5A36`) nestled organically in the shoulder collars, upper back crevices, forearm pockets, and lower root hollows, paired with crisp protruding shoulder and elbow bark twigs.
- **Three Perched Black Crows (`#141414`):**
  1. **Left Shoulder Crow** (`Socket_ShoulderL_Crow` on `spine_03`): perched solidly on the upper-left mossy shoulder collar, facing inward toward the skull.
  2. **Right Forearm Crow** (`Socket_ForearmR_Crow` on `lowerarm_r`): perched rigidly on the outer right forearm above the wrist, facing inward with tail extending outward-right.
  3. **Left Forearm Crow** (`Socket_ForearmL_Crow` on `lowerarm_l`): perched rigidly on the outer left forearm above the wrist, facing inward with tail extending outward-left.
  - All 3 crows are mounted via rigid `USkeletalMeshSocket` attachments (`<= 0.05 cm` readback error) and surface-snapped directly onto the bark so they NEVER float or detach during `HitReact` or `LungeAttack`.

## Palette & PBR Materials
- **Bark / Twisted Roots:** `#5A4030` warm dark furrowed bark — Ancient Leshen 4K/2K Tripo albedo/normal/roughness + CC0 `Bark012` 2K UV1 micro-detail normal (`Roughness 0.72–0.92`, `Specular 0.16`, dry organic wood).
- **Weathered Bone & Antlers:** `#D9CFB8` bleached ivory deer skull & warm-tan grooved stag antlers — 1K/2K Tripo PBR + CC0 `Wood051`/`Wood066` subtle fine longitudinal grain (`Roughness 0.56–0.80`, `Specular 0.24`).
- **Woodland Moss Wraps:** `#4E5A36` matte organic forest moss & creeping lichen — CC0 `Moss002` 2K BC/NormalDX/Roughness/AO (`Roughness 0.84–0.96`, `Specular 0.08`).
- **Crows:** `#141414` matte-satin raven black with subtle cool grazing-angle feather rim sheen (`Roughness 0.48–0.72`, `Specular 0.22`) — clean external Fab.com Free `NoAI: No` raven/crow mesh (see `CREDITS-fab.md`).
- **Miniature Pedestal:** Neutral desaturated dark charcoal weathered slate derived from CC0 `Rock058` (`Roughness 0.80–0.94`, soft normal `0.24`, zero marble tint, distortion-free cylindrical side + radial planar cap UVs).

## Modular Asset Architecture
| Slot / UE5 Asset | Type | Source & Provenance | Notes |
|---|---|---|---|
| `SK_AncientLeshen_Body` | SkeletalMesh (Master, 69 bones, LOD0-lock) | Tripo `tripo_part_0` (4K Trunk) + `tripo_part_7/6` (2K L/R Arms) + MPFB2 CC0 69-bone UE5 rig | UV-welded continuous shells, sealed root base & socket overlaps, 0 unweighted verts |
| `SK_AncientLeshen_SkullAntlers` | SkeletalMesh (LeaderPose, LOD0-lock) | Tripo `tripo_part_9` (1K Deer Skull) + `tripo_part_2/3` (2K L/R Stag Antlers) | Weighted 100% to `head`, antler tips calibrated to `240.7 cm` (`73.56 / 55.00` ratio) |
| `SK_AncientLeshen_Claws` | SkeletalMesh (LeaderPose, LOD0-lock) | Tripo `tripo_part_4/5` (2K L/R Clawed Hands) | Continuous wrist blend + articulated claw finger weights, `0` cross-side weights |
| `SK_AncientLeshen_MossWraps` | SkeletalMesh (LeaderPose, LOD0-lock) | Sculpted organic moss cushions & draped lichen wraps + CC0 `Moss002` 2K PBR | Hugs shoulders/collar/back crevices 1:1 with concept; hidden via `hiddenParts` in Skin 3 |
| `SK_AncientLeshen_ShoulderBranches` | SkeletalMesh (LeaderPose, LOD0-lock) | [Mossy Tree Branch](https://www.fab.com/listings/cb05c66b-0e28-418d-a0d2-e827b8771bfe) (Quixel Megascans, Fab Standard Free `NoAI: No`) + sculpted collar twigs + `tripo_part_12` spur + CC0 `Bark012` | Adds crisp 3D photorealistic gnarled branches & spurs around collar & elbows |
| `SM_AncientLeshen_Prop_CrowShoulder` | StaticMesh (`Socket_ShoulderL_Crow` on `spine_03`) | [Game ready crow](https://www.fab.com/listings/21cd62fa-246d-41e6-a94f-55b8a8d962c7) (Charlie catling, Fab Standard Free `NoAI: No`, baked folded-wing perched frame 180) | Rigid socket perch, talons seated flush on left shoulder bark (`<= 0.05 cm` readback) |
| `SM_AncientLeshen_Prop_CrowForearmR` | StaticMesh (`Socket_ForearmR_Crow` on `lowerarm_r`) | [Game ready crow](https://www.fab.com/listings/21cd62fa-246d-41e6-a94f-55b8a8d962c7) (Charlie catling, Fab Standard Free `NoAI: No`, baked perched f180) | Rigid socket perch, talons seated flush on right forearm; hidden in Skin 3 |
| `SM_AncientLeshen_Prop_CrowForearmL` | StaticMesh (`Socket_ForearmL_Crow` on `lowerarm_l`) | [Game ready crow](https://www.fab.com/listings/21cd62fa-246d-41e6-a94f-55b8a8d962c7) (Charlie catling, Fab Standard Free `NoAI: No`, baked perched f180) | Rigid socket perch, talons seated flush on left forearm; hidden in Skin 3 |
| `SM_AncientLeshen_Pedestal` | StaticMesh | Procedural beveled circular plinth + desaturated CC0 `Rock058` | `r_top=44.5cm`, `r_mid=46.6cm`, `h=16.0cm`, distortion-free cylindrical/planar UVs |

## Curated Skins (Native CPD 12 Fresnel `HitTint` + CPD 13/14 Grounded `AshDissolve`)
1. **`classic`** (*Ancient Forest*): 1:1 concept fidelity — warm dark brown twisted roots, lush green woodland moss wraps, bleached ivory deer skull & warm-tan stag antlers, pale-tipped grasping claws, all 3 black crows perched cleanly.
2. **`frostwood`** (*Winter Frostwood*): Silver-birch frost-rimed pale grey-blue wood, icy hoarfrost moss wraps, stark snow-bleached bone skull & frost-tipped antlers, icy pale talons, frost-dusted slate crows.
3. **`ashen_blight`** (*Ashen Blight*): Structural modular variant (`hiddenParts: ["MossWraps"]`, `hiddenProps: ["CrowForearmR", "CrowForearmL"]`) — scorched dark charcoal deadwood roots stripped bare of foliage, smoky ochre-ash skull & dark charred antlers, ember-singed claws, lone sentinel crow on the left shoulder.

## Combat Animations (7 Clips @ 24 FPS)
- `Anim_AncientLeshen_Idle` (56f / `2.3333s` loop): Ominous heavy breathing trunk sway, skull scanning (`<= 8 deg` yaw clear of shoulder crow), subtle claw flex, roots planted firmly on plinth.
- `Anim_AncientLeshen_LungeAttack` (24f / `1.0s`, `US08ContactAnimNotify` @ frame 8 / `0.3333s`): Coiled forest-spirit wind-up into explosive forward projection of right clawed hand (`hand.R`) unleashing woodland magic while left arm counter-balances.
- `Anim_AncientLeshen_HitReact` (20f / `0.8333s`): Sharp frontal torso & antler recoil with trailing clawed arms and rock-solid socketed crows.
- `Anim_AncientLeshen_DefenseBlock` (24f / `1.0s`): Crossed gnarled bark arms raised forward as a wooden bulwark shielding the skull.
- `Anim_AncientLeshen_DeathSettle` (32f / `1.3333s`): Tragic slow forward bow/collapse of trunk and head with drooping clawed arms while roots remain anchored.
- `Anim_AncientLeshen_WalkCycle` (24f / `1.0s` loop): Creeping sinuous root-stalking gait with alternating shoulder roll and claw reach.
- `Anim_AncientLeshen_Victory` (36f / `1.5s`): Towering primal dominance pose rearing skull and antlers skyward with splayed claws open wide.
