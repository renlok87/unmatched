# Аудит и производственный чертёж карты: Helicarrier (Геликарриер)

- **Статус**: Визуальный аудит эскиза, каталог пропсов (38) и манифест реальных бесплатных 3D/PBR ассетов (Batch D)
- **Дата аудита**: 2026-12-04
- **Визуальный эталон**: Marmoreal (`docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K1-1920x1080.jpg`) + Soho Review-28 + правила `ENV-MAPS-PLAN.md` / `ENV-BACKDROP-RULES.md` / `ENV-HERO-LIGHT.md`
- **Связанные файлы**: [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`)

---

## §1. Изучение локации и визуальный аудит эскиза

### 1.1 Идентификация карты и статус в репозитории
- **Ключ / Slug**: `helicarrier`
- **Название EN / RU**: Helicarrier / Геликарриер
- **Набор Unmatched**: *Unmatched: For King and Country* (Marvel)
- **Герои набора**: Black Panther (Чёрная Пантера), Black Widow (Чёрная Вдова), Winter Soldier (Зимний Солдат)
- **Ссылочный эскиз каталога**: `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/xHRR53e7e2wUB5gJ0db6H.webp` (`1337×866 px`, формат 2–4 игроков, `420×275 мм`, `scrapedId: 20`; в git не коммитится по ENV-U3).
- **Официальная топология**: **29 игровых клеток**, **7 зон**, **4 стартовые позиции (`1`–`4`)**, **6 слотов жетонов предметов Marvel**. В `backend/prisma/fixtures/boards/`, `S08ArtBoardProfiles.json` и `EnvLayouts/` карта ещё не заведена.
- **Логотипы для обязательного logo paint-out**: нижний левый угол — плашка `UNMATCHED | HELICARRIER`; нижний правый угол — `MARVEL` (`© MARVEL`). При запекании `T_Helicarrier_Map_BC_4K` оба угла бесшовно закрашиваются текстурой высотных кучевых облаков и морской дымки под корпусом.

### 1.2 Полный визуальный разбор 7 зон (29 клеток) по эскизу `helicarrier.webp`
Каждая зона имеет уникальную тактильную текстуру внутри кругов (доступность при дальтонизме):

| # | Ключ зоны | Опорный HEX | Паттерн внутри кругов | Клеток (вкл. мультизоны) | Локация на палубе |
|---|---|---|---|---|---|
| 1 | `yellow` | `#E4D8B4` | Квадратная плиточная сетка палубы | 5 (вкл. Старт `4`) | Северная приподнятая надстройка командного острова |
| 2 | `orange` | `#C86D36` | Ромбовидное рифление (diamond plate) | 7 (3 чистые + 4 мульти, Старт `1` на СЗ) | Западная и центрально-западная лётная палуба |
| 3 | `brown-light` | `#E8BE76` | Диагональные полосы разметки ВПП | 5 (1 чистая + 4 мульти) | Центральная наклонная взлётно-посадочная полоса |
| 4 | `brown` | `#634B3C` | Тёмный обгоревший асфальт/копоть | 5 (2 чистые + 3 мульти, Старт `2` на востоке) | Восточная палуба вокруг горящего истребителя |
| 5 | `blue` | `#6F94B4` | Вертикально шлифованная бронесталь | 5 (1 чистая + 4 мульти, вкл. Старт `2`) | Восточная и ЮВ стартовая кромка крыла |
| 6 | `green` | `#88A54D` | Пятнистая оливковая палубная краска | 6 (1 чистая + 5 мульти, Старт `3` на ЮЗ) | Юго-западный свес палубы и сход к левой турбине |
| 7 | `violet` | `#534B7B` | Шестиугольная решётка (honeycomb) | 9 (4 чистые + 5 мульти, вкл. Старт `3`) | Два колоссальных утопленных ротора VTOL-турбин (Юг / ЮВ) |

### 1.3 Ключевые ориентиры (Landmarks) и 6 слотов жетонов предметов
1. **Командный остров (North Superstructure)**: вытянутая с запада на восток стальная надстройка с угловыми скосами, мачтой РЛС на СЗ, тремя круглыми люками вентиляции на восточной оконечности, чёрно-жёлтой полосой безопасности вдоль переборки и приподнятой палубой (Старт `4`).
2. **Две гигантские подъёмные VTOL-турбины (South-Center & SE)**: два массивных круглых броневых кольца, выступающих за южную линию борта, с многолопастными роторами, радиальными силовыми рёбрами и вращающимся потоком облаков под ними.
3. **Эшелон стелс-истребителей Щ.И.Т.**: 3 целых угловатых двухкилевых истребителя (серо-стальная броня + оранжевая окантовка) в плотном строю в **СВ углу**, 2 целых истребителя носом к катапульте на **западно-центральной палубе**, ещё 1 целый истребитель на **восточной ВПП**.
4. **3 подбитых горящих остова**: пылающий остов на **ЮЗ кромке** (у дуальной клетки orange/green), второй горящий обломок в **южно-центральном секторе** (над левой турбиной) и третий на **восточной ВПП** рядом со Стартом `2` — живая история боя прямо во время матча.
5. **Бортовая инфраструктура**: ряды белых цилиндрических **канистр спасательных плотов** вдоль крайнего западного борта, белая пунктирная осевая и перекрёстная разметка ВПП, жёлто-чёрный край безопасности вокруг всей палубы и турбин, компактный **палубный тягач** у восточно-центрального слота молнии, а за южным и западным бортом — стремительно бегущие **сине-бирюзовые стратосферные облака**.
6. **Особая игровая механика — 6 слотов жетонов предметов Marvel** *(по официальным правилам Restoration Games: в начале партии случайно выкладываются 3 жетона Scheme на слоты с молнией и 3 жетона Combat/Versatile на слоты с фиолетовым универсальным значком; Scheme тратит 1 действие и убирается в коробку, Combat усиливает боевую карту и убирается после боя)*:
   - **3 золотых слота Scheme (молния)**: (1) Север-Центр над второй клеткой командного острова; (2) Юго-Запад рядом с дуальной клеткой orange/green и горящим истребителем; (3) Восток-Центр рядом с тягачом у дуальной клетки brown-light/violet.
   - **3 фиолетовых слота Combat/Versatile (щит-вспышка)**: (1) Крайний Запад у бортовых плотов; (2) Центр-Юг между тремя зонами и левой турбиной рядом с горящим остовом; (3) Юго-Восток на броневом ободе правой VTOL-турбины.
   - Все 6 слотов запекаются плоскими контрастными маркерами на 4K-плите — ни один 3D-пропс или тень не имеет права их перекрывать.

---

## §2. Пространственная и диорамная анатомия

### 2.1 Игровая плита, рамка и поднос
- **Игровая плита (`map-image`)**: `1337×866 px` при **`2/3 UU/px` = `891.333 × 577.333 UU`** на `Z = -0.5 UU`. Все 29 клеток, линии ходов, 6 слотов предметов, разметка ВПП и три внутренних горящих обломка живут на `T_Helicarrier_Map_BC_4K` (`4096×4096`) + `GameMask_4K` + `GameSDF_4K` + `SpaceID_4K`.
- **Рамка диорамы (`ASSET-MAP-FRAME-002`)**: `frameUU = 24 UU` (`|X| ≤ 469.667`, `|Y| ≤ 312.667`). Дерево рамки (`M_MapFrameWood`) тонируется в глубокий холодный авианосный графит (`valueScaleSrgb 0.58`, `saturation 0.45`), скобы `MI_MapFrame002_Iron` (`+2 UU`, `ΔL* ≥ 19`) читаются как клёпаная корабельная бронесталь.
- **Поднос диорамы (`T2`)**: `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU`, `top Z = -3 UU`. Фартуки: Север `202.33 UU`, Восток/Запад `310.33 UU`, Юг `112.33 UU` (**строго `≤ 25 UU` над `Z = 0`**).

### 2.2 Композиция периметра (N / S / E / W)
| Фартук | Композиционная роль | Высоты пропсов (игровые UU, `×0.3`) | Ключевые пропсы |
|---|---|---|---|
| **Север (`-Y`)** | Бронированный командный остров и силуэт РЛС | `155–235 UU` (3–4.3× фигурки `55 UU`) | Многоярусный `command-island-superstructure` с окнами мостика (`flight-ops-console-interior`), вращающаяся `carrier-radar-mast-array`, тарелка `comms-dish-dome`, газоотбойный щит `jet-blast-deflector`, бронированный шлюз `island-blast-hatch`, вентиляция `island-vent-ductwork`, пост пожаротушения, на крайнем СВ — тактический `quinjet-vtol-gunship`. |
| **Запад (`-X`)** | Западный борт, спасательные плоты и повреждённый сектор | `35–130 UU` (с понижением к югу) | Ряды белых канистр `life-raft-canister-rack`, обугленные обломки `burning-fighter-wreck` (с внешним дымом/искрами Niagara строго за рамкой), бочки JP-5 `aviation-fuel-drums`, аэродромный генератор `auxiliary-power-unit`, канистры, барьеры и силовой кабель. |
| **Восток (`+X`)** | Эшелон стелс-истребителей и погрузочный спонсон | `55–165 UU` | Припаркованные `shield-stealth-fighter` со стремянкой `deck-steel-ladder` и колодками `aircraft-wheel-chocks`, палубный кран `deck-gantry-crane` (стрела отведена наружу), прожекторная мачта `deck-floodlight-mast`, тягач `flight-deck-tow-tractor`, паллеты боеприпасов и тележка газовых баллонов. |
| **Юг (`+Y`, ближний)** | **Строго `≤ 25 UU` над `Z = 0`!** Обрыв в стратосферу | `0..24 UU` выше `Z=0`; вниз `Z = -3 → -650 UU` | Наружные полукольца VTOL-турбин `vtol-lift-turbine-nacelle` (`+24 UU` верхний буртик, ротор уходит вниз до `-240 UU`), низкий бортовой мостик `deck-edge-catwalk-netting` (`+21.6 UU`), низкие огни ВПП `runway-edge-beacon` (`+11.4 UU`), отвесная броневая юбка `hull-armored-skirt-drop` и стремительный слой облаков `high-altitude-cloud-bank`. |

### 2.3 Выбор режима задника и инварианты `layout_check.py`
- **Рекомендуемый режим**: **`paste`** (как Marmoreal ENV-U16 и Soho Review-28): запечённый панорамный фон `8064×4536` с бегущими облаками и наружным крылом корпуса (`T_Helicarrier_ConceptPlateB` + `AnimMask`) + 38 внешних 3D PBR-пропсов без дублирования нарисованных двойников.
- **Условие перехода на `lit3d`**: если параллакс командного острова или восточного крана превысит `T5 > 6 px` на K2×1.6.
- **Инварианты**: 0 pivot пропсов и 0 эмиттеров внутри `|X| ≤ 471.67`, `|Y| ≤ 314.67`; клиренс `≥ 4 px` от всех 29 клеток и 6 слотов предметов на K1 (`D0 = 2340.2 UU`, `HFOV 35°`, `pitch -55°`, `yaw -90°`) и зумах `300..2880.2 UU`; у высотных западных/северных пропсов близ кромки проверяется отсутствие теней от ключа `[-55,30,0]` на клетках.

---

## §3. Поверхности, PBR-палитра материалов и микро-сторителлинг

### 3.1 Художественная планка и повторное использование `material-library`
Стиль — **фотореалистичная тактическая PBR-диорама военного авианосца** (матово-шершавое противоскользящее покрытие `Roughness 0.72–0.90`, сколотая серая корабельная эмаль, следы авиарезины, копоть и сажа вокруг турбин и пожаров; никакой мультяшной стилизации).

- **Повторно используемые CC0-наборы из `docs/art-pipeline/material-library/sources.json` (7)**:
  - `Metal038` (`steel_blued`) — тёмная бронесталь истребителей, мачт, кабелей, стоек турбин.
  - `Metal009` (`metal_forged`) — оцинкованная вентиляция, решётки, лопасти, стремянки.
  - `Metal012` (`steel_polished`) — штоки гидроцилиндров газоотбойных щитов и шасси.
  - `Metal017` *(резерв в библиотеке)* — обгоревшая корродированная обшивка подбитых остовов.
  - `Metal048A` (`brass`) — манометры баллонов и латунные вентили.
  - `Planks023A`, `Wood051` — армейские деревянные ящики и паллеты снабжения.

### 3.2 Новые проверенные CC0 PBR-текстуры (AmbientCG & Poly Haven 2K)
Все 15 идентификаторов проверены напрямую по живым API AmbientCG и Poly Haven 2026-12-04 (нулевое дублирование с `sources.json`):
- `DiamondPlate001` — ромбовидное рифление палубы и трапов острова.
- `MetalPlates010` & `MetalPlates013` — клёпаные бронеплиты командного острова, турбин и юбки корпуса.
- `MetalWalkway010` — перфорированная решётка бортовых мостиков безопасности.
- `PaintedMetal014` — сколотая серая военно-морская эмаль корпуса и фюзеляжей.
- `PaintedMetal008` — фирменная оранжевая окантовка крыльев истребителей Щ.И.Т.
- `PaintedMetal009` — сигнально-жёлтая эмаль палубного крана и колёсных колодок.
- `PaintedMetal017` — облупленная жёлто-чёрная сигнальная разметка (hazard stripes) вокруг турбин и шлюзов.
- `PaintedMetal007` — выцветшая синяя эмаль топливных бочек JP-5.
- `CorrugatedSteel009` — тёмный гофрированный лист броневорот ангара.
- `Asphalt019` — грубое противоскользящее покрытие палубной ВПП на наружных фартуках.
- `Concrete034` — тяжёлые противовесы и защитные отбойники спонсонов.
- `Rust001` & `Rust004` — окалина пожара и лёгкие морские солевые подтёки на стыках.
- `metal_plate_02` (Poly Haven CC0) — микро-шероховатость бронеплит спонсонов и крыши мостика.

### 3.3 Микро-сторителлинг и переходы
- **Переходы**: шершавая ВПП со следами чёрной резины → жёлто-чёрная полоса безопасности → перфорированный бортовой мостик → отвесная броня борта → облачная пелена; вокруг горящих остовов — радиальные шлейфы копоти, пробитые заклёпки, рассыпанные ящики ЗИП и брошенная стремянка.

---

## §4. Архитектура освещения и читаемость игрового поля

### 4.1 Базовый риг света (строгий бюджет: 1 Directional + 6 Point Lights, `EV100 = 2.05`)
Все 5 практических источников раскладки размещены **строго за рамкой (`|X| > 471.67` или `|Y| > 314.67`)** и не совпадают с одиночными игровыми зонами (`Jaccard < 0.5`):

| Источник | Тип / Роль | Позиция / Вращение | Интенсивность / Радиус | Цвет | Мерцание / Примечание |
|---|---|---|---|---|---|
| `key` | Directional (тени ВКЛ, CSM `3600 UU`, 2 каскада) | rot `[-55, 30, 0]` | `3.8 lux` | linear `[0.66, 0.78, 0.98]` | Холодный стратосферный пасмурно-сумеречный свет над облаками, `contactShadowLength: 0.1` |
| `sky` | Movable SkyLight (`TC_S08_AmbientDome`) | — | `2.7` | linear `[0.58, 0.72, 0.96]` | `lowerHemisphereIsBlack: false` (голубой отражённый свет от облачной пелены снизу) |
| `altitude-sky-fill` | Point #1 (профиль, без теней) | `[0, 0, 740]` | `210 cd` / `r 1250 UU` | linear `[0.78, 0.86, 1.0]` | Широкий холодный купол: держит `surround/map ≈ 0.64` |
| `bridge-tower-cyan` | Point #2 (раскладка, холодный) | `[-40, -355, 138]` | `46 cd` / `r 440 UU` | `#78C2E8` | Панорамное остекление мостика и экраны РЛС, `amp 0.04 @ 3.1 Hz` |
| `west-catwalk-amber` | Point #3 (раскладка, тёплый) | `[-525, 110, 96]` | `52 cd` / `r 430 UU` | `#FF9B42` | Отсвет пожара западного обломка и бортовых огней, `amp 0.14 @ 2.3 Hz` |
| `ne-launch-flood-cool` | Point #4 (раскладка, холодный) | `[520, -245, 135]` | `48 cd` / `r 440 UU` | `#9EC8F0` | Прожекторная мачта стоянки СВ эшелона истребителей, `amp 0.04 @ 4.7 Hz` |
| `east-wreck-fire-warm` | Point #5 (раскладка, тёплый) | `[530, 35, 92]` | `46 cd` / `r 400 UU` | `#FF8E3C` | Тёплый отблеск восточного горящего остова на кране и палубе, `amp 0.16 @ 1.9 Hz` |
| `turbine-rim-amber` | Point #6 (раскладка, тёплый) | `[290, 345, 58]` | `44 cd` / `r 430 UU` | `#FFA84C` | Сигнальные маяки и тёплая решётка правого VTOL-ротора, `amp 0.10 @ 1.3 Hz` |

### 4.2 Подсветка миниатюр (`heroLight`, Channel 1 only, `litPedestal: false`)
- **H-key**: `22.0 lux`, `#FFF0E0`, `azimuthDeg: 60`, `elevationDeg: 42`, `aimHeight: 0.55`, конусы `22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.28`, `contactShadowLength: 0.1` — подчёркивает фактуру тёмных тактических костюмов Black Panther, Black Widow и металлизированной руки Winter Soldier без клиппинга (`D3 ≤ 0.5%`).
- **H-rim**: `10.5 lux`, `#B4D6FF`, `azimuthDeg: 165`, `elevationDeg: 22`, конусы `16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.52` — ледяной высотный контровой контур.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`.

### 4.3 `mapGrade`, `ExponentialHeightFog` и точный CIELAB-аудит `ΔE76 ≥ 23.2`
- **`mapGrade`**: `nightEV: -0.20`, `nightSaturation: 0.88`, `lift: 1.54`, `nightTintLinear: [0.98, 1.0, 1.04]`, `maskSaturation: 1.32`, `liftSaturation: 1.22`, `maskInverseTintLinear: [1.02, 1.0, 0.95]`.
- **`ExponentialHeightFog`**: `colorLinear: [0.18, 0.28, 0.38]`, `density: 0.25`, `heightFalloff: 0.18`, `heightZ: -240`, `startDistanceUU: 2880`, `endDistanceUU: 6400`, `maxOpacity: 0.72`, volumetric OFF.
- **Точные значения CIELAB `ΔE76` (вычислены для опорных цветов 7 зон)**:
  1. `yellow (#E4D8B4)` ↔ `brown-light (#E8BE76)` = **`24.94`** (ближайшая пара на доске; разделяются квадратной плиткой vs диагональными полосами и контрастом светлоты, запас выше порога `23.2`).
  2. `blue (#6F94B4)` ↔ `violet (#534B7B)` = **`32.43`** (смежные на правой VTOL-турбине — уверенный запас).
  3. `brown-light (#E8BE76)` ↔ `green (#88A54D)` = **`34.07`**; `orange (#C86D36)` ↔ `brown-light (#E8BE76)` = **`35.03`**; `brown (#634B3C)` ↔ `violet (#534B7B)` = **`39.67`** — все пары `≥ 24.94`!
  4. **UI-риск**: `brown-light (#E8BE76)` ↔ золотое кольцо досягаемости `#FFC857` = **`20.91`** (плюс 3 золотых слота молнии). *Решение*: обязателен тёмный контур кольца `reach.strokeUU: 1.5` (`#14110C`) и жёсткая тёмная окантовка квадратных слотов предметов.

---

## §5. Живое движение, внешние VFX и Ambient SFX

### 5.1 VFX и анимации (строго вне маркеров, `reducedMotion: "off"|"freeze"`)
- **Шейдер `AnimMask` RGBA (`T_Helicarrier_ConceptAnim`)**:
  - **R** — мерцание 5 практических пулов (прожектор стоянки, огни пожара на кромках, маяки турбин, окна мостика; размах `6–15%`).
  - **G** — вибрация и лёгкое вращение кабелей/антенн на встречном высотном ветре (`ampPx 0.30`, `0.38 Hz`).
  - **B** — стремительный дрейф высотной облачной пелены под корпусом (`opacity 0.28`, `panPxPerS [-18.0, 4.0]`, `colorSrgb #587D8C`, `ΔL* 3–8`).
  - **A** — вихревая дымка и искажение тепла над ободами южных VTOL-турбин (`ampPx 1.6`).
- **Внешние CPU Niagara-эмиттеры (`warmupS: 4.0`, заморожены в `-Bench`, строго вне `|X| ≤ 471.67, |Y| ≤ 314.67`)**:
  1. `NS_Env_HelicarrierCloudRush` (×2, ЮЗ и ЮВ ниже кромки `Z = -90 UU`) — рваные клочья облачного пара, проносящиеся вдоль броневой юбки (`≤ 28` спрайтов).
  2. `NS_Env_TurbineDownwashMist` (×2, в соплах южных турбин за рамкой `Y > 330 UU`) — кольцевые вихри конденсата вокруг лопастей (`≤ 24` спрайтов).
  3. `NS_Env_WreckSmokeEmbers` (×2, на западном и восточном наружных обломках `|X| > 505 UU`) — тёмно-серый сносимый ветром дым + редкие искры (`≤ 20` частиц, без яркого красного пересвета).
- **Анимации акторов (`anims`)**: плавное вращение роторов `vtol-lift-turbine-nacelle` (`2.6 rad/s`), медленное вращение радара `carrier-radar-mast-array` (`0.12 Hz`), поворот `deck-security-camera` (`±14° @ 0.08 Hz`).

### 5.2 Ambient SFX (`02-audio-design.md` §4.8, `Ambience` bus)
- **Музыкальная совместимость**: тоника **A** (A Aeolian / A Dorian, 92–104 BPM); расчистка частот ниже `180 Hz` (низкий гул VTOL-турбин) и `> 5.5 kHz` (высотный ветер).
- **Stereo bed** (90 с бесшовный луп, `-38 LUFS`): глубокий ровный низкочастотный гул гигантских подъёмных турбин + плотный ровный поток высотного ветра над металлической палубой.
- **Точечные one-shots** (макс. **3**, `-30 ± 3 LUFS`, без звуков, похожих на удары/выстрелы боя):
  1. `sfx_hc_wind_gust_metal` (интервал 16–38 с, pan `±0.4`) — порыв стратосферного ветра с приглушённым свистом в антеннах РЛС.
  2. `sfx_hc_comms_ping` (интервал 28–65 с, pan `0.0`, Север) — тихий приглушённый радиопинг/трель сонара с командного мостика.
  3. `sfx_hc_hull_creak_steam` (интервал 35–80 с, pan `+0.5`) — далёкое металлическое поскрипывание переборок и короткий сброс гидравлического клапана катапульты.

---

## §6. Полный каталог пропсов (38 уникальных позиций)

100% соответствие ключей, приоритетов, размеров, лимитов треугольников и маршрутов с [props.json](props.json) и [sourcing.json](sourcing.json) (`gameHeightUU = sizeM[2] × 30`):

| # | Key | Название RU / EN | Приор. | Роль | `sizeM` (м) → `H` (UU) | Размещение | Tris cap | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---|---|---|
| 1 | `shield-stealth-fighter` | Стелс-истребитель Щ.И.Т. / S.H.I.E.L.D. stealth carrier fighter jet | P0 | hero | `5.2×7.6×2.2` → `66` | `perimeter_east` | 12000 | `free_kitbash` |
| 2 | `quinjet-vtol-gunship` | Тактический VTOL-конвертоплан / Heavy tactical VTOL Quinjet gunship | P0 | hero | `6.4×7.2×2.6` → `78` | `perimeter_north` | 12000 | `free_kitbash` |
| 3 | `burning-fighter-wreck` | Подбитый горящий истребитель / Battle-damaged burning jet wreck | P0 | animated | `4.2×4.8×1.6` → `48` | `perimeter_west` | 9000 | `free_kitbash` |
| 4 | `vtol-lift-turbine-nacelle` | Колоссальная VTOL-турбина / Colossal recessed VTOL lift turbine nacelle | P0 | animated | `14.0×14.0×0.8` → `24` | `perimeter_south` | 18000 | `free_kitbash` |
| 5 | `command-island-superstructure` | Командный остров авианосца / Armored carrier command island superstructure | P0 | hero | `14.5×4.2×6.2` → `186` | `perimeter_north` | 24000 | `blender_procedural` |
| 6 | `carrier-radar-mast-array` | Антенно-радарная мачта РЛС / Carrier lattice radar mast and rotating array | P0 | animated | `2.8×2.8×6.8` → `204` | `perimeter_north` | 10000 | `free_kitbash` |
| 7 | `deck-gantry-crane` | Палубный грузовой кран / Flight-deck ordnance gantry crane | P0 | hero | `3.2×4.4×4.8` → `144` | `perimeter_east` | 9000 | `free_direct` |
| 8 | `flight-deck-tow-tractor` | Палубный тягач-буксировщик / Flight-deck aircraft tow tractor | P0 | hero | `1.8×3.2×1.35` → `40.5` | `perimeter_east` | 6000 | `free_kitbash` |
| 9 | `jet-blast-deflector` | Газоотбойный щит катапульты / Hydraulic jet blast deflector panel | P0 | backdrop | `4.2×2.4×2.0` → `60` | `perimeter_north` | 4500 | `blender_procedural` |
| 10 | `deck-edge-catwalk-netting` | Бортовой мостик с сеткой / Carrier deck-edge catwalk and safety netting | P0 | backdrop | `4.5×1.3×0.72` → `21.6` | `perimeter_south` | 4000 | `blender_procedural` |
| 11 | `hull-armored-skirt-drop` | Броневая юбка корпуса / Downward armored Helicarrier hull skirt | P0 | backdrop | `12.0×2.4×0.6` → `18` | `perimeter_south` | 12000 | `blender_procedural` |
| 12 | `deck-floodlight-mast` | Палубная прожекторная мачта / Flight-deck tactical floodlight mast | P0 | animated | `0.9×0.9×3.1` → `93` | `perimeter_east` | 3500 | `free_direct` |
| 13 | `tactical-item-slots-plate` | 6 слотов жетонов предметов / Marvel Battlefield Item token slot markers (6) | P0 | dressing | `0.85×0.85×0.02` → `0.6` | `plate_baked` | 120 | `blender_procedural` |
| 14 | `comms-dish-dome` | Тарелка спутниковой связи / Tactical satellite communications dish | P0 | animated | `2.2×2.2×2.8` → `84` | `perimeter_north` | 6000 | `free_direct` |
| 15 | `military-supply-crate` | Военный контейнер снабжения / Military stenciled supply crate | P1 | dressing | `1.3×0.85×0.78` → `23.4` | `perimeter_north` | 2500 | `free_direct` |
| 16 | `cargo-supply-pallet` | Грузовая паллета с ящиками / Strapped military cargo supply pallet | P1 | dressing | `1.4×1.2×1.05` → `31.5` | `perimeter_east` | 3500 | `free_kitbash` |
| 17 | `munitions-ammo-boxes` | Стальные ящики боеприпасов / Steel military ammunition boxes | P1 | dressing | `0.75×0.55×0.45` → `13.5` | `perimeter_east` | 2200 | `free_direct` |
| 18 | `aviation-fuel-drums` | Бочки авиатоплива JP-5 / Aviation JP-5 steel fuel drums | P1 | dressing | `1.25×0.85×0.92` → `27.6` | `perimeter_west` | 2800 | `free_direct` |
| 19 | `fuel-jerrycan-rack` | Канистры топлива и масла / Military steel fuel jerrycans | P1 | dressing | `0.7×0.45×0.5` → `15` | `perimeter_west` | 2000 | `free_direct` |
| 20 | `pressurized-gas-cylinders` | Тележка газовых баллонов / Pressurized nitrogen and welding cylinder cart | P1 | dressing | `0.95×0.75×1.55` → `46.5` | `perimeter_east` | 3500 | `free_direct` |
| 21 | `auxiliary-power-unit` | Аэродромный генератор (АПА) / Flight-deck auxiliary power unit cart | P1 | animated | `1.55×1.05×1.15` → `34.5` | `perimeter_west` | 4500 | `free_direct` |
| 22 | `deck-tool-chest-cart` | Инструментальная тележка / Rolling deck-crew steel tool cart | P1 | dressing | `1.1×0.65×1.05` → `31.5` | `perimeter_north` | 3500 | `free_direct` |
| 23 | `life-raft-canister-rack` | Канистры спасательных плотов / Deck-edge cylindrical life-raft canister rack | P1 | dressing | `3.2×0.85×1.1` → `33` | `perimeter_west` | 3000 | `blender_procedural` |
| 24 | `island-blast-hatch` | Бронированный шлюз ангара / Armored island hangar shutter and bulkhead hatch | P1 | dressing | `3.6×0.55×2.9` → `87` | `perimeter_north` | 3500 | `free_kitbash` |
| 25 | `island-vent-ductwork` | Корабельная вентиляция / Naval bulkhead ventilation ducts and manifolds | P1 | dressing | `3.4×0.9×1.8` → `54` | `perimeter_north` | 4000 | `free_direct` |
| 26 | `deck-power-cables` | Силовые кабели палубы / Heavy flight-deck insulated power cables | P1 | dressing | `2.8×1.4×0.14` → `4.2` | `perimeter_all` | 2000 | `free_direct` |
| 27 | `runway-edge-beacon` | Сигнальный огонь ВПП и турбин / Low-profile runway and turbine edge beacon | P1 | animated | `0.35×0.35×0.38` → `11.4` | `perimeter_south` | 1200 | `blender_procedural` |
| 28 | `fire-suppression-station` | Пост пожаротушения палубы / Deck fire-suppression extinguisher and alarm station | P1 | dressing | `0.8×0.4×1.15` → `34.5` | `perimeter_north` | 2400 | `free_kitbash` |
| 29 | `caged-bulkhead-sconce` | Бронированный светильник / Caged naval bulkhead wall sconce | P2 | animated | `0.32×0.28×0.45` → `13.5` | `perimeter_north` | 1800 | `free_direct` |
| 30 | `deck-junction-box` | Силовой электрошкаф / Naval steel electrical distribution box | P2 | dressing | `0.75×0.35×1.1` → `33` | `perimeter_north` | 2000 | `free_direct` |
| 31 | `deck-security-camera` | Камера слежения палубы / Armored flight-deck surveillance camera | P2 | animated | `0.35×0.55×0.35` → `10.5` | `perimeter_north` | 1800 | `free_direct` |
| 32 | `flight-ops-console-interior` | Консоли мостика управления / Bridge flight-operations control console | P2 | dressing | `2.8×1.1×1.3` → `39` | `perimeter_north` | 5000 | `free_direct` |
| 33 | `deck-hand-truck` | Грузовая тележка-рокла / Industrial steel freight hand truck | P2 | dressing | `0.6×0.55×1.3` → `39` | `perimeter_east` | 2000 | `free_direct` |
| 34 | `plastic-equipment-bins` | Тактические кейсы и аптечка / Tactical rugged equipment bins and field medkit | P2 | dressing | `0.85×0.55×0.52` → `15.6` | `perimeter_west` | 2000 | `free_direct` |
| 35 | `aircraft-wheel-chocks` | Колёсные колодки и швартовка / Aircraft wheel chocks and deck tie-down chains | P2 | dressing | `1.1×0.9×0.24` → `7.2` | `perimeter_east` | 1500 | `blender_procedural` |
| 36 | `deck-steel-ladder` | Трап-стремянка авиатехников / Aircraft maintenance sectioned metal ladder | P2 | dressing | `0.65×0.9×1.9` → `57` | `perimeter_east` | 2200 | `free_direct` |
| 37 | `caution-barrier-stanchions` | Защитный барьер и сетка / Deck-edge concrete blast curb and chainlink screen | P2 | dressing | `2.4×0.55×1.35` → `40.5` | `perimeter_west` | 2800 | `free_direct` |
| 38 | `high-altitude-cloud-bank` | Ярус стратосферных облаков / Layered high-altitude cumulus cloud deck | P2 | backdrop | `35.0×22.0×0.5` → `15` | `perimeter_south` | 1200 | `blender_procedural` |

**Сводка маршрутов**: `free_direct` — **20**, `free_kitbash` — **9**, `blender_procedural` — **9**, `custom_tripo` — **0** (100% закрывается бесплатными реалистичными библиотеками и модулями Blender!).

---

## §7. Реестр проверенных бесплатных 3D-ассетов (CC0 / NASA Public Domain / CC BY 4.0)

> **Контроль NoAI и качества**: все 30 моделей Poly Haven проверены по живому API `api.polyhaven.com/assets?t=models` (CC0-1.0); 3 модели NASA проверены в репозитории `nasa/NASA-3D-Resources` (Public Domain); 5 моделей Sketchfab проверены 2026-12-04 по `api.sketchfab.com/v3/search` (`isDownloadable=true`, лицензия CC BY 4.0, 0 тегов `noai`/`createdwithai`/`stylized`/`cartoon`/`toy`/`lowpoly`). **Обязательный пред-импортный гейт Sketchfab**: перед скачиванием бинарников повторно проверить массив `tags` на `/v3/models/<uid>`; при появлении ограничения — откат к CC0 Poly Haven + NASA 3D + Blender procedural.

| Ключ в `sourcing.json` | Источник | Лицензия | NoAI | Целевые пропсы | Ссылка и заметки по доработке |
|---|---|---|---|---|---|
| `ext-sf-f38-stealth-fighter` | Sketchfab (MirzaArrafiERV_45) | CC BY 4.0 | ОК | `shield-stealth-fighter`, `burning-fighter-wreck` | `https://sketchfab.com/3d-models/none-b8fcf0e71572448cae6806b166be2a76` — децимация `≤12k`, серая матовая броня + оранжевая окантовка + обугленный вариант |
| `ext-sf-fa18-super-hornet` | Sketchfab (andertan) | CC BY 4.0 | ОК | `shield-stealth-fighter` | `https://sketchfab.com/3d-models/none-f71e9fea01e24fea9b1b380161d21d38` — альтернативный палубный истребитель для разнообразия СВ эшелона |
| `ext-sf-heavy-vtol-gunship` | Sketchfab (Kai Xiang) | CC BY 4.0 | ОК | `quinjet-vtol-gunship` | `https://sketchfab.com/3d-models/none-86d336e0fa6f40329de8cda4a71d8a17` — тактический VTOL Квинджет для внешнего СВ/СЗ спонсона |
| `ext-sf-turbine-jet-engine` | Sketchfab (KarltheDesigner) | CC BY 4.0 | ОК | `vtol-lift-turbine-nacelle` | `https://sketchfab.com/3d-models/none-cff70b11748c42ca88c97f2acee96462` — донор лопаток ротора внутрь процедурного бронекольца турбины |
| `ext-sf-wooden-supply-pallet` | Sketchfab (Alpha) | CC BY 4.0 | ОК | `cargo-supply-pallet` | `https://sketchfab.com/3d-models/none-d439a6842f04484f92f84af295839fda` — в связке с `wooden_crate_02` |
| `ext-nasa-tall-dish` | NASA 3D Resources | Public Domain | ОК | `carrier-radar-mast-array` | `https://github.com/nasa/NASA-3D-Resources/tree/master/3D%20Models/Tall%20Dish` — вращающийся радар на мачте острова |
| `ext-nasa-70m-dish` | NASA 3D Resources | Public Domain | ОК | `comms-dish-dome` | `https://github.com/nasa/NASA-3D-Resources/tree/master/3D%20Models/70-meter%20Dish` — спутниковая тарелка на восточном крыле мостика |
| `ext-nasa-jsc-mission-control` | NASA 3D Resources | Public Domain | ОК | `flight-ops-console-interior` | `https://github.com/nasa/NASA-3D-Resources/tree/master/3D%20Models/JSC%20Mission%20Control%20Room` — консоли управления внутри остекления мостика |
| `ext-ph-overhead-crane` | Poly Haven | CC0-1.0 | ОК | `deck-gantry-crane` | `https://polyhaven.com/a/overhead_crane` — палубный кран восточного спонсона |
| `ext-ph-flood-lights` | Poly Haven | CC0-1.0 | ОК | `deck-floodlight-mast` | `https://polyhaven.com/a/flood_lights` — прожекторные мачты |
| `ext-ph-old-military-compressor`, `ext-ph-portable-generator` | Poly Haven | CC0-1.0 | ОК | `flight-deck-tow-tractor`, `auxiliary-power-unit` | `https://polyhaven.com/a/old_military_compressor`, `https://polyhaven.com/a/portable_generator` |
| `ext-ph-old-military-crate`, `ext-ph-wooden-military-crate`, `ext-ph-ammo-box` | Poly Haven | CC0-1.0 | ОК | `military-supply-crate`, `munitions-ammo-boxes` | `https://polyhaven.com/a/old_military_crate`, `https://polyhaven.com/a/wooden_military_crate`, `https://polyhaven.com/a/ammo_box` |
| `ext-ph-barrel-01`, `ext-ph-barrel-03`, `ext-ph-metal-jerrycan*` | Poly Haven | CC0-1.0 | ОК | `aviation-fuel-drums`, `fuel-jerrycan-rack` | `Barrel_01`, `barrel_03`, `metal_jerrycan`, `metal_jerrycan_green` |
| `ext-ph-portable-welding-cart`, `ext-ph-propane-tank`, `ext-ph-tool-cart`, `ext-ph-industrial-storage-cart` | Poly Haven | CC0-1.0 | ОК | `pressurized-gas-cylinders`, `deck-tool-chest-cart` | Полный комплект наземного/палубного обслуживания авиации |
| `ext-ph-rollershutter-door`, `ext-ph-modular-airducts`, `ext-ph-modular-industrial-pipes`, `ext-ph-modular-electric-cables` | Poly Haven | CC0-1.0 | ОК | `island-blast-hatch`, `island-vent-ductwork`, `deck-power-cables` | Индустриальная обвязка северного командного острова |
| `ext-ph-fire-extinguisher`, `ext-ph-fire-alarm`, `ext-ph-industrial-caged-sconce`, `ext-ph-power-and-utility-box`, `ext-ph-security-camera-01`, `ext-ph-spacecraft-instrument`, `ext-ph-hand-truck`, `ext-ph-plastic-container-and-medbox`, `ext-ph-ladder-sectioned-01`, `ext-ph-concrete-barrier`, `ext-ph-chainlink-fence` | Poly Haven | CC0-1.0 | ОК | все остальные P1/P2 пропсы | Полные URL и переработка зафиксированы в `sourcing.json` |
| `reuse-ph-wooden-crate-02`, `reuse-fab-ai-allowed-packs` | Проект / Fab (AI-allowed) | CC0 / Personal + CC BY 4.0 | ОК | `cargo-supply-pallet`, `burning-fighter-wreck` | Повторное использование без дозагрузки |

- **EN-поисковые запросы для добора**: `"aircraft carrier flight deck props PBR"`, `"military VTOL stealth jet low poly PBR"`, `"naval radar mast antenna CC0"`, `"flight deck tow tractor mule 3d model"`.

---

## §8. Черновик профиля `S08ArtBoardProfiles.json` и QA-чеклист

### 8.1 Черновик светового профиля (`helicarrier-altitude`) и записи доски (`helicarrier-original`)
```json
{
  "lightProfile": {
    "id": "helicarrier-altitude",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": {
      "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
      "intensity": 3.8, "colorLinear": [0.66, 0.78, 0.98], "castShadows": true,
      "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
    },
    "sky": {
      "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
      "lowerHemisphereIsBlack": false, "intensity": 2.7, "colorLinear": [0.58, 0.72, 0.96]
    },
    "fog": {
      "colorLinear": [0.18, 0.28, 0.38], "density": 0.25, "heightFalloff": 0.18,
      "heightZ": -240, "startDistanceUU": 2880, "endDistanceUU": 6400, "maxOpacity": 0.72
    },
    "mapGrade": {
      "nightEV": -0.20, "nightSaturation": 0.88, "lift": 1.54,
      "nightTintLinear": [0.98, 1.0, 1.04], "maskSaturation": 1.32,
      "liftSaturation": 1.22, "maskInverseTintLinear": [1.02, 1.0, 0.95]
    },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": {
      "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
      "key": { "lux": 22.0, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.28, "contactShadowLength": 0.1 },
      "rim": { "lux": 10.5, "colorSrgb": "#B4D6FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.52 },
      "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
    },
    "points": [
      { "name": "altitude-sky-fill", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 210, "radiusUU": 1250, "colorLinear": [0.78, 0.86, 1.0] }
    ]
  },
  "boardDraft": {
    "id": "helicarrier-original",
    "surface": "map-image",
    "srcSize": [1337, 866],
    "uuPerPx": 0.666667,
    "k1DistanceMul": 1.25,
    "mapFrame": { "kit": "frame-002" },
    "conceptPaste": { "default": "on", "mode": "paste" },
    "expect": { "spaces": 29, "zones": 7, "itemSlots": { "scheme": 3, "combatVersatile": 3 } },
    "zoneIconSrgb": {
      "yellow": "#E4D8B4", "orange": "#C86D36", "brown-light": "#E8BE76",
      "brown": "#634B3C", "blue": "#6F94B4", "green": "#88A54D", "violet": "#534B7B"
    }
  }
}
```

### 8.2 Чеклист QA при сборке и приёмке
- [ ] **Logo Paint-Out**: `UNMATCHED | HELICARRIER` (ЮЗ) и `MARVEL` (ЮВ) полностью удалены на `T_Helicarrier_Map_BC_4K`.
- [ ] **`layout_check.py`**: 0 пропсов/эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; южный ближний пояс (`vtol-lift-turbine-nacelle`, `deck-edge-catwalk-netting`, `runway-edge-beacon`) строго `≤ 25 UU`; клиренс `≥ 4 px` от всех 29 клеток и 6 слотов предметов на K1 и всех зумах.
- [ ] **Свет и читаемость (`T1/T2/T3/D3/G5`)**: `1` Directional `[-55,30,0]` + `6` Point Lights (`combinedBudgetOk=1`, `EV100=2.05`, `litPedestal=false`); минимальная пара зон `ΔE76 ≥ 23.2` (`yellow ↔ brown-light = 24.94`); `D3` highlight clip `≤ 0.5%`; `D4edge ≥ 1.15`; золотое кольцо `#FFC857` с обводкой `#14110C` (`strokeUU 1.5`) читается на зоне `brown-light`.
- [ ] **Плотность и параллакс (`T4/T5`)**: `≥ 0.8 texels/px` в зоне 300 px от рамки; параллакс `≤ 6 px` на K1→K2×1.6.
- [ ] **Производительность (`EN-15/G8`)**: K1 GPU `≤ 2.60 ms` (`paste`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарно `≤ 450k` трис, 60 FPS (`p95 ≤ 16.7 ms`).
- [ ] **Атрибуция и NoAI**: 0 ассетов NoAI; 5 CC BY 4.0 моделей Sketchfab занесены в `CREDITS` после повторного гейта `tags`.
