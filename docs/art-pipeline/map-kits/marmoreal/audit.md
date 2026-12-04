# Эталонный аудит и производственный чертёж карты: Marmoreal (Мармореаль — Вишнёвый сад)

- **Статус**: **GOLD REFERENCE (Золотой эталон проекта)** — собрана и принята по делегированию в UE 5.9 (`ENV-U16` / `GD-058` / `VS-6 F4`)
- **Дата фиксации пакета Art Hub**: 2026-12-04
- **Канонические исходники UE5**: `unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json` (`marmoreal-original` / `marmoreal-night`), `unreal/Unmatched/Config/ArtBoards/EnvLayouts/marmoreal.layout.json`, `tools/art/concept_paste/manifest.marmoreal.json`, `backend/prisma/fixtures/boards/marmoreal.topology.json`
- **Связанные файлы комплекта**: `docs/art-pipeline/map-kits/marmoreal/{map.json, props.json, sourcing.json}`

---

## §1. Изучение локации и визуальный аудит эталона (`marmoreal.webp` + UE5 `GD-058`)

### 1.1 Идентификация карты и статус в репозитории
- **Ключ / Slug**: `marmoreal` (`boardId: c121b47f8d6eb28daccb76d05`)
- **Название EN / RU**: Marmoreal / Мармореаль
- **Набор Unmatched**: *Battle of Legends, Volume One* (герои: King Arthur, Alice, Medusa, Sinbad)
- **Официальная топология (верифицирована в UE5 и backend)**: **31 клетка**, **42 ребра**, **8 цветовых зон** (`gray`, `green`, `blue`, `violet`, `purple`, `red`, `brown`, `yellow`), **21 мультизонная клетка**, 4 стартовые позиции (`1 → M13`, `2 → M31`, `3 → M03`, `4 → M11`).
- **Исходное изображение эскиза**: `1337×866 px` (`https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/fSjL2a545hq05s9cWiGKn.webp`; в git не коммитится по правилу ENV-U3).
- **Принятые рендеры UE5 (packaged `-Bench`, 6 фигур v2, `RENDER reference=1`)**:
  - `docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K1-1920x1080.jpg`
  - `docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K2x1p6-1920x1080.jpg`
  - `docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K2x2p5-1920x1080.jpg`

### 1.2 Визуальная анатомия вишнёвого сада Мармореали
Мармореаль — это **ночной мраморный дворцовый партер-сад в окружении цветущих вишнёвых деревьев (сакур)** под прохладным сине-лунным небом. Именно его архитектурная ясность, тёпло-холодный контраст и тактильная фотореалистичность PBR-материалов задают визуальный стандарт для всех 29 карт Unmatched:

1. **Северная высокая мраморная галерея (`gray`, 6 клеток)**: светло-мраморная терраса вдоль верхнего фасада дворца с центральным полукруглым балконом и деревянной лестницей спуска в сад.
2. **Центральный углублённый зелёный партер (`green` 14 кл. + `blue` 14 кл. + `purple` 5 кл.)**: ухоженный тёмно-изумрудный газон со спирально выстриженными самшитовыми завитками и кустами цветущих розовых роз — все 21 мультизонная клетка читаются чисто благодаря чёткому разделению фактур внутри кругов.
3. **Западный и восточный мраморные променады (`yellow` 5 кл., `red` 4 кл., `violet` 4 кл.)**: широкие террасы из светло-кремового и розовато-сиреневого мрамора с обрушенными участками балюстрады, сколотыми каменными блоками и **5 деревянными садовыми лестницами**, соединяющими перепады высот.
4. **Двойная полукруглая южная лестница и нижняя гравийная тропа (`brown`, 7 клеток)**: симметричные изогнутые мраморные ступени, спускающиеся с боковых террас к центральной арке прохода и земляной тропе вдоль южной кромки сада.
5. **Цветущее вишнёвое кольцо по внешнему периметру (W / E / SW / SE)**: густые раскидистые кроны цветущих розовых вишен (`SM_EnvFab_SakuraBirch`, `SM_EnvFab_SakuraTwisted`), формирующие «оправу» вокруг игровой плиты, с 4 тёплыми коваными фонарями на мраморных тумбах и северным мраморным порталом дворца.

