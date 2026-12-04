# Визуальный аудит и производственный чертёж карты: Point Pleasant (Пойнт-Плезант)

> **Статус документа:** Полный производственный чертёж (версия `2026-12-04`) по эталону **Marmoreal (ENV-U16)** и **Soho Review-28** с расширенной геометрией под крупную кооперативную доску (`1637×1131 px`).
> **Связанные манифесты:** [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`, 38 пропсов), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`).
> **Референсный скетч (ENV-U3, в git не идёт):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/bU9NPyCvFRtxN0sPMyTff.webp` (визуально инспектирован локально через `point-pleasant.webp`, `1637×1131 px`).
> **Целевая планка реализма:** Фотореалистичная ночная PBR-диорама аппалачского речного городка Западной Виргинии 1960-х (**weathered 1960s West Virginia river-town PBR diorama**): клёпаная стальная ферма Серебряного моста, сырой бетон заброшенных бункеров Второй мировой зоны TNT, мокрый асфальт, кирпичный Main Street с хромовым ретро-дайнером, клёпаная водонапорная башня и тёмные аппалачские сосны в холодном тумане долины Огайо.

---

## §1. Локация, визуальный разбор скетча и игровые механики

### 1.1 Идентификация карты и нарративный контекст
- **Slug / Scraped ID:** `point-pleasant` / `scrapedId: 22` (`505 × 405 mm`, `sizeClass: lg`).
- **Набор (Set):** *Unmatched Adventures: Tales to Amaze* (двусторонняя кооперативная доска, сторона сценария **Mothman**).
- **Герои набора:** Annie Christmas, Dr. Jill Trent, Golden Bat, Nikola Tesla.
- **Кооперативные злодеи и миньоны:** Mothman (основной злодей карты), Martian Invader, Ant Queen, Blob, Jersey Devil, Skunk Ape, Tarantula, The Loveland Frog.
- **Исторический контекст:** Город Пойнт-Плезант у слияния рек Огайо и Каноа (Западная Виргиния) — эпицентр реальной хроники 1966–1967 годов: наблюдения крылатого Человека-мотылька с горящими красными глазами возле заброшенных бетонных бункеров боеприпасов Второй мировой (**TNT Area**) и трагическое обрушение стального проушинного **Серебряного моста (Silver Bridge)** в декабре 1967 года.

### 1.2 Покадровый визуальный разбор скетча (`point-pleasant.webp`, `1637×1131`)
Визуальная инспекция официального поля (вариант `*Competitive Edit`, логотип *UNMATCHED ADVENTURES: MOTHMAN — Point Pleasant* в левом нижнем углу — **удаляется/инпейнтится при запекании `T_PointPleasant_Map_BC_4K`**) выявляет резкую **биколорную драматургию**:

1. **Западная и Северо-Западная лесная зона (`blue` / `gray` — ледяной индигово-синий лунный свет):**
   - Плотные склоны аппалачского соснового леса, извилистые просёлки и **серебристый обтекаемый кемпер-трейлер** (в духе Airstream) на лесной поляне в крайнем СЗ углу.
   - В средней западной полосе — **белая деревянная церквушка со шпилем**, несколько тёмных деревянных домов с тусклыми окнами, деревянная ограда.
   - В юго-западном углу (`gray`) — **глухая туманная речная/болотная лощина** с одиноким домиком и клубящимся сине-белым туманом.
2. **Северный центр (`blue-light` / `green` — тёмное лесное озеро):**
   - Большой **тёмный пруд / водохранилище** в окружении деревянных коттеджей и хвойного леса; к северо-востоку от озера — **гараж на две машины** и въезд в жилой квартал.
3. **Северо-Восток и Восток (`brown` / `burgundy` — Main Street, водонапорная башня и река Огайо):**
   - Яркая тёпло-янтарная и багровая подсветка оживляет **клёпаную стальную водонапорную башню** на 4 опорах, **кирпичные коммерческие здания, дайнер и заправку Main Street**, выходящие прямо к **изогнутой дуге тёмной реки Огайо** по правому краю.
4. **Юг и Юго-Восток (`pink` / `burgundy` — промзона TNT и подход к Серебряному мосту):**
   - Залитый зловещим **малиново-алым заревом** промышленный берег: **парные цилиндрические химические резервуары** (нижний край `pink`), **длинный гофрированный склад/цех со светящейся полосой верхних окон**, уходящая вдоль реки **подъездная дорога-эстакада Серебряного моста** (крайний ЮВ угол).
5. **Топология (42 клетки / 7 зон / 5 стартов):**
   - **7 зон** с различимыми текстурами внутри кругов: `blue` (`#273265`, листья, СЗ лес), `blue-light` (`#266279`, штриховка, С озеро), `brown` (`#9B7A65`, кирпич, СВ центр городка), `gray` (`#91A2B8`, камень, ЮЗ лощина), `green` (`#598061`, крап, центр), `pink` (`#926377`, вертикальные доски, Ю промзона), `burgundy` (`#5F0D2B`, концентрические кольца, В/ЮВ набережная и мост).
   - **Старты:** `1` (СЗ лес `blue`), `2` (ЮВ промзона `burgundy`), `3` (ЮЗ лощина `gray`), `4` (СВ холм `brown`), `5` (центр `green` — точка старта Мотылька).

### 1.3 Кооперативная механика Мостов (`Mothman` scenario)
- На доске действуют **4 пронумерованных моста (`1–4`, Bridges)** (главный символический якорь — Серебряный мост на восточном/юго-восточном периметре).
- Злодей Mothman и его миньоны выкладывают на мосты **маркеры рока (Doom)**.
- Герой или помощник на смежной с мостом клетке может после действия **Манёвр** сбросить карту с руки, чтобы **одновременно** снять с этого моста число маркеров Doom, равное значению **BOOST** сброшенной карты, **и** (по желанию) активировать эффект моста.
- В конце каждого раунда трек угрозы (**Threat**) продвигается на **`1 + число Doom` на активном мосту с наименьшим номером**; когда Threat доходит до конца шкалы, Mothman разрушает этот **активный мост с наименьшим номером** (фокус переходит к следующему по номеру активному мосту `1 → 2 → 3 → 4`; оставшиеся маркеры Doom при этом **не переносятся** на младшие мосты).

---

## §2. Пространственная анатомия расширенной кооперативной диорамы (`1637×1131`)

### 2.1 Точный расчёт расширения плиты, рамки и подноса `T2-LG`
Идентичная кооперативная сетка `1637 × 1131 px` при `uuPerPx = 2/3` сохраняет полную совместимость со всеми фигурками Unmatched (`Ø 40 UU` подставка, `Ø 57 UU` кольцо команды):
- **Плита `map-image`:** **`1091.333 × 754.000 UU`** (`|X| ≤ 545.667 UU`, `|Y| ≤ 377.000 UU`, на `Z = -0.5 UU`).
- **Расширенная рамка `ASSET-MAP-FRAME-002-LG` (`24 UU`, 24 модуля):** внешний контур **`|X| ≤ 569.667 UU`, `|Y| ≤ 401.000 UU`**; жёсткая зона запрета пропсов и Niagara-эмиттеров **`|X| ≤ 571.67 UU`, `|Y| ≤ 403.00 UU`**.
- **Расширенный поднос `T2-LG` (`top Z = -3 UU`):** `halfX = 880 UU`, `halfY = 570 UU`, `offsetY = -50 UU` (`1760 × 1140 UU`):
  - **Север (`-Y`, дальний): `219.00 UU`** (`Y = -401 → -620`, силуэт водонапорной башни, домов, заправки и леса до `-760`).
  - **Юг (`+Y`, ближний): `119.00 UU`** (`Y = +401 → +520`, **строгий потолок высоты `≤ 25 UU`** в створе `|X| < 569.67`).
  - **Запад / Восток (`±X`): `310.33 UU`** (`|X| = 569.67 → 880`, западные сосны/бункеры TNT и восточная ферма Серебряного моста над рекой Огайо).
