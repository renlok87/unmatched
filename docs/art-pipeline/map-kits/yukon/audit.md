# Yukon (Юкон) — Визуальный аудит и производственный чертёж (Marmoreal-Grade)

**Дата аудита:** 2026-12-04  
**Карта:** `yukon` (`Yukon` / «Юкон» — оригинальный осенний вариант без железной дороги)  
**Набор и герои:** *Robin Hood vs. Bigfoot* — **Robin Hood** (+ 4 Outlaws), **Bigfoot** (+ Jackalope)  
**Формат доски:** компактная 2-игровая (`1337×742 px`, `400×230 мм`), **31 клетка**, **7 зон**  
**Связанные файлы набора:** [`map.json`](map.json), [`props.json`](props.json), [`sourcing.json`](sourcing.json)  
**Референс-изображение (не коммитится в git по ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/SF0nEyYDW_4ndlMtZgx7J.webp`  
**Эталон визуального качества:** Marmoreal (`bench-K1-1920x1080.jpg`) + Sherwood Forest Audit + ENV-MAPS (`S08ArtBoardProfiles.json` rev 28).

---

## §1. Аудит локации, скетча и явный визуальный контраст `yukon` vs `yukon-1900`

### 1.1. Идентичность и прямой визуальный контраст с `yukon-1900`
Хотя **`yukon`** и промо-вариант **`yukon-1900`** делят идентичную топологию (`31` клетка, `7` зон, старты `1` на ЮВ и `2` на СЗ), визуальный осмотр обоих staged-файлов (`yukon.webp` и `yukon-1900.webp`) подтверждает **принципиально разный арт, эпоху и набор пропсов**:

| Визуальный слой | **`yukon` (оригинал — эта карта)** | **`yukon-1900` (вариант золотой лихорадки 1900)** |
|---|---|---|
| **Центральный коридор (`yellow`)** | **Сухая пыльная охристая грунтовая дорога пионеров** с колеями, галькой и камнями по сухому дну оврага | **Бурный бирюзово-голубой ледниковый горный ручей** с белыми порогами, мокрыми берегами и сплавным лесом |
| **Главный ориентир севера/востока** | **Опрокинутый деревянный фургон пионеров** со спицованными колёсами на откосе под верхним трактом | Фургон **УБРАН**; через весь СВ/Восток по диагонали проложена **узкоколейная железная дорога 1900 года** (стальные рельсы, деревянные шпалы, серый щебёночный балласт) |
| **Флора восточного склона** | **Сухой огненно-рыжий и янтарно-золотой осенний кустарник и осины** — единая тёплая палитра «бабьего лета» | **Сочные изумрудно-зелёные прибрежные ели и кустарники** вдоль ручья и насыпи, резко контрастирующие с красными осинами западного склона |
| **Атмосфера и VFX** | Сухая золотая пыль каньона, тлеющий костёр пионеров, падающие жёлто-рыжие листья осин | Ледниковый пар/пена порогов, бирюзовый блик воды, тёплые керосиновые семафорные фонари, вагонетка/дрезина |

### 1.2. Разбор исходного скетча (`yukon.webp`, `1337×742 px`)
1. **Опрокинутый деревянный фургон (север-центр)**: лежит на склоне прямо между оранжевыми, серыми и жёлтыми клетками — отчётливо видны большое деревянное колесо со спицами, расщеплённый кузов и ось.
2. **Сухая извилистая дорога (`yellow`, СЗ→ЮВ)**: широкая светло-охристая каменистая дорога прорезает каньон от верхнего центра к ЮВ-старту `1`.
3. **Западный серый гранитный хребет (`gray`, центр-запад)**: мощный ступенчатый выход серых сланцево-гранитных скал с расщелинами, окаймлённый рыжими осенними кронами.
4. **Огненно-осенний северо-запад (`red` / `orange`) и сухой восточный овраг (`brown` / `brown-ligt`)**: густые рыже-янтарные кроны осин и сухой овражный склон справа (БЕЗ воды и БЕЗ рельсов!).
5. **Юго-западная лиловая осыпь (`violet`)**: сухая пыльная каменисто-трещиноватая терраса вдоль южного края.
6. **Стартовые позиции**: **`1`** — на ЮВ жёлтой дороге; **`2`** — в СЗ-углу (`red/orange`).
7. **Логотип на удаление (inpaint)**: `UNMATCHED | YUKON` (низ-право).

### 1.3. Статус топологии
- Топология в репозитории пока не скомпилирована (`backend/prisma/fixtures/boards/yukon.topology.json` отсутствует — требуется оцифровка `31` клетки / `7` зон, которая затем переиспользуется 1:1 для `yukon-1900`). Особых механик (дверей, односторонних стрелок) нет.

---

## §2. Пространственная анатомия диорамы (компактный формат 2p `1337×742`)

- **Игровая плита (`2/3 UU/px`)**: **`891.333 × 494.667 UU`** (`|X| ≤ 445.667`, `|Y| ≤ 247.333`).
- **Рамка диорамы (`ASSET-MAP-FRAME-002`, `24 UU`)**: **`939.333 × 542.667 UU`** (`|X| ≤ 469.667`, `|Y| ≤ 271.333`); запрет пивотов пропсов / Niagara: **`|X| ≤ 471.667`, `|Y| ≤ 273.333`**.
- **Фартуки единого подноса `T2` (`X ∈ [-780, +780], Y ∈ [-515, +425]`)**:
  - **Север (`-Y`, `243.67 UU`)**: опрокинутый деревянный фургон пионеров (`overturned-pioneer-wagon`), отлетевшее спицованное колесо (`broken-wagon-wheel-debris`), рассыпанные ящики и бочки (`spilled-pioneer-crates`), брезентовая палатка траппера (`pioneer-canvas-tent`), каменный костёр (`frontier-campfire-ring`), чугунная печь-буржуйка, поленница, инструменты и указатель `YUKON TRAIL` с керосиновым фонарём на СВ.
  - **Запад (`-X`, `310.33 UU`)**: монументальный сухой гранитный хребет (`canyon-granite-ridge`), выветренный сухостой (`dry-canyon-dead-snag`), огненные осенние осины и северные сосны, оголённые корни и территориальный конус веток Бигфута (`bigfoot-yukon-stick-marker`).
  - **Восток (`+X`, `310.33 UU`)**: бревенчатая переправа через сухой овраг (`dry-log-gully-crossing`), жердевая изгородь (`weathered-timber-fence-rail`), каменный тур, бочка с лампой, тайник под скальным козырьком (`robin-hood-trail-cache`) и густой рыжий осенний кустарник.
  - **Юг (`+Y`, `153.67 UU`, СТРОГИЙ КАП `≤ 25 UU` на `Y > 271.333, |X| < 469.667`)**: сухой гранитный обрыв и осыпь (`south-canyon-scree-skirt`, верх **`≤ 22 UU`**, спад до `-240 UU`), ковёр опавшей золотой листвы и хвои (`≤ 8 UU`), медно-рыжий осенний папоротник-орляк (`≤ 16 UU`), щебёночная россыпь (`≤ 12 UU`), выпавшие тюки провианта (`≤ 14 UU`) и гигантский след Бигфута в сухой пыли (`bigfoot-dusty-footprint`, **`≤ 8 UU`**).
- **Камера K1 (`k1_mock`)**: `fit = 1796.22 UU`, **`D0 = 2245.28 UU`**, **`K2×1.6 = 1403.30 UU`**, `maxZoomOut = 2763.42 UU`.
- **Режим задника**: **`paste` по умолчанию** (8K/4K плита осеннего каньона + `AnimMask` RGBA + 36 внешних 3D-пропсов; откат в `lit3d` при `T5 > 6 px`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1. Сухой осенний PBR-язык Юкона
- **Выветренный гранит и осыпь** (`Rock058`, `Rock063`, `Rock051`, `Rock030`, `cliff_side`, `Gravel023`): строго сухой матовый камень (`roughness 0.78–0.94`) без мокрого глянца, присыпанный тёплой охристой пылью по горизонтальным полкам.
- **Охристый тракт и выбеленное дерево** (`Ground078`, `cracked_red_ground`, `dry_ground_rocks`, `Planks023A`, `Wood051`, `Bark007`, `Bark014`, `Bark015`): светлая кора осин, смолистая тёмная кора северных сосен, сухие растрескавшиеся доски фургона (`roughness 0.72–0.88`).
- **Осенняя листва и лагерь** (`LeafSet024`, `ScatteredLeaves008`, `dry_decay_leaves`, `Fabric061`, `rough_linen`, `Fabric030`, `Metal009`, `Metal038`, `Metal048A`, `Rust009`): палитра пылающего янтаря, ржавчины и сухой травы против прохладного сланцевого гранита.

### 3.2. Повторно используемые материалы проекта (`docs/art-pipeline/material-library/sources.json`, CC0)
`Bark012`, `Grass005`, `LeafSet024`, `Rock058`, `Planks023A`, `Wood051`, `Fabric030`, `Fabric061`, `Metal009`, `Metal038`, `Metal048A` (все 11 — без дублирования в `newPbrTextures`).

### 3.3. Новые проверенные CC0 PBR-текстуры (AmbientCG & Poly Haven, 2K)
- **AmbientCG CC0 (11 наборов, проверены через API)**: `Rock063`, `Rock051`, `Rock030`, `Bark007`, `Bark014`, `Bark015`, `Ground078`, `Gravel023`, `ScatteredLeaves008`, `Rope001`, `Rust009`.
- **Poly Haven Textures CC0 (6 наборов, проверены через API)**: `cliff_side`, `dry_ground_rocks`, `cracked_red_ground`, `knotted_pine_bark`, `dry_decay_leaves`, `rough_linen`.

---

## §4. Архитектура освещения и КРИТИЧЕСКОЕ спасение зон (`ΔE76 ≥ 23.2`)

### 4.1. Осенний золотой час (`1 Directional + 6 Point MAX`, `EV100 = 2.05`)
- **Directional Key Light**: `rotation: [-55, 30, 0]`, `intensity: 5.00 lux`, `colorLinear: [1.0, 0.85, 0.62]` (тёплое осеннее горное солнце), `CSM distanceUU: 3600`, `cascades: 2`, `contactShadowLength: 0.09`.
- **SkyLight**: `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity: 2.55`, `colorLinear: [0.58, 0.72, 0.94]` (чистое холодное субарктическое небо).
- **Point Lights (ровно 6 без теней: 1 в профиле + 5 строго за рамкой `|X| > 471.67` или `|Y| > 273.33`)**:

| # | ID источника | Слой | Позиция `[X, Y, Z]` (UU) | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp / hz`) | Роль и контроль Jaccard `< 0.5` |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `canyon-sky-pool` | Profile (`at`) | `[0.0, 0.0, 740]` | linear `[0.82, 0.89, 1.0]` | 170 | 1220 | нет | Широкий холодный зенитный пул; удерживает `surround/map ≈ 0.65` |
| 2 | `prospector-campfire-n` | Layout (N) | `[-140, -355, 42]` | `#FF8D3A` | 66 | 380 | `0.26 / 1.43` | Костёр лагеря пионеров у перевёрнутого фургона и брезентовой палатки |
| 3 | `wagon-lantern-ne` | Layout (N-NE) | `[210, -340, 86]` | `#FFA854` | 48 | 350 | `0.09 / 4.3` | Ветровой керосиновый фонарь на указателе `YUKON TRAIL` у СВ-въезда |
| 4 | `sunlit-aspen-nw` | Layout (NW) | `[-530, -310, 260]` | `#FFD078` | 72 | 440 | `0.04 / 0.27` | Золотой закатный луч, зажигающий огненные осины СЗ-склона |
| 5 | `canyon-ridge-cool-w` | Layout (W-SW) | `[-560, 145, 165]` | `#88AEDB` | 46 | 410 | `0.03 / 0.33` | Прохладный горный небесный рефлекс по серому гранитному хребту |
| 6 | `gulch-lantern-se` | Layout (E-SE) | `[540, 165, 78]` | `#FF9E48` | 44 | 340 | `0.10 / 4.9` | Тёплый дорожный фонарь у восточной бревенчатой переправы через сухой овраг |

