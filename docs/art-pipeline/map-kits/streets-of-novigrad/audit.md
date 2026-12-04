# Аудит локации и производственный чертёж: Streets of Novigrad (Улицы Новиграда)

> **Статус документа:** производственный чертёж v1 (2026-12-04) по эталону **Marmoreal ENV-U16** (`bench-K1-1920x1080.jpg`) и **Soho Review-28**.  
> **Связанные манифесты:** [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`, 42 пропса), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`).  
> **Источник официального скетча (только референс, в git не коммитится):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/OqAKWrYtZfMHeEVSjihgi.webp` (`1337×866 px`).

---

## §1. Аудит локации, скетча и механики карты

### 1.1. Идентичность, лор и художественная планка
- **Карта:** **Streets of Novigrad / Улицы Новиграда** — крупнейший портовый город Северных королевств в устье Понтара (ганзейско-средневековая архитектура в духе Гданьска: фахверк, терракотовые крыши, судоходные каналы, рынки, доски ведьмачьих заказов и мрачная тень охотников на колдуний).
- **Официальный сет Unmatched:** *The Witcher: Realms Fall* (`2–4` игрока). **Герои:** **Eredin**, **Philippa**, **Yennefer & Triss**.
- **Целевой визуальный стандарт:** **фотореалистичная потёртая средневековая городская PBR-диорама** на стыке **Marmoreal ENV-U16** и **Soho Review-28**: мокрая гранитная брусчатка с лужами, старый красный кирпич, треснувшая известковая штукатурка между тёмными дубовыми балками фахверка, обожжённая глиняная черепица, просмолённые причалы, кованые фонари и пылающий Вечный Огонь.

### 1.2. Попиксельный визуальный разбор официального скетча (`1337×866 px`)
Прямой визуальный осмотр `streets-of-novigrad.webp` фиксирует уникальную воздушную планировку новиградского квартала каналов:
1. **Центральный городской канал (`blue`, `#358081`):** пересекает верхнюю треть карты с Запада на Восток; вдоль деревянных набережных пришвартован **деревянный баркас с белым полотняным тентом** (на СЗ возле старта `1`), а по кромке горят тёплые уличные фонари.
2. **Северный арочный каменный мост и сводчатый портал (`gray`, `#B1C5BD`):** массивная светло-серая известняковая арка и мост в верхней-центральной части карты, окружённые крутыми черепичными скатами и зелёными дворовыми деревьями.
3. **Западная золотая рыночная улица (`yellow`, `#E4B433`, старт `1`) и СЗ/Ю ряды палаток:** плотные кластеры **полотняных рыночных палаток** (бежево-белые тенты), узкий **деревянный мостик** у левого края, красные черепичные крыши и мощёные дворы; южнее примыкает зелёный замшелый берег-дворик (`green-light`, `#9CB354`).
4. **Южно-центральный массив терракотовых крыш (`orange`, `#C6522E`, старт `3`):** плотные крутые скаты оранжево-красной черепицы, тесные проходные переулки и ещё один ряд белых торговых палаток внизу.
5. **Северо-восточная портовая терраса с башней и краном (`green-dark`, `#2B8C55`):** шестиугольное мощение, выход к восточной гавани, **деревянный портовый кран / леса** и **круглая городская башня с куполом** справа вверху.
6. **Восточные дощатые переходы (`brown`, `#9E553D`, старт `4`) и ЮВ сумеречные брусчатые переулки (`pink`, `#AA7381`, старт `2`):** нависающие фахверковые крыши, деревянные настилы и тенистые сиренево-серые дворы. Логотипы в ЮЗ и ЮВ углах подлежат инпейнтингу при сборке `T_StreetsOfNovigrad_Map_BC_4K`.

### 1.3. Топология и правила (`34` клетки / `8` зон)
- **Официальные параметры:** `34` клетки, `8` зон (`blue`, `brown`, `gray`, `green-dark`, `green-light`, `orange`, `pink`, `yellow`), `4` старта (`1` З рынок, `2` ЮВ переулок, `3` Ю-центр крыши, `4` В деревянная терраса).
- **Механика:** стандартная однослойная городская арена без односторонних стрелок и секретных проходов (подтверждено правилами *Realms Fall*), но с высокой плотностью мультизон (в т. ч. тройных зон `green-dark+brown+pink` на ЮВ). Скомпилированная топология и профиль UE5 ещё отсутствуют — отражено в `map.json` и §8.

---

## §2. Пространственная и диорамная анатомия (эталон Marmoreal)