---

## §2. Пространственная анатомия диорамы (Канонический стандарт ENV-MAPS)

### 2.1 Игровая плита, рама `frame-002` и поднос `T2`
- **Игровая плита (`map-image`)**: `1337×866 px` × **`2/3 UU/px` = `891.333 × 577.333 UU`**, высота `Z = -0.5 UU`. Текстуры 4K: `T_Marmoreal_Map_BC_4K`, `T_Marmoreal_Map_GameMask_4K`, `T_Marmoreal_Map_GameSDF_4K`, `T_Marmoreal_Map_SpaceID_4K` (`MI_Marmoreal_MapBoard`). Логотип `UNMATCHED | MARMOREAL` в левом нижнем углу удалён (`logo paint-out`).
- **Тяжёлая модульная рама (`ASSET-MAP-FRAME-002`)**: ширина `frameUU = 24 UU`, внешние границы **`|X| ≤ 469.667 UU`**, **`|Y| ≤ 312.667 UU`**. Тёмное дерево с металлическими угловыми скобами (`+2 UU`), контраст металл/дерево `ΔL* ≥ 19`.
- **Поднос диорамы (`T2`)**: `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU`, верхняя грань `Z = -3 UU`. Фартуки вокруг рамы:
  - **Север (`-Y`)**: `202.33 UU` — дворцовый мраморный фасад (`SM_Env_Portal`, `SM_Env_BackWall_*`, `SM_Env_ArcadeBay`), кипарисы (`SM_Env_Cypress`), аркадные лианы.
  - **Запад и Восток (`±X`)**: `310.33 UU` — вишнёвый сад (`SM_EnvFab_Sakura*`), мраморные балюстрады, вазоны, розовые клумбы, фонари `lantern-w`/`lantern-e`.
  - **Юг (`+Y`, ближний план)**: `112.33 UU` — **строгий потолок высоты `≤ 25 UU` над `Z = 0`** (низкие камни, лаванда, папоротник, каменный срез террасы, уходящий в синий ночной туман).

### 2.2 Режим задника (`paste` по умолчанию + `lit3d` откат)
- **Основной режим (`ENV-U16`, по умолчанию)**: `paste` (`T_Marmoreal_ConceptPlateB` + `T_Marmoreal_ConceptAnim` RGBA, гомография `rms = 0.219 px`). Обеспечивает `T4 ≥ 1.0 texel/px`, параллакс `T5 = 0.0 px`, GPU K1 `2.14 ms` (`−0.35 ms` быстрее 3D P5c) и стабильные `60.0 FPS` на K1 / K2×1.6 / K2×2.5.
- **Откат (`-NoConceptPaste`, `lit3d` P5c)**: 64 инстанса из 21 меша (`EnvLayouts/marmoreal.layout.json`), 0 пивотов и 0 эмиттеров Niagara внутри `|X| ≤ 471.67`, `|Y| ≤ 314.67`, зазор до всех 31 кругов клеток `≥ 4 px` на зумах `300..2880.2 UU`.

---

## §3. Поверхности, палитра PBR-материалов и микро-сторителлинг

### 3.1 Художественная планка и палитра HEX
- **Стиль**: **фотореалистичная ночная мраморно-садовая PBR-диорама** с мягким ночным балансом (без «детской игрушки», без мультяшной обводки, без плоского пластика).
- **Опорная палитра HEX**: `#1B2740` (ночное лунное небо и тени), `#E8B8C8` (лепестки сакуры), `#D9D6D2` (выветренный светлый мрамор), `#4B6B51` (тёмный ночной партер и самшит), `#FF9A45` (тёплое пламя фонарей), `#8B7596` (сиреневая терраса), `#C8A47B` (тёплый песчаник/лестницы), `#3B4A59` (сине-сланцевый камень и туман).

