# Аудит локации и производственный чертёж: Fayrlund Forest (Лес Фэйрлунд)

> **Статус документа:** производственный чертёж v1 (2026-12-04) по эталону **Marmoreal ENV-U16** (`bench-K1-1920x1080.jpg`) и **Soho Review-28**.  
> **Связанные манифесты:** [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`, 38 пропсов), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`).  
> **Источник официального скетча (только референс, в git не коммитится):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/4xVgm6gteBxekpcwcc3JY.webp` (`1337×866 px`).

---

## §1. Аудит локации, скетча и механики карты

### 1.1. Идентичность, лор и художественная планка
- **Карта:** **Fayrlund Forest / Лес Фэйрлунд** — древний дремучий лес на Ард Скеллиге из *«Ведьмака 3»* (знаменитый контракт *«В сердце леса»*), где община дровосеков сталкивается с проклятием **Древнего Лешего**.
- **Официальный сет Unmatched:** *The Witcher: Steel & Silver* (`2–4` игрока). **Герои:** **Ancient Leshen**, **Ciri**, **Geralt of Rivia**.
- **Целевой визуальный стандарт:** **фотореалистичная потёртая славянская тёмнофэнтезийная PBR-диорама** уровня **Marmoreal** — густая многоярусная стена северных елей, сосен и белых берёз, мокрые замшелые валуны и быстрая горная река, бревенчатая лесопилка с тёплыми кострами против пепельно-обугленной проклятой рощи Лешего с оленьим тотемом и древними менгирами.

### 1.2. Попиксельный визуальный разбор официального скетча (`1337×866 px`)
Прямой визуальный осмотр `fayrlund-forest.webp` показывает исключительно богатую пятичастную биомную композицию (сильно богаче шаблонной «лесной поляны»):
1. **Диагональная бурная горная река (`blue`, `#8AD7E5`) и каменистые берега (`gray`, `#60859A`, старт `2` на ЮЗ):** река рассекает всё поле по диагонали от СВ к ЮЗ, бурля белой пеной по порогам; по центру через неё перекинут **бревенчатый дощатый мостик**, а вдоль берегов горят **оранжевые костры / факелы дровосеков** рядом с поваленными брёвнами.
2. **Юго-восточная лесопилка и делянка дровосеков (`brown-medium`, `#B08F5A`, старт `3`):** в правом нижнем углу изображена **деревянная бревенчатая лесопилка с гонтовой крышей**, окружённая **штабелями спиленных сосновых брёвен**, бочками, ящиками и тёплым костром у штабеля; в левом нижнем углу (за логотипом `UNMATCHED | FAYRLUND FOREST`) видна крыша **второй деревянной хижины дровосека** с двором и бочками.
3. **Северо-восточная проклятая роща Древнего Лешего (`brown-dark`, `#97523E`):** резкий цветовой и биомный слом — пепельно-чёрные мёртвые стволы, скрюченные сучья без листвы и ржаво-багровая подстилка; сразу южнее в центре-востоке лежит одиночная **золотисто-оранжевая клетка гигантского древнего пня (`orange`, `#F4B147`)**, служащая главным перекрёстком всей карты (6 связей).
4. **Северо-западная изумрудная хвойно-папоротниковая чаща (`green-light` `#72D67C`, старт `4`, и `green-dark` `#217C4A`):** пышные светло- и тёмно-зелёные кроны, папоротники и упавшие стволы.
5. **Восточный светлый луг и каменное святилище (`brown-light`, `#F6F4B9`, старт `1`):** узкая золотисто-кремовая луговая полоса вдоль правого края с нарисованным **замшелым каменным каирном / менгирами** на границе у реки. Логотипы в ЮЗ и ЮВ углах подлежат инпейнтингу при сборке `T_FayrlundForest_Map_BC_4K`.

### 1.3. Топология и правила (`30` клеток / `8` зон)
- **Официальные параметры:** `30` клеток, `8` зон (`blue`, `brown-dark`, `brown-light`, `brown-medium`, `gray`, `green-dark`, `green-light`, `orange`), `4` стартовые позиции (`1` СВ луг, `2` ЮЗ берег, `3` Ю-центр лесопилка, `4` СЗ чаща).
- **Механика:** стандартный однослойный граф перемещения (без односторонних стрелок и секретных проходов). Скомпилированный `fayrlund-forest.topology.json` и профиль UE5 ещё отсутствуют — отражено в `map.json` и §8.

---

## §2. Пространственная и диорамная анатомия (эталон Marmoreal)

