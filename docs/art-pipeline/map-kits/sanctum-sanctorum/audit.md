# Аудит и производственный чертёж карты: Sanctum Sanctorum (Санктум Санкторум)

- **Статус**: Визуальный аудит эскиза, каталог пропсов (40) и манифест реальных бесплатных 3D/PBR ассетов (Batch D)
- **Дата аудита**: 2026-12-04
- **Визуальный эталон**: Marmoreal (`docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K1-1920x1080.jpg`) + Baskerville Manor (`lit3d`) + Soho Review-28 + правила `ENV-MAPS-PLAN.md` / `ENV-BACKDROP-RULES.md` / `ENV-HERO-LIGHT.md`
- **Связанные файлы**: [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`)

---

## §1. Изучение локации и визуальный аудит эскиза

### 1.1 Идентификация карты и статус в репозитории
- **Ключ / Slug**: `sanctum-sanctorum`
- **Название EN / RU**: Sanctum Sanctorum / Санктум Санкторум
- **Набор Unmatched**: *Unmatched: Brains and Brawn* (Marvel)
- **Герои набора**: Doctor Strange (Доктор Стрэндж), She-Hulk (`She Hulk` в каталоге), Spider-Man (`Spiderman` в каталоге)
- **Ссылочный эскиз каталога**: `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/PqEPved2tCJ0rzrKZex1m.webp` (`1337×866 px`, формат 2–4 игроков, `420×275 мм`, `scrapedId: 11`; в git не коммитится по ENV-U3).
- **Официальная топология**: **29 игровых клеток**, **7 зон**, **4 стартовые позиции (`1`–`4`)**, **6 слотов жетонов предметов Marvel**. В `backend/prisma/fixtures/boards/`, `S08ArtBoardProfiles.json` и `EnvLayouts/` карта ещё не заведена.
- **Логотипы для обязательного logo paint-out**: нижний левый угол — `UNMATCHED | SANCTUM SANCTORUM`; нижний правый угол — `MARVEL` (`© MARVEL`). При запекании `T_SanctumSanctorum_Map_BC_4K` аккуратно закрашиваются продолжением алого ковра/книжной полки (ЮЗ) и ёлочного паркета (ЮВ).

### 1.2 Полный визуальный разбор 7 зон (29 клеток) по эскизу `sanctum-sanctorum.webp`
Интерьерный разрез оккультного таунхауса 177A Bleecker Street после недавней схватки с 7 тактильно-отличимыми зонами:

| # | Ключ зоны | Опорный HEX (калибр.) | Паттерн внутри кругов | Клеток (вкл. мультизоны) | Локация внутри Санктума |
|---|---|---|---|---|---|
| 1 | `blue` | `#6A8A9C` | Сланцево-голубой дамасский медальон | 7 (3 чистые + 4 мульти, Старт `4` на СЗ) | Северо-западная оккультная библиотека |
| 2 | `green` | `#557A50` | Изумрудный викторианский дамасский завиток | 6 (все 6 мультизоны!) | Западная каминная гостиная с изумрудным ковром |
| 3 | `red` | `#B04136` *(сырой `#B64D38`)* | Ало-терракотовый ворс персидского ковра | 8 (3 чистые + 5 мульти, Старт `2` на ЮЗ) | Юго-западный алый кабинет и поваленный канделябр |
| 4 | `yellow` | `#E8C378` | Золотой рунический круг Печати Вишанти | 7 (2 чистые + 5 мульти) | Центральный светящийся медальон Печати Вишанти |
| 5 | `violet` | `#6D629B` | Королевско-фиолетовый волнистый узор дорожки | 6 (2 чистые + 4 мульти, Старт `1` на СВ) | Северо-восточная изогнутая парадная лестница и площадка |
| 6 | `orange` | `#B57432` *(сырой `#AD6834`)* | Тёплые горизонтальные доски красного дерева | 6 (все 6 мульти, Старт `3` на востоке) | Восточная галерея с обломками колонны |
| 7 | `brown` | `#6C5B4F` | Тёмный паркет «ёлочка» (herringbone) | 6 (2 чистые + 4 мульти) | Юго-восточный зал артефактов и нижний спуск лестницы |

### 1.3 Ключевые ориентиры (Landmarks) и 6 слотов жетонов предметов
1. **Центральный медальон Печати Вишанти (Center Floor Seal)**: огромный золотой сияющий круг с вписанной звездой и руническим кольцом в самом центре зала, частично заваленный **расколотой мраморной колонной** и **опрокинутым книжным шкафом**; чуть ниже на алом ковре зияет **рваный пролом в полу**.
2. **Северо-западная и западная библиотека + каминная гостиная (NW / West)**: вдоль всей северной и западной стен идут сплошные шкафы красного дерева с фолиантами; на северном краю Печати на подставке раскрыт золочёный **гримуар (Книга Вишанти)**; на западе горит **резной камин**, освещая зелёный ковёр, круглый столик и **три изумрудных кресла**; на ЮЗ алом ковре (Старт `2`) лежит сбитый канделябр с горящими свечами и разбросанными свитками.
3. **Северо-восточная изогнутая парадная лестница (NE Grand Staircase)**: широкая изогнутая деревянная лестница с ковровой дорожкой поднимается к СВ площадке (Старт `1`), по полу которой чётко ложится **тёмная круглая тень знаменитого окна Печати Вишанти**; на северной алой стене видны высокие переплётные окна и ряд золочёных картин.
4. **Восточный и ЮВ зал артефактов (East / SE Gallery)**: пол из досок красного дерева (Старт `3`) переходит в паркет «ёлочку»; повсюду разбросаны **глыбы светлого камня** и длинный ствол второй **поваленной мраморной колонны**; в ЮВ углу стоит длинный банкетный стол артефактов со сбитыми стульями вдоль высоких окон восточного фасада.
5. **Особая игровая механика — 6 слотов жетонов предметов Marvel** *(3 Scheme с золотой молнией + 3 Combat/Versatile с фиолетовым универсальным значком щита-вспышки; случайная выкладка в начале партии по официальным правилам Restoration Games)*:
   - **3 золотых слота Scheme (молния)**: (1) СЗ библиотека рядом со Стартом `4`; (2) **в самом центре на Печати Вишанти** (ЮВ от центральной жёлтой клетки); (3) ЮВ зал артефактов рядом с поваленной колонной.
   - **3 фиолетовых слота Combat/Versatile (щит-вспышка)**: (1) СВ верхняя площадка парадной лестницы; (2) западный обод Печати Вишанти рядом с обломком колонны; (3) восточный изгиб балюстрады галереи.

---

## §2. Пространственная и диорамная анатомия

### 2.1 Игровая плита, рамка и поднос
- **Игровая плита (`map-image`)**: `1337×866 px` при **`2/3 UU/px` = `891.333 × 577.333 UU`** на `Z = -0.5 UU`. Все 29 клеток, 6 слотов предметов, золотой медальон Печати Вишанти, пролом в полу и лежащие внутри поля колонны живут на `T_SanctumSanctorum_Map_BC_4K` + `GameMask_4K` + `GameSDF_4K` + `SpaceID_4K`.
- **Рамка диорамы (`ASSET-MAP-FRAME-002`)**: `frameUU = 24 UU` (`|X| ≤ 469.667`, `|Y| ≤ 312.667`). Дерево рамки (`M_MapFrameWood`) тонируется в тёплое тёмное красное дерево особняка (`valueScaleSrgb 0.68`, `saturation 0.80`), скобы `MI_MapFrame002_Iron` — патинированная антикварная бронза/железо (`ΔL* ≥ 19.5`).
- **Поднос диорамы (`T2`)**: `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU`, `top Z = -3 UU`. Южный ближний пояс (`Y > 312.67`) строго ограничен **`≤ 25 UU` над `Z = 0`**.

### 2.2 Композиция периметра (N / S / E / W)
| Фартук | Композиционная роль | Высоты пропсов (игровые UU, `×0.3`) | Ключевые пропсы |
|---|---|---|---|
| **Север (`-Y`)** | Мансардный фронтон с окном Печати Вишанти и оккультной галереей | `130–225 UU` (3–4.1× фигурки `55 UU`) | По центру — монументальное `seal-of-vishanti-attic-window` в оболочке `bleecker-brownstone-facade`; слева — шкафы `occult-library-bookcase`, ширма `oriental-folding-screen`, пюпитр `book-of-vishanti-lectern`, витрина `cloak-of-levitation-reliquary`, армиллярная сфера `celestial-armillary-sphere`, алхимический стол; справа — картины `gilded-gallery-portrait`, люстра `sanctum-ornate-chandelier`, часы `arcane-grandfather-clock` и верх `grand-curving-staircase`. |
| **Запад (`-X`)** | Каминная гостиная и библиотека СЗ/ЮЗ | `55–160 UU` (снижается к югу) | Пылающий `sanctum-masonry-fireplace` с каминными часами `mantel-shelf-clock`, изумрудные `emerald-parlor-armchair` вокруг `parlor-round-occult-table`, диван `crimson-velvet-sofa`, канделябр `floor-brass-candelabra`, глобус `antique-terrestrial-globe`, опрокинутый шкаф `overturned-library-bookcase` и наружный фонарь Бликер-стрит `greenwich-village-streetlamp`. |
| **Восток (`+X`)** | Зал реликвий Камар-Таджа и разрушенная галерея | `55–175 UU` | Музейные витрины `relic-glass-display-case`, стенд древнего оружия `occult-weapon-relic-rack`, восточные шкафы `oriental-lacquer-cabinet`, статуя `gothic-stone-guardian-statue`, стол `arcane-banquet-artifact-table` со стульями, фарфоровая ваза, сундук `mystic-curiosity-chest`, поваленная `toppled-marble-column` и глыбы `broken-stone-rubble-clusters`. |
| **Юг (`+Y`, ближний)** | **Строго `≤ 25 UU` над `Z = 0`!** Срез браунстоуна к Бликер-стрит | `0..22 UU` над `Z=0`; вниз `Z = -3 → -240 UU` | Низкий интерьерный плинтус и каменный срез подвала `brownstone-stoop-cutaway-skirt` (`+21 UU` над `Z=0`), низкие стопки книг `spilled-grimoire-piles` (`+12.6 UU`), мелкие куски штукатурки `broken-stone-rubble-clusters` (`≤ 18 UU`), уходящие в синий полуночный туман Гринвич-Виллидж. |

### 2.3 Выбор режима задника и инварианты `layout_check.py`
- **Рекомендуемый режим**: **`lit3d`** (аналогично Баскервиль-холлу и Сарпедону P8): глубокий 3D-разрез трёхэтажного особняка, лестницы, витрин и круглого окна Вишанти даёт живой объёмный параллакс на K2×1.6/2.5 без разрывов плоской вклейки. Профиль отката — `paste`.
- **Инварианты**: 0 pivot пропсов и 0 эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; южная кромка строго `≤ 25 UU`; клиренс `≥ 4 px` от всех 29 клеток и 6 слотов предметов на K1 и всех зумах; проверка теней от западной стены (`[-55,30,0]`).

---

## §3. Поверхности, PBR-палитра материалов и микро-сторителлинг

### 3.1 Художественная планка и повторное использование `material-library`
Стиль — **фотореалистичная свечно-оккультная викторианская PBR-диорама** (глубокий лак красного дерева с микро-царапинами `Roughness 0.28–0.44`, матовый бархат ковров и кресел `0.78–0.92`, патинированная латунь и бронза, меловая пыль от разрушенного мрамора, сырой нью-йоркский браунстоун снаружи).

- **Повторно используемые CC0-наборы из `docs/art-pipeline/material-library/sources.json` (14)**: `Wood051`, `Wood066`, `Marble012`, `Fabric030`, `Fabric061`, `Leather026`, `Leather030`, `Metal048A`, `Metal042A`, `Metal008`, `Metal012`, `Metal009`, `Metal038`, `Bark012`.

### 3.2 Новые проверенные CC0 PBR-текстуры (AmbientCG & Poly Haven 2K)
Все 13 ID проверены по живым API AmbientCG и Poly Haven 2026-12-04 (0 дубликатов с `sources.json`):
- `Bricks052` & `Bricks085` (AmbientCG) — старый нью-йоркский красно-бурый кирпич и кладка фасада 177A Bleecker St.
- `Bricks076A` (AmbientCG) — закопчённый кирпич топки западного камина.
- `WoodFloor016` & `WoodFloor040` (AmbientCG) — тёмный паркет «ёлочка» (ЮВ) и тёплые доски красного дерева (Восток).
- `Plaster007` & `Rock030` (AmbientCG) — потрескавшаяся старая штукатурка и сколы известняка боевых обломков.
- `Carpet008` (AmbientCG) — рельеф ворса для персидских ковров (под кастомные маски алого и изумрудного узора).
- `dark_paneled_wood`, `dark_wood`, `velour_velvet`, `fabric_pattern_05`, `stone_wall` (Poly Haven CC0) — резные панели, бархат, дамасские обои северной стены и цоколь браунстоуна.

### 3.3 Микро-сторителлинг и переходы
- **Переходы**: тёплый паркет и доски красного дерева → резные плинтусы → тканые ковры с потёртой бахромой → золотистая латунная кайма Печати Вишанти; поверх музейного уюта наложен драматичный слой недавней битвы — меловая крошка вокруг расколотых колонн, опрокинутый шкаф, рассыпанные тома и сбитый канделябр.

---

## §4. Архитектура освещения и читаемость игрового поля

### 4.1 Базовый риг света (строгий бюджет: 1 Directional + 6 Point Lights, `EV100 = 2.05`)
Все 5 практических источников раскладки строго вне рамки (`|X| > 471.67` или `|Y| > 314.67`), `Jaccard < 0.5`:

| Источник | Тип / Роль | Позиция / Вращение | Интенсивность / Радиус | Цвет | Мерцание / Примечание |
|---|---|---|---|---|---|
| `key` | Directional (тени ВКЛ, CSM `3600 UU`, 2 каскада) | rot `[-55, 30, 0]` | `3.2 lux` | linear `[0.58, 0.68, 0.96]` | Холодный полуночный лунный свет Гринвич-Виллидж, `contactShadowLength: 0.1` |
| `sky` | Movable SkyLight (`TC_S08_AmbientDome`) | — | `2.4` | linear `[0.50, 0.60, 0.90]` | `lowerHemisphereIsBlack: false` |
| `bleecker-moon-fill` | Point #1 (профиль, без теней) | `[0, 0, 720]` | `195 cd` / `r 1250 UU` | linear `[0.76, 0.84, 1.0]` | Базовый ночной купол (`surround/map ≈ 0.60`) |
| `west-hearth-fire` | Point #2 (раскладка, тёплый) | `[-525, 25, 92]` | `64 cd` / `r 440 UU` | `#FF8A38` | Пылающий западный камин, живое пламя `amp 0.20 @ 2.13 Hz` |
| `sw-candelabra-warm` | Point #3 (раскладка, тёплый) | `[-395, 325, 86]` | `42 cd` / `r 380 UU` | `#FFA64D` | ЮЗ канделябр и свечи кабинета, `amp 0.11 @ 4.3 Hz` |
| `nw-library-lamp` | Point #4 (раскладка, тёплый) | `[-380, -345, 112]` | `48 cd` / `r 420 UU` | `#FFB85C` | Латунная лампа и гримуар СЗ библиотеки, `amp 0.07 @ 3.7 Hz` |
| `vishanti-window-amber` | Point #5 (раскладка, тёплый) | `[20, -355, 155]` | `54 cd` / `r 460 UU` | `#FFC864` | Мистическое золотое сияние круглого окна Вишанти, `amp 0.08 @ 0.85 Hz` |
| `ne-gallery-sconce-cool` | Point #6 (раскладка, холодный) | `[485, -245, 118]` | `44 cd` / `r 420 UU` | `#86A8E8` | Холодный лунно-астральный поток из высоких СВ окон, `amp 0.05 @ 2.9 Hz` |

### 4.2 Подсветка миниатюр (`heroLight`, Channel 1 only, `litPedestal: false`)
- **H-key**: `24.0 lux`, `#FFF0E0`, `azimuthDeg: 60`, `elevationDeg: 42`, `aimHeight: 0.55`, конусы `22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.25`, `contactShadowLength: 0.1` — мягко подчёркивает алый плащ Doctor Strange, изумрудную кожу She-Hulk и красно-синий костюм Spider-Man без выбивания бликов (`D3 ≤ 0.5%`).
- **H-rim**: `11.0 lux`, `#B8CCFF`, `azimuthDeg: 165`, `elevationDeg: 22`, конусы `16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.48`.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`.

### 4.3 `mapGrade`, `ExponentialHeightFog` и точный CIELAB-аудит `ΔE76 ≥ 23.2`
- **`mapGrade`**: `nightEV: -0.26`, `nightSaturation: 0.84`, `lift: 1.58`, `nightTintLinear: [1.01, 0.99, 0.98]`, `maskSaturation: 1.36`, `liftSaturation: 1.24`, `maskInverseTintLinear: [1.03, 1.0, 0.93]`.
- **`ExponentialHeightFog`**: `colorLinear: [0.12, 0.15, 0.26]`, `density: 0.26`, `heightFalloff: 0.24`, `heightZ: -260`, `startDistanceUU: 2860`, `endDistanceUU: 6200`, `maxOpacity: 0.68`, volumetric OFF.
- **Точные значения CIELAB `ΔE76` (7 зон)**:
  1. **Выявленный риск на сыром эскизе**: `red (#B64D38)` ↔ `orange (#AD6834)` = **`19.84 < 23.2`** (зоны не смежны напрямую, но близки при тёплом свете камина). *Калибровка `T_SanctumSanctorum_Map_BC_4K` + `zoneIconSrgb`*: уводим `red` в более насыщенный ало-карминный (`#B04136`), а `orange` — в светлую медово-охристую древесину (`#B57432`) → **`ΔE76 = 31.20`** (и при этом `orange ↔ brown (#6C5B4F) = 41.70`, `orange ↔ yellow (#E8C378) = 30.60`!).
  2. Остальные пары: `green (#557A50)` ↔ `brown (#6C5B4F)` = **`29.41`**; `blue (#6A8A9C)` ↔ `brown (#6C5B4F)` = **`29.97`**; `blue (#6A8A9C)` ↔ `violet (#6D629B)` = **`31.31`** (смежные у лестницы) — все `≥ 29.41`!
  3. **UI-риск**: `yellow (#E8C378)` (Печать Вишанти) ↔ золотое кольцо `#FFC857` = **`20.49`**, и один из слотов Scheme лежит прямо на Печати. *Решение*: обязателен тёмный контур кольца `reach.strokeUU: 1.5` (`#14110C`) + приглушённый пергаментный тон кругов Печати.

---

## §5. Живое движение, внешние VFX и Ambient SFX

### 5.1 VFX и анимации (строго вне маркеров, `reducedMotion: "off"|"freeze"`)
- **Шейдер `AnimMask` RGBA (`T_SanctumSanctorum_ConceptAnim`, при откате на `paste`)**:
  - **R** — живое мерцание камина, канделябров, бра и мягкое дыхание золотого витража Вишанти (`8–18%`).
  - **G** — едва заметное колыхание штор/ширмы и пылинок у окон (`ampPx 0.28`, `0.22 Hz`).
  - **B** — полуночный туман Бликер-стрит за южным срезом подвала (`opacity 0.22`, `panPxPerS [4.5, -1.0]`, `colorSrgb #1A2238`).
  - **A** — зоны спавна парящих рунических искр вне рамки.
- **Внешние CPU Niagara-эмиттеры (`warmupS: 4.0`, заморожены в `-Bench`)**:
  1. `NS_Env_SanctumHearthFire` (западный камин `X < -505 UU`, из AI-allowed `Stylish_Fire_VFX` + `NS_Env_FireEmbers`) — слоистое каминное пламя и редкие угольки (`≤ 26` частиц).
  2. `NS_Env_VishantiArcaneMotes` (×2, у северного окна Вишанти `Y < -335 UU` и над пюпитром Книги Вишанти) — медленно восходящие золотистые частицы астральной пыли (`≤ 24` точек, без ярких ореолов).
  3. `NS_Env_BleeckerMidnightMist` (вдоль южного среза подвала `Z = -80 UU`, `Y > 330 UU`) — мягкий ползущий городской туман (`≤ 18` спрайтов).
- **Анимации акторов (`anims`)**: плавное вращение колец `celestial-armillary-sphere` (`0.18 rad/s`), качание маятника `arcane-grandfather-clock` (`4° @ 0.5 Hz`), лёгкое свечение витража `seal-of-vishanti-attic-window`.

### 5.2 Ambient SFX (`02-audio-design.md` §4.8, `Ambience` bus)
- **Музыкальная совместимость**: тоника **A** (A Harmonic Minor / A Phrygian, 82–92 BPM); расчистка `> 6 kHz` для треска камина и `200–500 Hz` для тихого эха особняка.
- **Stereo bed** (90 с луп, `-38 LUFS`): уютный приглушённый треск каминных дров на западе + тихая реверберация старого деревянного особняка и далёкий ночной гул Манхэттена за толстыми стёклами.
- **Точечные one-shots** (макс. **3**, `-30 ± 3 LUFS`):
  1. `sfx_ss_clock_chime_tick` (интервал 22–50 с, pan `+0.25`, Север) — тихий бархатный ход и мягкий приглушённый удар старинных напольных часов.
  2. `sfx_ss_hearth_ember_pop` (интервал 18–45 с, pan `-0.65`, Запад) — сухой щелчок искры в камине гостиной.
  3. `sfx_ss_arcane_hum_chime` (интервал 40–95 с, pan `0.0`, Север) — едва слышный хрустально-латунный резонанс вращающейся армиллярной сферы и Печати Вишанти (строго в тонике **A**).

---

## §6. Полный каталог пропсов (40 уникальных позиций)

100% соответствие ключей, приоритетов, размеров, лимитов треугольников и маршрутов с [props.json](props.json) и [sourcing.json](sourcing.json):

| # | Key | Название RU / EN | Приор. | Роль | `sizeM` (м) → `H` (UU) | Размещение | Tris cap | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---|---|---|
| 1 | `seal-of-vishanti-attic-window` | Круглое окно Печати Вишанти / Circular Seal of the Vishanti attic window | P0 | animated | `4.2×0.75×4.4` → `132` | `perimeter_north` | 9000 | `blender_procedural` |
| 2 | `bleecker-brownstone-facade` | Фасад таунхауса на Бликер-стрит / Greenwich Village brownstone townhouse exterior shell | P0 | backdrop | `6.0×0.85×5.4` → `162` | `perimeter_north` | 16000 | `blender_procedural` |
| 3 | `grand-curving-staircase` | Изогнутая парадная лестница / Grand curved mahogany Sanctum staircase | P0 | hero | `3.8×3.2×3.4` → `102` | `perimeter_north` | 12000 | `free_kitbash` |
| 4 | `occult-library-bookcase` | Шкаф оккультной библиотеки / Floor-to-ceiling mahogany occult library bookcase | P0 | hero | `1.5×0.5×2.75` → `82.5` | `perimeter_north` | 8000 | `reuse_existing` |
| 5 | `toppled-marble-column` | Поваленная мраморная колонна / Battle-shattered fluted classical marble column | P0 | hero | `3.4×0.95×0.95` → `28.5` | `perimeter_east` | 6500 | `blender_procedural` |
| 6 | `sanctum-masonry-fireplace` | Пылающий камин гостиной / Carved Victorian Sanctum hearth fireplace | P0 | animated | `2.0×0.72×1.85` → `55.5` | `perimeter_west` | 7500 | `free_kitbash` |
| 7 | `relic-glass-display-case` | Музейная витрина артефактов / Mahogany-and-brass museum relic display vitrine | P0 | hero | `1.35×0.65×2.05` → `61.5` | `perimeter_east` | 9000 | `free_kitbash` |
| 8 | `celestial-armillary-sphere` | Латунная армиллярная сфера / Engraved brass celestial armillary sphere | P0 | animated | `0.78×0.78×1.55` → `46.5` | `perimeter_north` | 8000 | `free_direct` |
| 9 | `book-of-vishanti-lectern` | Пюпитр с Книгой Вишанти / Illuminated Book of the Vishanti arcane lectern | P0 | animated | `0.95×0.65×1.35` → `40.5` | `perimeter_north` | 5500 | `free_kitbash` |
| 10 | `cloak-of-levitation-reliquary` | Витрина Плаща Левитации / Crimson Cloak of Levitation glass reliquary bust | P0 | hero | `1.05×1.05×2.25` → `67.5` | `perimeter_north` | 10000 | `custom_tripo` |
| 11 | `emerald-parlor-armchair` | Изумрудное кресло гостиной / Tufted emerald velvet Victorian reading armchair | P0 | hero | `0.9×0.92×1.15` → `34.5` | `perimeter_west` | 6000 | `reuse_existing` |
| 12 | `arcane-banquet-artifact-table` | Стол артефактов ЮВ галереи / Long dark-oak Sanctum artifact banquet table | P0 | hero | `2.8×1.05×0.82` → `24.6` | `perimeter_east` | 5500 | `free_direct` |
| 13 | `brownstone-stoop-cutaway-skirt` | Южный срез браунстоуна / Low cutaway brownstone sill and cellar drop | P0 | backdrop | `11.0×1.8×0.7` → `21` | `perimeter_south` | 9000 | `blender_procedural` |
| 14 | `tactical-item-slots-plate` | 6 слотов жетонов предметов / Marvel Battlefield Item token slot markers (6) | P0 | dressing | `0.85×0.85×0.02` → `0.6` | `plate_baked` | 120 | `blender_procedural` |
| 15 | `antique-terrestrial-globe` | Антикварный глобус / Victorian antique terrestrial globe on stand | P1 | dressing | `0.58×0.58×1.1` → `33` | `perimeter_west` | 5000 | `free_direct` |
| 16 | `oriental-lacquer-cabinet` | Восточный шкаф Камар-Таджа / Ornate carved Asian lacquer curiosity cabinet | P1 | hero | `1.35×0.58×1.95` → `58.5` | `perimeter_north` | 7000 | `free_direct` |
| 17 | `oriental-folding-screen` | Резная восточная ширма / Carved wooden Asian folding screen divider | P1 | dressing | `2.1×0.45×1.95` → `58.5` | `perimeter_north` | 5500 | `free_direct` |
| 18 | `parlor-round-occult-table` | Круглый столик гостиной / Round turned-pedestal mahogany reading table | P1 | dressing | `0.95×0.95×0.76` → `22.8` | `perimeter_west` | 3500 | `free_direct` |
| 19 | `overturned-library-bookcase` | Опрокинутый книжный шкаф / Battle-toppled bookcase with spilled grimoires | P1 | dressing | `1.9×1.25×0.72` → `21.6` | `perimeter_west` | 6000 | `reuse_existing` |
| 20 | `floor-brass-candelabra` | Латунный напольный канделябр / Tarnished brass Sanctum candelabra with tapers | P1 | animated | `0.46×0.46×1.25` → `37.5` | `perimeter_west` | 3500 | `free_kitbash` |
| 21 | `sanctum-ornate-chandelier` | Викторианско-восточная люстра / Ornate antique brass and crystal gallery chandelier | P1 | animated | `1.1×1.1×1.25` → `37.5` | `perimeter_north` | 6000 | `reuse_existing` |
| 22 | `occult-weapon-relic-rack` | Стенд ритуального оружия / Antique mystical sword, katana and shield display | P1 | dressing | `1.2×0.45×1.65` → `49.5` | `perimeter_east` | 6500 | `free_direct` |
| 23 | `gilded-gallery-portrait` | Золочёные картины и зеркало / Gilded antique occult oil paintings and mirror | P1 | dressing | `1.1×0.14×1.4` → `42` | `perimeter_north` | 3200 | `reuse_existing` |
| 24 | `gothic-stone-guardian-statue` | Каменная статуя и бюст / Weathered gothic stone guardian statue and marble bust | P1 | dressing | `0.65×0.65×1.75` → `52.5` | `perimeter_east` | 6000 | `free_direct` |
| 25 | `antique-brass-vessels` | Ритуальные латунные сосуды / Antique brass ritual urns, chalices and diya lantern | P1 | dressing | `0.85×0.65×0.72` → `21.6` | `perimeter_all` | 4500 | `free_direct` |
| 26 | `arcane-grandfather-clock` | Напольные часы-астрограф / Antique walnut moon-phase grandfather clock | P1 | animated | `0.58×0.38×2.25` → `67.5` | `perimeter_north` | 6000 | `reuse_existing` |
| 27 | `study-writing-desk` | Письменный стол-консоль / Carved mahogany arcane study console desk | P1 | dressing | `1.35×0.65×0.85` → `25.5` | `perimeter_west` | 5000 | `reuse_existing` |
| 28 | `broken-stone-rubble-clusters` | Обломки каменной кладки / Fractured limestone and ceiling plaster battle rubble | P1 | dressing | `1.9×1.5×0.62` → `18.6` | `perimeter_east` | 3500 | `blender_procedural` |
| 29 | `sanctum-brass-wall-sconce` | Настенное латунное бра / Antique brass wall sconce and museum copper hand lamp | P1 | animated | `0.35×0.32×0.55` → `16.5` | `perimeter_all` | 3000 | `free_direct` |
| 30 | `crimson-velvet-sofa` | Бархатный викторианский диван / Tufted crimson velvet Victorian parlor sofa | P2 | dressing | `1.95×0.88×0.92` → `27.6` | `perimeter_west` | 7000 | `reuse_existing` |
| 31 | `carved-wooden-study-chair` | Резной стул библиотеки / Carved walnut library and artifact-hall chair | P2 | dressing | `0.55×0.58×1.12` → `33.6` | `perimeter_east` | 3800 | `reuse_existing` |
| 32 | `alchemical-glassware-set` | Алхимические приборы / Antique brass microscope and alchemical glassware | P2 | dressing | `0.75×0.55×0.62` → `18.6` | `perimeter_north` | 3800 | `free_direct` |
| 33 | `arcane-navigation-relics` | Компас, лупа и часы / Antique brass compass, magnifier and pocket watch | P2 | dressing | `0.42×0.38×0.16` → `4.8` | `perimeter_west` | 2500 | `free_direct` |
| 34 | `mystic-curiosity-chest` | Кованый сундук реликвий / Iron-bound mystic relic chest and leather trunk | P2 | dressing | `1.05×0.62×0.72` → `21.6` | `perimeter_east` | 3800 | `free_direct` |
| 35 | `chinese-porcelain-vase` | Антикварная фарфоровая ваза / Antique patterned glazed ceramic sanctuary vase | P2 | dressing | `0.45×0.45×0.92` → `27.6` | `perimeter_east` | 2800 | `free_direct` |
| 36 | `mantel-shelf-clock` | Каминные часы / Antique carved mahogany mantel shelf clock | P2 | dressing | `0.48×0.24×0.42` → `12.6` | `perimeter_west` | 2400 | `free_direct` |
| 37 | `spilled-grimoire-piles` | Россыпи древних гримуаров / Scattered piles of antique leather arcane tomes | P2 | dressing | `0.55×0.45×0.42` → `12.6` | `perimeter_south` | 2600 | `free_direct` |
| 38 | `greenwich-village-streetlamp` | Уличный фонарь Бликер-стрит / Greenwich Village wrought-iron sidewalk lamp post | P2 | animated | `0.46×0.46×2.95` → `88.5` | `perimeter_west` | 3200 | `free_direct` |
| 39 | `wrought-iron-townhouse-rail` | Кованая ограда таунхауса / Forged iron Greenwich Village brownstone gate | P2 | backdrop | `3.2×0.35×2.2` → `66` | `perimeter_north` | 6800 | `reuse_existing` |
| 40 | `dimensional-rift-embers` | Астральный вихрь и искры / Outer arcane mandala motes and astral shimmer | P2 | animated | `2.4×2.4×1.2` → `36` | `perimeter_north` | 600 | `blender_procedural` |

**Сводка маршрутов**: `free_direct` — **17**, `reuse_existing` — **10**, `blender_procedural` — **7**, `free_kitbash` — **5**, `custom_tripo` — **1** (`cloak-of-levitation-reliquary`).

---

## §7. Реестр проверенных бесплатных 3D-ассетов (CC0 / CC BY 4.0)

> **Контроль NoAI и гейт Sketchfab**: 10 моделей повторно использованы из `tools/art/map_surface/mapkit_polyhaven.json` (CC0-1.0); 23 доп. группы моделей Poly Haven проверены по живому API `api.polyhaven.com/assets?t=models` (CC0-1.0); 8 моделей Sketchfab (вкл. музейные сканы Ягеллонского университета и Портлендского музея) проверены 2026-12-04 по `api.sketchfab.com/v3/search` (`isDownloadable=true`, CC BY 4.0, 0 тегов `noai`/`stylized`/`cartoon`/`toy`/`lowpoly`). Перед загрузкой бинарников Sketchfab обязательно повторно проверить `tags` на `/v3/models/<uid>`.

| Ключ в `sourcing.json` | Источник | Лицензия | NoAI | Целевые пропсы | Ссылка и заметки |
|---|---|---|---|---|---|
| `reuse-ph-*` (10 ключей) + `reuse-fab-ai-allowed-packs` | Проект (`MapKitLibrary`, `CREDITS-fab.md`) | CC0-1.0 / Personal + CC BY 4.0 | ОК | `occult-library-bookcase`, `overturned-library-bookcase`, `emerald-parlor-armchair`, `sanctum-ornate-chandelier`, `gilded-gallery-portrait`, `arcane-grandfather-clock`, `study-writing-desk`, `crimson-velvet-sofa`, `carved-wooden-study-chair`, `wrought-iron-townhouse-rail`, `sanctum-masonry-fireplace`, `dimensional-rift-embers` | Уже в проекте из пайплайна Баскервиль-холла! |
| `ext-sf-spiral-staircase` | Sketchfab (Every 3D) | CC BY 4.0 | ОК | `grand-curving-staircase` | `https://sketchfab.com/3d-models/none-023013dfbcd946a3a0827f623d34a294` — сборка СВ изогнутой лестницы |
| `ext-sf-victorian-fireplace` | Sketchfab (wolfgar74) | CC BY 4.0 | ОК | `sanctum-masonry-fireplace` | `https://sketchfab.com/3d-models/none-7154a82dc7844075996c65aeb508bfd5` — западный камин |
| `ext-sf-museum-display-case`, `ext-sf-curiosity-skull-cabinet` | Sketchfab (chronickev, MightyPinecone) | CC BY 4.0 | ОК | `relic-glass-display-case` | `f0ab6595ba874a6ab6b3f40ca8935736`, `fbcabe902d2145f191836a39dc3a7414` — музейные витрины артефактов |
| `ext-sf-armillary-sphere`, `ext-sf-armillary-museum-1771` | Sketchfab (ChloeRobynSmith, Virtual Museums of Małopolska) | CC BY 4.0 | ОК | `celestial-armillary-sphere` | `22e92fc349eb4f8f9091d9d081d57177`, `41e23659c75241459eec6477d9e77c93` (музейный скан 1771 г.) |
| `ext-sf-antique-globe` | Sketchfab (Matthew Collings) | CC BY 4.0 | ОК | `antique-terrestrial-globe` | `https://sketchfab.com/3d-models/none-78b47132c6be42bcb664545a69b380d9` — 745 лайков, 6.7k faces |
| `ext-sf-museum-copper-lamp` | Sketchfab (Portland Museum) | CC BY 4.0 | ОК | `sanctum-brass-wall-sconce` | `https://sketchfab.com/3d-models/none-991c65a148c34c8183a84fecc2c9f99b` — музейный медный фонарь |
| `ext-ph-book-sets`, `ext-ph-chinese-*`, `ext-ph-green-chair-01`, `ext-ph-wooden-tables`, `ext-ph-round-wooden-tables`, `ext-ph-brass-*`, `ext-ph-lantern-and-chinese-chandelier`, `ext-ph-antique-weapons-set`, `ext-ph-frame-01-and-mirror`, `ext-ph-gothic-statue-and-bust`, `ext-ph-classic-nightstand`, `ext-ph-industrial-wall-sconce`, `ext-ph-alchemy-and-microscope`, `ext-ph-arcane-instruments-cluster`, `ext-ph-treasure-chest-and-suitcase`, `ext-ph-antique-ceramic-vase-01`, `ext-ph-mantel-clock-01`, `ext-ph-street-lamp-01` | Poly Haven | CC0-1.0 | ОК | 22 целевых пропса библиотеки, зала реликвий и гостиной | Полные URL в `sourcing.json` |
| `custom-cloak-reliquary` | Кастом (Gemini → Tripo → Blender) | Internal | ОК | `cloak-of-levitation-reliquary` | Единственный кастомный скульпт (витрина алого Плаща Левитации) |

- **EN-поисковые запросы для добора**: `"victorian occult library mahogany PBR"`, `"brass armillary sphere museum scan CC0"`, `"greenwich village brownstone townhouse facade"`, `"antique relic glass display vitrine"`.

---

## §8. Черновик профиля `S08ArtBoardProfiles.json` и QA-чеклист

### 8.1 Черновик светового профиля (`sanctum-midnight`) и записи доски (`sanctum-original`)
```json
{
  "lightProfile": {
    "id": "sanctum-midnight",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": {
      "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
      "intensity": 3.2, "colorLinear": [0.58, 0.68, 0.96], "castShadows": true,
      "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
    },
    "sky": {
      "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
      "lowerHemisphereIsBlack": false, "intensity": 2.4, "colorLinear": [0.50, 0.60, 0.90]
    },
    "fog": {
      "colorLinear": [0.12, 0.15, 0.26], "density": 0.26, "heightFalloff": 0.24,
      "heightZ": -260, "startDistanceUU": 2860, "endDistanceUU": 6200, "maxOpacity": 0.68
    },
    "mapGrade": {
      "nightEV": -0.26, "nightSaturation": 0.84, "lift": 1.58,
      "nightTintLinear": [1.01, 0.99, 0.98], "maskSaturation": 1.36,
      "liftSaturation": 1.24, "maskInverseTintLinear": [1.03, 1.0, 0.93]
    },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": {
      "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
      "key": { "lux": 24.0, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.25, "contactShadowLength": 0.1 },
      "rim": { "lux": 11.0, "colorSrgb": "#B8CCFF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.48 },
      "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
    },
    "points": [
      { "name": "bleecker-moon-fill", "role": "cool", "at": [0.0, 0.0, 720], "intensity": 195, "radiusUU": 1250, "colorLinear": [0.76, 0.84, 1.0] }
    ]
  },
  "boardDraft": {
    "id": "sanctum-original",
    "surface": "map-image",
    "srcSize": [1337, 866],
    "uuPerPx": 0.666667,
    "k1DistanceMul": 1.25,
    "mapFrame": { "kit": "frame-002" },
    "conceptPaste": { "default": "on", "mode": "lit3d" },
    "expect": { "spaces": 29, "zones": 7, "itemSlots": { "scheme": 3, "combatVersatile": 3 } },
    "zoneIconSrgb": {
      "blue": "#6A8A9C", "green": "#557A50", "red": "#B04136",
      "yellow": "#E8C378", "violet": "#6D629B", "orange": "#B57432", "brown": "#6C5B4F"
    }
  }
}
```

### 8.2 Чеклист QA при сборке и приёмке
- [ ] **Logo Paint-Out**: `UNMATCHED | SANCTUM SANCTORUM` (ЮЗ) и `MARVEL` (ЮВ) удалены на `T_SanctumSanctorum_Map_BC_4K`.
- [ ] **`layout_check.py`**: 0 пропсов/эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; южный срез (`brownstone-stoop-cutaway-skirt`, `spilled-grimoire-piles`, обломки) строго `≤ 25 UU`; клиренс `≥ 4 px` от всех 29 клеток и 6 слотов предметов на K1 и зумах `300..2880.2 UU`.
- [ ] **Свет и читаемость (`T1/T2/T3/D3/G5`)**: `1` Directional `[-55,30,0]` + `6` Point Lights (`EV100=2.05`, `litPedestal=false`); калиброванные зоны `red (#B04136)` ↔ `orange (#B57432)` = `31.20` (вместо сырых `19.84`), минимальная пара `green ↔ brown = 29.41 ≥ 23.2`; золотое кольцо `#FFC857` на жёлтой Печати Вишанти защищено контуром `strokeUU: 1.5` (`#14110C`).
- [ ] **Производительность (`EN-15/G8`)**: K1 GPU `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарно `≤ 450k` трис, 60 FPS.
- [ ] **Атрибуция и NoAI**: 0 ассетов NoAI; 8 CC BY 4.0 моделей Sketchfab занесены в `CREDITS` после повторной проверки `tags`.