### 2.1. Базовая геометрия доски, рамки и подноса `T2`
| Слой | Размеры / Координаты (UE5 UU) | Технический контракт |
|---|---|---|
| **Играбельная плита (`map-image`)** | `1337×866 px` @ `2/3 UU/px` = **`891.333 × 577.333 UU`**, `Z = -0.5 UU` (`|X| ≤ 445.667`, `|Y| ≤ 288.667`) | `T_StreetsOfNovigrad_Map_BC_4K` (`4096×4096` sRGB, инпейнтинг ЮЗ/ЮВ логотипов) + `GameMask_4K` (+6 px гало) + `GameSDF_4K` + `SpaceID_4K`. Внутренние крыши, переулки и лодки живут на чистой 4K-плите. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур `|X| ≤ 469.667`, `|Y| ≤ 312.667` | 20 модулей тёмного дерева (`M_MapFrameWood`) + стальные уголки `MI_MapFrame002_Iron` (`+2 UU`, `ΔL* = 19.8`). |
| **Общий поднос `T2`** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU`, верх `Z = -3 UU` | Фартуки: **Север (`-Y`) = `202.33 UU`**, **Юг (`+Y`) = `112.33 UU`**, **Запад (`-X`) / Восток (`+X`) = `310.33 UU`**. |

### 2.2. Зонирование 4 фартуков (аналог Soho Review-28 в средневековом масштабе)
- **Северный фартук (`-Y`, `202.33 UU` — линия крыш и мост канала):** по центру высится **каменный арочный мост и ворота канала** (`stone-canal-arch-bridge`) с пылающей перед ними **жаровней Вечного Огня** (`eternal-fire-altar-brazier`); слева и справа смыкаются плотные **фахверковые и купеческие дома Новиграда** (`novigrad-halftimbered-house`, `novigrad-merchant-rowhouse`, `216–228 UU`) с терракотовой черепицей, закопчёнными дымоходами (`terracotta-chimney-stack`), оконными ящиками, вывеской таверны (`tavern-hanging-sign`), багровыми штандартами Новиграда (`novigrad-guild-banner-flag`), плющом и кованой решёткой прохода.
- **Западный фартук (`-X`, `310.33 UU` — рыночная площадь и западный канал):** продолжение канала (`novigrad-canal-water` + `timber-canal-quay`) с качающимся **баркасом под тентом** (`canal-wooden-skiff`) и узким деревянным мостиком (`wooden-footbridge-west`); на мощёной площади — ряды **рыночных прилавков** (`medieval-market-stall`), **доска ведьмачьих объявлений** (`witcher-notice-board`), **каменный колодец** (`cobble-square-well`), купеческая телега (`merchant-wooden-cart`), столик таверны, корзины с яблоками/луком, амфоры, дворовые липы (`courtyard-linden-tree`) и уличный фонарь.
- **Восточный фартук (`+X`, `310.33 UU` — гавань Новиграда, кран и площадь виселицы):** на СВ возвышаются **городская башня с куполом** (`novigrad-domed-watchtower`, `240 UU`) и знаменитый **портовый кран-колесо** (`harbor-treadwheel-crane`) над восточным каналом, рядом — строительные леса (`wooden-scaffold-repairs`), каменная лестница переулка, ящики, бочки, сундук и тачка; на ЮВ-площади в мрачном полумраке стоит **новиградская виселица** (`novigrad-wooden-gallows`) — мощный нарративный контраст купеческому рынку.
- **Южный фартук (`+Y`, `112.33 UU` — ближняя полоса, СТРОГИЙ ЛИМИТ `≤ 25 UU`):** каменная стена городской набережной (`south-embankment-wall-skirt`, спуск от `Z = -3` до `-250 UU` в туман Понтара; верхний бордюр строго `≤ 21 UU`), оформленная исключительно низкими объектами: гранитный бордюр с лужами (`≤ 9 UU`), причальные тумбы (`≤ 18 UU`), бухты каната (`≤ 9 UU`), чугунные решётки канализации (`≤ 5 UU`), новиградская крыса (`≤ 6 UU`), низкие мешки с зерном (`≤ 18 UU`), одиночные ящики/сундуки (`≤ 20 UU`), лежащие бочки (`≤ 19 UU`) и корзины (`≤ 14 UU`).

### 2.3. Выбор режима (`paste` по умолчанию / `lit3d` откат) и инварианты `layout_check.py`
- **По умолчанию (`EN-18`): `paste`** (по прямому образцу **Soho Review-28**: 8K `T_Novigrad_ConceptPlateB 8064×4536` + `AnimMask` + 42 внешних 3D-пропса, без дублирования 3D поверх нарисованного двойника). **Откат `lit3d`:** при `T5 > 6 px` на высоких фахверковых щипцах или кране.
- **Инварианты:** ноль пропсов/VFX внутри `|X| ≤ 471.67, |Y| ≤ 314.67`, южная ближняя полоса `≤ 25 UU`, клиренс OBB от 34 клеток `≥ 4 px`, западные дома и липы в полосе 100 UU от рамки переводятся на `castShadow: false` (защита западного жёлтого рынка от теней ключа `[-55, 30, 0]`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1. Палитра и переходы материалов (ганзейский тёмнофэнтезийный реализм)
1. **Влажная гранитная брусчатка ↔ Лужи и стоки (`cobblestone_01` / `PavingStones138` + `PavingStones115B` + `Leaking012A`):** контраст сухой матовой середины (`roughness 0.72`) и мокрых сточных желобов с отражениями фонарей (`roughness 0.22–0.32`).
2. **Красный кирпич ↔ Треснувшая штукатурка ↔ Тёмный фахверк (`medieval_red_brick` / `Bricks014` → `rough_plaster_brick` / `rough_plaster_03` ↔ `Wood051`):** живая многослойность старинного города без «чистых картонных стен».
3. **Обожжённая терракотовая черепица ↔ Мокрый сланец купола (`clay_roof_tiles` / `clay_roof_tiles_02` ↔ `roof_slates_02`):** сочный ритм тёплых рыжих крыш против холодного тёмного сланца портовой башни.
4. **Просмолённые причалы ↔ Зелёные водоросли ватерлинии (`Planks039` / `Planks023A` → `Leaking012A` / `Moss002` → `WaterMaterials`):** достоверная влажная граница у воды.

### 3.2. Переиспользуемые CC0-материалы проекта + новые 2K PBR-наборы
- **Из `docs/art-pipeline/material-library/sources.json` (15 CC0 + 1 процедурный, без дублей в `newPbrTextures`):** `PavingStones138`, `Planks023A`, `Wood051`, `Bark012`, `Moss002`, `Ground076`, `Gravel021`, `Rock058`, `LeafSet024`, `Fabric030`, `Fabric061`, `Leather030`, `Metal038`, `Metal042A`, `Metal048A` + процедурный `water_ripple`.
- **Новые живые CC0-текстуры (17 наборов 2K в `sourcing.json`):** `Bricks014`, `PavingStones115B`, `Planks039`, `Metal022`, `Rope001`, `Leaking012A`, `medieval_red_brick`, `clay_roof_tiles`, `clay_roof_tiles_02`, `roof_slates_02`, `rough_plaster_03`, `rough_plaster_brick`, `cobblestone_01`, `castle_wall_varriation`, `mossy_stone_wall`, `rough_linen`, `burned_ground_01`.

### 3.3. Микро-сторителлинг уровня Marmoreal
- Пергаментные заказы на ведьмачьей доске объявлений с красными сургучными печатями; яблоки и лук в плетёных корзинах; кружки эля и кувшины на столике таверны под качающейся вывеской; уличная крыса возле чугунной решётки стока; верёвка на виселице и пылающая чаша Вечного Огня.

---

## §4. Архитектура освещения и математический аудит зон (`ΔE76 ≥ 23.2`)

### 4.1. Рендер-эталон, ключ и небо
- **База:** DX12 / SM6 + Lumen + TSR 100%, фиксированная экспозиция **`EV100 = 2.05`** (`histogram-fixed`, `minBrightness = maxBrightness = 4.14106`, `bias = 0.0`).
- **Directional Key Light (1 шт., тени ON):** зафиксированный угол **`[-55, 30, 0]`**, `intensity: 3.4 lux`, `colorLinear: [0.58, 0.71, 0.96]`, `CSM distanceUU: 3600`, `cascades: 2`, `contactShadowLength: 0.1`.
- **SkyLight:** `/Game/S08/Render/TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity: 2.65`, `colorLinear: [0.55, 0.68, 0.96]`.

### 4.2. Таблица точечных источников света (`6/6` макс., все тени OFF)
| # | ID источника | Слой / Роль | Позиция `[X, Y, Z]` (UU) | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp / hz`) | Назначение |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `pontar-moon-pool` | Profile (`cool`) | `at: [0.0, 0.0, 740]` | `[0.76, 0.86, 1.0]` | `210` | `1220` | нет | Широкий холодный лунный пул (`surround/map ≈ 0.63`), отделяет тёплые зоны города от вечернего неба |
| 2 | `eternal-fire-bridge-n` | Layout (N) | `[-25.0, -372.0, 88.0]` | `#FF943C` | `66` | `370` | `0.28 / 1.43 Hz` | Пылающая жаровня Вечного Огня у северного каменного моста; греет арку и фасады домов |
| 3 | `market-lantern-nw` | Layout (W-NW) | `[-540.0, -185.0, 102.0]` | `#FFA84E` | `54` | `350` | `0.10 / 4.25 Hz` | Кованый фонарь западной рыночной площади — подсвечивает палатки, доску объявлений, колодец и баркас |
| 4 | `tavern-sconce-sw` | Layout (W-SW) | `[-525.0, 170.0, 92.0]` | `#FF9E44` | `46` | `320` | `0.11 / 3.82 Hz` | Фонарь и вывеска западной таверны; тёплый уютный угол без заливки поля |
| 5 | `harbor-crane-lamp-ne` | Layout (NE) | `[540.0, -235.0, 115.0]` | `#FFA24A` | `52` | `340` | `0.09 / 4.85 Hz` | Фонарь у портового крана и купольной башни; радиус `340 UU` строго не достаёт до критической зоны `orange↔brown` |
| 6 | `harbor-canal-cool-e` | Layout (E-SE) | `[565.0, 145.0, 110.0]` | `#86B8DC` | `44` | `390` | `0.03 / 0.78 Hz` | Холодный портово-канальный акцент у восточной виселицы (аналог `quay-cold-lamp` Soho): **специально сохраняет холодную границу у ЮВ-зоны `brown↔pink`!** |

