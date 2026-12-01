# UE 5.9 Материалы, Скины, Оси StaticMesh, Сокеты и Живой Просмотр (Этапы 5–7)

## Содержание
1. [Мастер-материалы UE 5.9 (Dual-UV, MSM_CLOTH, SSS, Refraction)](#1-мастер-материалы-ue-59)
2. [Фотореалистичная палитра скинов и студийный свет Lumen](#2-палитра-скинов-и-студийный-свет)
3. [Безопасный переимпорт и изоляция Showcase-уровня](#3-безопасный-переимпорт-и-изоляция-уровня)
4. [Рантайм-компас осей StaticMesh (защита от 90° бага Interchange)](#4-рантайм-компас-осей-staticmesh)
5. [Живая синхронизация сокетов в окне редактора и Simulate](#5-живая-синхронизация-сокетов)
6. [Видимый запуск Unreal Editor на рабочем столе (WinSta0\Default)](#6-видимый-запуск-на-рабочем-столе)

---

## 1. Мастер-материалы UE 5.9

Все модули персонажа работают от компактного набора параметрических Master Materials в `/Game/Experiments/<Hero>Modular/Materials/` (эталон: `07_ue5_import_and_render.py`):

- **`M_Mod_Fabric`** (`MSM_CLOTH`, `two_sided=True`, `used_with_skeletal_mesh=True`):
  - **UV0:** `BakedNormal` (`TC_NORMALMAP`, DirectX, `flip_green_channel=False`), `BakedAO` (`TC_MASKS`), `BakedCavity` (`TC_MASKS`).
  - **UV1 × `TileScale`:** `FabricNormal` (`NORMAL_GL` → `flip_green_channel=True`), `FabricRough` (`TC_MASKS`), `PatternMask` (полоска/парча).
  - **BaseColor:** `BaseColorTint * lerp(1, Pattern, PatternStrength) * lerp(1, pow(AO, 1.12), AOStrength) * lerp(1, 0.56 + 0.72*Cav, CavityStrength)`, затем `* 0.80` на изнанке (`TwoSidedSign < 0`).
  - **Normal:** Reoriented Normal Mapping (RNM) смешивает `BakedNormal * BakedNormalStrength (1.18–1.28)` + `FabricNormal * DetailNormalStrength (0.35–0.65)`.
  - **Cloth Fuzz:** `SheenTint -> MP_SUBSURFACE_COLOR`, `SheenWeight -> MP_CUSTOM_DATA0`.
- **`M_Mod_Skin`** (`MSM_SUBSURFACE`, `used_with_skeletal_mesh=True`, `used_with_morph_targets=True`):
  - Концепт-портретный `BaseColor * 0.92` с мягким вкладом `BakedAO` и `BakedCavity`, карта шероховатости `T_Body_Roughness`, RNM-бленд 4K `NormalMap` (`×1.18`) + тайловая `T_Skin_MicroPore_N` (`×14.0`, сила `0.28`), тёплый `SubsurfaceColor (0.16, 0.042, 0.024)` и `Opacity = 0.988`.
- **`M_Mod_Eye`** (`used_with_skeletal_mesh=True`, `used_with_morph_targets=True`):
  - Отдельный Slot 1 на `SK_<Hero>_Body`, `Roughness = 0.025`, `Specular = 0.90`, слабый роговичный отблеск `Emissive = EyeC * 0.075` (без мультяшного свечения!).
- **`M_Mod_FlaskGlass` / `M_Mod_Glass`** (`BLEND_TRANSLUCENT`, `TLM_SURFACE`):
  - Френелевская непрозрачность (`0.14 -> 0.62`) + реальный `MP_REFRACTION` (`IOR 1.0 -> 1.51` по краям).
- **`M_Mod_Metal`** (`Metallic = 0.96`, `Roughness = 0.20–0.28`) для мгновенной смены латуни / серебра / меди в скинах.

**Замена ткани и скина:** создаётся `MaterialInstanceConstant` от `M_Mod_Fabric` со сменой `BaseColorTint`, `FabricNormal`, `FabricRough`, `PatternMask`, `SheenTint`, `SheenWeight` — запечённые 4K карты складок UV0 остаются нетронутыми!

---

## 2. Палитра скинов и студийный свет

- **Анти-«игрушечность» цветов:** в линейном пространстве UE5 тёмная шерсть имеет `BaseColorTint` порядка `(0.07–0.11)`, тёмный бархат `(0.056, 0.006, 0.011)`, глубокая изумрудная парча `(0.010, 0.048, 0.028)`, состаренный лён `(0.48–0.56)`, тёмная кожа `(0.06–0.15)`. Слишком яркие и насыщенные альбедо мгновенно превращают модель в пластиковую игрушку.
- **Студийная схема света (как на концепте):**
  - Тёмно-графитовый фон `(0.032, 0.033, 0.036)`, `Roughness = 0.96`.
  - **Один** чёткий рисующий `DirectionalLight` (`intensity = 4.4`, `cast_shadows = True`, `light_source_angle = 2.2`) под ~40° сбоку-сверху, чтобы складки читали объём.
  - Слабый холодный `RectLight` fill (`22 cd`), мягкий фронтальный fill (`11 cd`) и два контровых rim-света (`52 cd`) по силуэту — **не пересвечивать тени**!
  - Фиксированная экспозиция (`PostProcessVolume` + `SceneCapture2D`: `auto_exposure_min_brightness = 1.0`, `max_brightness = 1.0`, `bias = 0.42`), чтобы рендеры не плавали по яркости.
  - Для светящихся пропсов (зелье, кристалл, фонарь) привязывать к тому же сокету мягкий `PointLight` (`0.28 cd`, `attenuation_radius = 38 см`, `cast_shadows = False`) — даёт живой рефлекс на пальцы, манжету и скулу.

---

## 3. Безопасный переимпорт и изоляция уровня

1. **Изоляция от продакшена:** хранить экспериментальных/доработанных модульных персонажей в `/Game/Experiments/<Key>Modular/` (или указанной целевой папке), **не трогая** боевые карты (`S08Arena.umap`), `S08HeroesV2.json` и `PipelineCandidates/` без явного запроса.
2. **Удаление устаревших ассетов перед переимпортом:** перед свежим импортом FBX удалять старые `Anim_*`, `SK_*`, `SM_*`, `*_PhysicsAsset`, `*_Skeleton`. Иначе UE 5.9 может оставить кэшированную привязку скелета (`did not bind to shared skeleton!`) или старые оси StaticMesh.
3. **Жёсткая защита `new_level()`:** если уровень уже существует, `level_sub.new_level(UE_LEVEL)` может тихо вернуть `False`, и скрипт начнёт спавнить актёров прямо на активную боевую карту! **Обязательно:**
   ```python
   if EAL.does_asset_exist(UE_LEVEL):
       EAL.delete_asset(UE_LEVEL)
   ok_new = level_sub.new_level(UE_LEVEL)
   # ...
   world = u.EditorLevelLibrary.get_editor_world()
   if "L_<Key>ModularShowcase" not in str(world.get_name()):
       raise RuntimeError(f"SAFETY ABORT: wrong world '{world.get_name()}'!")
   ```
4. **Проверка `UnrealEditor.exe` перед headless-импортом:** если открыт прошлый предпросмотр этого же showcase-уровня, проверить его `Win32_Process.CommandLine` (должно совпадать с `L_<Key>ModularShowcase|focus_showcase_camera`) и закрыть **только** его, чтобы освободить блокировки `.uasset`/`.umap`. Никогда не убивать чужие процессы `UnrealEditor.exe` по имени!

---

## 4. Рантайм-компас осей StaticMesh

В UE 5.9 `SkeletalMesh` идёт через Legacy FBX (`LogFbx`), а `StaticMesh` может идти через **Interchange (`LogInterchangeEngine`)**, который способен проигнорировать `static_mesh_import_data.import_rotation = (0, -90, 0)`. В результате пропсы в руках разворачиваются на 90° боком.

**Математическая защита в `install_real_skeletal_mesh_sockets(body_sk, sm_meshes)`:**
1. Измерить реальные оси импортированного `SK_<Hero>_Body` по костям `head` и `eye_l/eye_r` (`fwd_axis`, `left_axis`, `front_yaw ≈ 0.0°`).
2. Измерить реальные локальные габариты асимметричных `StaticMesh` (например, глубина vs ширина саквояжа и направление дужек очков) → определить `sm_local_fwd` и локальный поворот коррекции `sm_pre_rot`.
3. При вычислении `prop_rest_rot` проверить оба порядка `compose_rotators(sm_pre_rot, canon_rot)` через `u.MathLibrary.transform_direction(txf, sm_local_fwd)` и `transform_direction(txf, (0,0,1))` и **жёстко ассертнуть** суммарную ошибку осей `< 0.05` (и ошибку обратного чтения позиции сокета `< 0.01 см`).

---

## 5. Живая синхронизация сокетов

- На каждом лидере `*_Body_Leader` (`SK_<Hero>_Body`) обязательно выставлять:
  ```python
  body_smc.set_forced_lod(1)  # LOD0 в Hero Showcase (LOD1/LOD2 работают в игре)
  body_smc.set_editor_property(
      "visibility_based_anim_tick_option",
      u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
  )
  body_smc.set_editor_property("enable_update_rate_optimizations", False)
  body_smc.set_update_animation_in_editor(True)
  ```
- Одежда (`Hair`, `Coat`, `Waistcoat`, `ShirtCravat`, `Trousers`, `Shoes`, `WatchChain`) крепится через `pmc.set_leader_pose_component(body_smc, True)`.
- Ручные и головные пропсы (`Flask`, `Bag`, `TopHat`, `Spectacles`) имеют `mobility = MOVABLE`, `NoCollision`, и крепятся к реальным `USkeletalMeshSocket` через `pa.attach_to_component(body_smc, u.Name(socket_name), SNAP_TO_TARGET, SNAP_TO_TARGET, KEEP_WORLD, False)`.
- **Важно про просмотр живой анимации в Editor:** в режиме редактирования (без Simulate) `override_animation_data(..., is_playing=True)` может не продвигать кадры, пока не запущен **Simulate (`Alt+S`)**. При нажатии `Alt+S` в проекте `Unmatched` штатный GameMode поднимает UMG-окно `Sign in` — при проверке живого движения нужно либо временно задать `World Settings -> GameMode Override = GameModeBase`, либо после проверки 2 кадров (`t1` и `t2`) выйти из Simulate (`Esc`) и оставить пользователю чистый **Game View (`G`)**.

---

## 6. Видимый запуск на рабочем столе

- Команды `run_command` на Windows исполняются в скрытом изолированном рабочем столе (`WinSta0\exebox-*`), поэтому запущенный через `run_command` `UnrealEditor.exe` **невидим на мониторе пользователя**.
- Для показа готовой сцены пользователю **всегда делегировать** запуск `UnrealEditor.exe` субагенту **`browser-mcp-worker` (`Model: "flash"`)** с инструментом `windows-mcp` (работает на реальном интерактивном `WinSta0\Default`), передавая точный путь `.uproject`, путь уровня, `-ExecCmds="py <focus_showcase_camera.py>"`, требование нажать `G` (Game View — скрывает гигантские иконки лампочек поверх пропсов!), проверить живую анимацию (`Alt+S` — 2 скриншота с интервалом `1.2–1.5 с`), затем остановить Simulate (`Esc`), вернуть чистый `G` (Game View) и вернуть скриншот подтверждения.