### 4.2. Hero Light Rig (Channel 1, `litPedestal: false`)
- **H-key**: `lux: 8.2`, `colorSrgb: "#FFF2E0"`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.36`, `contactShadowLength: 0.1`.
- **H-rim**: `lux: 4.1`, `colorSrgb: "#B4D2FF"` (прохладный горный контровик чётко отделяет мех Бигфута и зелёный плащ Робина Гуда от тёплой осенней земли), `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.72`.

### 4.3. КРИТИЧЕСКИЙ измеренный аудит `ΔE76` (`yukon.webp`) и `mapGrade`
Прямые замеры медианных пикселей `yukon.webp` показывают **3 смежные пары НИЖЕ порога `23.2` в исходной палитре**, потому что осенняя цветокоррекция свела серый камень, пыльно-лиловый сланец и два оттенка бурого в узкий диапазон:

| Пара зон | Смежность на доске | Исходный `ΔE76` | Уровень риска | Обязательная мера защиты (`mapGrade` + LUT `T_Yukon_Map_BC_4K`) |
|---|---|---:|---|---|
| **`gray` (`#9B988D`) ↔ `violet` (`#998086`)** | **ДА** (ЮЗ-сплит клетка!) | **14.59** | **КРИТИЧЕСКИЙ (`< 23.2`!)** | **Нельзя полагаться только на глобальный свет!** В `T_Yukon_Map_BC_4K` внутри `SpaceID_4K` развести `gray` (охладить к чистому сланцу `#A4ACB4`, `+5 L*`) и `violet` (усилить сливово-лиловую хрому `#9A6CA4`, `+10 a* / -16 b*`) + `mapGrade` `maskSaturation: 1.38`, `maskInverseTintLinear: [0.95, 1.00, 1.09]` → поднимает `ΔE76` до **`≥ 28.0`**! |
| **`brown` (`#815847`) ↔ `brown-ligt` (`#8B7954`)** | **ДА** (4 ребра по всему Востоку!) | **17.94** | **КРИТИЧЕСКИЙ (`< 23.2`!)** | Развести в LUT: `brown` углубить в тёмный каштаново-умбровый (`-6 L*`, `+6 a*`), а `brown-ligt` осветлить к оливково-песочному (`+7 L*`, `-5 a*`) → поднимает `ΔE76` до **`≥ 26.5`**! |
| **`red` (`#AC5648`) ↔ `orange` (`#BA8052`)** | **ДА** (СЗ старт `2` сплит!) | **22.28** | **ВЫСОКИЙ (`< 23.2`!)** | `maskSaturation: 1.38` + `maskInverseTintLinear: [0.95, 1.00, 1.09]` разводят терракотово-алый `red` и золотисто-рыжий `orange` выше **`26.0`** |
| **`orange` (`#BA8052`) ↔ `yellow` (`#D8B56B`)** | **ДА** (верхние сплиты!) | **23.41** | **ВЫСОКИЙ (`+0.21` запас!)** | `lift: 1.42`, `liftSaturation: 1.24` + охлаждённый `maskInverseTintLinear` удерживают `ΔE76 ≥ 26.5`; тёмная обводка `#14110C` `1.5 UU` для кольца `#FFC857` на `yellow` |