### 4.3. Hero Light Rig (Lighting Channel 1, `litPedestal: false`)
- **H-key:** `lux: 6.5`, `#FFF0E0`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.36` (сдержанный блик под мокрый вечер), `contactShadowLength: 0.1`.
- **H-rim:** `lux: 3.2`, `#B2D0FF` (холодный контровик для чёрной брони Эредина и мантий чародеек, `D4edge ≥ 1.15`), `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.68`.
- **Состояния:** `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`, `litPedestal: false`.

### 4.4. Туман, `mapGrade` и реальный расчёт `ΔE76` по `streets-of-novigrad.webp`
- **ExponentialHeightFog (volumetric OFF):** `colorLinear: [0.15, 0.21, 0.31]`, `density: 0.25`, `heightFalloff: 0.24`, `heightZ: -270`, `startDistanceUU: 2860`, `endDistanceUU: 6400`, `maxOpacity: 0.65`.
- **Измеренные sRGB-эталоны 8 зон и матрица рисков CIE76 (`ΔE76 ≥ 23.2`):**

| Пара зон (измерено на `streets-of-novigrad.webp`) | Смежность / мультизоны | Базовый `ΔE76` | Уровень риска | Проектная мера защиты (`mapGrade` & свет) |
|---|---|---:|---|---|
| **`orange` (`#C6522E`) ↔ `brown` (`#9E553D`)** | **ДА** (смежность в центре-ЮВ) | **23.59** | **КРИТИЧЕСКИЙ (запас всего `+0.39`!)** | `maskSaturation: 1.42` + `liftSaturation: 1.24` усиливают рыжую хроматику `orange` против тёмно-бурого `brown` (прогноз `ΔE76 ≥ 26.8`); **нулевой тёплый свет со стороны ЮВ** (на В-ЮВ стоит холодный `harbor-canal-cool-e`) |
| **`brown` (`#9E553D`) ↔ `pink` (`#AA7381`)** | **ДА** (5 мультизон на ЮВ!) | **28.26** | **ВЫСОКИЙ** | `maskInverseTintLinear: [1.01, 1.0, 0.95]` + отсутствие тёплой засветки на ЮВ сохраняют сиреневый оттенок `pink` отдельно от бурого `brown` |
| `gray` (`#B1C5BD`) ↔ `blue` (`#358081`) | ДА (мост ↔ канал) | 33.26 | Умеренный | Умеренный `lift: 1.48` не засвечивает светло-серый мост `gray` (`L*=77.8`) |
| `blue` (`#358081`) ↔ `green-dark` (`#2B8C55`) | ДА (СВ канал ↔ терраса) | 34.48 | Умеренный | Чёткая разница по `a*/b*` (`-22.6/-7.5` vs `-41.1/+21.4`) держится под нейтральным `pontar-moon-pool` |
| `green-dark` (`#2B8C55`) ↔ `green-light` (`#9CB354`) | нет | 35.05 | Низкий | Разнесены по флангам |
| `yellow` (`#E4B433`) ↔ `green-light` (`#9CB354`) | ДА (З рынок ↔ дворик) | 36.31 | Низкий | Кольца `#FFC857` на `yellow` строго с обводкой `#14110C` `1.5 UU` (`ΔL* ≥ 30`) |