### 3.2 Повторное использование CC0-библиотеки проекта (`material-library/sources.json`)
- **Архитектура и камень**: `Marble012` (`stone_base` — основной мрамор дворца, балюстрад, вазонов и тумб), `PavingStones138` (плиты террас и садовых ступеней), `Tiles143` (узорчатый пол галереи), `Rock058` (южный обрыв подноса и сколы), `Gravel021` (гравийная дорожка).
- **Ботаника и грунт**: `Bark012` (кора вишен и кипарисов), `LeafSet024` (кроны, самшит, плетистые розы, лианы), `Grass005` (ночной газон партера), `Moss002` (мох в швах мрамора и у оснований тумб), `Ground076` (сырой тёмный грунт под кронами).
- **Металл и дерево**: `Wood051` / `Planks023A` (5 деревянных лестниц и двери портала), `Metal038` (`steel_blued` — кованые корпуса фонарей и бра), `Metal048A` (`brass` — латунная фурнитура портала и фонарей).
- **Дополнительные CC0-текстуры Poly Haven** (для вариативности 3D-деталей): `marble_01`, `marble_tiles`, `brown_mud_leaves_01`.

### 3.3 Микро-сторителлинг и переходы поверхностей
- Мягкий переход от мраморных ступеней к мшистым стыкам и гравию; опавшие розовые лепестки сакуры, собравшиеся в углах балюстрады и у оснований тумб; сколотые мраморные блоки рядом с треснувшей западной стеной и деревянные переносные лестницы, объясняющие переходы между ярусами сада.

---

## §4. Архитектура освещения и читаемость игрового поля (Золотой эталон `1 + 6`)

### 4.1 Базовый риг света (`marmoreal-night` + `marmoreal-original`, `EV100 = 2.05`)
- **Экспозиция**: `histogram-fixed`, `EV100 = 2.05`, `minBrightness = maxBrightness = 4.14106`, `bias = 0.0`.
- **Направленный ключ (`key`)**: `rot = [-55, 30, 0]` *(зафиксирован для всех карт проекта!)*, `intensity = 3.5 lux`, `colorLinear = [0.62, 0.72, 0.95]`, `castShadows = true`, `distanceUU = 3600`, `cascades = 2`.
- **SkyLight**: `TC_S08_AmbientDome`, `lowerHemisphereIsBlack = false`, `intensity = 3.0`, `colorLinear = [0.6, 0.7, 1.0]`.
- **Бюджет точечных источников (`1` профиль + `5` раскладка = строго `6`, все `castShadow = false`, `Jaccard < 0.5`)**:

| # | Источник | Роль | Позиция (UU) | Цвет | Интенсивность / Радиус | Мерцание |
|---|---|---|---|---|---|---|
| 1 | `moon-pool` | Профиль (холодный купол) | `[0, 0, 750]` | linear `[0.85, 0.90, 1.0]` | `260 cd` / `r 1250` | нет (держит поле ярче окружения: `surround/map = 0.59`) |
| 2 | `lantern-nw` | Раскладка (тёплый, СЗ) | `[-448.5, -435.0, 97.0]` | `#FF9A45` | `80 cd` / `r 480` | `amp 0.09 @ 4.0 Hz` |
| 3 | `lantern-ne` | Раскладка (тёплый, СВ) | `[445.7, -433.2, 97.0]` | `#FF9A45` | `80 cd` / `r 480` | `amp 0.10 @ 4.5 Hz` |
| 4 | `lantern-w` | Раскладка (тёплый, З) | `[-659.7, 108.4, 97.0]` | `#FF9A45` | `75 cd` / `r 460` | `amp 0.12 @ 5.0 Hz` |
| 5 | `lantern-e` | Раскладка (тёплый, В) | `[668.8, 110.4, 97.0]` | `#FF9A45` | `75 cd` / `r 460` | `amp 0.11 @ 5.5 Hz` |
| 6 | `portal-glow` | Раскладка (тёплый, С-центр) | `[-4.1, -410.5, 260.7]` | `#FFB066` | `65 cd` / `r 380` | статичное свечение арки (+2 шейдерных бра `sconce-door-w/e` без PointLight) |

