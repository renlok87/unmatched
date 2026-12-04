# Аудит локации и производственный чертёж: Kaer Morhen (Каэр Морхен)

> **Статус документа:** производственный чертёж v1 (2026-12-04) по эталону **Marmoreal ENV-U16** (`bench-K1-1920x1080.jpg`) и **Soho Review-28**.  
> **Связанные манифесты:** [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`, 38 пропсов), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`).  
> **Источник официального скетча (только референс, в git не коммитится):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/fyOjO8Q8tHlt4xMz8BJel.webp` (`1337×866 px`).

---

## §1. Аудит локации, скетча и механики карты

### 1.1. Идентичность и художественная планка
- **Карта:** **Kaer Morhen / Каэр Морхен** — легендарная полуразрушенная горная крепость ведьмаков Школы Волка в Синих горах Каэдвена.
- **Официальный сет Unmatched:** *The Witcher: Steel & Silver* (`2–4` игрока). **Герои набора:** **Geralt of Rivia**, **Ciri**, **Ancient Leshen**.
- **Целевой визуальный стандарт:** **фотореалистичная потёртая тёмнофэнтезийная PBR-диорама** (уровень тактильной плотности **Marmoreal** и практического света **Soho Review-28**): щербатый серый каэдвенский известняк, обломанные мерлоны, заснеженные швы кладки с тёмным горным мхом, обветренные сосновые подмостки, кованое воронёное железо, потёртая кожа и грубая шерсть — **строго без «игрушечной» или мультяшной стилизации**.

### 1.2. Попиксельный визуальный разбор официального скетча (`1337×866 px`)
Прямой визуальный осмотр скетча `kaer-morhen.webp` фиксирует уникальную многоуровневую планировку руин крепости:
1. **Северная зубчатая крепостная стена (`green` — мох и трава на верху парапета):** тянется вдоль всего северного края поля с чёткими белёсыми зубцами, трещинами и остатками деревянного боевого хода. За стеной видны крутой горный склон, камни, талые проталины и тёмные горные ели.
2. **Северо-восточная и юго-восточная полукруглые сторожевые башни (`brown-light` + `violet`):** на СВ башне видны остатки обрушенной каменной лестницы, деревянный настил и сложенные **деревянные ящики**; на ЮВ расположена округлая башня со стартовой клеткой **`2`** и примыкающим деревянным круглым помостом (`brown-dark`, концентрические годовые кольца / дощатый настил).
3. **Центрально-восточный тренировочный двор (`blue-dark`, старт **`4`**):** выложен длинными тёмно-синеватыми досками; прямо в центре нарисованы **два культовых ведьмачьих тренировочных манекена в жёлтых стёганых гамбезонах и стальных шлемах** с деревянными тренировочными мечами, а чуть западнее на растрескавшихся каменных плитах лежит **брошенный стальной меч**.
4. **Западный заснеженный парапет (`blue-light`, старт **`3`** на ЮЗ):** высокий обледенелый участок стены; у северо-западного поворота стоят **две дубовые бочки**, рядом к стене приставлена **деревянная лестница**, а на ЮЗ торчат обломки балок и разрушенной кладки.
5. **Центральный и юго-западный нижние дворы (`blue-medium` со стартом **`1`** + `gray`):** растрескавшиеся серые и голубоватые каменные плиты с голубыми проталинами снега, обрушенные **деревянные подмостки** со сложенными **ящиками** в южном центре, а в юго-западном углу — прямоугольный **каменный мемориальный блок / саркофаг**. По всей иллюстрации летят белые хлопья снега. В углах расположены логотипы `UNMATCHED | KAER MORHEN` (ЮЗ) и `THE WITCHER` (ЮВ) — оба подлежат чистому инпейнтингу при сборке `T_KaerMorhen_Map_BC_4K`.

### 1.3. Уникальная механика односторонних путей и топология (`32` клетки / `8` зон)
- **Официальные параметры:** `32` клетки, `8` цветовых зон (`blue-dark`, `blue-light`, `blue-medium`, `brown-dark`, `brown-light`, `gray`, `green`, `violet`), `4` стартовые клетки (`1` СЗ плиты, `2` ЮВ башня, `3` ЮЗ снежный парапет, `4` СВ дощатый двор).
- **13 оранжево-жёлтых односторонних стрелок (One-Way Paths, официальные правила *The Witcher: Steel & Silver*):**
  - *Расположение на скетче:* 1 стрелка с СЗ-угла стены вниз на западный парапет; 1 с западного парапета на восток в средний двор; 2 с северного зубчатого парапета вниз на СЗ-двор; 1 с северного центра вниз на СЗ-плиты; 2 с СВ-стены в дощатый двор (старт `4`); 1 с восточно-северной руины в старт `4`; 2 с восточно-средней стены в центр-восток и юго-восток; 3 с юго-западного каменного бастиона вверх на западную ступень и в центральный двор.
  - *Точный свод правил (обязательно для `FS08BoardModel` и будущей схемы `kaer-morhen.topology.json`):*
    1. **Движение строго по стрелке:** бойцы могут проходить по одностороннему пути **только в направлении стрелки** (правило действует и для обычного манёвра, и для перемещения от эффектов карт).
    2. **Эффекты «Поместите» (`Place`):** односторонние стрелки **НЕ ограничивают** эффекты размещения (телепортация/прыжок/размещение бойца на клетку допускается против стрелки).
    3. **Смежность и зоны сохраняются:** две клетки, соединённые односторонней стрелкой, **остаются смежными** для ближних атак и эффектов; деление на зоны не меняется.
    4. **Исключение для крупных фигур (`Large figures`):** крупные бойцы (напр., T. Rex) могут двигаться по односторонним стрелкам **в обоих направлениях**.
- **Статус графа/UE5:** скомпилированный граф (`backend/prisma/fixtures/boards/kaer-morhen.topology.json` с поддержкой флага `oneWay` на рёбрах) и профиль в `S08ArtBoardProfiles.json` ещё не созданы — зафиксировано в `map.json` и §8.

---

## §2. Пространственная и диорамная анатомия (эталон Marmoreal)

### 2.1. Базовая геометрия доски, рамки и подноса `T2`
| Слой | Размеры / Координаты (UE5 UU) | Технический контракт |
|---|---|---|
| **Играбельная плита (`map-image`)** | `1337×866 px` @ `2/3 UU/px` = **`891.333 × 577.333 UU`**, `Z = -0.5 UU` (`|X| ≤ 445.667`, `|Y| ≤ 288.667`) | `T_KaerMorhen_Map_BC_4K` (`4096×4096` sRGB, Lanczos + мягкий unsharp, инпейнтинг логотипов ЮЗ/ЮВ, сохранение чёткости 13 оранжевых стрелок) + `GameMask_4K` (+6 px гало) + `GameSDF_4K` + `SpaceID_4K`. Внутренние манекены, ящики и меч остаются на 4K-плите без 3D-помех фишкам. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур `|X| ≤ 469.667`, `|Y| ≤ 312.667` | 20 модулей тёмного дерева (`M_MapFrameWood`, `valueScaleSrgb 0.7`, `saturation 0.75`) + стальные накладки `MI_MapFrame002_Iron` (`+2 UU`, `ΔL* = 19.8`). Отсекает снежный периметр от игровой палитры. |
| **Общий поднос `T2`** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU`, верх `Z = -3 UU` | Фартуки: **Север (`-Y`, дальний) = `202.33 UU`**, **Юг (`+Y`, ближний) = `112.33 UU`**, **Запад (`-X`) / Восток (`+X`) = `310.33 UU`**. |