### 2.1. Базовая геометрия доски, рамки и подноса `T2`
| Слой | Размеры / Координаты (UE5 UU) | Технический контракт |
|---|---|---|
| **Играбельная плита (`map-image`)** | `1337×866 px` @ `2/3 UU/px` = **`891.333 × 577.333 UU`**, `Z = -0.5 UU` (`|X| ≤ 445.667`, `|Y| ≤ 288.667`) | `T_FayrlundForest_Map_BC_4K` (`4096×4096` sRGB, инпейнтинг ЮЗ/ЮВ логотипов) + `GameMask_4K` (+6 px гало) + `GameSDF_4K` + `SpaceID_4K`. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур `|X| ≤ 469.667`, `|Y| ≤ 312.667` | 20 модулей тёмного дерева (`M_MapFrameWood`) + стальные накладки `MI_MapFrame002_Iron` (`+2 UU`, `ΔL* = 19.8`). |
| **Общий поднос `T2`** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU`, верх `Z = -3 UU` | Фартуки: **Север (`-Y`) = `202.33 UU`**, **Юг (`+Y`) = `112.33 UU`**, **Запад (`-X`) / Восток (`+X`) = `310.33 UU`**. |

### 2.2. Зонирование 4 фартуков (прямое продолжение 5 биомов скетча)
- **Северный фартук (`-Y`, `202.33 UU` — дихотомия «Живой лес vs Роща Лешего»):**
  - *СЗ (`X < 0`):* сплошная многоярусная стена северных елей (`ancient-northern-spruce`, `204 UU`), сосен (`scots-pine-canopy`), белых берёз (`silver-birch-cluster`), замшелых дубов (`mossy-oak-midstory`), подроста, кустарников и папоротников — ноль голой земли!
  - *СВ (`X > 0`):* проклятая пепельная роща Древнего Лешего — обугленные мёртвые стволы (`blighted-leshen-deadwood`), культовый **тотем Лешего из черепа и рогов оленя** (`leshen-antler-totem`), коряга с тремя чёрными воронами (`leshen-crow-perch-snag`), замшелый менгир (`slavic-standing-stone`) и россыпь костей и хвороста (`blighted-bone-branch-pile`).
- **Западный фартук (`-X`, `310.33 UU` — речной выход, костёр и хижина дровосека):** продолжение диагональной горной реки (`mountain-river-channel`) с замшелыми валунами и камнями брода, тёплый костёр дровосеков на берегу (`riverbank-campfire`) со скамьёй и поленницей, поваленный ствол с грибами (`fallen-mossy-trunk`) и компактная **ЮЗ хижина дровосека** (`woodcutter-shack-sw`) с бочками и изгородью.
- **Восточный фартук (`+X`, `310.33 UU` — святилище луга и лесопилка Фэйрлунда):**
  - *СВ-В:* вход горной реки через валуны, золотистый луг (`golden-meadow-grass-tufts`), древний **славянский менгир** (`slavic-standing-stone`) и каменная пирамидка-оберег с подношениями (`stone-offering-cairn`), обрамлённые берёзами и гигантским замшелым пнём (`giant-ancient-stump`).
  - *ЮВ:* полноценный лагерь лесопилки — **бревенчатая лесопилка** (`lumber-sawmill-cabin`) с вращающимся **водяным колесом** (`sawmill-waterwheel`), дощатый мостик (`river-plank-footbridge`), штабели спиленных брёвен (`felled-timber-log-stack`), козлы с досками (`sawn-plank-sawhorse`), колода с топором, телега дровосеков (`lumber-hauling-cart`), бочки и столб с тёплым фонарём (`lumber-camp-lantern`).
- **Южный фартук (`+Y`, `112.33 UU` — ближняя полоса, СТРОГИЙ ЛИМИТ `≤ 25 UU`):** замшелый корневой обрыв лесного оврага (`south-ravine-root-skirt`, уход от `Z = -3` до `-240 UU` в сумеречный туман; верхний край строго `≤ 22 UU`), украшенный исключительно низкими корнями (`≤ 16 UU`), папоротниками (`≤ 14 UU`), мухоморами (`≤ 11 UU`), пучками золотой травы (`≤ 14 UU`), хворостом и опадом листвы (`≤ 9 UU`).

### 2.3. Режим задника (`paste` default / `lit3d` fallback) и инварианты `layout_check.py`
- **По умолчанию (`EN-18`): `paste`** (8K плита лесного массива и речной долины + `AnimMask` + 38 внешних 3D-пропсов). **Откат `lit3d`:** рекомендован при параллаксе высоких крон `T5 > 6 px` или для живого Lumen-отблеска костров и водяного русла (по образцу `sherwood-forest`).
- **Ограничения `layout_check.py`:** все 3D-пропсы и 4 Niagara-эмиттера строго за `|X| ≤ 471.67, |Y| ≤ 314.67`; зазор OBB до всех 30 кругов клеток **`≥ 4 px`**; ближняя полоса Юга **`≤ 25 UU`**; ели и сосны на З/СЗ ближе `100 UU` к рамке переводятся на `castShadow: false` (защита СЗ-клеток от теней ключа `[-55, 30, 0]`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1. Палитра и переходы материалов
1. **Живая хвоя ↔ Пепельная роща Лешего (`Bark014` / `pine_bark` / `Moss002` → `Bark013` / `moss_wood` / `forest_leaves_02` + `burned_ground_01`):** плавный, но драматичный переход от сочного тёмного изумруда СЗ-чащи к пепельно-ржавому тлену СВ-рощи Лешего.
2. **Лесной перегной ↔ Мокрая галька и пена реки (`Ground076` / `leaves_forest_ground` → `Gravel021` + `water_ripple` + `WaterMaterials`):** резкий контраст матовой земли (`roughness 0.72–0.90`) и блестящих мокрых камней порогов (`roughness 0.18–0.28`) с белой полосой пены.
3. **Кора брёвен ↔ Свежий спил лесопилки (`Bark012` / `pine_bark` ↔ `Planks023A` / `weathered_brown_planks` / `Wood051`):** живой быт лесорубов на фоне дикой чащи.

### 3.2. Переиспользуемые CC0-материалы проекта + новые 2K PBR-наборы
- **Из `docs/art-pipeline/material-library/sources.json` (11 CC0 + 2 процедурных, без дублей в `newPbrTextures`):** `Bark012`, `Moss002`, `Ground076`, `Grass005`, `Gravel021`, `Rock058`, `LeafSet024`, `Planks023A`, `Wood051`, `Metal009`, `Metal038` + процедурные `water_ripple` и `feathers`.
- **Новые живые CC0-текстуры (16 наборов 2K в `sourcing.json`):** `Bark007`, `Bark013`, `Bark014`, `ScatteredLeaves008`, `Metal022`, `Rope001`, `pine_bark`, `knotted_pine_bark`, `jolcham_oak_bark_01`, `moss_wood`, `rock_pitted_mossy`, `forest_leaves_02`, `leaves_forest_ground`, `leafy_grass`, `weathered_brown_planks`, `burned_ground_01`.

### 3.3. Микро-сторителлинг уровня Marmoreal
- На СВ: олений череп-тотем, перевязанный верёвкой и чёрными перьями, вороны на расщеплённой коряге, кости в ржавой листве.
- На В/ЮВ: каменный каирн с оплывшими восковыми огарками (подношение старейшин Фэйрлунда), свежая щепа вокруг колоды с топором, распиленные доски на козлах и крутящееся водяное колесо.

---

## §4. Архитектура освещения и математический аудит зон (`ΔE76 ≥ 23.2`)

### 4.1. Рендер-эталон, ключ и небо
- **База:** DX12 / SM6 + Lumen + TSR 100%, фиксированная экспозиция **`EV100 = 2.05`** (`histogram-fixed`, `minBrightness = maxBrightness = 4.14106`, `bias = 0.0`).
- **Directional Key Light (1 шт., тени ON):** зафиксированный угол **`[-55, 30, 0]`**, `intensity: 3.6 lux`, `colorLinear: [0.60, 0.75, 0.94]`, `CSM distanceUU: 3600`, `cascades: 2`, `contactShadowLength: 0.1`.
- **SkyLight:** `/Game/S08/Render/TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity: 2.75`, `colorLinear: [0.54, 0.72, 0.96]`.

### 4.2. Таблица точечных источников света (`6/6` макс., все тени OFF)
| # | ID источника | Слой / Роль | Позиция `[X, Y, Z]` (UU) | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp / hz`) | Назначение |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `forest-canopy-pool` | Profile (`cool`) | `at: [0.0, 0.0, 750]` | `[0.78, 0.88, 0.96]` | `215` | `1220` | нет | Умеренный прохладный пул над полем (`surround/map ≈ 0.62`); зажат на `215 cd` ради защиты зоны `brown-light` (`L*=95.1`) от клиппинга `D3` |
| 2 | `riverbank-campfire-sw` | Layout (W-SW) | `[-545.0, 150.0, 62.0]` | `#FF9038` | `64` | `370` | `0.34 / 1.37 Hz` | Костёр дровосеков у западного берега и хижины; греет поваленный ствол и скамью |
| 3 | `sawmill-lantern-se` | Layout (E-SE) | `[555.0, 185.0, 94.0]` | `#FFA448` | `54` | `350` | `0.10 / 4.15 Hz` | Тёплый фонарь лесопилки на столбе — подсвечивает бревенчатый фасад, телегу и штабели брёвен |
| 4 | `lumber-torch-nw` | Layout (N-NW) | `[-340.0, -395.0, 88.0]` | `#FF9B42` | `46` | `330` | `0.16 / 2.63 Hz` | Тёплый дозорный огонь на СЗ тропе — контрастирует с густой зеленью елей и берёз |
| 5 | `leshen-totem-mist-ne` | Layout (NE) | `[465.0, -385.0, 118.0]` | `#66B8CE` | `52` | `420` | `0.06 / 0.58 Hz` | Жуткий бирюзово-туманный контровик в роще Лешего (выделяет олений череп-тотем, воронов и менгир) |
| 6 | `river-rapids-moon-e` | Layout (E) | `[575.0, -75.0, 112.0]` | `#82BCE0` | `46` | `380` | `0.04 / 0.91 Hz` | Холодный лунный рефлекс на пенных порогах восточной реки и водяном колесе |