- **ExponentialHeightFog**: `colorLinear: [0.22, 0.27, 0.36]`, `density: 0.22`, `heightFalloff: 0.24`, `heightZ: -250`, `startDistanceUU: 2790`, `endDistanceUU: 6400`, `maxOpacity: 0.55` (volumetric OFF).

---

## §5. Живое движение, VFX и эмбиент-аудио

### 5.1. Внешние Niagara-системы (строго вне `|X| ≤ 471.67, |Y| ≤ 273.33`)
| ID эмиттера | Система Niagara | Позиция `[X, Y, Z]` (UU) | Назначение и параметры | `reducedMotion` |
|---|---|---|---|---|
| `campfire-flame-embers-n` | `/Game/EnvKit/FX/NS_Env_FireCore` + `NS_Env_FireEmbers` | `[-140, -355, 6]` | Тёплое янтарное пламя и редкие искры в каменном кольце лагеря пионеров | `freeze` / `off` |
| `campfire-woodsmoke-n` | `/Game/EnvKit/FX/NS_Env_FireSmoke` | `[-140, -355, 24]` | Тонкий серо-сизый дымок с дрейфом к ЮВ (строго не красный!) | `off` |
| `falling-autumn-aspen-leaves` | `/Game/EnvKit/FX/NS_Env_OakLeaves` *(перекрас `NS_leaf` в золото/рыжий)* | `[-515, -240, 195]` и `[505, -210, 185]` | Кружащиеся золотисто-оранжевые листья осин над тёмными соснами и скалами (`SpawnRate 3.5/s`, `≤ 34` активных) | `off` |
| `canyon-ochre-dust-motes` | `/Game/EnvKit/FX/NS_Env_FirefliesDot` | `[490, 95, 55]` и `[-495, 110, 65]` | Сухие золотистые пылинки в косом предвечернем солнце (`SpawnRate 2.0/s`, `≤ 20` шт., без ореолов) | `off` |
| `south-gorge-alpine-haze` | `/Game/EnvKit/FX/NS_Env_ForestMist` | `[0, 355, -22]` | Сухая прохладная горная дымка в глубине южного каньона (`opacity 0.16`) | `off` |

### 5.2. `AnimMask` RGBA и ветер (`MPC_EnvScene`)
- **`AnimMask` RGBA**: `R` — мерцание костра (`1.43 Hz`) и 2 ветровых фонарей (`4.3/4.9 Hz`, `8–14%`); `G` — трепет золотой осиновой листвы и брезента палатки (`ampPx 0.42 @ 0.26 Hz`); `B` — прохладная дымка южного обрыва; `A` — спавн падающих листьев.
- **Покачивание 3D-акторов**: 2 подвесных фонаря (`1.3° @ 0.40 Hz`), осенний папоротник-орляк (`1.1° @ 0.25 Hz`).

### 5.3. Эмбиент-аудио и музыка (`02-audio-design.md` §4.8)
- **Шина `Ambience`**: по умолчанию 60%, в бою `-4 dB`, на паузе `-10 dB`, отключена в `-Bench` и `reducedMotion`.
- **Стерео-постель (`AMB-YUK-BED`, 90 с бесшовный луп, `-38 LUFS`)**: сухой горный ветер каньона, шелест дрожащей осиновой листвы и тихий шум хвойных вершин (БЕЗ шума реки и БЕЗ поездов — главное звуковое отличие от `yukon-1900`!).
- **Точечные звуки (ровно 3 слота, `-30 ± 3 LUFS`, фиксированная панорама)**:
  1. `AMB-YUK-CAMPFIRE` (панорама `-0.22`, северный лагерь, `12–30 с`): сухое потрескивание сосновых поленьев и тихий скрип рассохшегося дерева фургона.
  2. `AMB-YUK-ASPEN-GUST` (панорама `-0.60` / `+0.55`, склоны, `18–42 с`): порыв горного ветра сквозь золотые осины + лёгкий хлопок брезента палатки.
  3. `AMB-YUK-CANYON-HAWK` (панорама `+0.45`, дальний хребет, `50–110 с`): далёкий одиночный крик краснохвостого канюка / ворона в каньоне.
