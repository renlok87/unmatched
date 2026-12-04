# Аудит и производственный чертёж карты: The Bronze (Клуб «Бронза»)

- **Статус**: Визуальный аудит эскиза, каталог пропсов (38) и манифест реальных проверенных бесплатных 3D/PBR ассетов (`batch-buffy`)
- **Дата аудита**: 2026-12-04
- **Визуальный эталон**: Marmoreal (`docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K1-1920x1080.jpg`) + Soho Review-28 (влажная ночь) + Baskerville Manor (`lit3d`) + правила `ENV-MAPS-PLAN.md` / `ENV-BACKDROP-RULES.md` / `ENV-HERO-LIGHT.md`
- **Связанные файлы**: [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`)

---

## §1. Изучение локации и визуальный аудит эскиза

### 1.1 Идентификация карты и статус в репозитории
- **Ключ / Slug**: `the-bronze`
- **Название EN / RU**: The Bronze / Клуб «Бронза»
- **Набор Unmatched**: *Unmatched: Buffy the Vampire Slayer*
- **Герои набора**: Angel (Ангел), Buffy (Баффи), Spike (Спайк), Willow (Уиллоу)
- **Ссылочный эскиз каталога**: `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/V4Y0JM2LzZaJrUnl6mKoH.webp` (`1337×866 px`, формат 2–4 игроков, `420×275 мм`, `scrapedId: 10`; в git не коммитится по ENV-U3).
- **Официальная топология**: **35 игровых клеток**, **6 зон**, **4 стартовые позиции (`1`–`4`)**. Специальных тайных проходов или жетонов предметов нет — тактика строится вокруг резкого деления поля на открытый полуночный погост + переулок снаружи и многоуровневый интерьер ночного рок-клуба с тремя входами внутри. В `backend/prisma/fixtures/boards/`, `S08ArtBoardProfiles.json` и `EnvLayouts/` карта ещё не заведена.
- **Логотипы для обязательного logo paint-out**:
  1. Нижний левый угол — плашка `UNMATCHED | THE BRONZE` (закрашивается продолжением южного среза западного кирпичного дома и влажного асфальта переулка).
  2. Верхний правый угол — готическая надпись `Buffy the vampire slayer` (закрашивается продолжением дощатого настила сцены и края гитарного усилителя).
  3. Нижний правый угол — строка копирайта `TM & © Twentieth Century Fox Film Corporation. All rights reserved.` (закрашивается продолжением мокрого асфальта и тёмной ночной листвы переулка).

### 1.2 Полный визуальный разбор 6 зон (35 клеток) по эскизу `the-bronze.webp`
Контрастный полуночный разрез объединяет три наружных зоны (западный кирпичный дом с пожарными балконами, кладбище Саннидейла с надгробиями и южный переулок с мусорными баками) и три интерьерных зоны переоборудованного складского рок-клуба «Бронза»:

| # | Ключ зоны | Опорный HEX (калибр.) | Паттерн внутри кругов | Клеток (вкл. мультизоны) | Локация на эскизе |
|---|---|---|---|---|---|
| 1 | `pink` | `#BF3076` *(сырой `#BB356B`)* | Зернистый неоново-малиновый бетон/кирпич | 5 (4 чистые + 1 `pink`/`green`; **Старт `1`** на СЗ) | Западный многоэтажный кирпичный корпус с пожарными балконами и красными ставнями |
| 2 | `green` | `#529668` *(сырой `#549367`)* | Штрихованная лунно-зелёная кладбищенская трава | 9 (6 чистых + 3 мульти; **Старт `1`** на стыке с `pink`) | **Кладбище Саннидейла** между западным домом и клубом — покосившиеся надгробия и каменные кресты |
| 3 | `green-dark` | `#0A5E63` *(сырой `#045B5B`)* | Тёмно-бирюзовый мокрый асфальт переулка | 7 (5 чистых + 2 `green`/`green-dark`; **Старт `3`** в центре юга) | **Южный переулок** вдоль стены клуба с наружной пожарной лестницей и двумя мусорными контейнерами |
| 4 | `violet` | `#7E639C` *(сырой `#724C7F`)* | Радиально-штрихованный фиолетовый лаунж | 9 (6 чистых + 3 мульти; **Старт `2`** на мостике мезонина) | Западная половина зала клуба: **бильярдный стол со скрещёнными киями**, круглые столики и верхний мезонин |
| 5 | `red` | `#D65645` *(сырой `#CE5457`)* | Потёртый кораллово-алый пол танцпола | 9 (4 чистые + 5 мульти; **Старт `2`** на стыке с `violet`) | **Главный танцпол** клуба с круглыми столиками, ступенями к сцене и восточным выходом |
| 6 | `violet-dark` | `#521536` *(сырой `#5F1B42`)* | Вертикальные тёмно-бордовые доски сцены и бара | 5 (1 чистая + 4 мульти; **Старт `4`** прямо на сцене!) | **Сцена живой группы** (барабаны, усилитель, кабели) на востоке + **барная стойка / южная галерея** вдоль нижней стены |

*(Итого уникальных клеток: `4 (pink) + 1 (pink/green) + 6 (green) + 2 (green/green-dark) + 5 (green-dark) + 6 (violet) + 2 (violet/red) + 1 (violet/violet-dark) + 4 (red) + 3 (red/violet-dark) + 1 (violet-dark) = 35` — 100% совпадение с каталогом.)*

### 1.3 Ключевые ориентиры (Landmarks) и лор *Buffy the Vampire Slayer*
1. **Сцена живой группы (Far-East Live Band Stage, Старт `4`)**: поднятый деревянный настил из вертикальных бордовых досок на восточном краю зала; на эскизе чётко видны **ударная установка** (бочка, томы, тарелки), **гитарный кабинет-усилитель**, витые кабели и короткая лестница со сцены в ЮВ углу. В 3D-периметре сцену венчают чёрная алюминиевая ферма с прожекторами PAR, вокальная стойка-журавль, электрогитара и колонки PA.
2. **Бильярдный лаунж, верхний мезонин и бар (Center-North & South Interior, Старт `2`)**: в северо-западном углу клуба стоит наклонённый **бильярдный стол со скрещёнными киями**; прямо по центру зала с севера на юг тянется ярко-коралловый приподнятый **мезонин-балкон** со ступенями; вдоль южной внутренней стены тянутся доски **барной стойки и нижней лестницы** (`violet/violet-dark` и `red/violet-dark`), а на танцполе и в лаунже расставлены круглые столики.
3. **Кладбище Саннидейла (West-Center Graveyard, `green`)**: фирменная черта вселенной *Buffy* — прямо за кирпичной стеной клуба раскинулся окутанный изумрудным лунным светом погост с **наклонёнными каменными надгробиями, кельтскими/латинскими крестами** и мрачными ночными деревьями с малиновой контурной подсветкой на СЗ.
4. **Западный кирпичный дом и Южный переулок (`pink` и `green-dark`, Старты `1` и `3`)**: слева — высокий узкий кирпичный корпус с выступающими **пожарными балконами** и красными ставнями; вдоль всей южной стены «Бронзы» — мокрый тёмно-бирюзовый переулок со **стальной наружной пожарной лестницей**, **двумя коммерческими мусорными контейнерами** и задней дверью клуба.

---

## §2. Пространственная и диорамная анатомия

### 2.1 Игровая плита, рамка и поднос
- **Игровая плита (`map-image`)**: `1337×866 px` при **`2/3 UU/px` = `891.333 × 577.333 UU`** на `Z = -0.5 UU`. Все 35 клеток, внутренний рисунок бильярдного стола, барабанной установки, мезонинных лестниц, кладбищенских крестов и южных мусорных баков живут на `T_TheBronze_Map_BC_4K` + `GameMask_4K` + `GameSDF_4K` + `SpaceID_4K`.
- **Рамка диорамы (`ASSET-MAP-FRAME-002`)**: `frameUU = 24 UU` (`|X| ≤ 469.667`, `|Y| ≤ 312.667`). Дерево рамки (`M_MapFrameWood`) тонируется в тёмный прокопчённый клубный дуб (`valueScaleSrgb 0.65`, `saturation 0.72`), скобы `MI_MapFrame002_Iron` — тёмное кованое железо с лёгким бронзовым отблеском (`ΔL* ≥ 19.8`).
- **Поднос диорамы (`T2`)**: `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU`, `top Z = -3 UU`. **Жёсткое ограничение ближней южной полосы (`Y > 312.67`, `|X| < 469.67`): высота пропсов строго `≤ 25 UU` над `Z = 0`!**

### 2.2 Композиция периметра (N / S / E / W)
| Фартук | Композиционная роль | Высоты пропсов (игровые UU, `×0.3`) | Ключевые пропсы |
|---|---|---|---|
| **Север (`-Y`)** | Кирпичный склад «Бронзы», вывеска, бар, бильярд и мезонин | `30–156 UU` (2–2.9× фигурки `55 UU`) | Оболочка `bronze-warehouse-brick-shell` с воздуховодами `warehouse-ductwork-and-conduit` и вентилятором `club-ceiling-fan-and-vent`, неоновая вывеска `bronze-neon-marquee-sign`, верх `mezzanine-balcony-catwalk-railing`, бильярд `traditional-billiards-pool-table` под лампой `stained-glass-pool-table-pendant`, бар `wooden-nightclub-bar-counter` со стульями `chrome-and-leather-bar-stools` и полками `bar-back-liquor-bottles-and-kegs`, виниловые кабины `vintage-vinyl-lounge-booth`, диван `velvet-club-sofa-and-armchair`, дартс и афиша. |
| **Восток (`+X`)** | Концертная сцена живой группы и служебный выход | `27–108 UU` | Ферма с софитами `stage-lighting-truss-and-pars` (108 UU), барабаны `live-band-acoustic-drum-kit`, стек `marshall-guitar-amp-stack`, колонки `stage-pa-and-monitor-speakers`, микрофон `stage-vocal-mic-and-boom-stand`, электрогитара `stage-electric-guitar-on-stand`, кофры/кабели `stage-power-cables-and-cases`, круглые столики `round-bistro-cocktail-tables` со свечами и зажигалкой, рольставни `club-backstage-rollshutter-door` и контейнер `back-alley-metal-dumpster` на внешнем ЮВ фланге (`|X| > 475 UU`). |
| **Запад (`-X`)** | Кладбище Саннидейла и неоновый кирпичный дом с пожарными лестницами | `22–153 UU` (деревья сжаты `0.2×`) | Западный фасад `west-brick-tenement-facade` (153 UU) с чёрными балконами `exterior-steel-fire-escape` (138 UU), гранитные надгробия `sunnydale-cemetery-tombstones`, каменные кресты `weathered-cemetery-stone-crosses`, статуя `weeping-cemetery-angel-statue`, кованые ворота `cemetery-wrought-iron-fence-gate`, узловатые деревья `gnarled-cemetery-night-trees` (116 UU), замшелые камни/папоротники и уличный фонарь `cemetery-stone-lantern-and-streetlamp`. |
| **Юг (`+Y`, ближний)** | **Строго `≤ 25 UU` над `Z = 0`!** Мокрый переулок и цоколь обрыва | `0..21.6 UU` над `Z=0`; вниз `Z = -3 → -260 UU` | Бордюр мокрого переулка `alley-wet-asphalt-curb-skirt` (`+20.4 UU`), мокрые пакеты и ящики `alley-trash-bags-and-crates` (`+18.6 UU`), люк/гидрант/крыса `alley-manhole-hydrant-and-barrels` (`+21.6 UU`), урна/ящики `club-back-alley-poster-crates` (`+20.4 UU`) и клетчатые бра (`16.5 UU`); вниз уходит тёмный кирпичный цоколь в полуночную дымку. |

### 2.3 Выбор режима задника и инварианты `layout_check.py`
- **Рекомендуемый режим**: **`lit3d`** (аналогично Баскервиль-холлу и Сарпедону P8): глубокий 3D-разрез кирпичного клуба с подвесными фермами софитов, мезонинным балконом, пожарными лестницами и объёмными надгробиями кладбища даёт кинематографический параллакс на K2×1.6/2.5 и честные отражения неона на мокром асфальте. Профиль отката — `paste`.
- **Инварианты**: 0 pivot пропсов и 0 эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; ближняя южная полоса строго `≤ 25 UU` (мусорные контейнеры `back-alley-metal-dumpster` 40.5 UU вынесены строго на внешний фланг `|X| > 475 UU`); клиренс `≥ 4 px` от всех 35 клеток на K1 и всех зумах; проверка теней западного кирпичного дома при ключе `[-55, 30, 0]`.

---

## §3. Поверхности, PBR-палитра материалов и микро-сторителлинг

### 3.1 Художественная планка и повторное использование `material-library`
Стиль — **фотореалистичная полуночная PBR-диорама рок-клуба 1990-х и готического кладбища** (НИКАКОГО мультяшного «хэллоуинского» пластика!): закопчённый красный складской кирпич (`Roughness 0.74–0.90`), потёртый лак барной стойки со следами бокалов (`0.28–0.48`), шерстяное бильярдное сукно с меловыми пятнами (`0.82–0.94`), чёрный толекс усилителей Marshall (`0.42–0.60`), мокрый трещиноватый асфальт переулка с лужами (`0.14–0.58`) и сырой замшелый гранит надгробий (`0.58–0.88`).

- **Повторно используемые CC0-наборы из `docs/art-pipeline/material-library/sources.json` (17)**: `Wood051`, `Wood066`, `Planks023A`, `Bark012`, `Moss002`, `Ground076`, `LeafSet024`, `Rock058`, `Metal038`, `Metal009`, `Metal012`, `Metal048A`, `Metal008`, `Leather026`, `Leather030`, `Fabric030`, `Fabric061`.

### 3.2 Новые проверенные CC0 PBR-текстуры (AmbientCG & Poly Haven 2K)
Все 15 ID проверены по живым API AmbientCG и Poly Haven 2026-12-04 (0 дубликатов с `sources.json`):
- `Bricks089`, `Bricks097`, `Bricks076A` (AmbientCG) — тёмный складской кирпич, алый интерьерный кирпич клуба и сырой закопчённый кирпич переулка/подвала.
- `Asphalt031` & `Concrete046` (AmbientCG) — мокрый растрескавшийся асфальт переулка и сырой бетон бордюров/перемычек.
- `WoodFloor051` (AmbientCG) — тёмные потёртые доски концертной сцены, бара и мостика мезонина.
- `Granite002A` & `Rock064` (AmbientCG) — выветренный гранит и замшелый камень надгробий, крестов и статуи ангела.
- `Fabric034` & `Carpet012` (AmbientCG) — зелёное бильярдное сукно и чёрный акустический карпет концертных колонок PA.
- `CorrugatedSteel005`, `PaintedMetal004`, `PaintedMetal006` (AmbientCG) — гофрированные рольставни, тёмно-зелёная краска мусорных баков и красная эмаль гидранта.
- `Leaking012A` (AmbientCG) — дождевые подтёки под кронштейнами пожарных лестниц.
- `velour_velvet` (Poly Haven CC0) — потёртый глубокий сливовый бархат диванов мезонина.

### 3.3 Микро-сторителлинг и переходы
- **Переходы**: влажная кладбищенская земля с мхом и папоротниками → ржавая кованая ограда → сырой асфальт переулка с парящим люком и брошенными мешками мусора → тяжёлый порог клуба → потёртые доски танцпола со следами ботинок, столиками, зажигалкой Спайка, скрещёнными киями на бильярде и размотанными XLR-кабелями на сцене.

---

## §4. Архитектура освещения и читаемость игрового поля

### 4.1 Базовый риг света (строгий бюджет: 1 Directional + 6 Point Lights, `EV100 = 2.05`)
Все 5 практических источников раскладки строго вне рамки (`|X| > 471.67` или `|Y| > 314.67`), `Jaccard < 0.5`:

| Источник | Тип / Роль | Позиция / Вращение | Интенсивность / Радиус | Цвет | Мерцание / Примечание |
|---|---|---|---|---|---|
| `key` | Directional (тени ВКЛ, CSM `3600 UU`, 2 каскада) | rot `[-55, 30, 0]` | `3.1 lux` | linear `[0.54, 0.68, 0.96]` | Холодный калифорнийский полуночный лунный свет, `contactShadowLength: 0.1` |
| `sky` | Movable SkyLight (`TC_S08_AmbientDome`) | — | `2.2` | linear `[0.46, 0.58, 0.92]` | Тёмно-синее ночное небо Саннидейла, `lowerHemisphereIsBlack: false` |
| `sunnydale-midnight-fill` | Point #1 (профиль, без теней) | `[0, 0, 720]` | `180 cd` / `r 1250 UU` | linear `[0.72, 0.80, 1.00]` | Базовый ночной купол (`surround/map ≈ 0.58`) |
| `west-tenement-neon-magenta` | Point #2 (раскладка, неон) | `[-520, -40, 118]` | `52 cd` / `r 420 UU` | `#E83E8C` | Малиновый неоновый отблеск на западном доме и пожарных балконах, `amp 0.12 @ 4.7 Hz` |
| `nw-cemetery-mist-emerald` | Point #3 (раскладка, холодный) | `[-320, -345, 92]` | `42 cd` / `r 390 UU` | `#4CE09B` | Призрачная изумрудно-лунная подсветка СЗ надгробий и ночных деревьев, `amp 0.06 @ 1.9 Hz` |
| `north-lounge-billiard-amber` | Point #4 (раскладка, тёплый) | `[45, -350, 128]` | `54 cd` / `r 430 UU` | `#FFA84D` | Витражная лампа над бильярдом и тёплый отсвет барной стойки, `amp 0.07 @ 3.9 Hz` |
| `east-stage-crimson-par` | Point #5 (раскладка, концертный) | `[520, -85, 138]` | `64 cd` / `r 440 UU` | `#FF4D6A` | Ало-коралловый сценический пул прожекторов PAR над барабанами и Marshall, `amp 0.16 @ 2.73 Hz` |
| `se-alley-sodium-lamp` | Point #6 (раскладка, холодный) | `[495, 245, 108]` | `44 cd` / `r 390 UU` | `#58C8D6` | Ртутно-бирюзовый фонарь переулка у заднего выхода и контейнеров, `amp 0.09 @ 4.3 Hz` |

### 4.2 Подсветка миниатюр (`heroLight`, Channel 1 only, `litPedestal: false`)
- **H-key**: `25.0 lux`, `#FFF0E2`, `azimuthDeg: 60`, `elevationDeg: 42`, `aimHeight: 0.55`, конусы `22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.24`, `contactShadowLength: 0.1` — по образцу Soho Review-28 (27/12 lux) чётко вырезает силуэты Баффи, Ангела, Спайка и Уиллоу на тёмном бордовом настиле сцены и в мокром переулке без бликового клиппинга (`D3 ≤ 0.5%`).
- **H-rim**: `11.5 lux`, `#B8D0FF`, `azimuthDeg: 165`, `elevationDeg: 22`, конусы `16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.48`.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`.

### 4.3 `mapGrade`, `ExponentialHeightFog` и точный CIELAB-аудит `ΔE76 ≥ 23.2`
- **`mapGrade`**: `nightEV: -0.26`, `nightSaturation: 0.85`, `lift: 1.60`, `nightTintLinear: [1.01, 0.99, 0.99]`, `maskSaturation: 1.38`, `liftSaturation: 1.24`, `maskInverseTintLinear: [1.00, 1.01, 0.96]`.
- **`ExponentialHeightFog`**: `colorLinear: [0.09, 0.15, 0.22]`, `density: 0.28`, `heightFalloff: 0.22`, `heightZ: -250`, `startDistanceUU: 2860`, `endDistanceUU: 6000`, `maxOpacity: 0.72`, volumetric OFF.
- **Точные значения CIELAB `ΔE76` (6 зон, замер по `the-bronze.webp` + калибровка)**:
  1. **Критический выявленный риск на сыром эскизе**: прямо смежная (и даже объединённая в один мультизональный круг!) пара `violet (#724C7F)` ↔ `violet-dark (#5F1B42)` имеет **`ΔE76 = 23.49`** — всего `+0.29` запаса над порогом `23.2`, что неизбежно упадёт ниже порога при ночном `nightEV = -0.26`! Вторая зона наблюдения — `pink (#BB356B)` ↔ `red (#CE5457) = 25.75`.
  2. **Калибровка `T_TheBronze_Map_BC_4K` + `zoneIconSrgb`**: осветляем и охлаждаем лаунж `violet` до `#7E639C` (`L* = 46.66`), углубляем сцену/бар `violet-dark` в насыщенный винно-бордовый `#521536` (`L* = 18.35`), разводим `red` танцпола в тёплый коралл `#D65645` и `pink` западного дома в холодный неон-фуксию `#BF3076`, а кладбище/переулок калибруем как `green #529668` и `green-dark #0A5E63`.
  3. **Результат калибровки (все 15 пар `≥ 36.12 >> 23.2`)**: `violet ↔ violet-dark` вырастает с `23.49` до **`36.43`**; `pink ↔ red` вырастает с `25.75` до **`43.92`**; минимальная пара по всей карте — `green ↔ green-dark = 36.12`; `red ↔ violet-dark = 57.10`.
  4. **UI-контраст колец**: золотое кольцо `#FFC857` держит `ΔE76 ≥ 57.57` со всеми 6 зонами, а на тёмном настиле сцены `violet-dark` (`L* = 18.35`) даёт `ΔL* = 64.9 >> 30`; тёмный контур `#14110C` (`strokeUU: 1.5`) надёжно отбивает кольцо на светлых зонах (`green`/`red`).

---

## §5. Живое движение, внешние VFX и Ambient SFX

### 5.1 VFX и анимации (строго вне маркеров, `reducedMotion: "off"|"freeze"`)
- **Шейдер `AnimMask` RGBA (`T_TheBronze_ConceptAnim`, при откате на `paste`)**:
  - **R** — пульсация неоновой вывески `THE BRONZE`, мерцание прожекторов PAR на сцене, витражной лампы бильярда и фонаря переулка (`8–18%`).
  - **G** — слабый ветер в ночных ветвях и папоротниках кладбища (`ampPx 0.35 @ 0.23 Hz`).
  - **B** — стелющийся лунно-изумрудный туман над кладбищем на западе и полуночная дымка южного переулка (`opacity 0.24`, `panPxPerS [5.0, -1.2]`, `colorSrgb #122E2D`).
  - **A** — зоны спавна пара из канализационного люка и клубной сценической дымки строго вне рамки.
- **Внешние CPU Niagara-эмиттеры (`warmupS: 4.0`, заморожены в `-Bench`)**:
  1. `NS_Env_CemeteryMoonMist` (западный фартук кладбища `X < -490 UU`, из `FreeParticle_SoftTofu`) — медленно перекатывающийся низкий изумрудно-синий туман между надгробиями (`≤ 22` спрайтов).
  2. `NS_Env_AlleyManholeSteam` (южный край переулка `Y > 330 UU`, `Z = 4 UU`, мягкий сланцевый пар) — тонкие струйки тёплого пара из канализационного люка под бирюзовым фонарём (`≤ 16` спрайтов).
  3. `NS_Env_BronzeStageHaze` (восточная сцена `X > 495 UU`) — лёгкие клубные пылинки и сухой лёд в красном луче сценических прожекторов PAR (`≤ 20` мягких частиц без ослепляющего ореола).
- **Анимации акторов (`anims`)**: плавное вращение лопастей `club-ceiling-fan-and-vent` (`0.65 rad/s`), лёгкое колыхание ночных деревьев `gnarled-cemetery-night-trees` (`1.2° @ 0.26 Hz`), мерцание неона `bronze-neon-marquee-sign` и барных свечей.

### 5.2 Ambient SFX (`02-audio-design.md` §4.8, `Ambience` bus)
- **Музыкальная совместимость**: тоника **A** (A Minor / A Phrygian, 102–112 BPM, альтернативный рок / шугейз 1990-х); расчистка `> 6 kHz` для ночных сверчков кладбища и шипения неона, свободное окно `200–600 Hz` для приглушённого баса за кирпичной стеной.
- **Stereo bed** (90 с луп, `-38 LUFS`): приглушённый тёплый бас и гул живого ночного клуба в восточном канале, плавно переходящий в прохладный ночной ветер, сверчков кладбища Саннидейла и тихое гудение неонового трансформатора на западе.
- **Точечные one-shots** (макс. **3**, `-30 ± 3 LUFS`, без звуков, сбивающих боевые SFX):
  1. `sfx_tb_neon_buzz_flicker` (интервал 24–55 с, pan `-0.50`, Запад/Север) — короткое сухое потрескивание неоновой вывески «THE BRONZE» при просадке напряжения.
  2. `sfx_tb_billiard_clack_soft` (интервал 35–75 с, pan `+0.10`, Север) — далёкий приглушённый стук бильярдных шаров и звон бокалов у бара.
  3. `sfx_tb_graveyard_owl_wind` (интервал 55–125 с, pan `-0.70`, Запад) — далёкий порыв ветра в сухих ветвях кладбища и мягкий крик ночной совы (в гармонии с тоникой **A**).

---

## §6. Полный каталог пропсов (38 уникальных позиций)

100% соответствие ключей, приоритетов, ролей, размеров, лимитов треугольников и маршрутов с [props.json](props.json) и [sourcing.json](sourcing.json):

| # | Key | Название RU / EN | Приор. | Роль | `sizeM` (м) → `H` (UU) | Размещение | Tris cap | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---|---|---|
| 1 | `bronze-warehouse-brick-shell` | Кирпичный складской корпус клуба «Бронза» / Converted 1920s brick warehouse nightclub exterior shell | P0 | backdrop | `6.8×0.9×5.2` → `156` | `perimeter_north` | 16000 | `reuse_existing` |
| 2 | `bronze-neon-marquee-sign` | Неоновая вывеска «THE BRONZE» / Glowing bent-glass THE BRONZE nightclub neon marquee | P0 | animated | `3.6×0.42×1.35` → `40.5` | `perimeter_north` | 6500 | `blender_procedural` |
| 3 | `mezzanine-balcony-catwalk-railing` | Верхний мезонин-балкон и перила / Industrial warehouse mezzanine catwalk balcony and stairs | P0 | hero | `5.8×1.45×2.8` → `84` | `perimeter_north` | 11000 | `blender_procedural` |
| 4 | `stage-lighting-truss-and-pars` | Сценическая ферма и прожекторы PAR / Aluminum concert lighting box truss with gelled PAR spotlights | P0 | animated | `4.8×0.65×3.6` → `108` | `perimeter_east` | 10000 | `free_kitbash` |
| 5 | `live-band-acoustic-drum-kit` | Концертная барабанная установка / 1990s live-band acoustic 5-piece rock drum kit | P0 | hero | `2.1×1.55×1.35` → `40.5` | `perimeter_east` | 9500 | `free_direct` |
| 6 | `marshall-guitar-amp-stack` | Гитарный стек-усилитель Marshall / 1990s rock guitar half-stack amplifier cabinet and head | P0 | hero | `1.05×0.48×1.75` → `52.5` | `perimeter_east` | 6500 | `free_direct` |
| 7 | `stage-pa-and-monitor-speakers` | Концертные колонки PA и мониторы сцены / Dusty carpet-covered nightclub PA speakers and floor monitors | P0 | hero | `0.78×0.65×1.15` → `34.5` | `perimeter_east` | 5200 | `free_direct` |
| 8 | `traditional-billiards-pool-table` | Бильярдный стол с киями и шарами / Traditional dark-oak and green-felt nightclub pool table | P0 | hero | `2.55×1.42×0.85` → `25.5` | `perimeter_north` | 9000 | `free_direct` |
| 9 | `wooden-nightclub-bar-counter` | Деревянная барная стойка с кранами / Mahogany nightclub bar counter with draft taps and cash register | P0 | hero | `3.6×1.15×1.12` → `33.6` | `perimeter_north` | 9500 | `free_kitbash` |
| 10 | `west-brick-tenement-facade` | Западный кирпичный дом с неоновым отблеском / Tall narrow west alley brick tenement wall with shuttered windows | P0 | backdrop | `2.6×7.4×5.1` → `153` | `perimeter_west` | 14000 | `blender_procedural` |
| 11 | `exterior-steel-fire-escape` | Наружная стальная пожарная лестница / Black riveted wrought-iron exterior fire escape balconies and stairs | P0 | hero | `1.8×3.4×4.6` → `138` | `perimeter_west` | 8500 | `free_direct` |
| 12 | `sunnydale-cemetery-tombstones` | Гранитные надгробия кладбища Саннидейла / Weathered mossy granite Sunnydale Cemetery tombstones | P0 | hero | `0.95×0.55×1.55` → `46.5` | `perimeter_west` | 7500 | `free_direct` |
| 13 | `alley-wet-asphalt-curb-skirt` | Южный мокрый переулок и цоколь обрыва / Rain-slick dark back-alley asphalt curb and midnight cellar drop | P0 | backdrop | `11.4×1.85×0.68` → `20.4` | `perimeter_south` | 9500 | `blender_procedural` |
| 14 | `weathered-cemetery-stone-crosses` | Каменные кладбищенские кресты / Mossy carved stone cemetery crosses and fractured slabs | P1 | hero | `0.85×0.48×1.65` → `49.5` | `perimeter_west` | 5800 | `free_direct` |
| 15 | `weeping-cemetery-angel-statue` | Скорбящий ангел кладбища Саннидейла / Weathered gothic weeping-angel cemetery mausoleum monument | P1 | hero | `1.15×1.05×2.35` → `70.5` | `perimeter_west` | 10000 | `custom_tripo` |
| 16 | `cemetery-wrought-iron-fence-gate` | Кованая ограда и ворота кладбища / Rusted Victorian wrought-iron Sunnydale Cemetery fence and gate | P1 | backdrop | `3.6×0.35×2.35` → `70.5` | `perimeter_west` | 6800 | `reuse_existing` |
| 17 | `gnarled-cemetery-night-trees` | Узловатые ночные деревья кладбища / Gnarled dark-bark nocturnal cemetery trees overhanging graves | P1 | animated | `3.2×3.2×5.8` → `116` *(0.2×)* | `perimeter_west` | 48000 | `reuse_existing` |
| 18 | `back-alley-metal-dumpster` | Металлический мусорный контейнер переулка / Dented dark-green steel commercial back-alley dumpster | P1 | hero | `1.85×1.25×1.35` → `40.5` | `perimeter_east` | 5500 | `free_direct` |
| 19 | `industrial-caged-club-sconces` | Промышленные клетчатые светильники клуба / Wire-caged industrial warehouse wall sconces and pendants | P1 | animated | `0.38×0.38×0.55` → `16.5` | `perimeter_all` | 2800 | `free_direct` |
| 20 | `stage-vocal-mic-and-boom-stand` | Сценический микрофон на стойке-журавле / Matte black tripod boom vocal microphone stand | P1 | dressing | `0.65×0.65×1.62` → `48.6` | `perimeter_east` | 3200 | `free_direct` |
| 21 | `stage-electric-guitar-on-stand` | Электрогитара 1990-х у усилителя / Cherry-red 1990s alt-rock electric guitar beside stage amp | P1 | dressing | `0.48×0.42×1.12` → `33.6` | `perimeter_east` | 5000 | `free_direct` |
| 22 | `stained-glass-pool-table-pendant` | Трёхплафонная лампа над бильярдом / Three-shade green glass and brass billiard pendant lamp | P1 | animated | `1.55×0.42×0.58` → `17.4` | `perimeter_north` | 4800 | `free_direct` |
| 23 | `chrome-and-leather-bar-stools` | Барные табуреты из кожи и хрома / Scuffed burgundy vinyl and chrome swivel bar stools | P1 | dressing | `0.48×0.48×0.82` → `24.6` | `perimeter_north` | 3200 | `free_direct` |
| 24 | `vintage-vinyl-lounge-booth` | Мягкая кабина-диванчик лаунжа / Worn crimson vinyl 1990s nightclub lounge booth and table | P1 | hero | `1.85×1.45×1.05` → `31.5` | `perimeter_north` | 6500 | `free_direct` |
| 25 | `round-bistro-cocktail-tables` | Круглые коктейльные столики танцпола / Dark round wooden nightclub bistro cocktail tables | P1 | dressing | `0.85×0.85×0.92` → `27.6` | `perimeter_east` | 3500 | `free_direct` |
| 26 | `velvet-club-sofa-and-armchair` | Бархатный диван и кресло мезонина / Plush worn plum-velvet mezzanine lounge sofa and armchair | P1 | dressing | `2.05×0.92×0.92` → `27.6` | `perimeter_north` | 7000 | `reuse_existing` |
| 27 | `bar-back-liquor-bottles-and-kegs` | Бутылки на полках бара и дубовые бочонки / Backlit glass liquor bottle rows, tankards and oak bar kegs | P1 | dressing | `1.45×0.55×1.35` → `40.5` | `perimeter_north` | 4200 | `free_direct` |
| 28 | `alley-trash-bags-and-crates` | Мешки мусора и ящики переулка / Low-profile wet black alley trash bags, cardboard and bottle crates | P1 | dressing | `1.05×0.85×0.62` → `18.6` | `perimeter_south` | 3400 | `free_direct` |
| 29 | `graveyard-mossy-rocks-and-ferns` | Замшелые камни и папоротники кладбища / Damp mossy cemetery boulders, nocturnal ferns and weeds | P2 | animated | `1.45×1.15×0.75` → `22.5` | `perimeter_west` | 5200 | `reuse_existing` |
| 30 | `cemetery-stone-lantern-and-streetlamp` | Уличный фонарь переулка и кладбища / Weathered iron Sunnydale alley streetlamp and hanging lantern | P2 | animated | `0.52×0.52×3.2` → `96` | `perimeter_west` | 4200 | `free_direct` |
| 31 | `lounge-dartboard-and-chalkboard` | Дартс и меловая афиша живых групп / Nightclub bristle dartboard and nightly live-band lineup chalkboard | P2 | dressing | `0.95×0.25×1.35` → `40.5` | `perimeter_north` | 2800 | `free_direct` |
| 32 | `club-ceiling-fan-and-vent` | Складской потолочный вентилятор и кондиционер / Slow-turning black warehouse ceiling fan and rooftop AC condenser | P2 | animated | `1.35×1.35×0.52` → `15.6` | `perimeter_north` | 3600 | `free_direct` |
| 33 | `tabletop-candles-and-ashtrays` | Свечи, портсигар и зажигалка на столиках / Dripping club votive candles, metal cigarette case and vintage lighter | P2 | animated | `0.38×0.32×0.28` → `8.4` | `perimeter_east` | 2200 | `free_direct` |
| 34 | `warehouse-ductwork-and-conduit` | Оцинкованные воздуховоды и трубы склада / Galvanized spiral HVAC ductwork and industrial warehouse pipes | P2 | backdrop | `3.2×0.55×1.4` → `42` | `perimeter_north` | 5200 | `free_direct` |
| 35 | `club-backstage-rollshutter-door` | Рольставни служебного входа и электрощиты / Corrugated steel backstage loading shutter and electrical boxes | P2 | backdrop | `2.6×0.35×2.55` → `76.5` | `perimeter_east` | 4600 | `free_direct` |
| 36 | `stage-power-cables-and-cases` | Сценические кабели и кофры аппаратуры / Coiled stage audio cables, road flight cases and floor light | P2 | dressing | `1.2×0.8×0.55` → `16.5` | `perimeter_east` | 3400 | `free_direct` |
| 37 | `alley-manhole-hydrant-and-barrels` | Люк, гидрант, бочка и крыса переулка / Low-profile alley iron manhole cover, curb hydrant and alley rat | P2 | dressing | `0.85×0.85×0.72` → `21.6` | `perimeter_south` | 3600 | `free_direct` |
| 38 | `club-back-alley-poster-crates` | Урна, ящики из-под напитков и баллончики / Low-profile galvanized alley bin, bottle crates and spray cans | P2 | dressing | `0.78×0.65×0.68` → `20.4` | `perimeter_south` | 2800 | `free_direct` |

**Сводка маршрутов**: `free_direct` — **26**, `reuse_existing` — **5**, `blender_procedural` — **4**, `free_kitbash` — **2**, `custom_tripo` — **1** (`weeping-cemetery-angel-statue`).

---

## §7. Реестр проверенных бесплатных 3D-ассетов (CC0 / CC BY 4.0)

> **Контроль NoAI и гейт Sketchfab**: 7 CC0/внутренних моделей повторно используются из `MapKitLibrary` и Сохо Review-28 + 2 AI-allowed пака Fab из `CREDITS-fab.md`; 19 групп моделей Poly Haven проверены по живому API `api.polyhaven.com/assets?t=models` (CC0-1.0); 23 модели Sketchfab проверены 2026-12-04 по `api.sketchfab.com/v3/search` (`isDownloadable=true`, CC BY 4.0, точные 32-символьные UID, 0 тегов `noai`/`createdwithai`/`ai-generated`/`stylized`/`cartoon`/`toy`/`lowpoly`; листинги с `noai`/`lopoly` вроде `292d3570`, `6bf60ffc`, `e3fe5390` явно отклонены). Перед скачиванием бинарников в продакшене обязательно повторно проверить `tags` на `/v3/models/<uid>`.

| Ключ в `sourcing.json` | Источник | Лицензия | NoAI | Целевые пропсы | Ссылка и заметки |
|---|---|---|---|---|---|
| `reuse-is-heritage-brick-factory`, `reuse-soho-fire-escape-ladder`, `reuse-ph-*` (5), `reuse-fab-ai-allowed-packs` | Проект (Innerscene HTTP 200, Сохо Review-28, `MapKitLibrary`, `CREDITS-fab.md`) | CC0-1.0 / Internal / Personal + CC BY 4.0 | ОК | `bronze-warehouse-brick-shell`, `exterior-steel-fire-escape`, `cemetery-wrought-iron-fence-gate`, `gnarled-cemetery-night-trees`, `velvet-club-sofa-and-armchair`, `graveyard-mossy-rocks-and-ferns`, `alley-trash-bags-and-crates` | Повторное использование проверенных ассетов проекта |
| `ext-sf-acoustic-drum-kit`, `ext-sf-marshall-amp`, `ext-sf-electric-guitar-amp`, `ext-sf-passive-stage-speaker`, `ext-sf-mic-boom-stand`, `ext-sf-gibson-sg-guitar`, `ext-sf-explorer-guitar`, `ext-sf-stage-lights`, `ext-sf-rigging-truss` | Sketchfab (Serg.Morgun, D3, Agustín Hönnun, the milkwayster, JMGameDev, Ryan_Nein, Skabl, Maxime GUINARD, eventdesignws) | CC BY 4.0 | ОК | Полный комплект концертной сцены (барабаны, усилители, колонки, микрофон, гитары, ферма и PAR-прожекторы) | Все 9 UID (32 символа) и URL в `sourcing.json` |
| `ext-sf-pool-table-traditional`, `ext-sf-pool-table-cues`, `ext-sf-pool-table-light`, `ext-sf-bar-counter`, `ext-sf-cc0-beer-tap`, `ext-sf-leather-bar-stool`, `ext-sf-diner-booth-2k`, `ext-sf-corner-booth` | Sketchfab (fizyman, Mark Peters, Gnossiennes, plaggy, Saandy, Kimbell Whatley, jimbogies) | CC BY 4.0 | ОК | Бильярдный стол с лампой, барная стойка с кранами, стулья и виниловые кабины лаунжа | Все 8 UID (32 символа) и URL в `sourcing.json` |
| `ext-sf-tombstone-laurenz`, `ext-sf-gravestone-collection`, `ext-sf-cc0-tombstone`, `ext-sf-cemetery-crosses`, `ext-sf-alley-dumpster`, `ext-sf-weathered-dumpster` | Sketchfab (3dhdscan фотограмметрия, Kigha, plaggy, RBG_illustrations, YJ_, thethieme) | CC BY 4.0 | ОК | Надгробия и кресты кладбища Саннидейла + коммерческие мусорные контейнеры переулка | Все 6 UID (32 символа) и URL в `sourcing.json` |
| `ext-ph-*` (19 CC0-наборов Poly Haven) | Poly Haven | CC0-1.0 | ОК | `modular_fire_escape`, `flood_lights`, `CashRegister_01`, `industrial_caged_sconce`, `bar_chair_round_01`, `round_wooden_table_01`, `wine_bottles_01`, `dartboard`, `ceiling_fan`, `cigarette_case`, `vintage_lighter`, `modular_airduct_circular_01`, `rollershutter_door`, `water_manhole_cover`, `street_rat` и др. | Все точные case-sensitive слаги проверены по живому API `api.polyhaven.com/assets?t=models` |
| `custom-weeping-cemetery-angel` | Кастом (Gemini → Tripo → Blender) | Internal | ОК | `weeping-cemetery-angel-statue` | Единственный кастомный скульпт: готический скорбящий ангел на СЗ краю кладбища Саннидейла |

- **EN-поисковые запросы для добора**: `"1990s brick warehouse nightclub mezzanine PBR"`, `"live band stage drum kit guitar amp CC-BY"`, `"gothic cemetery mossy granite tombstone photogrammetry"`, `"back alley steel fire escape wet asphalt CC0"`.

---

## §8. Черновик профиля `S08ArtBoardProfiles.json` и QA-чеклист

### 8.1 Черновик светового профиля (`the-bronze-midnight`) и записи доски (`the-bronze-original`)
```json
{
  "lightProfile": {
    "id": "the-bronze-midnight",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": {
      "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
      "intensity": 3.1, "colorLinear": [0.54, 0.68, 0.96], "castShadows": true,
      "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
    },
    "sky": {
      "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
      "lowerHemisphereIsBlack": false, "intensity": 2.2, "colorLinear": [0.46, 0.58, 0.92]
    },
    "fog": {
      "colorLinear": [0.09, 0.15, 0.22], "density": 0.28, "heightFalloff": 0.22,
      "heightZ": -250, "startDistanceUU": 2860, "endDistanceUU": 6000, "maxOpacity": 0.72
    },
    "mapGrade": {
      "nightEV": -0.26, "nightSaturation": 0.85, "lift": 1.60,
      "nightTintLinear": [1.01, 0.99, 0.99], "maskSaturation": 1.38,
      "liftSaturation": 1.24, "maskInverseTintLinear": [1.00, 1.01, 0.96]
    },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": {
      "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
      "key": { "lux": 25.0, "colorSrgb": "#FFF0E2", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.24, "contactShadowLength": 0.1 },
      "rim": { "lux": 11.5, "colorSrgb": "#B8D0FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.48 },
      "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
    },
    "points": [
      { "name": "sunnydale-midnight-fill", "role": "cool", "at": [0.0, 0.0, 720], "intensity": 180, "radiusUU": 1250, "colorLinear": [0.72, 0.80, 1.0] }
    ]
  },
  "boardDraft": {
    "id": "the-bronze-original",
    "surface": "map-image",
    "srcSize": [1337, 866],
    "uuPerPx": 0.666667,
    "k1DistanceMul": 1.25,
    "mapFrame": { "kit": "frame-002" },
    "conceptPaste": { "default": "on", "mode": "lit3d" },
    "readability": { "reach": { "colorSrgb": "#FFC857", "strokeSrgb": "#14110C", "strokeUU": 1.5 } },
    "expect": { "spaces": 35, "zones": 6 },
    "zoneIconSrgb": {
      "pink": "#BF3076", "green": "#529668", "green-dark": "#0A5E63",
      "violet": "#7E639C", "red": "#D65645", "violet-dark": "#521536"
    }
  }
}
```

### 8.2 Чеклист QA при сборке и приёмке
- [ ] **Logo Paint-Out**: `UNMATCHED | THE BRONZE` (ЮЗ), `Buffy the vampire slayer` (СВ) и копирайт `Twentieth Century Fox` (ЮВ) полностью удалены на `T_TheBronze_Map_BC_4K`.
- [ ] **`layout_check.py`**: 0 пропсов/эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; ближняя южная полоса (`alley-wet-asphalt-curb-skirt` 20.4 UU, `alley-trash-bags-and-crates` 18.6 UU, `alley-manhole-hydrant-and-barrels` 21.6 UU, `club-back-alley-poster-crates` 20.4 UU, `industrial-caged-club-sconces` 16.5 UU) строго `≤ 25 UU`; мусорный контейнер `back-alley-metal-dumpster` вынесен строго за `|X| > 475 UU`; клиренс `≥ 4 px` от всех 35 клеток.
- [ ] **Свет и читаемость (`T1/T2/T3/D3/G5`)**: `1` Directional `[-55,30,0]` (`3.1 lux`) + `6` Point Lights (`EV100=2.05`, `litPedestal=false`); калиброванные зоны `violet (#7E639C)` ↔ `violet-dark (#521536)` подняты с сырых `23.49` до **`36.43`**, минимальная пара `green ↔ green-dark = 36.12 ≥ 23.2`; золотое кольцо `#FFC857` держит `ΔE76 ≥ 57.57` и `ΔL* = 64.9` на тёмной сцене.
- [ ] **Производительность (`EN-15/G8`)**: K1 GPU `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарно `≤ 450k` трис, 60 FPS.
- [ ] **Атрибуция и NoAI**: 0 ассетов NoAI; 23 CC BY 4.0 модели Sketchfab занесены в `CREDITS` после повторной проверки `tags` на `/v3/models/<uid>`.