### 4.3. Hero Light Rig (Lighting Channel 1, `litPedestal: false`)
- **H-key:** `lux: 6.2`, `#FFF1E2`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.42`, `contactShadowLength: 0.1`.
- **H-rim:** `lux: 3.1`, `#A8D4FF` (холодный небесно-бирюзовый контур — критичен для отделения тёмного силуэта Древнего Лешего от хвойного леса, `D4edge ≥ 1.15`), `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.80`.
- **Состояния:** `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`, `litPedestal: false`.

### 4.4. Туман, `mapGrade` и реальный расчёт `ΔE76` + `D3` по `fayrlund-forest.webp`
- **ExponentialHeightFog (volumetric OFF):** `colorLinear: [0.14, 0.24, 0.30]`, `density: 0.28`, `heightFalloff: 0.23`, `heightZ: -280`, `startDistanceUU: 2860`, `endDistanceUU: 6200`, `maxOpacity: 0.78`.
- **Измеренные sRGB-эталоны 8 зон и матрица рисков:**

| Пара зон / элемент (измерено на `fayrlund-forest.webp`) | Смежность / мультизоны | Базовый `ΔE76` | Уровень риска | Проектная мера защиты (`mapGrade` & свет) |
|---|---|---:|---|---|
| **`brown-light` (`#F6F4B9`, `L*=95.1`, RGB `246,244,185`!)** | Восточный луг (6 клеток, старт `1`) | — | **КРИТИЧЕСКИЙ РИСК ПЕРЕСВЕТА `D3`!** | `nightEV: -0.34`, `lift: 1.28`, `forest-canopy-pool: 215 cd` (ниже Marmoreal `260 cd`) опускают `brown-light` ниже порога `245 sRGB` (`D3 ≤ 0.5%`), не проваливая тени |
| **`blue` (`#8AD7E5`) ↔ `gray` (`#60859A`)** | **ДА** (4 мультизоны на ЮЗ-реке) | **30.86** | Средний | `maskSaturation: 1.22` держит бирюзу воды отдельно от сланцево-серого берега `gray` |
| **`orange` (`#F4B147`) ↔ `brown-medium` (`#B08F5A`)** | **ДА** (пень ↔ лесопилка) | **33.89** | Умеренный | Умеренный `lift: 1.28` не сливает золотой пень с охристой древесиной лесопилки |
| `brown-light` (`#F6F4B9`) ↔ `brown-medium` (`#B08F5A`) | ДА (3 мультизоны на ЮВ) | 36.75 | Низкий | Безопасно при `nightSaturation: 0.82` |
| `green-light` (`#72D67C`) ↔ `green-dark` (`#217C4A`) | ДА (2 мультизоны на СЗ) | 36.83 | Низкий | Прохладный ключ сохраняет дистанцию по светлоте (`L* 77.9 vs 46.0`) |
| `brown-dark` (`#97523E`) ↔ `brown-medium` (`#B08F5A`) | нет (разделены `orange`) | 29.43 | Низкий | Не смежны |
| **Кольца хода `#FFC857` на `brown-light` и `orange`** | Восточный луг и центр-В | — | Контраст `ΔL* ≥ 30` | Обязательная тёмная обводка `#14110C` `strokeUU: 1.5` на кольцах досягаемости и пути |