---

## §5. Живое движение, VFX и эмбиент-аудио

### 5.1. Внешние Niagara-системы (вне рамки, CPU, заморозка в `-Bench`)
| ID эмиттера | Система Niagara | Позиция `[X, Y, Z]` (UU) | Параметры | `reducedMotion` |
|---|---|---|---|---|
| `nov-chimney-n1/n2` | `/Game/EnvKit/FX/NS_Env_NovigradChimneySmoke` | `[-280, -430, 225]`, `[260, -435, 230]` | Мягкий серо-сизый дымок из северных труб (никогда не красный!), `≤ 30` частиц | `off` |
| `nov-eternal-fire` | `/Game/EnvKit/FX/NS_Env_EternalFireBrazier` *(база `Stylish_Fire_VFX` + `FreeParticle_SoftTofu`)* | `[-25, -372, 54]` | Ядро + языки Вечного Огня + редкие золотые искры, без встроенного PointLight | `freeze` / `off` |
| `nov-canal-mist` | `/Game/EnvKit/FX/NS_Env_NovigradCanalMist` | `[-540, -60, 10]`, `[555, -20, 10]`, `[0, 390, -35]` | Влажная вечерняя дымка Понтара над каналом и южной стеной, `opacity 0.20` | `off` |
| `nov-lantern-motes` | `/Game/EnvKit/FX/NS_Env_NovigradLanternMotes` | `[-540, -185, 96]`, `[540, -235, 110]` | Лёгкая пыльца/мошкара вокруг наружных фонарей (`≥ 80 UU` от доски), `≤ 20` частиц | `off` |

### 5.2. `AnimMask` RGBA и покачивание акторов
- **`AnimMask` RGBA:** `R` — мерцание фонарей, витрин/окон и жаровни Вечного Огня (`9–32%`); `G` — ветер крон лип, тентов палаток и знамён Новиграда (`ampPx 0.35 @ 0.26 Hz`); `B` — туман Понтара и рябь канала (`opacity 0.22`); `A` — зоны спавна дыма и искр.
- **Акторы:** покачивание баркаса `canal-wooden-skiff` (`1.8° @ 0.31 Hz`), скрип-качание вывески `tavern-hanging-sign` (`1.6° @ 0.44 Hz`), WPO-ветер штандартов `novigrad-guild-banner-flag`.

