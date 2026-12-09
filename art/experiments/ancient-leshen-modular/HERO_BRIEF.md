# Hero Rapid-Modular Brief: Ancient Leshen (`ASSET-ANCIENT-LESHEN-001`)

- **Roster Key / Fighter Name:** `AncientLeshen` / `"Ancient Leshen"` (`Древний леший`, slug `ancient-leshen`, `isHero: true`, index `#05` in `S08HeroesV2.json`)
- **Combat Role & Contract:** Ranged woodland magic hero (`HIT_TYPE: "MAGIC"`, `WEAPON_HAND: none`, `WEAPON_SOCKET_BONE: "hand.R"`, `audioKey: "ANCIENTLESHEN"`, `idleSeconds: 2.3333` [56f @ 24fps], `lungeContactFrame: 8` [`0.3333s`])
- **Canonical Proportions:** `figureTopUU: 55.003` (deer skull crown) -> `180.0 cm` canonical build height; `boundsTopUU: 73.5601` (antler tips, ratio `1.3374`) -> `240.7 cm` canonical antler tips; `budgetUU: 85.8` -> Marmoreal tabletop scale `85.8 / 180.0 = 0.4767`
- **Concept Sheets:** [`sheet-ancient-leshen.png`](../../imagegen/concept-ancient-leshen-codex/sheet-ancient-leshen.png), [`ancient-leshen-front.png`](../../imagegen/concept-ancient-leshen-codex/ancient-leshen-front.png), [`ancient-leshen-side.png`](../../imagegen/concept-ancient-leshen-codex/ancient-leshen-side.png), [`ancient-leshen-back.png`](../../imagegen/concept-ancient-leshen-codex/ancient-leshen-back.png)
- **UE5 Content Root:** `/Game/Experiments/AncientLeshenModular/`
- **Pipeline Mode:** **Hybrid Rapid-Modular Kit (`tools/art/rapid_modular/tripo_modular_kit.py`) + Fresh 69-Bone MPFB2 CC0 UE5 Rig + External Fab.com Free `NoAI: No` Assets + Local CC0 Raw 2K PBR** — **0% reuse** of geometry, baked textures, or animations from any other project hero (`Sherlock`, `Jekyll`, `Beowulf`, `Sinbad`, `Dracula`, `Angel`, `Alice`).

## Visual Anatomy & Silhouette (From Reference Sheets)
- **Overall Silhouette:** Towering, gaunt ancient forest spirit crafted from tightly intertwined gnarled tree roots and weathered dark bark (`#5A4030`) rising from a wide flaring root-skirt planted flush onto a chiseled beveled dark stone miniature pedestal (`r_top = 44.8 cm`, `r_mid = 47.0 cm`, `h = 11.8 cm`). No legs and no medieval fabric cape — the lower silhouette is a sculptural spiral column of woody roots flaring cleanly into the stone plinth.
- **Head & Antlers:** Bleached pale bone deer skull (`#D9CFB8`) with deep hollow eye sockets, dark nasal cavity, weathered hairline cranial cracks, and beaded coronet burrs crowning a towering, multi-tined stag antler rack sweeping high and wide above the shoulders (warm furrowed antler wood transitioning to pale ivory tips).
- **Arms & Long Clawed Hands:** Long slender bark-and-root arms sloping downward in a gaunt A-pose with gnarled elbow spurs and mossy crevices, terminating in massive, iconic splayed grasping wooden talons with tapered pale bone-ivory curved claw tips (`hand.R` serves as the ranged forest-magic focal socket).
- **Moss & Bark Detail:** Matte dark-olive woodland moss (`#4E5A36`) conformed organically into the shoulder collars, upper back crevices, forearm pockets, and lower root hollows, paired with crisp protruding shoulder and elbow bark twigs.
- **Three Perched Black Crows (`#141414`):**
  1. **Left Shoulder Crow** (`Socket_ShoulderL_Crow` on `cape_l_01` helper bone parented to `spine_03`): perched solidly in 3/4 profile on the upper-left mossy shoulder collar facing the deer skull, with dedicated secondary animation stability across deep combat leans.
  2. **Right Forearm Crow** (`Socket_ForearmR_Crow` on `lowerarm_r`): perched rigidly on the outer right forearm above the wrist, facing inward.
  3. **Left Forearm Crow** (`Socket_ForearmL_Crow` on `lowerarm_l`): perched rigidly on the outer left forearm above the wrist, facing inward with tail sweeping cleanly into negative space.
  - All 3 crows are mounted via rigid `USkeletalMeshSocket` attachments (`0.0 cm` readback error, `<= 0.05 cm` budget) and surface-snapped directly onto the bark (`<= 0.30 cm` contact gap).