### 2.2. Зонирование 4 фартуков и линия горизонта
- **Северный фартук (`-Y`, `202.33 UU` — главный архитектурный задник):** по центру высится полуразрушенный фасад донжона и арочных ворот Каэр Морхена (`keep-gatehouse-ruin`, `216 UU ≈ 3.9×` героя) с застрявшей железной решёткой (`iron-portcullis-grate`), каменным барельефом Школы Волка (`wolf-school-medallion-relief`) над аркой, потрёпанными знамёнами (`wolf-school-banner`), факелами и алхимическим верстаком под сводом. Слева — заснеженный участок зубчатой стены (`crenellated-curtain-wall`) и горные ели (`alpine-snowy-spruce`); справа (СВ) — руинированная цилиндрическая сторожевая башня (`watchtower-bastion-ne`, `234 UU`) с горящей жаровней.
- **Западный фартук (`-X`, `310.33 UU` — тренировочный двор ведьмаков и утёсы):** на верхней террасе стоят культовый **ведьмачий «Маятник»** (`kaer-morhen-pendulum-rig`), пара жёлто-стёганых тренировочных манекенов (`kaer-morhen-armored-dummy`), оружейная стойка со стальными и серебряными мечами (`witcher-weapon-rack`), точильный круг (`blacksmith-grindstone-anvil`), кострище (`stone-fire-pit-courtyard`), поленница с топором, скамья, бочки, сундук и занесённая снегом повозка; ближе к краю подноса — гранитные валуны и сухостойная горная сосна (`dead-alpine-snag`).
- **Восточный фартук (`+X`, `310.33 UU` — обрушенный бастион и лестница):** продолжение восточных руин — обрушенная каменная лестница (`ruined-stone-staircase`), ветхие деревянные подмостки (`wooden-repair-scaffold`) с приставной лестницей, штабели ящиков, обледеневший плющ на стенах, грозди сосулек, настенный железный фонарь (`hanging-fortress-lantern`), жаровня бастиона и густые заснеженные ели на склоне.
- **Южный фартук (`+Y`, `112.33 UU` — ближняя полоса, СТРОГИЙ ЛИМИТ `≤ 25 UU`):** крутой гранитный обрыв Синих гор (`alpine-cliff-skirt-south`, выступ над `Z = -3 UU` строго `≤ 22 UU`, юбка уходит до `Z = -280 UU` в туман ущелья). На уступах — только низкие сугробы (`≤ 15 UU`), завалы битого камня (`≤ 18 UU`), обломки стропил (`≤ 14 UU`), брошенный меч (`≤ 7 UU`) и расколотый щит в снегу (`≤ 9 UU`).