### 5.3. Эмбиент-аудио и музыка (`02-audio-design.md` §4.8)
- **Шина `Ambience`:** 60%, `-4 dB` в бою, `-10 dB` на паузе, выкл. в `-Bench` и `reducedMotion`.
- **Стерео-постель (`AMB-NOV-BED`, 90 с петля, `-38 LUFS`):** приглушённый далёкий гул вечернего средневекового портового города + тихий плеск воды канала о сваи + вечерний ветер по черепичным крышам.
- **Точечные one-shots (ровно 3 слота, `-30 ± 3 LUFS`):**
  1. `AMB-NOV-BELL-GULL` (панорама `+0.55`, СВ-гавань, `55–120 с`): редкий далёкий удар колокола храма Вечного Огня или одиночный крик чайки над Понтаром.
  2. `AMB-NOV-FIRE-SIGN` (панорама `-0.20 / -0.55`, `18–44 с`): потрескивание огня жаровни и лёгкий металлический скрип качающейся вывески таверны.
  3. `AMB-NOV-QUAY` (панорама `+0.62`, В-пристань, `28–65 с`): мягкий стук борта деревянной лодки о сваю и скрип каната портового крана.
- **Запреты:** никаких криков толпы, звона мечей, лая или грохота повозок (конфликт с боевыми и UI-событиями).
- **Музыка:** тоника **A** (ля-минор/дорийский средневековый городской фолк — лютня, колёсная лира, скрипка); вырез `> 6 kHz` для огня/ветра и открытые `220–600 Hz` для далёкого колокола и плеска воды. Шаги поля: `stone/cobble`.

---

## §6. Полный набор пропсов (`props.json` — 42 пропса)

