# Аудит карты и производственный план: Венеция (Venice)

- **Слаг / Map ID:** `venice` *(scrapedId: 27; `venice.topology.json` — планируется)*
- **Набор / Герои:** *Battle of Legends, Volume Three* — **Blackbeard**, **Chupacabra**, **Loki**, **Pandora** (2–4 игрока, стандартная доска `md`, `420×275 мм`)
- **Дата аудита:** 2026-12-04
- **Эталон качества:** Мармореаль (`ENV-U16`, `bench-K1-1920x1080.jpg`) + база UE5 `Soho Review-28`
- **Референс эскиза (вне git, ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/YWv6FCOqVDjsbIuhVBo2p.avif` *(просмотрена конвертированная копия `venice.png`, `1337×866 px`)*
- **Связанные файлы:** [map.json](map.json) · [props.json](props.json) · [sourcing.json](sourcing.json)

---

## §1. Аудит локации, эскиза и механик (Location & Sketch Audit)

### 1.1 Историческая идентичность и детальное чтение официального эскиза (`venice.png`)

Официальная иллюстрация (`1337×866 px`) представляет **плотный островной квартал ренессансной Венеции XVI–XVII вв.** в слегка наклонной аксонометрической перспективе, где игровые клетки и пути проходят по скатам терракотовых крыш, арочным мостам и каменным набережным над бирюзовыми каналами:

1. **Сеть бирюзовых венецианских каналов (*Rio*) с гондолами (зоны `blue #6AAEAD` с волнистым узором воды и `blue-dark #285E8A` с золотыми звёздочками):**
   - Главный диагональный канал прорезает карту с северо-запада на юго-восток, соединяясь с западным протоком, северной развилкой и восточным каналом-бассейном.
   - В каналах отчётливо видны **чёрные венецианские гондолы** (две пришвартованы в западном канале, три идут под мостом в СЗ-протоке, две — у северного входа).
   - Узкие каменные набережные *фондамента* и деревянные причальные настилы со сваями и ступенями спускаются к зеленовато-бирюзовой воде.
2. **Арочные мосты из белого истрийского камня и кирпича (*Ponti*):**
   - Пять характерных ступенчатых арочных мостов перекинуты через каналы (на СЗ, северном центре, в центре карты, на востоке и у южной кромки).
   - **Ключевая визуальная особенность графа на эскизе:** несколько переходов (путей между клетками) **визуально пересекаются «мостом над каналом»** (с затемнённой подложкой под верхним ребром), поэтому при запекании `T_Venice_Map_BC_4K` критично сохранить идеально чёткий контраст линий переходов без шума на воде и крышах!
3. **Кварталы палаццо под терракотовой черепицей *коппи* (зоны `orange #CD6A40`, `red #BF444B` с венецианской парчой-дамаском, `green #82A76E`, `yellow #E1AF62`, `violet #8D7A96` на СВ, `gray #6B6464` с шестиугольной брусчаткой на ЮВ):**
   - Сплошные массивы тёплых выветренных **терракотовых кровель (*coppi*)**, над которыми возвышаются десятки **характерных венецианских дымоходов-раструбов (*camini veneziani*)** в форме перевёрнутого колокола, а также кровельные деревянные террасы (*altane*) и слуховые башенки.
   - Фасады палаццо выполнены из выцветшей охристой, кремовой и розовой штукатурки с арочными венецианскими окнами (*polifora*/*trifora*), тёмными ставнями и каменными балконами.
4. **Знаковые микро-ориентиры на эскизе:**
   - **Шахматная мраморная площадь *кампо*** (чёрно-белые плиты) — сразу к северу от центра у главного моста.
   - **Верёвки с развешанным белым бельём** — натянуты поперёк узкого юго-западного переулка *калли* прямо над логотипом.
   - **Деревянная приставная лестница** — прислонена к стене палаццо в юго-восточном квартале (`blue-dark/gray`).
   - **Белые адриатические чайки** — парят над юго-западной зелёной крышей и юго-восточным каналом.
   - **4 стартовые клетки:** `1` (СВ фиолетовая крыша), `2` (З зелёная крыша), `3` (ЮВ тёмно-сине-серая клетка у канала), `4` (СЗ оранжево-красный палаццо у моста).
   - **Зачистка логотипа:** плашка **`UNMATCHED | VENICE`** в левом нижнем углу (`SW`) закрашивается продолжением терракотовой крыши и тёплой штукатурной стены при запекании 4K-плиты.

### 1.2 Топология и официальные правила (*Battle of Legends, Volume Three*)

| Параметр | Значение |
|---|---|
| Формат плиты | Стандартная 2–4p `md` (`420×275 мм`), исходник `1337×866 px` → **`891.333 × 577.333 UU`** при `2/3 UU/px` |
| Клетки / зоны / старты | **33 клетки**, **8 зон** (`orange`, `green`, `yellow`, `gray`, `red`, `violet`, `blue`, `blue-dark`), **4 старта** (`1`–`4`) |
| Спецмеханики доски | **Отсутствуют** (проверено по обзорам официального комплекта *Battle of Legends, Vol. 3*): в отличие от обратной стороны (*Santa's Workshop* с конвейерами), Венеция играется по классическим базовым правилам Unmatched; её характер определяют извилистые маршруты, мультизонные мосты и визуальные перекрёстки-путепроводы. |
| Статус топологии | Фикстура `backend/prisma/fixtures/boards/venice.topology.json` отсутствует (планируется на этапе сборки). |

---

## §2. Пространственная анатомия и диорама (Spatial & Diorama Anatomy)

### 2.1 Слои и точные габариты

| Слой | Координаты / размер в UE5 | Правила и реализация |
|---|---|---|
| **Игровая 4K-плита (`map-image`)** | **`891.333 × 577.333 UU`** (`1337×866 px` × `2/3 UU/px`), `|X| ≤ 445.667`, `|Y| ≤ 288.667`, `Z = -0.5 UU` | `T_Venice_Map_BC_4K` (`4096×4096` sRGB, логотип в ЮЗ углу убран) + `GameMask_4K` (+6 px ореол) + `GameSDF_4K` + `SpaceID_4K`. Чёткие линии переходов и затенение «мостов над каналами» сохраняются 1:1 без 3D-перекрытий. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур **`|X| ≤ 469.667`, `|Y| ≤ 312.667`** | 20 модулей тёмного состаренного дерева (`M_MapFrameWood`) + стальные скобы (`MI_MapFrame002_Iron`, `+2 UU`). Жёстко отделяет читаемую карту от внешнего 3D-квартала. |
| **Поднос `T2` и полки** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU` (`Y ∈ [-515, +425]`), `top Z = -3 UU` | **Север (`-Y`) = `202.33 UU`** · **Юг (`+Y`) = `112.33 UU`** · **Запад/Восток (`±X`) = `310.33 UU`**. |

### 2.2 Композиция четырёх сторон периметра (уровень плотности Мармореали)

1. **Северный фланг (`Y = -315..-515`, глубина `202.33 UU`, силуэт до `230–250 UU`):**
   - *Архитектурный горизонт:* непрерывная асимметричная панорама венецианских палаццо `venetian-palazzo-facade` (китбаш Innerscene + Poly Haven) под скатами `terracotta-coppi-roof-block`, увенчанных десятком раструбных дымоходов `venetian-cone-chimney`, кровельной террасой `rooftop-altana-terrace` и медными водостоками `copper-palazzo-gutter`.
   - *Северная площадь кампо:* шахматная мостовая `campo-checkered-plaza-apron`, центральный колодец-фонтан `venetian-stone-wellhead`, геральдический **Крылатый лев Святого Марка `winged-lion-column-statue`**, резной готический барельеф `doges-palace-relief-column` (скан Моста Вздохов!), мраморные нишевые статуи `classical-palazzo-statue`, каменные балюстрады `venetian-balcony-balustrade`, вьющийся плющ `palazzo-climbing-ivy` и пара кованых фонарей `venetian-street-lantern` (`campo-lamp-north`, `palazzo-lamp-ne`).
2. **Западный фланг (`X = -475..-780`, ширина `310.33 UU`):**
   - *Ближний канал и остерия:* арочный мост `venetian-arched-canal-bridge` (подсвечен `canal-lamp-nw`), кованые ворота дворика `wrought-iron-courtyard-gate`, столики прибрежной остерии `canal-cafe-table-set`, витрина ремесленника с карнавальной маской `venetian-carnival-mask-display` и золочёным зеркалом `gilded-artisan-wall-mirror`, настенные фонари `venetian-wall-bracket-lamp` (`osteria-lamp-west`), винные бочки `venetian-cargo-barrels` и ящики `merchant-cargo-crates`.
   - *Дальний ряд:* узкий переулок *калли* с натянутыми **верёвками с колышущимся бельём `alley-clothesline-drapes`**, боковые фасады палаццо с балконными цветочницами `window-flower-planter-box` и садовыми кипарисами `lagoon-cypress-accent` в СЗ углу.
3. **Восточный фланг (`X = +475..+780`, ширина `310.33 UU`):**
   - Восточный арочный мост `venetian-arched-canal-bridge`, приставная деревянная лестница `leaning-canal-ladder` (эхо ЮВ-квартала на эскизе), шпага скьявона у сторожевой арки `venetian-sidesword-trophy`, фонарь `venetian-street-lantern` (`quay-lamp-east`), терракотовые вазоны `terracotta-olive-planter`, глиняные амфоры `ceramic-amphora-urn`, каменный портал `carved-palazzo-archway-door` и замыкающая стена палаццо под терракотовой крышей.
4. **Южная ближняя полоса (`Y = +315..+425`, глубина `112.33 UU`, строгий потолок `≤ 25 UU` при `|X| < 469.67`):**
   - Открытый фасад южного канала/лагуны: каменная набережная **`fondamenta-quay-wall-south` (`maxZ ≤ 21.6 UU`)**, деревянный причал **`canal-timber-landing-dock` (`≤ 21 UU`)**, низкая скамья `marble-campo-bench` (`24 UU`), причальный круг и канаты `canal-mooring-ring-lifebuoy` (`7.2 UU`), одиночные купеческие ящики (`21 UU`) и винные бочки (`22.5 UU`).
   - В самой бирюзовой воде ниже `Z = -8 UU` — **две чёрные покачивающиеся венецианские гондолы `venetian-gondola`**, пришвартованные к сваям **`pali-da-casada-mooring-posts`** (верхушки свай в центральной южной полосе строго `≤ 23 UU` над `Z = 0`!), а уступы фундамента `coastal-limestone-canal-footing` и декали `canal-waterline-moss-decal` создают мокрый шов воды и камня.

### 2.3 Выбор режима задника (`paste` vs `lit3d`) и инварианты `layout_check.py`

- **Рекомендуемый режим:** **`paste` по умолчанию** (`T_Venice_ConceptPlateB` `8064×4536` + `AnimMask RGBA` + слой водной ряби `T_ConceptWater` + 38 внешних 3D-пропсов; откат `-NoConceptPaste → lit3d`).
- **Критерий перехода на `lit3d`:** если высокие скаты крыш и арочные мосты на северном и боковых флангах покажут параллакс `T5 > 6 px` между `K1` и `K2×1.6`, верхний пояс палаццо переводится в полный `lit3d` с сохранением водной поверхности на базе `WaterMaterials`.
- **Инварианты `layout_check.py`:** `0` пивотов и Niagara внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; ближняя южная полоса строго `maxZ ≤ 25 UU`; зазор до всех 33 кругов `≥ 4 px`; тени ключа `[-55,30,0]` не ложатся на северные и западные клетки (`orange`, `red`, `green`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг (Surfaces & Materials)

### 3.1 Палитра и тактильные переходы

Венеция держится на знаменитом **средиземноморском цветовом контрасте тёплой выжженной терракоты/охры и холодной бирюзовой лагунной воды**:
- Бирюзовые венецианские каналы (*Rio*): `#1B4D59` → `#2B7D82` → светлая рябь `#6AAEAD` + тёплые отблески фонарей `#D98C40`
- Белый истрийский известняк (*Pietra d'Istria*) и шахматный мрамор: `#C7C2B6` → `#8F8B82` с зелёной ватерлинией `#2D4A38`
- Обожжённая терракотовая черепица *коппи*: `#8F4229` → `#CD6A40` → выцветшая охра `#C88A55`
- Выветренная венецианская штукатурка палаццо: охра `#D6A566`, увядшая роза `#B45A52`, обнажённый старый кирпич `#7D3B2F`
- Чёрный лак гондол и кованое железо фонарей: `#16181C` + латунные акценты `#C99D4E`
- Тёплые пулы кованых фонарей: `#FF9F48` → `#FFB060`

### 3.2 Повторно используемые CC0-материалы проекта (`material-library/sources.json`)

| ID (`sources.json`) | Класс | Применение в Венеции | Калибровка шероховатости |
|---|---|---|---|
| `Marble012` | `stone_base` | Белый истрийский известняк балюстрад, мостов, порталов и Льва Св. Марка | `0.48–0.66` (выветренный камень, не полированный салон) |
| `Tiles143` | `marble_paving` | Каменные плиты набережных *фондамента* | `0.42–0.60` (сырая кромка `0.24`) |
| `PavingStones138` | `stone_paving` | Каменная брусчатка переулков и подходов к мостам | `0.54–0.72` |
| `Rock058` | `rough_rock` | Нижние известняковые устои и фундаменты в воде | `0.52–0.82` |
| `Moss002` | `moss_forest_floor` | Зелёная водорослевая ватерлиния каналов и мох в швах мостов | `0.36–0.58` (влажная у воды) |
| `Ground076` / `LeafSet024` / `Bark012` | `earth`/`foliage`/`bark` | Почва кадок, плющ на стенах, кипарисы и лавр в двориках | `0.45–0.78` |
| `Planks023A` / `Wood051` | `deck_planks`/`wood` | Причалы, террасы *альтана*, винные бочки, ящики, столики, лестница | `0.54–0.84` |
| `Wood066` | `lacquered_wood` | Чёрный смоляной и лакированный корпус венецианских гондол | `0.24–0.36` |
| `Metal038` / `Metal009` | `steel_blued`/`forged` | Кованые фонари, ворота корте, скобы ящиков и обручи бочек | `0.34–0.54` |
| `Metal012` | `steel_polished` | Полированный носовой гребень *ферро* гондолы и клинок шпаги | `0.10–0.20` |
| `Metal042A` / `Metal048A` / `Metal008` | `gold`/`brass`/`bronze` | Позолота масок и зеркал, латунь фонарей, патинированные медные водостоки | `0.18–0.36` |
| `Leather030` / `Fabric061` | `leather`/`linen` | Рукоять шпаги, скатерти остерии, полотна маркиз | `0.50–0.86` |
| `water_ripple` | `water_ripple` (`T_Ground_WaterRipple_N`) | Микрорябь каналов и влажных пятен на ступенях *фондамента* | Normal-only, DirectX |

### 3.3 Новые проверенные CC0 PBR-текстуры (Poly Haven и AmbientCG — 0 дублей с `sources.json`)

| ID | Библиотека | Проверенный URL | Назначение |
|---|---|---|---|
| `clay_roof_tiles` / `02` / `03` | Poly Haven (CC0) | `https://polyhaven.com/a/clay_roof_tiles` · `02` · `03` | Три оттенка терракотовой полукруглой черепицы *коппи* для живого разнообразия крыш |
| `red_plaster_weathered` | Poly Haven (CC0) | `https://polyhaven.com/a/red_plaster_weathered` | Выветренная розовато-терракотовая штукатурка венецианских палаццо |
| `yellow_plaster` / `02` | Poly Haven (CC0) | `https://polyhaven.com/a/yellow_plaster` · `yellow_plaster_02` | Тёплая венецианская охра и кремовая штукатурка фасадов |
| `red_brick_plaster_patch_02` | Poly Haven (CC0) | `https://polyhaven.com/a/red_brick_plaster_patch_02` | Осыпающаяся штукатурка с обнажённым красным венецианским кирпичом |
| `plaster_stone_wall_01` | Poly Haven (CC0) | `https://polyhaven.com/a/plaster_stone_wall_01` | Каменно-штукатурные цоколи и опоры арочных мостов |
| `checkered_pavement_tiles` / `marble_mosaic_tiles` / `marble_tiles` | Poly Haven (CC0) | `https://polyhaven.com/a/checkered_pavement_tiles` · `marble_mosaic_tiles` · `marble_tiles` | Шахматное мощение *кампо* (как на `venice.png`) и истрийские плиты набережных |
| `terracotta_floor_tiles` | Poly Haven (CC0) | `https://polyhaven.com/a/terracotta_floor_tiles` | Терракотовые вазоны, амфоры и плитка лоджий |
| `rough_linen` / `velour_velvet` | Poly Haven (CC0) | `https://polyhaven.com/a/rough_linen` · `velour_velvet` | Развешанное льняное бельё над переулками и бордовый бархат гондол |
| `RoofingTiles014B` | AmbientCG (CC0) | `https://ambientcg.com/view?id=RoofingTiles014B` | Грязная замшелая старая черепица для теневых северных скатов |
| `PavingStones130` | AmbientCG (CC0) | `https://ambientcg.com/view?id=PavingStones130` | Шестиугольное мощение (рифмуется с ЮВ серой зоной `gray` на `venice.png`) |
| `Bricks094` / `Planks039` / `Metal029` / `Plaster004` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Bricks094` · `Planks039` · `Metal029` · `Plaster004` | Старый кирпич дымоходов, мокрые просмолённые причалы, чёрная ковка, белая штукатурка |
| `Rope001` / `Wicker008A` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Rope001` · `Wicker008A` | Швартовые канаты гондол, верёвки для белья и плетёные корзины |
| `Leaking013A` / `Leaking012A` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Leaking013A` · `Leaking012A` | DBuffer-подтёки дождя и солевая влажная ватерлиния вдоль всех каналов |

### 3.4 Микро-сторителлинг (читаем на `K2×1.6` / `K2×2.5`)

1. **Пристань гондольеров (Южный канал):** чёрная гондола с полированным стальным *ферро*, привязанная пеньковым канатом к облупленным полосатым сваям *пали да казада* у зелёной ватерлинии, рядом спасательный круг, винные бочки и ящики с пряностями.
2. **Северное кампо Святого Марка:** шахматный мраморный двор с колодцем *вера да поццо*, статуей Крылатого льва, резной колонной с барельефом и тёплым кованым фонарём, золотящим истрийский камень.
3. **Западный переулок мастеров:** остерия со столиками и бутылями вина, витрина с золотой венецианской маской и зеркалом, а высоко над переулком *калли* — колышущееся льняное бельё на верёвках.
4. **Восточный мост и набережная:** ступенчатый арочный *понте* с плющом, прислонённая к осыпающейся штукатурке лестница, терракотовые амфоры и венецианская шпага у сторожевого прохода.

---

## §4. Архитектура освещения и читаемость (Lighting Architecture)

### 4.1 Базовый рендер-контракт и направленный ключ

- **Контур:** DX12/SM6 + Lumen + TSR 100%, фиксированная экспозиция **`EV100 = 2.05`** (`histogram-fixed`, `minBrightness = maxBrightness = 4.14106`, `bias = 0.0`).
- **Время суток:** **Венецианские адриатические сумерки («Crepuscolo Veneziano»)** — чистый серебристо-голубой «синий час» над Адриатической лагуной в контрасте с тёплыми янтарными коваными фонарями, отражающимися в бирюзовой воде каналов (полностью сохраняет узнаваемость солнечной терракоты и бирюзы эскиза при глубине уровня Мармореали).
- **Directional Key (1 шт., shadows ON):** rotation **`[-55, 30, 0]`**, `intensity = 3.45 lux`, `colorLinear = [0.66, 0.75, 0.96]`, `CSM distanceUU = 3600`, `cascades = 2`, `contactShadowLength = 0.08`.
- **SkyLight:** `/Game/S08/Render/TC_S08_AmbientDome`, `lowerHemisphereIsBlack = false`, `intensity = 2.85`, `colorLinear = [0.62, 0.74, 0.98]`.

### 4.2 Точная таблица точечных источников света (строгий бюджет ≤ 6 Point Lights, shadows OFF)

Суммарно: **1 профильный источник** (`venice-dusk.points`) + **5 локальных практических пулов** строго за пределами рамки (`|X| > 471.67` или `Y < -314.67`) = **6 Point Lights**.

| # | ID источника | Привязка к объекту периметра | Координаты `[X, Y, Z]` (UU) | Цвет sRGB / Linear | Сила (cd) | Радиус (UU) | Мерцание (`amp` / `hz`) | Контроль зон (`Jaccard < 0.5`) |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `lagoon-twilight-pool` *(profile)* | Широкий прохладный лагунный купол над доской | `[0, 0, 750]` | `[0.80, 0.88, 1.0]` | **245** | 1250 | нет | Равномерный свет над всеми 33 клетками (`surround/map ≈ 0.63`) |
| 2 | `canal-lamp-nw` *(local)* | Кованый фонарь у СЗ арочного моста | `[-515, -265, 92]` | `#FFA048` | **56** | **390** | `0.08` / `3.9 Гц` | Строго ограничен радиусом 390 UU, чтобы не сжать пару `orange↔red` у Старта 4! |
| 3 | `campo-lamp-north` *(local)* | Фонарь северного кампо у Крылатого льва и колодца | `[+15, -345, 98]` | `#FFB060` | **66** | 430 | `0.07` / `3.5 Гц` | Освещает шахматную площадь, Льва Св. Марка и аркаду (не накрывает одну зону) |
| 4 | `palazzo-lamp-ne` *(local)* | Настенный фонарь СВ палаццо и канала | `[+518, -250, 94]` | `#FF9F48` | **58** | 410 | `0.09` / `4.4 Гц` | Оживляет СВ аркаду и терракотовую крышу без заливки `violet` |
| 5 | `osteria-lamp-west` *(local)* | Западный фонарь остерии, маски и переулка с бельём | `[-525, +115, 86]` | `#FFA44C` | **54** | 400 | `0.10` / `4.9 Гц` | Подсвечивает остерию, мост и край западного канала |
| 6 | `quay-lamp-east` *(local)* | Восточный набережный фонарь у лестницы и моста | `[+525, +135, 86]` | `#FFA24A` | **50** | 390 | `0.08` / `4.1 Гц` | Подчёркивает восточный мост, воду и край `gray`/`blue-dark` |

### 4.3 Свет миниатюр (`heroLight`, Channel 1, `litPedestal: false`)

- **H-key:** `lux = 6.5`, `#FFF0E0`, `azimuthDeg = +60°`, `elevationDeg = 42°`, `cones = 22°/32°`, `heightMul = 2.5`, `radiusMul = 2.2`, `specularScale = 0.42`, `contactShadowLength = 0.1`.
- **H-rim:** `lux = 3.2`, `#C8D8FF`, `azimuthDeg = +165°`, `elevationDeg = 22°`, `cones = 16°/30°`, `heightMul = 1.0`, `radiusMul = 2.0`, `specularScale = 0.85`.
- **Состояния:** `activeMul = 1.15`, `breathHz = 0.4`, `breathAmp = 0.04` (заморожено в `-Bench`), `defeatedMul = 0.0`.

### 4.4 `mapGrade`, `fog` и точный CIELAB `ΔE76` аудит 8 зон (`ΔE76 ≥ 23.2`)

Замеры реальных пикселей эскиза `venice.png`: `orange #CD6A40` (`L*=55.7`), `green #82A76E` (`L*=64.6`), `red #BF444B` (`L*=46.6`), `yellow #E1AF62` (`L*=74.5`), `blue #6AAEAD` (`L*=66.8`), `blue-dark #285E8A` (`L*=38.4`), `violet #8D7A96` (`L*=53.8`), `gray #6B6464` (`L*=43.0`).

| Пара зон | Цвета (из `venice.png`) | Базовый CIELAB `ΔE76` | Уровень риска и меры защиты |
|---|---|---:|---|
| **`orange` ↔ `red`** *(СЗ мост / Старт 4 — смежные!)* | `#CD6A40` ↔ `#BF444B` | **24.41** | **Критический смежный риск (запас всего +1.21 над порогом 23.2!):** тёплый оранжевый свет у СЗ моста способен сместить `orange` к `red`. **Мера:** `canal-lamp-nw` ограничен до `56 cd` / `r = 390 UU`, `mapGrade.maskSaturation = 1.42`, `maskInverseTintLinear = [0.97, 1.01, 1.00]` — усиливает разделение терракотово-оранжевого и малиново-красного! |
| **`violet` ↔ `gray`** *(СВ vs ЮВ — не смежные, глобальный риск)* | `#8D7A96` ↔ `#6B6464` | **19.87** | **Риск спутать в сумерках:** не соприкасаются напрямую на графе, но при десатурации лиловый сольётся с серым. **Мера:** `maskSaturation = 1.42` + `liftSaturation = 1.28` + чёткие `zoneIconSrgb` при наведении. |
| **`blue-dark` ↔ `violet`** *(восток)* | `#285E8A` ↔ `#8D7A96` | **27.73** | Надёжный запас; поддерживать холодный синий в `nightTintLinear = [0.97, 1.0, 1.04]`. |
| **`blue-dark` ↔ `gray`** *(ЮВ мультизонные клетки)* | `#285E8A` ↔ `#6B6464` | **31.40** | Уверенный запас; не затемнять `nightEV` глубже `-0.28`. |
| **`blue` (`#6AAEAD`) vs кольцо `choice #4CD2DC`** | бирюза ↔ циан | — | Сходный тон воды и кольца выбора цели: обязательная тёмная обводка **`strokeUU = 1.6`** (`#14110C`) на `reach` и `choice` гарантирует `T2 ΔL* ≥ 30`. |

- **`mapGrade` (`MI_Venice_MapBoard`):** `nightEV = -0.28`, `nightSaturation = 0.82`, `lift = 1.62`, `nightTintLinear = [0.97, 1.0, 1.04]`, `maskSaturation = 1.42`, `liftSaturation = 1.28`, `maskInverseTintLinear = [0.97, 1.01, 1.00]`.
- **`ExponentialHeightFog`** (для rollback/lit3d): `colorLinear = [0.16, 0.24, 0.36]`, `density = 0.22`, `heightFalloff = 0.24`, `heightZ = -300`, `startDistanceUU = 2880`, `endDistanceUU = 6400`, `maxOpacity = 0.72`, volumetric OFF.

---

## §5. Живое движение, VFX и эмбиент-SFX (Live Motion, VFX & Ambient SFX)

### 5.1 Внешние Niagara VFX, `AnimMask` и `reducedMotion` (строго вне `|X| ≤ 471.67, |Y| ≤ 314.67`)

- **`AnimMask` RGBA (`T_Venice_ConceptAnim`) + водный слой (`T_ConceptWater`):**
  - **`R` (мерцание огней):** синхронное мерцание (`6–12%`) 5 кованых фонарей и их тёплых янтарных отражений в каналах (`3.5–4.9 Гц`).
  - **`G` (ветер):** лёгкое колыхание льняного белья на верёвках `alley-clothesline-drapes`, плюща на стенах и СЗ/СВ кипарисов (`ampPx 0.38 @ 0.26 Hz`).
  - **`B` (лагунная дымка и течение воды):** деликатная морская дымка над южной лагуной (`opacity 0.18`) + медленный сдвиг ряби и бликов бирюзовых каналов (`flow.regions`, `WaterMaterials` `T_Water_Normal`).
  - **`A` (маска спавна):** дымоходы *камино* и ореолы фонарей.
- **CPU Niagara эмиттеры (`warmupS = 4.0`, заморожены в `-Bench`, отключаются при `reducedMotion`):**
  1. `NS_Env_VeniceChimneySmoke` *(2–3 северных раструбных дымохода `venetian-cone-chimney`, база `NS_Env_SohoChimneySmoke`)*: тонкий серебристо-тёплый дымок вечерних очагов (`≤ 24` частиц, никогда не огненно-красный!).
  2. `NS_Env_VeniceLagoonMotes` *(2 эмиттера у западного и восточного фонарей, база `NS_Sparkling_Animate_2`)*: лёгкие тёплые вечерние мошки/пылинки в конусе фонаря (`≤ 18` частиц).
  3. *Далёкий силуэт чайки (опционально вне кадра поля)* — редкий медленный пролёт на дальнем ЮЗ/ЮВ краю над лагуной (`Z = +40`, `|X| > 560`, никогда не заходит на 4K-плиту!).
- **Анимации пропсов (`anims`):** покачивание чёрных гондол `venetian-gondola` в каналах (`swayDeg 2.2 @ 0.30 Hz`), мягкое WPO-колыхание белья `alley-clothesline-drapes` (`0.34 Hz`). При `reducedMotion = "off"|"freeze"` все частицы и анимации останавливаются.

### 5.2 Эмбиент-SFX и музыкальная совместимость (`02-audio-design.md` §4.8)

- **Шина:** `Ambience` (`60%` по умолчанию, `-4 dB` в бою, `-10 dB` на паузе, mute в `-Bench` и `reducedMotion`).
- **Стерео-постель (`60–120 с`, `-38 LUFS`):** мягкий плеск воды венецианских каналов о каменные ступени *фондамента* и борта пришвартованных гондол + тёплый далёкий гул вечернего средиземноморского города.
- **Точечные one-shots (максимум 3, `-30 ± 3 LUFS`, фиксированная панорама, без боевых звуков!):**
  1. *Деревянный скрип гондолы и тихий всплеск весла* (раз в `20–48 с`, панорама `-0.50` / `+0.45`, синхронизировано с волной канала).
  2. *Далёкий крик адриатических чаек* (раз в `55–130 с`, тихо `-32 LUFS`, панорама `-0.65`, эхо чаек на `venice.png`).
  3. *Далёкий мягкий перезвон колокола венецианской кампанилы* (раз в `95–180 с`, очень мягкий тональный отзвук в тонике **A**, `-33 LUFS`, панорама `+0.55`; без резкой атаки, не путается с `CUE-015`).
- **Музыка (Тоника A):** лад **A Dorian / A Harmonic Minor** (`88–96 BPM`, барочная скрипка, лютня/мандолина, виолончель); диапазон `200–700 Гц` приоткрыт для плеска воды, `> 6 кГц` чист для чаек и звона.

---

## §6. Полный кит пропсов (`props.json` — 38 позиций, 100% паритет с `sourcing.json`)

Формула масштаба: `gameHeightUU = sizeM[2] × 30` (`MAP_KIT_HEIGHT_FACTOR = 0.3`).

| # | `key` | Название (RU / EN) | Роль | Приор. | `sizeM` (м) → H (UU) | Размещение | `trisMax` | Маршрут (`acquisition`) |
|---:|---|---|---|---|---|---:|---:|---|
| 1 | `venetian-palazzo-facade` | Фасад венецианского палаццо / Renaissance Venetian palazzo facade | backdrop | P0 | `10.5×4.6×7.6` → 228 | N / outer W/E | 24000 | `free_kitbash` |
| 2 | `venetian-arched-canal-bridge` | Арочный венецианский мост понте / Arched Venetian canal bridge | hero | P0 | `6.2×2.8×2.6` → 78 | W/E/N canals | 12000 | `free_direct` |
| 3 | `venetian-gondola` | Венецианская гондола / Black lacquered Venetian gondola | animated | P0 | `1.4×7.2×0.8` → **24*** | S/W/E water | 6500 | `free_kitbash` |
| 4 | `venetian-street-lantern` | Кованый венецианский фонарь / Wrought-iron canal streetlamp | animated | P0 | `0.55×0.55×3.3` → 99 | N/W/E quays | 3800 | `free_direct` |
| 5 | `venetian-wall-bracket-lamp` | Настенный венецианский фонарь-бра / Wall scrolled lantern | animated | P0 | `0.45×0.55×0.85` → 25.5 | N/W/E walls | 2800 | `free_direct` |
| 6 | `fondamenta-quay-wall-south` | Набережная фондамента / Istrian-stone fondamenta quay wall | hero | P0 | `5.0×1.8×0.72` → **21.6** | S near-band | 4200 | `blender_procedural` |
| 7 | `venetian-cone-chimney` | Венецианский дымоход камино / Flared Venetian terracotta chimney | animated | P0 | `0.95×0.95×1.9` → 57 | N/W/E roofs | 2200 | `blender_procedural` |
| 8 | `pali-da-casada-mooring-posts` | Швартовые столбы пали да казада / Striped mooring pilings | dressing | P0 | `0.8×0.8×2.4` → 72* *(S ≤23)* | S/W/E water | 2600 | `blender_procedural` |
| 9 | `winged-lion-column-statue` | Крылатый лев Святого Марка / Winged Lion of St. Mark statue | hero | P0 | `1.8×1.1×2.2` → 66 | N campo | 9500 | `free_direct` |
| 10 | `venetian-balcony-balustrade` | Каменная балюстрада и балкон / Carved Istrian balustrade | hero | P0 | `2.8×0.65×1.15` → 34.5 | N/W/E walls | 4200 | `free_direct` |
| 11 | `terracotta-coppi-roof-block` | Скат черепичной крыши коппи / Terracotta coppi roof section | backdrop | P0 | `6.5×4.2×2.8` → 84 | N/W/E roofs | 6500 | `blender_procedural` |
| 12 | `campo-checkered-plaza-apron` | Шахматная мостовая кампо / Checkered marble campo paving | dressing | P0 | `4.5×4.5×0.08` → **2.4** | N/W/E squares | 1200 | `blender_procedural` |
| 13 | `alley-clothesline-drapes` | Верёвки с бельём над калли / Hanging linen alley clotheslines | animated | P0 | `3.8×0.35×1.35` → 40.5 | W/E alleys | 3200 | `blender_procedural` |
| 14 | `canal-timber-landing-dock` | Деревянный причал для гондол / Damp timber gondola landing | hero | P0 | `3.2×2.4×0.7` → **21.0** | S near / W | 4500 | `reuse_existing` |
| 15 | `venetian-stone-wellhead` | Каменный колодец вера да поццо / Carved Venetian wellhead/fountain | hero | P1 | `2.2×2.2×1.55` → 46.5 | N campo | 6500 | `reuse_existing` |
| 16 | `carved-palazzo-archway-door` | Резной портал палаццо / Carved Renaissance stone doorway | hero | P1 | `2.4×0.8×3.4` → 102 | N/W/E walls | 7500 | `free_direct` |
| 17 | `doges-palace-relief-column` | Резная колонна с барельефом / Venetian Gothic relief column | hero | P1 | `1.2×1.2×3.6` → 108 | N arcade | 8500 | `free_direct` |
| 18 | `rooftop-altana-terrace` | Кровельная терраса альтана / Wooden rooftop altana terrace | hero | P1 | `3.8×2.6×1.3` → 39 | N/W roofs | 4200 | `blender_procedural` |
| 19 | `wrought-iron-courtyard-gate` | Кованые ворота дворика корте / Wrought-iron courtyard gate | hero | P1 | `2.8×0.25×3.0` → 90 | W/E alleys | 6800 | `reuse_existing` |
| 20 | `canal-cafe-table-set` | Столик и стулья остерии / Waterside Venetian osteria set | dressing | P1 | `1.6×1.6×0.85` → 25.5 | W/E quay | 4500 | `free_direct` |
| 21 | `terracotta-olive-planter` | Терракотовый вазон с зеленью / Aged terracotta urn planter | dressing | P1 | `0.72×0.72×0.82` → **24.6** | All aprons | 3400 | `free_kitbash` |
| 22 | `window-flower-planter-box` | Балконный ящик с цветами / Timber balcony planter box | dressing | P1 | `1.1×0.35×0.45` → 13.5 | N/W/E sills | 2800 | `free_kitbash` |
| 23 | `palazzo-climbing-ivy` | Вьющийся плющ на стенах / Trailing Mediterranean ivy | dressing | P1 | `2.4×0.4×3.2` → 96 | N/W/E walls | 3500 | `reuse_existing` |
| 24 | `venetian-cargo-barrels` | Бочки вина и масла / Weathered oak Mediterranean wine casks | dressing | P1 | `0.7×0.7×0.75` → **22.5** | W/E/S quay | 3200 | `free_direct` |
| 25 | `merchant-cargo-crates` | Купеческие ящики с пряностями / Slatted Venetian crates | dressing | P1 | `0.85×0.85×0.7` → **21.0** | W/E/S quay | 2800 | `reuse_existing` |
| 26 | `leaning-canal-ladder` | Приставная лестница у палаццо / Leaning timber wall ladder | dressing | P1 | `0.55×0.25×3.1` → 93 | E/SE wall | 1800 | `free_direct` |
| 27 | `marble-campo-bench` | Скамья набережной / Weathered Venetian promenade bench | dressing | P1 | `1.8×0.6×0.8` → **24.0** | All quays | 2800 | `free_direct` |
| 28 | `copper-palazzo-gutter` | Медный водосток крыши / Patinated copper eaves downspout | dressing | P1 | `0.3×0.3×5.2` → 156 | N/W/E walls | 2200 | `free_direct` |
| 29 | `classical-palazzo-statue` | Мраморная нишевая статуя / Renaissance marble alcove statue | dressing | P2 | `0.75×0.75×1.85` → 55.5 | N facade niches | 5200 | `free_direct` |
| 30 | `venetian-carnival-mask-display` | Карнавальная маска в витрине / Gilded Venetian carnival mask | dressing | P2 | `0.35×0.25×0.45` → 13.5 | W shopfront | 2400 | `free_direct` |
| 31 | `venetian-wine-bottles-crate` | Бутыли вина в корзине / Blown-glass wine bottles & basket | dressing | P2 | `0.65×0.65×0.52` → **15.6** | W/S quay | 2600 | `free_direct` |
| 32 | `ceramic-amphora-urn` | Глазурованная амфора / Glazed terracotta oil amphora | dressing | P2 | `0.48×0.48×0.68` → **20.4** | All aprons | 2000 | `free_direct` |
| 33 | `venetian-sidesword-trophy` | Венецианская шпага скьявона / Venetian infantry sidesword | dressing | P2 | `0.22×0.22×1.05` → 31.5 | E arch | 2800 | `free_direct` |
| 34 | `canal-mooring-ring-lifebuoy` | Причальный круг и канаты / Cork lifebuoy & mooring line | dressing | P2 | `0.72×0.72×0.24` → **7.2** | S pier near | 2200 | `free_direct` |
| 35 | `gilded-artisan-wall-mirror` | Золочёное зеркало-вывеска / Ornate gilded Venetian mirror | dressing | P2 | `0.75×0.14×1.05` → 31.5 | N/W shopfront | 2800 | `free_direct` |
| 36 | `coastal-limestone-canal-footing` | Известняковые устои канала / Adriatic limestone footings | dressing | P2 | `1.8×1.2×0.65` → **19.5** | All waterlines | 2800 | `free_direct` |
| 37 | `lagoon-cypress-accent` | Садовый кипарис дворика / Mediterranean courtyard cypress | animated | P2 | `2.2×2.2×6.2` → 186 | Far NW/NE | 42000 | `free_direct` |
| 38 | `canal-waterline-moss-decal` | Декали водорослевой ватерлинии / Canal algae waterline decals | dressing | P2 | `2.6×1.6×0.02` → **0.6** | All canal walls | 120 | `blender_procedural` |

*\*`venetian-gondola` и `pali-da-casada-mooring-posts` заглублены в воду канала (`Z = -8..-60 UU`), поэтому над `Z = 0` в южной ближней полосе выступают строго `≤ 23 UU`.*

**Сводка маршрутов (38 / 38):** `reuse_existing`: **5** · `free_direct`: **21** · `free_kitbash`: **4** · `blender_procedural`: **8** · `custom_tripo`: **0**.

---

## §7. Проверенные бесплатные реалистичные 3D-ассеты (Free 3D Asset Sourcing)

### 7.1 Политика NoAI и отсеянные AI/NoAI-кандидаты

- **Отсеяны и запрещены:** Quixel Megascans Italian Plaster, `Megaplant_Library`, `StyleHex_Studio`, Glowbox3D NoAI, а также обнаруженные в живом поиске Sketchfab 2026-12-04 AI-генерации с тегом `createdwithai`: `abb482ec` / `ac862674` (*Venetian Gondola*, `mittierose`) и `cbcf083d` (*Winged Lion*, `adstxn`).
- **Пред-импортный гейт Sketchfab:** все 10 моделей Sketchfab проверены живым поиском v3 (`downloadable=true`, `license=by`, 0 тегов `noai`/`stylized`/`cartoon`/`createdwithai`) и `HTTP 200` через `sketchfab.com/oembed`. Перед скачиванием выполняется проверка `v3/models/<uid>` `description`; при отказе предусмотрен прямой CC0-фолбэк (Poly Haven / Innerscene / Blender).

### 7.2 Проверенная таблица бесплатных 3D-моделей (Innerscene CC0 + Poly Haven CC0 + Fab AI-allowed + Sketchfab CC-BY)

| Ключ (`sourcing.json`) | Название и автор | Площадка / Лицензия | Проверенный URL | Полигоны (исх.) | Целевые `props.json` | Доработка / `UM_FBX_v1` |
|---|---|---|---|---:|---|---|
| `is-classic-brick-facade` / `row-of-three-townhouses` | Detailed brick facade & Row of three townhouses — *Innerscene* | Innerscene · **CC0-1.0** | `https://www.innerscene.com/tools/library/3d-parts/detailed-facade-building-classic-brick-6-storeys-83165656` · `row-of-three-townhouses-c954dc27` | GLB | `venetian-palazzo-facade` | Обрезка до 2.5–3 этажей, перекраска в охристую/розовую штукатурку + скаты *коппи* |
| `ph-modular-urban-apartments-facade` / `modular_metal_gutter` | Urban Apartments Facade (*J. R. Cock*) & Metal Gutter (*M. Domnin*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/modular_urban_apartments_facade` · `modular_metal_gutter` | 2K glTF | `venetian-palazzo-facade`, `copper-palazzo-gutter` | Боковая застройка флангов + окисленные медные водостоки `Metal008` |
| `ph-ship-pinnace` | Ship Pinnace — *J. R. Cock, R. Cilliers, N. Zubbini, Y. Kervran* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/ship_pinnace` | 2K glTF | `venetian-gondola` | CC0-донор корпуса деревянной лодки в пару к скану гондолы (`Wood066`) |
| `ph-street-lamp-01` / `02` / `lantern_chandelier_01` | Street Lamp 01/02 (*Josh Dean*) & Lantern Chandelier (*K. Sannikov*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/street_lamp_01` · `street_lamp_02` · `lantern_chandelier_01` | 2K glTF | `venetian-street-lantern`, `venetian-wall-bracket-lamp` | Кованые набережные столбы и шестигранные фонари на истрийских базах |
| `ph-outdoor-table-chair-set-01` / `gallinera_table` / `chair` | Outdoor Set (*J. R. Cock*) & Gallinera Table/Chair (*U. Cabanilla*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/outdoor_table_chair_set_01` · `gallinera_table` · `gallinera_chair` | 2K glTF | `canal-cafe-table-set` | Прибрежные столики остерии |
| `ph-planter-pot-clay` / `planter_box_01` / `02` / `potted_plant_01` | Planter Pot Clay (*A. Kumar*), Boxes (*J. R. Cock*), Plant (*R. Cilliers*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/planter_pot_clay` · `planter_box_01` · `potted_plant_01` | 2K glTF | `terracotta-olive-planter`, `window-flower-planter-box` | Терракотовые вазоны и балконные цветочницы |
| `ph-wine-barrel-01` / `wooden_crate_01` / `wine_bottles_01` / `wicker_basket_01` | Wine Barrel, Crate, Bottles & Wicker Basket — *Poly Haven* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/wine_barrel_01` · `wooden_crate_01` · `wine_bottles_01` · `wicker_basket_01` | 2K glTF | `venetian-cargo-barrels`, `merchant-cargo-crates`, `venetian-wine-bottles-crate` | Готовый фотореал-груз пристаней и остерии |
| `ph-wooden-ladder` / `painted_wooden_bench` / `lifebuoy` / `ornate_mirror_01` | Ladder, Bench, Lifebuoy & Ornate Mirror — *Poly Haven* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/wooden_ladder` · `painted_wooden_bench` · `lifebuoy` · `ornate_mirror_01` | 2K glTF | `leaning-canal-ladder`, `marble-campo-bench`, `canal-mooring-ring-lifebuoy`, `gilded-artisan-wall-mirror` | Лестница ЮВ-квартала, низкая скамья ≤24 UU, круг, зеркало |
| `ph-gothic-statue` / `marble_bust_01` / `ceramic_vase_01` / `02` | Gothic Statue, Marble Bust & Ceramic Vases — *Poly Haven* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/gothic_statue` · `marble_bust_01` · `ceramic_vase_01` | 2K glTF | `classical-palazzo-statue`, `ceramic-amphora-urn` | Нишевые статуи и амфоры палаццо |
| `fab-hebe-fountain` / `marble-vase-001` / `wall-lantern` / `realistic-limestone-rocks` | Hebe Fountain, Marble Vase 001, Wall Lantern, Limestone Strata | Fab Free · **Personal / CC BY 4.0** (`aiAllowed`) | `fab.com/listings/cd1dc9b7...` · `9512a274...` · `a9f8b364...` · `d2c74eb7...` | UE5 / FBX | `venetian-stone-wellhead`, `terracotta-olive-planter`, `venetian-wall-bracket-lamp`, `coastal-limestone-canal-footing` | Проверено `aiForbidden=false` в `fab-free-assets-shortlist-2026-10-01.json` |
| `sf-bridge-venetian` / `trepponti-comacchio` / `multi-story-arch-bridge` | Bridge Venetian (*Kevin.Piemontois*), Trepponti (*luca95yeah*), Multi-Story Bridge (*Sereib*) | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/0b869295f06d425488751db900de8141` · `d6223fa536f649249f2a3b1ae4458ffa` · `42befed15e8343488b3f3f127a6c9a5d` | 197k / 51k / 346k | `venetian-arched-canal-bridge` | Венецианские арочные мосты и переход в духе Моста Вздохов; децимация ≤12k |
| `sf-silver-venetian-gondola` | Silver Venetian Gondola (RealityScan) — *RR322RR* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/8d4e1d56ec4d4b8f952194cf81c88bd1` | 48 048 | `venetian-gondola` | Точная фотограмметрия силуэта гондолы; децимация ≤6.5k, перекраска в чёрный лак `Wood066` + бордовый бархат |
| `sf-winged-lion-statue` | Winged Lion statue — *jordanfletcher* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/c1021705b8994e92b7543cd12d5a8c9b` | 80 486 | `winged-lion-column-statue` | Скульптура Крылатого льва Св. Марка (ZBrush+Substance); децимация ≤9.5k на постаменте |
| `sf-venice-bridge-of-sighs-relief` | Drunkenness of Noah (Bridge of Sighs - Venice) — *Jeremy.Christopher* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/a9cc00fa94414a4aa26b4b049dfc3b0b` | 216 348 | `doges-palace-relief-column` | Подлинная фотограмметрия барельефа реальной Венеции; ретопо/бейк ≤8.5k |
| `sf-mas-balustrade` / `diamond-house-door` | MAS Balustrade (*3dprintnortheast*) & Diamond House Door (*FAC SIMILE*) | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/661ccf999c4a48a18418518ad5e71e30` · `c423a98e228c43f2b5d77f6c035f2555` | 39k / 1.6M | `venetian-balcony-balustrade`, `carved-palazzo-archway-door` | Ретопо/бейк ≤4.2k / ≤7.5k с материалом истрийского камня `Marble012` |
| `sf-venetian-mask-colored` / `sidesword` | Venetian Mask 2 (*TetraVision*) & Sidesword (*leeeck*) | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/1baaaeffa7a74e6ca153bf8c82590fc2` · `ea8c6ee739914d7ba46f022c66c69685` | 182k / 100k | `venetian-carnival-mask-display`, `venetian-sidesword-trophy` | Оптический скан маски и ренессансная шпага; децимация ≤2.4k / ≤2.8k |

> **EN Search Terms для добора:** `Renaissance Venetian palazzo stucco facade PBR`, `Mediterranean terracotta coppi barrel roof tiles CC0`, `camino veneziano flared terracotta chimney pot`, `Istrian limestone fondamenta canal quay algae`, `Venetian arched stone canal bridge ponte`, `black lacquered Venetian gondola ferro`, `Winged Lion of Saint Mark sculpture scan`, `pali da casada Venetian striped canal mooring poles`, `Venetian checkered marble campo paving`.

### 7.3 Шортлист Custom / Tripo3D

**`0` позиций (0 кредитов Tripo):** все 38 пропсов на 100% обеспечены бесплатными CC0-моделями (Poly Haven, Innerscene, Mint.gg), проверенными AI-разрешёнными Fab и CC-BY фотограмметрией реальной Венеции + 8 процедурными модулями Blender.

---

## §8. Интеграция в UE5 и чеклист приёмки QA (UE5 Integration & QA Checklist)

### 8.1 Черновик профиля `S08ArtBoardProfiles.json` (`venice-original` / `venice-dusk`)

```json
{
  "lightProfiles": {
    "venice-dusk": {
      "units": { "point": "candelas", "directional": "lux" },
      "directional": {
        "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
        "intensity": 3.45, "colorLinear": [0.66, 0.75, 0.96], "castShadows": true,
        "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.08 }
      },
      "sky": {
        "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
        "lowerHemisphereIsBlack": false, "intensity": 2.85, "colorLinear": [0.62, 0.74, 0.98]
      },
      "fog": {
        "colorLinear": [0.16, 0.24, 0.36], "density": 0.22, "heightFalloff": 0.24,
        "heightZ": -300, "startDistanceUU": 2880, "endDistanceUU": 6400, "maxOpacity": 0.72
      },
      "mapGrade": {
        "nightEV": -0.28, "nightSaturation": 0.82, "lift": 1.62,
        "nightTintLinear": [0.97, 1.0, 1.04], "maskSaturation": 1.42,
        "liftSaturation": 1.28, "maskInverseTintLinear": [0.97, 1.01, 1.00]
      },
      "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
      "heroLight": {
        "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
        "key": { "lux": 6.5, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.42, "contactShadowLength": 0.1 },
        "rim": { "lux": 3.2, "colorSrgb": "#C8D8FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.85 },
        "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
      },
      "points": [
        { "name": "lagoon-twilight-pool", "role": "cool", "at": [0.0, 0.0, 750], "intensity": 245, "radiusUU": 1250, "colorLinear": [0.80, 0.88, 1.0] }
      ]
    }
  },
  "boards": [
    {
      "id": "venice-original",
      "surface": "map-image",
      "srcSize": [1337, 866],
      "uuPerPx": 0.6666666667,
      "k1DistanceMul": 1.25,
      "lightProfile": "venice-dusk",
      "mapFrame": { "kit": "frame-002", "frameUU": 24 },
      "expect": { "spaces": 33, "zones": 8, "starts": 4 },
      "readability": { "reach": { "colorSrgb": "#FFC857", "strokeSrgb": "#14110C", "strokeUU": 1.6 }, "contactShadow": { "diameterUU": 52, "strength": 0.25 } },
      "zoneIconSrgb": {
        "orange": "#CD6A40", "green": "#82A76E", "red": "#BF444B", "yellow": "#E1AF62",
        "blue": "#6AAEAD", "blue-dark": "#285E8A", "violet": "#8D7A96", "gray": "#6B6464"
      },
      "conceptPaste": {
        "default": "on", "mode": "paste", "offVariant": "lit3d",
        "lights": [
          { "id": "canal-lamp-nw", "loc": [-515, -265, 92], "colorSrgb": "#FFA048", "intensityCd": 56, "radius": 390, "flicker": { "amp": 0.08, "hz": 3.9 } },
          { "id": "campo-lamp-north", "loc": [15, -345, 98], "colorSrgb": "#FFB060", "intensityCd": 66, "radius": 430, "flicker": { "amp": 0.07, "hz": 3.5 } },
          { "id": "palazzo-lamp-ne", "loc": [518, -250, 94], "colorSrgb": "#FF9F48", "intensityCd": 58, "radius": 410, "flicker": { "amp": 0.09, "hz": 4.4 } },
          { "id": "osteria-lamp-west", "loc": [-525, 115, 86], "colorSrgb": "#FFA44C", "intensityCd": 54, "radius": 400, "flicker": { "amp": 0.10, "hz": 4.9 } },
          { "id": "quay-lamp-east", "loc": [525, 135, 86], "colorSrgb": "#FFA24A", "intensityCd": 50, "radius": 390, "flicker": { "amp": 0.08, "hz": 4.1 } }
        ]
      }
    }
  ]
}
```

### 8.2 Чеклист приёмки QA (`Win64 Development -Bench`, DX12 SM6, Lumen, TSR 100%)

- **Раскладка и габариты (`layout_check.py`):**
  - [ ] `skippedInsideMap = 0`, `intrusions = 0`, `outsideTray = 0` (`|X| ≤ 471.67, |Y| ≤ 314.67`).
  - [ ] Ближняя южная полоса (`Y > 312.67, |X| < 469.67`): строго **`maxZ ≤ 25 UU`** (`fondamenta-quay-wall-south ≤ 21.6 UU`, верхушки `pali-da-casada-mooring-posts ≤ 23 UU`, гондолы в воде ниже `Z = 0`).
  - [ ] Клиренс OBB до всех 33 кругов клеток `≥ 4 px` на K1 и зумах `300..2880.2 UU`; тени ключа `[-55,30,0]` не задевают клетки; бюджет `≤ 450k` tris; все меши `UM_FBX_v1`.
- **Свет, зоны и перекрёстки (`T1–T5`, `D1–D6`, `H2`, `G5`, `G7`, `G8`):**
  - [ ] `combinedPoints = 6 ≤ 6`, `EV100 = 2.05`, `Jaccard < 0.5`; логотип в ЮЗ углу зачищен; перекрёстки-путепроводы чётко читаются на 4K-плите.
  - [ ] **`T1 / G5`:** все смежные пары 8 зон **`ΔE76 ≥ 23.2`** (особый контроль `orange↔red = 24.41` и глобального разделения `violet↔gray`).
  - [ ] **`T2 / G5`:** контраст колец выбора и `choice #4CD2DC` над бирюзовой водой `blue #6AAEAD` — `ΔL* ≥ 30` (`strokeUU = 1.6`).
  - [ ] **`T3 / D4`:** `D4edge ≥ 1.15`, `D1 ≥ 1.0`, `D2 ≥ 0.97`, `D3clip ≤ 0.5%`, `H2 ≤ 0.5`, `litPedestal: false`.
  - [ ] **`T4 / T5` (`paste`):** `≥ 0.8 texel/px`, параллакс `≤ 6 px` K1→K2×1.6; `G8` GPU K1 `≤ 2.60 ms`, FX delta `≤ 0.15 ms`, 60 FPS (`p95 ≤ 16.7 ms`).
  - [ ] **Лицензии и аудио:** 0 `NoAI` и 0 `createdwithai` ассетов, записана атрибуция CC BY 4.0, `AU1–AU10` PASS, `Ambience` mute в `-Bench` и `reducedMotion`.