### 2.3. Выбор режима (`paste` vs `lit3d`) и жёсткие инварианты `layout_check.py`
- **Режим по умолчанию (`ENV-BACKDROP-RULES.md` EN-18): `paste`** — 8K зарегистрированная плита горной долины и дальних хребтов Синих гор (`T_KaerMorhen_ConceptPlateB 8064×4536` + `AnimMask` RGBA) + **38 внешних 3D-пропсов** (без дублирования нарисованных двойников). **Откат в `lit3d`:** если донжон и СВ-башня покажут параллакс `T5 > 6 px` между K1 и K2×1.6, активируется `conceptPaste.mode = "lit3d"` с честными тенями и Lumen GI.
- **Геометрия камеры и теней:** ни один 3D-пропс или Niagara-эмиттер не пересекает `|X| ≤ 471.67, |Y| ≤ 314.67`; зазор OBB от всех 32 кругов клеток **`≥ 4 px`** на K1 (`2340.2 UU`, `HFOV 35°`, `pitch -55°`, `yaw -90°`) и зумах `300..2880.2 UU`; высокие ели и стены на З/СЗ ближе `100 UU` от рамки переводятся на `castShadow: false`, чтобы ключ `[-55, 30, 0]` (тени к `+X/+Y`) не бросал тень на клетки `blue-light` и `blue-medium`.

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1. Палитра и переходы материалов (суровый высокогорный реализм)
1. **Каэдвенский известняк ↔ Мох ↔ Снег (`castle_wall_varriation` / `medieval_blocks_05` → `Moss002` / `mossy_stone_wall` → `Snow004`):** вертикальные сколы держат матовую шероховатость `0.72–0.88`, северные швы заполнены холодным тёмным мхом, на горизонтальных уступах `+Z` лежит уплотнённый снег (линейное альбедо снега **зажато `≤ 0.82`** против клиппинга `D3`).
2. **Снег ↔ Талая грязь / зола (`Snow004` / `Snow013` → `Snow012` → `burned_ground_01`):** вокруг жаровен и кострища снег подтаивает до мокрой тёмной слякоти с кольцом золы; на западном дворе протоптаны следы тренировок (`Snow013`).
3. **Гранитный обрыв ↔ Сосульки (`Rock058` / `Rock012` / `cliff_side` ↔ `Ice003`):** тёмная влажная скала (`roughness 0.55–0.78`) контрастирует с глянцевыми сосульками (`roughness 0.10–0.24`), ловящими холодный лунный рим.
4. **Обветренная сосна и дуб ↔ Воронёное и ржавое железо (`Planks023A` / `Wood051` ↔ `Metal038` / `Metal022` / `Metal012`):** глубокий контраст матового сырого дерева (`0.72–0.88`) и полуматового кованого металла (`0.34–0.52`), а полированные лезвия мечей на стойке дают тонкий холодный блик.

### 3.2. Повторно используемые CC0-материалы проекта + новые 2K PBR-наборы
- **Из `docs/art-pipeline/material-library/sources.json` (15 CC0-наборов, без дублирования в `newPbrTextures`):** `Rock058`, `PavingStones138`, `Planks023A`, `Wood051`, `Bark012`, `Moss002`, `Grass005`, `Gravel021`, `LeafSet024`, `Metal038`, `Metal009`, `Metal012`, `Metal048A`, `Leather030`, `Fabric030`.
- **Новые живые CC0-текстуры (20 наборов 2K в `sourcing.json`):**
  - *Снег и лёд (AmbientCG):* `Snow004`, `Snow008A`, `Snow012`, `Snow013`, `Snow014`, `Ice003`.
  - *Крепостная кладка и скалы (Poly Haven + AmbientCG):* `castle_wall_varriation`, `castle_wall_slates`, `medieval_blocks_05`, `medieval_wall_01`, `mossy_stone_wall`, `cliff_side`, `Rock012`.
  - *Природа, металл и быт:* `Bark014`, `pine_bark`, `moss_wood`, `Metal022`, `Rope001`, `ThatchedRoof001A`, `burned_ground_01`.

### 3.3. Микро-сторителлинг уровня Marmoreal
- Следы тренировок Цири и Геральта: порубленный жёлтый гамбезон манекенов с выбитой соломой (`ThatchedRoof001A`), колеи шагов вокруг «Маятника» (`Snow013`), мокрый точильный круг с ведром воды, флаконы эликсиров на верстаке.
- Следы древней осады крепости: застрявшая решётка в арке под барельефом Волка, обрушенные балки и каменный саркофаг в ЮЗ-руинах, брошенный меч и расколотый щит, засыпаемые свежим снегом у южного края обрыва.

---

## §4. Архитектура освещения и математический аудит зон (`ΔE76 ≥ 23.2`)

### 4.1. Рендер-эталон, направленный ключ и небо
- **База:** DX12 / SM6 + Lumen + TSR 100%, фиксированная экспозиция **`EV100 = 2.05`** (`histogram-fixed`, `minBrightness = maxBrightness = 4.14106`, `bias = 0.0`).
- **Directional Key Light (1 шт., тени ON):** зафиксированный угол **`[-55, 30, 0]`**, `intensity: 3.5 lux`, `colorLinear: [0.58, 0.72, 0.98]` (холодная высокогорная луна), `CSM distanceUU: 3600`, `cascades: 2`, `contactShadowLength: 0.1`.
- **SkyLight:** `/Game/S08/Render/TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity: 2.9`, `colorLinear: [0.56, 0.70, 1.0]`.

### 4.2. Таблица точечных источников света (`6/6` макс., все тени OFF)
1 широкий холодный лунный пул в профиле + ровно **5 наружных практических источников** строго вне `|X| ≤ 471.67, |Y| ≤ 314.67` (`Jaccard < 0.5`, встроенные источники Niagara отключены):

| # | ID источника | Слой / Роль | Позиция `[X, Y, Z]` (UU) | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp / hz`) | Назначение |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `alpine-moon-pool` | Profile (`cool`) | `at: [0.0, 0.0, 750]` | `[0.78, 0.88, 1.0]` | `240` | `1250` | нет | Держит поле светлее периметра (`surround/map ≈ 0.62`) и сохраняет читаемость 8 зон |
| 2 | `gatehouse-arch-warm-n` | Layout (N) | `[12.0, -378.0, 108.0]` | `#FF963E` | `72` | `420` | `0.14 / 2.27 Hz` | Тёплый разлив факелов и очага из арки северных ворот по барельефу Волка и зубцам |
| 3 | `training-brazier-nw` | Layout (W-NW) | `[-545.0, -140.0, 82.0]` | `#FF8F38` | `64` | `380` | `0.32 / 1.37 Hz` | Жаровня и кострище западного тренировочного двора (зажигает «Маятник», манекены, стойку мечей) |
| 4 | `watchtower-brazier-ne` | Layout (NE) | `[510.0, -345.0, 124.0]` | `#FF9A44` | `68` | `390` | `0.34 / 1.81 Hz` | Пылающая жаровня на СВ дозорной башне — подсвечивает руинированную кладку и знамя |
| 5 | `bastion-lantern-e` | Layout (E) | `[560.0, 110.0, 96.0]` | `#FFA84C` | `48` | `340` | `0.10 / 4.30 Hz` | Настенный железный фонарь над восточной лестницей и деревянными подмостками |
| 6 | `alpine-crag-rim-w` | Layout (SW-W) | `[-585.0, 165.0, 130.0]` | `#7CB4F0` | `50` | `430` | `0.03 / 0.72 Hz` | Ледяной противовес (аналог `quay-cold-lamp` Soho): очерчивает снежные скалы, сухостой и западный край обрыва |