## Palette & PBR Materials
- **Bark / Twisted Roots:** `#5A4030` warm dark furrowed bark — Ancient Leshen 4K/2K Tripo albedo/normal/roughness + CC0 `Bark012` 2K UV1 micro-detail normal (`Roughness 0.72–0.92`, dry organic wood).
- **Weathered Bone & Antlers:** `#D9CFB8` bleached ivory deer skull & warm-tan grooved stag antlers — 1K/2K Tripo PBR + CC0 `Wood051`/`Wood066` fine longitudinal grain (`Roughness 0.56–0.80`).
- **Woodland Moss Wraps:** `#4E5A36` dead-matte velvety olive moss — surface-conformed mesh + CC0 `Moss002` 2K PBR (`Roughness 0.99`, `Specular 0.0`, zero waxy highlight).
- **Crows:** `#141414` matte-satin raven black with subtle neutral graphite grazing-angle feather sheen (`Roughness 0.58–0.84`, `Specular 0.20`) — external Fab.com Free `NoAI: No` feathered crow baked at perched frame 180 (see [`CREDITS-fab.md`](CREDITS-fab.md)).
- **Miniature Pedestal:** 2-slot chiseled dark weathered slate rim (desaturated CC0 `Rock058`, distortion-free cylindrical UVs) + dark sculpted woodland soil top cap (`Mat_Leshen_Pedestal_Soil`).