| # | `key` | Название (RU) | Роль | Приоритет | `sizeM [w,d,h]` | `gameH` (UU) | Размещение | `trisMax` | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---:|---|---:|---|
| 1 | `novigrad-halftimbered-house` | Фахверковый жилой дом Новиграда | `backdrop` | P0 | `[5.6, 4.8, 7.6]` | 228 | `perimeter_n_we` | 28000 | `free_direct` |
| 2 | `novigrad-merchant-rowhouse` | Купеческий кирпично-фахверковый ряд | `backdrop` | P0 | `[8.4, 4.5, 7.2]` | 216 | `perimeter_n_w` | 30000 | `free_kitbash` |
| 3 | `stone-canal-arch-bridge` | Каменный арочный мост и ворота канала | `backdrop` | P0 | `[6.8, 3.6, 5.2]` | 156 | `perimeter_n` | 22000 | `free_kitbash` |
| 4 | `harbor-treadwheel-crane` | Портовый деревянный кран-колесо | `hero` | P0 | `[3.2, 4.4, 6.2]` | 186 | `perimeter_e_ne` | 16000 | `free_direct` |
| 5 | `novigrad-domed-watchtower` | Городская башня с куполом | `backdrop` | P0 | `[4.2, 4.2, 8.0]` | 240 | `perimeter_ne` | 24000 | `free_kitbash` |
| 6 | `medieval-market-stall` | Рыночный прилавок под полотняным тентом | `hero` | P0 | `[2.6, 1.8, 2.5]` | 75 | `perimeter_w_nw` | 7000 | `free_direct` |
| 7 | `novigrad-wooden-gallows` | Новиградская виселица охотников на колдуний | `hero` | P0 | `[3.2, 2.4, 3.8]` | 114 | `perimeter_e` | 8000 | `free_direct` |
| 8 | `witcher-notice-board` | Доска объявлений с ведьмачьими заказами | `hero` | P0 | `[1.8, 0.7, 2.3]` | 69 | `perimeter_w` | 5800 | `free_direct` |
| 9 | `eternal-fire-altar-brazier` | Пылающая жаровня Вечного Огня | `animated` | P0 | `[1.2, 1.2, 2.0]` | 60 | `perimeter_n` | 6500 | `custom_tripo` |
| 10 | `novigrad-street-lantern` | Кованый уличный фонарь Новиграда | `animated` | P0 | `[0.5, 0.5, 3.1]` | 93 | `perimeter_n_we` | 4500 | `free_kitbash` |
| 11 | `canal-wooden-skiff` | Деревянная лодка-баркас в канале | `animated` | P0 | `[1.5, 4.2, 0.85]` | 25.5 | `perimeter_we_water` | 6500 | `free_direct` |
| 12 | `timber-canal-quay` | Деревянная причальная набережная канала | `backdrop` | P0 | `[5.5, 2.8, 1.4]` | 42 | `perimeter_we` | 8500 | `reuse_existing` |
| 13 | `novigrad-canal-water` | Водная гладь городского канала | `animated` | P0 | `[5.0, 9.0, 0.25]` | 7.5 | `perimeter_we_water` | 3000 | `blender_procedural` |
| 14 | `south-embankment-wall-skirt` | Южная каменная набережная-обрыв (≤ 25 UU) | `backdrop` | P0 | `[14.0, 3.6, 0.7]` | 21 | `perimeter_s_near` | 16000 | `blender_procedural` |
| 15 | `tavern-hanging-sign` | Кованая вывеска таверны «Шалфей и розмарин» | `animated` | P0 | `[0.9, 0.18, 1.15]` | 34.5 | `perimeter_n_w` | 3500 | `free_direct` |
| 16 | `terracotta-chimney-stack` | Закопчённый кирпичный дымоход | `animated` | P0 | `[1.1, 0.75, 1.85]` | 55.5 | `perimeter_n_rooftops` | 4200 | `free_direct` |
| 17 | `merchant-wooden-cart` | Купеческая деревянная телега | `hero` | P0 | `[1.85, 3.1, 1.5]` | 45 | `perimeter_we` | 8500 | `free_kitbash` |
| 18 | `canal-oak-barrels` | Портовые бочки с вином и рыбой | `dressing` | P0 | `[0.75, 0.75, 0.92]` | 27.6 | `perimeter_all_s_low` | 3800 | `reuse_existing` |
| 19 | `harbor-cargo-crates` | Портовые торговые ящики | `dressing` | P0 | `[0.9, 0.9, 0.68]` | 20.4 | `perimeter_all_s_low` | 3500 | `reuse_existing` |
| 20 | `cobble-square-well` | Каменный городской колодец | `hero` | P1 | `[1.7, 1.7, 2.6]` | 78 | `perimeter_w` | 6000 | `free_direct` |
| 21 | `novigrad-guild-banner-flag` | Штандарт Вольного Города Новиграда | `animated` | P1 | `[0.95, 0.2, 2.7]` | 81 | `perimeter_n_e` | 4200 | `custom_tripo` |
| 22 | `wicker-produce-baskets` | Плетёные корзины с товаром | `dressing` | P1 | `[0.65, 0.65, 0.46]` | 13.8 | `perimeter_w_s_low` | 2800 | `free_direct` |
| 23 | `burlap-grain-sacks` | Мешки с зерном и специями | `dressing` | P1 | `[0.85, 0.6, 0.58]` | 17.4 | `perimeter_all_s_low` | 2600 | `free_direct` |
| 24 | `quay-mooring-bollard` | Причальная тумба с канатом | `dressing` | P1 | `[0.45, 0.45, 0.6]` | 18 | `perimeter_we_s_near` | 2200 | `blender_procedural` |
| 25 | `coiled-harbor-rope` | Бухта мокрого пенькового каната | `dressing` | P1 | `[0.8, 0.8, 0.28]` | 8.4 | `perimeter_we_s_near` | 1800 | `blender_procedural` |
| 26 | `stone-alley-staircase` | Каменная лестница переулка | `hero` | P1 | `[2.0, 3.6, 2.2]` | 66 | `perimeter_we` | 9000 | `free_direct` |
| 27 | `wooden-footbridge-west` | Малый деревянный мостик квартала | `hero` | P1 | `[2.0, 4.2, 1.5]` | 45 | `perimeter_w` | 6500 | `free_direct` |
| 28 | `wrought-iron-alley-gate` | Кованая решётка переулка | `hero` | P1 | `[2.6, 0.35, 2.8]` | 84 | `perimeter_n_e` | 6800 | `reuse_existing` |
| 29 | `courtyard-linden-tree` | Городская липа в мощёном дворике | `animated` | P1 | `[3.0, 3.0, 4.8]` | 144 | `perimeter_n_w` | 42000 | `reuse_existing` |
| 30 | `tavern-patio-table-bench` | Уличный стол и скамьи таверны | `dressing` | P1 | `[1.8, 1.3, 0.85]` | 25.5 | `perimeter_w_n` | 5200 | `free_kitbash` |
| 31 | `iron-sewer-drain-grate` | Чугунная решётка канализации | `dressing` | P1 | `[0.85, 0.85, 0.14]` | 4.2 | `perimeter_all_s_near` | 1500 | `blender_procedural` |
| 32 | `wooden-wheelbarrow-alley` | Деревянная ручная тачка | `dressing` | P1 | `[0.85, 1.65, 0.8]` | 24 | `perimeter_we` | 4200 | `free_direct` |
| 33 | `iron-bound-merchant-chest` | Окованный купеческий сундук | `dressing` | P1 | `[1.0, 0.6, 0.62]` | 18.6 | `perimeter_e_s_low` | 4000 | `free_direct` |
| 34 | `wall-climbing-ivy-alley` | Вьющийся плющ на стенах канала | `dressing` | P1 | `[2.2, 0.35, 2.8]` | 84 | `perimeter_n_w` | 4000 | `reuse_existing` |
| 35 | `cobble-puddle-kerbstones` | Гранитный бордюр и влажная брусчатка | `dressing` | P1 | `[4.0, 0.65, 0.3]` | 9 | `perimeter_all_s_near` | 2200 | `blender_procedural` |
| 36 | `wall-mounted-iron-sconce` | Настенный железный фонарь-бра | `animated` | P1 | `[0.35, 0.45, 0.75]` | 22.5 | `perimeter_n_we` | 3000 | `free_direct` |
| 37 | `window-flower-planter` | Оконный ящик с травами и цветами | `dressing` | P2 | `[1.0, 0.35, 0.45]` | 13.5 | `perimeter_n_w` | 2600 | `free_direct` |
| 38 | `leaning-alley-ladder` | Деревянная лестница у чердака | `dressing` | P2 | `[0.6, 0.35, 3.1]` | 93 | `perimeter_n_e` | 2800 | `free_direct` |
| 39 | `terracotta-clay-amphorae` | Глиняные кувшины и горшки купцов | `dressing` | P2 | `[0.65, 0.65, 0.5]` | 15 | `perimeter_w_s_low` | 2400 | `free_direct` |
| 40 | `alley-firewood-bucket-cluster` | Дрова, ведро и метла у крыльца | `dressing` | P2 | `[0.95, 0.75, 1.1]` | 33 | `perimeter_we` | 3000 | `free_kitbash` |
| 41 | `novigrad-alley-rat` | Новиградская уличная крыса | `dressing` | P2 | `[0.16, 0.35, 0.18]` | 5.4 | `perimeter_s_near` | 2400 | `free_direct` |
| 42 | `wooden-scaffold-repairs` | Строительные леса у фасада | `dressing` | P2 | `[3.0, 1.3, 3.6]` | 108 | `perimeter_e` | 8500 | `free_direct` |