### 4.3. Hero Light Rig (Lighting Channel 1, `litPedestal: false`)
- **H-key:** `lux: 6.0`, `#FFF0E0` (тёпло-нейтральный, сохраняет кожу Геральта/Цири, серое серебро мечей и тёмную кору Лешего без посинения), `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.44`, `contactShadowLength: 0.1`.
- **H-rim:** `lux: 3.0` (`0.5×` ключа), `#A8CEFF` (морозно-голубой контур для чёткого отделения тёмных ведьмачьих плащей и брони от тёмного камня/досок, `D4edge ≥ 1.15`), `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.82`.
- **Состояния:** `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04` (заморожено в `-Bench`), `defeatedMul: 0.0`, `litPedestal: false`.
- **Откат `heroLightNoPaste` (`lit3d`):** ключ `7.0 lux #EAEFFF`, рим `3.5 lux #9AC4FF`.

### 4.4. Туман, `mapGrade` и реальный расчёт `ΔE76` по скетчу `kaer-morhen.webp`
- **ExponentialHeightFog (volumetric OFF):** `colorLinear: [0.16, 0.24, 0.39]`, `density: 0.27`, `heightFalloff: 0.22`, `heightZ: -320`, `startDistanceUU: 2880` (строго за доской!), `endDistanceUU: 6200`, `maxOpacity: 0.88`.
- **Измеренные sRGB-эталоны 8 зон со скетча и матрица рисков CIE76 (`ΔE76 ≥ 23.2`):**

| Пара зон (измерено на `kaer-morhen.webp`) | Смежность / мультизоны | Базовый `ΔE76` | Уровень риска | Проектная мера защиты (`mapGrade` & свет) |
|---|---|---:|---|---|
| **`blue-light` (`#BFC9D5`, `L*=80.5`) ↔ `blue-medium` (`#71A0B2`, `L*=63.2`)** | **ДА** (2 мультизоны на Западе + смежность) | **21.30** | **КРИТИЧЕСКИЙ (`< 23.2` на исходнике!)** | `maskSaturation: 1.40` + `liftSaturation: 1.24` + `maskInverseTintLinear: [1.02, 0.99, 0.93]` разводят бирюзовую хроматику `blue-medium` и светло-ледяной `blue-light` до `ΔE76 ≥ 24.5` при контроле `blue-light` от пересвета `D3 ≤ 0.5%` |
| **`blue-medium` (`#71A0B2`) ↔ `gray` (`#6B6D6A`)** | **ДА** (4 мультизоны в центре-ЮЗ) | **25.46** | **ВЫСОКИЙ** (запас `+2.26`) | `maskSaturation: 1.40` удерживает голубую компоненту `blue-medium` от десатурации в серый `gray` |
| **`brown-light` (`#AE9C5E`) ↔ `brown-dark` (`#B8733E`)** | **ДА** (смежность и мультизона на ЮВ) | **26.72** | Средний | Не подводить тёплый `bastion-lantern-e` ближе `180 UU` к ЮВ-клеткам (`r = 340 UU` зажат) |
| **`violet` (`#896083`) ↔ `gray` (`#6B6D6A`)** | **ДА** (3 мультизоны в центре) | **27.99** | Средний | `maskSaturation: 1.40` сохраняет пурпурный оттенок кирпича `violet` против нейтрального `gray` |
| **`blue-dark` (`#4959A4`) ↔ `violet` (`#896083`)** | **ДА** (4 мультизоны в центре-востоке) | **30.94** | Умеренный | Холодный ключ сохраняет глубокий индиго `blue-dark` отдельно от тёпло-сливового `violet` |
| `green` (`#53703E`) ↔ `brown-light` (`#AE9C5E`) | ДА (СВ-башня) | 29.55 | Низкий | Безопасно при `nightSaturation: 0.80` |
| **Кольца хода & 13 оранжевых стрелок** | Все зоны (вкл. `blue-light` и `brown-light`) | — | Контраст `ΔL* ≥ 30` | Кольцо `#FFC857` строго с обводкой `#14110C` `1.5 UU`; 13 односторонних стрелок на плите сохраняют тёмный контур `≥ 2 px` |

---

## §5. Живое движение, VFX и эмбиент-аудио

