# UE 5.9 Look-Dev, LOD0-лок, Mip-Guard, CPD 12/13/14 и Реальная Доска (Этапы 7–8, v2.0)

## Содержание
1. [Защита текстурного стриминга (Mip-Guard)](#1-защита-текстурного-стриминга)
2. [LOD0-лок модульных мешей (доказано 173–251 FPS на `S08Arena`)](#2-lod0-лок-модульных-мешей)
3. [Мастер-материалы UE 5.9: сухая шерсть под доску + нативный CPD 12/13/14](#3-мастер-материалы-и-нативный-cpd)
4. [Курированная студийная съёмка без фотобомбинга и пятен света](#4-чистая-студийная-съёмка)
5. [Безопасный переимпорт, изоляция и рантайм-компас осей StaticMesh](#5-безопасный-переимпорт-и-компас-осей)
6. [Этап 8: Проверка 2×-кропами на реальной доске Marmoreal и живой запуск](#6-этап-8-реальная-доска-и-живой-запуск)

---

## 1. Защита текстурного стриминга

**Урок из бага с чёрным торсом Доктора Джекила:** одиночный `SceneCapture2D` сразу после переимпорта 4K-текстур может считать неподгруженный 16×16 мип `T_*_AO.png`, выжигая модуль в сплошной чёрный цвет!

**Обязательный стандарт v2.0 (`modular_common_ue5.py`):**
1. При импорте **каждой** текстуры выставлять `tex.set_editor_property("never_stream", True)` и `virtual_texture_streaming = False`.
2. Перед серией `SceneCapture2D` обязательно прогонять консольные команды:
   ```python
   for cmd in (
       "r.Streaming.PoolSize 4096",
       "r.Streaming.FullyLoadUsedTextures 1",
       "r.Streaming.Boost 10",
       "r.MipMapLODBias 0",
   ):
       u.SystemLibrary.execute_console_command(world, cmd)
   ```
3. Делать **2-проходный прогрев захвата** (холостой тик/рендер кадра перед финальной записью PNG).

---

## 2. LOD0-лок модульных мешей

**Урок из провала R4 на доске Marmoreal:** `sk_mesh.get_editor_property("lod_info")` в UE 5.9 Python не существует (кидает исключение!), а автогенерируемые LOD1/LOD2 на дистанции камеры доски `K1`/`K2x2.5` сбрасывают многослойные модули до 25% треугольников — это мгновенно схлопывает лица и пробивает подслои сквозь плащи/жилеты.

**Правильный стандарт v2.0:**
- Для всех модульных `SK_*` ассетов **не генерировать** разрушающие LOD1/LOD2 (а если они появились при импорте — сразу удалять через `SkeletalMeshEditorSubsystem.remove_lods(sk, list(range(1, n)))` и сохранять ассет).
- **Проверено на реальной доске `S08Arena` (4 модульных героя, 1920×1080, D3D12 SM6, Lumen GI+Refl, TSR 100%):** **204–251 FPS** (`2.2–2.3 ms GPU`) на `K1` и **173–240 FPS** (`2.4–2.5 ms GPU`) на `K2x2.5`, `hitches50 = 0`!
- В `audit_ue5_character.py` `lod_count == 1` — штатный целевой статус для модульных героев.

---

## 3. Мастер-материалы и нативный CPD

### Калибровка материалов под оба освещения (Студия + `marmoreal-night` `skyIntensity=3.0`)
- **Сухая матовая шерсть / сукно / плащи (`M_Mod_Fabric`, `MSM_CLOTH`, `two_sided=True`):**
  - `Specular = 0.05–0.06` (убирает эффект резины!),
  - `RoughMin = 0.89–0.90`, `RoughMax = 0.98–0.99`,
  - `SheenWeight = 0.14–0.18` (деликатный ворс на касательных углах, не пластиковый отблеск),
  - `AOStrength = 0.88–0.92`, `CavityStrength = 0.78–0.85`, `BakedNormalStrength = 0.92–1.05`, `DetailNormalStrength = 0.95–1.15`,
  - Глубокий линейный `BaseColorTint` (`0.06–0.12` для тёмных пальто/плащей), чтобы складки не превращались в плоский мел при `skyIntensity=3.0`.
- **Кожа (`M_Mod_Skin`, `MSM_SUBSURFACE`, v2.6):** ВСЕ 7 скалярных/векторных параметров (`AOStrength`, `CavityStrength`, `BakedNormalStrength`, `PoreStrength`, `RoughnessMin`, `RoughnessMax`, `SubsurfaceColor`) обязаны быть реально заведены в HLSL/узлы графа (раньше параметры висели неподключёнными!). Дополнительно действует **Roughness-Masked Beard/Brow-Safe SSS**: когда `T_Body_Roughness > 0.68` (борода, щетина, брови), `SubsurfaceColor` и микропоры `T_Skin_MicroPore_N` плавно сводятся к `0.0`, чтобы растительность на лице оставалась матовыми волосами без воскового красного свечения (паритет с Синдбадом и Носильщиком). Рекомендуемый `SubsurfaceColor`: тёплый `(0.16, 0.042, 0.024)` для живых героев, приглушённый холодно-бледный `(0.09, 0.032, 0.038)` для вампиров.
- **Волосы (`M_Mod_Hair`):** линейный `BaseColorTint >= 0.035` + мягкий `Roughness = 0.48–0.65` (анти-`vantablack`).
- **Светящиеся пропсы:** `PointLight` на сокете строго `<= 0.12 cd`, `attenuation_radius <= 24 см` (чтобы никогда не заливать кисти и рукава кислотным неоном!).

### Нативный Custom Primitive Data (CPD 12 / 13 / 14) в каждом Master-материале
Подключается сразу на Этапе 7 (или через `tools/art/modular/upgrade_modular_materials_cpd.py`):
- **CPD 12 (`HitTint`):** чистый алый Fresnel-ободок (`pow(1.0 - ndv, 2.85)`) — **0 розовой/фиолетовой грязи** на лице и костюме!
- **CPD 13 (`Dissolve`, `0..1`) + CPD 14 (`DissolveStyle`: `0` = Fade, `1` = Ash):**
  - масштабно-инвариантная высота `(WorldPos.z - ActorPos.z) / scaleZ` (синхронно по телу, одежде и пропсам при любом масштабе доски!),
  - плавный **2-октавный макро-FBM** (`freq = 0.048`, вес шума `0.22`) — читаемая скульптурная волна горения без «оранжевой лапши» даже на 50px высоте фигурки!
  - узкая чёткая кромка углей (`emberEdge = 0.025`, `emberHot = 0.010`, `charBand = 0.095`), ослабленный emissive изнанки (`0.12×`),
  - **обязательное обугливание изнанки среза:** `if (Parameters.TwoSidedSign < 0.0) { bc *= 0.08; }` — внутри обгорающих штанин и плаща тёмный уголь, а не светлые пустые трубы!

---

## 4. Чистая студийная съёмка

- **Ноль фотобомбинга в сольных кадрах:** при съёмке `02`, `04`, `05`, `06`, `07`, `08` скрывать два соседних скина (`set_actor_hidden_in_game(True)` / `set_is_temporarily_hidden_in_editor(True)`) — в кадре одиночного героя никогда не торчит край руки или плаща соседнего скина!
- **Чистый градиентный фон без конуса прожектора:** широкий мягкий `RectLight` key + деликатный fill + два контровых rim-света; избегать узкого `SpotLight`, режущего задник жёстким треугольником!
- **Курированные палитры 3 скинов:** благородные исторические/фэнтезийные палитры (шерсть, бархат, парча, кожа, состаренная латунь/серебро/медь) — **никаких кислотных гача-перекрасов**. 3-й скин всегда снимает верхний слой (`Cape`/`Coat`/`Cloak`) для честного 360°-кадра спины `03`.

---

## 5. Безопасный переимпорт и компас осей

1. **Принудительная фабрика `task.factory = u.FbxFactory()` в UE 5.9:** без явного указания `u.FbxFactory()` движок маршрутизирует FBX через Interchange `OverridePipeline`, который игнорирует `create_physics_asset=True`, `use_t0_as_ref_pose=False` и ломает костные треки анимаций и `AnimPoseExtensions.get_reference_pose`. Всегда передавать `task.factory = u.FbxFactory()` и `custom_sample_rate = 24`, `import_bone_tracks = True`!
2. Перед свежим импортом удалять старые `Anim_*`, `SK_*`, `SM_*`, `*_PhysicsAsset`, `*_Skeleton` внутри `/Game/Experiments/<Key>Modular/`.
3. Удалять старый `UE_LEVEL` до `new_level(UE_LEVEL)` и делать `assert "L_<Key>ModularShowcase" in world.get_name()`.
4. На всех `*_Body_Leader`: `visibility_based_anim_tick_option = ALWAYS_TICK_POSE_AND_REFRESH_BONES`, `enable_update_rate_optimizations = False`, `set_update_animation_in_editor(True)`.
5. **Рантайм-компас осей StaticMesh:** в `install_real_skeletal_mesh_sockets` проверять реальные локальные габариты импортированного `StaticMesh` (`wide_x` / `front_ctr` / `back_ctr`) и ассертить ошибку осей `< 0.05` и ошибку позиции сокета `< 0.01 см`.
6. **Освещённый музейный фон (`Studio_BackdropWash`):** всегда ставить мягкий `RectLight` на заднюю стену + `BgColor ≈ (0.095, 0.10, 0.112)` и отдельные `Studio_BackKey` / `Studio_WalkKey` / `Studio_ActionKey` для удалённых фигур, чтобы тёмные плащи и кадр спины `03` никогда не проваливались в чёрную пустоту.

---

## 6. Этап 8: Реальная доска и живой запуск

1. Добавить `modular`-блок нового героя в `unreal/Unmatched/Config/Heroes/S08HeroesV2.json` через `tools/art/modular/register_modular_heroes_json.py` (проверить, что все указанные `.uasset` существуют на диске!).
2. Сгенерировать read-only bench-фикстуру (копия `Config/Bench/S08BenchMarmoreal.json` в `work/bench_fixture_<hero>.json` с новым героем на центральной клетке Marmoreal `M17`/`M18`/`M22`) и прогнать реальную доску:
   - Pass A: `Idle`, `Walk`, `LungeAttack`, `DefenseBlock`, `DeathSettle` (`K1` и `K2x2.5`, `-Bench -S08ModularNextLevel -BenchFixture=...`)
   - Pass B: `Ash Dissolve` (`-BenchFx=ash,f-0-hero,0.48;...`, `K2x2.5`)
   - Убедиться, что `git status -s unreal/Unmatched/Content/S08/` пуст (`S08Arena.umap` нетронута!).
3. Нарезать **2× nearest-neighbor кропы** каждого состояния с `K2x2.5` и осмотреть глазами через `read_file`!
4. Прогнать C++-автотесты `Unmatched.S08.Modular` (`3/3 Success`).
5. Для живого запуска витрины/арены на мониторе пользователя (`WinSta0\Default`) **всегда** использовать `browser-mcp-worker` (`Model: "flash"`) через `windows-mcp`, включая чистый Game View (`G`) и проверку сохранности чужих окон `UnrealEditor.exe`.

---

## 7. Боевые правки UE 5.9 v4.0/v4.1 (PBR, Dissolve, доска)

1. **Продольная текстура дерева (`T_Wood_Grain_N.png`):** на луках, древках стрел и тростях запрещён сотовый/булыжный Voronoi (`Leather_N`) — всегда генерировать и подключать `mcb.generate_woodgrain_normal(FABRIC_DIR / "T_Wood_Grain_N.png")` (`DetailNormalStrength: 0.30..0.52`).
2. **Антиалиасинговая 2K-маска подкладки плаща (`T_Cape_LiningMask.png`):** никогда не делить внешнюю/внутреннюю подкладку по грубым треугольникам `face.material_index` (даёт «8-битную лесенку» на воротнике) — запекать гладкую 2048px маску с размытием 4px в Blender и смешивать в `M_Mod_Fabric` через `LiningMaskStrength`.
3. **Обсидиановая подставка под игровую доску (`MI_<Hero>_Pedestal_Shared`):** использовать тёмный обсидиан `(0.022, 0.022, 0.026)`, `Roughness: 0.54`, `Metallic: 0.22` (светло-серые диски `(0.11..0.12)` выглядят чужеродными бетонными блинами на кольцах Marmoreal!). При совмещении с `Sherlock` (16 см база) в `L_ModularCombatArena` указывать `pedestal_z_scale: 2.58` для V2-подставок высотой 6.8 см.
4. **Органический 3D FBM Ash Dissolve (`CPD_COMBAT_HLSL`):** вес 3D-шума в формуле фронта эрозии `h = (1.0 - diag) * 0.58 + noise * 0.42` с `emberEdge = 0.042` и `charBand = 0.165` — даёт рваную живую кромку сгорания вместо ровного горизонтального «лазерного» среза.
5. **CLI-флаги UE 5.9 на Windows:**
   - В `-ExecutePythonScript="c:/Users/..."` **всегда** использовать прямые слэши `/` (иначе `\r` в `\ren` интерпретируется как CR-escape!).
   - Запускать headless `UnrealEditor.exe` в PowerShell строго через `Start-Process ... -PassThru -Wait -WindowStyle Hidden`, иначе PowerShell возвращается мгновенно, не дождавшись рендера.
   - Для прохода поз на доске Marmoreal передавать точный флаг `-BenchClipPose=Idle@q25;Walk@8;LungeAttack@8;DefenseBlock@8;DeathSettle@24` (а не `-BenchPoseClips`).
6. **`compass_prop_name = None` для асимметричных спинных пропов:** на колчанах и рюкзаках с несимметричными лямками/пряжками нельзя запускать авто-переворот осей по центру габарита (`front_ctr`), иначе компас развернёт колчан на 180° и спрячет ремни внутрь спины!
7. **Защита от отсечения фрустумом на LeaderPose-модулях:** на всех дочерних `SkeletalMeshComponent` ставить `use_attach_parent_bound = True` и `bounds_scale = 8.0` — модули одежды/оружия никогда не пропадают на краях кадра и в макро.
8. **Чистота кожи и процедурных подмешей:** для тисненой кожи выставлять `GrainContrast = 0.0` (убирает зернистый шум поверх 4K normal-карты); на процедурных сабмешах, добавленных после QuadriFlow, выставлять `use_baked = False`, чтобы не натягивать чужой AO/Normal.
9. **Широкий + контурный CPD 12 `HitTint` и 3/4 Rembrandt-освещение студии и арены (v2.6):**
   - В студии (`setup_clean_studio_v2`) калибровать свет под эталон Синдбада/Носильщика/Шерлока: боковой 3/4 ключевой `KeyLight=4.35`, деликатный `FrontSoft=5.5`, `BackdropWash=10.0`, `SkyLight=0.50`, `BgColor=(0.044, 0.048, 0.058)`, `auto_exposure_bias=0.24` — никакой плоской фронтальной вспышки, съедающей объём скул и глазниц!
   - В 6-геройной арене (`L_ModularCombatArena`, `tools/art/modular/render_modular_combat_verify.py`): драматичный 3/4 `KeySun=3.15` (`pitch=-38, yaw=146`), приглушённые фронтальные `RectLight` (`44/18/40` вместо выжженных `165/48/145`), `SkyLight=0.42`, `auto_exposure_bias=-0.18` и глубокий матовый сланцевый фон — крайние слоты выровнены по экспозиции, а рельеф всех 6 лиц читается единообразно.