### 4.2 Свет миниатюр (`heroLight` P9c, Channel 1 only, `litPedestal: false`)
- **Режим `paste` (P9c)**: `H-key` `5.5 lux` `#FFF0E0` (`azimuth 60°`, `elevation 42°`, `cones 22°/32°`, `heightMul 2.5`, `radiusMul 2.2`, `specularScale 0.5`, `contactShadowLength 0.1`); `H-rim` `2.75 lux` (`0.5× key`) `#C8D8FF` (`azimuth 165°`, `elevation 22°`, `cones 16°/30°`, `specularScale 1.0`).
- **Откат `-NoConceptPaste` (`heroLightNoPaste` P9b)**: `H-key` `7.0 lux` `#D8E2FF`, `H-rim` `3.5 lux` `#C8D8FF` (компенсация розового рефлекса 3D-сакур).
- **Состояния**: `activeMul = 1.15`, `breathHz = 0.4`, `breathAmp = 0.04` (заморожено в `-Bench`), `defeatedMul = 0.0`.

### 4.3 `mapGrade`, `fog` и измеренные пороги читаемости (`GD-058`)
- **`mapGrade`**: `nightEV: -0.35`, `nightSaturation: 0.75`, `lift: 1.75`, `nightTintLinear: [0.97, 1.0, 1.05]`, `maskSaturation: 1.44`, `liftSaturation: 1.30`, `maskInverseTintLinear: [0.983, 1.01, 0.947]`.
- **`fog`**: `colorLinear: [0.20, 0.255, 0.46]`, `density: 0.32`, `heightFalloff: 0.20`, `heightZ: -400`, `startDistanceUU: 2900`, `endDistanceUU: 6000`, `maxOpacity: 1.0` (игровое поле вне тумана).
- **Измеренные результаты `GD-058` / `VS-6 F4`**:
  - `G5` минимальная смежная пара зон: **`ΔE76 = 23.65`** (`brown ↔ red`) **≥ 23.2 (PASS)**.
  - `G5` контраст кольца выбора: **`ΔL* = 36.2` (K1) / `43.1` (K2×1.6) ≥ 30 (PASS)**.
  - `D2–D6`, `H2` — **PASS**, `D1` — **PASS по делегированию (P9c 0.968 ≥ P9b 0.965)**.
  - Яркость карты vs окружения: `K1 map ROI mean luma = 115.4`, `surround/map = 0.59`.

---

## §5. Живое движение, VFX и Ambient SFX

### 5.1 Детерминированный слой движения (строго вне клеток, freeze/off в `-Bench` и `reducedMotion`)
- **Шейдер `T_Marmoreal_ConceptAnim` RGBA**:
  - `R` — мерцание 4 фонарей + 2 бра у портала (измеренный размах `6.5–11.4%`, `VS-6 F4`).
  - `G` — мягкий ветер в кронах вишен и кипарисов (`ampPx: 0.4`, `hz: 0.25`, `gustHz: 0.6`, `gustAmp: 0.35`, `wavePx: 400`).
  - `B` — медленный дрейф ночного синего тумана по краям террасы (`opacity: 0.22`, `panPxPerS: [6, 0]`, `noisePx: 220`, `colorSrgb: "#2A3A58"`).
  - `A` — маска зон спавна частиц над тёмными кустами (вне игровых маркеров).
- **CPU Niagara (в `EnvLayouts/marmoreal.layout.json`, 10 эмиттеров, 0 новых PointLight)**:
  - `/Game/EnvKit/FX/NS_Env_CherryPetals` (на базе `FreeParticle_SoftTofu / NS_leaf`, CC BY 4.0) — плавно кружащие палево-розовые лепестки сакуры над тёмными кустами (`EN-09`).
  - `/Game/EnvKit/FX/NS_Env_Fireflies` (на базе `FreeParticle_SoftTofu / NS_Sparkling_Animate_2`, CC BY 4.0) — редкие тёплые светлячки в кустах у боковых аллей.
  - `/Game/EnvKit/FX/NS_Env_LanternFlame` (на базе `Stylish_Fire_VFX`, ×4 на фонарях) — мягкие фитили внутри кованых фонарей.