### 5.1. Внешние Niagara-системы (строго вне рамки, CPU-детерминированные, заморозка в `-Bench`)
| ID эмиттера | Система Niagara | Позиция `[X, Y, Z]` (UU) | Параметры | `reducedMotion` |
|---|---|---|---|---|
| `km-snow-w` / `km-snow-e` | `/Game/EnvKit/FX/NS_Env_KaerMorhenSnow` *(база `FreeParticle_SoftTofu`)* | `[-540, -180, 210]` и `[535, -160, 210]` | Косой горный снег (вектор ветра СЗ→ЮВ), `SpawnRate 5.0/s`, `≤ 44` частиц над тёмными склонами | `off` |
| `km-brazier-nw/ne` | `/Game/EnvKit/FX/NS_Env_KaerMorhenFire` *(база `Stylish_Fire_VFX`)* | `[-545, -140, 44]`, `[510, -345, 92]` | Слоистое ядро + языки пламени, встроенные PointLight отключены | `freeze` |
| `km-embers-nw/ne` | `/Game/EnvKit/FX/NS_Env_KaerMorhenEmbers` | `[-545, -140, 56]`, `[510, -345, 104]` | Редкие золотые искры вверх, `≤ 26` частиц | `off` |
| `km-chasm-mist-s` | `/Game/EnvKit/FX/NS_Env_KaerMorhenChasmMist` | `[0, 395, -45]` | Прохладная долинная дымка ниже южного обрыва, `opacity 0.22` | `off` |

### 5.2. `AnimMask` RGBA и покачивание пропсов (`anims` / `winds`)
- **`AnimMask` RGBA (`paste`):** `R` — синхронное мерцание жаровен, факелов ворот и восточного фонаря (`10–34%`); `G` — ветер горных елей и знамён Школы Волка (`ampPx 0.35 @ 0.22 Hz`, G7 `3–20%` в кронах, `≤ 0.1%` вне); `B` — дрейф тумана южного ущелья (`opacity 0.24`, `#1C2E46`); `A` — зоны спавна снега и искр.
- **Покачивание 3D-акторов:** `kaer-morhen-pendulum-rig` (медленное покачивание подвесов на ветру `1.8° @ 0.27 Hz`), `hanging-fortress-lantern` (`1.35° @ 0.41 Hz`), `wolf-school-banner` и кроны `alpine-snowy-spruce` (WPO `MPC_EnvScene`).

### 5.3. Эмбиент-аудио и музыка (`02-audio-design.md` §4.8)
- **Шина `Ambience`:** 60% по умолчанию, `-4 dB` в бою, `-10 dB` на паузе, выкл. в `-Bench` и `reducedMotion`.
- **Стерео-постель (`AMB-KMR-BED`, 90 с петля, `-38 LUFS`):** холодный свист высокогорного ветра в проломах каменных стен + мягкий шорох сухого снега по хвое и сланцу.
- **Точечные one-shots (ровно 3 слота, `-30 ± 3 LUFS`):**
  1. `AMB-KMR-BRAZIER` (панорама `-0.45 / +0.48`, интервал `16–38 с`): треск смолистых дров в жаровнях и лёгкий порыв пламени.
  2. `AMB-KMR-PENDULUM` (панорама `-0.60`, интервал `28–62 с`): тихий скрип обветренных балок подмостков и редкий глухой скрип цепей «Маятника» на ветру.
  3. `AMB-KMR-MOUNTAIN` (панорама `+0.30 / -0.35`, интервал `80–165 с`): далёкое эхо ворона или одиночного волчьего воя в Синих горах.
- **Запреты:** никаких лязгов клинков, звона доспехов и грохота обвалов камней в эмбиенте (конфликт с боевыми событиями).
- **Музыка:** тоника **A** (ля-минор / фригийский славянский дарк-фолк — сука/виолончель, лютня, рог); частотный вырез `> 6 kHz` для горного ветра и открытая середина `250–650 Hz` для резонанса камня. Материал шагов поля: `stone/snow`.

---

## §6. Полный набор пропсов (`props.json` — 38 пропсов)