- **Камера и тени:** `fit_LG ≈ 2445 UU`, `K1 (×1.25) ≈ 3056.3 UU`, `K2×1.6 ≈ 1910 UU`, `K1×0.65 ≈ 3761.5 UU`; `CSM distanceUU = 4600 UU`, `fog startDistanceUU = 3700 UU`, `appalachian-moon-pool radiusUU = 1600 UU`.

### 2.2 Композиция периметра по сторонам света
1. **Восток и Юго-Восток (`X > +571.67`, до `245 UU` — главный силуэт):**
   - Над тёмной водой реки Огайо тянется монументальный пролёт **Серебряного моста `silver-bridge-steel-truss`** со съездом `highway-bridge-beam-ramp`, а на бетонном устое моста замер зловещий стальной силуэт **`mothman-memorial-red-eye-statue`** с тусклыми алыми линзами-глазами.
   - Ниже по набережной — `corrugated-riverfront-warehouse` с тёплой лентой верхних окон, парные химические баки `industrial-chemical-storage-tank`, трансформатор `pad-mounted-transformer` и ржавые бочки `industrial-metal-oil-drum`.
2. **Северо-Восток и Север (`Y < -403.0`, до `240 UU`):**
   - В СВ углу — **водонапорная башня `riveted-steel-water-tower`**, фасад дайнера и Main Street `retro-1960s-diner-facade` с внутренней виньеткой `diner-counter-and-booth-vignette` и неоном `diner-neon-open-sign`, заправка `vintage-gas-station-canopy`, будка `retro-payphone-booth`, гидрант `fire-hydrant-downtown` и фонари `vintage-streetlamp-post`.
   - По северному берегу озера — `two-car-town-garage`, деревянные дома `clapboard-appalachian-house`, причал `wooden-lake-pier-dock`, опоры ЛЭП `utility-power-pole-lines` и стена тёмных елей `norway-spruce-ridge-tree`.
3. **Северо-Запад и Запад (`X < -571.67`, до `215 UU`):**
   - За сетчатым забором `chainlink-tnt-security-fence` с табличкой `high-voltage-warning-sign` — **бетонный бункер Второй мировой `ww2-tnt-concrete-bunker`**, полуподземный свод `tnt-quonset-igloo-dome`, прожектор `portable-work-searchlight` с генератором `portable-field-generator` и полевой рацией `vintage-radio-transceiver`, а на лесной поляне — серебристый кемпер `vintage-1960s-camper-trailer`.
   - Западнее — **белая деревянная церковь `white-steepled-town-church`**, аппалачские сосны `appalachian-tall-pine-tree` и болотный сухостой `dead-swamp-snag-tree`.
4. **Южная ближняя полоса (`Y > +401.0`, `|X| < 569.67` — строго `≤ 25 UU`):**
   - Только низкопрофильные объекты: дорожный отбойник `concrete-road-barrier` (`24.0 UU`), старая деревянная лодка `weathered-wooden-rowboat` (`21.0 UU`), замшелые береговые валуны `appalachian-river-boulder` (`19.5 UU`), куртины папоротника `pine-undergrowth-fern-shrub` (`16.5 UU`) и декали мокрого асфальта/берега `wet-asphalt-and-riverbank-decal` (`1.5 UU`). Промышленные резервуары и склад вынесены за восточный фланг (`X > 575`) либо за дальний южный скос вне створа `4 px` до клеток.

### 2.3 Выбор режима задника (`ENV-BACKDROP-RULES.md` EN-18): `paste` (основной) + `lit3d` (резерв)
- **Выбор `paste` по умолчанию:** аналогично McMinnville и Soho Review-28, панорамный масштаб целого речного городка с лесным озером, изгибом реки Огайо и биколорным лунно-алым градиентом идеально решается связкой `PlateA 4096×2048` + `PlateB 2048×1024` + **38 реальных внешних 3D-пропсов** (включая полноценную 3D-ферму Серебряного моста, водонапорную башню, бункеры TNT, церковь, кемпер и сосны).
- **Резерв `lit3d`:** полная 3D-геометрия долины и речного берега при необходимости глубокого параллакса моста на `K2×2.5`.

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1 Палитра поверхностей (ZERO cartoon / plastic)
| Зона / слой | Базовая фактура (CC0 PBR) | Слой износа / перехода | Целевой Roughness | Визуальный маркер |
|---|---|---|---:|---|
| **Серебряный мост и башня** | `Metal063`, `MetalPlates013`, `rust_coarse_01` | Выцветшая серебристо-серая краска, подтёки ржавчины на проушинах | `0.44–0.68` | Алый блик маяка на клёпаных фермах |
| **Бункеры зоны TNT** | `Concrete046`, `Concrete034`, `Moss002` | Сырые потёки грунтовых вод, густой мох в трещинах бетона | `0.68–0.92` | Тяжёлый заброшенный военный бетон 1940-х |
| **Main Street и дайнер** | `Bricks105`, `dark_brick_wall`, `Metal012`, `Asphalt031` | Мокрый от тумана тротуар и асфальт (`asphalt_02`, лужи `0.16–0.28`) | `0.22–0.84` | Янтарные отражения витрин на тёмном асфальте |
| **Аппалачский лес и лощина** | `knotted_pine_bark`, `Ground076`, `Rock058`, `Gravel021` | Сырая хвоя, замшелые валуны, тёмная рябь воды `water_ripple` | `0.58–0.92` | Ледяной индиговый лунный контраст |

### 3.2 Повторно используемая библиотека (`docs/art-pipeline/material-library/sources.json`)
Используются **15 уже скачанных наборов**: `Planks023A`, `Wood051`, `Wood066`, `Bark012`, `Moss002`, `Ground076`, `Gravel021`, `Rock058`, `LeafSet024`, `Metal009`, `Metal012`, `Metal038`, `Metal048A`, `Leather030`, `water_ripple`.

### 3.3 Новые верифицированные CC0 PBR-текстуры (AmbientCG & Poly Haven)
Добавляются **19 живых CC0-наборов (2K)** (0 дублей с `sources.json`):
- **AmbientCG (14):** `Asphalt031`, `Road007`, `Concrete046`, `Concrete034`, `Metal063`, `MetalPlates013`, `CorrugatedSteel007A`, `WoodSiding005`, `PaintedWood007A`, `RoofingTiles006`, `Bricks105`, `Bricks097`, `Fence007A`, `Tiles139`.
- **Poly Haven (5):** `asphalt_02`, `dark_brick_wall`, `rusty_corrugated_iron`, `rust_coarse_01`, `knotted_pine_bark`.

### 3.4 Слой микро-сторителлинга (1967 Mothman Investigation)
1. **Застава исследователей у зоны TNT:** перед бетонным бункером гудит полевой генератор, работает штативный прожектор и стоит ламповый армейский радиопередатчик — отсылка к ночным дежурствам журналистов и исследователей в 1966–1967 годах.
2. **Обычная ночь в Пойнт-Плезанте:** тёплый неон `OPEN` в окне дайнера, виниловые кабинки, уличная телефонная будка и одинокий свет в белой церкви создают хрупкий человеческий масштаб перед лицом криптида.
3. **Предчувствие Серебряного моста:** тёмная крылатая фигура `mothman-memorial-red-eye-statue` на бетонном устое моста и пульсирующий алый огонь авиационного маяка прямо связывают периметр с кооперативной механикой спасения 4 мостов.

---

## §4. Архитектура освещения и анализ читаемости зон (`ΔE76`)

