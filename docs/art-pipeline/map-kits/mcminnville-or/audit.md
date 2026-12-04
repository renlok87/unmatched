# Визуальный аудит и производственный чертёж карты: McMinnville, OR (Макминнвилл, Орегон)

> **Статус документа:** Полный производственный чертёж (версия `2026-12-04`) по эталону **Marmoreal (ENV-U16)** и **Soho Review-28** с расширенной геометрией под крупную кооперативную доску (`1637×1131 px`).
> **Связанные манифесты:** [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`, 40 пропсов), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`).
> **Референсный скетч (ENV-U3, в git не идёт):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/AdZlxbFtVzkMSwqnCOvag.webp` (визуально инспектирован локально через `mcminnville-or.webp`, `1637×1131 px`).
> **Целевая планка реализма:** Фотореалистичная состаренная PBR-диорама сельской Америки 1950-х (**weathered 1950s rural Oregon farmland PBR diorama**): выцветший красный сайдинг амбаров, окисленная оцинковка силосов, вспаханная глина долины Уилламетт, сухие золотые тюки сена, пыльные тракторы, стальная решётчатая опора ЛЭП и клёпаный матовый алюминий летающей тарелки НЛО. Никакого пластикового или мультяшного стиля.

---

## §1. Локация, визуальный разбор скетча и игровые механики

### 1.1 Идентификация карты и нарративный контекст
- **Slug / Scraped ID:** `mcminnville-or` / `scrapedId: 21` (`505 × 405 mm`, `sizeClass: lg`).
- **Набор (Set):** *Unmatched Adventures: Tales to Amaze* (двусторонняя кооперативная доска, сторона сценария **Martian Invader**).
- **Герои набора:** Annie Christmas, Dr. Jill Trent, Golden Bat, Nikola Tesla.
- **Кооперативные злодеи и миньоны:** Martian Invader (основной злодей этой карты), Mothman, Ant Queen, Blob, Jersey Devil, Skunk Ape, Tarantula, The Loveland Frog.
- **Историко-культурный якорь:** Городок Макминнвилл (долина Уилламетт, штат Орегон) знаменит **подлинной фотографией НЛО Пола и Эвелин Трент от 11 мая 1950 года** — клёпаного металлического диска, зависшего над фермерскими проводами и сараями. Эта эстетика ретро-фантастики 1950-х («палп-Американа») объединяет уютную сельскую фактуру с тревогой инопланетного вторжения.

### 1.2 Покадровый визуальный разбор скетча (`mcminnville-or.webp`, `1637×1131`)
Визуальная инспекция официального поля (вариант `*Competitive Edit`, логотип *UNMATCHED ADVENTURES: MARTIAN INVADER — McMinnville, OR* в левом нижнем углу — **подлежит удалению/инпейнту при запекании `T_McMinnvilleOR_Map_BC_4K`**) фиксирует 100% ключевых объектов:

1. **Восемь массивов высоких кукурузных полей с люминесцентной изумрудной кромкой и кругами-цифрами (`Alien Fields 1–8`):**
   - В густой тёмно-зелёной кукурузе примяты все восемь крупных тёмных **цифр-глифов кругов на полях (`1–8`)**: `1` (СЗ), `2` (СВ), `3` (восток-центр над `8`, рядом с оранжевым трактором), `4` (центральный массив кукурузы прямо рядом с трёхзонной клеткой `gray/green/brown`), `5` (юг-центр), `6` (север-центр), `7` (ЮЗ) и `8` (ЮВ). По контуру каждого кукурузного поля проходит тонкое **фосфоресцирующее салатово-зелёное свечение** — главный сверхъестественный цветовой акцент доски.
2. **Северный фермерский пояс (вдоль `gray` и `pink` зон):**
   - **Северо-запад:** серый деревянный амбар с белым фронтоном, зелёный трактор с зажжёнными жёлтыми фарами, малый домик и жердевая изгородь.
   - **Север-центр:** иконический **красный американский амбар с ломаной (gambrel) крышей** и белой отделкой, рядом — **горизонтальная цилиндрическая цистерна ГСМ**, а ниже — **зелёно-белый амбар с двумя цилиндрическими зерновыми силосами** и припаркованным оранжевым комбайном/трактором.
   - **Северо-восток:** маленький жилой фермерский домик с сараем в огороженном дворике и **тёмно-зелёный арочный ангар-амбар (Quonset)** с одиночным силосом и зелёным трактором.
3. **Западная полоса покоса (`blue` / `green-light` / `violet`):**
   - Скошенное жнивьё с рядами **прямоугольных тюков сена**, **сине-бирюзовый фермерский грузовик/сеновоз 1950-х** с облачком белого выхлопа, штабель спиленных брёвен на крайнем западном обрезе и нижняя часть решётчатой башни ветряка/ЛЭП у ЮЗ угла.
4. **Центр-запад и Центр-юг (`green-light` / `green` / `brown`):**
   - Вторая усадьба с белой крышей, **парными силосами** и загоном; в центре-юге — хозяйственный сарай с гофрированной металлической крышей и куртины осенних деревьев; на самом южном обрезе — крыши красных амбаров и пара красных тракторов на вспаханной земле.
5. **Восточный хребет и ЮВ тыквенный надел (`orange` / `yellow`):**
   - На крайнем восточном обрезе доминирует **высокая стальная решётчатая опора ЛЭП (transmission pylon)**.
   - В юго-восточном углу (`yellow`) — **тыквенная делянка, деревянные ящики урожая, тюки сена, осенние охристые деревья** и малый зелёный трактор.
6. **Сетка просёлочных дорог и топология (42 клетки / 10 зон / 5 стартов):**
   - Узкие тёмно-очерченные грунтовые дороги делят лоскутное одеяло пашни.
   - **10 зон** (каждая снабжена уникальной внутренней фактурой-паттерном для цветовой доступности): `blue` (`#0E3F66`, листья, СЗ), `green-light` (`#6F9447`, З), `gray` (`#949B95`, бетон, С-центр), `pink` (`#966666`, галька, С-СВ), `gray-dark` (`#43595B`, сланец, СВ), `orange` (`#BC7649`, вертикальные доски, В), `yellow` (`#BD9C51`, ЮВ), `brown` (`#884A32`, годичные кольца, Ю-В-центр), `green` (`#216F4B`, тёмная листва, Ю-центр), `violet` (`#705E75`, кладка, ЮЗ).
   - **Старты:** `1` (СЗ `blue`), `2` (ЮВ `yellow`), `3` (ЮЗ `violet`), `4` (СВ `pink/gray-dark`), `5` (центр `green-light/green` — точка старта злодея Martian Invader).

### 1.3 Кооперативные и соревновательные механики (Tales to Amaze)
- **Режим Co-op (Martian Invader):** во время хода врага жетоны пришельцев (**Aliens**) высаживаются на пронумерованные поля. Жетоны пришельцев **не являются бойцами** (их нельзя атаковать обычными картами и они не блокируют базовое движение), но если запас жетонов исчерпан при необходимости высадки, немедленно продвигается **трек угрозы (Threat Track)**.
- **Режим Competitive (2–4 игрока):** стандартные 42 клетки с 5 стартовыми точками и богатой сетью мультизонных (включая трёхзонную `gray/green/brown`) перекрёстков; внешний 3D-периметр подчёркивает сюжет вторжения без вмешательства в читаемость графа.

---

## §2. Пространственная анатомия расширенной кооперативной диорамы (`1637×1131`)

### 2.1 Точный расчёт расширения плиты, рамки и подноса `T2-LG`
В отличие от стандартных карт `1337×866 px` (`891.333 × 577.333 UU`), **McMinnville OR** имеет увеличенный кооперативный формат **`1637 × 1131 px` (`505 × 405 мм`)**. Чтобы сохранить физический масштаб фигур (`Ø` подставки `40 UU`, кольца команды `57 UU`, круга клетки `≈ 84 UU`), коэффициент `uuPerPx = 2/3` сохраняется неизменным, а плита, рамка, поднос и камера масштабируются согласованно:

| Параметр | Эталон Marmoreal (`1337×866`) | Расширенный `McMinnville OR` (`1637×1131`) | Дельта / Обоснование |
|---|---:|---:|---|
| **Плита `map-image` (`W × H`)** | `891.333 × 577.333 UU` | **`1091.333 × 754.000 UU`** | `+200.0 UU` по X (`×1.224`), `+176.67 UU` по Y (`×1.306`) |
| **Полуразмеры плиты** | `±445.667 × ±288.667 UU` | **`±545.667 × ±377.000 UU`** | Единый `uuPerPx = 2/3` |
| **Рамка `ASSET-MAP-FRAME-002-LG`** (`24 UU`) | `|X|≤469.667`, `|Y|≤312.667` (20 модулей) | **`|X|≤569.667`, `|Y|≤401.000`** (24 модуля) | +4 прямых деревянных сегмента, те же кованые скобы `+2 UU` |
| **Зона запрета пропсов / Niagara** | `|X|≤471.67`, `|Y|≤314.67` | **`|X|≤571.67`, `|Y|≤403.00`** | Жёсткий клиренс для `layout_check.py` |
| **Поднос `T2-LG`** (`top Z = -3 UU`) | `halfX=780, halfY=470, offsetY=-45` | **`halfX=880, halfY=570, offsetY=-50`** | `1760 × 1140 UU`; сохраняет все поля Marmoreal |
| **Северный фартук (`-Y`, дальний)** | `202.33 UU` (`-312.67 → -515`) | **`219.00 UU` (`-401.0 → -620.0`)** | Место для амбаров, силосов, дома и тарелки НЛО (до `-760`) |
| **Южный фартук (`+Y`, ближний)** | `112.33 UU` (`+312.67 → +425`) | **`119.00 UU` (`+401.0 → +520.0`)** | **Жёсткий лимит высоты `≤ 25 UU`** в створе `|X|<569.67` |
| **Западный / Восточный фартуки (`±X`)** | `310.33 UU` (`469.67 → 780`) | **`310.33 UU` (`569.67 → 880.0`)** | Идентичный Marmoreal боковой ритм (грузовик З, ЛЭП В) |
| **Камера `fit` / `K1 (×1.25)` / `K1×0.65`** | `1872.2` / `2340.2` / `2880.2 UU` | **`2445.0` / `3056.3` / `3761.5 UU`** | Лимитирует вертикальный угол `VFOV ≈ 20.1°` (`×1.306`) |
| **CSM `distanceUU` / `fog start`** | `3600` / `2900 UU` | **`4600` / `3700 UU`** | Дальний край `Y=-620` на зуме `3761.5 UU` остаётся в тенях и без тумана над полем |

### 2.2 Композиция периметра по сторонам света и ограничения камеры
1. **Северный сектор (`Y < -403.0`, высота до `240 UU` на дальнем горизонте):**
   - **СЗ–Центр:** двухэтажный орегонский дом `oregon-two-story-farmhouse` с тёплыми окнами, курятник `chicken-coop-run`, **красный амбар `classic-red-gambrel-barn`** с приоткрытыми воротами `barn-sliding-door-module` и лестницей `wooden-ladder-barn`, горизонтальная цистерна ГСМ `horizontal-fuel-storage-tank`, дворовый фонарь `farm-yard-pole-lamp`, парные силосы `corrugated-grain-silo-pair` и оранжевый комбайн `combine-harvester-unit`.
   - **СВ (зона вторжения НЛО):** тёмно-зелёный арочный ангар `green-quonset-barn`, водонапорная башня `rural-water-tower`, тёмные орегонские сосны `dry-pine-shelterbelt-tree`, врытый в выжженную землю зонд `crop-circle-alien-pylon-beacon` и **парящая под креном 12° алюминиевая тарелка `martian-flying-saucer`** (`X ≈ +510, Y ≈ -540, Z ≈ 195 UU`, вне створа любых кругов клеток с зазором `≥ 12 px` на K1 и всех зумах!).
2. **Западный сектор (`X < -571.67`, высота до `180 UU` в СЗ, плавный спад к ЮЗ):**
   - Скошенное поле с `stacked-straw-hay-bales`, пресс-подборщиком `hay-baler-implement`, **сине-бирюзовым грузовиком-сеновозом `flatbed-hay-farm-truck`** (с включёнными фарами и дымком выхлопа), прицепом `tandem-grain-trailer`, винтажным трактором `vintage-1950s-tractor`, стальным ветряком `vintage-farm-windmill` (СЗ), штабелем брёвен `stacked-felled-logs`, жердевым забором `post-and-rail-farm-fence` и почтовым ящиком `rural-curbside-mailbox`.
3. **Восточный сектор (`X > +571.67`, высота до `210 UU`):**
   - Доминирующая **стальная решётчатая опора ЛЭП `steel-transmission-pylon`** (`X ≈ +685, Y ≈ -40`) с отходящей линией деревянных столбов `power-line-wooden-pole` и трансформатором `pole-mounted-transformer`, ржавыми бочками `galvanized-oil-drum`, осенними дубами `autumn-oak-windbreak-tree` и высокими рядами кукурузы `cornfield-stalk-clump`.
4. **Южный ближний сектор (`Y > +401.0`, ЖЁСТКИЙ ЛИМИТ `≤ 25 UU` в створе `|X| < 569.67`):**
   - Внутри центральной полосы `|X| < 569.67` размещаются **исключительно низкопрофильные объекты ≤ 25 UU**: тыквы `pumpkin-patch-cluster` (`13.5 UU`), одноярусные ящики урожая `wooden-apple-orchard-crates` (`16.5 UU`), деревянная тачка `wooden-farm-wheelbarrow` (`21.6 UU`), стопка шин `rusty-tractor-tire-pile` (`18.0 UU`), колёсные диски `rusted-wheel-rim-scrap` (`8.4 UU`) и декали колей/соломы `dirt-road-rut-and-crop-scorch-decal` (`1.5 UU`).
   - Фонарь `vintage-farm-lantern` (`12.6 UU` на низком пне/столбике) и крайняя лесополоса смещены в ЮВ/ЮЗ внешние углы (`|X| > 575`) для нулевого перекрытия клеток (`≥ 4 px` на K1 и всех зумах `300..3762 UU`).

### 2.3 Выбор режима задника (`ENV-BACKDROP-RULES.md` EN-18): `paste` (основной) + `lit3d` (резерв)
- **Выбор `paste` по умолчанию (как Marmoreal ENV-U16 и Soho Review-28):** McMinnville — открытый равнинный сельскохозяйственный ландшафт без глубоких разрезных интерьеров. Зарегистрированная высокодетальная плита (`PlateA 4096×2048` + `PlateB 2048×1024`) идеально передаёт перспективные борозды пашни, просёлочные дороги, светящуюся кромку дальних кукурузных полей и холмы долины Уилламетт при минимальной цене GPU (`≤ 2.60 ms` на K1), а **40 реальных внешних 3D-пропсов** (амбары, силосы, тракторы, грузовик, ЛЭП, ветряк, тарелка НЛО, деревья) создают богатый объём и параллакс на `K2×1.6` (без дублирования нарисованных двойников).
- **Резерв `lit3d`:** предусмотрен при необходимости полной 3D-сцены рельефа пашни (`M_EnvScene` + Lumen GI) на случай превышения `T5 > 6 px` у высоких силосов.

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1 Палитра поверхностей и реалистичные PBR-переходы (ZERO cartoon)
| Зона / слой | Базовая фактура (CC0 PBR) | Слой износа / перехода | Целевой Roughness | Визуальный маркер |
|---|---|---|---:|---|
| **Красные и зелёные амбары** | `WoodSiding008`, `PaintedWood007A`, `weathered_plank_siding` | Выцветшая оксидно-красная краска (`#6B2A22`), грязевой набрызг по цоколю `brown_mud_dry`, ржавые болты | `0.74–0.92` | Натуральное волокно доски без глянцевого пластика |
| **Зерновые силосы и Quonset** | `CorrugatedSteel007A`, `corrugated_iron`, `rusty_corrugated_iron` | Подтёки ржавчины по швам (`rust_coarse_01`), пыль на нижних ярусах | `0.42–0.68` | Холодный сумеречный отблеск оцинковки |
| **Пашня и грунтовые дороги** | `Ground106`, `Ground103`, `brown_mud_dry`, `Gravel021` | Колеи тракторов, рассыпанная солома `ThatchedRoof001A`, выжженная земля `burned_ground_01` | `0.78–0.95` | Сухая матовая земля долины Уилламетт |
| **Сельхозтехника и ЛЭП** | `Metal063`, `Metal009`, `Metal038`, `MetalPlates013` | Сколы эмали до грунта, налипшая глина на протекторах | `0.38–0.72` | Тяжёлая утилитарная сталь 1950-х |
| **Тарелка НЛО и маяк** | `Metal012`, `MetalPlates013`, `Metal048A`, `Metal038` | Матовые шлифованные панели алюминия с заклёпками, термический нагар вокруг сопел | `0.24–0.44` | Реалистичный авиационный металл 1950-х, не хром-зеркало |