| # | `key` | Название (RU) | Роль | Приоритет | `sizeM [w,d,h]` | `gameH` (UU) | Размещение | `trisMax` | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---:|---|---:|---|
| 1 | `keep-gatehouse-ruin` | Руины главного донжона и ворот | `backdrop` | P0 | `[12.0, 4.2, 7.2]` | 216 | `perimeter_n` | 32000 | `free_kitbash` |
| 2 | `watchtower-bastion-ne` | Разрушенная дозорная башня (СВ) | `backdrop` | P0 | `[4.8, 4.8, 7.8]` | 234 | `perimeter_n_e` | 28000 | `free_kitbash` |
| 3 | `crenellated-curtain-wall` | Зубчатая крепостная стена | `backdrop` | P0 | `[6.5, 1.8, 4.6]` | 138 | `perimeter_n_w` | 16000 | `free_kitbash` |
| 4 | `kaer-morhen-pendulum-rig` | Ведьмачий тренировочный «Маятник» | `animated` | P0 | `[4.2, 1.8, 3.6]` | 108 | `perimeter_w` | 9500 | `custom_tripo` |
| 5 | `kaer-morhen-armored-dummy` | Тренировочный манекен ведьмаков | `hero` | P0 | `[0.95, 0.85, 1.85]` | 55.5 | `plate-baked + perimeter_w` | 6500 | `free_kitbash` |
| 6 | `battlement-iron-brazier` | Кованая крепостная жаровня | `animated` | P0 | `[0.9, 0.9, 1.45]` | 43.5 | `perimeter_n_we` | 5200 | `free_direct` |
| 7 | `ruined-stone-staircase` | Обрушенная каменная лестница | `hero` | P0 | `[2.4, 4.2, 2.8]` | 84 | `perimeter_e_ne` | 12000 | `free_direct` |
| 8 | `alpine-snowy-spruce` | Заснеженная горная ель | `animated` | P0 | `[3.8, 3.8, 6.2]` | 186 | `perimeter_n_we` | 55000 | `free_direct` |
| 9 | `alpine-cliff-skirt-south` | Южный обрыв Синих гор (≤ 25 UU) | `backdrop` | P0 | `[14.0, 3.6, 0.72]` | 21.6 | `perimeter_s_near` | 18000 | `free_kitbash` |
| 10 | `witcher-weapon-rack` | Ведьмачья оружейная стойка | `hero` | P0 | `[1.8, 0.7, 1.5]` | 45 | `perimeter_n_w` | 6500 | `free_kitbash` |
| 11 | `wolf-school-banner` | Изодранное знамя Школы Волка | `animated` | P0 | `[1.0, 0.25, 2.8]` | 84 | `perimeter_n_e` | 4500 | `free_direct` |
| 12 | `wooden-repair-scaffold` | Обветшалые деревянные подмостки | `hero` | P0 | `[3.2, 1.4, 2.9]` | 87 | `perimeter_we` | 10000 | `free_kitbash` |
| 13 | `hanging-fortress-lantern` | Кованый крепостной фонарь на кронштейне | `animated` | P0 | `[0.45, 0.55, 0.95]` | 28.5 | `perimeter_n_e` | 4200 | `free_direct` |
| 14 | `collapsed-masonry-rubble` | Завал обрушенной каменной кладки | `dressing` | P0 | `[2.8, 2.2, 0.6]` | 18 | `perimeter_all_s_low` | 4000 | `free_kitbash` |
| 15 | `snowdrift-bank-low` | Ветровой снежный сугроб | `dressing` | P0 | `[3.5, 1.8, 0.5]` | 15 | `perimeter_all_s_low` | 2200 | `blender_procedural` |
| 16 | `leaning-timber-ladder` | Приставная деревянная лестница | `dressing` | P1 | `[0.65, 0.35, 3.2]` | 96 | `perimeter_we` | 3200 | `free_direct` |
| 17 | `fortress-supply-crates` | Крепостные деревянные ящики | `dressing` | P1 | `[0.95, 0.95, 0.85]` | 25.5 | `perimeter_n_we` | 3500 | `reuse_existing` |
| 18 | `fortress-oak-barrels` | Дубовые бочки припасов | `dressing` | P1 | `[0.75, 0.75, 0.95]` | 28.5 | `perimeter_n_w` | 3800 | `reuse_existing` |
| 19 | `wolf-school-medallion-relief` | Каменный барельеф Школы Волка | `hero` | P1 | `[1.3, 0.35, 1.3]` | 39 | `perimeter_n` | 8000 | `custom_tripo` |
| 20 | `alpine-granite-boulder` | Горный гранитный валун со снегом | `dressing` | P1 | `[2.2, 1.9, 1.4]` | 42 | `perimeter_n_we` | 3800 | `reuse_existing` |
| 21 | `alpine-pine-sapling` | Молодая горная сосна в снегу | `animated` | P1 | `[1.8, 1.8, 3.2]` | 96 | `perimeter_n_we` | 22000 | `free_direct` |
| 22 | `fallen-longsword-snow` | Брошенный ведьмачий меч в снегу | `dressing` | P1 | `[0.25, 1.35, 0.22]` | 6.6 | `plate-baked + perimeter_s_low` | 2800 | `free_direct` |
| 23 | `shattered-shield-snow` | Расколотый щит в сугробе | `dressing` | P1 | `[0.75, 1.1, 0.28]` | 8.4 | `perimeter_s_near` | 3000 | `free_direct` |
| 24 | `iron-bound-witcher-chest` | Окованный ведьмачий сундук | `dressing` | P1 | `[1.1, 0.65, 0.7]` | 21 | `perimeter_n_w` | 4200 | `free_direct` |
| 25 | `kaer-morhen-stone-sarcophagus` | Каменный монумент / надгробная плита | `hero` | P1 | `[2.2, 1.1, 0.95]` | 28.5 | `plate-baked + perimeter_w_sw` | 5000 | `blender_procedural` |
| 26 | `alchemy-potion-bench` | Верстак ведьмачьей алхимии | `hero` | P1 | `[1.8, 0.85, 1.05]` | 31.5 | `perimeter_n_w` | 6000 | `free_kitbash` |
| 27 | `blacksmith-grindstone-anvil` | Точильный камень и наковальня | `hero` | P1 | `[1.4, 0.9, 1.15]` | 34.5 | `perimeter_w` | 5200 | `free_kitbash` |
| 28 | `broken-timber-beams` | Обломки стропил и балок | `dressing` | P1 | `[2.8, 1.2, 0.45]` | 13.5 | `perimeter_we_s_low` | 2800 | `free_kitbash` |
| 29 | `wall-torch-sconce` | Настенный факел в железном кольце | `animated` | P1 | `[0.25, 0.35, 0.95]` | 28.5 | `perimeter_n_e` | 2400 | `free_kitbash` |
| 30 | `stone-fire-pit-courtyard` | Каменное кострище двора | `animated` | P1 | `[1.5, 1.5, 0.45]` | 13.5 | `perimeter_w_nw` | 3500 | `reuse_existing` |
| 31 | `chopped-firewood-stack` | Поленница с колуном | `dressing` | P1 | `[1.6, 0.9, 1.0]` | 30 | `perimeter_w_n` | 4000 | `free_kitbash` |
| 32 | `frost-rimed-ivy-vines` | Обледеневший плющ на кладке | `dressing` | P1 | `[2.2, 0.4, 3.0]` | 90 | `perimeter_n_e` | 4500 | `reuse_existing` |
| 33 | `iron-portcullis-grate` | Поднятая железная решётка ворот | `hero` | P1 | `[2.8, 0.35, 3.4]` | 102 | `perimeter_n` | 6500 | `reuse_existing` |
| 34 | `weathered-wooden-bench` | Скамья у кострища | `dressing` | P2 | `[1.9, 0.45, 0.5]` | 15 | `perimeter_w` | 2800 | `free_direct` |
| 35 | `dead-alpine-snag` | Сухостойная горная сосна | `dressing` | P2 | `[1.8, 1.4, 4.2]` | 126 | `perimeter_we` | 6000 | `reuse_existing` |
| 36 | `alpine-scree-frost-grass` | Осыпь и замёрзшая горная трава | `dressing` | P2 | `[1.6, 1.6, 0.38]` | 11.4 | `perimeter_all_s_low` | 2500 | `reuse_existing` |
| 37 | `weathered-supply-cart` | Занесённая снегом повозка припасов | `dressing` | P2 | `[1.8, 2.9, 1.4]` | 42 | `perimeter_nw` | 7500 | `free_direct` |
| 38 | `hanging-icicle-cluster` | Грозди сосулек на парапетах | `dressing` | P2 | `[1.8, 0.25, 0.7]` | 21 | `perimeter_n_we` | 2000 | `free_kitbash` |

