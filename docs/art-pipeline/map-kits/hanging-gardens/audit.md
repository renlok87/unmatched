# Аудит карты и производственный план: Висячие сады (Hanging Gardens)

- **Слаг / Map ID:** `hanging-gardens`
- **Набор / Герои:** *Battle of Legends, Volume Two* — Achilles, Bloody Mary, Sun Wukong, Yennenga
- **Дата аудита:** 2026-12-04
- **Эталон качества:** Мармореаль (`ENV-U16` / `GD-058`, `bench-K1-1920x1080.jpg`)
- **Референс официальной доски (Docker / Supabase, в git не коммитится по ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/jQMcOtSeK_Wg0BCUy1vDe.webp` (`1337×866 px`)
- **Связанные файлы:** [map.json](map.json) · [props.json](props.json) · [sourcing.json](sourcing.json)

---

## §1. Аудит локации, эскиза и игровых механик (Location, Sketch & High-Ground Audit)

### 1.1 Визуальное чтение официального эскиза (`hanging-gardens.webp`, `1337×866 px`)

Официальная иллюстрация Висячих садов Вавилона (*Battle of Legends, Vol. 2*) представляет **четырёхъярусный террасный месопотамский дворцовый оазис**, пронизанный каменными лестницами, акведуками и пышной средиземноморско-тропической зеленью:

1. **Западная и юго-западная цветочная терраса (`roze` — 5 клеток, Старт 3 на среднем западе; `brown` — 5 клеток, все сплит-зонные):** пыльно-розовые цветочные плиты (`roze`) и тёплая земляная/галечная кладка (`brown`), обрамлённые густыми пурпурно-малиновыми зарослями бугенвиллеи, двумя крупными **финиковыми пальмами** (СЗ и ЮЗ) и крутыми ступенями с кобальтово-золотыми львиными бортиками.
2. **Северный верхний бастион и травяная терраса (`gray` — 6 клеток, Старт 1 вверху по центру; `green-light` — 7 клеток):** самые возвышенные клетки поля из светло-серо-бежевого известняка (`gray`) и ухоженного светло-зелёного газона (`green-light`), от которых вниз во все стороны ведут **каменные лестницы с бонусом возвышенности `+1`**.
3. **Центральный ярус акведуков и водопадов (`blue` — 6 клеток):** ярко-бирюзовые рябящие каналы и **5 каскадных бассейнов с пенными водопадами**, переливающимися с яруса на ярус вдоль каменных парапетов, сплошь украшенных **синими глазурованными фризами со шагающими львами ворот Иштар**. У каждого бассейна стоят стройные тёмные **средиземноморские кипарисы**.
4. **Южная и восточная светлые террасы (`yellow` — 5 клеток, Старт 2 внизу по центру; `yellow-light` — 6 клеток):** золотисто-охровые плиты с выбитым барельефом шагающих львов (`yellow`) и очень светлые кремовые плиты травертина (`yellow-light` — критический риск пересвета `L* = 95.6`!).
5. **Восточная изумрудная пальмовая роща (`green` — 5 клеток, Старт 4 на крайнем востоке):** насыщенно-зелёная садовая чаща с третьей раскидистой финиковой пальмой и густой каймой листьев и пурпурных соцветий по всему правому краю.

### 1.2 Каталожная топология и официальная механика **High Ground (`+1` стрелки)**

| Параметр | Значение |
|---|---|
| Игровая плита и масштаб | `1337×866 px` (`420×275 мм`, стандартная 2–4p доска) × `2/3 UU/px` = **`891.333 × 577.333 UU`** |
| Клетки / зоны / старты | **33 клетки**, **8 зон** (`blue`, `brown`, `gray`, `green`, `green-light`, `roze`, `yellow`, `yellow-light`), **4 старта** (`1` север-центр `gray`, `2` юг-центр `yellow`, `3` запад `roze`, `4` восток `green`) |
| Статус топологии UE5 | `hasTopologyFixture: false` — требуется оцифровка `hanging-gardens.topology.json` (33 клетки, все ребра + направленный список ~19 стрелок возвышенности `highGroundEdges: [[from, to], ...]`) |

> **Официальные правила *Unmatched: Battle of Legends, Volume Two* — High Ground (`+1` стрелки):**
> 1. **Условие бонуса `+1`:** если **атакующий** боец стоит на клетке, *откуда начинается* стрелка `[солнце +1 >]`, и атакует **смежного защитника**, стоящего на клетке, *куда указывает* эта стрелка, значение карты атаки увеличивается на **`+1`**.
> 2. **Только смежные атаки:** бонус применяется строго к смежной атаке в точном направлении стрелки (дальнобойные атаки с несмежных клеток, защита и атаки снизу вверх бонуса не получают).
> 3. **Движение НЕ ограничено:** в отличие от односторонних стрелок *Raptor Paddock*, по путям со стрелками `+1` можно свободно перемещаться **в обоих направлениях** (вверх и вниз по ступеням).
> 4. **Нельзя отменить *Feint*:** модификатор `+1` даётся самим полем боя, а не текстом карты атаки, поэтому не отменяется отменой эффектов.
>
> **Критическое требование к 4K-плите и `GameMask_4K`:** все ~19 чёрно-золотых плашек-стрелок `[+1 >]` и сами ступени-связи ОБЯЗАНЫ входить в `T_HangingGardens_Map_GameMask_4K` (+6 px гало), чтобы сумеречное освещение и тени не «съели» направление ни одной стрелки.

---

## §2. Пространственная анатомия и диорама (Spatial & Diorama Anatomy)

### 2.1 Слои сцены и габариты

| Слой | Координаты / габариты UE5 | Правила и реализация |
|---|---|---|
| **Игровая 4K-плита (`map-image`)** | `891.333 × 577.333 UU` (`1337×866 px` × `2/3 UU/px`), `Z = -0.5 UU`; круги `Ø ≈ 80–84 UU`, подставка `Ø 40 UU`, кольцо `Ø 57 UU` | `T_HangingGardens_Map_BC_4K` (`4096×4096` sRGB, логотип «UNMATCHED HANGING GARDENS» в ЮЗ углу ретуширован), `GameMask_4K` (включает все 33 круга + все 19 стрелок `+1`), `GameSDF_4K`, `SpaceID_4K`. Вся многоярусная перспектива поля, 5 внутренних водоёмов и лестниц живёт на 4K-плите без 3D-препятствий. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур `\|X\| ≤ 469.667`, `\|Y\| ≤ 312.667` | 20 модулей тёмного состаренного дерева (`M_MapFrameWood`, `valueScaleSrgb 0.7`, `saturation 0.75`) + стальные накладки (`MI_MapFrame002_Iron`). Тёмная рамка создаёт чёткий контрастный барьер вокруг светлого песчаника доски. |
| **Поднос `T2` и периметры** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU`, `top Z = -3 UU` | Полки вокруг рамы: **Север (`-Y`) = `202.33 UU`**, **Юг (`+Y`) = `112.33 UU`**, **Запад / Восток (`±X`) = `310.33 UU`**. |

### 2.2 Композиция четырёх сторон периметра (плотность уровня Мармореаль)

1. **Северный фланг (`Y = -315..-515`, глубина `202.33 UU`, высокий силуэт `180–230 UU`):**
   - *Дальний ряд:* монументальная **вавилонская арочная колоннада** `babylonian-sandstone-arcade` с индигово-золотыми шёлковыми пологами `draped-silk-canopy-curtain`, центральным дворцовым порталом, охраняемым парой крылатых быков **ламассу** `winged-lamassu-guardian`, медальонами быков `carved-bull-head-medallion` и месопотамскими рельефными стелами `assyrian-relief-stele`.
   - *Средний и ближний ряд:* ступенчатые стены `stepped-ziggurat-terrace-wall` с **кобальтово-золотыми львиными фризами** `ishtar-glazed-lion-frieze`, зубчатые парапеты `babylonian-crenellated-parapet`, парадные лестницы `carved-sandstone-staircase`, 2 бронзовые жаровни `bronze-tripod-brazier`, бронзовые курильницы `bronze-incense-censer`, подвесные латунные светильники `hanging-brass-oil-lantern`, каменные вазоны `carved-limestone-planter-urn`, стройные кипарисы `mediterranean-cypress-spire` и свисающие занавеси цветущей бугенвиллеи `cascading-bougainvillea-vines`.
2. **Западный фланг (`X = -475..-780`, ширина `310.33 UU`):**
   - Каскадная западная терраса: песчаниковая садовая арка `sandstone-garden-archway`, кедровая пергола `cedar-garden-pergola` под бугенвиллеей, финиковые пальмы `babylonian-date-palm`, цветущее фиолетовое дерево `jacaranda-flowering-canopy-tree` (поддерживает зону `roze`!), акведук с львиным водомётом `lion-head-waterspout`, каменный бассейн `carved-stone-water-basin`, затвор канала `stone-aqueduct-sluice-gate`, бронзовая жаровня `bronze-tripod-brazier`, клумбы `terraced-flowerbed-planter`, амфоры `mesopotamian-terracotta-amphora`, плетёные корзины `woven-garden-baskets` и густой тропический подлесок `lush-tropical-understory-border`.
3. **Восточный фланг (`X = +475..+780`, ширина `310.33 UU`):**
   - Восточный пальмовый ярус: раскидистые финиковые пальмы `babylonian-date-palm` и широколистные куртины `broadleaf-banana-palm-clump`, арка `sandstone-garden-archway`, резная скамья из травертина `ornate-garden-bench`, каскад `cascading-aqueduct-waterfall` с бассейном и терракотовыми трубами `terracotta-canal-pipes`, бронзовая жаровня, чаша с гранатами и кубками `pomegranate-offering-bowl`, чеканные латунные сосуды `chased-brass-water-vessels` и терракотовые горшки `terracotta-clay-pots-cluster`.
4. **Южный фланг (`Y = +315..+425`, глубина `112.33 UU`, строгий потолок `≤ 25 UU` при `\|X\| < 469.67`):**
   - Низкопрофильный южный сливной парапет `south-lower-aqueduct-spillway` (**`≤ 22 UU`**) с врезанными львиными водомётами, отправляющими **бирюзовые водопады вниз по песчаниковому скальному цоколю** `desert-cliff-foundation-skirt` (`Z = -3 → -260 UU`) в сумеречную дымку долины Евфрата; по углам (строго `\|X\| > 475`) — низкие мшистые камни `mossy-stepping-stones` (`≤ 12 UU`), клумбы и россыпь лепестков `fallen-blossom-and-leaf-scatter` (`≤ 6 UU`).

### 2.3 Режим задника (`paste` vs `lit3d`) и ограничения `layout_check.py`

- **Рекомендуемый режим:** **`paste` + плотный 3D-периметр** (аналог Мармореаль ENV-U16 и Soho Review-28: `T_HangingGardens_ConceptPlateB 8064×4536` + `AnimMask RGBA` + 40 внешних PBR-пропсов; `GPU K1 ≤ 2.60 ms`, `T4 ≥ 0.8`, `T5 ≤ 6 px`). **Резерв `lit3d`:** если сложная четырёхъярусная тень колоннады и акведуков на `K2×1.6` потребует полноценного параллакса.
- **Инварианты:** `0` пивотов/Niagara внутри `\|X\| ≤ 471.67, \|Y\| ≤ 314.67`; Юг (`Y > 312.67, \|X\| < 469.67`) строго `≤ 25 UU`; зазор OBB от всех 33 кругов `≥ 4 px` на `K1..K2×2.5`; тени ключа `[-55, 30, 0]` от северных колоннад и западных пальм не заходят на клетки и стрелки `+1`.

---

## §3. Поверхности, палитра материалов и микро-сторителлинг (Surfaces & Materials)

### 3.1 Цветовая драматургия и фактуры

Палитра Висячих садов объединяет **четыре благородных материала Древнего Вавилона**: медовый резной песчаник/травертин (`#B5B296`, `#DBBF51`, `#FFF4AD`), глубокий кобальт глазурованного кирпича Иштар и бирюзу акведуков (`#1F4E7A`, `#76B0E3`), насыщенную изумрудную ботву оазиса (`#23311D`, `#4C7039`, `#90AD6D`) и пурпурно-терракотовые акценты бугенвиллеи, гранатов и глиняных амфор (`#BB938D`, `#9A3D68`).

### 3.2 Повторно используемые CC0-материалы проекта (`material-library/sources.json`)

| ID (`sources.json`) | Класс проекта | Применение в Висячих садах | Шероховатость (`EV100 = 2.05`) |
|---|---|---|---|
| `Tiles143` | `marble_paving` | Светлые известняковые плиты дворцовых площадок | `0.38–0.52` |
| `Marble012` | `stone_base` | Резные скамьи, рельефные стелы и элементы ламассу | `0.40–0.58` |
| `Rock058` / `Gravel021` | `rough_rock` / `river_rock` | Скальный цоколь, чёрный базальт обелиска, дно бассейнов | `0.62–0.85` / `0.24–0.45` |
| `Ground076` / `Grass005` / `Moss002` | `earth_soil` / `grass` / `moss_forest_floor` | Влажный грунт клумб, газоны террас и сырой мох у акведуков | `0.58–0.84` |
| `Bark012` / `LeafSet024` | `bark_logs` / `foliage` | Стволы финиковых пальм/кипарисов и листва крон/лиан | `0.64–0.84` / `0.45–0.62` |
| `Wood051` / `Planks023A` | `wood` / `deck_planks` | Балки кедровой перголы, шлюз канала, резные блюда | `0.52–0.72` |
| `Metal008` / `Metal048A` / `Metal042A` | `bronze` / `brass` / `gold_antique` | Львиные водомёты, жаровни, латунные кувшины, золото фризов | `0.20–0.40` |
| `Fabric030` / `Fabric061` | `wool_coarse` / `linen` | Плетёные корзины и дворцовые шёлково-льняные полога | `0.72–0.88` |
| `water_ripple` | `water_ripple` | `T_Ground_WaterRipple_N` для течения акведуков и ряби бассейнов | `0.05–0.12` |

### 3.3 Новые CC0 PBR-текстуры (без дублирования `sources.json`)

| ID | Библиотека | Лицензия | Назначение |
|---|---|---|---|
| `large_sandstone_blocks` | Poly Haven Textures | CC0-1.0 | Массивные блоки стен зиккурата, аркад и постаментов ламассу |
| `sandstone_blocks_04` | Poly Haven Textures | CC0-1.0 | Тёсаный медовый песчаник садовых арок, парапетов и клумб |
| `sandstone_blocks_08` | Poly Haven Textures | CC0-1.0 | Грубый нижний песчаник цоколя и скальных террас |
| `mossy_sandstone` | Poly Haven Textures | CC0-1.0 | Влажный мшистый песчаник вдоль акведуков и южного слива |
| `old_sandstone_02` | Poly Haven Textures | CC0-1.0 | Выветренный пустынный песчаник нижнего обрыва над долиной |
| `marble_mosaic_tiles` | Poly Haven Textures | CC0-1.0 | Геометрическая дворцовая мозаика периметральных дорожек |
| `patterned_terracotta_tiling` | Poly Haven Textures | CC0-1.0 | Узорная терракотово-розовая плитка (рифма с зоной `roze`) |
| `terracotta_floor_tiles` | Poly Haven Textures | CC0-1.0 | Обожжённая месопотамская глина амфор, горшков и труб |
| `Travertine001` | AmbientCG | CC0-1.0 | Пористый медовый травертин колонн, ступеней, вазонов и скамей |
| `Tiles144` | AmbientCG | CC0-1.0 | Состаренный золотистый известняк террасных площадок |
| `Bricks084` | AmbientCG | CC0-1.0 | Жёлто-охровый обожжённый вавилонский кирпич под рельефами |
| `Tiles132A` | AmbientCG | CC0-1.0 | Бирюзовая глазурованная плитка дна бассейнов (приглушить под сумерки) |
| `Tiles135B` | AmbientCG | CC0-1.0 | Тёмно-кобальтовый глазурованный кирпич фризов ворот Иштар |
| `Leaking012A` / `Leaking017B` | AmbientCG (Decal) | CC0-1.0 | DBuffer-подтёки воды под водомётами и высолы под карнизами |
| `Rope001` | AmbientCG | CC0-1.0 | Плетёные шнуры подхватов дворцовых пологов |

---

## §4. Архитектура освещения и аудит разделения зон (Lighting & ΔE76 Audit)

### 4.1 Бюджет освещения (`1` Directional Key + строго `6` Point Lights, `EV100 = 2.05`)

- **Время суток:** **Золотые месопотамские сумерки (Golden-Blue Hour Oasis)** — ключевое решение против клиппинга `D3 > 0.5%` на сверхсветлой зоне `yellow-light` (`#FFF4AD`, `L* = 95.6`!) и ради контраста тёплых вавилонских жаровен с прохладным небом и бирюзовыми водопадами.
- **Направленный ключ (1 шт., тени ON):** rotation **`[-55, 30, 0]`**, `3.8 lux`, `colorLinear [0.78, 0.82, 0.96]` (мягкий прохладно-золотой сумеречный свет), `CSM distanceUU = 3600`, 2 каскада.
- **Небо (`SkyLight`):** `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity = 2.8`, `colorLinear [0.64, 0.74, 0.98]`.
- **Точечные источники (строго 6 шт., тени OFF, все 5 практиков строго за рамой `\|X\| > 471.67` или `\|Y\| > 314.67`):**

| # | ID | Позиция `[X, Y, Z]` (UU) | Роль / источник | Цвет sRGB / Linear | Сила (cd) | Радиус (UU) | Мерцание (`amp` / `Hz`) |
|---|---|---|---|---|---|---|---|
| 1 | `oasis-twilight-fill` | `[0, 0, 760]` (профиль) | Прохладно-нейтральный купол поля | `[0.84, 0.88, 0.98]` | `215` | `1250` | нет |
| 2 | `brazier-portal-nw` | `[-280, -405, 118]` | Бронзовая жаровня у СЗ колоннады | `#FF9E44` | `64` | `430` | `0.16` / `4.4` |
| 3 | `brazier-portal-ne` | `[295, -405, 118]` | Бронзовая жаровня у СВ колоннады и ламассу | `#FFB35C` | `68` | `440` | `0.15` / `4.9` |
| 4 | `brazier-terrace-w` | `[-575, 45, 102]` | Жаровня западной перголы и водоёма | `#FFA54E` | `56` | `390` | `0.14` / `5.3` |
| 5 | `brazier-terrace-e` | `[580, -30, 105]` | Жаровня восточной пальмовой арки | `#FFA852` | `52` | `380` | `0.14` / `3.8` |
| 6 | `aqueduct-cascade-glow` | `[120, 365, -24]` | Прохладный бирюзовый отсвет южного каскада *(ниже рамы!)* | `#64C6EB` | `38` | `340` | `0.06` / `2.1` |

*Подсветка миниатюр (`heroLight`, Channel 1, `litPedestal: false`):* `H-key` `6.5 lux` `#FFF0E0` (`az +60°`, `el 42°`, `spec 0.42`, `contactShadowLength 0.1`); `H-rim` `3.25 lux` `#B4D4FF` (`az +165°`, `el 22°`, `spec 0.78`); `activeMul 1.15`, `breath 0.4 Hz ± 0.04`.
*`mapGrade`:* `nightEV = -0.32`, `nightSaturation = 0.80`, `lift = 1.48` (ниже, чем у Мармореали, чтобы не пробить `≥ 245` на `yellow-light`!), `maskSaturation = 1.28`, `liftSaturation = 1.16`, `maskInverseTintLinear = [0.96, 1.00, 1.06]` (слегка охлаждает жёлто-кремовую группу ради разведения).
*`fog`:* `ExponentialHeightFog` (`startDistanceUU = 2860`, `endDistanceUU = 6400`, `heightZ = -280`, `density = 0.24`, `maxOpacity = 0.55`, `colorLinear [0.18, 0.24, 0.40]`, volumetric OFF).

### 4.2 Количественный аудит рисков разделения зон (`ΔE76 ≥ 23.2`) — прямые замеры `hanging-gardens.webp`

| Соседняя пара зон | Измеренные цвета эскиза | Исходный `ΔE76` | Уровень риска | Контрмера `mapGrade` / света |
|---|---|---|---|---|
| **`roze` ↔ `gray`** | `#BB938D` ↔ `#B5B296` | **`20.27`** *(ниже 23.2!)* | **КРИТИЧЕСКИЙ** | Соседство в СЗ углу: усилить `maskSaturation = 1.28` + лёгкий хроматический сдвиг `roze` в тёплую розу и `gray` в прохладный известняк (целевой K1 `ΔE76 ≥ 24.5`), не допускать наложения оранжевого конуса `brazier-portal-nw` на СЗ стык. |
| **`gray` ↔ `green-light`** | `#B5B296` ↔ `#90AD6D` | **`23.60`** | **ВЫСОКИЙ** | Прямые сплит-клетки на северном верхнем ярусе: `maskSaturation 1.28` + прохладный `oasis-twilight-fill` удерживают разрыв `≥ 25.0`. |
| **`green-light` ↔ `green`** | `#90AD6D` ↔ `#4C7039` | **`24.18`** | **СРЕДНИЙ** | Тройная клетка СВ: сохранять яркостный разрыв `ΔL* = 23.8` без чрезмерного осветления `green`. |
| **`yellow` ↔ `yellow-light`** | `#DBBF51` ↔ `#FFF4AD` | `28.52` | **РИСК КЛИППИНГА D3** | `yellow-light` имеет `L* = 95.6`! Пониженный `nightEV = -0.32` и `lift = 1.48` держат пересвет `≥ 245` строго `≤ 0.35%` (лимит `≤ 0.5%`), сохраняя контраст золотого кольца выбора `#FFC857` с обводкой `#14110C` `1.5 UU`. |

---

## §5. Живое движение, VFX и эмбиент-звук (Live Motion, VFX & Ambient SFX)

### 5.1 Наружные Niagara VFX, `AnimMask` и `reducedMotion`

Все эффекты строго за контуром `\|X\| ≤ 471.67, \|Y\| ≤ 314.67`, CPU Niagara + `warmupS = 1.5`, заморожены в `-Bench`, уважают `reducedMotion: "off" | "freeze"`:

- **`AnimMask` RGBA (в режиме `paste`):** `R` — синхронное мерцание 4 бронзовых жаровен (`amp 0.14–0.16`, `6–14%` размах); `G` — мягкое покачивание крон финиковых пальм, кипарисов и бугенвиллеи (`ampPx 0.38 @ 0.22 Гц`, G7 `6–16%` в кронах, `≤ 0.1%` вне); `B` — сумеречная дымка над южной долиной Евфрата (`opacity 0.20`, `ΔL* 2–7`); `A` — маски спавна брызг и лепестков.
- **Водопады и акведуки:** анимированные UV-потоки `M_EnvWaterfall` / `WaterMaterials` по всем внешним каналам + 3 CPU-эмиттера брызг `NS_Env_FallsSpray` (CC BY 4.0 SoftTofuVFX) у подножия южного и боковых каскадов.
- **Огонь, благовония и лепестки:** слоистый огонь `NS_Env_FireCore/Tongues/Embers` на 4 бронзовых жаровнях; тонкая струйка бледно-серого дыма благовоний от `bronze-incense-censer`; 2 эмиттера падающих пурпурно-розовых лепестков бугенвиллеи (`NS_Env_GardenPetals`, `≤ 36` частиц) над тёмными кронами за рамой.
- **Шейдерное движение (`anims` / WPO):** мягкое колыхание шёлковых пологов северной аркады `draped-silk-canopy-curtain` (`0.28 Гц`) и ветер пальмовых листьев (`MPC_EnvScene`).

### 5.2 Амбиент-звук (`02-audio-design.md` §4.8)

- **Шина:** `Ambience` (60% по умолчанию, `−4 дБ` в бою, `−10 дБ` на паузе, mute в `-Bench` / `reducedMotion`).
- **Стерео-постель (петля 90 с, `−38 LUFS`):** перелив журчащих каменных акведуков и мягкий шум каскадных водопадов + тёплый вечерний ветерок в пальмовых листьях и далёкие южные сверчки.
- **Точечные one-shots (макс. 3 одновременно, `−30 ± 3 LUFS`, фиксированная панорама):**
  1. Порыв тёплого ветра с шелестом веерных пальмовых листьев и ткани пологов (панорама `−0.65 / +0.65`, раз в `18–42 с`, синхронно с порывом WPO).
  2. Мягкое потрескивание кедровых углей в бронзовых жаровнях (панорама `±0.55`, раз в `25–60 с`).
  3. Далёкий голос сумеречной горлицы / плеск струи в каменном бассейне (панорама `+0.30`, раз в `65–140 с`).
- **Музыкальная совместимость:** тоника **A** (*A Phrygian Dominant* — ближневосточный уд, арфа, мягкая рамочная перкуссия); вырез в `250–900 Гц` под журчание акведуков и тише `> 6 кГц` под сверчков.

---

## §6. Полный комплект пропсов (Complete Prop Kit — 40 пропсов)

| # | Ключ (`key`) | Название (RU / EN) | Роль | Приор. | `sizeM` → `H (UU)` | Размещение | Трис max | Маршрут (`acquisition`) | Источники (`sourcingKeys`) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `ishtar-glazed-lion-frieze` | Глазурованный фриз со львами ворот Иштар / Babylonian cobalt-glazed brick striding lion frieze | `hero` | P0 | `2.8×0.35×1.35` → `40.5` | `perimeter_n_we` | 10000 | `free_direct` | `sf-babylon-striding-lion`, `sf-guardians-ishtar-gate`, `sf-ishtar-lion-relief` |
| 2 | `babylonian-sandstone-arcade` | Вавилонская арочная колоннада / Monumental Babylonian tiered sandstone colonnade arcade | `backdrop` | P0 | `9.5×2.4×6.8` → `204` | `perimeter_n` | 34000 | `free_kitbash` | `sf-stone-aqueduct-arcade`, `sf-ishtar-gate-babylon` |
| 3 | `stepped-ziggurat-terrace-wall` | Ступенчатые подпорные стены зиккурата / Stepped Babylonian sandstone terrace retaining walls | `backdrop` | P0 | `6.0×1.8×3.8` → `114` | `perimeter_n_we` | 14000 | `blender_procedural` | `proc-hg-terrace-wall` |
| 4 | `carved-sandstone-staircase` | Монументальная каменная лестница террас / Carved Babylonian limestone terraced staircase | `backdrop` | P0 | `2.8×3.6×2.4` → `72` | `perimeter_n_we` | 9500 | `free_kitbash` | `sf-roman-marble-stairs`, `sf-mossy-stone-staircase` |
| 5 | `cascading-aqueduct-waterfall` | Каскадный акведук и водопады террас / Tiered turquoise Babylonian aqueduct channels and cascades | `animated` | P0 | `3.4×2.2×3.2` → `96` *(Ю вниз)* | `perimeter_all_water` | 6500 | `blender_procedural` | `proc-hg-aqueduct-waterfall`, `fab-water-materials`, `fab-softtofu-vfx` |
| 6 | `lion-head-waterspout` | Львиная горгулья-водомёт / Carved bronze and limestone lion head aqueduct waterspout | `hero` | P0 | `0.65×0.55×0.72` → `21.6` | `perimeter_n_we_s` | 4500 | `free_direct` | `sf-lion-fountain-head`, `sf-bronze-water-spout`, `ph-lion-head` |
| 7 | `babylonian-date-palm` | Вавилонская финиковая пальма / Tall realistic Babylonian date palm tree | `animated` | P0 | `4.5×4.5×7.2` → `216` | `perimeter_w_e_ne` | 48000 | `free_direct` | `sf-date-palm-40`, `sf-canary-date-palm-31`, `fab-date-palm-barsh` |
| 8 | `mediterranean-cypress-spire` | Стройный средиземноморский кипарис / Slender dark Mediterranean cypress garden spire | `animated` | P0 | `1.5×1.5×5.8` → `174` | `perimeter_n_we` | 24000 | `free_direct` | `sf-cypress-tree`, `ph-fir-tree-01` |
| 9 | `cascading-bougainvillea-vines` | Каскадная цветущая бугенвиллея и лианы / Cascading magenta bougainvillea and hanging garden vines | `animated` | P0 | `2.6×0.8×3.2` → `96` | `perimeter_n_we_corners` | 12000 | `free_direct` | `sf-bougainvillea-scan`, `sf-hanging-plants-pack`, `sf-modular-vines`, `fab-vine-plants` |
| 10 | `winged-lamassu-guardian` | Крылатый бык-ламассу у портала / Monumental carved Mesopotamian winged Lamassu guardian statue | `hero` | P0 | `1.4×2.8×3.6` → `108` | `perimeter_n` | 12000 | `free_direct` | `sf-persian-lamassu`, `sf-winged-spirit-nimrud` |
| 11 | `bronze-tripod-brazier` | Бронзовая вавилонская жаровня на треножнике / Ornate hammered bronze palace fire brazier on tripod plinth | `animated` | P0 | `0.95×0.95×1.55` → `46.5` | `perimeter_n_we` | 4800 | `free_kitbash` | `sf-roman-bathhouse-props`, `ph-brass-pot-01`, `fab-stylish-fire-vfx` |
| 12 | `carved-stone-water-basin` | Резной каменный бассейн террасы / Carved turquoise-tiled Babylonian garden catch basin | `hero` | P0 | `3.2×2.2×0.75` → `22.5` | `perimeter_we_n` | 5500 | `free_kitbash` | `sf-little-basin`, `sf-overgrown-courtyard-ruin`, `fab-water-materials` |
| 13 | `lush-tropical-understory-border` | Густой тропический садовый подлесок / Dense emerald tropical broadleaf ferns and garden shrubs | `animated` | P0 | `2.4×2.4×1.35` → `40.5` | `perimeter_w_e_n` | 12000 | `free_direct` | `ph-anthurium-botany-01`, `ph-calathea-orbifolia-01`, `ph-pachira-aquatica-01`, `ph-fern-02`, `ph-shrub-01`, `ph-shrub-02` |
| 14 | `south-lower-aqueduct-spillway` | Южный сливной парапет и каскадный обрыв / Low-profile South sandstone spillway parapet and cliff drop | `backdrop` | P0 | `12.0×2.4×0.72` → **`21.6`** *(≤25)* | `perimeter_s_low_drop` | 9500 | `blender_procedural` | `proc-hg-south-spillway`, `fab-water-materials` |
| 15 | `babylonian-crenellated-parapet` | Ступенчатый вавилонский парапет с зубцами / Stepped Neo-Babylonian crow-step merlon stone parapet | `backdrop` | P1 | `3.2×0.55×1.15` → `34.5` | `perimeter_n_we` | 4500 | `blender_procedural` | `proc-hg-crenellated-parapet` |
| 16 | `carved-stone-column-pillar` | Резная колонна из травертина / Fluted warm travertine and sandstone palace garden column | `hero` | P1 | `0.85×0.85×4.4` → `132` | `perimeter_n_we` | 6500 | `free_direct` | `sf-doric-order-columns`, `sf-corinthian-column` |
| 17 | `sandstone-garden-archway` | Песчаниковая садовая аркада-портал / Weathered arched Babylonian sandstone garden gateway | `hero` | P1 | `3.4×1.4×4.2` → `126` | `perimeter_we` | 11000 | `free_direct` | `sf-sandstone-archway-gate`, `sf-ishtar-gate-babylon` |
| 18 | `assyrian-relief-stele` | Месопотамская рельефная стела / Carved Mesopotamian cuneiform limestone relief stele | `hero` | P1 | `0.85×0.85×2.35` → `70.5` | `perimeter_n` | 8500 | `free_direct` | `sf-black-obelisk-assyria`, `sf-eagle-headed-relief`, `sf-winged-spirit-nimrud` |
| 19 | `mesopotamian-terracotta-amphora` | Вавилонские терракотовые амфоры и кувшины / Ancient Mesopotamian terracotta amphorae and oil jars | `dressing` | P1 | `0.55×0.55×0.95` → `28.5` | `perimeter_n_we` | 3500 | `free_direct` | `sf-cleveland-neck-amphora`, `sf-ancient-potteries`, `ph-antique-ceramic-vase-01`, `ph-ceramic-vase-01`, `ph-ceramic-vase-03` |
| 20 | `carved-limestone-planter-urn` | Резной каменный вазон с цветами / Carved stone palace urn planter overflowing with greenery | `hero` | P1 | `0.95×0.95×1.35` → `40.5` | `perimeter_n_we` | 5500 | `free_direct` | `sf-abney-memorial-urn`, `ph-planter-pot-clay`, `ph-ceramic-pot` |
| 21 | `hanging-brass-oil-lantern` | Подвесной латунный масляный светильник / Pierced brass Mesopotamian oil lantern and sconces | `animated` | P1 | `0.42×0.42×0.72` → `21.6` | `perimeter_n_we` | 3200 | `free_direct` | `ph-brass-diya-lantern`, `ph-brass-candleholders`, `ph-lantern-01` |
| 22 | `cedar-garden-pergola` | Ливанская кедровая садовая пергола / Weathered Lebanese cedar timber garden pergola trellis | `backdrop` | P1 | `4.2×2.8×3.6` → `108` | `perimeter_nw_ne` | 4800 | `blender_procedural` | `proc-hg-cedar-pergola` |
| 23 | `terraced-flowerbed-planter` | Террасная клумба с садовыми цветами / Low stone-edged raised Babylonian garden flowerbed | `dressing` | P1 | `2.2×1.1×0.65` → `19.5` | `perimeter_all_outer` | 4500 | `free_kitbash` | `ph-planter-box-01`, `ph-planter-box-02`, `ph-flower-gazania`, `ph-flower-ursinia`, `ph-potted-plant-01` |
| 24 | `carved-bull-head-medallion` | Барельеф головы священного быка / Sculpted Mesopotamian bronze-and-stone bull head medallion | `dressing` | P1 | `0.65×0.45×0.72` → `21.6` | `perimeter_n` | 3500 | `free_direct` | `ph-bull-head` |
| 25 | `chased-brass-water-vessels` | Чеканные бронзовые и латунные сосуды / Chased brass palace ewers, amphorae and offering pots | `dressing` | P1 | `0.65×0.65×0.78` → `23.4` | `perimeter_n_we` | 3200 | `free_direct` | `ph-brass-vase-01`, `ph-brass-vase-02`, `ph-brass-vase-03`, `ph-brass-vase-04`, `ph-brass-pot-02` |
| 26 | `ornate-garden-bench` | Резная садовая скамья из травертина / Carved limestone and travertine palace garden bench | `dressing` | P1 | `1.8×0.62×0.68` → `20.4` | `perimeter_we_s_low` | 3500 | `free_kitbash` | `sf-roman-bathhouse-props` |
| 27 | `desert-cliff-foundation-skirt` | Песчаниковый скальный цоколь оазиса / Arid warm sandstone cliff escarpment skirt below gardens | `backdrop` | P1 | `14.0×9.0×4.2` → `-126` *(юбка)* | `perimeter_all_skirt` | 26000 | `free_direct` | `ph-namaqualand-cliff-01`, `ph-namaqualand-cliff-02`, `ph-namaqualand-boulders-01`, `ph-rock-face-01` |
| 28 | `broadleaf-banana-palm-clump` | Куртина широколистных пальм и пахир / Lush tropical broadleaf palm and pachira oasis clump | `animated` | P1 | `2.2×2.2×2.4` → `72` | `perimeter_corners` | 10000 | `free_direct` | `ph-calathea-orbifolia-01`, `ph-anthurium-botany-01`, `ph-pachira-aquatica-01`, `ph-potted-plant-04` |
| 29 | `mosaic-terrace-walkway-slabs` | Мощёные плиты террас с мозаичной каймой / Beveled warm travertine flagstones with lapis mosaic trim | `backdrop` | P1 | `4.0×2.5×0.25` → `7.5` | `perimeter_all_apron` | 3500 | `blender_procedural` | `proc-hg-mosaic-walkway` |
| 30 | `jacaranda-flowering-canopy-tree` | Цветущее фиолетовое садовое дерево / Purple-blossoming ornamental palace garden tree | `animated` | P1 | `3.8×3.8×5.2` → `156` | `perimeter_w_nw` | 38000 | `free_direct` | `ph-jacaranda-tree` |
| 31 | `pomegranate-offering-bowl` | Чаша с гранатами и царскими кубками / Carved bowl of Mesopotamian pomegranates and brass goblets | `dressing` | P2 | `0.55×0.55×0.35` → `10.5` | `perimeter_n_e` | 2500 | `free_kitbash` | `ph-food-pomegranate-01`, `ph-brass-goblets`, `ph-carved-wooden-plate`, `sf-fruit-bowl` |
| 32 | `stone-aqueduct-sluice-gate` | Бронзовый затвор оросительного канала / Bronze-and-cedar miniature aqueduct irrigation sluice gate | `dressing` | P2 | `0.85×0.45×0.95` → `28.5` | `perimeter_we` | 2200 | `blender_procedural` | `proc-hg-sluice-gate` |
| 33 | `terracotta-clay-pots-cluster` | Группа терракотовых цветочных горшков / Clustered terracotta clay garden pots and herb planters | `dressing` | P2 | `0.85×0.85×0.62` → `18.6` | `perimeter_n_we_s` | 2800 | `free_direct` | `ph-planter-pot-clay`, `ph-ceramic-vase-02`, `ph-ceramic-vase-04`, `ph-potted-plant-02` |
| 34 | `woven-garden-baskets` | Плетёные тростниковые корзины садовников / Woven reed Mesopotamian orchard harvest baskets | `dressing` | P2 | `0.65×0.65×0.52` → `15.6` | `perimeter_we` | 2200 | `free_direct` | `ph-wicker-basket-01`, `ph-wicker-basket-02` |
| 35 | `bronze-incense-censer` | Бронзовая дворцовая курильница / Chased bronze Babylonian incense censer stand | `animated` | P2 | `0.42×0.42×0.85` → `25.5` | `perimeter_n` | 2400 | `free_kitbash` | `ph-brass-diya-lantern`, `ph-brass-candleholders` |
| 36 | `mossy-stepping-stones` | Мшистые камни у водоёмов / Wet moss-rimmed limestone stepping stones and pool boulders | `dressing` | P2 | `1.1×0.9×0.38` → `11.4` | `perimeter_all_low` | 2200 | `free_direct` | `ph-rock-moss-set-01`, `ph-sand-rocks-small-01`, `ph-stone-01` |
| 37 | `fallen-blossom-and-leaf-scatter` | Опавшие лепестки, мох и листья пальм / Scattered magenta petals, moss tufts and dry palm litter | `dressing` | P2 | `1.4×1.4×0.16` → `4.8` | `perimeter_all_low` | 1500 | `free_direct` | `ph-bark-debris-01`, `ph-moss-01`, `ph-flower-heliophila` |
| 38 | `terracotta-canal-pipes` | Терракотовые водопроводные трубы / Exposed ancient baked-clay Babylonian irrigation conduits | `dressing` | P2 | `0.35×1.8×0.35` → `10.5` | `perimeter_n_we` | 1600 | `blender_procedural` | `proc-hg-terracotta-pipes` |
| 39 | `draped-silk-canopy-curtain` | Драпированный шёлковый полог аркады / Royal indigo-and-gold linen-silk palace arcade curtain | `animated` | P2 | `2.2×0.45×3.4` → `102` | `perimeter_n` | 3200 | `blender_procedural` | `proc-hg-silk-canopy` |
| 40 | `wet-aqueduct-moss-decal` | Декали сырости акведука, мха и лепестков / DBuffer water-seepage, moss and petal seam decals | `dressing` | P2 | `2.4×2.4×0.05` → `1.5` | `perimeter_frame_seam` | 200 | `blender_procedural` | `proc-hg-wet-decal` |

**Сводка маршрутов (40/40):** `reuse_existing: 0` · `free_direct: 22` · `free_kitbash: 8` · `blender_procedural: 10` · `custom_tripo: 0` (нулевой расход кредитов Tripo; 5 установленных AI-allowed Fab-паков и 17 CC0-материалов `sources.json` переиспользуются напрямую!).

---

## §7. Каталог реалистичных бесплатных 3D-ассетов (Verified Free 3D Sourcing)

> **Гейт NoAI и проверка Sketchfab (`sketchfabPreImportGate`):** Строго исключены NoAI-паки (`Palms Pack 01 Trachycarpus`, `Megaplant_Library`, `StyleHex_Studio`, Quixel Megascans). Все 48 моделей Poly Haven CC0 и 16 новых CC0 PBR-текстур подтверждены по живому API `2026-12-04`. Все 29 кандидатов Sketchfab прошли проверку `isDownloadable=true`, лицензии (`CC0-1.0` / `CC BY 4.0`), отсутствие `noai`/`stylized`/`cartoon`/`lowpoly` по v3 search и `HTTP 200` через `sketchfab.com/oembed`. Перед скачиванием обязательна повторная проверка `tags` через `/v3/models/<uid>` на отсутствие `noai` (с CC0-фоллбэками Poly Haven / Blender).

| Ключ | Название и автор | Библиотека | Лицензия | Пропсы |
|---|---|---|---|---|
| `sf-babylon-striding-lion` | Babylon / Iraq - Striding Lion - SMÄK - Gl. 306 (Krvavac Ratko, `802a58a2…`) | Sketchfab | CC BY 4.0 | `ishtar-glazed-lion-frieze` |
| `sf-guardians-ishtar-gate` | Guardians of the Ishtar Gate (Moshe Caine, `a44e7bdf…`) | Sketchfab | CC BY 4.0 | `ishtar-glazed-lion-frieze` |
| `sf-persian-lamassu` | Persian Lamassu Gates of All Nations Persepolis (Shahriar Shahrabi, `ffc567af…`) | Sketchfab | CC BY 4.0 | `winged-lamassu-guardian` |
| `sf-winged-spirit-nimrud` | Winged protective spirit, Nimrud (danielpett / British Museum, `a900f8d6…`) | Sketchfab | CC BY 4.0 | `winged-lamassu-guardian`, `assyrian-relief-stele` |
| `sf-black-obelisk-assyria` | Black Obelisk of Shalmaneser III - Assyria (Nate Loper, `6a217030…`) | Sketchfab | CC BY 4.0 | `assyrian-relief-stele` |
| `sf-date-palm-40` / `sf-canary-date-palm-31` | Realistic HD Date palm (40/78 & 31/40) (PlantCatalog, `229821ea…`, `622ffb9d…`) | Sketchfab | CC BY 4.0 | `babylonian-date-palm` |
| `sf-cypress-tree` | Cypress tree (ElectroNick, `249d8cb5…`) | Sketchfab | CC BY 4.0 | `mediterranean-cypress-spire` |
| `sf-bougainvillea-scan` | Bougainvillea [Day 26] (Keith Ito, `83fa4bf4…`) | Sketchfab | CC BY 4.0 | `cascading-bougainvillea-vines` |
| `sf-cleveland-neck-amphora` | 1970.16 Neck Amphora (Cleveland Museum of Art, `0bb2525b…`) | Sketchfab | **CC0-1.0** | `mesopotamian-terracotta-amphora` |
| `sf-stone-aqueduct-arcade` | Ancient Roman Stone Aqueduct Arcade (mana5677, `d36bb936…`) | Sketchfab | CC BY 4.0 | `babylonian-sandstone-arcade` |
| `sf-lion-fountain-head` / `ph-lion-head` | Lion fountain head (`44393a46…`) + Poly Haven `lion_head` | Sketchfab / Poly Haven | CC BY 4.0 / **CC0-1.0** | `lion-head-waterspout` |
| `ph-bull-head`, `ph-jacaranda-tree`, `ph-food-pomegranate-01`, `ph-brass-diya-lantern`, `ph-anthurium-botany-01`, `ph-calathea-orbifolia-01`, `ph-namaqualand-cliff-01/02` | Проверенные CC0-модели Poly Haven (полный список из 48 моделей — в [sourcing.json](sourcing.json)) | Poly Haven | **CC0-1.0** | медальоны, тропики, гранаты, светильники, сосуды, скалы |

---

## §8. Черновик `S08ArtBoardProfiles.json` и чек-лист приёмки (UE5 Integration & QA)

### 8.1 Черновик профиля `hanging-gardens-twilight` / `hanging-gardens-original`

```json
{
  "lightProfile": {
    "id": "hanging-gardens-twilight",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": { "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0], "intensity": 3.8, "colorLinear": [0.78, 0.82, 0.96], "castShadows": true, "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.08 } },
    "sky": { "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome", "lowerHemisphereIsBlack": false, "intensity": 2.8, "colorLinear": [0.64, 0.74, 0.98] },
    "fog": { "colorLinear": [0.18, 0.24, 0.40], "density": 0.24, "heightFalloff": 0.24, "heightZ": -280, "startDistanceUU": 2860, "endDistanceUU": 6400, "maxOpacity": 0.55 },
    "mapGrade": { "nightEV": -0.32, "nightSaturation": 0.80, "lift": 1.48, "nightTintLinear": [0.98, 1.00, 1.04], "maskSaturation": 1.28, "liftSaturation": 1.16, "maskInverseTintLinear": [0.96, 1.00, 1.06] },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": { "enabled": true, "litPedestal": false, "key": { "lux": 6.5, "colorSrgb": "#FFF0E0", "azimuthDeg": 60, "elevationDeg": 42, "specularScale": 0.42, "contactShadowLength": 0.1 }, "rim": { "lux": 3.25, "colorSrgb": "#B4D4FF", "azimuthDeg": 165, "elevationDeg": 22, "specularScale": 0.78 } },
    "points": [{ "name": "oasis-twilight-fill", "role": "cool", "at": [0.0, 0.0, 760], "intensity": 215, "radiusUU": 1250, "colorLinear": [0.84, 0.88, 0.98] }]
  },
  "boardDraft": {
    "id": "hanging-gardens-original",
    "surface": "map-image",
    "light": "hanging-gardens-twilight",
    "k1DistanceMul": 1.25,
    "mapFrame": { "kit": "frame-002" },
    "mapImage": { "srcSize": [1337, 866], "uuPerPx": 0.6666667, "frameUU": 24 },
    "expect": { "spaces": 33, "zones": ["blue", "brown", "gray", "green", "green-light", "roze", "yellow", "yellow-light"], "starts": 4, "highGroundArrows": 19, "highGroundBlocksMovement": false },
    "conceptPaste": {
      "mode": "paste",
      "lights": [
        { "id": "brazier-portal-nw", "loc": [-280, -405, 118], "colorSrgb": "#FF9E44", "intensityCd": 64, "radius": 430, "flicker": { "amp": 0.16, "hz": 4.4 } },
        { "id": "brazier-portal-ne", "loc": [295, -405, 118], "colorSrgb": "#FFB35C", "intensityCd": 68, "radius": 440, "flicker": { "amp": 0.15, "hz": 4.9 } },
        { "id": "brazier-terrace-w", "loc": [-575, 45, 102], "colorSrgb": "#FFA54E", "intensityCd": 56, "radius": 390, "flicker": { "amp": 0.14, "hz": 5.3 } },
        { "id": "brazier-terrace-e", "loc": [580, -30, 105], "colorSrgb": "#FFA852", "intensityCd": 52, "radius": 380, "flicker": { "amp": 0.14, "hz": 3.8 } },
        { "id": "aqueduct-cascade-glow", "loc": [120, 365, -24], "colorSrgb": "#64C6EB", "intensityCd": 38, "radius": 340, "flicker": { "amp": 0.06, "hz": 2.1 } }
      ]
    }
  }
}
```

### 8.2 Чек-лист приёмки (Gates T1–T5 / D1–D6 / G5 / G8)

- [ ] **Топология и High Ground (`+1`):** 33 клетки, 8 зон, 4 старта, все 19 направленных стрелок `+1` оцифрованы и включены в `GameMask_4K`; движение по стрелкам двустороннее, бонус `+1` только смежным атакам по направлению стрелки.
- [ ] **Периметр и ближняя полоса:** `0` пивотов/Niagara внутри `\|X\| ≤ 471.67, \|Y\| ≤ 314.67`; на Юге (`Y > 312.67, \|X\| < 469.67`) всё `≤ 25 UU` (`south-lower-aqueduct-spillway ≤ 22 UU`), зазор OBB от всех 33 кругов `≥ 4 px`.
- [ ] **Гейты читаемости (`T1–T3` / `D1–D6`):** `roze↔gray ΔE76 ≥ 23.2`, `gray↔green-light ΔE76 ≥ 23.2`, пересвет `≥ 245` на `yellow-light` `≤ 0.5%`, `ringDL50 ≥ 30`, `D4edge ≥ 1.15`, `litPedestal: false`.
- [ ] **Гейты `paste` и GPU (`T4–T5` / `G8`):** плотность `T4 ≥ 0.8 texel/px`, параллакс `T5 ≤ 6 px`; K1 GPU `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, `≤ 450k` tris, `60 FPS`.
- [ ] **NoAI и Art Hub:** `0` NoAI-ассетов; `sketchfabPreImportGate` выполнен перед импортом; `map-kits.test.ts` PASS.