### 3.2 Повторно используемая библиотека (`docs/art-pipeline/material-library/sources.json`)
Повторно задействованы **13 существующих CC0-наборов**: `Planks023A`, `Wood051`, `Bark012`, `Grass005`, `Ground076`, `Gravel021`, `Rock058`, `Moss002`, `LeafSet024`, `Metal009`, `Metal038`, `Metal048A`, `Metal012`.

### 3.3 Новые верифицированные CC0 PBR-текстуры (AmbientCG & Poly Haven)
Добавляются **20 живых CC0-наборов (2K)** — без единого дубля с `sources.json`:
- **AmbientCG (12):** `WoodSiding008`, `WoodSiding005`, `PaintedWood007A`, `CorrugatedSteel007A`, `CorrugatedSteel009`, `Metal063`, `MetalPlates013`, `ThatchedRoof001A`, `Ground106`, `Ground103`, `Fence007A`, `Bricks097`.
- **Poly Haven (8):** `corrugated_iron`, `rusty_corrugated_iron`, `worn_corrugated_iron`, `weathered_plank_siding`, `rust_coarse_01`, `brown_mud_dry`, `burned_ground_01`, `knotted_pine_bark`.

### 3.4 Слой микро-сторителлинга (1950s Oregon UFO Pulp)
1. **Застывший сбор урожая:** на западной дороге синий грузовик с сеном остановился с включёнными фарами и дымящим глушителем, а у северных силосов комбайн и трактор брошены с зажжённым светом — словно фермеры только что выбежали посмотреть на небо.
2. **След вторжения на СВ:** вокруг врытого зонда `crop-circle-alien-pylon-beacon` земля потемнела (`burned_ground_01`), стебли кукурузы повалены по спирали, а на восточной опоре ЛЭП `steel-transmission-pylon` проскакивают редкие синие искры от электромагнитного поля тарелки (перекличка с Николой Теслой из ростера!).
3. **Бытовая достоверность долины Уилламетт:** почтовый ящик у грунтовки, курятник, оцинкованная лейка на веранде, тыквы и ящики с яблоками на ЮВ-краю — земля ощущается живой и обжитой до прилёта марсиан.

---

## §4. Архитектура освещения и анализ читаемости зон (`ΔE76`)

### 4.1 Базовый рендер-контракт (`EV100 = 2.05`, DX12/SM6 + Lumen)
- **Экспозиция:** строго фиксированная **`EV100 = 2.05`** (`histogram-fixed`, `min = max = 4.14106`, `bias = 0.0`).
- **Бюджет:** **1 направленный ключ (с тенями)** + **6 точечных источников (без теней)** суммарно.
- **Направленный ключ (`key`):** закреплённый поворот **`[-55, 30, 0]`**, `posUU: [-420, -190, 720]`, **`3.8 lux`**, прохладный сумеречный сине-стальной `[0.66, 0.75, 0.96]`, расширенный `CSM distanceUU: 4600 UU` (2 каскада) под кооперативную доску `1091×754 UU`.
- **Небо (`SkyLight`):** `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, интенсивность **`2.8`**, цвет `[0.60, 0.72, 0.98]`.

### 4.2 Таблица 6 точечных источников (локальный практический свет Marmoreal)
Все 5 практических очагов вынесены **строго за расширенную границу рамки (`|X| > 571.67` или `|Y| > 403.00`)**:

| № | ID источника | Уровень | Позиция `[X, Y, Z]` (UU) | Роль / физический носитель | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp` / `hz`) | Контроль границ и зон |
|---|---|---|---|---|---|---:|---:|---|---|
| **1** | `oregon-twilight-pool` | Профиль (`points`) | `at: [0, 0, 880]` | **Холодный** широкий сумеречный пул | `#CCE0FF` / `[0.80, 0.88, 1.0]` | **250** | **1600** | нет | Расширен под `1091×754 UU`, держит поле ярче периметра (`surround/map ≈ 0.62–0.70`) |
| **2** | `north-red-barn-yard-lamp` | `conceptPaste.lights` | `[-65, -495, 118]` | **Тёплый** дворовый прожектор красного амбара | `#FFB45C` | **56** | **420** | `0.05` / `4.3 Hz` | `Y=-495` (`92 UU` севернее рамки); освещает амбар, силосы и комбайн |
| **3** | `west-hay-truck-headlights` | `conceptPaste.lights` | `[-645, 35, 62]` | **Тёплый** свет фар грузовика-сеновоза | `#FFE29A` | **48** | **370** | `0.03` / `5.1 Hz` | `X=-645` (`73 UU` западнее рамки); высвечивает тюки сена и дорогу |
| **4** | `ne-saucer-abduction-beam` | `conceptPaste.lights` | `[510, -490, 195]` | **Изумрудный** луч тарелки НЛО над СВ полем | `#4DFF88` | **64** | **440** | `0.14` / `0.73 Hz` | `Y=-490` (`87 UU` севернее рамки); мотивирует зелёное свечение кукурузы без смещения оттенка `gray-dark` |
| **5** | `east-pylon-arc-lamp` | `conceptPaste.lights` | `[665, -40, 145]` | **Холодный** голубоватый разряд на опоре ЛЭП | `#9AD2FF` | **42** | **360** | `0.18` / `3.9 Hz` | `X=+665` (`93 UU` восточнее рамки); подсвечивает сталь ЛЭП и не желтит зону `orange` |
| **6** | `se-pumpkin-farm-lantern` | `conceptPaste.lights` | `[495, 455, 78]` | **Тёплый** керосиновый фонарь ЮВ фермы | `#FFA24A` | **44** | **340** | `0.07` / `4.7 Hz` | `Y=+455` (`52 UU` южнее рамки); локальное пятно на тыквах, не сжимает `orange↔yellow` |

*Проверка бюджета:* `1 + 5 = 6 ≤ 6`; `castShadows = false`; ни одна полурадиусная секция не совпадает с одной игровой зоной (`Jaccard < 0.5`).

### 4.3 Риг света миниатюр (`heroLight`, Channel 1, `litPedestal: false`)
- **`key`:** `lux: 8.0`, `colorSrgb: "#FFF2DE"`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.38`, `contactShadowLength: 0.1`.
- **`rim`:** `lux: 4.0` (`0.5× key`), `colorSrgb: "#B6D4FF"`, `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.72`.
- **Состояния:** `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04` (заморожено в `-Bench`), `defeatedMul: 0.0`, **`litPedestal: false`**.

### 4.4 Измеренный аудит цветового разделения зон (CIELAB `ΔE76 ≥ 23.2`)
Замеры медианных sRGB-цветов всех 10 зон непосредственно на `mcminnville-or.webp` выявили **два критических стыка** в юго-восточном кластере:

| Смежная пара зон | Измеренные sRGB на скетче | Исходный `ΔE76` | Статус риска | Компенсация в `mapGrade` и освещении |
|---|---|---:|---|---|
| **`orange ↔ brown`** | `#BC7649` vs `#884A32` | **20.48** | **ВЫСОКИЙ (`< 23.2`)** | `mapGrade`: `maskSaturation: 1.44`, `lift: 1.68`, `liftSaturation: 1.30`, `maskInverseTintLinear: [0.97, 1.01, 1.03]` разводит светлоту и тон до прогнозируемых **`~25.4`**; восточный свет ЛЭП — холодный (`#9AD2FF`), без янтарного смешивания! |
| **`orange ↔ yellow`** | `#BC7649` vs `#BD9C51` | **23.31** | **ПОГРАНИЧНЫЙ (`+0.11`)** | Тот же `mapGrade` поднимает пару до **`~28.2`**; ЮВ фонарь ограничен радиусом `340 UU` вне рамки (`Y=+455`). |
| `blue ↔ violet` | `#0E3F66` vs `#705E75` | **26.86** | Умеренный | Прохладный `oregon-twilight-pool` и `lift 1.68` удерживают `> 27`. |
| `gray ↔ pink` | `#949B95` vs `#966666` | **28.08** | Безопасен | Сохраняется фактура гальки/бетона внутри кругов. |
| `green-light ↔ green` | `#6F9447` vs `#216F4B` | **28.45** | Безопасен | Зелёный луч НЛО вынесен за СВ рамку (`Y=-490`), не достаёт до Ю-центра. |