---

## §7. Реалистичный сорсинг бесплатных 3D-ассетов (`sourcing.json`)

### 7.1. Проверенные живые кандидаты (проверка API 2026-12-04, `0` NoAI, `0` мультяшных)
- **Переиспользование проекта (Poly Haven из `mapkit_polyhaven.json` / P8 + AI-allowed Fab VFX):** `modular_fort_01`, `large_iron_gate`, `stone_fire_pit`, `wooden_crate_01/02`, `wooden_barrels_01`, `modular_wooden_pier`, `wooden_lantern_01`, `rock_face_01/02`, `coastal_cliff_01`, `boulder_01`, `rock_moss_set_01`, `rock_07/09`, `dead_tree_trunk`, `dead_tree_trunk_02`, `tree_stump_01`, `moss_01`, плюс `Stylish_Fire_VFX`, `FreeParticle_SoftTofu` (CC BY 4.0) и `Vine_Plants` (зимний перекрас).
- **Новые Poly Haven CC0 3D-модели (28 шт., `https://polyhaven.com/a/<slug>`):** `large_castle_door` (Tina), `fir_tree_01`, `pine_tree_01`, `fir_sapling_medium`, `fir_sapling`, `pine_sapling_medium` (Rob Tuytel, Rico Cilliers), `mountainside` (Dario Barresi, Rico Cilliers), `antique_estoc`, `kite_shield`, `wooden_axe` (Ulan Cabanilla), `wooden_ladder` (Miroslav Turura), `Lantern_01` (Rajil Jose Macatangay), `wine_barrel_01`, `treasure_chest`, `gothic_statue`, `lion_head`, `wooden_table_02`, `wine_bottles_01`, `brass_pot_02`, `decorative_book_set_01`, `wooden_bucket_01`, `cross_pein_hammer`, `painted_wooden_bench`, `wooden_stool_01`, `stone_01`, `bark_debris_01`, `grass_medium_01`, `sand_rocks_small_01`.
- **Выборочные Sketchfab CC0 / CC BY 4.0 (28 живых UID проверены на `isDownloadable=true`, отсутствие `noai`/`stylized`/`cartoon`/`toy`/`lowpoly`/`quixel`/`ai-generated`/`createdwithai`):**
  - *Замок, башни, лестница:* `2964776c3847493ba908fd192e071ca3` (*Medieval Castle*, UgurYksk, CC BY 4.0), `ce9132cc47f94190842f3ef4c8806f6c` (*Old Stone Gate*, magann, CC BY 4.0), `34b6ec56138540ae9a88d3b1462156cc` (*Two Medieval Towers*, Sereib, CC BY 4.0), `6c55700635b4472f822b3772fa5e9c24` (*Monastery Wall Round Scan*, perz_scans, CC BY 4.0), `53227ffa850443d5ad7cbba531b4ab81` (*Ruins on The Law*, mgv, CC BY 4.0), `85070a596e1a470597ccc06cbfb0780e` (*Bebristsikhe fortress*, mgv, CC BY 4.0), `53e52c0fa88a4aa58ad86db4c569c96b` (*Stone_Stair_Case*, GetDeadEntertainment, CC BY 4.0).
  - *Ведьмачий двор и оружие:* `26c969d18cf744e093af42c471cff802` (*Training Dummy*, HoruSpark, CC BY 4.0), `fb33049c7eb948a8ba5ce7a33603b902` (*Medieval Training Grounds*, heathermichno, CC BY 4.0), `4d21d95edce2459b828157a643bc5bd6` (*Weapons Rack with Swords*, matthewbenjamin, CC BY 4.0), `bde0f0351bf443f6bed68aeff84b4129` (*Zweihander*, siesta, CC BY 4.0), `b2662f2666a844e8a1bd0e7c4a7672d8` (*Chevalier Sword*, rubenve, CC BY 4.0), `d5189211a1d348b0a9d7ddc052a22989` (*Silver Bladed weapons*, Peter.Nox, CC BY 4.0), `b98b8f64d935415aab0fe9b70074511f` (*Medieval Shield*, CGArtem, CC BY 4.0).
  - *Огонь, фонари, подмостки, знамёна, природа:* `1e1d14f791dc4196acc413f4a727b759` (*Brazier*, Gatturnart, CC BY 4.0), `245e6518af84492094b1db975fdc239f` (*Medieval Brazier*, AspectStudio, CC BY 4.0), `de6d3cb59d0e4ef99103523ae22fbd88` (*Free Wooden Scaffolding Set*, Just8, CC BY 4.0), `fccedd90e6f54e6398e2746fbc0e492e` (*Iron Chain*, mrkamyar, CC BY 4.0), `0a87672db9ef4059ae559d25f199baf2` (*Medieval banner*, ejtam, CC BY 4.0), `81ce658d58494768b98a31e9bf1157d3` (*Renaissance Hanging Banner*, sunboxgames, CC BY 4.0), `1f013f11a5e6499f8285e770adf0e1c5` (*Conifer Tree*, Sereib, CC BY 4.0), `5e818740606642c0885b32bda78cd479` (*Old Wooden Ladder*, CurlyFryWhy, CC BY 4.0), `f688f86a0fd346c18a66f582fe0629d8` (*Medieval Era Chest*, Geeky_kek, CC BY 4.0), `62ccabc4e78b4822ac8c5af74fe9c66a` (*Modular Dungeon Props*, just_polygons, CC BY 4.0), `25ed218f52a14c56b32eb65bdd67ed73` (*Wood-Stack*, kevs_studio, CC BY 4.0), `c4ee19920e9b45aaa6ebe37839b1ad2a` (*Medieval wooden cart*, rakutin, CC BY 4.0), `40d064c5b6a44eb395f56c5594e45ef9` (*Wooden cart*, DZs, CC BY 4.0), `933b3c2ee51c48bb958d06655d1ff8bd` (*Ice Glacier*, gwenchana3, CC BY 4.0).