---

## §5. Живое движение, VFX и эмбиент-аудио

### 5.1. Внешние Niagara-системы (вне рамки, CPU, заморозка в `-Bench`)
| ID эмиттера | Система Niagara | Позиция `[X, Y, Z]` (UU) | Параметры | `reducedMotion` |
|---|---|---|---|---|
| `ff-spores-ne/nw` | `/Game/EnvKit/FX/NS_Env_FayrlundSpores` *(база `FreeParticle_SoftTofu`)* | `[465, -365, 110]`, `[-515, -245, 130]` | Редкие лесные споры и хвоинки в тумане над тёмными кронами, `≤ 34` частиц | `off` |
| `ff-campfire-sw` | `/Game/EnvKit/FX/NS_Env_FayrlundCampfire` *(база `Stylish_Fire_VFX`)* | `[-545, 150, 14]` | Очаг, языки пламени и мягкий серо-сизый дымок, без встроенного света | `freeze` / `off` |
| `ff-river-spray-e/w` | `/Game/EnvKit/FX/NS_Env_FayrlundRiverSpray` | `[555, -80, 12]`, `[-560, 210, 12]` | Белая водяная пыль на речных порогах и под водяным колесом, `≤ 28` частиц | `off` |
| `ff-grove-mist-ne/s` | `/Game/EnvKit/FX/NS_Env_FayrlundGroveMist` | `[480, -390, 22]`, `[0, 390, -35]` | Низкий ползучий болотный туман в роще Лешего и южном овраге, `opacity 0.22` | `off` |

### 5.2. `AnimMask`, шейдерный ветер и анимация акторов
- **`AnimMask` RGBA:** `R` — мерцание костров и фонаря лесопилки (`10–34%`); `G` — ветер елей, берёз и папоротников (`ampPx 0.40 @ 0.23 Hz`); `B` — ползучий туман СВ-рощи и южного обрыва (`opacity 0.25`); `A` — зоны спавна спор и брызг.
- **Акторы и вода:** медленное вращение `sawmill-waterwheel` (`4.5°/с`, заморожено в `-Bench`), покачивание `lumber-camp-lantern` (`1.3° @ 0.39 Hz`) и папоротников, анимированный поток реки `WaterMaterials` + `T_Ground_WaterRipple_N`.