---

## §5. Живое движение, внешние VFX (Niagara) и Ambience SFX

### 5.1 Внешние Niagara-эмиттеры (строго за рамкой `|X|>571.67` / `|Y|>403.00`, CPU + `warmupS`)
1. **`NS_Env_McMinnville_SaucerDust`** (СВ угол под тарелкой `martian-flying-saucer`, `≤ 32` частиц, `3/s`): медленно восходящие в изумрудном луче пылинки и мелкая соломенная труха (`reducedMotion: "off"`).
2. **`NS_Env_McMinnville_PylonSparksAndMoths`** (опора ЛЭП на В + дворовый фонарь красного амбара, `≤ 24` частиц, `2.5/s`): редкие короткие голубые электрические разряды у трансформатора ЛЭП и мелкие сумеречные мотыльки у лампы амбара.
3. **`NS_Env_McMinnville_TruckExhaust`** (западный грузовик-сеновоз, `≤ 16` частиц, `2/s`): тонкая полупрозрачная струйка светло-серого выхлопа с мягким растворением (`opacity ≤ 0.22`).

### 5.2 Шейдерная маска `AnimMask` (RGBA) и покачивание акторов
- **`R`:** синхронизированное мерцание дворовой лампы, окон дома и медленная пульсация иллюминаторов тарелки НЛО (`0.73 Гц`, размах `6–14%`).
- **`G`:** ветровая волна по рядам высокой кукурузы и кронам осенних дубов/сосен (`ampPx 0.45 @ 0.28 Гц`; в `-Bench` заморожено).
- **`B`:** слабая стелющаяся осенняя позёмка/дымка по южному и западному полям (`opacity 0.18`).
- **`A`:** маска области спавна восходящих частиц пыли под лучом НЛО.
- **Покачивание 3D-акторов:** колесо ветряка `vintage-farm-windmill` (медленное вращение `0.12 Гц`), лёгкий парящий дрейф тарелки `martian-flying-saucer` (`±2.2 UU` по Z, `±1.5°` крена @ `0.24 Гц`; при `reducedMotion: "freeze"` и `-Bench` фиксируется в базовой позе).

### 5.3 Ambience SFX (`02-audio-design.md` §4.8, шина `Ambience`, тоника **A**)
- **Стерео-подложка (`60–120 s` loop, `-38 LUFS`):** орегонские осенние сверчки + сухой шелест кукурузных листьев на ветру + едва слышный низкий вибрирующий гул ретро-тарелки на далеком горизонте (вырезан выше 6 кГц под музыку тоники A).
- **Точечные one-shots (`≤ 3`, `-30 ± 3 LUFS`, фиксированный pan):**
  1. Порыв ветра сквозь сухие стебли кукурузы (`15–35 s`, pan `-0.35`).
  2. Скрип стального ветряка или короткий треск изоляторов ЛЭП (`25–55 s`, pan `+0.55`).
  3. Далёкий крик амбарной совы / койота в долине (`75–150 s`, pan `-0.60`).
- **Запрещено:** громкие выстрелы, сирены и взрывы, перебивающие боевые SFX.

---

## §6. Полный комплект пропсов (40 пропсов — 100% паритет с `props.json` и `sourcing.json`)

Распределение: **P0 = 14**, **P1 = 19**, **P2 = 7** (итого **40 пропсов**: `reuse_existing: 3`, `free_direct: 26`, `free_kitbash: 6`, `blender_procedural: 3`, `custom_tripo: 2`).