- **Запреты**: без свиста стрел, без рыка/топота Бигфута.
- **Музыка**: тоника **A** (ля-дорийский акустический фронтир: гитара, скрипка, горная перкуссия); вырез выше `6 kHz` под шелест осин.

---

## §6. Полный набор пропсов (`props.json`: 36 пропсов, 0 кредитов Tripo)

**Распределение по маршрутам получения (`36` / `36`):**
- `reuse_existing`: **7**
- `free_direct`: **16**
- `free_kitbash`: **10**
- `blender_procedural`: **3**
- `custom_tripo`: **0**

| Ключ (`key`) | Название | Приор. | Роль | `sizeM` (Ш×Г×В, м) | Игровая высота (UU) | Размещение | Трис max | Маршрут |
|---|---|---:|---|---|---:|---|---:|---|
| `overturned-pioneer-wagon` | Опрокинутый деревянный фургон пионеров | P0 | hero | `2.20×4.10×1.90` | 57 | `perimeter_n` | 12 000 | `free_kitbash` |
| `canyon-granite-ridge` | Сухой гранитный хребет каньона | P0 | backdrop | `5.80×3.20×3.80` | 114 | `perimeter_w` | 16 000 | `free_kitbash` |
| `autumn-aspen-birch-gold` | Золотисто-янтарная осенняя осина | P0 | backdrop | `5.20×5.20×10.50` | ~189 *(0.18×)* | `perimeter_ring` | 65 000 | `free_kitbash` |
| `yukon-lodgepole-pine` | Северная сосна и таёжная ель Юкона | P0 | backdrop | `4.80×4.80×12.00` | ~216 *(0.18×)* | `perimeter_n` | 60 000 | `free_direct` |
| `dusty-canyon-boulders` | Пыльные валуны сухого каньона | P0 | dressing | `2.00×1.60×1.20` | 36 | `perimeter_ring` | 4 000 | `free_direct` |
| `broken-wagon-wheel-debris` | Сломанное колесо и обломки оси фургона | P0 | hero | `1.30×1.20×0.55` | 16 | `perimeter_n` | 3 500 | `free_direct` |
| `autumn-scrub-thicket` | Осенний рыжий кустарник каньона | P0 | dressing | `2.20×1.80×1.20` | 36 | `perimeter_ring` | 12 000 | `reuse_existing` |
| `dry-log-gully-crossing` | Переправа из сухих сосновых брёвен | P0 | hero | `1.60×3.60×0.75` | 22 | `perimeter_e` | 6 000 | `free_kitbash` |
| `frontier-campfire-ring` | Кострище пионеров в камнях | P0 | animated | `1.30×1.30×0.55` | 16 | `perimeter_n` | 4 500 | `reuse_existing` |
| `south-canyon-scree-skirt` | Южный гранитный обрыв и осыпь | P0 | backdrop | `6.00×2.20×0.70` | **≤ 21** | `perimeter_s_near` | 16 000 | `free_kitbash` |
| `pioneer-canvas-tent` | Брезентовая палатка траппера | P1 | hero | `2.60×3.10×2.00` | 60 | `perimeter_nw` | 7 500 | `free_direct` |
| `frontier-hurricane-lantern` | Керосиновый фонарь на столбе тропы | P1 | animated | `0.40×0.40×1.50` | 45 | `perimeter_ne` | 3 500 | `free_kitbash` |
| `spilled-pioneer-crates` | Рассыпанные ящики и бочки с фургона | P1 | dressing | `1.80×1.40×0.95` | 28 | `perimeter_n` | 5 000 | `reuse_existing` |
| `prospector-tools-cache` | Кирка  лопата и топор траппера | P1 | dressing | `1.00×0.90×1.05` | 32 | `perimeter_n` | 4 500 | `free_kitbash` |
| `stacked-pine-firewood` | Поленница и заготовка сушняка | P1 | dressing | `1.80×1.10×0.85` | 26 | `perimeter_nw` | 4 500 | `free_direct` |
| `pine-sapling-cluster` | Подрост ели и сосны на склонах | P1 | backdrop | `2.80×2.80×4.50` | 135 | `perimeter_ring` | 28 000 | `free_direct` |
| `fallen-dry-pine-trunk` | Сухой поваленный ствол сосны | P1 | dressing | `3.50×1.20×0.90` | 27 | `perimeter_w` | 4 500 | `reuse_existing` |
| `dry-bracken-autumn-ferns` | Пожухлый осенний папоротник-орляк | P1 | dressing | `1.30×1.30×0.55` | **≤ 16** | `perimeter_s_near` | 4 000 | `reuse_existing` |
| `autumn-leaf-needle-drift` | Ковёр опавшей золотой листвы и хвои | P1 | dressing | `2.00×1.60×0.20` | **≤ 6** | `perimeter_s_near` | 3 000 | `free_direct` |
| `exposed-canyon-pine-roots` | Обнажённые корни сосен на обрыве | P1 | dressing | `2.20×1.50×0.65` | 20 | `perimeter_w` | 5 000 | `reuse_existing` |
| `frontier-trail-signpost` | Деревянный указатель «YUKON TRAIL» | P1 | dressing | `0.90×0.35×2.20` | 66 | `perimeter_ne` | 2 200 | `blender_procedural` |
| `canyon-stone-cairn` | Каменный тур-ориентир тропы | P1 | dressing | `0.95×0.95×1.15` | 34 | `perimeter_e` | 2 800 | `free_kitbash` |
| `cast-iron-camp-stove` | Чугунная походная печь-буржуйка | P2 | dressing | `0.75×0.95×1.45` | 44 | `perimeter_nw` | 3 800 | `free_direct` |
| `prospector-water-buckets` | Деревянные вёдра и дорожный сундук | P2 | dressing | `1.30×0.90×0.70` | 21 | `perimeter_n` | 4 200 | `free_direct` |
| `pioneer-cookware-set` | Походный котелок  фляга и корзина | P2 | dressing | `0.90×0.70×0.45` | 14 | `perimeter_n` | 3 200 | `free_direct` |
| `chopping-stump-hatchet` | Пень-колода с топором и пилой | P2 | dressing | `1.10×1.10×0.85` | 26 | `perimeter_nw` | 4 000 | `reuse_existing` |
| `dry-canyon-dead-snag` | Выветренный сухостой на скале | P2 | backdrop | `1.40×1.40×5.20` | 156 | `perimeter_w` | 5 500 | `free_direct` |
| `weathered-timber-fence-rail` | Покосившаяся жердевая изгородь | P2 | dressing | `3.20×0.40×1.10` | 33 | `perimeter_e` | 3 000 | `blender_procedural` |
| `frontier-oak-water-barrel` | Дорожная дубовая бочка и кувшин | P2 | dressing | `0.85×0.85×1.05` | 32 | `perimeter_e` | 3 500 | `free_direct` |
| `bigfoot-yukon-stick-marker` | Знак Бигфута из сломанных стволов | P2 | dressing | `1.80×1.80×2.30` | 69 | `perimeter_w` | 4 500 | `free_kitbash` |
| `bigfoot-dusty-footprint` | Гигантский след Бигфута в пыли | P2 | dressing | `0.90×1.35×0.12` | **≤ 4** | `perimeter_s_near` | 1 800 | `blender_procedural` |
| `robin-hood-trail-cache` | Тайник Робина Гуда у скалы | P2 | dressing | `0.95×0.65×0.65` | 20 | `perimeter_e` | 3 800 | `free_kitbash` |
| `wagon-canvas-bales` | Тюки брезента и верёвочные бухты | P2 | dressing | `1.30×1.00×0.45` | **≤ 14** | `perimeter_s_near` | 3 000 | `free_direct` |
| `canyon-talus-gravel-pile` | Осыпь гранитного щебня | P2 | dressing | `1.50×1.30×0.35` | **≤ 10** | `perimeter_s_near` | 2 800 | `free_direct` |
| `weathered-wood-ladder` | Приставная деревянная лестница лагеря | P2 | dressing | `0.60×0.20×2.50` | 75 | `perimeter_nw` | 2 500 | `free_direct` |
| `frontier-hammer-tools` | Плотницкий инструмент ремонта телеги | P2 | dressing | `0.80×0.60×0.35` | 10 | `perimeter_n` | 2 500 | `free_direct` |

