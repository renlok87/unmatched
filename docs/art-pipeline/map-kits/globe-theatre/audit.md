# Аудит карты и производственный план: Театр «Глобус» (Globe Theatre)

- **Слаг / Map ID:** `globe-theatre` *(scrapedId: 18; `globe-theatre.topology.json` — планируется)*
- **Набор / Герои:** *Slings and Arrows* — **Hamlet**, **Shakespeare**, **The Wayward Sisters**, **Titania** (2–4 игрока, стандартная доска `md`, `420×275 мм`)
- **Дата аудита:** 2026-12-04
- **Эталон качества:** Мармореаль (`ENV-U16`, `bench-K1-1920x1080.jpg`) + база UE5 `Soho Review-28`
- **Референс эскиза (вне git, ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/Rzqy2iT4Lt5EunE-iE1wy.webp` *(просмотрен локально `globe-theatre.webp`, `1337×866 px`)*
- **Связанные файлы:** [map.json](map.json) · [props.json](props.json) · [sourcing.json](sourcing.json)

---

## §1. Аудит локации, эскиза и механик (Location & Sketch Audit)

### 1.1 Историческая идентичность и детальное чтение официального эскиза (`globe-theatre.webp`)

Официальная иллюстрация (`1337×866 px`) представляет **верхний архитектурный разрез знаменитого елизаветинского театра «Глобус» 1599 года на южном берегу Темзы (Бэнксайд, Саутуарк, Лондон)** — многоугольного фахверкового амфитеатра под открытым небом, окружённого зелёным английским лугом и дубами:

1. **Приподнятая дубовая сцена-авансцена (Thrust Stage) и закулисье (Tiring-House, Юг-Центр):**
   - Выступающий в партер деревянный дощатый настил сцены поддерживает пара **массивных квадратных резных дубовых колонн** (опоры навеса «Небес» / *Heavens*), по центру настила чётко прорисован **квадратный сценический люк «Ада» (*Hell trapdoor*) с железным кольцом**.
   - На **северо-западном углу сцены пылает живой деревянный факел** в стойке, а с переднего края вниз в партер спускаются **две короткие деревянные лестницы**.
   - Непосредственно за сценой на юге расположена **реквизитная-закулисье (`brown-light #765640`, 2 клетки)**: на иллюстрации видны **античный каменный бюст**, шляпы с перьями, театральные маски, дорожные сундуки, свёрнутые свитки пьес и сценический инвентарь.
2. **Центральный открытый партер («Яма» / *The Pit*, две половины):**
   - **Западная половина партера (`green-light #B5B466`, 4 клетки)** застроена **расписными деревянными театральными ширмами-декорациями средневекового замка** (зубчатые башни, арки руин) и лежит **позолоченная бутафорская алебарда / трезубец**.
   - **Восточная половина партера (`green #68754C`, 3 клетки, старт `3`)** оформлена для **«Сна в летнюю ночь» / Титании**: расписные театральные выгородки сказочных кустов и деревьев, рассыпанные веточки с листьями и нарисованная птица.
3. **Семь многоугольных зрительских лож-галерей по кольцу (с точёными дубовыми балюстрадами, лестницами и стульями):**
   - **Юго-Западная ложа (`brown #4F3830`, 3 клетки):** плотно заставлена опрокинутыми и расставленными деревянными табуретами и стульями.
   - **Западная галерея (`orange #BB7447`, 3 клетки, старт `4`):** вытянутая дубовая ложа со ступенями к партеру.
   - **Северо-Западная лестничная башня (`red #A2553E`, 3 клетки):** угловой проход с крутой деревянной лестницей.
   - **Северная «Ложа лордов» (`violet #696694`, 4 клетки, старт `2`):** центральная верхняя галерея прямо напротив сцены с **парными симметричными лестницами**, спускающимися в партер.
   - **Северо-Восточная лестничная башня (`blue #507095`, 3 клетки):** угловая галерея со свинцовым переплётом наружного окна и спуском вниз.
   - **Восточная галерея (`green-dark #2C494D`, 3 клетки):** затенённая ярусная секция со стульями.
   - **Юго-Восточная ложа (`purple #694563`, 4 клетки, старт `1`):** угловая ложа, густо заставленная тюдоровскими деревянными стульями и табуретами.
4. **Наружный луг Бэнксайда и зачистка логотипа (КРИТИЧЕСКАЯ деталь!):**
   - Снаружи многоугольных фахверковых стен по **всем четырём углам плиты** изображены **сочная зелёная луговая трава и округлые кроны английских дубов/буков** — ключевой природный ориентир, который мы подхватываем 3D-дубами и кустарниками на подносе!
   - **ВНИМАНИЕ — расположение логотипа:** в отличие от Адзути и Венеции, на `globe-theatre.webp` плашка **`UNMATCHED | GLOBE THEATRE`** размещена в **ЛЕВОМ ВЕРХНЕМ (СЗ) углу** поверх зелёного луга и крон деревьев! При подготовке `T_GlobeTheatre_Map_BC_4K` логотип закрашивается именно в **СЗ углу** (продолжением луговой травы и дубовых крон без видимых границ клона).

### 1.2 Топология и официальные правила (*Slings and Arrows*)

| Параметр | Значение |
|---|---|
| Формат плиты | Стандартная 2–4p `md` (`420×275 мм`), исходник `1337×866 px` → **`891.333 × 577.333 UU`** при `2/3 UU/px` |
| Клетки / зоны / старты | **32 клетки**, **10 зон** (`brown`, `brown-light`, `red`, `orange`, `green-light`, `green`, `green-dark`, `blue`, `violet`, `purple`), **4 старта** (`1` — ЮВ `purple`, `2` — С `violet`, `3` — В партер `green`, `4` — З `orange`) |
| Спецмеханики доски | **Отсутствуют** (проверено по официальному буклету *Slings and Arrows*): в наборе уникальные механики принадлежат героям (ящик Котла Вещих сестёр, строка ямбического пентаметра Шекспира, Гламуры Титании, «Быть или не быть» Гамлета), а сама доска **Globe Theatre** использует классические правила Unmatched, но обладает **рекордной плотностью 10 компактных зон** (включая микрозоны по 2–3 клетки — критическая задача по `ΔE76 ≥ 23.2`!). |
| Статус топологии | Фикстура `backend/prisma/fixtures/boards/globe-theatre.topology.json` отсутствует (планируется на следующем этапе). |

---

## §2. Пространственная анатомия и диорама (Spatial & Diorama Anatomy)

### 2.1 Слои и точные габариты

| Слой | Координаты / размер в UE5 | Правила и реализация |
|---|---|---|
| **Игровая 4K-плита (`map-image`)** | **`891.333 × 577.333 UU`** (`1337×866 px` × `2/3 UU/px`), `|X| ≤ 445.667`, `|Y| ≤ 288.667`, `Z = -0.5 UU` | `T_GlobeTheatre_Map_BC_4K` (`4096×4096` sRGB, логотип в **СЗ углу** зачищен!) + `GameMask_4K` (+6 px ореол) + `GameSDF_4K` + `SpaceID_4K`. Все 10 цветовых зон, геометрические паттерны лож, сцена и люк сохраняются 1:1. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур **`|X| ≤ 469.667`, `|Y| ≤ 312.667`** | 20 модулей тёмного состаренного дерева (`M_MapFrameWood`) + стальные скобы (`MI_MapFrame002_Iron`, `+2 UU`). Гармонирует с тёмным английским дубом «Глобуса». |
| **Поднос `T2` и полки** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU` (`Y ∈ [-515, +425]`), `top Z = -3 UU` | **Север (`-Y`) = `202.33 UU`** · **Юг (`+Y`) = `112.33 UU`** · **Запад/Восток (`±X`) = `310.33 UU`**. |

### 2.2 Композиция четырёх сторон периметра (уровень плотности Мармореали)

1. **Северный фланг (`Y = -315..-515`, глубина `202.33 UU`, силуэт до `225–245 UU`):**
   - *Фахверковая дуга театра «Глобус»:* полукольцо наружных стен `tudor-gallery-wall-bay` (подлинная лондонская фотограмметрия 1595 года *St Bartholomew's Gatehouse* + *Hamlet Facade Left*) на кирпичном цоколе `brick-plinth-foundation-curb`, увенчанное толстой пшенично-тростниковой кровлей `thatched-playhouse-roof-eaves` и шпилем с **развевающимся ало-золотым флагом спектакля `globe-playhouse-flag-pole`** (исторический знак «сегодня идёт представление»).
   - *Северная «Ложа лордов» и портик:* резная дубовая панель XVI века `tudor-carved-oak-mantel-screen` (скан Glasgow Museums!), расписанные под мрамор колонны «Небес» `heavens-painted-stage-pillar`, кованая свечная люстра `wrought-iron-candle-chandelier` (якорь `lords-gallery-candle`), сливово-багряные бархатные аррасы `velvet-stage-curtain-drape`, точёные дубовые балюстрады `tudor-turned-gallery-balustrade`, ворота `playhouse-oak-entry-door` и **классический/шекспировский бюст `shakespeare-classical-bust`**.
   - По углам СЗ и СВ: раскидистые **английские дубы Бэнксайда `bankside-english-oak-tree`** (продолжают луговую зелень четырёх углов `globe-theatre.webp`), вьющийся плющ `tudor-climbing-ivy-walls` и пылающие кованые жаровни-крессеты `elizabethan-iron-cresset-brazier` (`gate-brazier-nw`, `gate-brazier-ne`) с настенными факелами `tudor-wall-torch-sconce` и пожарными бадьями `stage-fire-watch-bucket`.
2. **Западный фланг (`X = -475..-780`, ширина `310.33 UU` — двор труппы и реквизит «Гамлета»):**
   - *Западный подъезд труппы:* деревянная двухколёсная **повозка актёров `players-prop-wagon-cart`** с ящиками `theatrical-prop-crates` и кованым сундуком костюмов `tiring-house-costume-trunk`, освещённая фонарём-жаровней (`wagon-lantern-west`), афишная тумба `playbill-announcement-board` («*HAMLET* / *A MIDSUMMER NIGHT'S DREAM*»), стойка бутафорских рапир-эстоков и золочёной алебарды **`stage-prop-weapon-rack`** (прямое эхо алебарды в западном партере!), подпорная **расписная декорация крепостной башни `painted-scenery-castle-flat`**, каменная статуя-реквизит `gothic-stone-stage-statue`, дубовые ворота и купы луговых кустов `bankside-meadow-shrubs-hedges` с английским дубом в СЗ углу.
3. **Восточный фланг (`X = +475..+780`, ширина `310.33 UU` — стол суфлёра, Вещие сёстры и роща Титании):**
   - *Восточное закулисье и таверна:* дубовый **стол Шекспира/суфлёра `backstage-script-desk`** со стопкой кожаных фолиантов `leather-quarto-folio-stack`, подсвечниками `elizabethan-tallow-candlestands` и латунными кубками «чаши Гамлета» `tavern-goblets-and-pitcher`; расписная ширма сказочного леса `painted-scenery-castle-flat` (вариант *Midsummer*); бочки эля таверны Бэнксайда `bankside-tavern-ale-barrels`; в тенистом углу закулисья — **театральный чугунный котёл на каменном кольце `wayward-sisters-cauldron-hearth`** (пасхалка для Вещих сестёр!), освещённый `backstage-brazier-east`, и дубово-луговая роща Титании на СВ/В кромке.
4. **Южная ближняя полоса (`Y = +315..+425`, глубина `112.33 UU`, строгий потолок `≤ 25 UU` при `|X| < 469.67`):**
   - Выветренная брусчатка лондонского Бэнксайда с низкой дубовой оградой **`bankside-cobble-lane-south` (`maxZ ≤ 21 UU`)**, длинная дубовая зрительская скамья **`theatre-gallery-oak-bench` (`23.4 UU ≤ 25 UU`)**, низкие табуреты из комплекта `elizabethan-gallery-chairs-stools` *(в центральной южной полосе используются только низкие табуреты `≤ 22 UU`; высокие стулья со спинкой `25.5 UU` — строго на З/В/С полках и внешних углах `|X| ≥ 469.67`!)*, кованый сундук (`21.6 UU`), бочки эля (`22.5 UU`), реечные ящики (`21 UU`), плетёные корзины продавцов лесных орехов **`wicker-prop-baskets` (`19.5 UU`)**, пожарные вёдра (`13.5 UU`), бухты канатов сценических машин **`stage-rigging-rope-coils` (`10.5 UU`)**, замшелые камни (`18.6 UU`), низкий папоротник/трава (`≤ 18 UU`, кусты `25.5 UU` вынесены на `|X| ≥ 469.67`) и плоские DBuffer-декали грязи, соломы и листьев `bankside-mud-straw-decal` (`0.6 UU`).

### 2.3 Выбор режима задника (`paste` vs `lit3d`) и инварианты `layout_check.py`

- **Рекомендуемый режим:** **`paste` по умолчанию** (`T_GlobeTheatre_ConceptPlateB` `8064×4536` + `AnimMask RGBA` с мерцанием жаровен/факелов и колыханием флага/занавесов/дубов + 38 внешних 3D-пропсов; откат `-NoConceptPaste → lit3d`).
- **Критерий перехода на `lit3d`:** если многоугольные фахверковые ярусы северной стены и башенка «Хат» покажут параллакс `T5 > 6 px` на K1→K2×1.6, верхняя дуга театра переводится в `lit3d` на модулях `tudor-gallery-wall-bay` + `thatched-playhouse-roof-eaves`.
- **Инварианты `layout_check.py`:** `0` пивотов и Niagara внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; ближняя южная полоса (`Y > 312.67, |X| < 469.67`) строго `maxZ ≤ 25 UU`; зазор до всех 32 кругов `≥ 4 px`; тени ключа `[-55,30,0]` не наползают на северные и западные ложи (`red`, `violet`, `orange`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг (Surfaces & Materials)

### 3.1 Палитра и тактильные переходы

Театр «Глобус» объединяет **тёплую елизаветинскую фактуру старого дуба, белёного самана, золотистой соломы и бархата с прохладной зеленью вечернего луга Темзы**:
- Тёсаный старый английский дуб фахверка, сцены и балюстрад: `#3A291F` → `#5E4332` (`roughness 0.56–0.78`, вытертый воск на перилах до `0.44`)
- Белёная известковая штукатурка *wattle-and-daub*: `#C4B9A6` → `#9E9382` (жёсткий потолок альбедо `≤ 205 sRGB`, `roughness 0.80–0.92`, дождевые потёки под стрехами)
- Толстая тростниково-пшеничная соломенная кровля: `#7F6641` → `#A1875A` с сырым северным мхом `#3E4D32` (`roughness 0.82–0.94`)
- Ручной тюдоровский красный кирпич цоколя и влажная брусчатка Саутуарка: `#6E382B`, `#56544E` (`roughness 0.58–0.84`)
- Театральные ткани (сливовый и алый бархат, золотая парча, пергамент афиш): `#694563`, `#8C2D2B`, `#C9A452`, `#CFC2A2`
- Кованое чёрное железо жаровен/люстр и тусклая латунь кубков: `#1B1C1E`, `#B69148`
- Огонь факелов, жаровен и восковых свечей: `#FF9C42` → `#FFB258`

### 3.2 Повторно используемые CC0-материалы проекта (`material-library/sources.json`)

| ID (`sources.json`) | Класс | Применение в Театре «Глобус» | Калибровка шероховатости |
|---|---|---|---|
| `Wood051` / `Planks023A` | `wood` / `deck_planks` | Тёмные дубовые балки, повозка, ящики, бочки, вёдра, каркасы декораций | `0.54–0.84` |
| `Bark012` / `LeafSet024` | `bark` / `foliage` | Кора и кроны английских дубов Бэнксайда, кусты, плющ, обугленные поленья | `0.52–0.88` |
| `Grass005` / `Moss002` / `Ground076` | `grass` / `moss` / `earth` | Луг по 4 углам (эхо `globe-theatre.webp`), мох на соломе и кирпиче, грязная обочина | `0.62–0.92` |
| `PavingStones138` / `Rock058` / `Marble012` | `stone` / `rock` / `marble` | Брусчатка Бэнксайда, межевые камни, каменный бюст, статуя, подмраморные колонны | `0.46–0.82` |
| `Metal038` / `Metal009` | `steel_blued` / `forged` | Кованые жаровни-крессеты, люстра, факельные кронштейны, обручи бочек, чугунный котёл | `0.36–0.56` |
| `Metal012` / `Metal042A` / `Metal048A` / `Metal008` | `steel`/`gold`/`brass`/`bronze` | Рапиры-эстоки, золочёная алебарда, латунные кубки и подсвечники, бронзовый бюст Шекспира | `0.12–0.38` |
| `Leather030` / `Fabric030` / `Fabric061` | `leather` / `cloth` / `linen` | Переплёты фолиантов пьес, театральный флаг, подушки стульев, холсты реквизита | `0.52–0.88` |

### 3.3 Новые проверенные CC0 PBR-текстуры (Poly Haven и AmbientCG — 0 дублей с `sources.json`)

| ID | Библиотека | Проверенный URL | Назначение |
|---|---|---|---|
| `thatch_roof_angled` / `reed_roof_03` | Poly Haven (CC0) | `https://polyhaven.com/a/thatch_roof_angled` · `reed_roof_03` | Пшенично-тростниковая соломенная кровля ярусов и башенки «Хат» |
| `medieval_wood` / `oak_wood_planks` | Poly Haven (CC0) | `https://polyhaven.com/a/medieval_wood` · `oak_wood_planks` | Тёсаный фахверк XVI в., настил сцены, точёные балюстрады и скамьи |
| `medieval_wall_01` / `medieval_red_brick` / `plaster_brick_01` | Poly Haven (CC0) | `https://polyhaven.com/a/medieval_wall_01` · `medieval_red_brick` · `plaster_brick_01` | Расписная ширма замка, тюдоровский красный кирпич цоколя и обнажённая кладка |
| `white_plaster_rough_01` / `damaged_plaster` | Poly Haven (CC0) | `https://polyhaven.com/a/white_plaster_rough_01` · `damaged_plaster` | Матовая известковая обмазка *wattle-and-daub* с трещинами (`≤ 205 sRGB`) |
| `cobblestone_floor_02` / `grassy_cobblestone` | Poly Haven (CC0) | `https://polyhaven.com/a/cobblestone_floor_02` · `grassy_cobblestone` | Неровная влажная брусчатка Бэнксайда, естественно переходящая в луговую траву |
| `velour_velvet` / `quatrefoil_jacquard_fabric` | Poly Haven (CC0) | `https://polyhaven.com/a/velour_velvet` · `quatrefoil_jacquard_fabric` | Сливово-алый бархат занавесов-аррасов и золотая парча ложи знати |
| `rough_linen` / `hessian_230` | Poly Haven (CC0) | `https://polyhaven.com/a/rough_linen` · `hessian_230` | Загрунтованные холсты ширм-декораций и мешковина повозки труппы |
| `ThatchedRoof001A` / `ThatchedRoof002A` | AmbientCG (CC0) | `https://ambientcg.com/view?id=ThatchedRoof001A` · `ThatchedRoof002A` | Глубокий рельеф коньков соломенной крыши и декалей рассыпанной соломы |
| `Paper003` / `Rope001` / `Wicker008A` / `Leaking013A` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Paper003` · `Rope001` · `Wicker008A` · `Leaking013A` | Пергамент афиш/свитков, пеньковые канаты «Небес», ивовые корзины, потёки дождя на стенах |

### 3.4 Микро-сторителлинг (Micro-Storytelling)

- **Вход зрителей партера (Юг/Запад):** плетёные корзины с лесными орехами и яблоками (историческая закуска «граундлингов» Глобуса!), бочки эля, пергаментные афиши с репертуаром, кованые жаровни и рядом — обязательные **дубовые пожарные бадьи с водой** (реальная примета соломенного театра, сгоревшего позже в 1613-м!).
- **Ансамбль четырёх героев *Slings and Arrows*:** стойка с рапирами-эстоками и латунной чашей у повозки (**Hamlet**), стол суфлёра со стопками фолиантов и бронзовый/каменный бюст (**Shakespeare**), чугунный бутафорский котёл над каменным кольцом в тени восточного двора (**The Wayward Sisters**), восточная ширма сказочного леса и редкие сумеречные огоньки среди английских дубов (**Titania**).

---

## §4. Свет, цветовая читаемость и бюджет (Marmoreal Local-Practical Lighting)

### 4.1 Профиль освещения `globe-evening-performance`

Строго по контракту Мармореали (`ENV-U16`): фиксированная экспозиция **`EV100 = 2.05`** (`Min = Max = 4.14106`, `bias = 0.0`), **`1` Directional Key** + **`6` точечных источников без теней** (`1` широкий холодный + `5` локальных практических вне рамки), `litPedestal: false`:

- **Directional Key (`key`):** `posUU = [-350, -150, 600]`, `rotation = [-55, 30, 0]`, **`3.45 lux`**, прохладные лондонские сумерки над Темзой `colorLinear = [0.65, 0.74, 0.96]`, `castShadows = true`, `distanceUU = 3600`, `cascades = 2`, `contactShadowLength = 0.08`.
- **SkyLight:** `TC_S08_AmbientDome`, `intensity = 2.8`, `colorLinear = [0.60, 0.70, 0.96]`, `lowerHemisphereIsBlack = false`.
- **Fog (ExponentialHeightFog):** мягкая речная дымка Темзы `colorLinear = [0.16, 0.21, 0.30]`, `density = 0.24`, `heightFalloff = 0.25`, `heightZ = -300`, `startDistanceUU = 2880` (`startDist ≥ k1Dist`), `endDistanceUU = 6400`, `maxOpacity = 0.75`.

### 4.2 Распределение 6 точечных источников (`CastShadows = false`, строго вне `|X| ≤ 471.67, |Y| ≤ 314.67`)

| # | ID | Роль / Якорный проп | Позиция `[X, Y, Z]` (UU) | Цвет | Сила (cd) | Радиус (UU) | Мерцание |
|---|---|---|---|---|---:|---:|---|
| 1 | `bankside-dusk-pool` | `cool` (профиль, над ареной) | `[0.0, 0.0, 750]` | `lin [0.78, 0.86, 1.0]` | `250` | `1250` | — |
| 2 | `gate-brazier-nw` | СЗ кованая жаровня-крессет | `[-515, -260, 88]` | `#FF9C42` | `52` | `380` | `amp 0.10, 4.3 Hz` |
| 3 | `lords-gallery-candle` | Северная кованая свечная люстра | `[0, -345, 102]` | `#FFB258` | `64` | `420` | `amp 0.06, 2.37 Hz` |
| 4 | `gate-brazier-ne` | СВ кованая жаровня-крессет | `[515, -255, 88]` | `#FF9E44` | `50` | `380` | `amp 0.10, 4.6 Hz` |
| 5 | `wagon-lantern-west` | Западный фонарь повозки труппы | `[-525, 105, 82]` | `#FFA84E` | `54` | `390` | `amp 0.08, 3.8 Hz` |
| 6 | `backstage-brazier-east` | Восточная жаровня у стола и котла | `[525, 125, 84]` | `#FFA046` | `52` | `390` | `amp 0.11, 4.8 Hz` |

> **Защита 10-зонной читаемости:** радиусы СЗ и СВ жаровен жёстко ограничены (`r = 380 UU`, `50–52 cd`), чтобы тёплый оранжевый перелив НЕ смешивал смежные приглушённые зоны `red ↔ orange` на западе и не гасил синеву `blue ↔ violet` на северо-востоке!

### 4.3 Освещение миниатюр (`heroLight`, Channel 1)

- `enabled: true`, `cameraAzimuthDeg: 90`, `aimHeight: 0.55`, **`litPedestal: false`**.
- `key`: `6.5 lux`, `#FFF0E0`, `inner/outer 22°/32°`, `azimuth 60°`, `elevation 42°`, `specularScale 0.42`, `contactShadowLength 0.1`.
- `rim`: `3.2 lux`, `#C8D8FF`, `inner/outer 16°/30°`, `azimuth 165°`, `elevation 22°`, `specularScale 0.85`.
- `states`: `activeMul 1.15`, `breathHz 0.4`, `breathAmp 0.04`, `defeatedMul 0.0`.

### 4.4 Аудит цветоразличимости 10 зон (`ΔE76 ≥ 23.2` — САМАЯ ПЛОТНАЯ КАРТА БАТЧА!)

Замерены реальные sRGB-заливки всех **10 зон** `globe-theatre.webp` и рассчитаны точные CIELAB `ΔE76` для всех 45 пар. Из-за исторической тюдоровской приглушённой палитры **5 пар на сыром эскизе лежат ниже порога `23.2`**, и ещё 3 пары находятся вблизи границы:

| Пара зон | sRGB и светлота `L*` | Сырой `ΔE76` | Смежность / риск | Обязательная митигация в UE5 (`mapGrade` + 4K-плита + UI) |
|---|---|---:|---|---|
| **`violet ↔ blue`** | `#696694` (`L* 45.1`) ↔ `#507095` (`L* 46.3`) | **`13.21`** | **ВЫСОКИЙ (через 1 клетку на С–СВ, почти равная `L*`!)** | `maskSaturation = 1.52`, `liftSaturation = 1.32`, `maskInverseTintLinear = [0.98, 1.00, 1.05]` сдвигает `violet` в сторону пурпура, а `blue` в чистый кобальт; на 4K-плите сохраняется контрастный свинцовый оконный рисунок СВ-ложи; `zoneIconSrgb` на hover; `gate-brazier-ne ≤ 50 cd / 380 UU`. |
| **`red ↔ orange`** | `#A2553E` (`L* 45.0`) ↔ `#BB7447` (`L* 55.6`) | **`14.97`** | **КРИТИЧЕСКИЙ (СМЕЖНЫЕ на СЗ-галерее!)** | При запекании `T_GlobeTheatre_Map_BC_4K` аккуратно развести тон на `±5°` (`red` холоднее в кармин, `orange` чище в янтарь, без ухода от оригинала) + `maskSaturation = 1.52` выводит экранный `ΔE76 ≥ 24.5`; `gate-brazier-nw ≤ 52 cd / 380 UU`; резкая дубовая перегородка и обводка `#14110C` (`1.6 UU`). |
| **`brown ↔ brown-light`** | `#4F3830` (`L* 25.9`) ↔ `#765640` (`L* 39.4`) | **`16.25`** | **СРЕДНЕ-ВЫСОКИЙ (ЮЗ-ложа ↔ закулисье, ΔL* = 13.5)** | `lift = 1.60` + `nightEV = -0.26` расширяют разрыв светлоты (`ΔL* > 16`); на 4K-плите ЮЗ-ложа имеет тёмный орнамент с россыпью стульев, а закулисье — тёплый охристый дощатый пол с реквизитом. |
| **`violet ↔ purple`** | `#696694` (`L* 45.1`) ↔ `#694563` (`L* 34.3`) | **`19.30`** | Низкий (разнесены: С ↔ ЮВ, разные углы карты) | Усиливается через `maskSaturation = 1.52` + разрыв `ΔL* = 10.8` + холодный пул `bankside-dusk-pool` на севере vs тёплый ЮВ. |
| **`red ↔ brown-light`** | `#A2553E` (`L* 45.0`) ↔ `#765640` (`L* 39.4`) | **`22.33`** | Низкий (противоположные стороны: СЗ ↔ Юг) | Разделяются цветовым разведением `red` (выше) + `maskSaturation = 1.52`. |
| `brown ↔ green-dark` / `brown-light ↔ green` / `brown ↔ purple` | — | `24.02` / `24.17` / `24.99` | Пороговые (`> 23.2` с небольшим запасом) | Стабильно удерживаются `≥ 26` за счёт `maskSaturation = 1.52`, `lift = 1.60` и жёсткого лимита тёплых ламп. |
| Все прочие 37 пар (вкл. `green-light #B5B466` ↔ `green #68754C` = **`28.91`**) | — | **`≥ 25.8`** | В норме | Партер отлично читается; `reach #FFC857` и `choice #4CD2DC` с тёмной обводкой `#14110C` (`strokeUU = 1.6`) дают `ΔL* ≥ 30` даже поверх светлой западной части партера (`L* = 71.8`). |

- **Профиль `mapGrade` (откалиброван специально под 10 приглушённых зон):** `nightEV = -0.26`, `nightSaturation = 0.86`, `lift = 1.60`, `nightTintLinear = [0.97, 0.99, 1.04]`, **`maskSaturation = 1.52`**, **`liftSaturation = 1.32`**, `maskInverseTintLinear = [0.98, 1.00, 1.05]`.

---

## §5. Окружающие VFX, `AnimMask` и звуковой дизайн (VFX & Ambience SFX)

### 5.1 Наружные Niagara VFX (строго вне рамки `|X| ≤ 471.67, |Y| ≤ 314.67`, без `PointLight`)

| Система | База / Рецепт | Область и поведение | `reducedMotion` / `-Bench` |
|---|---|---|---|
| `NS_Env_GlobeFire` | `Stylish_Fire_VFX` (рецепт Sarpedon P9: ядро `_4` + языки `_1` + дым `_2`) | 2 входные жаровни-крессеты (`NW`, `NE`), восточная жаровня и настенные факелы; встроенные Niagara lights **OFF** | Статичное тление углей (`spawn × 0.15`), без вспышек |
| `NS_Env_GlobeEmbers` | `FreeParticle_SoftTofu / NS_Sparkling_Noise` (CC BY 4.0) | 10–14 редких тёплых искорок (`#FF9C42`), медленно улетающих вверх от жаровен на `Z = +40..+150 UU` | `0` спавна |
| `NS_Env_GlobeCauldronMist` | CPU-спрайты мягкого дыма (`roughness/soft-fade`, без ламп) | Едва заметная тонкая струйка театрального тумана над закулисным котлом `wayward-sisters-cauldron-hearth` на восточном дворе (`X ≈ +570`) | `0` спавна |
| `NS_Env_TitaniaMotes` | `FreeParticle_SoftTofu / NS_Sparkling_Noise` (CC BY 4.0) | 6–8 крошечных золотисто-зелёных сумеречных пылинок среди крон английских дубов у СВ/В края луга (едва заметная отсылка к Титании, строго вне рамки!) | `0` спавна |

### 5.2 Маска анимации `AnimMask` RGBA (для режима `paste`)

- **`R` (Огонь/свечи):** жаровни-крессеты, горящий факел, кованые фонари и свечная люстра (синхронно с мерцанием 5 ламп `2.37–4.8 Hz`).
- **`G` (Ткань и листва на ветру):** развевающийся ало-золотой флаг на башенке «Хат», бархатные занавесы-аррасы и листва английских дубов Бэнксайда (`WPO 0.35–0.55 Hz`, амплитуда `≤ 2.4 UU`).
- **`B` (Речная дымка Темзы):** лёгкий дрейф вечерней дымки вдоль дальнего северного и восточного луга.
- **`A` (Порог спавна):** маскирует эмиттеры `NS_Env_GlobeEmbers` и `NS_Env_TitaniaMotes` строго вне контура рамки.

### 5.3 Звуковой дизайн окружения (Ambience SFX, `02-audio-design.md §4.8`)

- **Шина:** `Ambience` (отдельный микс, **mute** в `-Bench` и при `reducedMotion`).
- **Музыкальная тональность арены:** **Tonic A** — *A Dorian* (`A–B–C–D–E–F#–G`), камерный елизаветинский консорт (ренессансная лютня, виола да гамба, деревянный рекордер и мягкий бубен табор, `86–94 BPM`) для боевой темы и спокойной вечерней подложки, гарантирующий гармоническую чистоту поверх игровых SFX.
- **Стерео-кровать (`-38 LUFS`, бесшовный луп `45–60 с`):** тихий вечерний ветер Темзы в дубовой листве, приглушённый далёкий гул вечернего Бэнксайда и мягкое сухое потрескивание углей в жаровнях (без криков толпы и без речи, чтобы не конфликтовать с репликами героев!).
- **Не более 3 точечных ваншотов (`-30 ± 3 LUFS`, кулдаун `14–32 с`, 0 боевых звуков):**
  1. `SFX_Env_Globe_FlagFlap` — редкий мягкий хлопок плотного полотнища знамени спектакля на порыве ветра.
  2. `SFX_Env_Globe_BrazierCrackle` — короткий треск дубовой головешки и искры в железной жаровне.
  3. `SFX_Env_Globe_BanksideBellDusk` — далёкий приглушённый вечерний колокол Саутуарка / уханье сыча в дубах на ноте **A** (`220 / 440 Hz`, строго не похож на сигнал хода!).

---

## §6. Полный каталог 3D-пропсов (38 пропсов — 100% синхронизация с `props.json` и `sourcing.json`)

> **Сводка по маршрутам:** `reuse_existing: 6` · `free_direct: 19` · `free_kitbash: 6` · `blender_procedural: 7` · `custom_tripo: 0` (**Итого: 38 пропсов**, P0 = 14, P1 = 14, P2 = 10).
> **Масштаб:** `1 м реальный = 30 UU в игре` (`sizeM[2] × 30`). В южной ближней полосе (`Y > 312.67, |X| < 469.67`) действуют жёсткие `≤ 25 UU` (для `elizabethan-gallery-chairs-stools` и `bankside-meadow-shrubs-hedges` внутри центральной южной полосы ставятся только низкие варианты табуретов `≤ 22 UU` и папоротников `≤ 18 UU`).

| # | `key` (`props.json`) | Название (RU) | Роль | Приоритет | Габарит `W×D×H` (м → `H` UU) | Размещение | `trisMax` | Маршрут (`acquisition`) |
|---:|---|---|---|---|---|---|---:|---|
| 1 | `tudor-gallery-wall-bay` | Фахверковая стена галереи Глобуса | `backdrop` | `P0` | `9.5×4.2×7.4` (`222 UU`) | `perimeter_n_we` | `24000` | `free_kitbash` |
| 2 | `thatched-playhouse-roof-eaves` | Соломенная крыша и башенка «Хат» | `backdrop` | `P0` | `8.5×4.4×3.6` (`108 UU`) | `perimeter_n_we` | `12000` | `blender_procedural` |
| 3 | `globe-playhouse-flag-pole` | Театральное знамя «Глобуса» на шпиле | `animated` | `P0` | `1.8×0.35×4.8` (`144 UU`) | `perimeter_n_skyline` | `3200` | `free_direct` |
| 4 | `heavens-painted-stage-pillar` | Резная дубовая колонна сцены | `hero` | `P0` | `0.9×0.9×4.2` (`126 UU`) | `perimeter_n_we` | `4500` | `free_kitbash` |
| 5 | `elizabethan-iron-cresset-brazier` | Кованая железная жаровня-крессет | `animated` | `P0` | `0.75×0.75×1.35` (`40.5 UU`) | `perimeter_n_we` | `3400` | `free_direct` |
| 6 | `tudor-wall-torch-sconce` | Факел в кованом настенном кольце | `animated` | `P0` | `0.35×0.45×0.95` (`28.5 UU`) | `perimeter_n_we` | `2200` | `free_direct` |
| 7 | `tudor-turned-gallery-balustrade` | Резная дубовая балюстрада лож | `hero` | `P0` | `3.2×0.35×1.05` (`31.5 UU`) | `perimeter_n_we` | `3200` | `blender_procedural` |
| 8 | `tiring-house-costume-trunk` | Театральный реквизитный сундук | `hero` | `P0` | `1.15×0.72×0.72` (`21.6 UU`) | `perimeter_we_s` | `4200` | `free_direct` |
| 9 | `players-prop-wagon-cart` | Повозка странствующей труппы с реквизитом | `hero` | `P0` | `1.8×3.2×1.55` (`46.5 UU`) | `perimeter_we` | `7800` | `free_direct` |
| 10 | `painted-scenery-castle-flat` | Расписная деревянная ширма-декорация | `hero` | `P0` | `2.2×0.85×2.5` (`75 UU`) | `perimeter_we_n` | `3400` | `blender_procedural` |
| 11 | `shakespeare-classical-bust` | Театральный бюст и античная статуя | `hero` | `P0` | `0.65×0.65×1.45` (`43.5 UU`) | `perimeter_n_we` | `5200` | `free_direct` |
| 12 | `bankside-english-oak-tree` | Английский дуб Бэнксайда | `animated` | `P0` | `5.4×5.2×6.8` (`204 UU`) | `perimeter_n_we` | `75000` | `reuse_existing` |
| 13 | `bankside-cobble-lane-south` | Брусчатка и низкая ограда Бэнксайда (юг) | `hero` | `P0` | `5.0×2.2×0.7` (`21 UU`) | `perimeter_s_near` | `3200` | `blender_procedural` |
| 14 | `playbill-announcement-board` | Афишная тумба с анонсом спектаклей | `hero` | `P0` | `0.85×0.55×1.45` (`43.5 UU`) | `perimeter_we_n` | `2400` | `free_direct` |
| 15 | `elizabethan-gallery-chairs-stools` | Тюдоровские дубовые табуреты и стулья лож | `dressing` | `P1` | `0.55×0.55×0.85` (`25.5 UU`; юг ≤22 UU) | `perimeter_all` | `2800` | `free_direct` |
| 16 | `theatre-gallery-oak-bench` | Зрительская дубовая скамья галереи | `dressing` | `P1` | `2.0×0.55×0.78` (`23.4 UU`) | `perimeter_all` | `2400` | `free_direct` |
| 17 | `wrought-iron-candle-chandelier` | Кованая свечная люстра галереи | `animated` | `P1` | `1.3×1.3×1.1` (`33 UU`) | `perimeter_n` | `4500` | `reuse_existing` |
| 18 | `tudor-gate-lantern` | Тюдоровский кованый фонарь входа | `animated` | `P1` | `0.4×0.45×0.75` (`22.5 UU`) | `perimeter_n_we` | `2600` | `free_direct` |
| 19 | `stage-prop-weapon-rack` | Стойка бутафорских шпаг и алебард | `hero` | `P1` | `1.4×0.5×1.9` (`57 UU`) | `perimeter_we_n` | `5200` | `free_kitbash` |
| 20 | `playhouse-oak-entry-door` | Дубовые ворота входа в театр | `hero` | `P1` | `2.6×0.55×3.1` (`93 UU`) | `perimeter_n_we` | `5500` | `free_direct` |
| 21 | `bankside-tavern-ale-barrels` | Бочки эля таверны Бэнксайда | `dressing` | `P1` | `0.7×0.7×0.75` (`22.5 UU`) | `perimeter_we_s` | `3200` | `free_direct` |
| 22 | `theatrical-prop-crates` | Ящики театрального реквизита | `dressing` | `P1` | `0.85×0.85×0.7` (`21 UU`) | `perimeter_we_s` | `2800` | `reuse_existing` |
| 23 | `backstage-script-desk` | Стол суфлёра со свитками пьес | `dressing` | `P1` | `1.5×0.85×0.8` (`24 UU`) | `perimeter_n_we` | `3800` | `free_kitbash` |
| 24 | `tudor-carved-oak-mantel-screen` | Резная тюдоровская дубовая панель сцены | `hero` | `P1` | `2.8×0.55×2.4` (`72 UU`) | `perimeter_n` | `6500` | `free_direct` |
| 25 | `velvet-stage-curtain-drape` | Бархатный занавес и геральдический гобелен | `animated` | `P1` | `1.8×0.35×2.8` (`84 UU`) | `perimeter_n_we` | `3200` | `free_kitbash` |
| 26 | `bankside-meadow-shrubs-hedges` | Луговые кусты и папоротники Бэнксайда | `dressing` | `P1` | `1.6×1.5×0.85` (`25.5 UU`; юг ≤18 UU) | `perimeter_all` | `3800` | `reuse_existing` |
| 27 | `tudor-climbing-ivy-walls` | Вьющийся плющ на фахверке | `dressing` | `P1` | `2.2×0.35×3.0` (`90 UU`) | `perimeter_n_we` | `3400` | `reuse_existing` |
| 28 | `brick-plinth-foundation-curb` | Кирпичный цоколь театра «Глобус» | `dressing` | `P1` | `4.0×0.65×0.9` (`27 UU`) | `perimeter_n_we` | `2200` | `blender_procedural` |
| 29 | `tavern-goblets-and-pitcher` | Латунные кубки и оловянный кувшин | `dressing` | `P2` | `0.55×0.45×0.35` (`10.5 UU`) | `perimeter_n_we` | `2400` | `free_direct` |
| 30 | `leather-quarto-folio-stack` | Стопка кожаных фолиантов пьес | `dressing` | `P2` | `0.45×0.35×0.32` (`9.6 UU`) | `perimeter_n_we_s` | `2000` | `free_direct` |
| 31 | `gothic-stone-stage-statue` | Каменная театральная статуя-реквизит | `dressing` | `P2` | `0.8×0.8×1.9` (`57 UU`) | `perimeter_n_we` | `5200` | `free_direct` |
| 32 | `stage-fire-watch-bucket` | Пожарное ведро со смолой и водой | `dressing` | `P2` | `0.42×0.42×0.45` (`13.5 UU`) | `perimeter_all` | `1800` | `free_direct` |
| 33 | `wicker-prop-baskets` | Плетёные корзины с реквизитом и орехами | `dressing` | `P2` | `0.68×0.68×0.65` (`19.5 UU`) | `perimeter_we_s` | `2200` | `free_direct` |
| 34 | `elizabethan-tallow-candlestands` | Деревянные и латунные подсвечники сцены | `dressing` | `P2` | `0.35×0.35×0.55` (`16.5 UU`) | `perimeter_n_we` | `2200` | `free_direct` |
| 35 | `weathered-meadow-rocks` | Замшелые прибрежные камни Бэнксайда | `dressing` | `P2` | `1.1×0.9×0.62` (`18.6 UU`) | `perimeter_all` | `2800` | `reuse_existing` |
| 36 | `wayward-sisters-cauldron-hearth` | Театральный котёл и очаг Ведьм | `animated` | `P2` | `0.9×0.9×0.72` (`21.6 UU`) | `perimeter_we` | `3400` | `free_kitbash` |
| 37 | `stage-rigging-rope-coils` | Бухты сценических канатов «Небес» | `dressing` | `P2` | `0.75×0.75×0.35` (`10.5 UU`) | `perimeter_we_s` | `1800` | `blender_procedural` |
| 38 | `bankside-mud-straw-decal` | Декали луговой грязи, соломы и лепестков | `dressing` | `P2` | `2.4×2.0×0.02` (`0.6 UU`) | `perimeter_all` | `120` | `blender_procedural` |

---

## §7. Реалистичный бесплатный сорсинг 3D-ассетов (Free Realistic 3D Asset Sourcing)

### 7.1 Политика NoAI и отсеянные AI/NoAI-кандидаты

- **Отсеяны и запрещены:** Quixel Megascans Tudor Timber, `Megaplant_Library`, `StyleHex_Studio`, Glowbox3D NoAI, а также отсеянные живым поиском Sketchfab 2026-12-04 AI-генерации `f2855a87` (*Tomb Lord's Greatsword*) и `7c28d490` (*Cursed Altar*, `noobozkurt`, теги `ai-generated` / `createdwithai`).
- **Пред-импортный гейт Sketchfab:** все 13 моделей Sketchfab прошли живой поиск v3 (`downloadable=true`, `license=by`, 0 тегов `noai`/`stylized`/`cartoon`/`createdwithai`) и `HTTP 200` через `sketchfab.com/oembed`. Перед скачиванием выполняется проверка поля `description` в `v3/models/<uid>`; для каждой позиции предусмотрен CC0-фолбэк (Poly Haven / Blender).

### 7.2 Проверенная таблица бесплатных 3D-моделей (Poly Haven CC0 + Fab AI-allowed + Sketchfab CC-BY)

| Ключ (`sourcing.json`) | Название и автор | Площадка / Лицензия | Проверенный URL | Полигоны (исх.) | Целевые `props.json` | Доработка / `UM_FBX_v1` |
|---|---|---|---|---:|---|---|
| `ph-antique-estoc` / `wooden_axe_02` | Antique Estoc (*J. R. Cock, U. Cabanilla*) & Wooden Axe 02 | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/antique_estoc` · `wooden_axe_02` | 2K glTF | `stage-prop-weapon-rack` | Подлинный ренессансный эсток/рапира для стойки реквизита «Гамлета» |
| `ph-marble-bust-01` / `gothic_statue` | Marble Bust 01 (*R. Cilliers*) & Gothic Statue (*B. Weimer*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/marble_bust_01` · `gothic_statue` | 2K glTF | `shakespeare-classical-bust`, `gothic-stone-stage-statue` | Каменный бюст (эхо закулисья эскиза!) и театральная статуя |
| `ph-treasure-chest` / `standing_chalkboard_01` | Treasure Chest (*R. Cilliers*) & Chalkboard (*ParzivalCG*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/treasure_chest` · `standing_chalkboard_01` | 2K glTF | `tiring-house-costume-trunk`, `playbill-announcement-board` | Кованый сундук костюмов + доска с пергаментными афишами `Paper003` |
| `ph-wooden-stool-01` / `02` / `folding_wooden_stool` | Wooden Stools 01/02 (*K. Siitonen*) & Folding Stool (*U. Cabanilla*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/wooden_stool_01` · `02` · `folding_wooden_stool` | 2K glTF | `elizabethan-gallery-chairs-stools` | Тюдоровские табуреты (эхо стульев в ЮВ и ЮЗ ложах!) |
| `ph-painted-wooden-bench` / `wooden_picnic_table` | Painted Bench (*K. Sannikov*) & Picnic Table (*U. Cabanilla*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/painted_wooden_bench` · `wooden_picnic_table` | 2K glTF | `theatre-gallery-oak-bench` | Дубовая скамья `23.4 UU ≤ 25 UU` на юге |
| `ph-chandelier-01` / `lantern_chandelier_01` / `wooden_lantern_01` / `Lantern_01` / `street_lamp_02` | Chandeliers, Wooden/Metal Lanterns & Wall Lamp — *Poly Haven* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/Chandelier_01` · `wooden_lantern_01` · `street_lamp_02` | 2K glTF | `wrought-iron-candle-chandelier`, `tudor-gate-lantern` | Кованая свечная люстра северной галереи и фонари у дверей |
| `ph-large-castle-door` / `wooden_barrels_01` / `wine_barrel_01` / `wooden_crate_01` | Large Castle Door, Barrels & Wooden Crate — *Poly Haven* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/large_castle_door` · `wooden_barrels_01` · `wooden_crate_01` | 2K glTF | `playhouse-oak-entry-door`, `bankside-tavern-ale-barrels`, `theatrical-prop-crates` | Дубовые ворота театра, бочки эля и ящики реквизита |
| `ph-wooden-table-01` / `02` / `decorative_book_set_01` / `brass_candleholders` / `wooden_candlestick` | Tables, Book Set & Candlesticks — *Poly Haven* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/WoodenTable_01` · `decorative_book_set_01` · `brass_candleholders` | 2K glTF | `backstage-script-desk`, `leather-quarto-folio-stack`, `elizabethan-tallow-candlestands` | Стол суфлёра/Шекспира с кожаными фолиантами и подсвечниками |
| `ph-brass-goblets` / `metal_jug` / `carved_wooden_plate` / `wooden_bowl_01` / `wooden_bucket_01` / `wicker_basket_01` / `brass_pot_01` | Goblets, Jug, Plates, Bucket, Basket & Cauldron Pot — *Poly Haven* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/brass_goblets` · `wooden_bucket_01` · `wicker_basket_01` · `brass_pot_01` | 2K glTF | `tavern-goblets-and-pitcher`, `stage-fire-watch-bucket`, `wicker-prop-baskets`, `wayward-sisters-cauldron-hearth` | Чаша Гамлета, пожарные бадьи, ореховые корзины, чугунный котёл Ведьм (`Metal038`) |
| `ph-island-tree-01` / `shrub_01` / `shrub_04` / `stone_01` | Island Tree, Shrubs 01/04 & Stone 01 — *R. Cilliers, R. Tuytel* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/island_tree_01` · `shrub_01` · `shrub_04` · `stone_01` | 2K glTF | `bankside-english-oak-tree`, `bankside-meadow-shrubs-hedges`, `weathered-meadow-rocks` | Английские дубы, кусты и камни Бэнксайда в пару к установленным CC0-ассетам |
| `fab-medieval-village-props` | Medieval Village Props – Furniture, Containers & Clutter — *DuplexG* | Fab Free · **Personal (`aiAllowed`)** | `https://www.fab.com/listings/b8fc5a33-8dce-48d1-8175-1015aa4c9436` | UE5 uasset | `tiring-house-costume-trunk` | Проверено `aiForbidden=false` в `fab-free-assets-shortlist-2026-10-01.json` |
| `sf-st-bartholomews-gatehouse` | St Bartholomew’s Gatehouse (1595 London!) — *artfletch* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/921c4b566c174448a88dee9344cdb2e5` | 1 237 024 | `tudor-gallery-wall-bay` | **Подлинная фотограмметрия елизаветинского фахверка Лондона 1595 г.** (построен за 4 года до Глобуса!); нарезать модули ≤24k tris |
| `sf-hamlet-facade-left` | Hamlet Facade Left — *Lee Johansson* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/707f26fd46704bd3898ba3f553a5047a` | 85 018 | `tudor-gallery-wall-bay` | PBR-фасад (Substance Painter), прямо тематически созданный под «Гамлета»; децимация ≤16k |
| `sf-oatlands-tudor-carving` | Oatlands Park Fireplace (16th c. Tudor) — *glasgowmuseums* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/d74fe57bb6e04a218280415d40ad34d8` | 95 330 | `tudor-carved-oak-mantel-screen`, `heavens-painted-stage-pillar` | **Подлинный музейный скан Glasgow Museums** резного тюдоровского дуба XVI в.; бейк ≤6.5k |
| `sf-middle-age-noble-house` / `medieval-half-timbered` | Middle age noble house (*Skodvirr*) & Half Timbered House (*digital_lance*) | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/a1e53ba0833444fea23369ff38316282` · `55df021409ac4fd28e908932e7574624` | 33k / 31k | `tudor-gallery-wall-bay` | Дополнительные фахверковые пролёты и соседние дома Бэнксайда (≤14k tris) |
| `sf-shakespeare-bust` | ShakesPeare Berlin — *farbentrost* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/ce24c6f89911447e82e098aec4c6e54e` | 63 238 | `shakespeare-classical-bust` | Фотограмметрия бронзовой скульптуры Шекспира; децимация ≤5.2k на дубовый постамент |
| `sf-ten-polearms` | 10 Polearms — *Gintoki1234* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/31f7cd2d75914dc2af54a360039a1a05` | 27 531 | `stage-prop-weapon-rack` | Извлечь средневековую алебарду/трезубец (≤2.8k) как прямое эхо золотой алебарды в западном партере |
| `sf-medieval-wall-torch` / `iron-brazier-short` / `iron-brazier-tall` | Wall Torch (*Kigha*) & Braziers (*ddorsey*, *Just-Peeps*) | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/77db436da2844cbfb4dde0bb9b396835` · `7e9e83d1abc24113adec8b9c1ec3a7bb` · `1e1d14f791dc4196acc413f4a727b759` | 1.7k / 1.4k / 3.3k | `tudor-wall-torch-sconce`, `elizabethan-iron-cresset-brazier` | Готовые игровые PBR-меши факелов и кованых жаровен под `Stylish_Fire_VFX` |
| `sf-worn-medieval-banner` / `long-banner` / `medieval-wooden-cart` | Banners (*LewisBaker*, *awramos*) & Wooden Cart (*rakutin*) | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/5f20fa1e87fb4042822356cc489bd984` · `1b9956e1c98742a5bab251d81ac364ff` · `c4ee19920e9b45aaa6ebe37839b1ad2a` | 416 / 2k / 11k | `globe-playhouse-flag-pole`, `velvet-stage-curtain-drape`, `players-prop-wagon-cart` | Театральное знамя на башенке, бархатный занавес-аррас и повозка актёрской труппы |

> **EN Search Terms для добора:** `1599 Elizabethan Globe Theatre half-timbered oak plaster PBR`, `wheat reed thatched roof eaves CC0`, `Tudor turned oak gallery balustrade`, `Elizabethan wrought iron cresset fire brazier`, `Shakespearean theatrical backstage prop trunk playbill`, `Renaissance estoc rapier and gilded halberd prop`, `Southwark Bankside cobblestone meadow lane`, `velour velvet Elizabethan stage arras tapestry`.

### 7.3 Шортлист Custom / Tripo3D

**`0` позиций (0 кредитов Tripo):** все 38 пропсов закрыты на 100% бесплатными CC0-моделями Poly Haven, AI-разрешёнными Fab, подлинной лондонской и музейной CC-BY фотограмметрией XVI века и 7 модульными сборками Blender.

---

## §8. Интеграция в UE5 и чеклист приёмки QA (UE5 Integration & QA Checklist)

### 8.1 Черновик профиля `S08ArtBoardProfiles.json` (`globe-theatre-original` / `globe-evening-performance`)

```json
{
  "lightProfiles": {
    "globe-evening-performance": {
      "units": { "point": "candelas", "directional": "lux" },
      "directional": {
        "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
        "intensity": 3.45, "colorLinear": [0.65, 0.74, 0.96], "castShadows": true,
        "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.08 }
      },
      "sky": {
        "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
        "lowerHemisphereIsBlack": false, "intensity": 2.8, "colorLinear": [0.60, 0.70, 0.96]
      },
      "fog": {
        "colorLinear": [0.16, 0.21, 0.30], "density": 0.24, "heightFalloff": 0.25,
        "heightZ": -300, "startDistanceUU": 2880, "endDistanceUU": 6400, "maxOpacity": 0.75
      },
      "mapGrade": {
        "nightEV": -0.26, "nightSaturation": 0.86, "lift": 1.60,
        "nightTintLinear": [0.97, 0.99, 1.04], "maskSaturation": 1.52,
        "liftSaturation": 1.32, "maskInverseTintLinear": [0.98, 1.00, 1.05]
      },
      "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
      "heroLight": {
        "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
        "key": { "lux": 6.5, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.42, "contactShadowLength": 0.1 },
        "rim": { "lux": 3.2, "colorSrgb": "#C8D8FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.85 },
        "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
      },
      "points": [
        { "name": "bankside-dusk-pool", "role": "cool", "at": [0.0, 0.0, 750], "intensity": 250, "radiusUU": 1250, "colorLinear": [0.78, 0.86, 1.0] }
      ]
    }
  },
  "boards": [
    {
      "id": "globe-theatre-original",
      "surface": "map-image",
      "srcSize": [1337, 866],
      "uuPerPx": 0.6666666667,
      "k1DistanceMul": 1.25,
      "lightProfile": "globe-evening-performance",
      "mapFrame": { "kit": "frame-002", "frameUU": 24 },
      "expect": { "spaces": 32, "zones": 10, "starts": 4 },
      "readability": { "reach": { "colorSrgb": "#FFC857", "strokeSrgb": "#14110C", "strokeUU": 1.6 }, "contactShadow": { "diameterUU": 52, "strength": 0.25 } },
      "zoneIconSrgb": {
        "brown": "#4F3830", "brown-light": "#765640", "red": "#A2553E", "orange": "#BB7447",
        "green-light": "#B5B466", "green": "#68754C", "green-dark": "#2C494D",
        "blue": "#507095", "violet": "#696694", "purple": "#694563"
      },
      "conceptPaste": {
        "default": "on", "mode": "paste", "offVariant": "lit3d",
        "lights": [
          { "id": "gate-brazier-nw", "loc": [-515, -260, 88], "colorSrgb": "#FF9C42", "intensityCd": 52, "radius": 380, "flicker": { "amp": 0.10, "hz": 4.3 } },
          { "id": "lords-gallery-candle", "loc": [0, -345, 102], "colorSrgb": "#FFB258", "intensityCd": 64, "radius": 420, "flicker": { "amp": 0.06, "hz": 2.37 } },
          { "id": "gate-brazier-ne", "loc": [515, -255, 88], "colorSrgb": "#FF9E44", "intensityCd": 50, "radius": 380, "flicker": { "amp": 0.10, "hz": 4.6 } },
          { "id": "wagon-lantern-west", "loc": [-525, 105, 82], "colorSrgb": "#FFA84E", "intensityCd": 54, "radius": 390, "flicker": { "amp": 0.08, "hz": 3.8 } },
          { "id": "backstage-brazier-east", "loc": [525, 125, 84], "colorSrgb": "#FFA046", "intensityCd": 52, "radius": 390, "flicker": { "amp": 0.11, "hz": 4.8 } }
        ]
      }
    }
  ]
}
```

### 8.2 Чеклист приёмки QA (`Win64 Development -Bench`, DX12 SM6, Lumen, TSR 100%)

- **Раскладка и габариты (`layout_check.py`):**
  - [ ] `skippedInsideMap = 0`, `intrusions = 0`, `outsideTray = 0` (`|X| ≤ 471.67, |Y| ≤ 314.67`).
  - [ ] Ближняя южная полоса (`Y > 312.67, |X| < 469.67`): строго **`maxZ ≤ 25 UU`** (`bankside-cobble-lane-south ≤ 21 UU`, `theatre-gallery-oak-bench 23.4 UU`, низкие табуреты `≤ 22 UU`, корзины `19.5 UU`, канаты `10.5 UU`; высокие стулья и кусты вынесены на `|X| ≥ 469.67`).
  - [ ] Клиренс OBB до всех 32 кругов клеток `≥ 4 px` на K1 и зумах `300..2880.2 UU`; тени ключа `[-55,30,0]` не накрывают северные/западные клетки; бюджет `≤ 450k` tris; все меши `UM_FBX_v1`.
- **Свет, 10 зон и зачистка логотипа (`T1–T5`, `D1–D6`, `H2`, `G5`, `G7`, `G8`):**
  - [ ] `combinedPoints = 6 ≤ 6`, `EV100 = 2.05`, `Jaccard < 0.5`; **логотип в ЛЕВОМ ВЕРХНЕМ (СЗ) углу зачищен** без следов шва на траве и кронах дубов!
  - [ ] **`T1 / G5` (ГЛАВНЫЙ РИСК КАРТЫ):** все 45 пар 10 зон проверены в K1 под `globe-evening-performance`, особенно 5 рисковых пар: `violet↔blue` (сырой `13.21`), `red↔orange` (сырой `14.97`, смежные!), `brown↔brown-light` (`16.25`), `violet↔purple` (`19.30`), `red↔brown-light` (`22.33`) — экранный `ΔE76 ≥ 23.2` с `maskSaturation = 1.52`, `liftSaturation = 1.32` и `zoneIconSrgb`.
  - [ ] **`T2 / G5`:** контраст колец выбора и `reach #FFC857` поверх светлого западного партера `green-light #B5B466` (`L* = 71.8`) — `ΔL* ≥ 30` за счёт тёмной обводки `#14110C` (`strokeUU = 1.6`).
  - [ ] **`T3 / D4`:** `D4edge ≥ 1.15`, `D1 ≥ 1.0`, `D2 ≥ 0.97`, `D3clip ≤ 0.5%`, `H2 ≤ 0.5`, `litPedestal: false`.
  - [ ] **`T4 / T5` (`paste`):** `≥ 0.8 texel/px`, параллакс `≤ 6 px` K1→K2×1.6; `G8` GPU K1 `≤ 2.60 ms`, FX delta `≤ 0.15 ms`, 60 FPS (`p95 ≤ 16.7 ms`).
- **Лицензии и аудио:**
  - [ ] 0 `NoAI` и 0 `createdwithai` ассетов, записана атрибуция CC BY 4.0 для 13 моделей Sketchfab (вкл. *St Bartholomew's Gatehouse* 1595 г. и *Glasgow Museums*) и SoftTofuVFX, `AU1–AU10` PASS, `Ambience` mute в `-Bench` и `reducedMotion`.