### 5.3. Эмбиент-аудио и музыка (`02-audio-design.md` §4.8)
- **Шина `Ambience`:** 60%, `-4 dB` в бою, `-10 dB` на паузе, выкл. в `-Bench` и `reducedMotion`.
- **Стерео-постель (`AMB-FRL-BED`, 90 с петля, `-38 LUFS`):** ровный шум быстрой горной реки по камням + глубокий шорох ветра в кронах елей и берёз.
- **Точечные one-shots (ровно 3 слота, `-30 ± 3 LUFS`):**
  1. `AMB-FRL-LESHEN-CROWS` (панорама `+0.55`, СВ-роща, `22–52 с`): далёкое глухое карканье воронов и жуткий скрип мёртвых ветвей.
  2. `AMB-FRL-CAMP-MILL` (панорама `-0.58 / +0.62`, `18–42 с`): треск поленьев костра на берегу и тихий скрип мокрого деревянного водяного колеса.
  3. `AMB-FRL-OWL` (панорама `-0.35`, СЗ-чаща, `65–145 с`): далёкий голос лесной совы или лёгкий шелест папоротника.
- **Запреты:** никаких рёвов монстров, волчьего рычания и ударов топора (конфликт с боевыми событиями).
- **Музыка:** тоника **A** (ля-минор/дорийский, тагельхарпа/скрипка, деревянная флейта и рамочный барабан); вырез `> 6 kHz` для ветра и открытые `220–700 Hz` для шума реки. Шаги поля: `earth/moss`.

---

## §6. Полный набор пропсов (`props.json` — 38 пропсов)