---

## §7. Реалистичный сорсинг бесплатных 3D-ассетов (`sourcing.json`)

- **Переиспользование проекта (`mapkit_polyhaven.json` + P8 + AI-allowed Fab):** `modular_wooden_pier`, `large_iron_gate`, `tree_small_02`, `wooden_barrels_01`, `wooden_crate_01/02`, `wooden_lantern_01`, плюс `Stylish_Fire_VFX`, `FreeParticle_SoftTofu` (CC BY 4.0), `WaterMaterials` (CC BY 4.0) и `Vine_Plants`.
- **Innerscene CC0 (3 проверенных архитектурных GLB):** `row-of-three-townhouses-c954dc27`, `brick-chimney-original-exterior-model-ea110770`, `arch-arched-entry-door-1c4aca9b`.
- **Новые Poly Haven CC0 модели (24 шт.):** `street_lamp_01`, `wine_barrel_01`, `wicker_basket_01/02`, `food_apple_01`, `yellow_onion`, `compost_bags`, `compost_bag_02`, `island_tree_01`, `wooden_picnic_table`, `jug_01`, `brass_goblets`, `wooden_bowl_02`, `treasure_chest`, `planter_box_01/02`, `periwinkle_plant`, `wooden_ladder`, `ceramic_pot`, `planter_pot_clay`, `vintage_oil_lamp`, `wooden_bucket_01`, `wooden_broom`, `street_rat`.
- **Выборочные Sketchfab CC0 / CC BY 4.0 (38 живых UID проверены 2026-12-04: `isDownloadable=true`, `0` `noai`/`stylized`/`cartoon`/`toy`/`quixel`/`ai-generated`/`createdwithai`):**
  - *Фахверк, мосты, кран, башня:* `55df021409ac4fd28e908932e7574624` (*Medieval Half Timbered House*, digital_lance), `a1e53ba0833444fea23369ff38316282` (*Middle age noble house*, skodvirr), `bc0a4cee55264047ab4788e382a51ef9` (*Medieval House*, ergin3d.com), `aa888d2db9d3443993e0a7695d267aac` (*Germanic Villiage*, novusod), `9d65761168fa4f96997d99d6e3d5fb30` (*Witcher Modular Kitbash*, vonnie), `565a1cd4930d4560947b0e539cf6fed5` (*Medieval bridge*, aagames), `dd491c8171814e3eb74a9ca36ad177ce` (*Medieval bridge*, JaradFraser), `4ea57d0a1a1b40d4b67b24048ead55a2` (*Medieval Palace Architecture*, oneironauticus), `1129cebe176442d19aee2ef2459e1e1f` (*Treadwheel Crane*, sheffrator), `6bf347756e374d17ab4cbf3fb33f6a10` (*Medieval Wooden Crane*, rautkrutant055), `34b6ec56138540ae9a88d3b1462156cc` (*Two Medieval Towers*, Sereib), `2964776c3847493ba908fd192e071ca3` (*Medieval Castle*, UgurYksk).
  - *Рынок, виселица, доска заказов, вывески, колодец, лодки:* `cb20f7fb78f84347a1bb3b72403c9944` & `15bcb394d60e4e12991ccad82bb8214a` (*Medieval Market Stall*, UgurYksk), `b5d87398b87a4e7ab8959da2c6a47056` (*Medieval Market Stall*, AspectStudio), `82541ecb325548dc9be062981df6887b` (*Medieval Triple Gallows*, jungle_jim), `e8c6bfa83d6f4471b19bdee73a6ee997` (*Medieval Gallows*, AspectStudio), `6b81d6df32724396bd56e79f6774b25f` (*Medieval Notice Board*, hannah1205), `e5978b8f3ca047a387d5978911836527` (*Medieval tavern sign*, BitoRaccoon), `ecf2055fa2a34b73840b0d422289f847` (*Beer Wooden Sign*, demidrew), `c676d6de37064166871484dc54e45bca` (*Water well*, mansta9), `3e9093b6f0ce474da4d8cfea7e01f420` (*Victorian Row Boat*, AshleyAslett), `9922d5678af84adeb1c9b479856446ca` (*Old Rowboat*, toomanydemons), `245e6518af84492094b1db975fdc239f` (*Medieval Brazier*, AspectStudio), `1e1d14f791dc4196acc413f4a727b759` (*Brazier*, Gatturnart), `c4ee19920e9b45aaa6ebe37839b1ad2a` (*Medieval wooden cart*, rakutin), `20c07d63b54c4279810bb04d988a96d0` (*Wooden Barrow*, ann.rym), `46f64ce7a6614bf7b59e887d58bcbffa` (*Hand Cart*, E.A.Cornell), `0a87672db9ef4059ae559d25f199baf2` (*Medieval banner*, ejtam), `81ce658d58494768b98a31e9bf1157d3` (*Renaissance Hanging Banner*, sunboxgames), `5ae3c72285474862a89d69c2f2ad2246` (*Crates And Barrels*, jeandiz), `53e52c0fa88a4aa58ad86db4c569c96b` (*Stone_Stair_Case*, GetDeadEntertainment), `d12a7d7a11fa45d096216f550490ffe2` (*Wooden bridge*, LeionaChung), `d35c4486f7e141c4a222c9bae8775a66` (*Wood Bridge wooden path*, ahmagh2e), `f688f86a0fd346c18a66f582fe0629d8` (*Medieval Era Chest*, Geeky_kek), `5e818740606642c0885b32bda78cd479` (*Old Wooden Ladder*, CurlyFryWhy), `25ed218f52a14c56b32eb65bdd67ed73` (*Wood-Stack*, kevs_studio), `de6d3cb59d0e4ef99103523ae22fbd88` (*Free Wooden Scaffolding Set*, Just8).