| Key | Название (RU / EN) | Приоритет | Роль | Зона | Размеры `sizeM` (м) → `gameHeightUU` | Периметр | Tris max | Маршрут | Ключи ассетов (`sourcingKeys`) |
|---|---|---|---|---|---:|---|---:|---|---|
| `classic-red-gambrel-barn` | Красный амбар с ломаной крышей (*Classic red gambrel barn*) | P0 | hero | north farmland (gray/pink) | `9.5×13.0×8.2` → **246.0 UU** | `perimeter_north` | 14000 | `free_kitbash` | `sf_old_wooden_barn` |
| `corrugated-grain-silo-pair` | Парные зерновые силосы (*Corrugated grain silo pair*) | P0 | hero | north & center-west farms | `4.8×4.8×10.5` → **315.0 UU** | `perimeter_north` | 10000 | `free_direct` | `is_corrugated_grain_bin`, `is_silo_with_legs` |
| `green-quonset-barn` | Зелёный арочный ангар-амбар (*Green Quonset corrugated barn*) | P0 | hero | northeast farm (pink/gray-dark) | `8.5×12.0×5.2` → **156.0 UU** | `perimeter_north` | 10000 | `free_kitbash` | `is_quonset_hut_barn`, `is_arch_storage_barn` |
| `oregon-two-story-farmhouse` | Орегонский двухэтажный фермерский дом (*1950s Oregon two-story farmhouse*) | P0 | hero | north homestead | `9.0×10.5×7.6` → **228.0 UU** | `perimeter_north` | 16000 | `free_direct` | `is_farmhouse_porch` |
| `steel-transmission-pylon` | Стальная решётчатая опора ЛЭП (*Steel lattice transmission pylon*) | P0 | hero | east ridge (orange) | `4.2×4.2×14.0` → **420.0 UU** | `perimeter_east` | 12000 | `free_direct` | `is_transmission_tower_132kv` |
| `vintage-1950s-tractor` | Фермерский трактор 1950-х (*Vintage 1950s farm tractor*) | P0 | hero | farmland roads (nw/n/se) | `2.1×3.6×2.2` → **66.0 UU** | `perimeter_west` | 10000 | `free_kitbash` | `sf_vintage_tractor` |
| `flatbed-hay-farm-truck` | Фермерский грузовик с сеном (*1950s flatbed hay farm truck*) | P0 | animated | west hay field (blue) | `2.2×5.4×2.4` → **72.0 UU** | `perimeter_west` | 11000 | `free_kitbash` | `is_pickup_truck_open`, `is_grain_trailer_red` |
| `martian-flying-saucer` | Летающая тарелка пришельцев 1950-х (*1950s Martian flying saucer*) | P0 | animated | northeast sky (gray-dark) | `6.5×6.5×2.4` → **72.0 UU** | `perimeter_northeast` | 8000 | `custom_tripo` | `custom_martian_flying_saucer` |
| `cornfield-stalk-clump` | Кластер высоких кукурузных стеблей (*Tall cornfield stalk cluster*) | P0 | animated | all crop-field perimeters | `2.8×2.8×2.3` → **69.0 UU** | `perimeter_all` | 4500 | `blender_procedural` | `proc_cornfield_rows`, `reuse_ph_grass_medium_02` |
| `stacked-straw-hay-bales` | Штабель прямоугольных тюков сена (*Stacked rectangular straw hay bales*) | P0 | dressing | west & southeast fields | `1.8×1.4×1.1` → **33.0 UU** | `perimeter_west` | 3500 | `free_direct` | `sf_rustic_hay_bales`, `is_arch_storage_barn` |
| `post-and-rail-farm-fence` | Фермерская жердевая изгородь (*Split post-and-rail farm fence*) | P0 | backdrop | road borders & pastures | `3.6×0.25×1.2` → **36.0 UU** | `perimeter_all` | 2200 | `free_direct` | `is_post_and_rail_fence` |
| `rural-water-tower` | Сельская водонапорная башня (*Rural steel water tower*) | P0 | backdrop | north skyline | `5.5×5.5×13.5` → **405.0 UU** | `perimeter_north` | 10000 | `free_direct` | `is_water_tower` |
| `combine-harvester-unit` | Зерноуборочный комбайн (*Mid-century grain combine harvester*) | P0 | hero | north farmyard (gray) | `3.6×6.2×3.3` → **99.0 UU** | `perimeter_north` | 12000 | `free_kitbash` | `is_combine_harvester` |
| `farm-yard-pole-lamp` | Дворовый фонарь на столбе (*Farmyard timber pole yard lamp*) | P0 | animated | north barn yard | `0.7×0.7×5.2` → **156.0 UU** | `perimeter_north` | 3000 | `free_direct` | `ph_street_lamp_02` |
| `vintage-farm-windmill` | Стальной фермерский ветряк (*1950s steel lattice farm windmill*) | P1 | animated | northwest/west pasture | `2.8×2.8×10.5` → **315.0 UU** | `perimeter_west` | 7500 | `blender_procedural` | `proc_farm_windmill` |
| `wooden-utility-shed` | Деревянный хозсарай (*Weathered wooden farm utility shed*) | P1 | backdrop | north & southwest yards | `3.5×4.5×3.2` → **96.0 UU** | `perimeter_north` | 6000 | `free_direct` | `sf_old_wooden_shed` |
| `chicken-coop-run` | Курятник с проволочным загоном (*Timber chicken coop with wire run*) | P1 | dressing | north homestead yard | `2.4×3.6×1.8` → **54.0 UU** | `perimeter_north` | 4500 | `free_direct` | `is_chicken_coop` |
| `horizontal-fuel-storage-tank` | Горизонтальная цистерна ГСМ (*Horizontal farm fuel storage tank*) | P1 | dressing | north red barn apron | `1.6×3.2×2.0` → **60.0 UU** | `perimeter_north` | 4000 | `free_kitbash` | `ph_propane_tank` |
| `tandem-grain-trailer` | Двухосный зерновой прицеп (*Tandem-axle grain trailer*) | P1 | dressing | west & north farmyards | `2.3×4.8×2.2` → **66.0 UU** | `perimeter_west` | 6500 | `free_direct` | `is_grain_trailer_red` |
| `hay-baler-implement` | Пресс-подборщик сена (*Vintage square hay baler*) | P1 | dressing | west hay field | `2.4×4.4×1.8` → **54.0 UU** | `perimeter_west` | 7000 | `free_direct` | `is_hay_baler` |
| `galvanized-oil-drum` | Ржавые топливные бочки (*Rusted steel oil drums*) | P1 | dressing | north & east yards | `0.6×0.6×0.9` → **27.0 UU** | `perimeter_east` | 2000 | `free_direct` | `ph_barrel_01` |
| `autumn-oak-windbreak-tree` | Осенние дубы лесополосы (*Oregon autumn oak windbreak tree*) | P1 | animated | farm windbreaks (nw/ne/e) | `5.5×5.5×8.0` → **240.0 UU** | `perimeter_north` | 45000 | `free_direct` | `ph_island_tree_01`, `reuse_fab_ai_allowed_vfx_foliage` |
| `dry-pine-shelterbelt-tree` | Орегонская дугласова сосна (*Pacific Northwest Douglas fir pine*) | P1 | animated | north horizon shelterbelt | `4.2×4.2×11.0` → **330.0 UU** | `perimeter_north` | 45000 | `free_direct` | `ph_pine_tree_01` |
| `pumpkin-patch-cluster` | Грядка осенних тыкв (*Harvest pumpkin patch cluster*) | P1 | dressing | southeast patch (yellow) | `1.8×1.8×0.45` → **13.5 UU** | `perimeter_south_near` | 3000 | `free_direct` | `is_pumpkin` |
| `wooden-apple-orchard-crates` | Ящики с урожаем и яблоками (*Wooden orchard harvest crates*) | P1 | dressing | southeast patch (yellow) | `1.1×0.9×0.55` → **16.5 UU** | `perimeter_south_near` | 2500 | `reuse_existing` | `reuse_ph_wooden_crate_02`, `is_crate_of_apples` |
| `power-line-wooden-pole` | Деревянный столб ЛЭП (*Rural wooden utility power pole*) | P1 | backdrop | north & east road verge | `1.6×0.6×9.2` → **276.0 UU** | `perimeter_east` | 4000 | `free_direct` | `ph_electricity_poles` |
| `pole-mounted-transformer` | Столбовой трансформатор (*Pole-mounted distribution transformer*) | P1 | dressing | east utility pole | `0.7×0.7×1.1` → **33.0 UU** | `perimeter_east` | 3000 | `free_direct` | `is_pole_transformer` |
| `rural-curbside-mailbox` | Сельский почтовый ящик США (*1950s US rural curbside mailbox*) | P1 | dressing | west & south roadside | `0.35×0.65×1.2` → **36.0 UU** | `perimeter_west` | 1800 | `free_direct` | `is_curbside_mailbox` |
| `barn-sliding-door-module` | Откатные ворота амбара (*Sliding timber barn door*) | P1 | dressing | north barn facade | `2.6×0.2×3.0` → **90.0 UU** | `perimeter_north` | 2500 | `free_direct` | `is_barn_sliding_door` |
| `wooden-farm-wheelbarrow` | Деревянная фермерская тачка (*Traditional wooden farm wheelbarrow*) | P1 | dressing | north & southeast yards | `0.75×1.45×0.72` → **21.6 UU** | `perimeter_south_near` | 3000 | `free_direct` | `is_wooden_wheelbarrow` |
| `rusty-tractor-tire-pile` | Стопка старых тракторных шин (*Muddy tractor tire stack*) | P1 | dressing | west & south edges | `1.2×1.2×0.6` → **18.0 UU** | `perimeter_south_near` | 2200 | `free_direct` | `ph_old_tyre` |
| `stacked-felled-logs` | Штабель спиленных брёвен (*Stacked felled timber logs*) | P1 | dressing | far-west roadside (blue/violet) | `2.8×1.4×0.75` → **22.5 UU** | `perimeter_west` | 3000 | `reuse_existing` | `reuse_ph_dead_tree_trunk` |
| `dirt-road-rut-and-crop-scorch-decal` | Декали колей и выжженных кругов (*Dirt ruts and crop-scorch decals*) | P1 | dressing | all perimeter aprons | `4.5×4.5×0.05` → **1.5 UU** | `perimeter_south_near` | 1200 | `blender_procedural` | `proc_dirt_scorch_decals`, `reuse_ph_rock_07` |
| `vintage-farm-lantern` | Фермерский керосиновый фонарь (*Vintage kerosene farm lantern*) | P2 | animated | southeast farm corner | `0.25×0.25×0.42` → **12.6 UU** | `perimeter_southeast` | 2200 | `free_direct` | `ph_lantern_01` |
| `wooden-water-barrel` | Деревянная бочка для дождевой воды (*Wooden rain water barrel*) | P2 | dressing | north barn eaves | `0.68×0.68×0.92` → **27.6 UU** | `perimeter_north` | 2200 | `reuse_existing` | `reuse_ph_wooden_barrels_01` |
| `wooden-ladder-barn` | Приставная лестница амбара (*Weathered wooden barn ladder*) | P2 | dressing | north red barn | `0.55×0.2×3.6` → **108.0 UU** | `perimeter_north` | 1600 | `free_direct` | `ph_wooden_ladder` |
| `rusted-wheel-rim-scrap` | Ржавые колёсные диски (*Rusted farm wheel rim scrap*) | P2 | dressing | west & south edges | `0.65×0.65×0.28` → **8.4 UU** | `perimeter_south_near` | 1800 | `free_direct` | `ph_rusted_wheel_rim_01` |
| `galvanized-watering-can` | Оцинкованная садовая лейка (*Galvanized steel watering can*) | P2 | dressing | north farmhouse porch | `0.28×0.52×0.36` → **10.8 UU** | `perimeter_north` | 1600 | `free_direct` | `ph_watering_can` |
| `farm-gas-jerrycan` | Канистра для топлива (*Weathered metal fuel jerrycan*) | P2 | dressing | north & west yards | `0.22×0.36×0.48` → **14.4 UU** | `perimeter_west` | 1500 | `free_direct` | `ph_metal_jerrycan` |
| `crop-circle-alien-pylon-beacon` | Инопланетный маяк-зонд поля (*1950s alien field pylon beacon*) | P2 | animated | northeast alien field | `0.75×0.75×1.55` → **46.5 UU** | `perimeter_northeast` | 4000 | `custom_tripo` | `custom_alien_field_beacon` |

---

## §7. Каталог бесплатных реалистичных 3D-ассетов и PBR-текстур

> **Контроль NoAI и верификация:** Все модели Poly Haven (`CC0-1.0`), Innerscene (`CC0-1.0`), AmbientCG (`CC0-1.0`) и Sketchfab (`CC BY 4.0`, `isDownloadable=true`, точный 32-символьный UID, проверенный массив `tags` без `noai`/`stylized`/`cartoon`/`toy`/`lowpoly`) верифицированы через живые API `2026-12-04`.
> **Обязательный шлюз перед скачиванием Sketchfab (`sketchfabPreImportGate`):** непосредственно перед загрузкой любого из 4 листингов Sketchfab повторно проверить массив `tags` в `api.sketchfab.com/v3/models/<uid>` на отсутствие `noai`; при смене лицензии заменять на указанный CC0-резерв (Innerscene/Poly Haven).