### 5.2 Звук локации (`Ambience` bus, `02-audio-design.md` §4.8)
- **Стерео-постель (`AMB-MARMOREAL-BED`, 90–120 s loop, `-38 LUFS`)**: мягкий ночной ветер в цветущей листве сакур и тихий стрекот далёких ночных цикад (частотный коридор `200–700 Гц` свободен под музыку).
- **Точечные one-shots (макс. 3, `-30 ± 3 LUFS`, фиксированная панорама, пауза/бой ducking `-10/-4 dB`, выключены в `-Bench` и `reducedMotion`)**:
  1. `AMB-MARMOREAL-PETAL-GUST` (панорама `-0.55`, `24–55 с`) — мягкий порыв ветра с шелестом веток вишни.
  2. `AMB-MARMOREAL-OWL` (панорама `+0.62`, `50–110 с`, LPF) — далёкий приглушённый крик ночной совы за стенами дворца.
  3. `AMB-MARMOREAL-LANTERN-CREAK` (панорама `-0.40`, `35–80 с`) — едва слышное потрескивание масляного фитиля / металла фонаря на ветру.
- **Музыкальная совместимость**: тоника **A** (*A Dorian*, 84–92 BPM, камерные струнные, арфа, флейта — без агрессивного шума `> 6 кГц`).

---

## §6. Полный набор пропсов эталона (32 уникальных ключа)

Все 32 ключа полностью синхронизированы с `props.json` и `sourcing.json` (`reuse_existing: 21`, `free_direct: 6`, `free_kitbash: 2`, `blender_procedural: 3`, `custom_tripo: 0` — **100% без Tripo и без NoAI**).