| # | `key` | Название (RU) | Роль | Приоритет | `sizeM [w,d,h]` | `gameH` (UU) | Размещение | `trisMax` | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---:|---|---:|---|
| 1 | `ancient-northern-spruce` | Древняя северная ель | `animated` | P0 | `[4.0, 4.0, 6.8]` | 204 | `perimeter_n_we` | 58000 | `free_direct` |
| 2 | `scots-pine-canopy` | Старая лесная сосна | `animated` | P0 | `[3.8, 3.8, 6.5]` | 195 | `perimeter_n_w` | 52000 | `free_direct` |
| 3 | `silver-birch-cluster` | Роща белых берёз | `animated` | P0 | `[3.2, 3.2, 5.8]` | 174 | `perimeter_n_e` | 38000 | `free_direct` |
| 4 | `blighted-leshen-deadwood` | Мёртвое узловатое дерево Лешего | `backdrop` | P0 | `[3.4, 3.0, 5.6]` | 168 | `perimeter_ne` | 18000 | `free_kitbash` |
| 5 | `leshen-antler-totem` | Тотем Древнего Лешего с черепом оленя | `hero` | P0 | `[1.3, 1.1, 2.7]` | 81 | `perimeter_ne` | 9500 | `custom_tripo` |
| 6 | `slavic-standing-stone` | Замшелый менгир / святилище | `hero` | P0 | `[1.4, 1.1, 2.8]` | 84 | `perimeter_e_ne` | 12000 | `free_direct` |
| 7 | `lumber-sawmill-cabin` | Бревенчатая лесопилка Фэйрлунда | `backdrop` | P0 | `[5.4, 4.2, 4.4]` | 132 | `perimeter_e_se` | 18000 | `free_direct` |
| 8 | `sawmill-waterwheel` | Деревянное водяное колесо лесопилки | `animated` | P0 | `[1.1, 2.8, 2.8]` | 84 | `perimeter_e` | 5500 | `free_direct` |
| 9 | `woodcutter-shack-sw` | Хижина дровосека (ЮЗ) | `backdrop` | P0 | `[3.8, 3.2, 3.4]` | 102 | `perimeter_w` | 12000 | `free_direct` |
| 10 | `felled-timber-log-stack` | Штабель спиленных сосновых брёвен | `hero` | P0 | `[2.8, 1.8, 1.3]` | 39 | `plate-baked + perimeter_we` | 5500 | `free_kitbash` |
| 11 | `river-plank-footbridge` | Дощатый бревенчатый мост через реку | `hero` | P0 | `[2.2, 4.5, 1.4]` | 42 | `plate-baked + perimeter_e` | 7500 | `free_direct` |
| 12 | `mountain-river-channel` | Русло бурной горной реки | `animated` | P0 | `[4.5, 8.0, 0.4]` | 12 | `perimeter_we` | 8000 | `blender_procedural` |
| 13 | `riverbank-campfire` | Костёр дровосеков у реки | `animated` | P0 | `[1.3, 1.3, 0.45]` | 13.5 | `perimeter_w_e` | 3500 | `reuse_existing` |
| 14 | `south-ravine-root-skirt` | Южный корневой обрыв оврага (≤ 25 UU) | `backdrop` | P0 | `[14.0, 3.6, 0.72]` | 21.6 | `perimeter_s_near` | 18000 | `reuse_existing` |
| 15 | `mossy-river-boulder` | Замшелый речной валун | `dressing` | P0 | `[1.8, 1.6, 1.1]` | 33 | `perimeter_all_s_low` | 3800 | `reuse_existing` |
| 16 | `giant-ancient-stump` | Гигантский древний пень во мху | `hero` | P0 | `[2.2, 2.2, 1.3]` | 39 | `perimeter_n_e` | 6500 | `free_direct` |
| 17 | `woodland-fern-cluster` | Заросли лесного папоротника | `animated` | P0 | `[1.3, 1.3, 0.48]` | 14.4 | `perimeter_all_s_low` | 2400 | `reuse_existing` |
| 18 | `lumber-camp-lantern` | Фонарь на столбе лесопилки | `animated` | P0 | `[0.55, 0.75, 2.4]` | 72 | `perimeter_e_se` | 4200 | `free_kitbash` |
| 19 | `woodland-shrub-understory` | Лесной подлесок и кустарник | `animated` | P0 | `[1.8, 1.8, 1.1]` | 33 | `perimeter_n_we` | 6000 | `reuse_existing` |
| 20 | `exposed-spruce-roots` | Вывороченные корни елей | `dressing` | P0 | `[2.6, 1.8, 0.52]` | 15.6 | `perimeter_all_s_low` | 3800 | `reuse_existing` |
| 21 | `fallen-mossy-trunk` | Поваленный замшелый ствол с грибами | `hero` | P1 | `[1.1, 3.8, 0.95]` | 28.5 | `perimeter_n_w` | 6500 | `free_direct` |
| 22 | `leshen-crow-perch-snag` | Коряга-насест воронов Лешего | `hero` | P1 | `[1.6, 1.4, 3.8]` | 114 | `perimeter_ne` | 7500 | `custom_tripo` |
| 23 | `mossy-oak-midstory` | Замшелый дуб второго яруса | `animated` | P1 | `[3.5, 3.5, 5.2]` | 156 | `perimeter_n_w` | 48000 | `free_direct` |
| 24 | `conifer-sapling-thicket` | Подрост ели и сосны | `animated` | P1 | `[2.0, 2.0, 2.9]` | 87 | `perimeter_n_we` | 22000 | `free_direct` |
| 25 | `chopping-block-axe` | Колода дровосека с топором | `dressing` | P1 | `[0.75, 0.75, 0.85]` | 25.5 | `perimeter_we` | 3200 | `free_kitbash` |
| 26 | `lumber-hauling-cart` | Повозка для вывоза брёвен | `hero` | P1 | `[1.8, 3.0, 1.4]` | 42 | `perimeter_e` | 6500 | `free_kitbash` |
| 27 | `lumberyard-barrels-crates` | Бочки и ящики дровосеков | `dressing` | P1 | `[1.2, 1.0, 0.85]` | 25.5 | `perimeter_we` | 3800 | `reuse_existing` |
| 28 | `split-rail-timber-fence` | Сельская жердевая изгородь | `dressing` | P1 | `[3.2, 0.35, 1.1]` | 33 | `perimeter_we` | 3500 | `free_direct` |
| 29 | `fly-agaric-mushrooms` | Лесные мухоморы и поганки | `dressing` | P1 | `[0.55, 0.55, 0.35]` | 10.5 | `perimeter_all_s_low` | 2400 | `free_direct` |
| 30 | `sawn-plank-sawhorse` | Козлы с распиленными досками | `dressing` | P1 | `[2.2, 1.1, 0.95]` | 28.5 | `perimeter_e` | 3200 | `blender_procedural` |
| 31 | `stone-offering-cairn` | Каменная пирамидка-каирн у святилища | `dressing` | P1 | `[0.9, 0.9, 0.85]` | 25.5 | `perimeter_e` | 2600 | `free_kitbash` |
| 32 | `river-stepping-stones` | Мокрые камни брода в реке | `dressing` | P1 | `[1.4, 1.2, 0.45]` | 13.5 | `perimeter_we` | 2200 | `reuse_existing` |
| 33 | `blighted-bone-branch-pile` | Куча хвороста и лесных костей | `dressing` | P1 | `[1.8, 1.5, 0.4]` | 12 | `perimeter_ne_s_low` | 3000 | `free_kitbash` |
| 34 | `golden-meadow-grass-tufts` | Пучки золотистой луговой травы | `dressing` | P1 | `[1.5, 1.5, 0.45]` | 13.5 | `perimeter_e_s_low` | 2200 | `reuse_existing` |
| 35 | `woodland-leaf-litter-drift` | Опад хвои и осенней листвы | `dressing` | P2 | `[2.2, 2.2, 0.28]` | 8.4 | `perimeter_all_s_low` | 1800 | `free_kitbash` |
| 36 | `split-firewood-billets` | Поленница колотых дров | `dressing` | P2 | `[1.5, 0.75, 0.6]` | 18 | `perimeter_we_s_low` | 3500 | `free_direct` |
| 37 | `woodcutter-camp-bench` | Скамья дровосеков из бревна | `dressing` | P2 | `[1.8, 0.45, 0.48]` | 14.4 | `perimeter_w` | 2200 | `free_direct` |
| 38 | `hanging-ivy-woodland-vines` | Дикий плющ на стволах и камнях | `dressing` | P2 | `[2.0, 0.4, 2.8]` | 84 | `perimeter_n_e` | 4000 | `reuse_existing` |

---

