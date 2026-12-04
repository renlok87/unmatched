# Raptor Paddock (Загон велоцирапторов) — Визуальный аудит и производственный чертёж (Marmoreal-Grade)

**Дата аудита:** 2026-12-04  
**Карта:** `raptor-paddock` (`Raptor Paddock` / «Загон велоцирапторов»)  
**Набор и герои:** *Jurassic Park — InGen vs. Raptors* — **Robert Muldoon** (+ 3 InGen Workers, 8 Trap tokens), **Velociraptors** (3 хищника)  
**Формат доски:** компактная 2-игровая (`1337×742 px`, `400×230 мм`), **28 клеток**, **6 зон**, **6 односторонних путей**  
**Связанные файлы набора:** [`map.json`](map.json), [`props.json`](props.json), [`sourcing.json`](sourcing.json)  
**Референс-изображение (не коммитится в git по ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/UwnVaagt0fbTu0cm-PZ9A.webp`  
**Эталон визуального качества:** Marmoreal (`bench-K1-1920x1080.jpg`) + Soho Review-28 + ENV-MAPS (`S08ArtBoardProfiles.json` rev 28).

---

## §1. Аудит локации, скетча и игровой механики

### 1.1. Идентичность и нарратив локации
Загон велоцирапторов на острове Исла-Нублар — это заглублённый бруталистский бетонный бункер-кормушка, вырубленный прямо посреди густых влажных тропических джунглей Коста-Рики:
- **Центр — заглублённая бетонная яма загона**: массивные скошенные стены из монолитного бетона со следами опалубки и тропического мха, внутренний наклонённый вовнутрь электрифицированный забор на 10 000 В и густые влажные папоротники с грязью на дне (коричневая зона).
- **Северо-Запад и Запад — периметр егеря Роберта Малдуна и InGen**: бетонная смотровая башня с четырёхскатной пирамидальной крышей, внешняя бетонная лестница со стальными поручнями, стальная кран-лебёдка для спуска корма, песчано-глинистая техническая площадка с бетонными отбойниками, транспортным контейнером раптора и снаряжением егеря.
- **Восток, Северо-Восток и Юго-Восток — дикие джунгли и силовая инфраструктура**: плотная стена пальм, веерных равенал, монстер и диких бананов, подступающая прямо к парапету; на стыке СВ-дорожки и зелени — пара жёлтых промышленных бочек ГСМ, моторизованные ворота шлюза, дизель-генератор 100 кВА и опора ЛЭП.

### 1.2. Разбор исходного скетча (`raptor-paddock.webp`, `1337×742 px`)
Визуальный осмотр официального поля фиксирует все ключевые ориентиры и элементы:
1. **Восьмиугольный заглублённый бетонный загон (центр-лево, диагональ СЗ→ЮВ)**: ступенчатые светло-серые бетонные стены-парапеты, внутренний периметральный забор с направленными вовнутрь стальными консолями и рядами высоковольтных тросов, а на дне — плотный ковёр тропических пальм, папоротников и влажной земли.
2. **Смотровая башня с пирамидальной крышей (СЗ-угол бункера)**: стоит под тройной клеткой (`gray/brown/blue`), к ней с запада подходит внешняя бетонная лестница, на север уходит деревянно-стальной настил обслуживания, а по краям парапета видны тёмные корпуса прожекторов.
3. **6 односторонних оранжевых стрелок спуска внутрь загона**: все 6 оранжевых стрелок направлены **СТРОГО ВНУТРЬ** центральной коричневой ямы загона с окружающих возвышенных дорожек:
   - С северного парапета (`brown/blue` → верхняя правая клетка ямы);
   - С восточного парапета (`blue` → верхняя правая и нижняя правая клетки ямы — 2 стрелки из одного узла);
   - С ЮЗ-парапета со стартом `2` (`gray/brown` → верхняя левая и нижняя левая клетки ямы — 2 стрелки);
   - С южной бетонной площадки (`gray` → нижняя левая клетка ямы).
4. **Две жёлтые 200-литровые бочки ГСМ**: отчётливо видны в верхнем правом квадранте на песчаном островке между бирюзово-серыми (`blue`) и зелёными (`green`) клетками джунглей.
5. **Бетонная служебная рампа/мостик (ЮВ-угол загона)**: плоская светлая бетонная перемычка, ведущая через угол стены в зону `gray`/`blue`.
6. **Стартовые позиции**: **`1`** — в СВ-углу зелёных джунглей; **`2`** — на ЮЗ-парапете (`gray/brown`).
7. **6 визуальных зон**: `biege` (потрескавшийся песочный суглинок на Западе, 3 кл.), `gray` (крапчатый бетон Ю/ЮЗ и СЗ-башни, 7 кл.), `brown` (тёмная терракотовая грязь с опадом — 4 клетки внутри ямы + 3 клетки верхнего/левого парапета), `blue` (приглушённая серо-бирюзовая галька/щебень СВ/В-дорожки, 6 кл.), `green` (насыщенные тропические листья пальм СВ-джунглей, 5 кл.), `yellow` (золотисто-оливковая листва ЮВ-джунглей, 4 кл.).
8. **Логотипы на удаление (inpaint при сборке `T_RaptorPaddock_Map_BC_4K`)**: `UNMATCHED | RAPTOR PADDOCK` (низ-лево) и `JURASSIC PARK` (низ-право).

### 1.3. Игровая механика и статус топологии
| Параметр | Значение |
|---|---|
| Статус топологии в репозитории | **Не скомпилирована** (`backend/prisma/fixtures/boards/raptor-paddock.topology.json` отсутствует — требуется оцифровка графа `28` клеток / `6` зон) |
| Официальная механика **односторонних путей (One-Way Paths)** | По официальным правилам Restoration Games (*Jurassic Park: InGen vs. Raptors*): бойцы могут **перемещаться** по оранжевой стрелке (как при манёвре, так и при принудительном движении от эффектов карт) **ТОЛЬКО в направлении стрелки** (внутрь ямы, без подъёма обратно против стрелки; выход из ямы — только через обычные проходы СЗ/З/ЮВ). При этом клетки, соединённые односторонней стрелкой, **ОСТАЮТСЯ СМЕЖНЫМИ для атак и эффектов** — стрелка ограничивает исключительно движение, но не бой, не смежность и не зоны! *(Примечание для кросс-матчей: Крупные бойцы вроде T. Rex игнорируют односторонние стрелки.)* |
| Требование к `FS08BoardModel` | Добавить опциональный флаг `directedFrom -> directedTo` на рёбрах графа и визуальный маркер направления на `T_RaptorPaddock_Map_BC_4K` (`GameMask_4K` сохраняет яркость оранжевых стрелок `≥ ΔE76 30` от бетона). |

---

## §2. Пространственная анатомия диорамы (компактный формат 2p `1337×742`)

### 2.1. Точные геометрические расчёты (`2/3 UU/px` + поднос `T2`)
В отличие от стандартных 4-игровых карт вроде Marmoreal (`1337×866 px` = `891.333 × 577.333 UU`), **Raptor Paddock** — компактная 2-игровая карта **`1337×742 px`**, что даёт **дополнительные `+41.34 UU` глубины на Северном и Южном фартуках** единого подноса `T2`:

| Геометрический параметр | Стандарт 4p (Marmoreal `1337×866`) | Компакт 2p (`raptor-paddock` `1337×742`) |
|---|---|---|
| Игровая плита (`plateW × plateH`, `2/3 UU/px`) | `891.333 × 577.333 UU` (`\|X\| ≤ 445.667, \|Y\| ≤ 288.667`) | **`891.333 × 494.667 UU`** (`\|X\| ≤ 445.667, \|Y\| ≤ 247.333`) |
| Рамка диорамы `ASSET-MAP-FRAME-002` (`frameUU = 24 UU`) | `939.333 × 625.333 UU` (`\|X\| ≤ 469.667, \|Y\| ≤ 312.667`) | **`939.333 × 542.667 UU`** (`\|X\| ≤ 469.667, \|Y\| ≤ 271.333`) |
| Запретная зона пивотов пропсов / Niagara (`+2 UU` скобы) | `\|X\| ≤ 471.667, \|Y\| ≤ 314.667` | **`\|X\| ≤ 471.667, \|Y\| ≤ 273.333`** |
| Единый поднос `T2` (`halfX=780, halfY=470, offsetY=-45`) | `X ∈ [-780, +780], Y ∈ [-515, +425]` | `X ∈ [-780, +780], Y ∈ [-515, +425]` |
| **Северный фартук (`-Y`, дальний план)** | `202.33 UU` | **`243.67 UU`** (`Y ∈ [-515, -271.333]`) |
| **Южный фартук (`+Y`, ближняя полоса, кап `≤ 25 UU`)** | `112.33 UU` | **`153.67 UU`** (`Y ∈ [+271.333, +425]`) |
| **Западный / Восточный фартуки (`±X`)** | `310.33 UU` | **`310.33 UU`** (`\|X\| ∈ [469.667, 780]`) |
| Камера K1 (`k1_mock.s08_fit_distance`, `k1DistanceMul=1.25`) | `fit 1872.16` → `D0 2340.19`, `K2×1.6 1462.62`, `maxOut 2880.24` | **`fit 1796.22` → `D0 2245.28 UU`**, **`K2×1.6 1403.30 UU`**, **`maxOut 2763.42 UU`** |

### 2.2. Выбор режима задника (`paste` по умолчанию, `lit3d` — откат)
- **Режим по умолчанию — `paste` (ENV-BACKDROP-RULES EN-18)**: зарегистрированная концепт-плита 8K/4K (`M_ConceptPaste` + `AnimMask` RGBA) вокруг 4K-игровой плиты `T_RaptorPaddock_Map_BC_4K`, дополненная ~38 внешними 3D-пропсами на всех 4 фартуках (без дублирования нарисованных объектов 3D-двойниками). Компактная плита и глубокий северный фартук (`243.67 UU`) позволяют вынести всю монументальную архитектуру (башню, кран-балку, ворота, пальмы) в чистую 3D-зону без риска параллакс-артефактов. При `T5 > 6 px` на K2×1.6 — стандартный откат в `lit3d`.
- **Раскладка по сторонам света**:
  - **Север (`-Y`, `243.67 UU`)**: СЗ-бетонная смотровая башня (`concrete-watchtower-nw`) с прожектором, рупором и камерой CCTV; центрально-северный бетонный бруствер (`bunker-parapet-wall`), решётчатый стальной настил (`steel-catwalk-platform`) и кормовая кран-лебёдка (`feeding-crane-hoist`); СВ — моторизованные ворота шлюза (`containment-sliding-gate`), жёлтые бочки ГСМ (`hazard-oil-drums`), оранжевый маячок (`warning-amber-beacon`) и опора ЛЭП.
  - **Запад (`-X`, `310.33 UU`)**: песчано-глинистая площадка погрузки — бетонная лестница доступа (`concrete-access-stairs`), транспортный контейнер раптора (`raptor-transport-crate`), бетонные отбойники (`concrete-jersey-barrier`), ящик егеря Малдуна (`muldoon-ranger-gear-crate`), контейнеры InGen и обрамляющие пальмы/валуны.
  - **Восток (`+X`, `310.33 UU`)**: плотная многоярусная стена тропических джунглей (`jungle-palm-tall`, `tropical-fan-palm`, `jungle-canopy-tree`, `monstera-banana-understory`, `jungle-shrub-thicket`, `hanging-jungle-vines`) + техническая площадка с дизель-генератором 100 кВА (`diesel-backup-generator`), силовым щитом (`high-voltage-switchgear`), канистрами и гофрированной будкой (`corrugated-utility-shed`).
  - **Юг (`+Y`, `153.67 UU`, СТРОГИЙ КАП ВЫСОТЫ `≤ 25 UU` на `Y > 271.333, |X| < 469.667`)**: низкий вулканический базальтово-грязевой откос (`south-mud-volcanic-skirt`, верх **`≤ 22 UU`**, спад вниз до `-230 UU`), дренажный коллектор (`concrete-drainage-culvert`, `≤ 21 UU`), кейс капканов Малдуна (`ingen-trap-snare-kit`, `≤ 14 UU`), замшелый валежник (`fallen-jungle-deadwood`, `≤ 20 UU`) и следы когтей велоцираптора в мокрой грязи (`raptor-claw-mud-tracks`, **`≤ 10 UU`**).

### 2.3. Жёсткие правила `layout_check.py`
- Зазор OBB каждого пропса от всех 28 кругов клеток: **`≥ 4 px`** на K1 (`D0 = 2245.28 UU`), K2×1.6 (`1403.30 UU`) и всех зумах колеса (`300..2763.42 UU`).
- Высокие пропсы (`> 120 UU`: пальмы, полог, башня, кран-балка) размещаются ТОЛЬКО на Севере (`Y < -325`) и дальних флангах (`|X| > 530`).
- Тень от ключа `[-55, 30, 0]` падает к `+X/+Y` (ЮВ): у пропсов на СЗ/Западе ближе `90 UU` к рамке (`concrete-access-stairs`, ближайшие пальмы СЗ) выставлять `castShadow: false` или отводить пивот глубже на запад (`X ≤ -575`), чтобы тени не накрывали западные бежевые и серые клетки.
- Все 5 Niagara-эмиттеров строго вне `|X| ≤ 471.667, |Y| ≤ 273.333`.

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1. Материальный язык и переходы
- **Бруталистский бетон Исла-Нублар** (`Concrete031`, `Concrete042C`, `Concrete046`, `concrete_moss`): холодно-серый матовый бетон (`roughness 0.72–0.88`) с вертикальными влажными потёками зелёного мха и сколами до арматуры по граням.
- **Промышленный металл и 10 000 В** (`Metal038`, `Metal009`, `MetalWalkway014`, `Fence007A`, `Rust009`, `rusty_painted_metal`, `Rope002`): оцинкованная сталь с солевой коррозией влажных тропиков (`roughness 0.35–0.65`), сколотая сигнально-жёлтая краска (`#D4A226`) на бочках, кране и табличках.
- **Тропический грунт и джунгли** (`Ground071`, `brown_mud_leaves_01`, `Rock058`, `Rock059`, `Moss002`, `palm_bark`, `LeafSet024`): контраст между вытоптанной суховатой песочно-охристой глиной западного подъезда (`roughness 0.78–0.88`) и тёмной влажной грязью с опадом в яме и дренажном откосе (`roughness 0.18–0.32`), плюс восковой блеск влажных листьев пальм и монстер (`roughness 0.28–0.42`).

### 3.2. Повторно используемые материалы проекта (`docs/art-pipeline/material-library/sources.json`, CC0)
`Bark012`, `Moss002`, `Ground076`, `LeafSet024`, `Rock058`, `Planks023A`, `Wood051`, `Metal038`, `Metal009`, `Metal048A`, `Leather030` (все 11 — без дублирования в `newPbrTextures`).

### 3.3. Новые проверенные CC0 PBR-текстуры (AmbientCG & Poly Haven, 2K)
- **AmbientCG CC0 (17 наборов, 100% проверены через API)**: `Concrete031` (bunker concrete), `Concrete042C` (damaged rebar concrete), `Concrete046`, `Concrete048`, `Concrete049`, `MetalWalkway014`, `MetalWalkway013`, `Fence007A` (chain-link alpha), `Fence008A` (welded mesh alpha), `CorrugatedSteel009`, `Rust009`, `MetalPlates013`, `Rope002` (braided steel cable), `Rock059`, `Bark008`, `Bark013`, `Ground071`.
- **Poly Haven Textures CC0 (5 наборов, проверены через API)**: `concrete_moss`, `rusty_painted_metal`, `rusty_corrugated_iron`, `brown_mud_leaves_01`, `palm_bark`.

### 3.4. Микро-сторителлинг
- Три серповидных следа когтей велоцираптора с дождевой водой в грязи южного откоса (`raptor-claw-mud-tracks`) + открытый кейс с петлями капканов егеря (`ingen-trap-snare-kit`).
- Царапины когтей на внутренней стороне стального контейнера (`raptor-transport-crate`) и помятые жёлтые бочки ГСМ на границе СВ-джунглей точно как на скетче.
- Снаряжение Роберта Малдуна (винтовка, патронный цинк, бинокль, полевая рация) у подножия СЗ-лестницы.

---

## §4. Архитектура освещения и контроль читаемости (`ΔE76 ≥ 23.2`)

### 4.1. Концепция освещения и строгий бюджет (`1 Directional + 6 Point MAX`)
- **Рендер**: DX12 / SM6 + Lumen + TSR 100%, фиксированная экспозиция **`EV100 = 2.05`** (`histogram-fixed`, `min = max = 4.14106`, `bias = 0.0`).
- **Directional Key Light (единственный с тенями)**: `rotation: [-55, 30, 0]`, `intensity: 5.10 lux`, `colorLinear: [1.0, 0.93, 0.78]` (душное тропическое солнце сквозь высокую влажную облачность), `CSM distanceUU: 3600`, `cascades: 2`, `contactShadowLength: 0.08`.
- **SkyLight**: `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity: 2.75`, `colorLinear: [0.62, 0.78, 0.96]` (прохладный влажный небесный купол джунглей).
- **Point Lights (ровно 6 без теней: 1 в профиле + 5 строго за рамкой `|X| > 471.67` или `|Y| > 273.33`)**:

| # | ID источника | Слой | Позиция `[X, Y, Z]` (UU) | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp / hz`) | Роль и контроль Jaccard `< 0.5` |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `nublar-canopy-pool` | Profile (`at`) | `[0.0, 0.0, 740]` | linear `[0.84, 0.92, 1.0]` | 175 | 1220 | нет | Широкий прохладный верхний пул; держит `surround/map ≈ 0.66` |
| 2 | `watchtower-floodlight-nw` | Layout (NW) | `[-525, -355, 215]` | `#FFE2A8` | 76 | 440 | нет | Галогеновый прожектор СЗ-башни, высвечивающий бетонную крышу, ступени и контейнер раптора |
| 3 | `feeding-crane-worklamp-n` | Layout (N) | `[-85, -370, 195]` | `#FFD07A` | 68 | 410 | `0.06 / 4.7` | Рабочая лампа на стальной кран-балке и решётчатом настиле Севера |
| 4 | `hazard-beacon-ne` | Layout (NE) | `[380, -345, 118]` | `#FF7A2E` | 52 | 340 | `0.26 / 1.43` | Импульсный оранжевый аварийный маячок 10 000 В у СВ-ворот и жёлтых бочек ГСМ |
| 5 | `generator-lamp-e` | Layout (E) | `[555, 85, 108]` | `#FFB45C` | 46 | 330 | `0.08 / 5.1` | Настенный фонарь в решётке над восточным дизель-генератором и силовым щитом |
| 6 | `jungle-mist-cool-se` | Layout (SE) | `[535, 225, 150]` | `#86C4B8` | 44 | 390 | `0.03 / 0.31` | Прохладный влажный рефлекс тропических джунглей на ЮВ-пальмах и дренажном откосе |

### 4.2. Hero Light Rig (Lighting Channel 1, `litPedestal: false`)
- **H-key**: `lux: 8.0`, `colorSrgb: "#FFF3E4"`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.36`, `contactShadowLength: 0.1`.
- **H-rim**: `lux: 4.0`, `colorSrgb: "#B2D4FF"` (холодная небесная кромка чётко отделяет буро-пятнистых велоцирапторов и хаки Малдуна от зелёных и терракотовых зон), `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.75`.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`, `litPedestal: false`.

### 4.3. Fog, `mapGrade` и измеренный аудит разделения зон (`ΔE76 ≥ 23.2`)
- **ExponentialHeightFog**: тёпло-влажная сине-зелёная дымка тропического острова позади компактной доски — `colorLinear: [0.18, 0.26, 0.30]`, `density: 0.22`, `heightFalloff: 0.22`, `heightZ: -250`, `startDistanceUU: 2790`, `endDistanceUU: 6200`, `maxOpacity: 0.56` (volumetric OFF).
- **CIELAB `ΔE76` (измерено напрямую по медианным пикселям кругов `raptor-paddock.webp`)**:

| Пара зон | Смежность на доске | Исходный `ΔE76` | Уровень риска | Мера защиты (`mapGrade`) |
|---|---|---:|---|---|
| **`gray` (`#A78E7C`) ↔ `blue` (`#89AB9A`)** | **ДА** (СЗ тройная клетка, ЮВ-мостик) | **23.99** | **ВЫСОКИЙ** (`+0.79` запас!) | `maskSaturation: 1.28`, `maskInverseTintLinear: [0.97, 1.00, 1.05]` — усиливает цианово-бирюзовый оттенок `blue` против нейтрального бетона `gray` |
| **`biege` (`#EFCAAC`) ↔ `gray` (`#A78E7C`)** | **ДА** (западная сплит-клетка) | **24.02** | **ВЫСОКИЙ** (`+0.82` запас!) | Не допускать жёлтого пересвета на `gray` (прожектор СЗ строго вне рамки); `nightEV: -0.16`, `lift: 1.34` сохраняют разрыв по светлоте `ΔL* = 22.9` |
| `biege` (`#EFCAAC`) ↔ `blue` (`#89AB9A`) | нет | 32.66 | Низкий | Не смежны |
| `gray` (`#A78E7C`) ↔ `brown` (`#8F481F`) | ДА (ЮЗ-старт `2`, односторонние пути) | 38.30 | Безопасно | Сохранить чёткую обводку оранжевых стрелок |
| `green` (`#4C942C`) ↔ `yellow` (`#C8A220`) | ДА (В/ЮВ сплиты) | 49.95 | Безопасно | Тёмная обводка `#14110C` `1.5 UU` для золотого кольца досягаемости `#FFC857` на `yellow` и `biege` (`ΔL* ≥ 30`) |

---

## §5. Живое движение, VFX и эмбиент-аудио

### 5.1. Внешние Niagara-системы (строго вне `|X| ≤ 471.67, |Y| ≤ 273.33`, CPU-детерминированные)
| ID эмиттера | Система Niagara | Позиция `[X, Y, Z]` (UU) | Назначение и параметры | `reducedMotion` |
|---|---|---|---|---|
| `electric-fence-sparks-ne` | `/Game/EnvKit/FX/NS_Env_ElectricSparks` *(из `FreeParticle_SoftTofu`, CC BY 4.0)* | `[395, -335, 92]` | Короткие голубовато-белые искры (`SpawnRate 0.8/s`, всплески раз в `4–8 с`) на изоляторах СВ-забора 10 000 В | `off` |
| `electric-fence-sparks-n` | `/Game/EnvKit/FX/NS_Env_ElectricSparks` | `[-120, -340, 88]` | Редкий разряд на северном угловом изоляторе за кран-балкой | `off` |
| `tropical-pollen-insects` | `/Game/EnvKit/FX/NS_Env_FirefliesDot` | `[510, -180, 75]` и `[520, 140, 62]` | Мягкая тропическая мошкара/пыльца в влажном воздухе (`≤ 20` шт., без ореолов, `≥ 80 UU` от фонарей) | `off` |
| `jungle-falling-frond-bits` | `/Game/EnvKit/FX/NS_Env_OakLeaves` *(перекрас `NS_leaf`)* | `[540, -90, 195]` | Медленно планирующие тропические листья и пыльца с восточного полога (`SpawnRate 2.4/s`, `≤ 24` активных) | `off` |
| `south-drainage-humidity-mist` | `/Game/EnvKit/FX/NS_Env_ForestMist` | `[0, 355, -18]` | Низкая полупрозрачная тропическая дымка вдоль южного вулканического откоса (`opacity 0.16`, `ΔL* 2–6`) | `off` |

### 5.2. `AnimMask` RGBA, ветер (`MPC_EnvScene`) и покачивание пропсов
- **`AnimMask` RGBA (для `paste`)**: `R` — пульсация оранжевого маячка `1.43 Hz` и лампы генератора (`8–16%`); `G` — влажный ветер пальмовых крон и монстер (`ampPx 0.45 @ 0.22 Hz`, G7 `3–20%` в кронах, `≤ 0.1%` вне крон); `B` — дрейф тропического тумана на южном откосе (`opacity 0.18`); `A` — маскированная зона спавна листьев.
- **Покачивание 3D-акторов (`anims`)**: камера CCTV (`±14° @ 0.11 Hz` медленный скан периметра), цепи кормовой кран-лебёдки (`1.1° @ 0.28 Hz`), папоротники периметра (`1.0–1.6° @ 0.24 Hz`).

### 5.3. Эмбиент-аудио и музыка (`02-audio-design.md` §4.8)
- **Шина `Ambience`**: по умолчанию 60%, в бою `-4 dB`, на паузе `-10 dB`, отключена в `-Bench` и `reducedMotion`.
- **Стерео-постель (`AMB-RAP-BED`, 90 с бесшовный луп, `-38 LUFS`)**: плотный влажный фон тропического леса Коста-Рики (цикады, далёкий шум крон, низкий ровный гул дизель-генератора 60 Гц).
- **Точечные звуки (ровно 3 слота, `-30 ± 3 LUFS`, фиксированная панорама)**:
  1. `AMB-RAP-FENCE-HUM` (панорама `+0.48`, СВ-забор, интервал `14–32 с`): сухой электрический треск/щелчок высоковольтного изолятора синхронно с искрами.
  2. `AMB-RAP-JUNGLE-CALLS` (панорама `+0.70`, восточные джунгли, интервал `22–50 с`): крики тропических птиц (тукан/оропендола) и порыв ветра в пальмах.
  3. `AMB-RAP-CRANE-CREAK` (панорама `-0.15`, северная кран-балка, интервал `30–65 с`): глухое металлическое позвякивание цепей лебёдки и шорох вентилятора бункера.
- **Запреты эмбиента**: **ЗАПРЕЩЕНЫ** рык/шипение велоцирапторов, щелчки затвора дробовика/винтовки и срабатывание капканов (конфликт с боевыми SFX и VO).
- **Музыка**: тоника **A** (ля-фригийский, напряжённый пульс перкуссии и низких струнных); частотный вырез: чище выше `6 kHz` под цикад и в полосе `100–240 Hz` под гул генератора.

---

## §6. Полный набор пропсов (`props.json`: 38 пропсов, 0 кредитов Tripo)

**Распределение по маршрутам получения (`38` / `38`):**
- `reuse_existing`: **6**
- `free_direct`: **16**
- `free_kitbash`: **14**
- `blender_procedural`: **2**
- `custom_tripo`: **0**

| Ключ (`key`) | Название | Приор. | Роль | `sizeM` (Ш×Г×В, м) | Игровая высота (UU) | Размещение | Трис max | Маршрут |
|---|---|---:|---|---|---:|---|---:|---|
| `concrete-watchtower-nw` | Бетонная смотровая башня СЗ | P0 | hero | `4.20×4.20×6.20` | 186 | `perimeter_nw` | 16 000 | `free_kitbash` |
| `bunker-parapet-wall` | Бетонный бруствер загона | P0 | backdrop | `6.00×1.40×3.20` | 96 | `perimeter_n` | 12 000 | `free_kitbash` |
| `electric-paddock-fence` | Электрифицированное ограждение загона | P0 | hero | `3.60×0.80×4.20` | 126 | `perimeter_ring` | 10 000 | `free_kitbash` |
| `feeding-crane-hoist` | Кормовой стальной кран-лебёдка | P0 | hero | `4.40×2.20×5.20` | 156 | `perimeter_n` | 12 000 | `free_kitbash` |
| `concrete-access-stairs` | Бетонная лестница доступа | P0 | dressing | `2.20×3.40×2.00` | 60 | `perimeter_w` | 6 500 | `free_direct` |
| `steel-catwalk-platform` | Стальной настил и трап обслуживания | P0 | hero | `3.80×1.50×3.20` | 96 | `perimeter_n` | 11 000 | `free_kitbash` |
| `containment-sliding-gate` | Моторизованные ворота шлюза | P0 | hero | `4.80×0.80×3.20` | 96 | `perimeter_ne` | 9 500 | `free_direct` |
| `paddock-floodlight-mast` | Мачта с двойным прожектором | P0 | animated | `0.90×0.70×3.40` | 102 | `perimeter_nw` | 5 500 | `free_direct` |
| `jungle-palm-tall` | Высокая тропическая пальма Исла-Нублар | P0 | backdrop | `5.50×5.50×11.50` | ~207 *(0.18×)* | `perimeter_e` | 65 000 | `free_direct` |
| `tropical-fan-palm` | Веерная тропическая пальма (Равенала) | P0 | backdrop | `4.50×2.20×7.50` | ~135 *(0.18×)* | `perimeter_ne` | 35 000 | `free_direct` |
| `jungle-canopy-tree` | Тропическое дерево полога джунглей | P0 | backdrop | `7.50×7.50×11.00` | ~198 *(0.18×)* | `perimeter_e` | 80 000 | `free_direct` |
| `tropical-fern-cluster` | Заросли тропических папоротников | P0 | dressing | `1.50×1.50×0.85` | 26 | `perimeter_ring` | 4 000 | `reuse_existing` |
| `monstera-banana-understory` | Монстера и тропические бананы | P0 | dressing | `2.20×2.00×2.40` | 72 | `perimeter_e` | 12 000 | `free_kitbash` |
| `south-mud-volcanic-skirt` | Южный вулканический откос дренажа | P0 | backdrop | `6.00×2.20×0.72` | **≤ 22** | `perimeter_s_near` | 16 000 | `free_kitbash` |
| `hazard-oil-drums` | Жёлтые бочки ГСМ (ориентир скетча) | P1 | hero | `1.30×0.90×0.92` | 28 | `perimeter_ne` | 4 000 | `free_direct` |
| `warning-amber-beacon` | Сигнальный маячок высокого напряжения | P1 | animated | `0.35×0.35×0.65` | 20 | `perimeter_ne` | 3 500 | `free_direct` |
| `diesel-backup-generator` | Дизель-генератор резервного питания | P1 | hero | `2.80×1.30×1.80` | 54 | `perimeter_e` | 12 000 | `free_kitbash` |
| `high-voltage-switchgear` | Высоковольтный распределительный щит | P1 | dressing | `1.10×0.65×1.75` | 52 | `perimeter_e` | 4 500 | `free_direct` |
| `high-voltage-warning-sign` | Табличка «10 000 ВОЛЬТ — ОПАСНО» | P1 | dressing | `0.95×0.12×1.35` | 40 | `perimeter_ring` | 2 000 | `blender_procedural` |
| `raptor-transport-crate` | Стальной транспортный контейнер раптора | P1 | hero | `3.20×1.70×2.20` | 66 | `perimeter_nw` | 10 000 | `free_kitbash` |
| `concrete-jersey-barrier` | Бетонный дорожный отбойник | P1 | dressing | `2.40×0.70×0.95` | 28 | `perimeter_w` | 3 000 | `free_direct` |
| `cctv-surveillance-mast` | Камера видеонаблюдения на мачте | P1 | animated | `0.45×0.60×3.60` | 108 | `perimeter_nw` | 3 800 | `free_direct` |
| `utility-power-pole` | Опора ЛЭП с кабелями питания | P1 | backdrop | `1.40×0.90×6.80` | 204 | `perimeter_ne` | 7 500 | `free_direct` |
| `muldoon-ranger-gear-crate` | Снаряжение егеря Малдуна | P1 | hero | `1.20×0.85×0.95` | 28 | `perimeter_w` | 8 500 | `free_kitbash` |
| `ingen-supply-crates` | Грузовые ящики и палеты InGen | P1 | dressing | `1.60×1.30×1.05` | 32 | `perimeter_nw` | 4 500 | `reuse_existing` |
| `jungle-shrub-thicket` | Густой тропический подлесок | P1 | dressing | `2.40×2.00×1.40` | 42 | `perimeter_e` | 12 000 | `reuse_existing` |
| `hanging-jungle-vines` | Тропические лианы на бетоне и заборе | P1 | dressing | `1.80×0.50×2.80` | 84 | `perimeter_ring` | 6 000 | `reuse_existing` |
| `volcanic-moss-boulders` | Вулканические валуны во мху | P1 | dressing | `1.90×1.50×1.10` | 33 | `perimeter_ring` | 4 000 | `reuse_existing` |
| `concrete-drainage-culvert` | Бетонный дренажный коллектор | P1 | dressing | `1.60×1.20×0.70` | **≤ 21** | `perimeter_s_near` | 3 500 | `free_kitbash` |
| `caged-bulkhead-sconce` | Промышленный светильник в решётке | P2 | animated | `0.35×0.35×0.50` | 15 | `perimeter_e` | 2 500 | `free_direct` |
| `pa-megaphone-alarm` | Рупор оповещения и сирена тревоги | P2 | dressing | `0.55×0.55×0.50` | 15 | `perimeter_nw` | 2 800 | `free_kitbash` |
| `fuel-jerrycans-propane` | Канистры с топливом и баллоны | P2 | dressing | `1.10×0.75×0.80` | 24 | `perimeter_e` | 3 500 | `free_direct` |
| `maintenance-tool-cart` | Тележка с инструментом механика | P2 | dressing | `1.10×0.80×1.15` | 34 | `perimeter_ne` | 4 500 | `free_kitbash` |
| `corrugated-utility-shed` | Гофрированный сарай трансформаторной | P2 | backdrop | `2.80×2.20×2.50` | 75 | `perimeter_e` | 9 500 | `free_direct` |
| `ingen-trap-snare-kit` | Ящик капканов и сетей InGen | P2 | dressing | `0.90×0.70×0.45` | **≤ 14** | `perimeter_s_near` | 3 000 | `free_kitbash` |
| `safety-ladder-extinguisher` | Приставная лестница и огнетушитель | P2 | dressing | `0.75×0.55×2.90` | 87 | `perimeter_nw` | 3 500 | `free_direct` |
| `fallen-jungle-deadwood` | Замшелый валежник джунглей | P2 | dressing | `2.20×1.10×0.65` | **≤ 20** | `perimeter_s_near` | 4 000 | `reuse_existing` |
| `raptor-claw-mud-tracks` | Следы когтей велоцираптора в грязи | P2 | dressing | `1.10×1.50×0.14` | **≤ 4** | `perimeter_s_near` | 2 000 | `blender_procedural` |

---

## §7. Реалистичный бесплатный 3D-сорсинг (`sourcing.json`)

Все модели Poly Haven CC0 (`polyhaven.com`), Innerscene CC0 (`innerscene.com`), текстуры AmbientCG CC0 (`ambientcg.com`) и выборочные Sketchfab CC-BY 4.0 проверены напрямую через живые API (2026-12-04). **Строго исключены NoAI-паки** (`Megaplant_Library`, `StyleHex_Studio`, Quixel Megascans/Megaplants, `Palms Pack 01 Trachycarpus`, Glowbox3D).

> **Обязательный предимпорт-гейт Sketchfab (`sketchfabPreImportGate`)**: все указанные UID Sketchfab прошли проверку тегов в живом `v3/search` (0 тегов `noai`/`stylized`/`cartoon`/`toy`/`createdwithai`, `isDownloadable=true`, `CC-BY-4.0`) и верификацию URL через `sketchfab.com/oembed` (`HTTP 200`). Поскольку эндпоинт `/v3/models/<uid>` находился под временным CloudFront `HTTP 429`, скрипт загрузки обязан повторно проверить массив `tags` и текст описания перед импортом каждого Sketchfab-файла; для всех критичных позиций предусмотрен CC0-резерв Poly Haven / Innerscene.

| Ключ в `sourcing.json` | Модель / автор | Источник и URL | Лицензия / NoAI | Целевые пропсы | Заметки по интеграции (`UM_FBX_v1`) |
|---|---|---|---|---|---|
| `ph_modular_chainlink_fence` | Modular Chainlink Fence *(James Ray Cock, Amal Kumar)* | [Poly Haven](https://polyhaven.com/a/modular_chainlink_fence) | CC0-1.0 / AI OK | `electric-paddock-fence` | Core galvanized security chain-link mesh; kitbash with inward-angled cantilever arms & ceramic insulators |
| `ph_overhead_crane` | Overhead Crane *(Timothy3D)* | [Poly Haven](https://polyhaven.com/a/overhead_crane) | CC0-1.0 / AI OK | `feeding-crane-hoist` | Scale & kitbash steel I-beam hoist gantry over north concrete parapet as Isla Nublar raptor feeding winch |
| `ph_modular_fire_escape` | Modular Fire Escape *(Juniix)* | [Poly Haven](https://polyhaven.com/a/modular_fire_escape) | CC0-1.0 / AI OK | `steel-catwalk-platform` | Industrial grated steel walkway & rail modules along elevated paddock observation deck |
| `ph_rollershutter_door` | Rollershutter Door *(MP)* | [Poly Haven](https://polyhaven.com/a/rollershutter_door) | CC0-1.0 / AI OK | `containment-sliding-gate`, `raptor-transport-crate` | Heavy ribbed steel blast/guillotine gate shutter for bunker service bay & raptor crate |
| `ph_gate_latch_01` | Gate Latch 01 *(Desktoy)* | [Poly Haven](https://polyhaven.com/a/gate_latch_01) | CC0-1.0 / AI OK | `containment-sliding-gate` | Heavy mechanical latch hardware detail on perimeter gate |
| `ph_flood_lights` | Flood Lights *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/flood_lights) | CC0-1.0 / AI OK | `paddock-floodlight-mast` | Authentic twin halogen paddock floodlight fixture mounted on watchtower & north gantry |
| `ph_barrel_01` | Barrel_01 *(Jorge Camacho)* | [Poly Haven](https://polyhaven.com/a/Barrel_01) | CC0-1.0 / AI OK | `hazard-oil-drums` | Tint safety-yellow (#D4A226) with mud/rust wear to match NE oil drums directly on raptor-paddock.webp |
| `ph_barrel_02` | Barrel 02 *(Jorge Camacho)* | [Poly Haven](https://polyhaven.com/a/Barrel_02) | CC0-1.0 / AI OK | `hazard-oil-drums` | Second dented yellow industrial drum variant for NE sketch pair |
| `ph_barrel_03` | Barrel 03 *(Serhii Khromov)* | [Poly Haven](https://polyhaven.com/a/barrel_03) | CC0-1.0 / AI OK | `hazard-oil-drums` | Dark charcoal auxiliary fuel drum beside backup diesel generator |
| `ph_portable_generator` | Portable Generator *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/portable_generator) | CC0-1.0 / AI OK | `diesel-backup-generator` | Secondary portable backup generator unit next to main 100 kVA skid |
| `ph_power_box_01` | Power Box 01 *(Rico Cilliers, Yann Kervran)* | [Poly Haven](https://polyhaven.com/a/power_box_01) | CC0-1.0 / AI OK | `high-voltage-switchgear` | Detailed weathered outdoor electrical breaker box with hinged cover |
| `ph_utility_box_01` | Utility Box 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/utility_box_01) | CC0-1.0 / AI OK | `high-voltage-switchgear` | Industrial wall-mounted fence controller box |
| `ph_utility_box_02` | Utility Box 02 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/utility_box_02) | CC0-1.0 / AI OK | `high-voltage-switchgear` | Secondary steel conduit relay cabinet |
| `ph_wet_floor_sign` | Wet Floor Sign 01 *(Fran Calvente)* | [Poly Haven](https://polyhaven.com/a/WetFloorSign_01) | CC0-1.0 / AI OK | `high-voltage-warning-sign` | Optional low A-frame caution marker donor near service gate |
| `ph_concrete_road_barrier` | Concrete Road Barrier *(Amal Kumar)* | [Poly Haven](https://polyhaven.com/a/concrete_road_barrier) | CC0-1.0 / AI OK | `concrete-jersey-barrier` | Precast weathered concrete road barrier for west loading apron |
| `ph_concrete_road_barrier_02` | Concrete Road Barrier 02 *(Amal Kumar)* | [Poly Haven](https://polyhaven.com/a/concrete_road_barrier_02) | CC0-1.0 / AI OK | `concrete-jersey-barrier` | Chipped concrete barrier variant with mud splatter |
| `ph_security_camera_01` | Security Camera 01 *(Alexander Otterbeck, Yann Kervran)* | [Poly Haven](https://polyhaven.com/a/security_camera_01) | CC0-1.0 / AI OK | `cctv-surveillance-mast` | 1990s boxy outdoor CCTV surveillance camera (slow pan animation in UE5) |
| `ph_security_camera_02` | Security Camera 02 *(Garrison Gager, Yann Kervran)* | [Poly Haven](https://polyhaven.com/a/security_camera_02) | CC0-1.0 / AI OK | `cctv-surveillance-mast` | Secondary security dome/hood camera variant |
| `ph_modular_electricity_poles` | Modular Electricity Poles *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/modular_electricity_poles) | CC0-1.0 / AI OK | `utility-power-pole` | Industrial utility pole + cross-arms carrying high-voltage perimeter feed |
| `ph_modular_electric_cables` | Modular Electric Cables *(Kuutti Siitonen)* | [Poly Haven](https://polyhaven.com/a/modular_electric_cables) | CC0-1.0 / AI OK | `utility-power-pole`, `ingen-trap-snare-kit` | Heavy insulated steel-braided feeder cables & coiled snare cable |
| `ph_old_military_crate` | Old Military Crate *(Jack Mava)* | [Poly Haven](https://polyhaven.com/a/old_military_crate) | CC0-1.0 / AI OK | `muldoon-ranger-gear-crate` | Olive military field trunk for Muldoon's ranger station |
| `ph_ammo_box` | Ammo Box *(DanKit)* | [Poly Haven](https://polyhaven.com/a/ammo_box) | CC0-1.0 / AI OK | `muldoon-ranger-gear-crate` | Steel ammunition box beside watchtower steps |
| `ph_binoculars` | Binoculars *(Derek Wight)* | [Poly Haven](https://polyhaven.com/a/binoculars) | CC0-1.0 / AI OK | `muldoon-ranger-gear-crate` | Ranger field binoculars resting on crate lid |
| `ph_bolt_action_rifle` | Bolt Action Rifle 7.62 *(Mateusz Sadek)* | [Poly Haven](https://polyhaven.com/a/bolt_action_rifle_7_62) | CC0-1.0 / AI OK | `muldoon-ranger-gear-crate` | Safari hunting rifle leaned against ranger supply crate |
| `ph_vintage_radio` | Vintage Radio Transceiver *(Mateusz Sadek)* | [Poly Haven](https://polyhaven.com/a/vintage_radio_transceiver) | CC0-1.0 / AI OK | `muldoon-ranger-gear-crate` | 1990s park-ranger field radio transceiver |
| `ph_wooden_military_crate` | Wooden Military Crate *(Prabhjinder Singh)* | [Poly Haven](https://polyhaven.com/a/wooden_military_crate) | CC0-1.0 / AI OK | `ingen-supply-crates` | Heavy timber shipping crate with InGen stencil |
| `ph_plastic_crate_01` | Plastic Crate 01 *(PierreB3D)* | [Poly Haven](https://polyhaven.com/a/plastic_crate_01) | CC0-1.0 / AI OK | `ingen-supply-crates` | Industrial utility plastic crate |
| `ph_plastic_crate_03` | Plastic Crate 03 *(Pacific Penguin)* | [Poly Haven](https://polyhaven.com/a/plastic_crate_03) | CC0-1.0 / AI OK | `ingen-supply-crates` | Stackable paddock logistics bin |
| `ph_island_tree_01` | Island Tree 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/island_tree_01) | CC0-1.0 / AI OK | `jungle-canopy-tree` | Lush coastal broadleaf tree; decimate <= 80k tris, deepen foliage for Isla Nublar rainforest |
| `ph_island_tree_02` | Island Tree 02 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/island_tree_02) | CC0-1.0 / AI OK | `jungle-canopy-tree` | Second broadleaf canopy species for east rainforest skyline |
| `ph_pachira_aquatica_01` | Pachira Aquatica 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/pachira_aquatica_01) | CC0-1.0 / AI OK | `jungle-canopy-tree` | Glossy tropical Pachira broadleaf mid-story tree |
| `ph_calathea_orbifolia_01` | Calathea Orbifolia 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/calathea_orbifolia_01) | CC0-1.0 / AI OK | `monstera-banana-understory` | Broad striped tropical ground-cover clump |
| `ph_anthurium_botany_01` | Anthurium Botany 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/anthurium_botany_01) | CC0-1.0 / AI OK | `monstera-banana-understory` | Glossy tropical understory foliage |
| `ph_shrub_01` | Shrub 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_01) | CC0-1.0 / AI OK | `jungle-shrub-thicket` | Tropical foliage shrub filler |
| `ph_shrub_03` | Shrub 03 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_03) | CC0-1.0 / AI OK | `jungle-shrub-thicket` | Dense rainforest edge bush |
| `ph_shrub_04` | Shrub 04 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_04) | CC0-1.0 / AI OK | `jungle-shrub-thicket` | Tall tropical understory bush |
| `ph_rock_moss_set_02` | Rock Moss Set 02 *(Kless Gyzen)* | [Poly Haven](https://polyhaven.com/a/rock_moss_set_02) | CC0-1.0 / AI OK | `volcanic-moss-boulders` | Secondary mossy volcanic rock pack |
| `ph_boulder_01` | Boulder 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/boulder_01) | CC0-1.0 / AI OK | `volcanic-moss-boulders` | Large perimeter volcanic anchor boulder |
| `ph_rock_face_01` | Rock Face 01 *(Dario Barresi)* | [Poly Haven](https://polyhaven.com/a/rock_face_01) | CC0-1.0 / AI OK | `south-mud-volcanic-skirt` | South embankment rock cliff skirt capped <= 22 UU above frame |
| `ph_coastal_cliff_01` | Coastal Cliff 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/coastal_cliff_01) | CC0-1.0 / AI OK | `south-mud-volcanic-skirt` | Lower volcanic drop-off into south mist |
| `ph_modular_industrial_pipes_01` | Modular Industrial Pipes 01 *(Jorge Camacho)* | [Poly Haven](https://polyhaven.com/a/modular_industrial_pipes_01) | CC0-1.0 / AI OK | `concrete-drainage-culvert` | Drainage runoff conduit pipes along concrete footing |
| `ph_water_manhole_cover` | Water Manhole Cover *(Raunox)* | [Poly Haven](https://polyhaven.com/a/water_manhole_cover) | CC0-1.0 / AI OK | `concrete-drainage-culvert` | Rusted steel drainage grate & access hatch |
| `ph_industrial_caged_sconce` | Industrial Caged Sconce *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/industrial_caged_sconce) | CC0-1.0 / AI OK | `caged-bulkhead-sconce` | Marine/bunker caged wall lamp next to generator |
| `ph_caged_hanging_light` | Caged Hanging Light *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/caged_hanging_light) | CC0-1.0 / AI OK | `caged-bulkhead-sconce` | Caged work light under watchtower eaves |
| `ph_megaphone_01` | Megaphone 01 *(Ethan Simon-Law)* | [Poly Haven](https://polyhaven.com/a/Megaphone_01) | CC0-1.0 / AI OK | `pa-megaphone-alarm` | Mounted PA speaker horn on watchtower corner |
| `ph_fire_alarm` | Fire Alarm *(Slinc)* | [Poly Haven](https://polyhaven.com/a/fire_alarm) | CC0-1.0 / AI OK | `pa-megaphone-alarm` | Red perimeter containment breach alarm bell |
| `ph_metal_jerrycan` | Metal Jerrycan *(Sean Buckley)* | [Poly Haven](https://polyhaven.com/a/metal_jerrycan) | CC0-1.0 / AI OK | `fuel-jerrycans-propane` | Red-rusted diesel fuel jerrycan |
| `ph_metal_jerrycan_green` | Metal Jerrycan Green *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/metal_jerrycan_green) | CC0-1.0 / AI OK | `fuel-jerrycans-propane` | Olive military diesel jerrycan |
| `ph_propane_tank` | Propane Tank *(Slinc)* | [Poly Haven](https://polyhaven.com/a/propane_tank) | CC0-1.0 / AI OK | `fuel-jerrycans-propane` | Weathered LPG utility tank |
| `ph_metal_toolbox` | Metal Toolbox *(Mateusz Sadek)* | [Poly Haven](https://polyhaven.com/a/metal_toolbox) | CC0-1.0 / AI OK | `maintenance-tool-cart` | Mechanic steel toolbox |
| `ph_bolt_cutters_01` | Bolt Cutters 01 *(Yann Kervran, Antanas Kep)* | [Poly Haven](https://polyhaven.com/a/bolt_cutters_01) | CC0-1.0 / AI OK | `maintenance-tool-cart` | Heavy fence-maintenance bolt cutters |
| `ph_crowbar_01` | Crowbar 01 *(Alexander Otterbeck)* | [Poly Haven](https://polyhaven.com/a/crowbar_01) | CC0-1.0 / AI OK | `maintenance-tool-cart` | Forged steel pry bar |
| `ph_hand_truck` | Hand Truck *(Mutanzom3D)* | [Poly Haven](https://polyhaven.com/a/hand_truck) | CC0-1.0 / AI OK | `maintenance-tool-cart` | Upright industrial sack/drum hand truck |
| `ph_exterior_aircon_unit` | Exterior Aircon Unit *(Monsta3D)* | [Poly Haven](https://polyhaven.com/a/exterior_aircon_unit) | CC0-1.0 / AI OK | `corrugated-utility-shed` | Mounted rusted HVAC louver unit on utility hut wall |
| `ph_medical_box` | Medical Box *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/medical_box) | CC0-1.0 / AI OK | `ingen-trap-snare-kit` | Repainted olive-drab ranger trap/field kit case (<= 14 UU) |
| `ph_ladder_sectioned_01` | Ladder Sectioned 01 *(MP)* | [Poly Haven](https://polyhaven.com/a/ladder_sectioned_01) | CC0-1.0 / AI OK | `safety-ladder-extinguisher` | Sectioned galvanized utility ladder against bunker wall |
| `ph_fire_extinguisher` | Korean Fire Extinguisher 01 *(UM JOORIN)* | [Poly Haven](https://polyhaven.com/a/korean_fire_extinguisher_01) | CC0-1.0 / AI OK | `safety-ladder-extinguisher` | Red steel extinguisher near service hatch |
| `inn_board_formed_concrete_wall` | Board-formed in-situ exposed concrete wall - 6 m sample bay on three slab edges *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca) | CC0-1.0 / AI OK | `concrete-watchtower-nw`, `bunker-parapet-wall` | Authentic brutalist board-formed concrete bunker wall; bevel chamfers & re-texture with Concrete031 + tropical moss vertex blend |
| `inn_concrete_barrier_fence` | Concrete barrier with debris fence, 12 m *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/concrete-barrier-with-debris-fence-12-m-d5b18746) | CC0-1.0 / AI OK | `bunker-parapet-wall` | Modular precast concrete parapet base + steel upper security posts |
| `inn_vmesh_fence_panel` | 3D V-mesh fence panel 2500 x 2030 with posts *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227) | CC0-1.0 / AI OK | `electric-paddock-fence` | Rigid industrial security mesh fence panels with steel posts |
| `inn_busbar_insulators` | Busbar gantry with strain insulators (generic): Free GLB 3D model (CC0) 3D Parts Library *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/busbar-gantry-with-strain-insulators-generic-88140cf5) | CC0-1.0 / AI OK | `electric-paddock-fence` | Extract ceramic high-voltage strain insulators & steel tension arms for 10,000-Volt paddock wire runs |
| `inn_concrete_steps_handrails` | Exterior concrete steps with handrails: Free STEP 3D model (CC0) 3D Parts Library *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/exterior-concrete-steps-with-handrails-7a5bc936) | CC0-1.0 / AI OK | `concrete-access-stairs` | Exact match for west exterior bunker steps leading up to the NW watchtower on raptor-paddock.webp |
| `inn_cantilever_sliding_gate` | Cantilever sliding gate 6 m, welded mesh, with motor: Free GLB 3D model (CC0) 3D Parts Library *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/cantilever-sliding-gate-6-m-welded-mesh-with-motor-255bef48) | CC0-1.0 / AI OK | `containment-sliding-gate` | Motorized welded-mesh containment gate; weather with rust & yellow-black hazard chevrons |
| `inn_diesel_generator` | Diesel generator set, open skid, about 100 kVA *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/diesel-generator-set-open-skid-about-100-kva-b56d0cc6) | CC0-1.0 / AI OK | `diesel-backup-generator` | Heavy 100 kVA open-skid industrial diesel backup generator for Isla Nublar fence power |
| `inn_scaffold_tower` | Frame scaffold tower, two lifts *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/frame-scaffold-tower-two-lifts-16dce245) | CC0-1.0 / AI OK | `concrete-watchtower-nw`, `feeding-crane-hoist` | Structural steel framing donor for crane gantry legs & watchtower exterior maintenance platform |
| `inn_post_top_area_light` | 4 m post-top area light *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/4-m-post-top-area-light-1657b1f7) | CC0-1.0 / AI OK | `paddock-floodlight-mast` | 4m galvanized steel floodlight mast donor |
| `inn_guarded_bulkhead_light` | 250 mm guarded bulkhead light *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/250-mm-guarded-bulkhead-light-7581d647) | CC0-1.0 / AI OK | `caged-bulkhead-sconce` | Heavy industrial caged bunker wall sconce |
| `inn_travellers_palm` | Traveller's palm (fan of leaves), 8 m *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/traveller-s-palm-fan-of-leaves-8-m-65df30f0) | CC0-1.0 / AI OK | `tropical-fan-palm` | Iconic tropical Isla Nublar fan-shaped palm; replace flat shader with PBR glossy tropical frond MI |
| `inn_coconut_palm` | Coconut palm with curved trunk, 15 m *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/coconut-palm-with-curved-trunk-15-m-3ac10ffa) | CC0-1.0 / AI OK | `jungle-palm-tall` | CC0 tall curved tropical palm fallback/variety alongside NextSpring Sketchfab palms |
| `sf_realistic_palm_2` | Realistic Palm Tree 2 Free *(Next Spring)* | [Sketchfab](https://sketchfab.com/models/d05c8ffb6ec64a7184c4b673e21f7224) | CC-BY-4.0 / AI OK | `jungle-palm-tall` | Game-ready Unreal realistic tropical palm (60.7k faces); decimate LOD0 <= 55k, add MPC_EnvScene frond wind |
| `sf_realistic_palm_1` | Realistic Palm Tree Free *(Next Spring)* | [Sketchfab](https://sketchfab.com/models/39052ea764c945858449e699318efa53) | CC-BY-4.0 / AI OK | `jungle-palm-tall` | Mid-poly realistic rainforest palm (27.1k faces) for dense E/NE jungle canopy variety |
| `sf_realistic_palm_4` | Realistic Palm Tree 4 Free *(Next Spring)* | [Sketchfab](https://sketchfab.com/models/917c18d6b2d04d33950dea6e20bc074f) | CC-BY-4.0 / AI OK | `tropical-fan-palm` | Compact lower-canopy tropical palm (8.1k faces) breaking up mid-story jungle skyline |
| `sf_tropical_plants_pack` | Tropical Plants Pack M02P *(MozzarellaARC)* | [Sketchfab](https://sketchfab.com/models/2f093afb792742438f0f7ba7eaab90f0) | CC-BY-4.0 / AI OK | `monstera-banana-understory` | Split into standalone tropical banana/monstera/elephant-ear understory clumps (<= 10k each) |
| `sf_monstera_deliciosa` | Tropical Plant monstera deliciosa *(evolveduk)* | [Sketchfab](https://sketchfab.com/models/2fa12ba0af5442c9af8f9bead1a7d020) | CC-BY-4.0 / AI OK | `monstera-banana-understory` | Crisp fenestrated Monstera deliciosa (1.7k faces); wet clearcoat roughness 0.28 |
| `sf_banana_tree` | Banana Tree *(Garecra)* | [Sketchfab](https://sketchfab.com/models/5cb46e64d7fc40978c3d6798017eced1) | CC-BY-4.0 / AI OK | `monstera-banana-understory` | Realistic tattered tropical banana tree (5.6k faces) for humid jungle flanks |
| `sf_tropical_fern_phlebodium` | Tropical Fern Phlebodium *(The_Structure_World)* | [Sketchfab](https://sketchfab.com/models/6008e9741f244dfda3dec50b78760488) | CC-BY-4.0 / AI OK | `tropical-fern-cluster` | Low broad-lobed tropical fern (1.6k faces) mixing with Poly Haven fern_02 |
| `sf_spiky_iron_fence` | Spiky Iron Fence *(GetDeadEntertainment)* | [Sketchfab](https://sketchfab.com/models/0eef9c3486a64fd7bd9a9a7f92d17ce5) | CC-BY-4.0 / AI OK | `electric-paddock-fence` | Chain-link security top barbed/spiky rail detail (1.1k faces) |
| `sf_steel_stair` | Steel stair *(bighlerm8888)* | [Sketchfab](https://sketchfab.com/models/3a664dcd8baa499d8b4bbad8fbba3b33) | CC-BY-4.0 / AI OK | `steel-catwalk-platform` | Industrial steel grating stairs (16.8k → decimate <= 9k) connecting watchtower catwalk |
| `sf_ladder_railing_floodlight` | Ladder, Railing and Flood Light Set Up *(Dumokan Art)* | [Sketchfab](https://sketchfab.com/models/c75451c06c09431b908790bce04d329d) | CC-BY-4.0 / AI OK | `steel-catwalk-platform` | Railing, ladder & mounted floodlight kit (10.7k faces) for bunker parapet catwalk |
| `sf_flood_light` | Flood Light *(HippoStance)* | [Sketchfab](https://sketchfab.com/models/6fe77032f4e94011a78d321d47df09e8) | CC-BY-4.0 / AI OK | `paddock-floodlight-mast` | Compact industrial halogen floodlight head (4.7k faces) |
| `sf_abandoned_warning_light` | Abandoned Factory Warning Light *(x4vier28)* | [Sketchfab](https://sketchfab.com/models/7b12be1b4bd74ee0b10511ddcabf5cc8) | CC-BY-4.0 / AI OK | `warning-amber-beacon` | Weathered caged industrial amber warning beacon (9.2k → decimate <= 3.5k), emissive rotating lens |
| `sf_industrial_generator_ig42` | Industrial Generator IG-42 | Free Download *(CrimSs00)* | [Sketchfab](https://sketchfab.com/models/061af5cf489d46bf825516d5dddf65b9) | CC-BY-4.0 / AI OK | `diesel-backup-generator` | Weathered industrial diesel generator housing (decimate 63.6k → <= 11k) optional upgrade to Innerscene skid |
| `sf_surveillance_cam` | Surveillance Cam *(Marcel Schanz)* | [Sketchfab](https://sketchfab.com/models/3d7f98993ee340179af212e465dd8b4e) | CC-BY-4.0 / AI OK | `cctv-surveillance-mast` | Lightweight weathered prison/perimeter CCTV camera (1.37k faces) |
| `sf_concrete_utility_pole` | Rural Area Old Concrete Electric Utility Pole *(Kuutti Siitonen)* | [Sketchfab](https://sketchfab.com/models/f8b3249e56484746b193389914df9331) | CC-BY-4.0 / AI OK | `utility-power-pole` | Old concrete utility power pole (3.4k faces) matching tropical island infrastructure |
| `sf_steel_cage` | jail cage *(BuntyS)* | [Sketchfab](https://sketchfab.com/models/04710957808d4d00b9e4f890b5859ce4) | CC-BY-4.0 / AI OK | `raptor-transport-crate` | Heavy iron bar cage structure (6.4k faces) wrapped with bolted steel plate sheathing for InGen raptor transfer crate |
| `sf_rusty_storage_shed` | Rusty Storage Shed *(Sam Constance)* | [Sketchfab](https://sketchfab.com/models/4dd95416d9e84bcd98ad4ea4bca4c9ca) | CC-BY-4.0 / AI OK | `corrugated-utility-shed` | Weathered corrugated metal pump/switchgear utility shed (13.2k → decimate <= 9.5k) |

**EN-поисковые термины для расширения каталога:** `brutalist board formed concrete bunker wall`, `electrified chain link security fence ceramic insulators`, `industrial overhead feeding crane hoist`, `grated steel maintenance catwalk stairs`, `1990s CCTV security camera`, `yellow 55 gallon steel oil drum rusted`, `industrial rotating amber warning beacon`, `Isla Nublar tropical palm tree monstera deliciosa banana plant PBR`.

---

## §8. Черновик `S08ArtBoardProfiles.json` и чек-лист QA

### 8.1. Черновик профиля `raptor-paddock-day`
```json
"raptor-paddock-day": {
  "source": "Raptor Paddock (Isla Nublar humid tropical daytime containment bunker, 1337x742 compact 2p): warm overcast tropical sun (-55,30,0) vs cool rainforest canopy sky, 1 profile fill + 5 outer practical lights strictly outside |X|<=471.67, |Y|<=273.33 (6/6 max)",
  "units": { "point": "candelas", "directional": "lux" },
  "directional": {
    "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
    "intensity": 5.1, "colorLinear": [1.0, 0.93, 0.78], "castShadows": true,
    "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.08 }
  },
  "sky": {
    "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
    "lowerHemisphereIsBlack": false, "intensity": 2.75, "colorLinear": [0.62, 0.78, 0.96]
  },
  "fog": {
    "colorLinear": [0.18, 0.26, 0.30], "density": 0.22, "heightFalloff": 0.22,
    "heightZ": -250, "startDistanceUU": 2790, "endDistanceUU": 6200, "maxOpacity": 0.56
  },
  "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
  "heroLight": {
    "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
    "key": { "lux": 8.0, "colorSrgb": "#FFF3E4", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.36, "contactShadowLength": 0.1 },
    "rim": { "lux": 4.0, "colorSrgb": "#B2D4FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.75 },
    "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
  },
  "points": [
    { "name": "nublar-canopy-pool", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 175, "radiusUU": 1220, "colorLinear": [0.84, 0.92, 1.0] }
  ],
  "mapGrade": {
    "nightEV": -0.16, "nightSaturation": 0.88, "lift": 1.34, "nightTintLinear": [0.98, 1.0, 1.02],
    "maskSaturation": 1.28, "liftSaturation": 1.18, "maskInverseTintLinear": [0.97, 1.0, 1.05]
  }
}
```
*(Компактный блок доски: `srcSize: [1337, 742]`, `uuPerPx: 0.666667`, `k1DistanceMul: 1.25`, `expect: { "spaces": 28, "zones": 6, "oneWayPaths": 6 }`.)*

### 8.2. Обязательный чек-лист QA (K1 / K2×1.6 / K2×2.5)
- [ ] **`T1 / G5`**: смежный `ΔE76 ≥ 23.2` по всем парам зон (приоритетный контроль **`gray ↔ blue`** `23.99` и **`biege ↔ gray`** `24.02` + чёткость 6 оранжевых односторонних стрелок).
- [ ] **`T2 / G5`**: контраст кольца досягаемости `#FFC857` + `#14110C` `ΔL* ≥ 30` на светлых клетках `biege` и `yellow`.
- [ ] **`T3 / D1–D6 / H2`**: `D4edge ≥ 1.15`, `D1 ≥ 1.0`, `D2 ≥ 0.97`, `D3` highlight clipping `≤ 0.5%`, `litPedestal: false`, `H2` bleed `≤ 0.5`.
- [ ] **`T4 / T5`**: плотность `paste` `≥ 0.8 texels/screen px` в 300 px от рамки, параллакс `≤ 6 px` (иначе автоперевод в `lit3d`).
- [ ] **`layout_check.py`**: 0 перекрытий 28 кругов (`≥ 4 px` при зумах `300..2763.42 UU`), южная полоса `Y > 271.333` строго `≤ 25 UU`, 0 теней ключа на клетках, `6/6` точечных источников, 0 NoAI-паков.
- [ ] **`EN-15 / G8`**: K1 GPU `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарные инстансы `≤ 450 000 tris`, стабильные `60 FPS`.
