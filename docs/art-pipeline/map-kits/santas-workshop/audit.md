# Визуальный аудит и производственный чертёж карты: Santa's Workshop (Мастерская Санты)

> **Статус документа:** Полный производственный чертёж (версия `2026-12-04`) по эталону **Marmoreal (ENV-U16)** и **Baskerville Manor `lit3d`**.
> **Связанные манифесты:** [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`, 39 пропсов), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`).
> **Референсный скетч (ENV-U3, в git не идёт):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/MULl6nP0_CVr8NMvNxT9y.avif` (конвертирован и визуально инспектирован локально через `santas-workshop.png`, `1337×866 px`).
> **Целевая планка реализма (СТРОГО БЕЗ ПЛАСТИКОВОГО РОЖДЕСТВА):** Тактильная реалистичная ремесленная скандинавская PBR-диорама (**tactile realistic artisanal Nordic timber, brick, brass & snow diorama**): тёсаные хвойные балки, тёплый закопчённый красный кирпич очага, промасленные дубовые верстаки, настоящие столярные рубанки/пилы и токарный станок, ковано-латунный брезентовый конвейер, крафт-бумага и натуральный лён с пеньковой бечёвкой, дубовая катапульта и заснеженные норвежские ели под тихим северным сиянием. Мультяшные леденцы, блестящая мишура и глянцевый пластик **категорически исключены**.

---

## §1. Локация, визуальный разбор скетча и официальные механики

### 1.1 Идентификация карты и нарративный контекст
- **Slug / Scraped ID:** `santas-workshop` / `scrapedId: 28` (`420 × 275 mm`, `sizeClass: md`).
- **Набор (Set):** *Battle of Legends, Volume Three*.
- **Герои набора:** Blackbeard, Chupacabra, Loki, Pandora.
- **Тональность места:** Живая северная ремесленная мануфактура игрушек и экспедиции подарков посреди полярной ночи. Контраст **уютного живого тепла кирпичного очага, свежеструганой сосны и латунных ламп** внутри срубной мастерской против **морозного синего арктического снега, хвойного бора и холодного изумрудно-бирюзового отблеска северного сияния** во дворе погрузки саней.

### 1.2 Покадровый визуальный разбор скетча (`santas-workshop.png`, `1337×866`)
Визуальная инспекция официального поля (логотип *UNMATCHED | SANTA'S WORKSHOP* в левом верхнем углу — **удаляется/инпейнтится при запекании `T_SantasWorkshop_Map_BC_4K`**) фиксирует 6 чётко разделённых функциональных зон и уникальную вертикальную архитектуру:

1. **Северная приподнятая антресоль-галерея упаковки (`biege` — кремовый спиральный паттерн, 9 клеток в т.ч. 7 мультизонных):**
   - Деревянный настил-балкон по всему северному краю; разложены **рулоны упаковочной бумаги/ткани (красная в горох, хвойная, крафтовая), столярные молотки и ключи, обёрнутые коробки и деревянная кукла/солдатик**.
   - Вниз с антресоли ведут **две деревянные лестницы** (крайний СЗ угол и центр-восток у Ямы подарков) и **4 оранжевые односторонние стрелки сброса**.
2. **Западно-центральный кирпичный ремесленный зал (`red` — паттерн красной кладки, 8 клеток):**
   - Тёплый кирпичный и деревянный цех между лестницей, упаковочными рулонами и перекинутой доской-трапом в кабинет Санты.
3. **Юго-Западный кабинет писем Санты (`green-light` — салатовая фактура дерева, 5 клеток):**
   - Отделён деревянной перегородкой; у западной стены стоит **письменный стол Санты**, заваленный конвертами и письмами, на стене висит **зелёная меловая доска**, а от стола прямо через дверной проём в тёмно-зелёную зону тянется **длинный вьющийся пергаментный свиток («список хороших и плохих»)**.
4. **Южно-центральный тёмно-деревянный склад (`green-dark` — глубокая хвойная клетка, 7 клеток):**
   - Проходная зона между кабинетом Санты и изгибом конвейера.
5. **Г-образный механизированный конвейер (6 клеток с фиолетовой окантовкой и двойными шевронами `>>`):**
   - Спускается **с севера на юг по центру** (`3` клетки, начиная от деревянного спуска под северным лофтом), поворачивает на **90° строго на восток вдоль всей южной кромки** (`3` клетки) и упирается прямо в **деревянную катапульту-пусковую установку в крайнем ЮВ углу**!
6. **Восточная гигантская Яма подарков (`yellow` — тёплый медовый горох, 7 клеток) и ЮВ погрузочный док (`blue` — голубой завиток ленты, 10 клеток):**
   - Огромный деревянный короб, доверху набитый **десятками обёрнутых коробок** и резной деревянной куклой; из Ямы подарков вниз на синий погрузочный пол ведут ещё **2 оранжевые односторонние стрелки** (итого **6 односторонних стрелок**).
   - В крайнем ЮВ углу — **деревянная средневековая катапульта с подарком в ложке**, тематически объясняющая, как боец с конца конвейера «забрасывается» обратно в Яму подарков!
   - **Старты (4):** `1` (ЮВ `blue` у катапульты), `2` (З `red` у лестницы), `3` (ЮЗ `green-light` кабинет Санты), `4` (В `yellow` Яма подарков).

### 1.3 Официальные правила механик (*Battle of Legends, Volume Three*)
- **Конвейерная лента (6 фиолетовых клеток со стрелками `>>`):**
  1. Срабатывает в **конце хода КАЖДОГО игрока** (независимо от того, чей боец стоит на ленте): все бойцы на конвейере одновременно сдвигаются на 1 клетку по направлению стрелок.
  2. **Заброс в Яму подарков:** боец, достигающий последней клетки конвейера (у ЮВ катапульты), немедленно переставляется своим владельцем на **любую свободную клетку зоны `yellow` (Gift Bin)**, включая дуальные жёлтые клетки.
  3. **Ограничения:** если следующая клетка ленты занята другим бойцом, данный боец не сдвигается (остальные свободные бойцы на ленте сдвигаются); эффекты, запрещающие покидать клетку, останавливают сдвиг; **Большие бойцы (Large Fighters) конвейером никогда не перемещаются**.
- **Односторонние оранжевые стрелки перепада высоты (6 стрелок):**
  - Движение (обычный манёвр и эффекты перемещения) разрешено **строго в направлении стрелки** (обратно вверх идти нельзя; эффекты «поместите/place» ограничение игнорируют).
  - **Смежность сохраняется полностью:** клетки, соединённые односторонней стрелкой, **остаются смежными в обе стороны** — ближние атаки и эффекты смежности работают через стрелку в любом направлении!

---

## §2. Пространственная анатомия диорамы и выбор режима задника

### 2.1 Стандартная геометрия плиты, рамки `ASSET-MAP-FRAME-002` и подноса `T2`
Карта имеет стандартный формат **`1337 × 866 px` (`420 × 275 мм`)**, 1:1 совпадающий с эталоном Marmoreal и Baskerville Manor:
- **Игровая плита (`map-image`):** `1337 × 866 px` при `uuPerPx = 2/3` = **`891.333 × 577.333 UU`** (`|X| ≤ 445.667`, `|Y| ≤ 288.667`, `Z = -0.5 UU`).
- **Тяжёлая деревянная рамка (`ASSET-MAP-FRAME-002`, `24 UU`, 20 модулей):** внешний контур **`|X| ≤ 469.667 UU`, `|Y| ≤ 312.667 UU`**; жёсткая зона запрета пропсов и Niagara **`|X| ≤ 471.67 UU`, `|Y| ≤ 314.67 UU`**.
- **Поднос периметра `T2` (`top Z = -3 UU`):** `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU` (`1560 × 940 UU`):
  - **Север (`-Y`, дальний): `202.333 UU`** (`Y = -312.67 → -515`, стены, лофт, сруб и ели до `-660`).
  - **Юг (`+Y`, ближний): `112.333 UU`** (`Y = +312.67 → +425`, **жёсткий лимит высоты `≤ 25 UU`** в створе `|X| < 469.67`).
  - **Запад / Восток (`±X`): `310.333 UU`** (`|X| = 469.67 → 780`, каминный цех на западе, заснеженный двор саней и катапульта на востоке).
- **Камера:** `fit = 1872.2 UU`, `K1 (×1.25) = 2340.2 UU`, `K2×1.6 = 1462.6 UU`, `K1×0.65 = 2880.2 UU`; `CSM = 3600 UU`, `fog start = 2860 UU`.

### 2.2 Композиция периметра по сторонам света
1. **Северный сектор (`Y < -314.67`, до `190 UU` — ремесленный силуэт и арктический лес):**
   - Бревенчато-брусовая стена `nordic-timber-workshop-wall` с заиндевелыми окнами и нависающей галереей `elevated-wrapping-loft-mezzanine`, столярный верстак `carpenter-joinery-workbench` с тисками и рубанком `bench-vice-and-hand-plane`, пилами `carpenters-hand-saw-tools`, резными деревянными игрушками `hand-carved-wooden-toys`, лошадкой `wooden-rocking-horse-craft`, токарным станком `vintage-woodworking-lathe`, щитом инструментов `hardware-tool-pegboard-rack`, киянкой и дрелью `vintage-hand-drill-and-mallet`, подвесной лампой `hanging-industrial-brass-lamp`.
   - По центру-северу — входной узел конвейера `l-shaped-belt-conveyor-assembly` с латунно-чугунным приводом `brass-conveyor-gear-motor`.
   - За стеной на снегу — кирпичная труба `brick-workshop-chimney-stack`, сруб-дровяник `timber-log-cabin-outbuilding`, заснеженные ели `snow-laden-norway-spruce` и сосны `scots-pine-winter-tree`.
2. **Западный сектор (`X < -471.67`, до `165 UU` — очаг и кабинет Санты):**
   - В СЗ/З — **скандинавский кирпичный камин-очаг `brick-fireplace-masonry-hearth`** с живым огнём и свечами `brass-candle-hearth-holders`, лестница `timber-loft-staircase`, наковальня `oak-stump-blacksmith-anvil`, козлы `folding-workshop-sawhorse`, дубовые бочки `wooden-water-and-paint-barrels`, чугунная печка `cast-iron-wood-stove`.
   - В ЮЗ — **дубовый стол писем `santas-rolltop-letter-desk`**, зелёная меловая доска `office-wall-chalkboard`, штормовой фонарь `vintage-brass-hurricane-lantern`.
3. **Восточный сектор (`X > +471.67`, до `175 UU` — Яма подарков, катапульта и двор саней):**
   - В СВ — бревенчатый короб `giant-timber-gift-pit-bin`, латунный фонарь `vintage-brass-hurricane-lantern`, тележка с джутовыми мешками `sack-hand-truck-parcels`.
   - В ЮВ — **дубовая катапульта `wooden-parcel-catapult-launcher`** (выведена за восточную грань рамки с зазором `≥ 6 px` до стартовой клетки `1`!).
   - За восточной аркой с резной дубовой вывеской `nordic-carved-reindeer-crest` — заснеженный полярный двор с **резными дубовыми санями `nordic-carved-wooden-sleigh`** и елями в холодном свете северного сияния.
4. **Южная ближняя полоса (`Y > +312.67`, `|X| < 469.67` — строго `≤ 25 UU`):**
   - Только низкопрофильные объекты: свиток списка `naughty-nice-parchment-scroll` (`3.6 UU`), пачки писем `parchment-letter-mail-stacks` (`7.5 UU`), одноярусные крафт-посылки `artisanal-wrapped-gift-parcels` (`16.5 UU`), сосновые ящики в 1 ряд `stacked-wooden-shipping-crates` (`17.4 UU`), лежащие рулоны бумаги `wrapping-paper-burlap-rolls` (`21.6 UU`), низкие сугробы/скалы `snowdrift-courtyard-mound` (`19.5 UU`) и декали стружки/следов полозьев `frost-and-wood-shavings-decal` (`1.5 UU`).

### 2.3 Выбор режима задника (`ENV-BACKDROP-RULES.md` EN-18): `lit3d` (основной) + `paste` (резерв)
- **Выбор `lit3d` по умолчанию (как Baskerville Manor):** Santa's Workshop — многоуровневый архитектурный разрез с перепадами высот (антресоль, лестницы, короб Ямы подарков, высокий камин, верстаки, катапульта, сани и заснеженные ели). На `K2×1.6/2.5` и повороте камеры живой 3D-параллакс и Lumen GI от тёплого кирпичного очага на неровные сосновые стены критически превосходят плоскую вклейку `paste` (порог `T5 ≤ 6 px`).
- **Резерв `paste`:** предусмотрена спецификация `AnimMask` (§5.2) для облегчённого пресета (`K1 GPU ≤ 2.60 ms`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1 Палитра поверхностей (тактильный ремесленный реализм — НОЛЬ пластика)
| Зона / слой | Базовая фактура (CC0 PBR) | Слой износа / перехода | Целевой Roughness | Визуальный маркер |
|---|---|---|---:|---|
| **Стены и антресоль** | `stained_pine`, `Planks040`, `WoodFloor051` | Потёртые светлые проходы у верстаков, тёмный контактный шов в углах | `0.62–0.86` | Настоящее волокно хвойной доски и смолистые сучки |
| **Кирпичный очаг и труба** | `Bricks105`, `red_brick_03` | Чёрная копоть над аркой топки, известковый раствор | `0.78–0.94` | Тёплая фактура обожжённой глины под живым огнём |
| **Механика и инструменты** | `Metal009`, `Metal038`, `Metal048A`, `Metal008`, `Metal012` | Потёртые до блеска рукояти, тёмная патина на латунных шестернях | `0.28–0.58` | Вес кованого железа и ремесленной латуни |
| **Подарки, свиток, мешки** | `Cardboard002`, `Paper005`, `Fabric061`, `hessian_230`, `rough_linen` | Мятые складки крафт-бумаги, ворс джута, матовый сургуч | `0.78–0.95` | **Анти-пластик:** 100% натуральные бумага, лён и шпагат |
| **Арктический двор** | `Snow010A`, `Snow013`, `snow_02`, `Ice003`, `Rock058` | Укатанные следы полозьев, ледяная кромка на подоконниках | `0.55–0.78` (снег), `0.18–0.32` (лёд) | Холодный голубовато-изумрудный отблеск авроры |

### 3.2 Повторно используемая библиотека (`docs/art-pipeline/material-library/sources.json`)
Повторно задействованы **14 существующих CC0-наборов**: `Planks023A`, `Wood051`, `Wood066`, `Bark012`, `Rock058`, `LeafSet024`, `Fabric030`, `Fabric061`, `Leather030`, `Metal009`, `Metal038`, `Metal048A`, `Metal008`, `Metal012`.

### 3.3 Новые верифицированные CC0 PBR-текстуры (AmbientCG & Poly Haven)
Добавляются **17 живых CC0-наборов (2K)** (0 дублей с `sources.json`):
- **AmbientCG (8):** `Snow010A`, `Snow013`, `Ice003`, `Bricks105`, `WoodFloor051`, `Planks040`, `Cardboard002`, `Paper005`.
- **Poly Haven (9):** `snow_02`, `coated_pine`, `stained_pine`, `oak_wood_planks`, `red_brick_03`, `knotted_pine_bark`, `pine_bark`, `hessian_230`, `rough_linen`.

### 3.4 Слой микро-сторителлинга (Северная гильдия ремесленников)
1. **Живая работа на верстаках:** в тисках зажата деталь, рядом лежит рубанок №4 со свежей сосновой стружкой, недолакированные деревянные шахматы и резной слон, неокрашенная сосновая лошадка-качалка — игрушки выглядят как ручная скандинавская резьба XVIII–XIX веков.
2. **Бюрократия Северного полюса:** в ЮЗ углу открыта шторка дубового стола, зелёная меловая доска исписана маршрутами, а длинный кремовый пергаментный свиток с каллиграфией змеится по половицам прямо мимо перевёрнутых пачек писем.
3. **Инженерная логика конвейера и катапульты:** латунно-чугунный редуктор вращает брезентовую ленту, с которой крафт-посылка попадает в ложку дубовой катапульты, а за аркой с резным оленем уже стоят нагруженные джутовыми мешками дубовые сани с глубокими следами полозьев на снегу.

---

## §4. Архитектура освещения и анализ читаемости зон (`ΔE76`)

### 4.1 Базовый рендер-контракт (`EV100 = 2.05`, DX12/SM6 + Lumen)
- **Экспозиция:** строго фиксированная **`EV100 = 2.05`** (`histogram-fixed`, `min = max = 4.14106`, `bias = 0.0`).
- **Направленный лунный ключ (`key`):** поворот **`[-55, 30, 0]`**, `posUU: [-350, -150, 600]`, **`3.3 lux`**, холодный арктический лунный `[0.58, 0.74, 0.98]`, `CSM distanceUU: 3600 UU` (2 каскада).
- **Небо (`SkyLight`):** `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, интенсивность **`2.5`**, цвет с мягким северным бирюзовым сдвигом `[0.52, 0.72, 0.90]`.