## §7. Реалистичный сорсинг бесплатных 3D-ассетов (`sourcing.json`)

- **Переиспользование проекта (`mapkit_polyhaven.json` + P8 + AI-allowed Fab):** `fern_02`, `shrub_02`, `tree_small_02`, `dead_tree_trunk`, `dead_tree_trunk_02`, `tree_stump_01`, `pine_roots`, `root_cluster_02`, `rock_moss_set_01/02`, `rock_face_01/02`, `boulder_01`, `rock_07/09`, `stone_fire_pit`, `wooden_crate_02`, `wooden_barrels_01`, `wooden_lantern_01`, `grass_medium_02`, `moss_01`, плюс `Stylish_Fire_VFX`, `FreeParticle_SoftTofu` (CC BY 4.0), `WaterMaterials` (CC BY 4.0) и `Vine_Plants`.
- **Новые Poly Haven CC0 модели (27 шт., `https://polyhaven.com/a/<slug>`):** `fir_tree_01`, `pine_tree_01`, `fir_sapling_medium`, `fir_sapling`, `pine_sapling_medium`, `island_tree_01`, `shrub_01`, `shrub_03`, `nettle_plant`, `tree_stump_02`, `root_cluster_01`, `single_root`, `dry_branches_medium_01`, `bark_debris_01`, `wooden_axe`, `hatchet`, `wooden_bucket_01`, `Lantern_01`, `wooden_table_02`, `stone_01`, `wooden_candlestick`, `sand_rocks_small_01`, `grass_medium_01`, `celandine_01`, `dandelion_01`, `painted_wooden_bench`, `wooden_stool_01`.
- **Выборочные Sketchfab CC0 / CC BY 4.0 (27 живых UID проверены 2026-12-04: `isDownloadable=true`, `0` `noai`/`stylized`/`cartoon`/`toy`/`ai-generated`/`createdwithai`):**
  - *Лес, ели, берёзы, дубы:* `7a5db417827244d98827459bce0cc944` (*Spruce tree*, intice184), `1f013f11a5e6499f8285e770adf0e1c5` (*Conifer Tree*, Sereib), `d45218a3fab349e5b1de040f29e7b6f9` (*Pine Tree*, evolveduk), `240ce9cf0ad3474f809a59f9446e63cd` (*Coniferous Forest Assets Pack*, dariiiii), `aa842dffd9654d33b8b91170ce83c172` (*Birch tree*, evolveduk), `fe67c886eebf4bcb988d7c45e69995ad` (*Realistic Trees Collection*, jungle_jim), `8672184bb1894a02ac7a7f63033a3968` (*Small, mossy oak tree*, ZiemniaQ).
  - *Тотем Лешего и менгиры:* `ebd6e5b589cf41929f4748cdd27c5129` (*Deer Skull - Photoscan*, Schnein), `46aa0dc438cc4a0bb6a655a008d92fcc` (*Deer Skull*, MrDumDum), `af07c27179b64fbba5f6658fbc95d0ab` (*Aber Rheadr*, megalitharchive), `db083b35e1a84c20baffb8381e94222c` (*Nether Largie*, megalitharchive).
  - *Лесопилка, речной мост, брёвна, грибы:* `60cc73cec4744fbda8395bbb9c5193ec` (*Rustic Wooden Log Cabin*, mana5677), `c90674a377864ac1b8fd141ad1917ee3` (*Wooden Cabin*, donnichols), `b855246572934af19aa062a329c1bcfa` (*Water Wheel With Cog*, lyamborrel), `9438e6da442d4f848368104b7c83666a` (*Log*, DJMiddi), `25ed218f52a14c56b32eb65bdd67ed73` (*Wood-Stack*, kevs_studio), `003b7bc7b771476dafcf24b8b2a2ddaa` (*Small wood stack*, matousekfoto), `d12a7d7a11fa45d096216f550490ffe2` (*Wooden bridge*, LeionaChung), `d35c4486f7e141c4a222c9bae8775a66` (*Wood Bridge wooden path*, ahmagh2e), `ba7a0d04459e4c8b81c02df1ac186170` (*Tree Stump*, AspectStudio), `42f6d000a66e4c5ba7fb684219c845b4` (*Scanned Variety of Stumps*, thats_cool_jack), `e7b8f74b0b604fd88d0e40403771a596` (*Mossy Tree trunk with mushroom*, indy.sarlet), `03c7117f045e473abfe5de90c5a8319d` (*Mossy wooden cart*, LordCinn), `40d064c5b6a44eb395f56c5594e45ef9` (*Wooden cart*, DZs), `c43e0eeee5de424dad16681ff7a4460e` (*Wooden Fence*, EthanfromEngland), `d6c3876f091b4de49a38553a177bab0f` (*Fly Agaric Mushroom*, timothyhsu), `9e49c850c57846eaad5f13517a2274e9` (*Bunch of mushrooms*, 3dhdscan).
- **Шортлист Custom / Tripo (2 уникальных объекта с 0-кредитным fallback):** `leshen-antler-totem`, `leshen-crow-perch-snag`.
- **Pre-import гейт:** повторно проверить `/v3/models/<uid>` перед загрузкой Sketchfab; внести CC-BY атрибуцию в `CREDITS-fab.md`. `Megaplant_Library`, `StyleHex_Studio` и Quixel строго запрещены.