| # | Ключ (`key`) | Название RU / EN | Роль | Приор. | `sizeM` (м) | Размещение | Маршрут | Трис cap |
|---:|---|---|---|---|---|---|---|---:|
| 1 | `palace-garden-portal` | Парадный мраморный портал / Carved Marble Palace Portal | `hero` | P0 | `5.2×2.2×6.4` | Север-центр | `reuse_existing` | 12 000 |
| 2 | `palace-backwall-centre` | Центральный фасад дворца / Marble Palace Centre Facade Wall | `backdrop` | P0 | `6.0×1.4×5.8` | Север-фасад | `reuse_existing` | 9 000 |
| 3 | `palace-backwall-bay-door` | Секция стены с арочной дверью / Palace Wall Arched Door Bay | `backdrop` | P0 | `4.2×1.2×5.2` | Север-крылья | `reuse_existing` | 7 500 |
| 4 | `palace-backwall-bay-windows` | Секция стены с высокими окнами / Palace Wall Mullioned Window Bay | `animated` | P0 | `4.5×1.2×5.4` | Север-крылья | `reuse_existing` | 8 000 |
| 5 | `marble-arcade-bay` | Мраморная садовая аркада / Vaulted Marble Garden Arcade Bay | `hero` | P0 | `4.0×1.8×4.4` | СЗ / СВ колоннада | `reuse_existing` | 8 500 |
| 6 | `marble-balustrade-section` | Мраморная балюстрада / Turned Marble Terrace Balustrade | `hero` | P0 | `3.2×0.55×1.15` | Кромки террас | `reuse_existing` | 4 500 |
| 7 | `lantern-marble-plinth` | Мраморная тумба фонаря / Fluted Marble Lantern Pedestal Plinth | `hero` | P0 | `0.75×0.75×1.9` | 4 точки света | `reuse_existing` | 3 500 |
| 8 | `marble-plinth-ball-finial` | Мраморный шар-навершие / Carved Marble Pier Ball Finial | `dressing` | P1 | `0.48×0.48×0.58` | Столбы балюстрад | `reuse_existing` | 1 800 |
| 9 | `classical-marble-urn` | Классическая мраморная ваза / Classical Carved Marble Garden Urn | `dressing` | P0 | `0.7×0.7×1.25` | Углы террас | `reuse_existing` | 4 000 |
| 10 | `formal-boxwood-hedge-bed` | Стриженая изгородь самшита / Clipped Formal Boxwood Hedge Bed | `dressing` | P0 | `2.6×1.1×0.95` | Кромки партера | `reuse_existing` | 4 500 |
| 11 | `tuscan-cypress-spire` | Стройный садовый кипарис / Slender Tuscan Garden Cypress | `backdrop` | P0 | `1.5×1.5×6.2` | Дальние углы СЗ/СВ | `reuse_existing` | 14 000 |
| 12 | `sakura-cherry-birch-tree` | Цветущая вишня (стройная) / Blossoming Cherry Orchard Tree (Slender) | `animated` | P0 | `4.2×4.2×6.0` | З / В / ЮЗ / ЮВ сад | `reuse_existing` | 28 000 |
| 13 | `sakura-cherry-twisted-tree` | Раскидистая цветущая вишня / Gnarled Blossoming Cherry Tree | `animated` | P0 | `5.2×4.8×6.4` | Главные кроны сада | `reuse_existing` | 36 000 |
| 14 | `arcade-climbing-vine` | Плетистый плющ аркады / Flowering Climbing Vine for Arcade | `animated` | P1 | `2.8×0.4×3.2` | Арки севера | `reuse_existing` | 5 000 |
| 15 | `wall-vine-curtain-a` | Занавес плюща (А) / Trailing Palace Wall Vine Curtain A | `animated` | P1 | `2.2×0.35×3.6` | Задняя стена | `reuse_existing` | 4 500 |
| 16 | `wall-vine-curtain-b` | Занавес плюща (Б) / Trailing Palace Wall Vine Curtain B | `animated` | P2 | `2.0×0.35×3.0` | Боковые балюстрады | `reuse_existing` | 4 200 |
| 17 | `portal-vine-garland` | Цветочная гирлянда портала / Draped Portal Vine Garland | `dressing` | P1 | `3.2×0.45×0.9` | Архитрав портала | `reuse_existing` | 3 500 |
| 18 | `garden-flower-bed-a` | Цветочная клумба (А) / Palace Parterre Rose Flower Bed A | `dressing` | P1 | `1.8×1.2×0.55` | Кромки СЗ/СВ/З/В | `reuse_existing` | 3 800 |
| 19 | `garden-flower-bed-b` | Цветочная клумба (Б) / Palace Parterre Rose Flower Bed B | `dressing` | P1 | `1.6×1.1×0.5` | Кромки З/В | `reuse_existing` | 3 500 |
| 20 | `lavender-border-cluster` | Куртина ночной лаванды / Nocturnal Lavender Border Cluster | `animated` | P1 | `1.2×0.9×0.65` | Тропы и юг ≤25 UU | `reuse_existing` | 2 800 |
| 21 | `flowering-urn-insert` | Цветы для мраморных ваз / Blooming Floral Urn Insert | `dressing` | P2 | `0.65×0.65×0.55` | Внутри вазонов | `reuse_existing` | 2 400 |
| 22 | `courtyard-lantern-head` | Кованый садовый фонарь / Wrought-Iron Courtyard Lantern Head | `animated` | P0 | `0.45×0.45×0.85` | Вершины 4 тумб | `free_direct` | 3 000 |
| 23 | `portal-wall-sconce` | Настенное бра у портала / Wrought-Iron Portal Wall Sconce | `animated` | P1 | `0.35×0.42×0.72` | По бокам портала | `free_direct` | 2 500 |
| 24 | `wooden-garden-ladder` | Деревянная садовая лестница / Weathered Wooden Terrace Ladder | `hero` | P0 | `0.65×0.18×2.4` | 5 переходов плиты | `free_direct` | 2 200 |
| 25 | `marble-palace-bust` | Мраморный бюст в нише / Classical Marble Bust Sculpture | `dressing` | P1 | `0.48×0.45×0.78` | Ниши северной аркады | `free_direct` | 4 800 |
| 26 | `garden-moss-rocks` | Замшелые камни террасы / Mossy Limestone Garden Border Rocks | `dressing` | P1 | `1.1×0.9×0.48` | Южная кромка ≤25 UU | `free_direct` | 3 500 |
| 27 | `orchard-fern-grass-tufts` | Папоротник и трава сада / Shaded Orchard Fern & Grass Tufts | `animated` | P2 | `0.95×0.95×0.42` | Под вишнями / Юг ≤25 | `free_direct` | 2 600 |
| 28 | `palace-garden-bench` | Садовая скамья / Classical Palace Garden Bench | `dressing` | P1 | `1.75×0.62×0.88` | СЗ / СВ променады | `free_kitbash` | 3 800 |
| 29 | `cracked-marble-rubble` | Осколки мрамора / Weathered Cracked Marble Rubble & Blocks | `dressing` | P2 | `1.2×0.95×0.42` | Разломы террас | `free_kitbash` | 2 500 |
| 30 | `grand-marble-staircase` | Парадная полукруглая лестница / Curved Twin Marble Staircase | `hero` | P0 | `5.6×2.8×1.8` | Южные террасы плиты | `blender_procedural` | 8 000 |
| 31 | `south-terrace-cliff-rim` | Южный каменный обрыв / South Terrace Limestone Rim & Tray Cliff | `backdrop` | P0 | `12.0×2.4×0.72` | Юг ≤25 UU над Z=0 | `blender_procedural` | 6 000 |
| 32 | `fallen-cherry-petals-decal` | Опавшие лепестки вишни / Drifted Pink Cherry Petal Decals | `dressing` | P1 | `2.2×2.2×0.02` | Все фартуки и ступени | `blender_procedural` | 200 |