### 4.2 Таблица 6 точечных источников (контраст тёплого очага и полярной ночи Marmoreal)
Все 5 локальных практических очагов строго вне стандартной рамки (`|X| > 471.67` или `|Y| > 314.67`):

| № | ID источника | Уровень | Позиция `[X, Y, Z]` (UU) | Роль / физический носитель | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp` / `hz`) | Контроль границ и зон |
|---|---|---|---|---|---|---:|---:|---|---|
| **1** | `arctic-moon-snow-pool` | Профиль (`points`) | `at: [0.0, 0.05, 740]` | **Холодный** лунный пул над мастерской | `#C7E0FF` / `[0.78, 0.88, 1.0]` | **225** | **1250** | нет | Удерживает поле ярче снежного периметра (`surround/map ≈ 0.62–0.70`) |
| **2** | `west-brick-hearth-fire` | `lit3d.lights` | `[-525, -185, 72]` | **Тёплый** огонь западного кирпичного очага | `#FF923C` | **60** | **400** | `0.24` / `2.37 Hz` | `X=-525` (`53 UU` западнее рамки); 2.37 Гц декоррелирован с 6.3 с `-Bench` |
| **3** | `north-loft-artisan-lamp` | `lit3d.lights` | `[-45, -405, 148]` | **Тёплая** подвесная латунная лампа лофта | `#FFC272` | **54** | **410** | `0.05` / `4.3 Hz` | `Y=-405` (`90 UU` севернее рамки); мягко светит на верстаки без выжигания `biege` (`D3 ≤ 0.5%`) |
| **4** | `ne-gift-pit-brass-lantern` | `lit3d.lights` | `[485, -355, 136]` | **Тёплый** штормовой фонарь Ямы подарков | `#FFB860` | **48** | **380** | `0.06` / `4.7 Hz` | `X=+485, Y=-355`; выявляет текстуру крафт-бумаги и дерева короба |
| **5** | `sw-santas-office-desk-lamp` | `lit3d.lights` | `[-515, 245, 96]` | **Тёплая** настольная лампа стола Санты | `#FFAE54` | **42** | **340** | `0.08` / `3.9 Hz` | `X=-515` (`43 UU` западнее рамки); подсвечивает стол, письма и пергаментный свиток |
| **6** | `east-sleigh-aurora-rim` | `lit3d.lights` | `[605, 175, 135]` | **Холодный** бирюзовый отблеск северного сияния | `#68E6C8` | **46** | **390** | `0.12` / `0.43 Hz` | `X=+605` (`133 UU` восточнее рамки); морозный арктический контраст на санях и елях! |