### 4.1 Базовый рендер-контракт (`EV100 = 2.05`, DX12/SM6 + Lumen)
- **Экспозиция:** строго фиксированная **`EV100 = 2.05`** (`histogram-fixed`, `min = max = 4.14106`, `bias = 0.0`).
- **Направленный лунный ключ (`key`):** поворот **`[-55, 30, 0]`**, `posUU: [-420, -190, 720]`, **`3.2 lux`**, холодный аппалачский лунный `[0.54, 0.68, 0.98]`, `CSM distanceUU: 4600 UU` (2 каскада).
- **Небо (`SkyLight`):** `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, интенсивность **`2.5`**, цвет `[0.50, 0.64, 0.98]`.

### 4.2 Таблица 6 точечных источников (биколорный контраст Marmoreal)
Все 5 практических источников строго вне расширенной рамки (`|X| > 571.67` или `|Y| > 403.00`):

| № | ID источника | Уровень | Позиция `[X, Y, Z]` (UU) | Роль / физический носитель | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp` / `hz`) | Контроль границ и зон |
|---|---|---|---|---|---|---:|---:|---|---|
| **1** | `appalachian-moon-pool` | Профиль (`points`) | `at: [-0.08, -0.05, 880]` | **Холодный** лунный пул долины Огайо | `#B8D6FF` / `[0.72, 0.84, 1.0]` | **235** | **1600** | нет | Расширен под `1091×754 UU`; сохраняет холодную синеву западного леса |
| **2** | `ne-downtown-diner-amber` | `conceptPaste.lights` | `[590, -455, 115]` | **Тёплый** свет витрин дайнера и АЗС СВ | `#FFA24A` | **58** | **420** | `0.06` / `4.9 Hz` | `Y=-455` (`52 UU` севернее рамки); греет башню, Main Street и дайнер |
| **3** | `se-silver-bridge-crimson` | `conceptPaste.lights` | `[655, 315, 132]` | **Алый** маяк Серебряного моста / Мотылька | `#FF4248` | **56** | **410** | `0.22` / `1.13 Hz` | `X=+655` (`83 UU` восточнее рамки); даёт фирменное алое зарево скетча без выжигания `burgundy` |
| **4** | `south-tnt-warehouse-lamp` | `conceptPaste.lights` | `[175, 485, 82]` | **Тёпло-ржавый** свет промсклада и баков | `#FF8844` | **42** | **350** | `0.11` / `3.7 Hz` | `Y=+485` (`82 UU` южнее рамки); высвечивает верхние окна склада и резервуары |
| **5** | `nw-bunker-searchlight-cool` | `conceptPaste.lights` | `[-620, -390, 98]` | **Холодный** прожектор у бункера TNT | `#8CC4FF` | **40** | **360** | `0.09` / `5.3 Hz` | `X=-620` (`48 UU` западнее рамки); высвечивает бетон бункера и алюминий кемпера |
| **6** | `west-chapel-porch-lantern` | `conceptPaste.lights` | `[-650, 140, 86]` | **Тёплый** тусклый фонарь крыльца церкви | `#FFBC72` | **34** | **320** | `0.07` / `4.1 Hz` | `X=-650` (`78 UU` западнее рамки); крошечный человеческий огонёк в тёмном лесу |

### 4.3 Риг света миниатюр (`heroLight`, Channel 1, `litPedestal: false`)
- **`key`:** `lux: 8.5`, `colorSrgb: "#FFF0DE"`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.34`, `contactShadowLength: 0.1`.
- **`rim`:** `lux: 4.25`, `colorSrgb: "#A8CCFF"`, `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.68`.
- **Состояния:** `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`, **`litPedestal: false`**.

### 4.4 Измеренный аудит цветового разделения зон (CIELAB `ΔE76 ≥ 23.2`)
Замеры всех 7 зон непосредственно на `point-pleasant.webp` показывают отличный исходный запас по `ΔE76`, при этом главным риском в рендере остаётся красная засветка на ЮВ:

| Смежная пара зон | Измеренные sRGB на скетче | Исходный `ΔE76` | Статус риска | Компенсация в `mapGrade` и освещении |
|---|---|---:|---|---|
| `brown ↔ green` | `#9B7A65` vs `#598061` | **30.70** | Низкий | `maskSaturation: 1.36` + `lift: 1.66` удерживают `> 31`. |
| `gray ↔ pink` | `#91A2B8` vs `#926377` | **31.34** | Низкий | Чёткий контраст холодной лощины и тёплой промзоны. |
| `blue ↔ blue-light` | `#273265` vs `#266279` | **31.85** | Умеренный (под синей луной) | `maskInverseTintLinear: [0.96, 1.02, 1.03]` слегка приподнимает зелёный канал бирюзового `blue-light`, предотвращая слияние с `blue`. |
| **`pink ↔ burgundy`** | `#926377` vs `#5F0D2B` | **32.67** | **Рендер-риск от алого маяка** | Источник `se-silver-bridge-crimson` вынесен на `83 UU` восточнее рамки (`r 410 UU`), `maskInverseTintLinear[0]=0.96` гасит красный перелив, удерживая `ΔE76 ≥ 28`. |
| `blue-light ↔ green` | `#266279` vs `#598061` | **34.34** | Безопасен | Сохраняется на всех зумах K1/K2. |

---

## §5. Живое движение, внешние VFX (Niagara) и Ambience SFX

### 5.1 Внешние Niagara-эмиттеры (строго за рамкой `|X|>571.67` / `|Y|>403.00`, CPU + `warmupS`)
1. **`NS_Env_PointPleasant_MothsAtLamp`** (у фонарей дайнера СВ и алого маяка моста ЮВ, `≤ 28` частиц, `3.5/s`): беспокойно кружащие в луче света ночные мотыльки (тематический мотив Mothman!).
2. **`NS_Env_PointPleasant_OhioRiverFog`** (вдоль восточной кромки реки Огайо и ЮЗ болотной лощины, `≤ 24` мягких лент тумана, `opacity ≤ 0.24`): медленный дрейф речной дымки.
3. **`NS_Env_PointPleasant_BridgeSparks`** (на стальных узлах Серебряного моста, `≤ 18` частиц, `1.5/s`): редкие микро-искры напряжения и тлеющей пыли в алом луче.

### 5.2 Шейдерная маска `AnimMask` (RGBA) и покачивание акторов
- **`R`:** пульсация алого маяка моста (`1.13 Гц`, декоррелирован с 6.3 с шагом `-Bench`), мерцание неона `OPEN` дайнера и редкий мигающий прожектор бункера.
- **`G`:** покачивание высоких аппалачских сосен и елей в ночном речном ветре (`ampPx 0.35 @ 0.22 Гц`).
- **`B`:** медленное течение и рябь тёмной воды реки Огайо и северного лесного озера (`M_EnvSea` / `water_ripple`).
- **`A`:** зона дрейфа речного тумана и кружения мотыльков.
- **Покачивание 3D-акторов:** лёгкое покачивание лодки `weathered-wooden-rowboat` у воды (`1.8° @ 0.28 Гц`; заморожено в `-Bench` и `reducedMotion`).

### 5.3 Ambience SFX (`02-audio-design.md` §4.8, шина `Ambience`, тоника **A**)
- **Стерео-подложка (`60–120 s` loop, `-38 LUFS`):** холодный ночной ветер в хвое Аппалачей + глухое плескание реки Огайо + далёкий низкий гул трансформатора / высоковольтной линии (окно `200–800 Hz` свободно под воду).
- **Точечные one-shots (`≤ 3`, `-30 ± 3 LUFS`, фиксированный pan):**
  1. Низкий металлический стон/скрип стальных ферм Серебряного моста на ветру (`25–55 s`, pan `+0.60`).
  2. Сухой трепет крыльев ночных мотыльков / короткое жужжание неоновой лампы дайнера (`18–40 s`, pan `+0.40`).
  3. Далёкий глухой гудок речной баржи на Огайо или филин в западной лощине (`80–160 s`, pan `-0.50`).