| Ключ (`key`) | Источник / Библиотека | Название и автор | Лицензия / NoAI | Целевые пропсы | Примечания по PBR и доработке |
|---|---|---|---|---|---|
| `reuse_ph_wooden_barrels_01` | polyhaven | [Wooden Barrels 01](https://polyhaven.com/a/wooden_barrels_01) — James Ray Cock | CC0-1.0 (aiAllowed=true) | `wooden-water-barrel` | Уже учтён в CREDITS-fab.md (Poly Haven CC0). Покрыть матовым состаренным дубом Planks023A и ржавыми обручами Metal009 у северного амбара. |
| `reuse_ph_wooden_crate_02` | polyhaven | [Wooden Crate 02](https://polyhaven.com/a/wooden_crate_02) — James Ray Cock, Jurita Burger | CC0-1.0 (aiAllowed=true) | `wooden-apple-orchard-crates` | Уже в mapkit_polyhaven.json и Soho Review-28 (1388 tris). Использовать в штабелях у ЮВ тыквенной делянки и амбаров. |
| `reuse_ph_dead_tree_trunk` | polyhaven | [Dead Tree Trunk](https://polyhaven.com/a/dead_tree_trunk) — Rob Tuytel | CC0-1.0 (aiAllowed=true) | `stacked-felled-logs` | Уже в CREDITS-fab.md / MapKitLibrary. Уложить штабелем у западной кромки дороги рядом с сеновозом. |
| `reuse_ph_grass_medium_02` | polyhaven | [Grass Medium 02](https://polyhaven.com/a/grass_medium_02) — Rico Cilliers | CC0-1.0 (aiAllowed=true) | `cornfield-stalk-clump` | Уже в mapkit_polyhaven.json. Сухой подлесок и сорняки по кромке кукурузных полей (тонировка в осеннюю охру/тёмную зелень). |
| `reuse_ph_rock_07` | polyhaven | [Rock 07](https://polyhaven.com/a/rock_07) — Jenelle van Heerden | CC0-1.0 (aiAllowed=true) | `dirt-road-rut-and-crop-scorch-decal` | Уже в CREDITS-fab.md. Мелкие полевые камни вдоль обочин грунтовых дорог и каменных межей. |
| `reuse_fab_ai_allowed_vfx_foliage` | fab-free-installed | [Installed AI-Allowed Fab Packs (FreeParticle_SoftTofu, Fantasy_Forest)](https://www.fab.com/listings/183732bc-c2fb-465c-9453-f70a1ce7ba2c) — SoftTofuVFX / Gairisa | CC BY 4.0 / Fab Personal (aiAllowed=true) (aiAllowed=true) | `autumn-oak-windbreak-tree` | FreeParticle_SoftTofu (CC BY 4.0) питает Niagara-частицы пыли/искр (NS_Sparkling_Noise); листва деревьев перекрашена в осеннюю охру/медь Орегона, NoAI-паки исключены. |
| `sf_old_wooden_barn` | sketchfab | [Old wooden barn](https://sketchfab.com/3d-models/4887c7e3de244a9db3eb5b4974418b1b) — Elizabeth Watts (@mitin41401) | CC BY 4.0 (aiAllowed=true) | `classic-red-gambrel-barn` | Децимация до <=14k tris; перекраска обшивки в выцветший американский амбарный красный (oxide red #6B2A22, roughness 0.78–0.90) с белой обводкой фронтонов по скетчу. |
| `sf_old_wooden_shed` | sketchfab | [Old Wooden Shed](https://sketchfab.com/3d-models/761c0879b18041e1a42bc10de88d2228) — donnichols (@donnichols) | CC BY 4.0 (aiAllowed=true) | `wooden-utility-shed` | Децимация до <=6k tris; хозяйственный сарай у северной и центральной фермы; добавить потёртую шиферную/жестяную крышу. |
| `sf_vintage_tractor` | sketchfab | [Scrap Vintage Tractor](https://sketchfab.com/3d-models/e6bf1c015dc04c94a146c019efddbad4) — fantasticmrcox (@fantasticmrcox) | CC BY 4.0 (aiAllowed=true) | `vintage-1950s-tractor` | Ретопо/децимация с 162k до <=10k tris в Blender (UM_FBX_v1); 3 MI-варианта покраски по скетчу (зелёный у СЗ, оранжевый у центра, красный у ЮВ) + эмиссивные жёлтые фары. |
| `sf_rustic_hay_bales` | sketchfab | [Golden Harvest – Rustic Hay Bales](https://sketchfab.com/3d-models/7436214250ae43cc92cc8fc6b8a71089) — mana5677 (@mana5677) | CC BY 4.0 (aiAllowed=true) | `stacked-straw-hay-bales` | Децимация до <=3.5k tris; прямоугольные тюки сена с верёвочной обвязкой на западном скошенном поле и в кузове грузовика. |
| `is_farmhouse_porch` | innerscene | [Two-Storey Farmhouse with Wraparound Porch and Metal Roof](https://www.innerscene.com/tools/library/3d-parts/two-storey-farmhouse-with-wraparound-porch-and-metal-roof-e7674089) — Innerscene | CC0-1.0 (aiAllowed=true) | `oregon-two-story-farmhouse` | Американский двухэтажный фермерский дом 1950-х с верандой и металлической крышей; назначить состаренный белый сайдинг WoodSiding005 и мягкое тёплое свечение окон. |
| `is_corrugated_grain_bin` | innerscene | [Corrugated Grain Bin 10 m with Roof Ladder and Catwalk](https://www.innerscene.com/tools/library/3d-parts/corrugated-grain-bin-10-m-with-roof-ladder-and-catwalk-gener-235a1392) — Innerscene | CC0-1.0 (aiAllowed=true) | `corrugated-grain-silo-pair` | Оцинкованный зерновой силос с кровельной лестницей; парная постановка у северного и центрально-западного амбаров (перетекстурировать в CorrugatedSteel007A). |
| `is_silo_with_legs` | innerscene | [Silo with Legs](https://www.innerscene.com/tools/library/3d-parts/silo-with-legs-a52efa8a) — Innerscene | CC0-1.0 (aiAllowed=true) | `corrugated-grain-silo-pair` | Малый бункерный силос на опорах для разнообразия силуэтов на северном и северо-восточном флангах. |
| `is_quonset_hut_barn` | innerscene | [Quonset Hut 9 X 15 M Semicircular](https://www.innerscene.com/tools/library/3d-parts/quonset-hut-9-x-15-m-semicircular-1f162905) — Innerscene | CC0-1.0 (aiAllowed=true) | `green-quonset-barn` | Арочный ангар-амбар (Quonset) для северо-восточной зелёной постройки со скетча; темно-зелёная выцветшая эмаль с ржавыми швами. |
| `is_arch_storage_barn` | innerscene | [Arch Storage Barn 15 X 30 M Open Ends With Round Bales](https://www.innerscene.com/tools/library/3d-parts/arch-storage-barn-15-x-30-m-open-ends-with-round-bales-d5044896) — Innerscene | CC0-1.0 (aiAllowed=true) | `green-quonset-barn`, `stacked-straw-hay-bales` | Донор арочного навеса и рулонов сена для дальнего северного периметра. |
| `is_transmission_tower_132kv` | innerscene | [Transmission Tower 132 Kv Double Circuit Lattice Generic](https://www.innerscene.com/tools/library/3d-parts/transmission-tower-132-kv-double-circuit-lattice-generic-ff9f7ca0) — Innerscene | CC0-1.0 (aiAllowed=true) | `steel-transmission-pylon` | Точная решётчатая стальная опора ЛЭП с восточного края скетча; текстура окисленной гальванизированной стали + керамические изоляторы. |
| `is_pickup_truck_open` | innerscene | [Crew Cab Pickup With Open Bed](https://www.innerscene.com/tools/library/3d-parts/crew-cab-pickup-with-open-bed-4f02e0cc) — Innerscene | CC0-1.0 (aiAllowed=true) | `flatbed-hay-farm-truck` | Китбаш с деревянными бортами и тюками сена в кузове под сине-бирюзовый фермерский грузовик 1950-х с западного края скетча. |
| `is_grain_trailer_red` | innerscene | [Grain Trailer Tandem Axle Generic Red](https://www.innerscene.com/tools/library/3d-parts/grain-trailer-tandem-axle-generic-red-0cf01dfe) — Innerscene | CC0-1.0 (aiAllowed=true) | `tandem-grain-trailer`, `flatbed-hay-farm-truck` | Двухосный фермерский прицеп; состарить краску, загрузить тюками сена за трактором/грузовиком. |
| `is_combine_harvester` | innerscene | [Combine Harvester With 9 M Grain Header Unloading Auger Out ](https://www.innerscene.com/tools/library/3d-parts/combine-harvester-with-9-m-grain-header-unloading-auger-out--44adc0e5) — Innerscene | CC0-1.0 (aiAllowed=true) | `combine-harvester-unit` | Оранжево-красный комбайн у северного зернового силоса (подгонка пропорций и покраски под ретро-силуэт 1950-х). |
| `is_hay_baler` | innerscene | [Large Square Baler With A Bale On The Chute Generic Red](https://www.innerscene.com/tools/library/3d-parts/large-square-baler-with-a-bale-on-the-chute-generic-red-d45f4563) — Innerscene | CC0-1.0 (aiAllowed=true) | `hay-baler-implement` | Пресс-подборщик с выходящим тюком сена на западной скошенной полосе. |
| `is_post_and_rail_fence` | innerscene | [Post And Rail Fence 1 2 M Three Rails 3 Panel Run With Posts](https://www.innerscene.com/tools/library/3d-parts/post-and-rail-fence-1-2-m-three-rails-3-panel-run-with-posts-cf152133) — Innerscene | CC0-1.0 (aiAllowed=true) | `post-and-rail-farm-fence` | Трёхжердевая фермерская изгородь по границам пастбищ и дорог (состаренная серо-коричневая древесина, roughness 0.84). |
| `is_water_tower` | innerscene | [Water Tower](https://www.innerscene.com/tools/library/3d-parts/water-tower-f497060c) — Innerscene | CC0-1.0 (aiAllowed=true) | `rural-water-tower` | Высокая водонапорная башня дальнего северного горизонта (доминанта силуэта вне зоны перекрытия клеток). |
| `is_chicken_coop` | innerscene | [Chicken Coop With Nest Boxes And Fenced Run](https://www.innerscene.com/tools/library/3d-parts/chicken-coop-with-nest-boxes-and-fenced-run-6478f088) — Innerscene | CC0-1.0 (aiAllowed=true) | `chicken-coop-run` | Курятник с выгулом рядом с северным фермерским домом — аутентичная деталь 1950-х. |
| `is_pumpkin` | innerscene | [Pumpkin](https://www.innerscene.com/tools/library/3d-parts/pumpkin-11add5f5) — Innerscene | CC0-1.0 (aiAllowed=true) | `pumpkin-patch-cluster` | Реалистичная тыква; сгруппировать по 5–8 штук с сухими плетями для ЮВ тыквенной делянки на скетче. |
| `is_crate_of_apples` | innerscene | [Crate Of Apples](https://www.innerscene.com/tools/library/3d-parts/crate-of-apples-ba92c836) — Innerscene | CC0-1.0 (aiAllowed=true) | `wooden-apple-orchard-crates` | Фермерские ящики с урожаем долины Уилламетт (Орегон) для ЮВ площадки. |
| `is_curbside_mailbox` | innerscene | [Us Curbside Mailbox](https://www.innerscene.com/tools/library/3d-parts/us-curbside-mailbox-8cdda551) — Innerscene | CC0-1.0 (aiAllowed=true) | `rural-curbside-mailbox` | Классический американский сельский почтовый ящик на деревянном столбе у грунтового съезда. |
| `is_barn_sliding_door` | innerscene | [Barn Sliding Barn Door](https://www.innerscene.com/tools/library/3d-parts/barn-sliding-barn-door-58976f94) — Innerscene | CC0-1.0 (aiAllowed=true) | `barn-sliding-door-module` | Откатные амбарные ворота с кованым рельсом (приоткрыты, чтобы выпускать тёплый свет из амбара). |
| `is_wooden_wheelbarrow` | innerscene | [Traditional Wooden Wheelbarrow](https://www.innerscene.com/tools/library/3d-parts/traditional-wooden-wheelbarrow-b450aab3) — Innerscene | CC0-1.0 (aiAllowed=true) | `wooden-farm-wheelbarrow` | Деревянная садово-фермерская тачка у хозпостройки и тыквенной грядки. |
| `is_pole_transformer` | innerscene | [Pole Mounted Distribution Transformer](https://www.innerscene.com/tools/library/3d-parts/pole-mounted-distribution-transformer-7ef8a644) — Innerscene | CC0-1.0 (aiAllowed=true) | `pole-mounted-transformer` | Столбовой трансформатор на деревянных опорах ЛЭП (якорь для искрящих разрядов от НЛО). |
| `ph_electricity_poles` | polyhaven | [Modular Electricity Poles](https://polyhaven.com/a/modular_electricity_poles) — James Ray Cock | CC0-1.0 (aiAllowed=true) | `power-line-wooden-pole` | Деревянные столбы сельской линии электропередач с провисшими проводами по северной и восточной обочинам. |
| `ph_street_lamp_02` | polyhaven | [Street Lamp 02](https://polyhaven.com/a/street_lamp_02) — Josh Dean | CC0-1.0 (aiAllowed=true) | `farm-yard-pole-lamp` | Дворовый прожектор на столбе у красного амбара (физический носитель источника north-red-barn-yard-lamp). |
| `ph_barrel_01` | polyhaven | [Barrel_01](https://polyhaven.com/a/Barrel_01) — Jorge Camacho | CC0-1.0 (aiAllowed=true) | `galvanized-oil-drum` | Ржавые 200-литровые топливные бочки у тракторов и навесов. |
| `ph_propane_tank` | polyhaven | [Propane Tank](https://polyhaven.com/a/propane_tank) — Slinc | CC0-1.0 (aiAllowed=true) | `horizontal-fuel-storage-tank` | Китбаш с металлической рамой в горизонтальную фермерскую цистерну ГСМ, видимую прямо рядом с красным амбаром на скетче. |
| `ph_island_tree_01` | polyhaven | [Island Tree 01](https://polyhaven.com/a/island_tree_01) — Rob Tuytel, Rico Cilliers | CC0-1.0 (aiAllowed=true) | `autumn-oak-windbreak-tree` | Орегонские листопадные деревья лесополос (перекраска листвы в сдержанную осеннюю охру, ржавчину и оливково-зелёный по скетчу). |
| `ph_pine_tree_01` | polyhaven | [Pine Tree 01](https://polyhaven.com/a/pine_tree_01) — Rob Tuytel, Rico Cilliers | CC0-1.0 (aiAllowed=true) | `dry-pine-shelterbelt-tree` | Высокие дугласовы пихты/сосны Тихоокеанского Северо-Запада (Орегон) для северного и северо-западного силуэта. |
| `ph_old_tyre` | polyhaven | [Old Tyre](https://polyhaven.com/a/old_tyre) — MP | CC0-1.0 (aiAllowed=true) | `rusty-tractor-tire-pile` | Стопки старых тракторных и грузовых шин в засохшей грязи у сарая. |
| `ph_rusted_wheel_rim_01` | polyhaven | [Rusted Wheel Rim 01](https://polyhaven.com/a/rusted_wheel_rim_01) — John Hutcheson | CC0-1.0 (aiAllowed=true) | `rusted-wheel-rim-scrap` | Ржавые колёсные диски и металлолом у амбарной стенки. |
| `ph_lantern_01` | polyhaven | [Lantern 01](https://polyhaven.com/a/Lantern_01) — Rajil Jose Macatangay | CC0-1.0 (aiAllowed=true) | `vintage-farm-lantern` | Керосиновый фонарь на столбе крыльца и у ЮВ тыквенной площадки (носитель se-pumpkin-farm-lantern). |
| `ph_wooden_ladder` | polyhaven | [Wooden Ladder](https://polyhaven.com/a/wooden_ladder) — Miroslav Turura | CC0-1.0 (aiAllowed=true) | `wooden-ladder-barn` | Приставная деревянная лестница на стене красного амбара. |
| `ph_watering_can` | polyhaven | [Watering Can Metal 01](https://polyhaven.com/a/watering_can_metal_01) — Charles Nderitu | CC0-1.0 (aiAllowed=true) | `galvanized-watering-can` | Оцинкованная садовая лейка на крыльце фермерского дома. |
| `ph_metal_jerrycan` | polyhaven | [Metal Jerrycan](https://polyhaven.com/a/metal_jerrycan) — Sean Buckley | CC0-1.0 (aiAllowed=true) | `farm-gas-jerrycan` | Металлические канистры с бензином у трактора и топливного бака. |
| `proc_cornfield_rows` | Blender 5.x Procedural | Modular 1950s Tall Cornfield Stalk Clumps & Flattened Crop-Circle Edge Strips | Internal CC0 PBR | `cornfield-stalk-clump` | Кластеры высоких кукурузных стеблей с початками и сухими листьями по периметру рамки (внутри поля кукуруза и все 8 пронумерованных полей 1–8 остаются на 4K плите без перекрытия клеток). Слегка примятые по спирали края стеблей возле СВ кругов. |
| `proc_farm_windmill` | Blender 5.x Procedural | 1950s American Aermotor-Style Steel Lattice Farm Windmill | Internal CC0 PBR | `vintage-farm-windmill` | Классический американский 4-опорный стальной ветряк с 18-лопастным колесом и флюгером; лопасть выведена отдельным подмешем для плавного вращения (0.12 Гц, заморожено в -Bench). |
| `proc_dirt_scorch_decals` | Blender 5.x Procedural | DBuffer Tractor Tire Ruts, Straw Scatter & Radioactive Crop-Circle Scorch Decals | Internal CC0 PBR | `dirt-road-rut-and-crop-scorch-decal` | Наземные декали колей грузовика, рассыпанной соломы и слабо светящейся выжженной почвы на периметре (высота 0 UU — безопасны для Южной полосы <=25 UU). |
| `custom_martian_flying_saucer` | Custom / Tripo3D | 1950s Trent-Photo Brushed-Aluminum Martian Flying Saucer | Project Original | `martian-flying-saucer` | Главный иконический образ McMinnville, OR (историческое фото Пола Трента 1950 года + злодей Martian Invader): клёпаная матово-алюминиевая летающая тарелка 1950-х с куполом, швами панелей, нижними эмиссивными иллюминаторами и лёгким креном 12° над СВ кукурузным полем. |
| `custom_alien_field_beacon` | Custom / Tripo3D | 1950s Retro-Sci-Fi Martian Invader Field Pylon Beacon | Project Original | `crop-circle-alien-pylon-beacon` | Сюжетная отсылка к кооперативной механике Alien Fields: воткнутый в выжженную землю СВ-периметра ретро-футуристичный треногий зонд-маяк пришельцев из потемневшей латуни, стали и стеклянной колбы со слабым изумрудным свечением. |

---

## §8. Черновик `S08ArtBoardProfiles.json` и чеклист приёмки QA

### 8.1 Черновик профиля освещения и доски (`S08ArtBoardProfiles.json`)
```json
{
  "lightProfile": {
    "mcminnville-dusk": {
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
        "intensity": 3.8,
        "colorLinear": [
          0.66,
          0.75,
          0.96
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
        "intensity": 2.8,
        "colorLinear": [
          0.6,
          0.72,
          0.98
        ]
      },
      "fog": {
        "colorLinear": [
          0.16,
          0.22,
          0.34
        ],
        "density": 0.26,
        "heightFalloff": 0.22,
        "heightZ": -320,
        "startDistanceUU": 3700,
        "endDistanceUU": 7400,
        "maxOpacity": 0.72
      },
      "mapGrade": {
        "nightEV": -0.25,
        "nightSaturation": 0.84,
        "lift": 1.68,
        "nightTintLinear": [
          0.99,
          1.0,
          1.02
        ],
        "maskSaturation": 1.44,
        "liftSaturation": 1.3,
        "maskInverseTintLinear": [
          0.97,
          1.01,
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
          "lux": 8.0,
          "colorSrgb": "#FFF2DE",
          "innerConeDeg": 22,
          "outerConeDeg": 32,
          "heightMul": 2.5,
          "azimuthDeg": 60,
          "elevationDeg": 42,
          "radiusMul": 2.2,
          "specularScale": 0.38,
          "contactShadowLength": 0.1
        },
        "rim": {
          "lux": 4.0,
          "colorSrgb": "#B6D4FF",
          "innerConeDeg": 16,
          "outerConeDeg": 30,
          "heightMul": 1.0,
          "azimuthDeg": 165,
          "elevationDeg": 22,
          "radiusMul": 2.0,
          "specularScale": 0.72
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
          "name": "oregon-twilight-pool",
          "role": "cool",
          "at": [
            0.0,
            0.0,
            880
          ],
          "intensity": 250,
          "radiusUU": 1600,
          "colorLinear": [
            0.8,
            0.88,
            1.0
          ]
        }
      ]
    }
  },
  "board": {
    "id": "mcminnville-or-original",
    "surface": "map-image",
    "srcSize": [
      1637,
      1131
    ],
    "uuPerPx": 0.6666667,
    "k1DistanceMul": 1.25,
    "lightProfile": "mcminnville-dusk",
    "mapFrame": {
      "kit": "frame-002-lg",
      "frameUU": 24
    },
    "expect": {
      "spaces": 42,
      "zones": 10,
      "coopMode": "martian-invader-alien-fields"
    },
    "conceptPaste": {
      "default": "on",
      "mode": "paste",
      "fallbackMode": "lit3d",
      "lights": [
        {
          "name": "north-red-barn-yard-lamp",
          "posUU": [
            -65,
            -495,
            118
          ],
          "colorSrgb": "#FFB45C",
          "intensity": 56,
          "radiusUU": 420,
          "flickerAmp": 0.05,
          "flickerHz": 4.3
        },
        {
          "name": "west-hay-truck-headlights",
          "posUU": [
            -645,
            35,
            62
          ],
          "colorSrgb": "#FFE29A",
          "intensity": 48,
          "radiusUU": 370,
          "flickerAmp": 0.03,
          "flickerHz": 5.1
        },
        {
          "name": "ne-saucer-abduction-beam",
          "posUU": [
            510,
            -490,
            195
          ],
          "colorSrgb": "#4DFF88",
          "intensity": 64,
          "radiusUU": 440,
          "flickerAmp": 0.14,
          "flickerHz": 0.73
        },
        {
          "name": "east-pylon-arc-lamp",
          "posUU": [
            665,
            -40,
            145
          ],
          "colorSrgb": "#9AD2FF",
          "intensity": 42,
          "radiusUU": 360,
          "flickerAmp": 0.18,
          "flickerHz": 3.9
        },
        {
          "name": "se-pumpkin-farm-lantern",
          "posUU": [
            495,
            455,
            78
          ],
          "colorSrgb": "#FFA24A",
          "intensity": 44,
          "radiusUU": 340,
          "flickerAmp": 0.07,
          "flickerHz": 4.7
        }
      ]
    }
  }
}
```

### 8.2 Чеклист приёмки (`layout_check.py` + `-Bench` K1 / K2×1.6 / K2×2.5)
- [ ] **Плита 4K (`T_McMinnvilleOR_Map_BC_4K`):** логотип *UNMATCHED ADVENTURES* в ЮЗ углу закрашен (inpaint), `srcSize = [1637, 1131]`, `uuPerPx = 2/3` (`1091.333 × 754 UU`), `GameMask_4K` с `+6 px` гало.
- [ ] **Рамка и поднос `T2-LG`:** `ASSET-MAP-FRAME-002-LG` (`|X|≤569.67, |Y|≤401.00`), ни один 3D-проп и Niagara-эмиттер не попадает в `|X|≤571.67, |Y|≤403.00`.
- [ ] **Южная ближняя полоса:** все объекты в `Y > 401.0, |X| < 569.67` строго `≤ 25 UU`; зазор от любого OBB до каждого из 42 кругов `≥ 4 px` на `K1 (3056 UU)` и всех зумах `300..3762 UU`.
- [ ] **Свет и тени:** `1` направленный ключ `[-55, 30, 0]` (`CSM 4600 UU`, тени не касаются кругов) + ровно `6` точечных без теней; `EV100 = 2.05`; `heroLight.litPedestal = false`.
- [ ] **Ворота качества `T1–T5 / D1–D6 / G5 / G8`:** минимальный смежный `ΔE76` (`orange↔brown`, `orange↔yellow`) **`≥ 23.2`**; клиппинг `D3 ≤ 0.5%`; `D4edge ≥ 1.15`; `K1 GPU ≤ 2.60 ms` (`paste`), суммарный бюджет треугольников окружения `≤ 450k`, 60 FPS (`p95 ≤ 16.7 ms`).