### 4.3 Риг света миниатюр (`heroLight`, Channel 1, `litPedestal: false`)
- **`key`:** `lux: 8.0`, `colorSrgb: "#FFF2E0"`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.36`, `contactShadowLength: 0.1`.
- **`rim`:** `lux: 4.0` (`0.5× key`), `colorSrgb: "#A8ECDE"` (тонкий арктический контровой блик отделяет тёмных героев Blackbeard/Chupacabra от тёплого дерева!), `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.70`.
- **Состояния:** `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`, **`litPedestal: false`**.

### 4.4 Измеренный аудит цветового разделения зон (CIELAB `ΔE76 ≥ 23.2`)
Замеры всех 6 зон непосредственно на `santas-workshop.png` подтверждают огромный нативный запас разделения:

| Смежная пара зон | Измеренные sRGB на скетче | Исходный `ΔE76` | Статус риска | Компенсация в `mapGrade` и освещении |
|---|---|---:|---|---|
| `green-dark ↔ blue` | `#045544` vs `#529FAE` | **35.87** | Безопасен | `maskSaturation: 1.38` + `lift: 1.56` удерживают `> 36` вдоль южного конвейера. |
| **`biege ↔ yellow`** | `#F0D4B1` vs `#F3AF40` | **45.25** | **Риск клиппинга `D3` на светлом `biege`** | `biege` (`L* ≈ 86`) не должен пересвечиваться! `north-loft-artisan-lamp` поднят на `Z=148` и ограничен `54 cd`, `nightEV: -0.20`, `maskInverseTintLinear: [0.97, 1.01, 1.04]` гарантируют `D3 ≤ 0.3%` и `ΔE76 > 42`. |
| `biege ↔ blue` | `#F0D4B1` vs `#529FAE` | **50.01** | Безопасен | Высочайший контраст. |
| `green-light ↔ green-dark` | `#93A24D` vs `#045544` | **50.66** | Безопасен | Чёткая граница между кабинетом Санты и складом. |
| `biege ↔ red` | `#F0D4B1` vs `#B03E3A` | **60.69** | Безопасен | Максимальный контраст по светлоте и тону. |

---

## §5. Живое движение, внешние VFX (Niagara) и Ambience SFX

### 5.1 Внешние Niagara-эмиттеры (строго за рамкой `|X|>471.67` / `|Y|>314.67`, CPU + `warmupS`)
1. **`NS_Env_Workshop_ArcticSnowfall`** (только над внешними заснеженными елями и восточным двором саней, `≤ 40` частиц, `4/s`, `reducedMotion: "off"`): тихий реалистичный арктический снегопад — строго за пределами игровых кругов!
2. **`NS_Env_Workshop_HearthSparksAndChimneySmoke`** (западный кирпичный камин + СЗ печная труба, `≤ 24` частиц, `2.5/s`): тёплые золотистые угольки в топке (Stylish_Fire_VFX / SoftTofu) и мягкая бледно-серая струя дровяного дыма над крышей.
3. **`NS_Env_Workshop_AuroraFrostShimmer`** (восточный двор за санями, `≤ 18` частиц, `1.5/s`): едва заметная парящая ледяная пыльца («алмазная пыль») в бирюзовом свете северного сияния.

### 5.2 Шейдерная маска `AnimMask` (RGBA) и анимация механизмов
- **`R`:** живое мерцание пламени кирпичного камина (`2.37 Гц`) и латунных подсвечников/фонарей (`6–14%`).
- **`G`:** медленное покачивание тяжёлых заснеженных лап норвежских елей (`ampPx 0.30 @ 0.18 Гц`).
- **`B`:** плавное движение брезентовой ленты внешнего сегмента конвейера `l-shaped-belt-conveyor-assembly` и вращение латунного маховика `brass-conveyor-gear-motor` (строго заморожено в `-Bench` и `reducedMotion: "freeze"`).
- **`A`:** маска области внешнего снегопада и печного дыма.

### 5.3 Ambience SFX (`02-audio-design.md` §4.8, шина `Ambience`, тоника **A**)
- **Стерео-подложка (`60–120 s` loop, `-38 LUFS`):** приглушённый зимний полярный ветер снаружи бревенчатых стен + уютный ровный треск дров в кирпичном камине + тихое размеренное деревянно-латунное пощёлкивание ленты конвейера (мягкое, не навязчивое, вырезано выше 6 кГц под музыку тоники A).
- **Точечные one-shots (`≤ 3`, `-30 ± 3 LUFS`, фиксированный pan):**
  1. Потрескивание берёзового полена в западном очаге (`20–50 s`, pan `-0.55`).
  2. Короткий сухой звук столярного рубанка или глухой стук деревянной киянки (`25–60 s`, pan `-0.10`).
  3. Тихий приглушённый перезвон антикварного латунного бубенца на упряжи саней от порыва ветра во дворе (`70–150 s`, pan `+0.65` — сдержанный реалистичный металл, не весёлая рождественская мелодия!).

---

## §6. Полный комплект пропсов (39 пропсов — 100% паритет с `props.json` и `sourcing.json`)