---

## §6. Полный комплект пропсов (38 пропсов — 100% паритет с `props.json` и `sourcing.json`)

Распределение: **P0 = 14**, **P1 = 20**, **P2 = 4** (итого **38 пропсов**: `reuse_existing: 4`, `free_direct: 27`, `free_kitbash: 4`, `blender_procedural: 2`, `custom_tripo: 1`).

| Key | Название (RU / EN) | Приоритет | Роль | Зона | Размеры `sizeM` (м) → `gameHeightUU` | Периметр | Tris max | Маршрут | Ключи ассетов (`sourcingKeys`) |
|---|---|---|---|---|---:|---|---:|---|---|
| `silver-bridge-steel-truss` | Стальная ферма Серебряного моста (*Silver Bridge steel truss span*) | P0 | hero | southeast riverfront (burgundy) | `7.2×16.0×9.2` → **276.0 UU** | `perimeter_east` | 22000 | `free_kitbash` | `sf_steel_truss_bridge`, `is_steel_truss_bridge_cc0` |
| `riveted-steel-water-tower` | Городская водонапорная башня (*Point Pleasant riveted steel water tower*) | P0 | hero | northeast downtown (brown) | `5.8×5.8×13.8` → **414.0 UU** | `perimeter_northeast` | 10000 | `free_direct` | `is_water_tower` |
| `ww2-tnt-concrete-bunker` | Бетонный бункер зоны TNT (*WWII TNT-area concrete bunker*) | P0 | hero | northwest TNT woods (blue) | `6.5×8.2×3.8` → **114.0 UU** | `perimeter_northwest` | 10000 | `free_direct` | `sf_ww2_concrete_bunker` |
| `tnt-quonset-igloo-dome` | Полуподземное иглу-хранилище TNT (*TNT-area Quonset igloo dome*) | P0 | backdrop | west TNT woods (blue) | `6.0×9.5×3.6` → **108.0 UU** | `perimeter_west` | 8000 | `free_direct` | `is_quonset_tnt_igloo` |
| `industrial-chemical-storage-tank` | Промышленные резервуары TNT (*Industrial cylindrical storage tanks*) | P0 | hero | south industrial edge (pink/burgundy) | `5.4×5.4×6.2` → **186.0 UU** | `perimeter_southeast` | 10000 | `free_direct` | `is_cone_roof_storage_tank` |
| `corrugated-riverfront-warehouse` | Прибрежный склад с верхними окнами (*Corrugated riverfront warehouse*) | P0 | hero | south-east riverfront (pink/burgundy) | `9.5×14.0×6.4` → **192.0 UU** | `perimeter_east` | 12000 | `free_kitbash` | `is_godown_warehouse`, `is_heritage_brick_factory` |
| `retro-1960s-diner-facade` | Фасад ретро-дайнера 1960-х и Main Street (*1960s small-town diner and Main Street facade*) | P0 | hero | northeast downtown (brown) | `8.5×11.5×6.2` → **186.0 UU** | `perimeter_northeast` | 12000 | `blender_procedural` | `proc_diner_facade_shell`, `is_heritage_brick_factory` |
| `vintage-gas-station-canopy` | Ретро-АЗС 1960-х с навесом (*1960s roadside gas station canopy*) | P0 | hero | northeast downtown (brown) | `7.5×9.0×4.6` → **138.0 UU** | `perimeter_north` | 10000 | `free_direct` | `is_gas_station` |
| `white-steepled-town-church` | Белая деревянная церковь со шпилем (*White-steepled Appalachian timber church*) | P0 | hero | west woods (blue/gray) | `6.5×10.0×10.5` → **315.0 UU** | `perimeter_west` | 10000 | `free_direct` | `is_parish_church_spire` |
| `vintage-1960s-camper-trailer` | Серебристый кемпер-трейлер 1960-х (*1960s aluminum travel camper trailer*) | P0 | hero | northwest clearing (blue) | `2.3×5.2×2.5` → **75.0 UU** | `perimeter_northwest` | 7500 | `free_kitbash` | `is_teardrop_trailer`, `is_1960s_camper` |
| `clapboard-appalachian-house` | Аппалачский деревянный домик (*Clapboard Appalachian small-town house*) | P0 | backdrop | north lake & west town | `7.0×8.5×5.8` → **174.0 UU** | `perimeter_north` | 9000 | `free_direct` | `is_cottage_pitched` |
| `appalachian-tall-pine-tree` | Высокая аппалачская сосна (*Tall nocturnal Appalachian pine tree*) | P0 | animated | northwest & west forest | `4.5×4.5×11.5` → **345.0 UU** | `perimeter_west` | 45000 | `free_direct` | `ph_pine_tree_01` |
| `norway-spruce-ridge-tree` | Тёмная аппалачская ель (*Dense Appalachian dark spruce tree*) | P0 | animated | north & west ridges | `4.2×4.2×10.5` → **315.0 UU** | `perimeter_north` | 40000 | `free_direct` | `is_norway_spruce` |
| `mothman-memorial-red-eye-statue` | Силуэт-статуя Человека-мотылька (*Mothman dark-steel sentinel statue*) | P0 | animated | southeast bridge pier (burgundy) | `1.8×1.4×3.1` → **93.0 UU** | `perimeter_east` | 7000 | `custom_tripo` | `custom_mothman_memorial_statue` |
| `two-car-town-garage` | Гараж на две машины у озера (*1960s two-car timber garage*) | P1 | backdrop | north-east lake shore (blue-light/brown) | `6.4×6.2×4.2` → **126.0 UU** | `perimeter_north` | 7500 | `free_direct` | `is_bungalow_garage` |
| `vintage-streetlamp-post` | Уличный фонарь 1960-х (*1960s small-town streetlamp post*) | P1 | animated | northeast & east streets | `0.8×0.8×5.4` → **162.0 UU** | `perimeter_northeast` | 3200 | `free_direct` | `ph_street_lamp_01` |
| `utility-power-pole-lines` | Деревянные опоры ЛЭП городка (*Small-town timber utility poles*) | P1 | backdrop | north & east roadside | `1.5×0.6×8.8` → **264.0 UU** | `perimeter_north` | 4000 | `free_direct` | `ph_electricity_poles` |
| `pad-mounted-transformer` | Трансформатор промзоны TNT (*Industrial pad-mounted transformer*) | P1 | dressing | south industrial (pink) | `1.4×1.3×1.5` → **45.0 UU** | `perimeter_east` | 3200 | `free_direct` | `is_pad_transformer` |
| `chainlink-tnt-security-fence` | Ограждение из сетки-рабицы TNT (*Rusted chainlink TNT perimeter fence*) | P1 | backdrop | northwest & west TNT perimeter | `3.2×0.25×2.4` → **72.0 UU** | `perimeter_northwest` | 2800 | `free_direct` | `ph_chainlink_fence` |
| `diner-neon-open-sign` | Неоновая вывеска OPEN дайнера (*Glowing retro neon OPEN sign*) | P1 | animated | northeast diner (brown) | `0.95×0.15×0.45` → **13.5 UU** | `perimeter_northeast` | 2000 | `free_direct` | `is_neon_sign_open` |
| `diner-counter-and-booth-vignette` | Стойка и кабинки дайнера 1960-х (*1960s diner counter and vinyl booth vignette*) | P1 | dressing | northeast diner interior | `2.8×1.8×1.15` → **34.5 UU** | `perimeter_northeast` | 6000 | `free_kitbash` | `is_diner_counter_pie`, `is_diner_booth` |
| `retro-payphone-booth` | Уличная телефонная будка 1960-х (*1960s street payphone booth*) | P1 | dressing | northeast downtown | `0.95×0.95×2.25` → **67.5 UU** | `perimeter_northeast` | 3500 | `free_direct` | `is_acoustic_phone_booth` |
| `concrete-road-barrier` | Бетонный дорожный барьер (*Weathered concrete highway barrier*) | P1 | dressing | south-east bridge approach | `2.4×0.65×0.8` → **24.0 UU** | `perimeter_south_near` | 1800 | `free_direct` | `ph_concrete_barrier` |
| `highway-bridge-beam-ramp` | Бетонная эстакада подъезда к мосту (*Concrete highway bridge ramp*) | P1 | backdrop | southeast riverfront (burgundy) | `6.5×9.5×4.2` → **126.0 UU** | `perimeter_southeast` | 8500 | `free_direct` | `is_highway_beam_bridge` |
| `wooden-lake-pier-dock` | Деревянный причал лесного озера (*Weathered timber lake pier dock*) | P1 | dressing | north lake & east riverbank | `2.4×4.8×0.9` → **27.0 UU** | `perimeter_north` | 3500 | `reuse_existing` | `reuse_ph_modular_wooden_pier` |
| `weathered-wooden-rowboat` | Старая деревянная лодка (*Weathered wooden river rowboat*) | P1 | animated | east & south riverbank | `1.45×3.6×0.7` → **21.0 UU** | `perimeter_south_near` | 4200 | `free_direct` | `is_wooden_lifeboat` |
| `fire-hydrant-downtown` | Пожарный гидрант Main Street (*Weathered iron street fire hydrant*) | P1 | dressing | northeast downtown | `0.42×0.42×0.8` → **24.0 UU** | `perimeter_northeast` | 2200 | `free_direct` | `ph_fire_hydrant` |
| `industrial-metal-oil-drum` | Ржавые химические бочки TNT (*Corroded industrial chemical drums*) | P1 | dressing | south-east warehouse | `0.6×0.6×0.9` → **27.0 UU** | `perimeter_east` | 2000 | `free_direct` | `ph_barrel_02` |
| `portable-work-searchlight` | Полевой прожектор бункера (*Portable tripod field searchlight*) | P1 | animated | northwest bunker (blue) | `0.8×0.8×1.55` → **46.5 UU** | `perimeter_northwest` | 3000 | `free_direct` | `ph_portable_searchlight` |
| `high-voltage-warning-sign` | Предупреждающий знак зоны TNT (*Rusted TNT restricted area warning sign*) | P1 | dressing | northwest fence | `0.45×0.08×0.6` → **18.0 UU** | `perimeter_northwest` | 800 | `free_direct` | `is_caution_hv_sign` |
| `appalachian-river-boulder` | Прибрежные валуны реки Огайо (*Mossy Appalachian riverbank boulders*) | P1 | dressing | southwest hollow & south bank | `1.8×1.5×0.65` → **19.5 UU** | `perimeter_south_near` | 3000 | `reuse_existing` | `reuse_ph_rock_moss_set_01` |
| `dead-swamp-snag-tree` | Болотный сухостой ЮЗ лощины (*Gnarled creek-hollow dead snag*) | P1 | dressing | southwest creek hollow (gray) | `2.2×1.8×3.8` → **114.0 UU** | `perimeter_west` | 4500 | `reuse_existing` | `reuse_ph_dead_tree_trunk_02` |
| `pine-undergrowth-fern-shrub` | Аппалачский папоротник и подлесок (*Appalachian nocturnal ferns and shrubs*) | P1 | animated | west & south forest floor | `1.6×1.6×0.55` → **16.5 UU** | `perimeter_south_near` | 2500 | `reuse_existing` | `reuse_ph_fern_02`, `reuse_ph_shrub_02` |
| `wet-asphalt-and-riverbank-decal` | Декали мокрого асфальта и берега (*Wet asphalt puddles and riverbank decals*) | P1 | dressing | all perimeter roads & riverbanks | `4.5×4.5×0.05` → **1.5 UU** | `perimeter_south_near` | 1200 | `blender_procedural` | `proc_wet_riverbank_decals`, `reuse_fab_ai_allowed_water_vfx` |
| `vintage-propane-tank` | Газовый баллон кемпера (*Weathered domestic propane tank*) | P2 | dressing | northwest & northeast | `0.4×0.4×0.95` → **28.5 UU** | `perimeter_northwest` | 1800 | `free_direct` | `ph_propane_tank` |
| `portable-field-generator` | Полевой генератор у бункера (*Portable field generator*) | P2 | dressing | northwest bunker | `0.65×0.85×0.65` → **19.5 UU** | `perimeter_northwest` | 3200 | `free_direct` | `ph_portable_generator` |
| `vintage-radio-transceiver` | Ретро-радиопередатчик 1960-х (*1960s military field radio transceiver*) | P2 | dressing | northwest bunker | `0.45×0.35×0.38` → **11.4 UU** | `perimeter_northwest` | 2200 | `free_direct` | `ph_vintage_radio` |
| `metal-trash-can-alley` | Оцинкованный уличный бак (*Galvanized alley metal trash can*) | P2 | dressing | northeast downtown | `0.55×0.55×0.82` → **24.6 UU** | `perimeter_northeast` | 1600 | `free_direct` | `ph_metal_trash_can` |