---

## §7. Реестр проектных и бесплатных CC0-ассетов (`sourcing.json`)

- **Проектный EnvKit + AI-allowed Fab (`CREDITS-fab.md`)**: 11 собственных мраморных модулей `/Game/EnvKit/Marmoreal/*`, 10 садовых/вишнёвых мешей `/Game/EnvKit/Fab/Marmoreal/*` на базе AI-разрешённых паков `StylizedForest`, `Vine_Plants`, `Flowers_Pots`, плюс VFX `FreeParticle_SoftTofu` (CC BY 4.0) и `Stylish_Fire_VFX`.
- **Жёсткое исключение `NoAI`**: `Megaplant_Library` (Yoshino Cherry NoAI) и `StyleHex_Studio` (NoAI) **строго исключены** из эталонного автоматического пайплайна и всех производных карт.
- **Верифицированные CC0-модели Poly Haven (`polyhaven.com/a/...`, 2K glTF)**: `Lantern_01`, `street_lamp_01`, `street_lamp_02`, `ladder_sectioned_01`, `marble_bust_01`, `painted_wooden_bench`, `rock_moss_set_01`, `moss_01`, `fern_02`, `grass_medium_02`, `shrub_01`, `rock_07`, `boulder_01`.
- **EN Asset Search Terms**: `classical white marble balustrade arcade PBR CC0`, `blossoming cherry sakura tree photorealistic`, `fluted marble garden plinth urn`, `wrought iron courtyard garden lantern PBR`, `weathered wooden orchard ladder CC0`, `clipped boxwood parterre hedge moss marble`.

---

## §8. Справочные QA-гейты эталона (подтверждены в `GD-058` / `VS-6 F4`)

- [x] **Контракт сцены**: `31` клетка / `42` ребра / `8` зон (`marmoreal.topology.json`), `map-image` `891.333×577.333 UU`, рама `frame-002` `24 UU`, ближняя южная кромка `≤ 25 UU`, `0` пересечений кругов.
- [x] **Бюджет света**: `1` directional `[-55, 30, 0]` (`3.5 lux`) + `6` shadowless points (`moon-pool` + `4` фонаря + `portal-glow`), `EV100 = 2.05`, `heroLight` Channel 1 (`litPedestal: false`, P9c `5.5 / 2.75 lux`).
- [x] **Читаемость (`G5`)**: `ΔE76 = 23.65 ≥ 23.2` (`brown ↔ red`), `ΔL*` кольца выбора `36.2` (K1) / `43.1` (K2×1.6) `≥ 30`, `surround/map = 0.59`.
- [x] **Живое движение (`G7 / VS-6 F4`)**: размах мерцания всех фонарей `6.5–11.4%`, ветер крон `ampPx 0.4`, лепестки `NS_Env_CherryPetals` над тёмными кустами, полная заморозка в `-Bench` и `reducedMotion`.
- [x] **Производительность (`ACC-022 / EN-15`)**: `60.00 FPS` (`p95 16.67 ms`, `0` рывков), GPU avg `2.24 / 2.25 / 2.25 ms` (K1 / K2×1.6 / K2×2.5), VRAM max `3775 MiB`.