---

## §8. Интеграция в UE5, черновик `S08ArtBoardProfiles.json` и чек-лист QA

### 8.1. Черновик `S08ArtBoardProfiles.json` (не применяется в этом проходе)
```json
{
  "lightProfiles_draft": {
    "fayrlund-forest-dusk": {
      "source": "Fayrlund Forest Slavic twilight woodland & sawmill (Marmoreal-grade PBR): cool forest dusk key [-55,30,0] 3.6 lux + sky 2.75 + restrained forest-canopy-pool 215 cd (protects L*=95.1 brown-light meadow from D3 clipping) + 5 outer shadowless practical lights (3 warm woodcutter fires/lantern + 1 eerie teal NE Leshen mist rim + 1 cold E river rapids moon rim) = 6/6 budget.",
      "units": { "point": "candelas", "directional": "lux" },
      "directional": {
        "name": "key",
        "posUU": [-350, -150, 600],
        "rotation": [-55, 30, 0],
        "intensity": 3.6,
        "colorLinear": [0.60, 0.75, 0.94],
        "castShadows": true,
        "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
      },
      "sky": { "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome", "lowerHemisphereIsBlack": false, "intensity": 2.75, "colorLinear": [0.54, 0.72, 0.96] },
      "fog": { "colorLinear": [0.14, 0.24, 0.30], "density": 0.28, "heightFalloff": 0.23, "heightZ": -280, "startDistanceUU": 2860, "endDistanceUU": 6200, "maxOpacity": 0.78 },
      "mapGrade": { "nightEV": -0.34, "nightSaturation": 0.82, "lift": 1.28, "nightTintLinear": [0.95, 0.99, 1.04], "maskSaturation": 1.22, "liftSaturation": 1.14, "maskInverseTintLinear": [0.99, 1.0, 0.97] },
      "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
      "heroLight": {
        "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
        "key": { "lux": 6.2, "colorSrgb": "#FFF1E2", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.42, "contactShadowLength": 0.1 },
        "rim": { "lux": 3.1, "colorSrgb": "#A8D4FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.80 },
        "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
      },
      "points": [{ "name": "forest-canopy-pool", "role": "cool", "at": [0.0, 0.0, 750], "intensity": 215, "radiusUU": 1220, "colorLinear": [0.78, 0.88, 0.96] }]
    }
  },
  "board_draft": {
    "id": "fayrlund-forest-authored",
    "label": "Fayrlund Forest (The Witcher: Steel & Silver) - 30 spaces / 8 zones",
    "fixture": "backend/prisma/fixtures/boards/fayrlund-forest.topology.json",
    "surface": "map-image",
    "light": "fayrlund-forest-dusk",
    "k1DistanceMul": 1.25,
    "zoneIconSrgb": {
      "green-light": "#72D67C", "green-dark": "#217C4A", "brown-dark": "#97523E", "brown-light": "#F6F4B9",
      "orange": "#F4B147", "brown-medium": "#B08F5A", "blue": "#8AD7E5", "gray": "#60859A"
    },
    "mapFrame": { "kit": "frame-002" },
    "moveSelection": { "plate": { "colorSrgb": "#FFC857" }, "path": { "colorSrgb": "#FFC857" }, "choice": { "colorSrgb": "#4CD2DC", "token": "board.choice" } },
    "readability": {
      "labelPlates": true, "leaderPip": true,
      "reach": { "colorSrgb": "#FFC857", "strokeSrgb": "#14110C", "segments": 48, "widthUU": 3.5, "strokeUU": 1.5 },
      "contactShadow": { "diameterUU": 52, "strength": 0.25, "softness": 0.55 },
      "frameWood": { "valueScaleSrgb": 0.7, "saturation": 0.75 }
    },
    "conceptPaste": { "default": "on", "mode": "paste", "variant": "concept", "offVariant": "lit3d" }
  }
}
```

### 8.2. Чек-лист приёмки (гейты T1–T5, D1–D6, G5, G8)
- [ ] Скомпилирована `fayrlund-forest.topology.json` (30 клеток, 8 зон, 4 старта).
- [ ] `T_FayrlundForest_Map_BC_4K` без логотипов ЮЗ/ЮВ; зона `brown-light` (`#F6F4B9`) проходит `D3 ≤ 0.5%` без выгорания.
- [ ] `layout_check.py`: 0 пропсов/VFX внутри `|X| ≤ 471.67, |Y| ≤ 314.67`, южная полоса `≤ 25 UU`, зазор до 30 клеток `≥ 4 px`, 0 теней ключа на СЗ-клетках.
- [ ] Свет и гейты (`-Bench` K1 / K2×1.6 / K2×2.5): `1 Directional + 6 Point MAX`, `EV100 = 2.05`, `T1/G5 ΔE76 ≥ 23.2`, `T2 ΔL* ≥ 30`, `D4edge ≥ 1.15`, `T4 ≥ 0.8`, `T5 ≤ 6 px`, GPU K1 `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), env tris `≤ 450k`.