---

## §7. Каталог бесплатных реалистичных 3D-ассетов и PBR-текстур

> **Контроль NoAI и верификация:** Все модели Poly Haven (`CC0-1.0`), Innerscene (`CC0-1.0`), AmbientCG (`CC0-1.0`) и Sketchfab (`CC BY 4.0`, `isDownloadable=true`, точный 32-символьный UID, проверенный массив `tags` без `noai`/`stylized`/`cartoon`/`toy`/`lowpoly`) верифицированы через живые API `2026-12-04`.
> **Обязательный шлюз перед скачиванием Sketchfab (`sketchfabPreImportGate`):** непосредственно перед загрузкой любого из 2 листингов Sketchfab повторно проверить массив `tags` в `api.sketchfab.com/v3/models/<uid>`; для обоих объектов в таблице уже привязаны полные CC0-резервы Innerscene (`steel-truss-bridge-0e87a809`, `quonset-hut-6-x-12-m-semicircular-1126bb74`).

| Ключ (`key`) | Источник / Библиотека | Название и автор | Лицензия / NoAI | Целевые пропсы | Примечания по PBR и доработке |
|---|---|---|---|---|---|
| `reuse_ph_fern_02` | polyhaven | [Fern 02](https://polyhaven.com/a/fern_02) — Rob Tuytel, Rico Cilliers | CC0-1.0 (aiAllowed=true) | `pine-undergrowth-fern-shrub` | Уже в mapkit_polyhaven.json. Аппалачский папоротник на влажных склонах западной лощины и берега озера (тонировка в холодный ночной сине-зелёный). |
| `reuse_ph_shrub_02` | polyhaven | [Shrub 02](https://polyhaven.com/a/shrub_02) — Rico Cilliers | CC0-1.0 (aiAllowed=true) | `pine-undergrowth-fern-shrub` | Уже в mapkit_polyhaven.json. Прибрежный кустарник вдоль озера и западных просёлочных дорог. |
| `reuse_ph_dead_tree_trunk_02` | polyhaven | [Dead Tree Trunk 02](https://polyhaven.com/a/dead_tree_trunk_02) — Jenelle van Heerden, Rico Cilliers | CC0-1.0 (aiAllowed=true) | `dead-swamp-snag-tree` | Уже в mapkit_polyhaven.json. Сухостой и коряги в туманной юго-западной болотистой лощине. |
| `reuse_ph_rock_moss_set_01` | polyhaven | [Rock Moss Set 01](https://polyhaven.com/a/rock_moss_set_01) — Kless Gyzen | CC0-1.0 (aiAllowed=true) | `appalachian-river-boulder` | Уже в mapkit_polyhaven.json. Замшелые береговые валуны реки Огайо и северного озера (низкий профиль для южной кромки). |
| `reuse_ph_modular_wooden_pier` | polyhaven | [Modular Wooden Pier](https://polyhaven.com/a/modular_wooden_pier) — Rico Cilliers | CC0-1.0 (aiAllowed=true) | `wooden-lake-pier-dock` | Уже в CREDITS-fab.md (Poly Haven CC0). Деревянный причал на северном лесном озере и восточном берегу реки Огайо. |
| `reuse_fab_ai_allowed_water_vfx` | fab-free-installed | [Installed AI-Allowed Fab Packs (WaterMaterials, FreeParticle_SoftTofu, Fantasy_Forest)](https://www.fab.com/listings/063155ea-d9d2-4f29-b09f-33270b0bc861) — tharlevfx / SoftTofuVFX / Gairisa | CC BY 4.0 / Fab Personal (aiAllowed=true) (aiAllowed=true) | `wet-asphalt-and-riverbank-decal` | Текстуры ряби воды WaterMaterials (CC BY 4.0) для тёмной реки Огайо и озера + частицы FreeParticle_SoftTofu (CC BY 4.0) для мотыльков и тумана. |
| `sf_steel_truss_bridge` | sketchfab | [Steel truss bridge structure.](https://sketchfab.com/3d-models/ed8a104e1e2847eab43fccadcab197f6) — soysascha (@soysascha) | CC BY 4.0 (aiAllowed=true) | `silver-bridge-steel-truss` | Децимация до <=22k tris в Blender; иконическая стальная ферменная секция Серебряного моста (Silver Bridge, 1967) с потёртой серебристо-серой краской, ржавыми заклёпками и красными габаритными огнями на ЮВ берегу реки Огайо. |
| `sf_ww2_concrete_bunker` | sketchfab | [Devil's Slide Bunker - Pacifica, CA](https://sketchfab.com/3d-models/52982f5a24834be48dab4057d2df1c3d) — Azad Balabanian (@azadbal) | CC BY 4.0 (aiAllowed=true) | `ww2-tnt-concrete-bunker` | Фотограмметрия реального бетонного бункера Второй мировой (децимация с 90k до <=10k tris); идеально передаёт заброшенные бетонные бункеры зоны TNT под Пойнт-Плезантом (Западная Виргиния). |
| `is_steel_truss_bridge_cc0` | innerscene | [Steel Truss Bridge](https://www.innerscene.com/tools/library/3d-parts/steel-truss-bridge-0e87a809) — Innerscene | CC0-1.0 (aiAllowed=true) | `silver-bridge-steel-truss` | Чистый CC0-резерв и модульный донор пролётов/опор Серебряного моста (ретекстур под ржаво-серебристую сталь 1960-х). |
| `is_highway_beam_bridge` | innerscene | [Beam Highway Bridge](https://www.innerscene.com/tools/library/3d-parts/beam-highway-bridge-888bd57d) — Innerscene | CC0-1.0 (aiAllowed=true) | `highway-bridge-beam-ramp` | Подъездная бетонная эстакада к Серебряному мосту на крайнем ЮВ обрезе скетча. |
| `is_water_tower` | innerscene | [Water Tower](https://www.innerscene.com/tools/library/3d-parts/water-tower-f497060c) — Innerscene | CC0-1.0 (aiAllowed=true) | `riveted-steel-water-tower` | Знаменитая городская клёпаная водонапорная башня на 4 опорах, стоящая точно в СВ секторе скетча Point Pleasant. |
| `is_quonset_tnt_igloo` | innerscene | [Quonset Hut 6 X 12 M Semicircular](https://www.innerscene.com/tools/library/3d-parts/quonset-hut-6-x-12-m-semicircular-1126bb74) — Innerscene | CC0-1.0 (aiAllowed=true) | `tnt-quonset-igloo-dome` | Полуцилиндрическое хранилище-иглу зоны TNT (присыпать края замшелой землёй Ground076 + Moss002). |
| `is_cone_roof_storage_tank` | innerscene | [Cone Roof Storage Tank 12 M With Spiral Stair And Bund Wall](https://www.innerscene.com/tools/library/3d-parts/cone-roof-storage-tank-12-m-with-spiral-stair-and-bund-wall-6b104bf0) — Innerscene | CC0-1.0 (aiAllowed=true) | `industrial-chemical-storage-tank` | Точные парные промышленные резервуары (химические баки зоны TNT), видимые в нижней части скетча на границе pink/burgundy. |
| `is_godown_warehouse` | innerscene | [Godown Warehouse 30 X 20 M With Loading Dock 3d Model](https://www.innerscene.com/tools/library/3d-parts/godown-warehouse-30-x-20-m-with-loading-dock-3d-model-c8599c4b) — Innerscene | CC0-1.0 (aiAllowed=true) | `corrugated-riverfront-warehouse` | Крупный прибрежный склад/цех со светящейся полосой верхних окон, видимый в ЮВ-секторе скетча. |
| `is_heritage_brick_factory` | innerscene | [Heritage Brick Factory Block With Chimney](https://www.innerscene.com/tools/library/3d-parts/heritage-brick-factory-block-with-chimney-bc93e137) — Innerscene | CC0-1.0 (aiAllowed=true) | `corrugated-riverfront-warehouse`, `retro-1960s-diner-facade` | Уже верифицирован и собран в Soho Review-28 (8724 tris)! Адаптируется под кирпичную коммерческую застройку Main Street в СВ центре городка. |
| `is_gas_station` | innerscene | [Gas Station](https://www.innerscene.com/tools/library/3d-parts/gas-station-8c240866) — Innerscene | CC0-1.0 (aiAllowed=true) | `vintage-gas-station-canopy` | Придорожная автозаправка 1960-х с навесом и колонками на СВ-въезде в город. |
| `is_diner_counter_pie` | innerscene | [Diner Counter Section With Pie Case](https://www.innerscene.com/tools/library/3d-parts/diner-counter-section-with-pie-case-0539159d) — Innerscene | CC0-1.0 (aiAllowed=true) | `diner-counter-and-booth-vignette` | Интерьерная виньетка за витринным стеклом 1960s Point Pleasant Diner (стойка, витрина, хромированные табуреты). |
| `is_diner_booth` | innerscene | [Diner Booth With Table And Napkin Dispenser](https://www.innerscene.com/tools/library/3d-parts/diner-booth-with-table-and-napkin-dispenser-c599e09d) — Innerscene | CC0-1.0 (aiAllowed=true) | `diner-counter-and-booth-vignette` | Классическая кабинка американского дайнера 1960-х, видимая сквозь тёплое янтарное окно на СВ-периметре. |
| `is_neon_sign_open` | innerscene | [Neon Sign Open](https://www.innerscene.com/tools/library/3d-parts/neon-sign-open-c20ba576) — Innerscene | CC0-1.0 (aiAllowed=true) | `diner-neon-open-sign` | Светящаяся неоновая вывеска OPEN в окне ночного дайнера (якорь тёпло-красноватого акцента СВ). |
| `is_parish_church_spire` | innerscene | [Parish Church With Spire](https://www.innerscene.com/tools/library/3d-parts/parish-church-with-spire-e75f89d4) — Innerscene | CC0-1.0 (aiAllowed=true) | `white-steepled-town-church` | Белая деревянная церквушка со шпилем, чётко прорисованная в западной части скетча Point Pleasant. |
| `is_1960s_camper` | innerscene | [Generic 1960s Split Window Camper](https://www.innerscene.com/tools/library/3d-parts/generic-1960s-split-window-camper-1cc14c6e) — Innerscene | CC0-1.0 (aiAllowed=true) | `vintage-1960s-camper-trailer` | Винтажный автодом/трейлер 1960-х; дополняется обтекаемым алюминиевым прицепом teardrop (отсылка к серебристому трейлеру в СЗ лесу на скетче). |
| `is_teardrop_trailer` | innerscene | [Generic Teardrop Travel Trailer](https://www.innerscene.com/tools/library/3d-parts/generic-teardrop-travel-trailer-601b8038) — Innerscene | CC0-1.0 (aiAllowed=true) | `vintage-1960s-camper-trailer` | Обтекаемый алюминиевый кемпер-прицеп в стиле Airstream прямо на лесной поляне СЗ (виден на скетче в зоне blue!). |
| `is_cottage_pitched` | innerscene | [Cottage With Pitched Roof](https://www.innerscene.com/tools/library/3d-parts/cottage-with-pitched-roof-bc88ab4f) — Innerscene | CC0-1.0 (aiAllowed=true) | `clapboard-appalachian-house` | Аппалачские деревянные дома с двускатными крышами вокруг северного озера и в ЮЗ лощине. |
| `is_bungalow_garage` | innerscene | [Bungalow With Garage](https://www.innerscene.com/tools/library/3d-parts/bungalow-with-garage-ca7f1397) — Innerscene | CC0-1.0 (aiAllowed=true) | `two-car-town-garage` | Гараж/мастерская на 2 машины к северо-востоку от лесного озера (точно совпадает со скетчем!). |
| `is_norway_spruce` | innerscene | [Mature Norway Spruce Tree](https://www.innerscene.com/tools/library/3d-parts/mature-norway-spruce-tree-48c2566f) — Innerscene | CC0-1.0 (aiAllowed=true) | `norway-spruce-ridge-tree` | Густые тёмные аппалачские ели, образующие плотную ночную стену леса на СЗ и З периметре. |
| `is_acoustic_phone_booth` | innerscene | [Acoustic Telephone Booth](https://www.innerscene.com/tools/library/3d-parts/acoustic-telephone-booth-ae00e7f2) — Innerscene | CC0-1.0 (aiAllowed=true) | `retro-payphone-booth` | Винтажная уличная телефонная будка 1960-х со слабым внутренним свечением у дайнера. |
| `is_pad_transformer` | innerscene | [Pad Mounted Distribution Transformer](https://www.innerscene.com/tools/library/3d-parts/pad-mounted-distribution-transformer-c2ef02c1) — Innerscene | CC0-1.0 (aiAllowed=true) | `pad-mounted-transformer` | Промышленный трансформатор подстанции возле складов и бункеров зоны TNT. |
| `is_caution_hv_sign` | innerscene | [Caution High Voltage Sign 178 X 254 Mm](https://www.innerscene.com/tools/library/3d-parts/caution-high-voltage-sign-178-x-254-mm-2d45b5ea) — Innerscene | CC0-1.0 (aiAllowed=true) | `high-voltage-warning-sign` | Предупреждающие таблички «DANGER / TNT AREA / RESTRICTED» на сетчатом заборе. |
| `is_wooden_lifeboat` | innerscene | [Lifeboat](https://www.innerscene.com/tools/library/3d-parts/lifeboat-9b072091) — Innerscene | CC0-1.0 (aiAllowed=true) | `weathered-wooden-rowboat` | Старая деревянная лодка у лесного озера и берега реки Огайо. |
| `ph_pine_tree_01` | polyhaven | [Pine Tree 01](https://polyhaven.com/a/pine_tree_01) — Rob Tuytel, Rico Cilliers | CC0-1.0 (aiAllowed=true) | `appalachian-tall-pine-tree` | Высокие аппалачские сосны западного склона и СЗ периметра (холодная ночная десатурация листвы). |
| `ph_street_lamp_01` | polyhaven | [Street Lamp 01](https://polyhaven.com/a/street_lamp_01) — Josh Dean | CC0-1.0 (aiAllowed=true) | `vintage-streetlamp-post` | Уличные фонари 1960-х вдоль Main Street и подъезда к Серебряному мосту. |
| `ph_electricity_poles` | polyhaven | [Modular Electricity Poles](https://polyhaven.com/a/modular_electricity_poles) — James Ray Cock | CC0-1.0 (aiAllowed=true) | `utility-power-pole-lines` | Деревянные столбы электросети вдоль шоссе и промзоны. |
| `ph_chainlink_fence` | polyhaven | [Modular Chainlink Fence](https://polyhaven.com/a/modular_chainlink_fence) — James Ray Cock, Amal Kumar | CC0-1.0 (aiAllowed=true) | `chainlink-tnt-security-fence` | Ржавый забор из сетки-рабицы с колючей проволокой, огораживающий бывшую военную зону TNT. |
| `ph_concrete_barrier` | polyhaven | [Concrete Road Barrier](https://polyhaven.com/a/concrete_road_barrier) — Amal Kumar | CC0-1.0 (aiAllowed=true) | `concrete-road-barrier` | Бетонные дорожные отбойники у съезда на Серебряный мост (высота `24 UU` — безопасны для ЮВ кромки!). |
| `ph_fire_hydrant` | polyhaven | [Fire Hydrant](https://polyhaven.com/a/fire_hydrant) — Gonçalo Felício | CC0-1.0 (aiAllowed=true) | `fire-hydrant-downtown` | Американский чугунный пожарный гидрант на углу Main Street. |
| `ph_barrel_02` | polyhaven | [Barrel 02](https://polyhaven.com/a/Barrel_02) — Jorge Camacho | CC0-1.0 (aiAllowed=true) | `industrial-metal-oil-drum` | Ржавые химические и топливные бочки у складов зоны TNT. |
| `ph_portable_searchlight` | polyhaven | [Portable Searchlight](https://polyhaven.com/a/portable_searchlight) — Elijah Cragg | CC0-1.0 (aiAllowed=true) | `portable-work-searchlight` | Полевой прожектор у входа в бетонный бункер TNT (носитель холодного света nw-bunker-searchlight-cool). |
| `ph_propane_tank` | polyhaven | [Propane Tank](https://polyhaven.com/a/propane_tank) — Slinc | CC0-1.0 (aiAllowed=true) | `vintage-propane-tank` | Старый газовый баллон у кемпера-прицепа и заднего двора дайнера. |
| `ph_portable_generator` | polyhaven | [Portable Generator](https://polyhaven.com/a/portable_generator) — James Ray Cock | CC0-1.0 (aiAllowed=true) | `portable-field-generator` | Бензиновый генератор на площадке перед бункером TNT. |
| `ph_vintage_radio` | polyhaven | [Vintage Radio Transceiver](https://polyhaven.com/a/vintage_radio_transceiver) — Mateusz Sadek | CC0-1.0 (aiAllowed=true) | `vintage-radio-transceiver` | Армейский ламповый радиопередатчик 1960-х на ящике у бункера (сюжетная отсылка к исследователям Человека-мотылька). |
| `ph_metal_trash_can` | polyhaven | [Metal Trash Can](https://polyhaven.com/a/metal_trash_can) — GurJas Studios | CC0-1.0 (aiAllowed=true) | `metal-trash-can-alley` | Оцинкованный уличный мусорный бак у дайнера и заправки. |
| `proc_diner_facade_shell` | Blender 5.x Procedural | 1960s Small-Town Point Pleasant Brick Main Street & Stainless Diner Facade Shell | Internal CC0 PBR | `retro-1960s-diner-facade` | Угловой фасад ретро-дайнера 1960-х с рифлёной нержавейкой, тёплыми витринами (за которыми видны кабинки is_diner_booth) и кирпичным коммерческим блоком на СВ-периметре. |
| `proc_wet_riverbank_decals` | Blender 5.x Procedural | DBuffer Wet Asphalt Puddles, Ohio River Muddy Bank & Bridge Skid Decals | Internal CC0 PBR | `wet-asphalt-and-riverbank-decal` | Влажные дорожные лужи, следы шин на подъезде к Серебряному мосту и переход кромки реки Огайо в ночной туман (высота 0 UU — безопасны для Южной полосы <=25 UU). |
| `custom_mothman_memorial_statue` | Custom / Tripo3D | Weathered Dark-Steel Mothman Bridge-Pier Sentinel Statue | Project Original | `mothman-memorial-red-eye-statue` | Знаковый символ Пойнт-Плезанта (легендарная статуя Человека-мотылька и одноимённый злодей сценария): тёмная ковано-стальная крылатая фигура с двумя едва тлеющими алыми линзами-глазами, сидящая на бетонном устое у восточной фермы Серебряного моста. |

---

## §8. Черновик `S08ArtBoardProfiles.json` и чеклист приёмки QA

### 8.1 Черновик профиля освещения и доски (`S08ArtBoardProfiles.json`)
```json
{
  "lightProfile": {
    "point-pleasant-night": {
      "units": {
        "point": "candelas",
        "directional": "lux"
      },
      "directional": {
        "name": "key",
        "posUU": [
          -420,
          -190,
          720
        ],
        "rotation": [
          -55,
          30,
          0
        ],
        "intensity": 3.2,
        "colorLinear": [
          0.54,
          0.68,
          0.98
        ],
        "castShadows": true,
        "shadow": {
          "distanceUU": 4600,
          "cascades": 2,
          "contactShadowLength": 0.1
        }
      },
      "sky": {
        "source": "cubemap",
        "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
        "lowerHemisphereIsBlack": false,
        "intensity": 2.5,
        "colorLinear": [
          0.5,
          0.64,
          0.98
        ]
      },
      "fog": {
        "colorLinear": [
          0.14,
          0.19,
          0.34
        ],
        "density": 0.3,
        "heightFalloff": 0.21,
        "heightZ": -310,
        "startDistanceUU": 3700,
        "endDistanceUU": 7400,
        "maxOpacity": 0.85
      },
      "mapGrade": {
        "nightEV": -0.28,
        "nightSaturation": 0.82,
        "lift": 1.66,
        "nightTintLinear": [
          0.97,
          1.0,
          1.04
        ],
        "maskSaturation": 1.36,
        "liftSaturation": 1.24,
        "maskInverseTintLinear": [
          0.96,
          1.02,
          1.03
        ]
      },
      "exposure": {
        "method": "histogram-fixed",
        "ev100": 2.05,
        "minBrightness": 4.14106,
        "maxBrightness": 4.14106,
        "bias": 0.0
      },
      "heroLight": {
        "enabled": true,
        "cameraAzimuthDeg": 90,
        "aimHeight": 0.55,
        "litPedestal": false,
        "key": {
          "lux": 8.5,
          "colorSrgb": "#FFF0DE",
          "innerConeDeg": 22,
          "outerConeDeg": 32,
          "heightMul": 2.5,
          "azimuthDeg": 60,
          "elevationDeg": 42,
          "radiusMul": 2.2,
          "specularScale": 0.34,
          "contactShadowLength": 0.1
        },
        "rim": {
          "lux": 4.25,
          "colorSrgb": "#A8CCFF",
          "innerConeDeg": 16,
          "outerConeDeg": 30,
          "heightMul": 1.0,
          "azimuthDeg": 165,
          "elevationDeg": 22,
          "radiusMul": 2.0,
          "specularScale": 0.68
        },
        "states": {
          "activeMul": 1.15,
          "breathHz": 0.4,
          "breathAmp": 0.04,
          "defeatedMul": 0.0
        }
      },
      "points": [
        {
          "name": "appalachian-moon-pool",
          "role": "cool",
          "at": [
            -0.08,
            -0.05,
            880
          ],
          "intensity": 235,
          "radiusUU": 1600,
          "colorLinear": [
            0.72,
            0.84,
            1.0
          ]
        }
      ]
    }
  },
  "board": {
    "id": "point-pleasant-original",
    "surface": "map-image",
    "srcSize": [
      1637,
      1131
    ],
    "uuPerPx": 0.6666667,
    "k1DistanceMul": 1.25,
    "lightProfile": "point-pleasant-night",
    "mapFrame": {
      "kit": "frame-002-lg",
      "frameUU": 24
    },
    "expect": {
      "spaces": 42,
      "zones": 7,
      "coopMode": "mothman-4-bridges"
    },
    "conceptPaste": {
      "default": "on",
      "mode": "paste",
      "fallbackMode": "lit3d",
      "lights": [
        {
          "name": "ne-downtown-diner-amber",
          "posUU": [
            590,
            -455,
            115
          ],
          "colorSrgb": "#FFA24A",
          "intensity": 58,
          "radiusUU": 420,
          "flickerAmp": 0.06,
          "flickerHz": 4.9
        },
        {
          "name": "se-silver-bridge-crimson",
          "posUU": [
            655,
            315,
            132
          ],
          "colorSrgb": "#FF4248",
          "intensity": 56,
          "radiusUU": 410,
          "flickerAmp": 0.22,
          "flickerHz": 1.13
        },
        {
          "name": "south-tnt-warehouse-lamp",
          "posUU": [
            175,
            485,
            82
          ],
          "colorSrgb": "#FF8844",
          "intensity": 42,
          "radiusUU": 350,
          "flickerAmp": 0.11,
          "flickerHz": 3.7
        },
        {
          "name": "nw-bunker-searchlight-cool",
          "posUU": [
            -620,
            -390,
            98
          ],
          "colorSrgb": "#8CC4FF",
          "intensity": 40,
          "radiusUU": 360,
          "flickerAmp": 0.09,
          "flickerHz": 5.3
        },
        {
          "name": "west-chapel-porch-lantern",
          "posUU": [
            -650,
            140,
            86
          ],
          "colorSrgb": "#FFBC72",
          "intensity": 34,
          "radiusUU": 320,
          "flickerAmp": 0.07,
          "flickerHz": 4.1
        }
      ]
    }
  }
}
```

### 8.2 Чеклист приёмки (`layout_check.py` + `-Bench` K1 / K2×1.6 / K2×2.5)
- [ ] **Плита 4K (`T_PointPleasant_Map_BC_4K`):** логотип *UNMATCHED ADVENTURES: MOTHMAN* в ЮЗ углу удалён (inpaint), `srcSize = [1637, 1131]`, `uuPerPx = 2/3` (`1091.333 × 754 UU`), `GameMask_4K` с `+6 px` гало.
- [ ] **Рамка и поднос `T2-LG`:** `ASSET-MAP-FRAME-002-LG` (`|X|≤569.67, |Y|≤401.00`), ни один 3D-проп и Niagara-эмиттер не пересекает `|X|≤571.67, |Y|≤403.00`.
- [ ] **Южная ближняя полоса:** все объекты в `Y > 401.0, |X| < 569.67` строго `≤ 25 UU`; зазор до всех 42 кругов `≥ 4 px` на `K1 (3056 UU)` и зумах `300..3762 UU`.
- [ ] **Свет и тени:** `1` направленный ключ `[-55, 30, 0]` (`CSM 4600 UU`) + ровно `6` точечных без теней; `EV100 = 2.05`; `heroLight.litPedestal = false`.
- [ ] **Ворота качества `T1–T5 / D1–D6 / G5 / G8`:** минимальный смежный `ΔE76` (`pink↔burgundy`, `blue↔blue-light`, `brown↔green`) **`≥ 23.2`**; `D3 ≤ 0.5%`; `D4edge ≥ 1.15`; `K1 GPU ≤ 2.60 ms` (`paste`), суммарный бюджет треугольников окружения `≤ 450k`, 60 FPS (`p95 ≤ 16.7 ms`).
