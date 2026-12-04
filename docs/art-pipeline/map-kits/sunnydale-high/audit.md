# Аудит и производственный чертёж карты: Sunnydale High (Школа Саннидейла)

- **Статус**: Визуальный аудит эскиза, каталог пропсов (38) и манифест реальных проверенных бесплатных 3D/PBR ассетов (`batch-buffy`)
- **Дата аудита**: 2026-12-04
- **Визуальный эталон**: Marmoreal (`docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K1-1920x1080.jpg`) + Sherwood Forest (золотой час) + Baskerville Manor (`lit3d`) + правила `ENV-MAPS-PLAN.md` / `ENV-BACKDROP-RULES.md` / `ENV-HERO-LIGHT.md`
- **Связанные файлы**: [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`)

---

## §1. Изучение локации и визуальный аудит эскиза

### 1.1 Идентификация карты и статус в репозитории
- **Ключ / Slug**: `sunnydale-high`
- **Название EN / RU**: Sunnydale High / Школа Саннидейла
- **Набор Unmatched**: *Unmatched: Buffy the Vampire Slayer*
- **Герои набора**: Angel (Ангел), Buffy (Баффи), Spike (Спайк), Willow (Уиллоу)
- **Ссылочный эскиз каталога**: `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/5lMUyg19O1xOwO2Ocq_dT.webp` (`1337×866 px`, формат 2–4 игроков, `420×275 мм`, `scrapedId: 9`; в git не коммитится по ENV-U3).
- **Официальная топология**: **31 игровая клетка**, **6 зон**, **4 стартовые позиции (`1`–`4`)**. Специальных тайных проходов или жетонов предметов нет — тактическую глубину задаёт диагональное разделение на три крыла с узкими дверными горлышками и многозональным центральным двором. В `backend/prisma/fixtures/boards/`, `S08ArtBoardProfiles.json` и `EnvLayouts/` карта ещё не заведена.
- **Логотипы для обязательного logo paint-out**:
  1. Нижний левый угол — плашка `UNMATCHED | SUNNYDALE HIGH` (закрашивается продолжением багрового пола коридора и угла школьного шкафчика).
  2. Верхний правый угол — готическая надпись `Buffy the vampire slayer` (закрашивается продолжением зелёного ковра/пола и верхних книжных полок библиотеки).
  3. Нижний правый угол — мелкая строка копирайта `TM & © Twentieth Century Fox Film Corporation. All rights reserved.` (закрашивается продолжением листьев пальмы и тёплой плитки ЮВ двора).

### 1.2 Полный визуальный разбор 6 зон (31 клетка) по эскизу `sunnydale-high.webp`
Диагональный архитектурный разрез (~45°) калифорнийской старшей школы конца 1990-х объединяет интерьерные коридоры и библиотеку Джайлза с открытым солнечным школьным двором:

| # | Ключ зоны | Опорный HEX (калибр.) | Паттерн внутри кругов | Клеток (вкл. мультизоны) | Локация на эскизе |
|---|---|---|---|---|---|
| 1 | `red` | `#BA352E` *(сырой `#C13E35`)* | Потёртый багрово-терракотовый терраццо с мелкими рисками | 8 (5 чистых + 3 мульти; **Старт `1`** в центре коридора) | Главные школьные коридоры СЗ/Запада со шкафчиками и арочным входом |
| 2 | `pink` | `#C26E84` *(сырой `#BA6A79`)* | Мелкозернистый пыльно-розовый линолеум | 5 (2 чистые + 3 мульти, в т.ч. 3-цветная клетка у ЮЗ лестницы) | Боковые ниши классов, западный вестибюль и ЮЗ коридор у открытых шкафчиков |
| 3 | `violet` | `#786387` *(сырой `#7D6982`)* | Лавандово-сливовый тон с силуэтами книжных полок | 6 (5 чистых + 1 `red`/`violet`; **Старт `3`** у северного входа) | Знаменитая **библиотека Джайлза** над Адской Пастью (СВ крыло) |
| 4 | `green` | `#6B9954` *(сырой `#7EA561`)* | Затенённая зелёная штриховка травы/террасы | 6 (3 чистые + 3 мульти; **Старт `4`** на ЮЗ террасе) | Приподнятая затенённая терраса двора с крупной пальмой и скамьями |
| 5 | `gray` | `#92ABA8` *(сырой `#95ADA7`)* | Трещиноватый серо-бирюзовый камень/бетон | 9 (1 чистая + 8 мульти — кольцо вокруг фонтана и ступеней) | Центральное каменное кольцо вокруг восьмиугольного фонтана и лестничные переходы |
| 6 | `yellow` | `#E2C56A` *(сырой `#F4E08B`)* | Солнечный золотисто-песчаный бетон плаца | 9 (4 чистые + 5 `yellow`/`gray`; **Старт `2`** на ЮВ) | Залитый калифорнийским солнцем внутренний двор (quad) с пальмами на Востоке и ЮВ |

*(Итого уникальных клеток: `5 (red) + 2 (pink) + 2 (red/pink) + 1 (red/violet) + 5 (violet) + 3 (green) + 2 (green/gray) + 1 (pink/green/gray) + 1 (gray) + 5 (yellow/gray) + 4 (yellow) = 31` — 100% совпадение с каталогом.)*

### 1.3 Ключевые ориентиры (Landmarks) и лор *Buffy the Vampire Slayer*
1. **Центральный восьмиугольный фонтан (Center Hellmouth Fountain)**: прямо в сердце двора на стыке `green`, `gray` и `yellow` стоит восьмиугольный каменный фонтан, в зеленоватой воде которого читается зловещий демонический вихрь/лик — прямой намёк на **Адскую Пасть (Hellmouth)**, открывающуюся под школой Саннидейла.
2. **Западные школьные коридоры и бирюзовые шкафчики (NW / W / SW Hallways)**: тёплые охристые стены, багровый коридорный пол, тёмные двустворчатые двери с полукруглой фрамугой в СЗ углу, три плотных ряда **выцветших бирюзово-зелёных металлических шкафчиков (`#2E7D6F`)**, часть дверец приоткрыта, а у ЮЗ шкафчиков на пол вывалились школьный рюкзак и тетради.
3. **Северо-восточная библиотека Джайлза (NE Hellmouth Library)**: диагональный зал с зеленовато-бирюзовым освещением, длинными рядами деревянных книжных полок с цветными корешками, центральной зоной исследований банды Скуби и двумя дверными выходами — в верхний коридор (`red/violet`) и прямо по ступеням во двор (`violet → yellow`). В 3D-периметре библиотеку дополняют каноничные **стальная книжная клетка**, **оружейный сундук Наблюдателя** (арбалет, топор, осиновые колья), верхний деревянный **мезонин** и кабинет Джайлза с ноутбуком Уиллоу.
4. **Калифорнийский внутренний двор (Central & SE Quad)**: диагональные каменные ступени и подпорная стенка отделяют тенистую зелёную террасу с деревянной скамьёй и раскидистой пальмой от залитого предзакатным золотом ЮВ плаца, обрамлённого ещё тремя пальмами и стрижеными живыми изгородями.

---

## §2. Пространственная и диорамная анатомия

### 2.1 Игровая плита, рамка и поднос
- **Игровая плита (`map-image`)**: `1337×866 px` при **`2/3 UU/px` = `891.333 × 577.333 UU`** на `Z = -0.5 UU`. Все 31 клетка, внутренний восьмиугольный фонтан, диагональные ступени и внутренняя разметка коридоров живут на `T_SunnydaleHigh_Map_BC_4K` + `GameMask_4K` + `GameSDF_4K` + `SpaceID_4K`, чтобы не мешать миниатюрам и путям перемещения.
- **Рамка диорамы (`ASSET-MAP-FRAME-002`)**: `frameUU = 24 UU` (`|X| ≤ 469.667`, `|Y| ≤ 312.667`). Дерево рамки (`M_MapFrameWood`) тонируется в тёмный библиотечный дуб Джайлза (`valueScaleSrgb 0.70`, `saturation 0.76`), железные скобы `MI_MapFrame002_Iron` (`+2 UU`, `ΔL* ≥ 19.5`) отбивают игровую плиту от внешнего кампуса.
- **Поднос диорамы (`T2`)**: `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU`, `top Z = -3 UU`. Фартуки: Север `-Y = 202.33 UU`, Юг `+Y = 112.33 UU`, Запад/Восток `±X = 310.33 UU`. **Жёсткое ограничение ближней южной полосы (`Y > 312.67`, `|X| < 469.67`): высота пропсов строго `≤ 25 UU` над `Z = 0`!**

### 2.2 Композиция периметра (N / S / E / W)
| Фартук | Композиционная роль | Высоты пропсов (игровые UU, `×0.3`) | Ключевые пропсы |
|---|---|---|---|
| **Север (`-Y`)** | Фасад испанской миссии, библиотека Джайлза и кабинет химии | `60–156 UU` (2–2.9× фигурки `55 UU`) | Слева — фасад `spanish-mission-school-facade` с терракотовой черепицей, витрина кубков `razorbacks-trophy-display-case`, кабинет химии `science-lab-chemistry-bench` и меловая доска `classroom-rolling-chalkboard`; справа (СВ библиотека) — стеллажи `hellmouth-library-bookcase-stacks`, мезонин `library-mezzanine-balustrade`, стальная книжная клетка `library-iron-book-cage`, исследовательский стол `library-central-research-table`, сундук Наблюдателя `giles-watchers-weapons-chest`, кабинет `giles-office-cabinet-and-desk`, книжная тележка, свечи и AV-проектор. |
| **Запад (`-X`)** | Школьные коридоры, шкафчики и входная арка | `25–102 UU` (понижение к ЮЗ) | Двустворчатые двери `arched-transom-double-doors`, ряды бирюзовых шкафчиков `oxidized-teal-school-lockers`, потолочные светильники `fluorescent-hallway-troffers`, питьевой фонтанчик `hallway-drinking-fountain`, таксофон `hallway-payphone-alcove`, доска объявлений, парта `classroom-student-desk-and-chair`, брошенный рюкзак `spilled-student-backpack-and-binders`, урна/знак уборщика и внешняя велопарковка `campus-bicycle-rack-and-bikes`. |
| **Восток (`+X`)** | Солнечный калифорнийский двор (quad), пальмы и спортплощадка | `23–144 UU` (пальмы сжаты `0.2×`) | Калифорнийские пальмы `california-date-palm-tree` (144 UU), эхо-альков фонтана `hellmouth-octagonal-courtyard-fountain` с изумрудной рябью, ступенчатая терраса `courtyard-concrete-steps-and-terrace`, деревянные скамьи `courtyard-wooden-park-bench`, стол-пикник `quad-lunch-picnic-table`, бумбокс 1990-х, терракотовые вазоны, уличный щит `gym-outdoor-basketball-hoop`, ограда `school-perimeter-chainlink-gate` и фонарь `campus-globe-lamp-post`. |
| **Юг (`+Y`, ближний)** | **Строго `≤ 25 UU` над `Z = 0`!** Срез двора и разлом Адской Пасти | `0..21.6 UU` над `Z=0`; вниз `Z = -3 → -250 UU` | Низкий бордюр южного двора `sunnydale-south-campus-curb-skirt` (`+21.6 UU` над `Z=0`), низкие кусты `california-courtyard-hedges-and-shrubs` (`≤ 23.4 UU`) и опавшие листья пальм `south-quad-fallen-fronds-and-debris` (`+16.5 UU`); ниже `Z = -3` стена уходит в тёмный скальный разлом Адской Пасти со слабыми изумрудными прожилками в сумеречном тумане. |

### 2.3 Выбор режима задника и инварианты `layout_check.py`
- **Рекомендуемый режим**: **`lit3d`** (аналогично Баскервиль-холлу и Сарпедону P8): многоуровневый диагональный разрез коридоров, двухъярусной библиотеки с клеткой и раскидистых калифорнийских пальм даёт убедительный параллакс на K2×1.6 и K2×2.5 без разрывов плоской вклейки. Профиль отката — `paste`.
- **Инварианты**: 0 pivot пропсов и 0 эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; ближняя южная полоса строго `≤ 25 UU`; клиренс `≥ 4 px` от всех 31 клетки на K1 (`D0 = 2340.2 UU`) и зумах `300..2880.2 UU`; тени от западного фасада и пальм при `[-55, 30, 0]` не ложатся на игровые круги.

---

## §3. Поверхности, PBR-палитра материалов и микро-сторителлинг

### 3.1 Художественная планка и повторное использование `material-library`
Стиль — **фотореалистичная предзакатная PBR-диорама калифорнийской школы конца 1990-х** (НИКАКОГО мультяшного пластика или плоского low-poly!): матовая охристая штукатурка (`Roughness 0.78–0.92`), выгоревшая терракотовая черепица (`0.70–0.86`), слегка притёртый багровый коридорный терраццо (`0.36–0.52`), сколотая бирюзовая краска шкафчиков (`0.32–0.58`), тёплый потёртый дуб библиотеки (`0.42–0.65`) и выжженный солнцем бетон плаца (`0.72–0.90`).

- **Повторно используемые CC0-наборы из `docs/art-pipeline/material-library/sources.json` (18)**: `Wood051`, `Wood066`, `Planks023A`, `Bark012`, `Grass005`, `Moss002`, `Ground076`, `LeafSet024`, `Rock058`, `Metal038`, `Metal009`, `Metal012`, `Metal048A`, `Metal042A`, `Metal008`, `Leather030`, `Fabric030`, `Fabric061` (+ процедурная нормаль `water_ripple`).

### 3.2 Новые проверенные CC0 PBR-текстуры (AmbientCG & Poly Haven 2K)
Все 11 ID проверены по живым API AmbientCG и Poly Haven 2026-12-04 (0 дубликатов с `sources.json`):
- `PaintedPlaster017` (AmbientCG) — выгоревшая охристая калифорнийская штукатурка стен и арок.
- `RoofingTiles013A` (AmbientCG) — испанская терракотовая черепица северного школьного корпуса.
- `Terrazzo013` (AmbientCG) — потёртый школьный терраццо коридоров (тонируется в багровый и пыльно-розовый).
- `Concrete034` & `Concrete046` (AmbientCG) — светлый кампусный бетон, ступени и бордюр Южного двора.
- `PaintedMetal004` & `PaintedMetal006` (AmbientCG) — поцарапанный бирюзовый металл шкафчиков и белая/красная эмаль светильников и сигнализации.
- `Rock064` & `Leaking012A` (AmbientCG) — замшелый известняк фонтана/разлома Адской Пасти и потёки дождя под карнизами.
- `concrete_pavers_02` & `book_pattern` (Poly Haven CC0) — трещиноватые плиты кольца фонтана и плотные книжные ряды библиотеки.

### 3.3 Микро-сторителлинг и переходы
- **Переходы**: гладкий багровый терраццо коридоров с резиновыми плинтусами → бетонный порог арочных дверей → затенённые плиты террасы с сухими опавшими листьями пальм → влажный замшелый борт фонтана Адской Пасти; внутри библиотеки — контраст школьной бюрократии (ноутбук 1990-х, тележка, кубки Рейзорбэкс) со средневековым арсеналом Наблюдателя (арбалет, осиновые колья, кожаные гримуары и оплывшие свечи).

---

## §4. Архитектура освещения и читаемость игрового поля

### 4.1 Базовый риг света (строгий бюджет: 1 Directional + 6 Point Lights, `EV100 = 2.05`)
Все 5 практических источников раскладки строго вне рамки (`|X| > 471.67` или `|Y| > 314.67`), `Jaccard < 0.5`:

| Источник | Тип / Роль | Позиция / Вращение | Интенсивность / Радиус | Цвет | Мерцание / Примечание |
|---|---|---|---|---|---|
| `key` | Directional (тени ВКЛ, CSM `3600 UU`, 2 каскада) | rot `[-55, 30, 0]` | `4.8 lux` | linear `[1.00, 0.88, 0.72]` | Калифорнийское предзакатное солнце (золотой час без пересвета `yellow`), `contactShadowLength: 0.1` |
| `sky` | Movable SkyLight (`TC_S08_AmbientDome`) | — | `2.5` | linear `[0.64, 0.76, 0.98]` | Прохладное предсумеречное небо в тенях двора, `lowerHemisphereIsBlack: false` |
| `california-afternoon-fill` | Point #1 (профиль, без теней) | `[0, 0, 740]` | `175 cd` / `r 1250 UU` | linear `[0.92, 0.90, 0.86]` | Базовый мягкий небесный купол (`surround/map ≈ 0.65`) |
| `west-hallway-fluorescent` | Point #2 (раскладка, холодный) | `[-510, -110, 125]` | `46 cd` / `r 410 UU` | `#E8F4E6` | Люминесцентные лампы западного коридора, `amp 0.05 @ 5.1 Hz` |
| `sw-locker-sconce-warm` | Point #3 (раскладка, тёплый) | `[-495, 195, 108]` | `42 cd` / `r 380 UU` | `#FFB060` | Тёплый закатный отсвет и табло выхода у ЮЗ шкафчиков, `amp 0.06 @ 4.1 Hz` |
| `ne-library-desk-amber` | Point #4 (раскладка, тёплый) | `[320, -345, 118]` | `56 cd` / `r 440 UU` | `#FFA84D` | Настольные латунные лампы и свечи библиотеки Джайлза, `amp 0.08 @ 3.7 Hz` |
| `hellmouth-fountain-eerie` | Point #5 (раскладка, изумрудный акцент) | `[510, -65, 95]` | `38 cd` / `r 390 UU` | `#5CE092` | Приглушённое мистическое свечение Адской Пасти на восточной террасе, `amp 0.14 @ 1.85 Hz` |
| `se-quad-golden-sun` | Point #6 (раскладка, тёплый) | `[515, 210, 140]` | `52 cd` / `r 420 UU` | `#FFBD59` | Предзакатный золотой отблеск на ЮВ пальмах и аркаде, `amp 0.04 @ 2.3 Hz` |

### 4.2 Подсветка миниатюр (`heroLight`, Channel 1 only, `litPedestal: false`)
- **H-key**: `12.0 lux`, `#FFF2E2`, `azimuthDeg: 60`, `elevationDeg: 42`, `aimHeight: 0.55`, конусы `22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.30`, `contactShadowLength: 0.1` — мягко лепит кожаный плащ Спайка и Ангела, светлые волосы Баффи и тёплую палитру Уиллоу без выбивания светлых зон (`D3 ≤ 0.5%`).
- **H-rim**: `5.5 lux`, `#BCD2FF`, `azimuthDeg: 165`, `elevationDeg: 22`, конусы `16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.55` — холодный предсумеречный контур отделяет тёмные фигуры от багровых и лавандовых кругов.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`.

### 4.3 `mapGrade`, `ExponentialHeightFog` и точный CIELAB-аудит `ΔE76 ≥ 23.2`
- **`mapGrade`**: `nightEV: -0.22`, `nightSaturation: 0.88`, `lift: 1.38`, `nightTintLinear: [1.01, 0.99, 0.97]`, `maskSaturation: 1.24`, `liftSaturation: 1.15`, `maskInverseTintLinear: [0.99, 1.00, 1.02]`.
- **`ExponentialHeightFog`**: `colorLinear: [0.16, 0.19, 0.30]`, `density: 0.22`, `heightFalloff: 0.25`, `heightZ: -240`, `startDistanceUU: 2860`, `endDistanceUU: 6400`, `maxOpacity: 0.55`, volumetric OFF (показывает фиолетово-синие калифорнийские сумерки и разлом Адской Пасти за краем подноса).
- **Точные значения CIELAB `ΔE76` (6 зон, замер по `sunnydale-high.webp` + калибровка)**:
  1. На сыром эскизе минимальная пара: `pink (#BA6A79)` ↔ `violet (#7D6982)` = **`27.56`** (не смежные); ближайшие смежные пары — `green (#7EA561)` ↔ `gray (#95ADA7)` = **`35.16`**, `red (#C13E35)` ↔ `pink (#BA6A79)` = **`35.27`**, `green` ↔ `yellow (#F4E08B)` = **`35.71`**.
  2. После калибровки `T_SunnydaleHigh_Map_BC_4K` + `zoneIconSrgb` (`red #BA352E`, `pink #C26E84`, `violet #786387`, `green #6B9954`, `gray #92ABA8`, `yellow #E2C56A`): минимальная пара `pink ↔ violet` поднимается до **`30.12`**, смежные пары: `green ↔ gray = 39.22`, `red ↔ pink = 39.24`, `green ↔ yellow = 39.38`, `violet ↔ gray = 37.20`, `gray ↔ yellow = 52.40` — **все 15 пар `≥ 30.12 >> 23.2`**!
  3. **Ключевой выявленный UI/клиппинг-риск**: сырая зона `yellow (#F4E08B)` имеет высокую яркость `L* = 89.12` и малый контраст к золотому кольцу хода `#FFC857` (`ΔE76 = 22.83 < 23.2`, риск клиппинга `D3 > 0.5%` под тёплым солнцем). *Решение*: приглушаем альбедо `yellow` до `#E2C56A` (`L* = 80.26`), удерживаем `key = 4.8 lux` и `nightEV = -0.22`, и обязательно включаем тёмный контур колец `reach.strokeUU: 1.5` (`#14110C` даёт `ΔL* = 75.06 >> 30` на `yellow`!).

---

## §5. Живое движение, внешние VFX и Ambient SFX

### 5.1 VFX и анимации (строго вне маркеров, `reducedMotion: "off"|"freeze"`)
- **Шейдер `AnimMask` RGBA (`T_SunnydaleHigh_ConceptAnim`, при откате на `paste`)**:
  - **R** — лёгкое мерцание коридорных люминесцентных ламп, настольных ламп библиотеки и кампусных фонарей (`6–14%`).
  - **G** — покачивание ветвей калифорнийских пальм и кустов двора (`ampPx 0.42 @ 0.24 Hz`, G7 `3–18%` в кронах, `≤ 0.1%` вне).
  - **B** — придонная изумрудная сумеречная дымка в разломе Адской Пасти под южным срезом (`opacity 0.20`, `panPxPerS [3.2, -0.8]`, `colorSrgb #1A3A34`).
  - **A** — зоны спавна сухих калифорнийских пылинок и изумрудных искр разлома вне рамки.
- **Внешние CPU Niagara-эмиттеры (`warmupS: 4.0`, заморожены в `-Bench`)**:
  1. `NS_Env_SunnydaleWarmDust` (×2, восточный и юго-восточный фартуки двора `X > 485 UU`, из `FreeParticle_SoftTofu`) — медленно кружащие золотые пылинки и сухие листики на предзакатном ветру (`≤ 26` частиц).
  2. `NS_Env_HellmouthSubterraneanWisps` (вдоль южного разлома Адской Пасти `Y > 335 UU, Z = -95 UU` и у восточного алькова фонтана `X > 500 UU`) — редкие бледно-изумрудные поднимающиеся искры-дымки без ореола (`≤ 18` точек).
  3. `NS_Env_FountainEmeraldRipple` (восточная терраса `X > 495 UU`, `WaterMaterials` + `T_Ground_WaterRipple_N`) — медленная концентрическая рябь воды в чаше фонтана.
- **Анимации акторов (`anims`)**: плавное WPO-колыхание крон `california-date-palm-tree` (`1.6° @ 0.28 Hz`) и кустов `california-courtyard-hedges-and-shrubs` (`1.1° @ 0.35 Hz`), лёгкое мерцание фитилей `occult-ritual-candles-and-tomes`.

### 5.2 Ambient SFX (`02-audio-design.md` §4.8, `Ambience` bus)
- **Музыкальная совместимость**: тоника **A** (A Dorian / A Minor, 90–98 BPM, дух гитарного калифорнийского инди-рока 1990-х и готического саспенса); расчистка `> 6 kHz` под шелест пальм/цикад и `200–700 Hz` под журчание фонтана.
- **Stereo bed** (90 с луп, `-38 LUFS`): тёплый калифорнийский вечерний бриз в листьях пальм, далёкие предзакатные цикады, приглушённое журчание фонтана на востоке и еле слышный 60-герцовый гул коридорных ламп на западе.
- **Точечные one-shots** (макс. **3**, `-30 ± 3 LUFS`, без звуков, похожих на удары/выстрелы боя):
  1. `sfx_sh_school_bell_distant` (интервал 65–140 с, pan `-0.55`, Запад) — далёкий приглушённый звонок окончания смены в пустом коридоре (мягкий реверб, не тревожный).
  2. `sfx_sh_palm_wind_gust` (интервал 20–48 с, pan `+0.60`, Восток) — сухой шелест пальмовых листьев порывом закатного ветра.
  3. `sfx_sh_hellmouth_whisper_hum` (интервал 45–110 с, pan `+0.15`, Юг/Центр) — едва различимый низкий мистический резонанс-вздох из глубины Адской Пасти (строго в тонике **A**).

---

## §6. Полный каталог пропсов (38 уникальных позиций)

100% соответствие ключей, приоритетов, ролей, размеров, лимитов треугольников и маршрутов с [props.json](props.json) и [sourcing.json](sourcing.json):

| # | Key | Название RU / EN | Приор. | Роль | `sizeM` (м) → `H` (UU) | Размещение | Tris cap | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---|---|---|
| 1 | `spanish-mission-school-facade` | Фасад школы в стиле испанской миссии / California Spanish-Colonial Revival school facade | P0 | backdrop | `6.4×0.9×5.2` → `156` | `perimeter_north` | 16000 | `blender_procedural` |
| 2 | `arched-transom-double-doors` | Двустворчатые двери с арочной фрамугой / Arched transom school hallway double doors | P0 | hero | `2.4×0.45×3.1` → `93` | `perimeter_west` | 6500 | `reuse_existing` |
| 3 | `oxidized-teal-school-lockers` | Ряд бирюзовых школьных шкафчиков / Oxidized teal steel high school locker bank | P0 | hero | `2.4×0.55×2.05` → `61.5` | `perimeter_west` | 6000 | `free_direct` |
| 4 | `hellmouth-library-bookcase-stacks` | Книжные стеллажи библиотеки Джайлза / Sunnydale High oak library bookcase stacks | P0 | hero | `1.8×0.55×2.65` → `79.5` | `perimeter_north` | 8000 | `reuse_existing` |
| 5 | `library-central-research-table` | Исследовательский стол банды Скуби / Library oak research table with desk lamp | P0 | hero | `2.6×1.25×0.85` → `25.5` | `perimeter_north` | 7500 | `free_kitbash` |
| 6 | `library-iron-book-cage` | Стальная книжная клетка библиотеки / Sunnydale Library steel-mesh archive book cage | P0 | hero | `2.8×1.8×2.85` → `85.5` | `perimeter_north` | 9500 | `blender_procedural` |
| 7 | `giles-watchers-weapons-chest` | Оружейный сундук Наблюдателя / Watcher's Council iron-bound Slayer weapons chest | P0 | hero | `1.15×0.65×0.82` → `24.6` | `perimeter_north` | 8500 | `free_kitbash` |
| 8 | `library-mezzanine-balustrade` | Мезонин и галерея библиотеки / Sunnydale Library upper mezzanine balcony and clerestory | P0 | backdrop | `5.2×0.55×2.4` → `72` | `perimeter_north` | 11000 | `blender_procedural` |
| 9 | `hellmouth-octagonal-courtyard-fountain` | Восьмиугольный фонтан Адской Пасти / Octagonal sandstone Hellmouth courtyard fountain | P0 | animated | `2.4×2.4×1.25` → `37.5` | `perimeter_east` | 9500 | `custom_tripo` |
| 10 | `california-date-palm-tree` | Калифорнийская финиковая пальма / Southern California courtyard date palm tree | P0 | animated | `4.2×4.2×7.2` → `144` *(0.2×)* | `perimeter_east` | 42000 | `free_direct` |
| 11 | `courtyard-concrete-steps-and-terrace` | Ступени и терраса школьного двора / Stepped California courtyard concrete terrace and planters | P0 | backdrop | `5.8×1.9×1.65` → `49.5` | `perimeter_east` | 9000 | `blender_procedural` |
| 12 | `sunnydale-south-campus-curb-skirt` | Южный срез двора и разлом Адской Пасти / South campus sandstone curb and subterranean Hellmouth rift skirt | P0 | backdrop | `11.4×1.85×0.72` → `21.6` | `perimeter_south` | 10000 | `blender_procedural` |
| 13 | `courtyard-wooden-park-bench` | Деревянная скамья школьного двора / Sun-bleached California campus slatted wooden bench | P1 | dressing | `1.85×0.68×0.88` → `26.4` | `perimeter_east` | 3800 | `free_direct` |
| 14 | `quad-lunch-picnic-table` | Школьный обеденный стол-пикник / Weathered California campus wooden lunch picnic table | P1 | hero | `1.9×1.55×0.78` → `23.4` | `perimeter_east` | 4200 | `free_direct` |
| 15 | `california-courtyard-hedges-and-shrubs` | Кусты и живые изгороди двора / Trimmed California boxwood hedges and courtyard shrubs | P1 | animated | `1.6×1.1×0.78` → `23.4` | `perimeter_all` | 6500 | `reuse_existing` |
| 16 | `campus-concrete-planter-urn` | Каменные и терракотовые вазоны двора / Spanish terracotta and concrete campus planters | P1 | dressing | `1.1×0.85×0.75` → `22.5` | `perimeter_east` | 3500 | `free_direct` |
| 17 | `campus-globe-lamp-post` | Фонарный столб школьного двора / California campus wrought-iron courtyard lamp post | P1 | animated | `0.55×0.55×3.4` → `102` | `perimeter_we_n` | 4200 | `free_direct` |
| 18 | `fluorescent-hallway-troffers` | Коридорные люминесцентные светильники / 1990s institutional ceiling fluorescent tube fixtures | P1 | animated | `1.4×0.35×0.18` → `5.4` | `perimeter_west` | 2200 | `free_direct` |
| 19 | `hallway-drinking-fountain` | Коридорный питьевой фонтанчик / Brushed stainless steel school hallway drinking fountain | P1 | dressing | `0.55×0.48×1.15` → `34.5` | `perimeter_west` | 3500 | `free_direct` |
| 20 | `razorbacks-trophy-display-case` | Витрина кубков «Саннидейл Рейзорбэкс» / Sunnydale Razorbacks hallway wood-and-glass trophy case | P1 | hero | `2.2×0.55×2.1` → `63` | `perimeter_north` | 6500 | `free_kitbash` |
| 21 | `classroom-student-desk-and-chair` | Школьная парта и стул 1990-х / 1990s American tubular-steel school desk and chair | P1 | dressing | `0.75×0.85×0.82` → `24.6` | `perimeter_west` | 3200 | `free_direct` |
| 22 | `science-lab-chemistry-bench` | Лабораторный стол кабинета химии / High school science lab bench with Bunsen burner and microscope | P1 | hero | `2.1×0.95×1.25` → `37.5` | `perimeter_north` | 7000 | `free_kitbash` |
| 23 | `classroom-rolling-chalkboard` | Школьная меловая доска / Wooden-framed green slate school chalkboard | P1 | dressing | `1.8×0.55×1.85` → `55.5` | `perimeter_north` | 2800 | `free_direct` |
| 24 | `library-rolling-book-cart` | Библиотечная тележка для книг / Steel rolling library book truck cart | P1 | dressing | `1.05×0.58×1.05` → `31.5` | `perimeter_north` | 4500 | `free_direct` |
| 25 | `giles-office-cabinet-and-desk` | Стол и шкаф кабинета Джайлза / Librarian office desk, archive cabinet and 1990s laptop | P1 | hero | `1.5×0.75×2.0` → `60` | `perimeter_north` | 7500 | `reuse_existing` |
| 26 | `occult-ritual-candles-and-tomes` | Ритуальные свечи и фолианты / Wax ritual taper candles and antique demonology tomes | P1 | animated | `0.65×0.55×0.52` → `15.6` | `perimeter_north` | 3200 | `free_direct` |
| 27 | `campus-bicycle-rack-and-bikes` | Школьная велопарковка / Galvanized steel schoolyard bike rack with 1990s bicycles | P1 | dressing | `2.3×1.1×1.05` → `31.5` | `perimeter_west` | 6000 | `free_direct` |
| 28 | `cork-hallway-bulletin-board` | Пробковая доска школьных объявлений / Framed school corridor cork bulletin board | P2 | dressing | `1.5×0.12×1.05` → `31.5` | `perimeter_west` | 1800 | `free_direct` |
| 29 | `hallway-fire-alarm-and-extinguisher` | Пожарная сигнализация и огнетушитель / Red hallway fire alarm pull-station and extinguisher | P2 | dressing | `0.45×0.32×0.85` → `25.5` | `perimeter_west` | 2400 | `free_direct` |
| 30 | `hallway-payphone-alcove` | Коридорный таксофон 1990-х / 1990s coin-operated school hallway wall payphone | P2 | dressing | `0.52×0.38×1.45` → `43.5` | `perimeter_west` | 3200 | `free_direct` |
| 31 | `spilled-student-backpack-and-binders` | Брошенный рюкзак и рассыпанные тетради / Dropped student canvas backpack and spilled school binders | P2 | dressing | `0.72×0.65×0.48` → `14.4` | `perimeter_west` | 2600 | `free_direct` |
| 32 | `janitor-wet-floor-sign-and-broom` | Знак «Мокрый пол», метла и урна / Janitorial wet floor sign, wooden broom and corridor trash bin | P2 | dressing | `0.85×0.65×1.25` → `37.5` | `perimeter_west` | 2800 | `free_direct` |
| 33 | `gym-outdoor-basketball-hoop` | Баскетбольный щит и инвентарь спортзала / Outdoor schoolyard basketball backboard and athletic gear | P2 | dressing | `1.85×1.1×3.35` → `100.5` | `perimeter_east` | 4800 | `free_direct` |
| 34 | `wall-school-clock-and-intercom` | Настенные школьные часы и интерком / Institutional round analog school wall clock and intercom | P2 | dressing | `0.42×0.14×0.42` → `12.6` | `perimeter_north` | 1600 | `free_direct` |
| 35 | `classroom-av-projector-and-screen` | Телевизор CRT и школьный проектор 1990-х / 1990s school AV television cart, projector and pull-down screen | P2 | dressing | `1.45×0.65×1.75` → `52.5` | `perimeter_north` | 4800 | `free_direct` |
| 36 | `school-perimeter-chainlink-gate` | Ограда школьной территории / Galvanized chainlink and iron California campus perimeter fence | P2 | backdrop | `3.6×0.35×2.2` → `66` | `perimeter_east` | 5500 | `free_direct` |
| 37 | `portable-90s-boombox-and-tapes` | Кассетный бумбокс 1990-х / 1990s dual-deck portable cassette boombox | P2 | dressing | `0.62×0.26×0.35` → `10.5` | `perimeter_east` | 2400 | `free_direct` |
| 38 | `south-quad-fallen-fronds-and-debris` | Опавшие листья пальм и глиняные осколки / Low-profile fallen palm debris, turf tufts and clay planter shards | P2 | dressing | `1.2×0.9×0.55` → `16.5` | `perimeter_south` | 2200 | `free_direct` |

**Сводка маршрутов**: `free_direct` — **24**, `blender_procedural` — **5**, `reuse_existing` — **4**, `free_kitbash` — **4**, `custom_tripo` — **1** (`hellmouth-octagonal-courtyard-fountain`).

---

## §7. Реестр проверенных бесплатных 3D-ассетов (CC0 / CC BY 4.0)

> **Контроль NoAI и гейт Sketchfab**: 7 CC0-моделей повторно используются из `tools/art/map_surface/mapkit_polyhaven.json` + 3 AI-allowed пака Fab из `CREDITS-fab.md`; 27 групп моделей Poly Haven проверены по живому API `api.polyhaven.com/assets?t=models` (CC0-1.0); 15 моделей Sketchfab проверены 2026-12-04 по `api.sketchfab.com/v3/search` (`isDownloadable=true`, CC BY 4.0, точные 32-символьные UID, 0 тегов `noai`/`createdwithai`/`ai-generated`/`stylized`/`cartoon`/`toy`/`lowpoly`). Перед скачиванием бинарников в продакшене повторно проверить массив `tags` на `/v3/models/<uid>`.

| Ключ в `sourcing.json` | Источник | Лицензия | NoAI | Целевые пропсы | Ссылка и заметки |
|---|---|---|---|---|---|
| `reuse-is-arched-entry-door`, `reuse-ph-*` (5), `reuse-mint-stone-fountain`, `reuse-fab-ai-allowed-packs` | Проект (`MapKitLibrary`, Innerscene HTTP 200, `CREDITS-fab.md`) | CC0-1.0 / Personal + CC BY 4.0 | ОК | `arched-transom-double-doors`, `hellmouth-library-bookcase-stacks`, `library-central-research-table`, `giles-office-cabinet-and-desk`, `hellmouth-octagonal-courtyard-fountain`, `california-courtyard-hedges-and-shrubs`, `school-perimeter-chainlink-gate` | Повторное использование уже завезённых ассетов |
| `ext-sf-worn-school-locker`, `ext-sf-school-locker-clean` | Sketchfab (Tiago Lopes, neverfollow81) | CC BY 4.0 | ОК | `oxidized-teal-school-lockers` | `e3fde8fe782c41f0b141c9f1b8e13aa5`, `41f55ae53fca41c3b861cebe5244b5dd` — бирюзовые шкафчики коридора |
| `ext-sf-california-date-palm`, `ext-sf-realistic-palm-tree` | Sketchfab (evolveduk, Next Spring) | CC BY 4.0 | ОК | `california-date-palm-tree` | `11acf710e6c149daa8d6fb8cdc5d087f` (490 likes), `d05c8ffb6ec64a7184c4b673e21f7224` (RealityScan) |
| `ext-sf-medieval-stone-fountain` | Sketchfab (wolfgar74) | CC BY 4.0 | ОК | `hellmouth-octagonal-courtyard-fountain` | `952a9c257db641229902c36abb97e8bc` — восьмиугольный каменный обод под рельеф Адской Пасти |
| `ext-sf-medieval-crossbow` | Sketchfab (Cyril43) | CC BY 4.0 | ОК | `giles-watchers-weapons-chest` | `0368b8111f5e4731beb025cd625b48a2` (645 likes) — арбалет Истребительницы |
| `ext-sf-drinking-fountain`, `ext-sf-reversible-chalkboard`, `ext-sf-library-book-cart`, `ext-sf-framed-corkboard`, `ext-sf-old-payphone`, `ext-sf-canvas-backpack`, `ext-sf-bike-rack`, `ext-sf-two-parked-bikes`, `ext-sf-basketball-hoop` | Sketchfab (MooKorea, //[imai], re1monsen, Jerovdl, Yevhen Avramenko, Liam3D, Igrium, SmallpolyArt, Nimrod Assaf) | CC BY 4.0 | ОК | 8 школьных и кампусных пропсов 1990-х | Полные 32-символьные UID и ссылки в `sourcing.json` |
| `ext-ph-*` (27 CC0-наборов Poly Haven) | Poly Haven | CC0-1.0 | ОК | `SchoolDesk_01`, `SchoolChair_01`, `mounted_fluorescent_lights`, `bunsen_burner`, `chemistry_set`, `vintage_microscope`, `WoodenTable_01`, `book_encyclopedia_set_01`, `treasure_chest`, `painted_wooden_bench`, `wooden_picnic_table`, `street_lamp_01`, `WetFloorSign_01`, `boombox` и др. | Все точные case-sensitive слаги проверены по живому API `api.polyhaven.com/assets?t=models` |
| `custom-hellmouth-fountain-basin` | Кастом (Gemini → Tripo → Blender) | Internal | ОК | `hellmouth-octagonal-courtyard-fountain` | Единственный кастомный скульпт: подводный демонический барельеф Адской Пасти в чаше фонтана |

- **EN-поисковые запросы для добора**: `"1990s california high school spanish mission stucco PBR"`, `"american school hallway teal metal lockers CC0"`, `"watcher occult library book cage steel mesh"`, `"canary island date palm tree PBR realistic"`.

---

## §8. Черновик профиля `S08ArtBoardProfiles.json` и QA-чеклист

### 8.1 Черновик светового профиля (`sunnydale-dusk`) и записи доски (`sunnydale-high-original`)
```json
{
  "lightProfile": {
    "id": "sunnydale-dusk",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": {
      "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
      "intensity": 4.8, "colorLinear": [1.0, 0.88, 0.72], "castShadows": true,
      "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
    },
    "sky": {
      "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
      "lowerHemisphereIsBlack": false, "intensity": 2.5, "colorLinear": [0.64, 0.76, 0.98]
    },
    "fog": {
      "colorLinear": [0.16, 0.19, 0.30], "density": 0.22, "heightFalloff": 0.25,
      "heightZ": -240, "startDistanceUU": 2860, "endDistanceUU": 6400, "maxOpacity": 0.55
    },
    "mapGrade": {
      "nightEV": -0.22, "nightSaturation": 0.88, "lift": 1.38,
      "nightTintLinear": [1.01, 0.99, 0.97], "maskSaturation": 1.24,
      "liftSaturation": 1.15, "maskInverseTintLinear": [0.99, 1.0, 1.02]
    },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": {
      "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
      "key": { "lux": 12.0, "colorSrgb": "#FFF2E2", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.30, "contactShadowLength": 0.1 },
      "rim": { "lux": 5.5, "colorSrgb": "#BCD2FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.55 },
      "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
    },
    "points": [
      { "name": "california-afternoon-fill", "role": "warm", "at": [0.0, 0.0, 740], "intensity": 175, "radiusUU": 1250, "colorLinear": [0.92, 0.90, 0.86] }
    ]
  },
  "boardDraft": {
    "id": "sunnydale-high-original",
    "surface": "map-image",
    "srcSize": [1337, 866],
    "uuPerPx": 0.666667,
    "k1DistanceMul": 1.25,
    "mapFrame": { "kit": "frame-002" },
    "conceptPaste": { "default": "on", "mode": "lit3d" },
    "readability": { "reach": { "colorSrgb": "#FFC857", "strokeSrgb": "#14110C", "strokeUU": 1.5 } },
    "expect": { "spaces": 31, "zones": 6 },
    "zoneIconSrgb": {
      "red": "#BA352E", "pink": "#C26E84", "violet": "#786387",
      "green": "#6B9954", "gray": "#92ABA8", "yellow": "#E2C56A"
    }
  }
}
```

### 8.2 Чеклист QA при сборке и приёмке
- [ ] **Logo Paint-Out**: `UNMATCHED | SUNNYDALE HIGH` (ЮЗ), `Buffy the vampire slayer` (СВ) и копирайт `Twentieth Century Fox` (ЮВ) полностью удалены на `T_SunnydaleHigh_Map_BC_4K`.
- [ ] **`layout_check.py`**: 0 пропсов/эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; ближняя южная полоса (`sunnydale-south-campus-curb-skirt` 21.6 UU, `california-courtyard-hedges-and-shrubs` ≤ 23.4 UU, `south-quad-fallen-fronds-and-debris` 16.5 UU) строго `≤ 25 UU`; клиренс `≥ 4 px` от всех 31 клетки на K1 и зумах `300..2880.2 UU`.
- [ ] **Свет и читаемость (`T1/T2/T3/D3/G5`)**: `1` Directional `[-55,30,0]` (`4.8 lux`) + `6` Point Lights (`EV100=2.05`, `litPedestal=false`); минимальная пара зон `pink ↔ violet = 30.12 ≥ 23.2` (смежные `≥ 37.20`); золотое кольцо `#FFC857` на зоне `yellow (#E2C56A)` защищено контуром `strokeUU: 1.5` (`#14110C`, `ΔL* = 75.06 ≥ 30`) и без пересвета `D3 ≤ 0.5%`.
- [ ] **Производительность (`EN-15/G8`)**: K1 GPU `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарно `≤ 450k` трис, 60 FPS.
- [ ] **Атрибуция и NoAI**: 0 ассетов NoAI; 15 CC BY 4.0 моделей Sketchfab занесены в `CREDITS` после повторной проверки `tags` на `/v3/models/<uid>`.