Распределение: **P0 = 14**, **P1 = 20**, **P2 = 5** (итого **39 пропсов**: `reuse_existing: 4`, `free_direct: 21`, `free_kitbash: 7`, `blender_procedural: 6`, `custom_tripo: 1`).

| Key | Название (RU / EN) | Приоритет | Роль | Зона | Размеры `sizeM` (м) → `gameHeightUU` | Периметр | Tris max | Маршрут | Ключи ассетов (`sourcingKeys`) |
|---|---|---|---|---|---:|---|---:|---|---|
| `nordic-timber-workshop-wall` | Скандинавская бревенчато-брусовая стена (*Nordic heavy-timber workshop exterior wall*) | P0 | backdrop | north, west & east shell | `6.0×0.7×4.8` → **144.0 UU** | `perimeter_north` | 12000 | `blender_procedural` | `proc_nordic_workshop_shell` |
| `brick-fireplace-masonry-hearth` | Кирпичный скандинавский камин-очаг (*Nordic red-brick masonry hearth fireplace*) | P0 | animated | west brick craft floor (red) | `2.2×1.3×3.6` → **108.0 UU** | `perimeter_west` | 9500 | `free_kitbash` | `ph_scandinavian_masonry_heater`, `reuse_fab_ai_allowed_fire_snow_vfx` |
| `elevated-wrapping-loft-mezzanine` | Северная антресоль-галерея упаковки (*Elevated timber wrapping loft mezzanine*) | P0 | backdrop | north loft (biege) | `8.5×2.8×3.2` → **96.0 UU** | `perimeter_north` | 12000 | `blender_procedural` | `proc_nordic_workshop_shell` |
| `l-shaped-belt-conveyor-assembly` | Механизированный Г-образный конвейер (*Artisanal waxed-canvas & iron belt conveyor*) | P0 | animated | center-north & south-east conveyor | `1.4×4.2×0.95` → **28.5 UU** | `perimeter_north` | 10000 | `free_kitbash` | `is_belt_conveyor_straight`, `is_belt_conveyor_curve_90` |
| `giant-timber-gift-pit-bin` | Бревенчатый бункер Ямы подарков (*Timber-walled giant gift bin enclosure*) | P0 | hero | northeast gift pit (yellow) | `4.2×4.2×1.5` → **45.0 UU** | `perimeter_east` | 8000 | `blender_procedural` | `proc_nordic_workshop_shell` |
| `wooden-parcel-catapult-launcher` | Деревянная катапульта посылки подарков (*Wooden torsion parcel-launching catapult*) | P0 | animated | southeast loading bay (blue) | `2.2×2.8×2.0` → **60.0 UU** | `perimeter_east` | 10000 | `free_kitbash` | `sf_wooden_catapult_gomtei` |
| `santas-rolltop-letter-desk` | Дубовый стол писем Санты (*Santa's antique oak roll-top letter desk*) | P0 | hero | southwest Santa's office (green-light) | `1.7×0.95×1.35` → **40.5 UU** | `perimeter_west` | 8000 | `free_direct` | `is_rolltop_desk_open` |
| `naughty-nice-parchment-scroll` | Свиток списка «Хороших и Плохих» (*Continuous unfurling parchment wish-list scroll*) | P0 | dressing | southwest office (green-light/green-dark) | `2.6×0.65×0.12` → **3.6 UU** | `perimeter_south_near` | 2500 | `blender_procedural` | `proc_naughty_nice_scroll` |
| `nordic-carved-wooden-sleigh` | Резные скандинавские дубовые сани (*Nordic carved oak & wrought-iron sleigh*) | P0 | hero | east snowy loading yard | `1.8×3.4×1.55` → **46.5 UU** | `perimeter_east` | 10000 | `free_kitbash` | `is_wooden_sleigh_sack` |
| `snow-laden-norway-spruce` | Заснеженная норвежская ель (*Heavy snow-laden Norway spruce tree*) | P0 | animated | north, east & west snow forest | `4.4×4.4×10.5` → **315.0 UU** | `perimeter_north` | 45000 | `free_direct` | `is_norway_spruce`, `ph_fir_tree_01` |
| `carpenter-joinery-workbench` | Столярный верстак с тисками (*Heavy oak carpenter joinery workbench*) | P0 | hero | north loft & west bay | `2.2×0.85×0.9` → **27.0 UU** | `perimeter_north` | 6000 | `free_direct` | `is_carpenter_workbench` |
| `artisanal-wrapped-gift-parcels` | Крафтовые и льняные посылки-подарки (*Artisanal kraft-paper & woven-linen gift parcels*) | P0 | dressing | gift pit, loft & conveyor | `0.95×0.95×0.55` → **16.5 UU** | `perimeter_south_near` | 3500 | `free_kitbash` | `is_wrapped_gift_boxes`, `ph_cardboard_box_01` |
| `timber-loft-staircase` | Столярная лестница на антресоль (*Heavy timber loft access staircase*) | P0 | backdrop | northwest & north-east loft access | `1.8×2.8×3.0` → **90.0 UU** | `perimeter_west` | 6500 | `free_direct` | `is_timber_stair_landing` |
| `brick-workshop-chimney-stack` | Кирпичная печная труба со снегом (*Snow-capped brick workshop chimney stack*) | P0 | animated | northwest roofline | `1.6×1.6×5.4` → **162.0 UU** | `perimeter_northwest` | 5000 | `free_direct` | `is_brick_chimney_pots` |
| `vintage-woodworking-lathe` | Винтажный токарный станок по дереву (*Vintage cast-iron woodworking lathe*) | P1 | hero | north craft gallery (biege) | `1.8×0.75×1.25` → **37.5 UU** | `perimeter_north` | 7500 | `free_kitbash` | `is_engine_lathe` |
| `cast-iron-wood-stove` | Чугунная дровяная печь-буржуйка (*Nordic cast-iron wood-burning stove*) | P1 | animated | west wall (red/green-light) | `0.75×0.75×1.35` → **40.5 UU** | `perimeter_west` | 5000 | `free_direct` | `is_wood_burning_stove` |
| `brass-conveyor-gear-motor` | Латунно-чугунный привод конвейера (*Brass & cast-iron conveyor gear drive*) | P1 | animated | north conveyor head | `0.95×0.85×0.9` → **27.0 UU** | `perimeter_north` | 5000 | `free_kitbash` | `is_conveyor_gear_motor` |
| `hardware-tool-pegboard-rack` | Настенный щит со столярным инструментом (*Workshop wooden tool rack pegboard*) | P1 | dressing | north loft wall | `1.8×0.15×1.2` → **36.0 UU** | `perimeter_north` | 3500 | `free_direct` | `is_pegboard_wall` |
| `oak-stump-blacksmith-anvil` | Наковальня на дубовой колоде (*Forged anvil on banded oak stump*) | P1 | dressing | west hearth craft bay (red) | `0.7×0.7×0.92` → **27.6 UU** | `perimeter_west` | 4000 | `free_direct` | `is_anvil_oak_stump` |
| `hand-carved-wooden-toys` | Резные деревянные игрушки ручной работы (*Hand-carved oiled hardwood toys*) | P1 | dressing | north & west benches | `0.55×0.45×0.32` → **9.6 UU** | `perimeter_north` | 3500 | `free_direct` | `ph_carved_wooden_elephant`, `ph_chess_set` |
| `wooden-rocking-horse-craft` | Резная деревянная лошадка-качалка (*Handcrafted wooden rocking horse*) | P1 | dressing | north loft & gift bay | `0.55×1.15×0.85` → **25.5 UU** | `perimeter_north` | 5000 | `free_direct` | `is_wooden_rocking_horse` |
| `folding-workshop-sawhorse` | Столярные козлы с досками (*Timber workshop folding sawhorse*) | P1 | dressing | west craft floor | `1.1×0.6×0.8` → **24.0 UU** | `perimeter_west` | 2200 | `free_direct` | `is_workshop_sawhorse` |
| `bench-vice-and-hand-plane` | Чугунные тиски и рубанок №4 (*Cast-iron bench vice and No. 4 hand plane*) | P1 | dressing | north workbench | `0.45×0.4×0.25` → **7.5 UU** | `perimeter_north` | 3000 | `free_direct` | `ph_bench_vice_01`, `ph_hand_plane_no4` |
| `carpenters-hand-saw-tools` | Столярные пилы (ножовка и обушковая) (*Carpenter handsaw and brass-back dovetail saw*) | P1 | dressing | north workbench | `0.55×0.22×0.08` → **2.4 UU** | `perimeter_north` | 2200 | `free_direct` | `is_carpenters_hand_saw`, `is_dovetail_saw_brass` |
| `office-wall-chalkboard` | Меловая доска кабинета Санты (*Framed green slate office chalkboard*) | P1 | dressing | southwest Santa's office (green-light) | `1.4×0.15×1.05` → **31.5 UU** | `perimeter_west` | 2200 | `free_direct` | `ph_standing_chalkboard_01` |
| `wrapping-paper-burlap-rolls` | Рулоны крафт-бумаги и льняной ткани (*Kraft paper and matte linen wrapping rolls*) | P1 | dressing | north loft & west red bay | `0.9×0.55×0.72` → **21.6 UU** | `perimeter_south_near` | 2000 | `blender_procedural` | `proc_naughty_nice_scroll` |
| `stacked-wooden-shipping-crates` | Сосновые экспедиционные ящики (*Stamped pine shipping crates*) | P1 | dressing | southeast loading bay & south | `1.1×0.85×0.58` → **17.4 UU** | `perimeter_south_near` | 2500 | `reuse_existing` | `reuse_ph_wooden_crate_02`, `ph_cardboard_box_01` |
| `sack-hand-truck-parcels` | Тележка с джутовыми мешками почты (*Iron sack hand truck with burlap mail bags*) | P1 | dressing | east loading dock (blue) | `0.65×0.75×1.25` → **37.5 UU** | `perimeter_east` | 4000 | `free_direct` | `is_sack_hand_truck` |
| `vintage-brass-hurricane-lantern` | Латунный штормовой фонарь (*Antique brass & timber hurricane lantern*) | P1 | animated | northeast pit & southwest office | `0.28×0.28×0.48` → **14.4 UU** | `perimeter_northeast` | 2500 | `reuse_existing` | `reuse_ph_wooden_lantern_01`, `is_brass_hurricane_lantern` |
| `hanging-industrial-brass-lamp` | Подвесная лампа мастерской (*Hanging workshop brass-enamel pendant lamp*) | P1 | animated | north loft overhang | `0.55×0.55×0.75` → **22.5 UU** | `perimeter_north` | 2600 | `free_direct` | `ph_hanging_industrial_lamp` |
| `scots-pine-winter-tree` | Заснеженная скандинавская сосна (*Snow-dusted Nordic Scots pine tree*) | P1 | animated | northwest & northeast woods | `4.2×4.2×10.0` → **300.0 UU** | `perimeter_northwest` | 40000 | `free_direct` | `is_scots_pine` |
| `timber-log-cabin-outbuilding` | Бревенчатый сруб-дровяник (*Snow-roofed Nordic timber log outbuilding*) | P1 | backdrop | far north snow courtyard | `3.6×3.6×3.4` → **102.0 UU** | `perimeter_north` | 8000 | `free_direct` | `is_log_cabin_outbuilding` |
| `snowdrift-courtyard-mound` | Арктические сугробы и скалы двора (*Wind-sculpted Arctic snowdrifts & frosted rocks*) | P1 | backdrop | south & east tray skirt | `3.2×2.2×0.65` → **19.5 UU** | `perimeter_south_near` | 3000 | `reuse_existing` | `reuse_ph_rock_face_02`, `proc_frost_shavings_decals` |
| `frost-and-wood-shavings-decal` | Декали стружки, опилок и следов полозьев (*Wood shavings, sawdust & sleigh-track snow decals*) | P1 | dressing | interior floor & east snow yard | `3.8×3.8×0.05` → **1.5 UU** | `perimeter_south_near` | 1200 | `blender_procedural` | `proc_frost_shavings_decals` |
| `wooden-water-and-paint-barrels` | Дубовые бочки масел и клея (*Oak linseed-oil & workshop stain barrels*) | P2 | dressing | west craft floor (red) | `0.65×0.65×0.9` → **27.0 UU** | `perimeter_west` | 2200 | `reuse_existing` | `reuse_ph_wooden_barrels_01` |
| `vintage-hand-drill-and-mallet` | Коловорот и деревянная киянка (*Vintage hand drill and joiner wooden mallet*) | P2 | dressing | north loft (biege) | `0.38×0.25×0.14` → **4.2 UU** | `perimeter_north` | 2000 | `free_direct` | `ph_vintage_hand_drill`, `ph_wooden_hammer_01` |
| `parchment-letter-mail-stacks` | Стопки детских писем и конвертов (*Stacked parchment children's wish letters*) | P2 | dressing | southwest Santa's office (green-light) | `0.65×0.55×0.25` → **7.5 UU** | `perimeter_south_near` | 1800 | `free_direct` | `ph_office_notepads` |
| `brass-candle-hearth-holders` | Латунные подсвечники очага (*Tarnished brass hearth candlesticks*) | P2 | animated | west hearth & southwest desk | `0.22×0.22×0.36` → **10.8 UU** | `perimeter_west` | 1800 | `free_direct` | `ph_brass_candleholders` |
| `nordic-carved-reindeer-crest` | Резная дубовая вывеска с оленем (*Hand-carved Nordic oak reindeer guild crest*) | P2 | hero | east sleigh archway | `1.5×0.25×1.1` → **33.0 UU** | `perimeter_east` | 5000 | `custom_tripo` | `custom_nordic_reindeer_crest` |

---

## §7. Каталог бесплатных реалистичных 3D-ассетов и PBR-текстур

> **Контроль NoAI и верификация:** Все модели Poly Haven (`CC0-1.0`), Innerscene (`CC0-1.0`), AmbientCG (`CC0-1.0`), установленные AI-разрешённые паки Fab (`CREDITS-fab.md`: `Stylish_Fire_VFX` / `FreeParticle_SoftTofu`) и единственный листинг Sketchfab (`2d5f2112c8dc4ce3a37ad2ac5aef017d`, *Catapult* by Gomtei, `CC BY 4.0`, `isDownloadable=true`, проверенный массив `tags` без `noai`/`createdwithai`/`stylized`/`cartoon`/`toy`/`lowpoly`) верифицированы через живые API `2026-12-04`.
> **Обязательный шлюз перед скачиванием Sketchfab (`sketchfabPreImportGate`):** перед скачиванием `2d5f2112c8dc4ce3a37ad2ac5aef017d` повторно проверить массив `tags` в `api.sketchfab.com/v3/models/2d5f2112c8dc4ce3a37ad2ac5aef017d`; резерв — процедурная дубовая катапульта в Blender (`oak_wood_planks` + `Metal009` + `rough_linen`).

| Ключ (`key`) | Источник / Библиотека | Название и автор | Лицензия / NoAI | Целевые пропсы | Примечания по PBR и доработке |
|---|---|---|---|---|---|
| `reuse_ph_wooden_crate_02` | polyhaven | [Wooden Crate 02](https://polyhaven.com/a/wooden_crate_02) — James Ray Cock, Jurita Burger | CC0-1.0 (aiAllowed=true) | `stacked-wooden-shipping-crates` | Уже в mapkit_polyhaven.json и Soho Review-28 (1388 tris). Реалистичные сосновые транспортировочные ящики у погрузочного дока и вдоль конвейера. |
| `reuse_ph_wooden_barrels_01` | polyhaven | [Wooden Barrels 01](https://polyhaven.com/a/wooden_barrels_01) — James Ray Cock | CC0-1.0 (aiAllowed=true) | `wooden-water-and-paint-barrels` | Уже учтён в CREDITS-fab.md. Дубовые бочки с льняным маслом, клеем и краской в западном столярном цехе. |
| `reuse_ph_wooden_lantern_01` | polyhaven | [Wooden Lantern 01](https://polyhaven.com/a/wooden_lantern_01) — James Ray Cock | CC0-1.0 (aiAllowed=true) | `vintage-brass-hurricane-lantern` | Уже в CREDITS-fab.md. Тёплый деревянно-латунный фонарь на столбах антресоли и у крыльца погрузки саней. |
| `reuse_ph_rock_face_02` | polyhaven | [Rock Face 02](https://polyhaven.com/a/rock_face_02) — Dario Barresi, Rico Cilliers | CC0-1.0 (aiAllowed=true) | `snowdrift-courtyard-mound` | Уже в mapkit_polyhaven.json. Присыпанные арктическим снегом северные скальные выступы (vertex-blend Snow010A сверху, Rock058 снизу). |
| `reuse_fab_ai_allowed_fire_snow_vfx` | fab-free-installed | [Installed AI-Allowed Fab Packs (Stylish_Fire_VFX, FreeParticle_SoftTofu)](https://www.fab.com/listings/01e8534c-5877-4ce2-8948-9a696100de11) — VfxSTOCK / SoftTofuVFX | Fab Personal / CC BY 4.0 (aiAllowed=true) (aiAllowed=true) | `brick-fireplace-masonry-hearth` | Слоистый реалистичный огонь очага Stylish_Fire_VFX (ядро NS_Stylish_Fire_4 + языки _1 + дым _2) и искры/снежинки на базе FreeParticle_SoftTofu (CC BY 4.0, https://www.fab.com/listings/183732bc-c2fb-465c-9453-f70a1ce7ba2c). |
| `sf_wooden_catapult_gomtei` | sketchfab | [Catapult](https://sketchfab.com/3d-models/2d5f2112c8dc4ce3a37ad2ac5aef017d) — Gomtei (@Gomtei) | CC BY 4.0 (aiAllowed=true) | `wooden-parcel-catapult-launcher` | Реалистичная деревянная торсионная катапульта (23k → децимация до <=10k tris в Blender) для точного соответствия катапульте-пусковой установке подарков в ЮВ углу скетча! Загрузить в ложку крафтовую коробку с бечёвкой. |
| `is_wooden_sleigh_sack` | innerscene | [Wooden Sleigh 2 m with Gift Sack](https://www.innerscene.com/tools/library/3d-parts/wooden-sleigh-2-m-with-gift-sack-c6e8f110) — Innerscene | CC0-1.0 (aiAllowed=true) | `nordic-carved-wooden-sleigh` | 2-метровые деревянные сани с мешком подарков; перетекстурировать в резной промасленный скандинавский дуб, кованые полозья Metal009 и грубую мешковину hessian_230 (НОЛЬ глянцевого красного пластика!). |
| `is_norway_spruce` | innerscene | [Mature Norway Spruce Tree](https://www.innerscene.com/tools/library/3d-parts/mature-norway-spruce-tree-48c2566f) — Innerscene | CC0-1.0 (aiAllowed=true) | `snow-laden-norway-spruce` | Зрелая норвежская ель с мировым Z-up снежным напылением (Snow010A + snow_02 на верхних гранях веток, roughness 0.62–0.78) по внешнему северному и восточному арктическому периметру. |
| `is_scots_pine` | innerscene | [Mature Scots Pine Tree](https://www.innerscene.com/tools/library/3d-parts/mature-scots-pine-tree-280307e1) — Innerscene | CC0-1.0 (aiAllowed=true) | `scots-pine-winter-tree` | Скандинавская сосна с заснеженной кроной для разнообразия хвойного силуэта в СЗ и СВ углах. |
| `is_carpenter_workbench` | innerscene | [Carpenter Workbench](https://www.innerscene.com/tools/library/3d-parts/carpenter-workbench-carpentry-workbench-9855fae6) — Innerscene | CC0-1.0 (aiAllowed=true) | `carpenter-joinery-workbench` | Настоящий массивный столярный верстак с тисками и пазами для северной антресоли и западного цеха. |
| `is_engine_lathe` | innerscene | [Vintage Heavy Timber Lathe (1.5 m Bed)](https://www.innerscene.com/tools/library/3d-parts/engine-lathe-with-1-5-m-bed-75bb3288) — Innerscene | CC0-1.0 (aiAllowed=true) | `vintage-woodworking-lathe` | Чугунный токарный станок по дереву (перекрасить станину в тёмный чугун Metal038 и латунные маховики Metal048A). |
| `is_belt_conveyor_straight` | innerscene | [Flat Belt Conveyor 3 m on Adjustable Legs](https://www.innerscene.com/tools/library/3d-parts/flat-belt-conveyor-400-mm-x-3-m-on-adjustable-legs-2346fa41) — Innerscene | CC0-1.0 (aiAllowed=true) | `l-shaped-belt-conveyor-assembly` | Прямая секция ленточного конвейера; перетекстурировать раму в кованый чугун + латунные валики и тёмную вощёную брезентовую ленту (для визуального продолжения механизированного конвейера у рамки). |
| `is_belt_conveyor_curve_90` | innerscene | [Curved Belt Conveyor 90 Degrees](https://www.innerscene.com/tools/library/3d-parts/curved-belt-conveyor-90-degrees-500-mm-belt-663270bd) — Innerscene | CC0-1.0 (aiAllowed=true) | `l-shaped-belt-conveyor-assembly` | Поворотная 90° секция конвейера, повторяющая Г-образный изгиб дорожки на юге скетча. |
| `is_conveyor_gear_motor` | innerscene | [Conveyor Helical-Bevel Gear Motor](https://www.innerscene.com/tools/library/3d-parts/conveyor-gear-motor-helical-bevel-4-kw-85306285) — Innerscene | CC0-1.0 (aiAllowed=true) | `brass-conveyor-gear-motor` | Редуктор-привод конвейера с отделкой под патинированную латунь и кованый чугун (часовой ремесленный механизм без стимпанк-китча). |
| `is_rolltop_desk_open` | innerscene | [Antique Roll-Top Desk Open with Pigeonholes](https://www.innerscene.com/tools/library/3d-parts/antique-roll-top-desk-tambour-open-with-pigeonholes-f21eab49) — Innerscene | CC0-1.0 (aiAllowed=true) | `santas-rolltop-letter-desk` | Антикварный дубовый письменный стол с открытой шторкой и ячейками для писем детей — точная доминанта ЮЗ кабинета Санты на скетче! |
| `is_wrapped_gift_boxes` | innerscene | [Wrapped Gift Boxes with Ribbons and Bows](https://www.innerscene.com/tools/library/3d-parts/wrapped-gift-boxes-with-ribbons-and-bows-set-of-three-93bd6c55) — Innerscene | CC0-1.0 (aiAllowed=true) | `artisanal-wrapped-gift-parcels` | Набор обёрнутых коробок; КРИТИЧНО: заменить глянцевую плёнку на матовую крафт-бумагу Cardboard002, хвойно-зелёный и приглушённо-бордовый лён Fabric061 с натуральной бечёвкой (roughness 0.78–0.92, ZERO plastic!). |
| `is_timber_stair_landing` | innerscene | [L-Shaped Timber Stair with Quarter Landing](https://www.innerscene.com/tools/library/3d-parts/l-shaped-timber-stair-quarter-landing-da97181c) — Innerscene | CC0-1.0 (aiAllowed=true) | `timber-loft-staircase` | Массивная столярная деревянная лестница с площадкой, соединяющая северную антресоль (biege) с западным и центральным полами. |
| `is_brick_chimney_pots` | innerscene | [Brick Chimney Stack with Pots](https://www.innerscene.com/tools/library/3d-parts/brick-chimney-stack-with-pots-9f702fa0) — Innerscene | CC0-1.0 (aiAllowed=true) | `brick-workshop-chimney-stack` | Высокая кирпичная дымовая труба мастерской с шапкой снега и тёплой струйкой печного дыма на СЗ кровле. |
| `is_wood_burning_stove` | innerscene | [Cast-Iron Wood-Burning Stove](https://www.innerscene.com/tools/library/3d-parts/wood-burning-stove-with-glass-door-and-flue-collar-592658a6) — Innerscene | CC0-1.0 (aiAllowed=true) | `cast-iron-wood-stove` | Чугунная дровяная печь со стеклянной дверцей и тлеющими углями для северной/западной столярной мастерской. |
| `is_pegboard_wall` | innerscene | [Hardware Tool Pegboard Wall](https://www.innerscene.com/tools/library/3d-parts/hardware-pegboard-wall-855e6e1c) — Innerscene | CC0-1.0 (aiAllowed=true) | `hardware-tool-pegboard-rack` | Настенный перфорированный щит со столярными инструментами (как инструменты на стене северного лофта скетча). |
| `is_anvil_oak_stump` | innerscene | [Blacksmith Anvil on Oak Stump Stand](https://www.innerscene.com/tools/library/3d-parts/anvil-on-an-oak-stump-stand-4fc7747b) — Innerscene | CC0-1.0 (aiAllowed=true) | `oak-stump-blacksmith-anvil` | Кузнечная наковальня на дубовой колоде для ковки полозьев саней и оковки деревянных игрушек. |
| `is_wooden_rocking_horse` | innerscene | [Hand-Carved Wooden Rocking Horse](https://www.innerscene.com/tools/library/3d-parts/wooden-rocking-horse-e6798ac4) — Innerscene | CC0-1.0 (aiAllowed=true) | `wooden-rocking-horse-craft` | Резная неокрашенная/промасленная деревянная лошадка-качалка — эталонный ремесленный образ «взрослой» мастерской без пластиковых игрушек. |
| `is_workshop_sawhorse` | innerscene | [Folding Workshop Sawhorse](https://www.innerscene.com/tools/library/3d-parts/folding-workshop-sawhorse-db6520e8) — Innerscene | CC0-1.0 (aiAllowed=true) | `folding-workshop-sawhorse` | Складные столярные козлы с досками и стружкой у западного верстака. |
| `is_carpenters_hand_saw` | innerscene | [450 mm Carpenters Hand Saw](https://www.innerscene.com/tools/library/3d-parts/450-mm-carpenters-hand-saw-5e50f983) — Innerscene | CC0-1.0 (aiAllowed=true) | `carpenters-hand-saw-tools` | Классическая столярная ножовка и латунная обушковая пила с резной рукоятью на верстаке. |
| `is_dovetail_saw_brass` | innerscene | [240 mm Brass-Back Dovetail Saw](https://www.innerscene.com/tools/library/3d-parts/240-mm-brass-back-dovetail-saw-e1600cbb) — Innerscene | CC0-1.0 (aiAllowed=true) | `carpenters-hand-saw-tools` | Столярная пила для шипов «ласточкин хвост» с латунным обушком (высочайшая ремесленная детализация). |
| `is_sack_hand_truck` | innerscene | [Sack Hand Truck with Burlap Mail Bags](https://www.innerscene.com/tools/library/3d-parts/sack-truck-hand-truck-1-2-m-with-bags-31f54553) — Innerscene | CC0-1.0 (aiAllowed=true) | `sack-hand-truck-parcels` | Ручная грузовая тележка с джутовыми почтовыми мешками и крафт-посылками у ЮВ погрузочного дока. |
| `is_brass_hurricane_lantern` | innerscene | [Brass Hurricane Lantern](https://www.innerscene.com/tools/library/3d-parts/brass-hurricane-lantern-c91f8ff4) — Innerscene | CC0-1.0 (aiAllowed=true) | `vintage-brass-hurricane-lantern` | Антикварный латунный штормовой фонарь — практический носитель ne-gift-pit-brass-lantern и sw-santas-office-desk-lamp. |
| `is_log_cabin_outbuilding` | innerscene | [Nordic Log Cabin Outbuilding](https://www.innerscene.com/tools/library/3d-parts/log-cabin-3-x-3-m-apex-roof-ed7532ac) — Innerscene | CC0-1.0 (aiAllowed=true) | `timber-log-cabin-outbuilding` | Скандинавский сруб-пристройка / дровяник с толстой шапкой снега на крыше на дальнем северном/восточном дворе. |
| `ph_scandinavian_masonry_heater` | polyhaven | [Scandinavian Masonry Heater](https://polyhaven.com/a/scandinavian_masonry_heater) — Kuutti Siitonen | CC0-1.0 (aiAllowed=true) | `brick-fireplace-masonry-hearth` | Подлинная скандинавская кирпичная печь-очаг! Перетекстурировать в тёплый закопчённый красный кирпич red_brick_03 + чугунная топка + живой огонь Stylish_Fire_VFX. |
| `ph_carved_wooden_elephant` | polyhaven | [Carved Wooden Elephant](https://polyhaven.com/a/carved_wooden_elephant) — Greg Zaal | CC0-1.0 (aiAllowed=true) | `hand-carved-wooden-toys` | Настоящая резная деревянная фигурка слона (идеальный фотореалистичный прототип ручной резьбы на верстаке вместо пластиковых игрушек). |
| `ph_chess_set` | polyhaven | [Chess Set](https://polyhaven.com/a/chess_set) — Riley Queen | CC0-1.0 (aiAllowed=true) | `hand-carved-wooden-toys` | Точёные деревянные шахматные фигуры ручной работы в процессе лакировки на северном верстаке. |
| `ph_bench_vice_01` | polyhaven | [Bench Vice 01](https://polyhaven.com/a/bench_vice_01) — Yann Kervran, Antanas Kep | CC0-1.0 (aiAllowed=true) | `bench-vice-and-hand-plane` | Чугунные столярные тиски, закреплённые на краю верстака. |
| `ph_hand_plane_no4` | polyhaven | [Hand Plane No4](https://polyhaven.com/a/hand_plane_no4) — Satyaki Mandal | CC0-1.0 (aiAllowed=true) | `bench-vice-and-hand-plane` | Классический столярный рубанок №4 со стружкой — иконический атрибут ремесленной мастерской. |
| `ph_standing_chalkboard_01` | polyhaven | [Standing Chalkboard 01](https://polyhaven.com/a/standing_chalkboard_01) — ParzivalCG | CC0-1.0 (aiAllowed=true) | `office-wall-chalkboard` | Зелёная меловая доска учёта заказов у западной стены кабинета Санты (чётко видна в ЮЗ углу скетча!). |
| `ph_cardboard_box_01` | polyhaven | [Cardboard Box 01](https://polyhaven.com/a/cardboard_box_01) — Rahul Chaudhary | CC0-1.0 (aiAllowed=true) | `artisanal-wrapped-gift-parcels`, `stacked-wooden-shipping-crates` | Крафт-картонные почтовые коробки в яме подарков и на ленте конвейера. |
| `ph_hanging_industrial_lamp` | polyhaven | [Hanging Industrial Lamp](https://polyhaven.com/a/hanging_industrial_lamp) — Kuutti Siitonen | CC0-1.0 (aiAllowed=true) | `hanging-industrial-brass-lamp` | Подвесная мастерская лампа с тёплым латунным/эмалированным абажуром над северной антресолью (носитель north-loft-artisan-lamp). |
| `ph_fir_tree_01` | polyhaven | [Fir Tree 01](https://polyhaven.com/a/fir_tree_01) — Rob Tuytel, Rico Cilliers | CC0-1.0 (aiAllowed=true) | `snow-laden-norway-spruce` | Второй вид реалистичной северной пихты с заснеженными лапами для естественного разнообразия арктического леса. |
| `ph_vintage_hand_drill` | polyhaven | [Vintage Hand Drill](https://polyhaven.com/a/vintage_hand_drill) — Yann Kervran, Benjamin McDonnell | CC0-1.0 (aiAllowed=true) | `vintage-hand-drill-and-mallet` | Винтажная ручная механическая дрель-коловорот на столе мастера. |
| `ph_wooden_hammer_01` | polyhaven | [Wooden Hammer 01](https://polyhaven.com/a/wooden_hammer_01) — James Ray Cock | CC0-1.0 (aiAllowed=true) | `vintage-hand-drill-and-mallet` | Столярная деревянная киянка (видно на антресоли скетча прямо над красной зоной!). |
| `ph_office_notepads` | polyhaven | [Office Notepads](https://polyhaven.com/a/office_notepads) — Ulan Cabanilla | CC0-1.0 (aiAllowed=true) | `parchment-letter-mail-stacks` | Стопки детских писем, конвертов и записных книг вокруг стола Санты в ЮЗ кабинете. |
| `ph_brass_candleholders` | polyhaven | [Brass Candleholders](https://polyhaven.com/a/brass_candleholders) — Tina | CC0-1.0 (aiAllowed=true) | `brass-candle-hearth-holders` | Латунные подсвечники с оплывшим пчелиным воском на каминной полке и письменном столе Санты. |
| `proc_nordic_workshop_shell` | Blender 5.x Procedural | Nordic Heavy-Timber Workshop Perimeter Walls, Frosted Mullioned Windows & Elevated Wrapping Loft | Internal CC0 PBR | `nordic-timber-workshop-wall`, `elevated-wrapping-loft-mezzanine`, `giant-timber-gift-pit-bin` | Наружная бревенчато-фахверковая оболочка мастерской с толстым снегом на свесах крыши и заиндевелыми переплётами окон, а также деревянная галерея северного лофта и высокие бревенчатые борта восточной Ямы подарков (Gift Bin). |
| `proc_naughty_nice_scroll` | Blender 5.x Procedural | Unfurling Aged Linen-Parchment Naughty-or-Nice Scroll & Wrapping Paper Rolls | Internal CC0 PBR | `naughty-nice-parchment-scroll`, `wrapping-paper-burlap-rolls` | Длинный вьющийся свиток из плотной кремовой льняной бумаги (как на ЮЗ полу скетча) с рукописной каллиграфией и рулоны крафт/льняной упаковочной бумаги в горошек и ёлочку (строго матовый PBR roughness 0.84). |
| `proc_frost_shavings_decals` | Blender 5.x Procedural | DBuffer Wood Shavings, Sawdust, Wax Drips & Courtyard Sleigh-Runner Snow Tracks | Internal CC0 PBR | `frost-and-wood-shavings-decal`, `snowdrift-courtyard-mound` | Декали сосновой стружки и опилок у верстаков, следов полозьев саней в снегу на востоке и низких сугробов вдоль южной ближней кромки (высота ≤18 UU). |
| `custom_nordic_reindeer_crest` | Custom / Tripo3D | Hand-Carved Nordic Oak & Wrought-Iron Reindeer Guild Crest | Project Original | `nordic-carved-reindeer-crest` | Единственный уникальный геральдический акцент над восточными воротами выезда саней: резная из мореного дуба и кованого железа эмблема-вывеска мастерской с силуэтом северного оленя — сразу задаёт ремесленный скандинавский класс диорамы без китчевого «Санта-Клауса из супермаркета». |

---

## §8. Черновик `S08ArtBoardProfiles.json` и чеклист приёмки QA

### 8.1 Черновик профиля освещения и доски (`S08ArtBoardProfiles.json`)
```json
{
  "lightProfile": {
    "santas-workshop-nordic-night": {
      "units": {
        "point": "candelas",
        "directional": "lux"
      },
      "directional": {
        "name": "key",
        "posUU": [
          -350,
          -150,
          600
        ],
        "rotation": [
          -55,
          30,
          0
        ],
        "intensity": 3.3,
        "colorLinear": [
          0.58,
          0.74,
          0.98
        ],
        "castShadows": true,
        "shadow": {
          "distanceUU": 3600,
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
          0.52,
          0.72,
          0.9
        ]
      },
      "fog": {
        "colorLinear": [
          0.14,
          0.24,
          0.36
        ],
        "density": 0.26,
        "heightFalloff": 0.22,
        "heightZ": -260,
        "startDistanceUU": 2860,
        "endDistanceUU": 6400,
        "maxOpacity": 0.7
      },
      "mapGrade": {
        "nightEV": -0.2,
        "nightSaturation": 0.86,
        "lift": 1.56,
        "nightTintLinear": [
          0.98,
          1.0,
          1.02
        ],
        "maskSaturation": 1.38,
        "liftSaturation": 1.24,
        "maskInverseTintLinear": [
          0.97,
          1.01,
          1.04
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
          "colorSrgb": "#FFF2E0",
          "innerConeDeg": 22,
          "outerConeDeg": 32,
          "heightMul": 2.5,
          "azimuthDeg": 60,
          "elevationDeg": 42,
          "radiusMul": 2.2,
          "specularScale": 0.36,
          "contactShadowLength": 0.1
        },
        "rim": {
          "lux": 4.0,
          "colorSrgb": "#A8ECDE",
          "innerConeDeg": 16,
          "outerConeDeg": 30,
          "heightMul": 1.0,
          "azimuthDeg": 165,
          "elevationDeg": 22,
          "radiusMul": 2.0,
          "specularScale": 0.7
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
          "name": "arctic-moon-snow-pool",
          "role": "cool",
          "at": [
            0.0,
            0.05,
            740
          ],
          "intensity": 225,
          "radiusUU": 1250,
          "colorLinear": [
            0.78,
            0.88,
            1.0
          ]
        }
      ]
    }
  },
  "board": {
    "id": "santas-workshop-original",
    "surface": "map-image",
    "srcSize": [
      1337,
      866
    ],
    "uuPerPx": 0.6666667,
    "k1DistanceMul": 1.25,
    "lightProfile": "santas-workshop-nordic-night",
    "mapFrame": {
      "kit": "frame-002",
      "frameUU": 24
    },
    "expect": {
      "spaces": 34,
      "zones": 6,
      "conveyorSpaces": 6,
      "oneWayDropArrows": 6,
      "oneWayPreservesMeleeAdjacency": true
    },
    "conceptPaste": {
      "default": "on",
      "mode": "lit3d",
      "fallbackMode": "paste",
      "lit3d": {
        "lights": [
          {
            "name": "west-brick-hearth-fire",
            "posUU": [
              -525,
              -185,
              72
            ],
            "colorSrgb": "#FF923C",
            "intensity": 60,
            "radiusUU": 400,
            "flickerAmp": 0.24,
            "flickerHz": 2.37
          },
          {
            "name": "north-loft-artisan-lamp",
            "posUU": [
              -45,
              -405,
              148
            ],
            "colorSrgb": "#FFC272",
            "intensity": 54,
            "radiusUU": 410,
            "flickerAmp": 0.05,
            "flickerHz": 4.3
          },
          {
            "name": "ne-gift-pit-brass-lantern",
            "posUU": [
              485,
              -355,
              136
            ],
            "colorSrgb": "#FFB860",
            "intensity": 48,
            "radiusUU": 380,
            "flickerAmp": 0.06,
            "flickerHz": 4.7
          },
          {
            "name": "sw-santas-office-desk-lamp",
            "posUU": [
              -515,
              245,
              96
            ],
            "colorSrgb": "#FFAE54",
            "intensity": 42,
            "radiusUU": 340,
            "flickerAmp": 0.08,
            "flickerHz": 3.9
          },
          {
            "name": "east-sleigh-aurora-rim",
            "posUU": [
              605,
              175,
              135
            ],
            "colorSrgb": "#68E6C8",
            "intensity": 46,
            "radiusUU": 390,
            "flickerAmp": 0.12,
            "flickerHz": 0.43
          }
        ]
      }
    }
  }
}
```

### 8.2 Чеклист приёмки (`layout_check.py` + `-Bench` K1 / K2×1.6 / K2×2.5)
- [ ] **Плита 4K (`T_SantasWorkshop_Map_BC_4K`):** логотип *UNMATCHED | SANTA'S WORKSHOP* в СЗ углу удалён (inpaint), все 6 фиолетовых шевронов конвейера `>>` и 6 оранжевых односторонних стрелок чётко включены в `GameMask_4K` (`+6 px` гало).
- [ ] **Рамка и поднос `T2`:** `ASSET-MAP-FRAME-002` (`|X|≤469.67, |Y|≤312.67`), ни один 3D-проп и Niagara-эмиттер не пересекает `|X|≤471.67, |Y|≤314.67`.
- [ ] **Южная ближняя полоса:** все объекты в `Y > 312.67, |X| < 469.67` строго `≤ 25 UU` (свиток `3.6 UU`, письма `7.5 UU`, посылки `16.5 UU`, ящики `17.4 UU`, сугробы `19.5 UU`, рулоны `21.6 UU`); зазор до всех 34 кругов `≥ 4 px` на K1 и зумах `300..2880.2 UU`.
- [ ] **Анти-китч проверка материалов:** ноль глянцевого пластика; подарки, свиток и дерево удерживают матовый PBR `roughness 0.65–0.95`.
- [ ] **Свет и тени:** `1` направленный ключ `[-55, 30, 0]` (`3.3 lux`, `CSM 3600 UU`) + ровно `6` точечных без теней; `EV100 = 2.05`; `heroLight.litPedestal = false`.
- [ ] **Ворота качества `T1–T5 / D1–D6 / G5 / G8`:** минимальный смежный `ΔE76` (`green-dark↔blue`) **`≥ 23.2`**; клиппинг `D3 ≤ 0.5%` (особый контроль светлой зоны `biege`); `D4edge ≥ 1.15`; `K1 GPU ≤ 3.50 ms` (`lit3d`), бюджет треугольников окружения `≤ 450k`, 60 FPS (`p95 ≤ 16.7 ms`).