- **Шортлист Custom / Tripo (строго 2–3 лорных объекта, с 0-кредитным fallback):** `kaer-morhen-pendulum-rig`, `wolf-school-medallion-relief` (плюс опциональный hero-полиш `kaer-morhen-armored-dummy`).
- **Pre-import гейт:** перед скачиванием любой Sketchfab-модели повторно проверить `/v3/models/<uid>` (отсутствие `noai` в `tags`/описании) и внести CC-BY атрибуцию в `CREDITS-fab.md`. `Megaplant_Library`, `StyleHex_Studio` и Quixel строго исключены.

---

## §8. Интеграция в UE5, черновик `S08ArtBoardProfiles.json` и чек-лист QA

### 8.1. Черновик `S08ArtBoardProfiles.json` (не применяется в этом проходе)
```json
{
  "lightProfiles_draft": {
    "kaer-morhen-twilight": {
      "source": "Kaer Morhen mountain witcher fortress at winter twilight (Marmoreal-grade PBR): cold alpine moon key [-55,30,0] 3.5 lux + sky 2.9 + alpine-moon-pool 240 cd + 5 outer shadowless practical lights (4 warm braziers/gatehouse/lantern + 1 cold west crag rim) = 6/6 budget.",
      "units": { "point": "candelas", "directional": "lux" },
      "directional": {
        "name": "key",
        "posUU": [-350, -150, 600],
        "rotation": [-55, 30, 0],
        "intensity": 3.5,
        "colorLinear": [0.58, 0.72, 0.98],
        "castShadows": true,
        "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
      },
      "sky": { "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome", "lowerHemisphereIsBlack": false, "intensity": 2.9, "colorLinear": [0.56, 0.70, 1.0] },
      "fog": { "colorLinear": [0.16, 0.24, 0.39], "density": 0.27, "heightFalloff": 0.22, "heightZ": -320, "startDistanceUU": 2880, "endDistanceUU": 6200, "maxOpacity": 0.88 },
      "mapGrade": { "nightEV": -0.32, "nightSaturation": 0.80, "lift": 1.46, "nightTintLinear": [0.96, 1.0, 1.05], "maskSaturation": 1.40, "liftSaturation": 1.24, "maskInverseTintLinear": [1.02, 0.99, 0.93] },
      "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
      "heroLight": {
        "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
        "key": { "lux": 6.0, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.44, "contactShadowLength": 0.1 },
        "rim": { "lux": 3.0, "colorSrgb": "#A8CEFF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.82 },
        "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
      },
      "points": [{ "name": "alpine-moon-pool", "role": "cool", "at": [0.0, 0.0, 750], "intensity": 240, "radiusUU": 1250, "colorLinear": [0.78, 0.88, 1.0] }]
    }
  },
  "board_draft": {
    "id": "kaer-morhen-authored",
    "label": "Kaer Morhen (The Witcher: Steel & Silver) - 32 spaces / 8 zones / 13 one-way arrows",
    "fixture": "backend/prisma/fixtures/boards/kaer-morhen.topology.json",
    "surface": "map-image",
    "light": "kaer-morhen-twilight",
    "k1DistanceMul": 1.25,
    "zoneIconSrgb": {
      "green": "#53703E", "blue-light": "#BFC9D5", "blue-medium": "#71A0B2", "blue-dark": "#4959A4",
      "violet": "#896083", "gray": "#6B6D6A", "brown-light": "#AE9C5E", "brown-dark": "#B8733E"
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
- [ ] Скомпилирована `kaer-morhen.topology.json` (32 клетки, 8 зон, 4 старта, 13 `oneWay` рёбер с корректной смежностью и исключением для Large figures).
- [ ] `T_KaerMorhen_Map_BC_4K` без логотипов ЮЗ/ЮВ; 13 односторонних стрелок читаются на K1 (`ΔL* ≥ 30`).
- [ ] `layout_check.py`: 0 пропсов/VFX внутри `|X| ≤ 471.67, |Y| ≤ 314.67`, южная полоса строго `≤ 25 UU`, зазор до всех 32 клеток `≥ 4 px`, 0 теней ключа на клетках.
- [ ] Свет и гейты (`-Bench` K1 / K2×1.6 / K2×2.5): `1 Directional + 6 Point MAX`, `EV100 = 2.05`, `T1/G5 ΔE76 ≥ 23.2` (вкл. `blue-light↔blue-medium`), `T2 ΔL* ≥ 30`, `D3 ≤ 0.5%` (снег и `blue-light` без клиппинга), `T3/D4 D4edge ≥ 1.15`, `T4 ≥ 0.8`, `T5 ≤ 6 px`, GPU K1 `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), env tris `≤ 450k`.