## Modular Asset Architecture (8 SkeletalMeshes + 4 StaticMeshes)
| Slot / UE5 Asset | Type | Source & Provenance | Notes |
|---|---|---|---|
| `SK_AncientLeshen_Body` | SkeletalMesh (Master, 69 bones, LOD0-lock) | Tripo `tripo_part_0` (4K Trunk) + `tripo_part_7/6` (2K L/R Arms) + MPFB2 CC0 69-bone UE5 rig | UV-welded continuous shells, sealed root base, 0 unweighted verts, 0 cross-side weights |
| `SK_AncientLeshen_SkullAntlers` | SkeletalMesh (LeaderPose, LOD0-lock) | Tripo `tripo_part_9` (1K Deer Skull) + `tripo_part_2/3` (2K L/R Stag Antlers) | Weighted 100% to `head`, antler tips calibrated to `240.7 cm` (`73.56 / 55.00` ratio) |
| `SK_AncientLeshen_Claws` | SkeletalMesh (LeaderPose, LOD0-lock) | Tripo `tripo_part_4/5` (2K L/R Clawed Hands, tapered distal talon tips) | Continuous wrist blend + articulated claw finger weights, 0 cross-side weights |
| `SK_AncientLeshen_MossWraps` | SkeletalMesh (LeaderPose, LOD0-lock) | Surface-conformed organic moss wraps + CC0 `Moss002` 2K PBR | Hugs shoulders/collar/back crevices 1:1 with concept; hidden via `hiddenParts` in `ashen_blight` |
| `SK_AncientLeshen_ShoulderBranches` | SkeletalMesh (LeaderPose, LOD0-lock) | [Mossy Tree Branch](https://www.fab.com/listings/cb05c66b-0e28-418d-a0d2-e827b8771bfe) (Quixel Megascans, Fab Free `NoAI: No`) + `tripo_part_12` spur + CC0 `Bark012` | Crisp 3D gnarled shoulder & forearm bark spurs; hidden in `ashen_blight` |
| `SK_AncientLeshen_FrostCrystals` | SkeletalMesh (LeaderPose, 2 slots, LOD0-lock) | Sculpted bilateral glacier-ice shoulder/elbow/spine clusters + bespoke hanging triple-shard icicle antler pendants on thick frosted braided straps | Visible ONLY on `frostwood`; optical refractive `IceCrystalMode` HLSL shader; Gate 12 `>= 10 cm` crow clearance |
| `SK_AncientLeshen_RitualFetishes` | SkeletalMesh (LeaderPose, 2 slots, LOD0-lock) | Bespoke 4-ribbed forged blackened-iron brazier lantern censers with glowing volcanic magma cores & thick braided iron straps | Visible ONLY on `ashen_blight`; rigid `head` weighting synced 1:1 with outer antler bows |
| `SK_AncientLeshen_BlightMantle` | SkeletalMesh (LeaderPose, LOD0-lock) | Sculpted crow-safe gnarled charred-deadwood shoulder thorn crown & dorsal boughs | Visible ONLY on `ashen_blight`; Gate 12 `>= 10 cm` crow clearance |
| `SM_AncientLeshen_Prop_CrowShoulder` | StaticMesh (`Socket_ShoulderL_Crow` on `cape_l_01`) | [Game ready crow](https://www.fab.com/listings/21cd62fa-246d-41e6-a94f-55b8a8d962c7) (Charlie catling, Fab Free `NoAI: No`, perched f180) | Rigid socket perch in 3/4 profile facing skull (`0.0 cm` readback error) |
| `SM_AncientLeshen_Prop_CrowForearmR` | StaticMesh (`Socket_ForearmR_Crow` on `lowerarm_r`) | [Game ready crow](https://www.fab.com/listings/21cd62fa-246d-41e6-a94f-55b8a8d962c7) (Charlie catling, Fab Free `NoAI: No`, perched f180) | Rigid socket perch on outer right forearm (`0.0 cm` readback error) |
| `SM_AncientLeshen_Prop_CrowForearmL` | StaticMesh (`Socket_ForearmL_Crow` on `lowerarm_l`) | [Game ready crow](https://www.fab.com/listings/21cd62fa-246d-41e6-a94f-55b8a8d962c7) (Charlie catling, Fab Free `NoAI: No`, perched f180) | Rigid socket perch on outer left forearm (`0.0 cm` readback error) |
| `SM_AncientLeshen_Pedestal` | StaticMesh (2 slots) | Procedural chiseled circular stone plinth (`11.8 cm` rim, `±3.6 mm` facet bevel) + desaturated CC0 `Rock058` | Flush tabletop seat (`0.0 mm` gap) on studio floor and Marmoreal board |

## Curated Skins (Local `M_LeshenPBR_V2` with Native CPD 12 `HitTint`, CPD 13/14 `AshDissolve`, & `IceCrystalMode`)
1. **`classic`** (*Ancient Forest*): `hiddenParts: ["RitualFetishes", "BlightMantle", "FrostCrystals"]` — 1:1 concept fidelity with `#5A4030` bark, `#4E5A36` matte moss, `#D9CFB8` stag skull & antlers, `#141414` perched crows, and chiseled slate base.
2. **`frostwood`** (*Winter Frostwood*): `hiddenParts: ["RitualFetishes", "BlightMantle"]` — frost-rimed winter blue-grey wood, hoarfrost moss, bleached ice-bone skull & antlers, optical refractive sapphire glacier shoulder/elbow/spine shards + bespoke hanging triple-icicle antler pendants on thick frosted braided straps, and frost-dusted crows.
3. **`ashen_blight`** (*Ashen Blight*): `hiddenParts: ["MossWraps", "ShoulderBranches", "FrostCrystals"]` — scorched ash-grey deadwood bark stripped of woodland foliage, glowing crevice-masked volcanic magma fissures front & back, gnarled charred shoulder thorns (`BlightMantle`), bespoke forged-iron 4-ribbed ember brazier antler censers (`RitualFetishes`), and warm-rimmed obsidian crows.

## Combat Animations (7 Clips @ 24 FPS)
- `Anim_AncientLeshen_Idle` (56f / `2.3333s` loop): Ominous heavy breathing trunk sway, subtle skull scan (`<= 8 deg` yaw clear of shoulder crow), gentle claw flex, grounded roots.
- `Anim_AncientLeshen_LungeAttack` (24f / `1.0s`, `US08ContactAnimNotify` @ frame 8 / `0.3333s`): Coiled forest-spirit wind-up into explosive forward projection of right clawed hand (`hand.R`) unleashing woodland magic while lower roots stay planted squarely on the plinth (`max_root_r <= 0.435 m`).
- `Anim_AncientLeshen_HitReact` (20f / `0.8333s`): Sharp frontal torso & antler recoil with open hooked-claw silhouette and upright crows.
- `Anim_AncientLeshen_DefenseBlock` (24f / `1.0s`): Braced splayed gnarled arms raised forward as a woodland bulwark with upright forearm crows.
- `Anim_AncientLeshen_DeathSettle` (32f / `1.3333s`): Heavy hunched collapse with organic drooping arms, skull clear of chest vines, and counter-stabilized upright crows.
- `Anim_AncientLeshen_WalkCycle` (24f / `1.0s` loop): Creeping sinuous root-stalking gait with alternating shoulder roll and claw reach.
- `Anim_AncientLeshen_Victory` (36f / `1.5s`): Towering primal dominance pose spreading clawed arms wide with tall proud neck and unobstructed shoulder crow.