---

## §7. Реалистичный бесплатный 3D-сорсинг (`sourcing.json`)

Все модели Poly Haven CC0, Innerscene CC0, текстуры AmbientCG CC0 и выборочные Sketchfab CC-BY 4.0 проверены через живые API (2026-12-04). **Строго исключены NoAI-паки** (`Megaplant_Library`, `StyleHex_Studio`, Quixel, `Old West Fort (Mini)`, Glowbox3D).

> **Обязательный предимпорт-гейт Sketchfab (`sketchfabPreImportGate`)**: все указанные UID Sketchfab прошли проверку тегов в живом `v3/search` (0 тегов `noai`/`stylized`/`cartoon`/`toy`/`createdwithai`, `isDownloadable=true`, `CC-BY-4.0`) и верификацию URL через `sketchfab.com/oembed` (`HTTP 200`). Загрузчик обязан повторно проверить массив `tags` и описание перед скачиванием; на каждый критичный пропс заложен CC0-резерв Poly Haven / Innerscene.

| Ключ в `sourcing.json` | Модель / автор | Источник и URL | Лицензия / NoAI | Целевые пропсы | Заметки по интеграции (`UM_FBX_v1`) |
|---|---|---|---|---|---|
| `ph_mountainside` | Mountainside *(Dario Barresi, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/mountainside) | CC0-1.0 / AI OK | `canyon-granite-ridge` | Large fractured granite mountainside formation for west/NW Yukon canyon wall |
| `ph_namaqualand_cliff_01` | Namaqualand Cliff 01 *(Jenelle van Heerden, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/namaqualand_cliff_01) | CC0-1.0 / AI OK | `canyon-granite-ridge`, `south-canyon-scree-skirt` | Dry layered canyon cliff module (cap <= 22 UU on south edge) |
| `ph_namaqualand_cliff_02` | Namaqualand Cliff 02 *(Dario Barresi, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/namaqualand_cliff_02) | CC0-1.0 / AI OK | `canyon-granite-ridge` | Secondary arid rocky ridge silhouette |
| `ph_namaqualand_boulders_01` | Namaqualand Boulders 01 *(Greg Zaal, Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/namaqualand_boulders_01) | CC0-1.0 / AI OK | `dusty-canyon-boulders` | Cluster of sun-baked canyon boulders |
| `ph_namaqualand_boulder_02` | Namaqualand Boulder 02 *(Greg Zaal, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/namaqualand_boulder_02) | CC0-1.0 / AI OK | `dusty-canyon-boulders` | Angular dry granite trail boulder |
| `ph_namaqualand_boulder_04` | Namaqualand Boulder 04 *(Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/namaqualand_boulder_04) | CC0-1.0 / AI OK | `dusty-canyon-boulders` | Flat-topped weathered canyon rock |
| `ph_namaqualand_stones_01` | Namaqualand Stones 01 *(Greg Zaal, Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/namaqualand_stones_01) | CC0-1.0 / AI OK | `south-canyon-scree-skirt`, `canyon-talus-gravel-pile` | Low scree stones for dry south rim & trail edges (<= 12 UU) |
| `ph_rock_face_01` | Rock Face 01 *(Dario Barresi)* | [Poly Haven](https://polyhaven.com/a/rock_face_01) | CC0-1.0 / AI OK | `south-canyon-scree-skirt` | South near-band canyon drop skirt <= 22 UU |
| `ph_stone_01` | Stone 01 *(Dario Barresi, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/stone_01) | CC0-1.0 / AI OK | `canyon-stone-cairn` | Base stone slabs stacked into trailhead cairn |
| `ph_rock_07` | Rock 07 *(Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/rock_07) | CC0-1.0 / AI OK | `canyon-stone-cairn` | Mid-tier cairn stone |
| `ph_rock_09` | Rock 09 *(Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/rock_09) | CC0-1.0 / AI OK | `canyon-stone-cairn` | Cairn capstone |
| `ph_sand_rocks_small_01` | Sand Rocks Small 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/sand_rocks_small_01) | CC0-1.0 / AI OK | `canyon-talus-gravel-pile` | Fine dusty trailhead pebbles |
| `ph_pine_tree_01` | Pine Tree 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/pine_tree_01) | CC0-1.0 / AI OK | `yukon-lodgepole-pine` | Authentic boreal pine tree for Yukon skyline (decimate <= 60k) |
| `ph_fir_tree_01` | Fir Tree 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/fir_tree_01) | CC0-1.0 / AI OK | `yukon-lodgepole-pine` | Tall northern spruce/fir conifer adding dark contrast to golden aspens |
| `ph_pine_sapling_medium` | Pine Sapling Medium *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/pine_sapling_medium) | CC0-1.0 / AI OK | `pine-sapling-cluster` | Mid-size rocky-rim lodgepole pine sapling |
| `ph_pine_sapling_small` | Pine Sapling Small *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/pine_sapling_small) | CC0-1.0 / AI OK | `pine-sapling-cluster` | Compact young subarctic pine |
| `ph_fir_sapling_medium` | Fir Sapling Medium *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/fir_sapling_medium) | CC0-1.0 / AI OK | `pine-sapling-cluster` | Young boreal fir along canyon ledges |
| `ph_island_tree_01` | Island Tree 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/island_tree_01) | CC0-1.0 / AI OK | `autumn-aspen-birch-gold` | Re-skin bark to pale aspen Bark007 & tint foliage cards burnt-orange/golden-amber for yukon.webp palette |
| `ph_island_tree_02` | Island Tree 02 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/island_tree_02) | CC0-1.0 / AI OK | `autumn-aspen-birch-gold` | Secondary golden-rust autumn broadleaf crown |
| `ph_shrub_01` | Shrub 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_01) | CC0-1.0 / AI OK | `autumn-scrub-thicket` | Tint fiery rust-orange for dry autumn canyon brush |
| `ph_shrub_03` | Shrub 03 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_03) | CC0-1.0 / AI OK | `autumn-scrub-thicket` | Tint golden-ochre for eastern slope scrub |
| `ph_wild_rooibos_bush` | Wild Rooibos Bush *(James Ray Cock, Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/wild_rooibos_bush) | CC0-1.0 / AI OK | `autumn-scrub-thicket` | Arid fine-branched canyon scrub bush |
| `ph_grass_medium_01` | Grass Medium 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/grass_medium_01) | CC0-1.0 / AI OK | `dry-bracken-autumn-ferns` | Dry autumn prairie/canyon grass clump |
| `ph_dead_tree_trunk` | Dead Tree Trunk *(Rob Tuytel)* | [Poly Haven](https://polyhaven.com/a/dead_tree_trunk) | CC0-1.0 / AI OK | `dry-log-gully-crossing`, `stacked-pine-firewood`, `fallen-dry-pine-trunk`, `bigfoot-yukon-stick-marker` | Weathered felled pine trunks for crossing & firewood |
| `ph_dead_quiver_trunk` | Dead Quiver Trunk *(James Ray Cock, Dario Barresi, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/dead_quiver_trunk) | CC0-1.0 / AI OK | `dry-canyon-dead-snag` | Twisted bleached canyon cliff deadwood snag |
| `ph_root_cluster_01` | Root Cluster 01 *(Jenelle van Heerden, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/root_cluster_01) | CC0-1.0 / AI OK | `fallen-dry-pine-trunk` | Exposed upturned pine root flare |
| `ph_single_root` | Single Root *(Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/single_root) | CC0-1.0 / AI OK | `exposed-canyon-pine-roots`, `bigfoot-yukon-stick-marker` | Crooked canyon branch/root pole |
| `ph_dry_branches_medium_01` | Dry Branches Medium 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/dry_branches_medium_01) | CC0-1.0 / AI OK | `autumn-leaf-needle-drift`, `bigfoot-yukon-stick-marker` | Dry fallen mountain pine branches & cryptid stick teepee |
| `ph_bark_debris_01` | Bark Debris 01 *(Greg Zaal, Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/bark_debris_01) | CC0-1.0 / AI OK | `autumn-leaf-needle-drift` | Scattered dry bark chips & forest floor litter |
| `ph_modular_wooden_pier` | Modular Wooden Pier *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/modular_wooden_pier) | CC0-1.0 / AI OK | `dry-log-gully-crossing` | Heavy cross-timber planking donor for dry gully crossing |
| `ph_wooden_crate_01` | Wooden Crate 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_crate_01) | CC0-1.0 / AI OK | `overturned-pioneer-wagon`, `spilled-pioneer-crates` | Weathered pioneer cargo crate |
| `ph_wooden_barrels_01` | Wooden Barrels 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_barrels_01) | CC0-1.0 / AI OK | `spilled-pioneer-crates` | Oak frontier provision barrel |
| `ph_wine_barrel_01` | Wine Barrel 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wine_barrel_01) | CC0-1.0 / AI OK | `frontier-oak-water-barrel` | Upright oak trail water barrel |
| `ph_compost_bags` | Compost Bags *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/compost_bags) | CC0-1.0 / AI OK | `spilled-pioneer-crates`, `wagon-canvas-bales` | Re-texture as dusty burlap flour & grain sacks |
| `ph_cement_bag` | Cement Bag *(PierreB3D)* | [Poly Haven](https://polyhaven.com/a/cement_bag) | CC0-1.0 / AI OK | `wagon-canvas-bales` | Spilled dry frontier provision bag |
| `ph_picke_dirty_01` | Picke Dirty 01 *(Dennis Halbeck)* | [Poly Haven](https://polyhaven.com/a/picke_dirty_01) | CC0-1.0 / AI OK | `prospector-tools-cache` | Authentic dirt-caked frontier prospector pickaxe |
| `ph_rusted_spade_01` | Rusted Spade 01 *(Blemonade)* | [Poly Haven](https://polyhaven.com/a/rusted_spade_01) | CC0-1.0 / AI OK | `prospector-tools-cache` | Weathered iron digging spade |
| `ph_wooden_axe_03` | Wooden Axe 03 *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/wooden_axe_03) | CC0-1.0 / AI OK | `prospector-tools-cache` | Frontier felling axe |
| `ph_hatchet` | Hatchet *(James Ray Cock, Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/hatchet) | CC0-1.0 / AI OK | `chopping-stump-hatchet` | Camp hatchet embedded in pine stump |
| `ph_handsaw_wood` | Handsaw Wood *(Konrad Szałankiewicz)* | [Poly Haven](https://polyhaven.com/a/handsaw_wood) | CC0-1.0 / AI OK | `chopping-stump-hatchet` | Vintage pioneer wood saw |
| `ph_sledgehammer_01` | Sledgehammer 01 *(Dylan Guzman)* | [Poly Haven](https://polyhaven.com/a/sledgehammer_01) | CC0-1.0 / AI OK | `frontier-hammer-tools` | Heavy iron wagon-repair sledgehammer |
| `ph_wooden_hammer_01` | Wooden Hammer 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_hammer_01) | CC0-1.0 / AI OK | `frontier-hammer-tools` | Wooden wheelwright mallet |
| `ph_crowbar_01` | Crowbar 01 *(Alexander Otterbeck)* | [Poly Haven](https://polyhaven.com/a/crowbar_01) | CC0-1.0 / AI OK | `frontier-hammer-tools` | Forged pry bar |
| `ph_barrel_stove` | Barrel Stove *(MP)* | [Poly Haven](https://polyhaven.com/a/barrel_stove) | CC0-1.0 / AI OK | `cast-iron-camp-stove` | Authentic frontier Yukon sheet-iron camp barrel stove |
| `ph_pot_enamel_01` | Pot Enamel 01 *(Kuutti Siitonen)* | [Poly Haven](https://polyhaven.com/a/pot_enamel_01) | CC0-1.0 / AI OK | `frontier-campfire-ring`, `pioneer-cookware-set` | Chipped enamel frontier camp cooking pot |
| `ph_brass_pot_02` | Brass Pot 02 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/brass_pot_02) | CC0-1.0 / AI OK | `pioneer-cookware-set` | Tarnished camp kettle |
| `ph_brass_pan_01` | Brass Pan 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/brass_pan_01) | CC0-1.0 / AI OK | `prospector-water-buckets` | Hammered brass wash/panning dish |
| `ph_wicker_basket_01` | Wicker Basket 01 *(Kuutti Siitonen)* | [Poly Haven](https://polyhaven.com/a/wicker_basket_01) | CC0-1.0 / AI OK | `pioneer-cookware-set` | Woven trail provision basket |
| `ph_wooden_bucket_01` | Wooden Bucket 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_bucket_01) | CC0-1.0 / AI OK | `prospector-water-buckets` | Iron-hooped frontier oak water bucket |
| `ph_wooden_bucket_02` | Wooden Bucket 02 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_bucket_02) | CC0-1.0 / AI OK | `prospector-water-buckets` | Second oak camp bucket |
| `ph_treasure_chest` | Treasure Chest *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/treasure_chest) | CC0-1.0 / AI OK | `prospector-water-buckets`, `robin-hood-trail-cache` | Iron-strapped pioneer strongbox |
| `ph_seadogs_compass` | Seadogs Compass *(Benny Weimer)* | [Poly Haven](https://polyhaven.com/a/seadogs_compass) | CC0-1.0 / AI OK | `robin-hood-trail-cache` | Vintage brass pocket compass |
| `ph_wooden_lantern_01` | Wooden Lantern 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_lantern_01) | CC0-1.0 / AI OK | `robin-hood-trail-cache` | Trail camp lantern |
| `ph_lantern_01` | Lantern 01 *(Rajil Jose Macatangay)* | [Poly Haven](https://polyhaven.com/a/Lantern_01) | CC0-1.0 / AI OK | `frontier-hurricane-lantern` | Secondary camp oil lantern |
| `ph_vintage_oil_lamp` | Vintage Oil Lamp *(Monsta3D)* | [Poly Haven](https://polyhaven.com/a/vintage_oil_lamp) | CC0-1.0 / AI OK | `frontier-oak-water-barrel` | Small brass trail oil lamp atop oak barrel |
| `ph_wooden_ladder` | Wooden Ladder *(Miroslav Turura)* | [Poly Haven](https://polyhaven.com/a/wooden_ladder) | CC0-1.0 / AI OK | `weathered-wood-ladder` | Rough timber camp ladder |
| `inn_canyon_wall` | Canyon wall *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/canyon-wall-cf1dd925) | CC0-1.0 / AI OK | `canyon-granite-ridge` | Large sculpted canyon cliff wall base re-textured with Rock063 & cliff_side |
| `inn_canvas_field_tent` | Canvas field tent *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/canvas-field-tent-d91cd3aa) | CC0-1.0 / AI OK | `pioneer-canvas-tent` | Clean CC0 frontier A-frame canvas wall tent; re-texture with weathered sun-bleached linen |
| `inn_brass_hurricane_lantern` | Brass hurricane lantern *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/brass-hurricane-lantern-c91f8ff4) | CC0-1.0 / AI OK | `frontier-hurricane-lantern` | Classic 19th-century brass storm hurricane lantern for trail posts |
| `sf_weathered_covered_wagon` | Weathered Frontier Covered Wagon *(mana5677)* | [Sketchfab](https://sketchfab.com/models/60e5473a1e0b47ed85923fbb42afb443) | CC-BY-4.0 / AI OK | `overturned-pioneer-wagon` | Authentic Weathered Frontier Covered Wagon (16.3k → decimate <= 12k); roll 115 deg onto side & snap canvas hoop to match yukon.webp overturned wagon! |
| `sf_wooden_wagon_wheel` | Wooden Wagon Wheel *(BytesCrafter)* | [Sketchfab](https://sketchfab.com/models/f34db841e72d422098891c5341e25089) | CC-BY-4.0 / AI OK | `overturned-pioneer-wagon`, `broken-wagon-wheel-debris` | Crisp spoked wooden wagon wheel (2.9k faces); snap 2 spokes in Blender for trailside wreck |
| `sf_wooden_wagon_wheel_old` | Wooden Wagon Wheel (Old) *(Richeeze)* | [Sketchfab](https://sketchfab.com/models/0c0d1242688d4a8ba30bf59f637c71f2) | CC-BY-4.0 / AI OK | `broken-wagon-wheel-debris` | Aged splintered wagon wheel variant (3.0k faces) |
| `sf_autumn_maple` | Autumn maple *(MasterOfTheMadWorld)* | [Sketchfab](https://sketchfab.com/models/fe8ce41c430140c1bf125ea830fe5907) | CC-BY-4.0 / AI OK | `autumn-aspen-birch-gold` | Lush realistic fiery orange-gold autumn tree (decimate 120k → <= 62k) matching yukon.webp NW/E autumn crowns |
| `sf_spruce` | Spruce *(evolveduk)* | [Sketchfab](https://sketchfab.com/models/a50a5df3164246a5af97992cec33a143) | CC-BY-4.0 / AI OK | `yukon-lodgepole-pine` | Lightweight realistic northern spruce conifer (7.8k faces) |
| `sf_coniferous_forest_pack` | Coniferous Forest Assets Pack *(Dari)* | [Sketchfab](https://sketchfab.com/models/240ce9cf0ad3474f809a59f9446e63cd) | CC-BY-4.0 / AI OK | `yukon-lodgepole-pine` | Multi-tree boreal pine & deadwood pack (58.4k total across pack) |
| `sf_granite_brown_02` | Granite stone brown 02 *(3dhdscan)* | [Sketchfab](https://sketchfab.com/models/585b09b796e745be960f80fdb6bcd4a0) | CC-BY-4.0 / AI OK | `dusty-canyon-boulders` | Photogrammetry brown-gray canyon granite boulder (decimate 34.2k → <= 4k) |
| `sf_granite_yellowish` | Granite rock yellowish brown *(3dhdscan)* | [Sketchfab](https://sketchfab.com/models/519c813e95af46a59e010539cd02ac5f) | CC-BY-4.0 / AI OK | `dusty-canyon-boulders` | Ochre-tinted granite rock scan (decimate 30k → <= 4k) |
| `sf_wood_bridge` | Wood Bridge wooden path *(Mehdi Shahsavan)* | [Sketchfab](https://sketchfab.com/models/d35c4486f7e141c4a222c9bae8775a66) | CC-BY-4.0 / AI OK | `dry-log-gully-crossing` | Rustic timber trail gully crossing bridge (5.9k faces) |
| `sf_tent` | Tent *(Musaev H.N.)* | [Sketchfab](https://sketchfab.com/models/fa46028e8d3849399ba5271df07ed99c) | CC-BY-4.0 / AI OK | `pioneer-canvas-tent` | Secondary weathered trail tent (9.2k → decimate <= 6.5k) |
| `sf_kerosene_lantern` | Kerosene Lantern *(Siarožka)* | [Sketchfab](https://sketchfab.com/models/db09a6bddee14139a51f53da91951450) | CC-BY-4.0 / AI OK | `frontier-hurricane-lantern` | Game-ready PBR kerosene storm lantern (decimate 11.9k → <= 3.5k) |
| `sf_pickaxe` | Pickaxe *(Multipainkiller Studio)* | [Sketchfab](https://sketchfab.com/models/83e334fc83ed4bb19592154e60e529c5) | CC-BY-4.0 / AI OK | `prospector-tools-cache` | Mid-poly frontier pickaxe (2.3k faces) |
| `sf_old_shovel` | Old Shovel *(Aki_Kato)* | [Sketchfab](https://sketchfab.com/models/50ec3232e4ee4100a5f1ccf4acc4018c) | CC-BY-4.0 / AI OK | `prospector-tools-cache` | Compact PBR old dirt shovel (780 faces) |
| `sf_log_pile` | Log Pile *(Jakub)* | [Sketchfab](https://sketchfab.com/models/a5254e74947c4c4d97762b5d59e5548e) | CC-BY-4.0 / AI OK | `stacked-pine-firewood` | Real photogrammetry timber log pile (decimate to <= 4.5k + 2K DX normal) |
| `sf_pine_needles_ground` | Forest pine tree needles ground soil - free *(matousekfoto)* | [Sketchfab](https://sketchfab.com/models/c9f8f46dd7ea4e4bb175b6a6c6bc646a) | CC-BY-4.0 / AI OK | `autumn-leaf-needle-drift` | Photogrammetry pine needle & cone floor patch (decimate to <= 3k, Z <= 8 UU) |

**EN-поисковые термины для расширения каталога:** `overturned wooden pioneer covered wagon`, `broken spoked wooden wagon wheel`, `dry granite canyon cliff ridge PBR`, `golden autumn trembling aspen birch tree`, `boreal lodgepole pine spruce conifer`, `frontier canvas trapper A-frame tent`, `brass hurricane kerosene camp lantern`, `vintage prospector pickaxe shovel cast iron barrel stove`.

---

## §8. Черновик `S08ArtBoardProfiles.json` и чек-лист QA

### 8.1. Черновик профиля `yukon-autumn`
```json
"yukon-autumn": {
  "source": "Yukon classic autumn frontier canyon (1337x742 compact 2p, dry trail + overturned pioneer wagon, NO river/rail): golden-hour amber key (-55,30,0) vs cool subarctic mountain sky, 1 profile fill + 5 outer practical lights strictly outside |X|<=471.67, |Y|<=273.33 (6/6 max)",
  "units": { "point": "candelas", "directional": "lux" },
  "directional": {
    "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
    "intensity": 5.0, "colorLinear": [1.0, 0.85, 0.62], "castShadows": true,
    "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.09 }
  },
  "sky": {
    "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
    "lowerHemisphereIsBlack": false, "intensity": 2.55, "colorLinear": [0.58, 0.72, 0.94]
  },
  "fog": {
    "colorLinear": [0.22, 0.27, 0.36], "density": 0.22, "heightFalloff": 0.24,
    "heightZ": -250, "startDistanceUU": 2790, "endDistanceUU": 6400, "maxOpacity": 0.55
  },
  "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
  "heroLight": {
    "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
    "key": { "lux": 8.2, "colorSrgb": "#FFF2E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.36, "contactShadowLength": 0.1 },
    "rim": { "lux": 4.1, "colorSrgb": "#B4D2FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.72 },
    "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
  },
  "points": [
    { "name": "canyon-sky-pool", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 170, "radiusUU": 1220, "colorLinear": [0.82, 0.89, 1.0] }
  ],
  "mapGrade": {
    "nightEV": -0.15, "nightSaturation": 0.86, "lift": 1.42, "nightTintLinear": [0.97, 1.0, 1.04],
    "maskSaturation": 1.38, "liftSaturation": 1.24, "maskInverseTintLinear": [0.95, 1.0, 1.09]
  }
}
```
*(Компактный блок доски: `srcSize: [1337, 742]`, `uuPerPx: 0.666667`, `k1DistanceMul: 1.25`, `expect: { "spaces": 31, "zones": 7 }`.)*

### 8.2. Обязательный чек-лист QA (K1 / K2×1.6 / K2×2.5)
- [ ] **`T1 / G5` (КРИТИЧНО)**: проверить LUT + `mapGrade` на проблемных смежных парах **`gray ↔ violet`** (`raw 14.59 → ≥ 28.0`), **`brown ↔ brown-ligt`** (`raw 17.94 → ≥ 26.5`), **`red ↔ orange`** (`raw 22.28 → ≥ 26.0`) и **`orange ↔ yellow`** (`raw 23.41 → ≥ 26.5`).
- [ ] **`T2 / G5`**: контраст кольца `#FFC857` + `#14110C` `ΔL* ≥ 30` на светлых жёлтых и оранжевых клетках.
- [ ] **`T3 / D1–D6 / H2`**: `D4edge ≥ 1.15`, `D3 ≤ 0.5%` (камни кострища `roughness ≥ 0.85`), `litPedestal: false`.
- [ ] **`layout_check.py`**: 0 перекрытий 31 круга (`≥ 4 px` на `300..2763.42 UU`), южная полоса `Y > 271.333` строго `≤ 25 UU`, `6/6` источников, 0 NoAI-паков.
- [ ] **`EN-15 / G8`**: K1 GPU `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарные инстансы `≤ 450 000 tris`, `60 FPS`.