- **Шортлист Custom / Tripo (2 объекта с 0-кредитным fallback):** `eternal-fire-altar-brazier`, `novigrad-guild-banner-flag`.
- **Pre-import гейт:** повторно проверить `/v3/models/<uid>` перед загрузкой Sketchfab (отсутствие `noai` в `tags`/описании) и внести CC-BY атрибуцию в `CREDITS-fab.md`. `Megaplant_Library`, `StyleHex_Studio` и Quixel строго запрещены.

---

## §8. Интеграция в UE5, черновик `S08ArtBoardProfiles.json` и чек-лист QA

### 8.1. Черновик `S08ArtBoardProfiles.json` (не применяется в этом проходе)
```json
{
  "lightProfiles_draft": {
    "novigrad-dusk": {
      "source": "Streets of Novigrad damp medieval Northern Kingdoms canal city at dusk (Soho Review-28 + Marmoreal PBR): cool dusk key [-55,30,0] 3.4 lux + sky 2.65 + pontar-moon-pool 210 cd + 5 outer shadowless practical lights (4 warm Eternal Fire/market/tavern/crane pools + 1 cool E harbor canal accent protecting orange<->brown dE76=23.59) = 6/6 budget.",
      "units": { "point": "candelas", "directional": "lux" },
      "directional": {
        "name": "key",
        "posUU": [-350, -150, 600],
        "rotation": [-55, 30, 0],
        "intensity": 3.4,
        "colorLinear": [0.58, 0.71, 0.96],
        "castShadows": true,
        "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
      },
      "sky": { "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome", "lowerHemisphereIsBlack": false, "intensity": 2.65, "colorLinear": [0.55, 0.68, 0.96] },
      "fog": { "colorLinear": [0.15, 0.21, 0.31], "density": 0.25, "heightFalloff": 0.24, "heightZ": -270, "startDistanceUU": 2860, "endDistanceUU": 6400, "maxOpacity": 0.65 },
      "mapGrade": { "nightEV": -0.26, "nightSaturation": 0.86, "lift": 1.48, "nightTintLinear": [0.98, 1.0, 1.03], "maskSaturation": 1.42, "liftSaturation": 1.24, "maskInverseTintLinear": [1.01, 1.0, 0.95] },
      "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
      "heroLight": {
        "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
        "key": { "lux": 6.5, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.36, "contactShadowLength": 0.1 },
        "rim": { "lux": 3.2, "colorSrgb": "#B2D0FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.68 },
        "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
      },
      "points": [{ "name": "pontar-moon-pool", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 210, "radiusUU": 1220, "colorLinear": [0.76, 0.86, 1.0] }]
    }
  },
  "board_draft": {
    "id": "streets-of-novigrad-authored",
    "label": "Streets of Novigrad (The Witcher: Realms Fall) - 34 spaces / 8 zones",
    "fixture": "backend/prisma/fixtures/boards/streets-of-novigrad.topology.json",
    "surface": "map-image",
    "light": "novigrad-dusk",
    "k1DistanceMul": 1.25,
    "zoneIconSrgb": {
      "yellow": "#E4B433", "gray": "#B1C5BD", "blue": "#358081", "green-dark": "#2B8C55",
      "green-light": "#9CB354", "orange": "#C6522E", "brown": "#9E553D", "pink": "#AA7381"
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
- [ ] Скомпилирована `streets-of-novigrad.topology.json` (34 клетки, 8 зон, 4 старта).
- [ ] `T_StreetsOfNovigrad_Map_BC_4K` без логотипов ЮЗ/ЮВ; критическая пара `orange↔brown` держит `ΔE76 ≥ 23.2` (целевой запас `≥ 26.0`).
- [ ] `layout_check.py`: 0 пропсов/VFX внутри `|X| ≤ 471.67, |Y| ≤ 314.67`, южная ближняя полоса `≤ 25 UU`, зазор до 34 клеток `≥ 4 px`, 0 теней ключа на западном жёлтом рынке.
- [ ] Свет и гейты (`-Bench` K1 / K2×1.6 / K2×2.5): `1 Directional + 6 Point MAX`, `EV100 = 2.05`, `T1/G5 ΔE76 ≥ 23.2`, `T2 ΔL* ≥ 30`, `D3 ≤ 0.5%`, `D4edge ≥ 1.15`, `T4 ≥ 0.8`, `T5 ≤ 6 px`, GPU K1 `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), env tris `≤ 450k`.
