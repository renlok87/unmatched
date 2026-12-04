# Аудит и производственный чертёж карты: The Raft (Рафт)

- **Статус**: Визуальный аудит эскиза, каталог пропсов (38) и манифест реальных бесплатных 3D/PBR ассетов (Batch D)
- **Дата аудита**: 2026-12-04
- **Визуальный эталон**: Marmoreal (`docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K1-1920x1080.jpg`) + Sarpedon (`lit3d`) + Soho Review-28 + правила `ENV-MAPS-PLAN.md` / `ENV-BACKDROP-RULES.md` / `ENV-HERO-LIGHT.md`
- **Связанные файлы**: [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`)

---

## §1. Изучение локации и визуальный аудит эскиза

### 1.1 Идентификация карты и статус в репозитории
- **Ключ / Slug**: `the-raft`
- **Название EN / RU**: The Raft / Рафт
- **Набор Unmatched**: *Unmatched: Redemption Row* (Marvel)
- **Герои набора**: Ghost Rider (Призрачный Гонщик), Luke Cage (Люк Кейдж), Moon Knight (Лунный Рыцарь)
- **Ссылочный эскиз каталога**: `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/FIajsLAgZZoCrXJENfxj4.webp` (`1337×866 px`, формат 2–4 игроков, `420×275 мм`, `scrapedId: 12`; в git не коммитится по ENV-U3).
- **Официальная топология**: **31 игровая клетка**, **8 зон** *(самая плотная цветовая карта батча!)*, **4 стартовые позиции (`1`–`4`)**, **6 слотов жетонов предметов Marvel**. В `backend/prisma/fixtures/boards/`, `S08ArtBoardProfiles.json` и `EnvLayouts/` карта ещё не заведена.
- **Логотипы для обязательного logo paint-out**: нижний левый угол — `UNMATCHED | THE RAFT`; нижний правый угол — `MARVEL` (`© MARVEL`). При запекании `T_TheRaft_Map_BC_4K` закрашиваются тёмными океаническими волнами с пеной (ЮЗ) и плитами пола восточной пультовой (ЮВ).

### 1.2 Полный визуальный разбор 8 зон (31 клетка) по эскизу `the-raft.webp`
Каждая из 8 зон обладает отчётливым индустриальным паттерном внутри кругов для доступности при дальтонизме:

| # | Ключ зоны | Опорный HEX (калибр.) | Паттерн внутри кругов | Клеток (вкл. мультизоны) | Локация внутри Рафта |
|---|---|---|---|---|---|
| 1 | `blue-dark` | `#0E4263` *(сырой `#144C6D`)* | Тёмные пятна мокрых брызг/волн | 5 (3 чистые + 2 дуальные, Старт `3` на СЗ) | СЗ и западная открытая океанская пристань и трап |
| 2 | `brown` | `#A1563C` | Клёпаная ржаво-коричневая бронеплита | 5 (3 чистые + 2 дуальные, Старт `1` на ЮЗ) | Юго-западная вертолётная площадка «5» с оранжевым вертолётом |
| 3 | `blue-light` | `#4BB4CA` | Голубая ромбовидная сетка просечной стали | 5 (2 чистые + 3 дуальные) | Северный коридор камер строгого режима с белой подсветкой |
| 4 | `yellow` | `#C6863C` | Янтарные продольные планки-рёбра мостика | 5 (все 5 дуальные!) | Центральная вертикальная ось-мостик С–Ю через паноптикум |
| 5 | `blue` | `#617C94` *(сырой `#59738A`)* | Стальной круглый люк с заклёпками | 7 (4 чистые + 3 дуальные) | Центральное круглое кольцо ядра паноптикума |
| 6 | `gray` | `#AAB7BD` | Светло-серебристый рифлёный лист (diamond plate) | 4 (1 чистая + 3 дуальные) | Южный технический мостик |
| 7 | `green` | `#3B8F56` | Матрица бинарного кода `100101` | 6 (все 6 дуальные, Старт `2` на востоке) | СВ / Восточный сектор пультов наблюдения |
| 8 | `violet` | `#6D5FA6` | Тактическая индиго-гексагональная решётка | 7 (все 7 дуальные, Старт `4` на ЮВ) | Восточный / ЮВ командный центр и серверные стойки |

### 1.3 Ключевые ориентиры (Landmarks) и 6 слотов жетонов предметов
1. **Центральное круглое ядро паноптикума (Center Panopticon Core)**: глубокий круглый шахтный колодец с концентрическими стальными кольцами в центре доски, опоясанный мощным **терракотово-красным броневым воротником**, четырьмя тёмными угловыми **глубокими шахтами-провалами** по углам и вертикальным мостиком С–Ю.
2. **Северный блок камер строгого режима (North Cellblock)**: длинный стальной решётчатый проход вдоль ослепительно-белых люминесцентных полос, подсвечивающих шлюзовые двери камер в северной стене.
3. **Западная штормовая пристань и ЮЗ вертолётная площадка «5» (West / SW Exterior)**: тёмный штормовой Атлантический океан с подсвеченной голубой пеной бьётся прямо о СЗ ступени (Старт `3`) и западный волнорез; на ЮЗ бетонной площадке с белым трафаретом **`5`** и стрелкой **`12`** стоит **оранжевый транспортно-спасательный вертолёт** (Старт `1`).
4. **Восточное крыло охраны и пультовая (East Surveillance Wing)**: **шесть угловых многоэкранных консолей** с операторскими стульями, выстроенных веером (Старты `2` и `4`), и крупный **главный настенный пульт наблюдения** по центру восточной стены с живыми видеоэкранами.
5. **Особая игровая механика — 6 слотов жетонов предметов Marvel** *(3 Scheme с золотой молнией + 3 Combat/Versatile с фиолетовым универсальным щитом-вспышкой; случайная раскладка на старте по официальным правилам Restoration Games)*:
   - **3 золотых слота Scheme (молния)**: (1) западная пристань слева от нижнего тёмно-синего круга; (2) северно-западный край красного броневого воротника паноптикума; (3) юго-восточный край кольца паноптикума над нижней шахтой.
   - **3 фиолетовых слота Combat/Versatile (щит-вспышка)**: (1) западная площадка у спуска к океану (между blue-dark и brown); (2) самый центр паноптикума (слева от центральной клетки мостика); (3) крайний восток прямо перед главным настенным монитором охраны!

---

## §2. Пространственная и диорамная анатомия

### 2.1 Игровая плита, рамка и поднос
- **Игровая плита (`map-image`)**: `1337×866 px` при **`2/3 UU/px` = `891.333 × 577.333 UU`** на `Z = -0.5 UU`. Все 31 клетка, 6 слотов предметов, центральная шахта паноптикума, терракотовый воротник, трафарет `5` и внутренние 6 консолей запекаются на `T_TheRaft_Map_BC_4K` + `GameMask_4K` + `GameSDF_4K` + `SpaceID_4K`.
- **Рамка диорамы (`ASSET-MAP-FRAME-002`)**: `frameUU = 24 UU` (`|X| ≤ 469.667`, `|Y| ≤ 312.667`). Дерево рамки (`M_MapFrameWood`) тонируется в мокрый угольно-стальной графит (`valueScaleSrgb 0.56`, `saturation 0.40`), скобы `MI_MapFrame002_Iron` (`+2 UU`, `ΔL* ≥ 20`) — оцинкованная бункерная сталь с заклёпками.
- **Поднос диорамы (`T2`)**: `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU`, `top Z = -3 UU`. Южный ближний пояс (`Y > 312.67`) строго ограничен **`≤ 25 UU` над `Z = 0`**.

### 2.2 Композиция периметра (N / S / E / W)
| Фартук | Композиционная роль | Высоты пропсов (игровые UU, `×0.3`) | Ключевые пропсы |
|---|---|---|---|
| **Север (`-Y`)** | Бункерный ярус камер строгого режима и радар | `135–165 UU` (2.5–3× фигурки `55 UU`) | Бруталистский `reinforced-cellblock-tier` с решётчатыми дверьми `barred-containment-cell-door`, внутренними `prison-cell-interior-unit`, яркими полосами `fluorescent-cellblock-lightbar`, вентиляцией `industrial-ventilation-ducts`, электрощитами, хозяйственной тележкой и вращающейся вышкой РЛС `offshore-radar-comms-tower` на СВ крыше. |
| **Запад (`-X`)** | Штормовая пристань, вышка прожекторов и вертолёт | `45–138 UU` | На СЗ — высокая `watchtower-floodlight-mast`, аварийный генератор `backup-diesel-generator`, сетка `chainlink-detention-cage`, кнехт и спасательный круг `dockside-lifebuoy-station`, стальные наружные марши `maintenance-steel-ladder` над камнями `coastal-wave-breaker-rocks` и буем `offshore-warning-buoy`; на ЮЗ — оранжевый `raft-transport-helicopter`, топливные бочки, ящики и бетонные блоки Джерси. |
| **Восток (`+X`)** | Командно-наблюдательный центр и серверная | `55–115 UU` | Главные многоэкранные `panopticon-control-console`, серверные шкафы `server-rack-cabinet`, кресла `security-operator-chair`, пост дежурного `guard-duty-desk`, бронедверь `armored-blast-door`, стеллажи с аптечкой, громкоговоритель и вращающийся маяк тревоги `rotating-alarm-strobe`. |
| **Юг (`+Y`, ближний)** | **Строго `≤ 25 UU` над `Z = 0`!** Бункерный обрыв в штормовой океан | `0..22 UU` над `Z=0`; вниз `Z = -3 → -240 UU` | Бункерный волнорез `offshore-seawall-bulkhead` (`+21 UU`), низкий решётчатый мостик `steel-grating-catwalk` (`+21.6 UU`), посадочные огни `helipad-perimeter-lights` (`+9.6 UU`), обрывающиеся прямо в бушующий `storm-atlantic-ocean-ring` с белой пеной и брызгами Niagara. |

### 2.3 Выбор режима задника и инварианты `layout_check.py`
- **Рекомендуемый режим**: **`lit3d`** (как Баскервиль-холл и Сарпедон P8): контрастная 3D-геометрия камер за решётками, стеклянно-стальных пультов, вертолёта и бушующего океана вокруг бетонного форта даёт впечатляющий параллакс на зумах K2×1.6/2.5. Профиль отката — `paste`.
- **Инварианты**: 0 pivot пропсов и 0 эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; южный ближний пояс строго `≤ 25 UU`; клиренс `≥ 4 px` от всех 31 клеток и 6 слотов на K1 и всех зумах; проверка теней от западной прожекторной вышки и вертолёта (`[-55,30,0]`).

---

## §3. Поверхности, PBR-палитра материалов и микро-сторителлинг

### 3.1 Художественная планка и повторное использование `material-library`
Стиль — **фотореалистичная ночная штормовая индустриально-морская PBR-диорама** (мокрый пористый бункерный бетон с солевыми потёками, корродированная океаном сталь, матовые решётки мостиков, влажные блестящие базальтовые камни и резкие световые акценты пультовой и камер; строго без стилизации).

- **Повторно используемые CC0-наборы из `docs/art-pipeline/material-library/sources.json` (8)**: `Metal038`, `Metal009`, `Planks023A`, `Fabric030`, `Leather030`, `Rock058`, `Moss002`, `water_ripple`.

### 3.2 Новые проверенные CC0 PBR-текстуры (AmbientCG 2K)
Все 13 ID проверены по живому API AmbientCG 2026-12-04 (0 дубликатов с `sources.json`):
- `Concrete031`, `Concrete044D`, `Concrete034` — бруталистский бункерный бетон, выбитый морской водой волнорез и чистый бетон пультовой/барьеров.
- `MetalPlates013` — тяжёлая клёпаная корабельная бронесталь переборок, бронедверей и юбки корпуса.
- `MetalWalkway010` & `DiamondPlate008C` — просечная стальная сетка северных мостиков и рифлёный серебристый лист южного прохода.
- `PaintedMetal008` — выветренный оранжево-терракотовый металл для вертолёта на площадке «5», красного броневого воротника паноптикума и океанского буя.
- `PaintedMetal014`, `PaintedMetal017`, `PaintedMetal007`, `PaintedMetal009` — казённо-серая краска пультов/шкафов, чёрно-жёлтые полосы шлюзов, синие топливные бочки и жёлтые знаки.
- `Rust004` & `Rust007` — умеренная и тяжёлая солевая морская коррозия на кнехтах, люках, волнорезах и шасси вертолёта.

### 3.3 Микро-сторителлинг и переходы
- **Переходы**: бушующая штормовая вода с пеной → скользкий базальт и полоса тёмных водорослей (`Moss002`) → солевой бункерный бетон с дренажными люками → стальные решётки мостиков → стерильный холодный пол восточной пультовой с ровным мерцанием серверов. На площадке «5» — следы масла у бочек, ремни швартовки и знак `WetFloorSign_01` у мокрого шлюза.

---

## §4. Архитектура освещения и читаемость игрового поля

### 4.1 Базовый риг света (строгий бюджет: 1 Directional + 6 Point Lights, `EV100 = 2.05`)
Все 5 практических источников раскладки строго вне рамки (`|X| > 471.67` или `|Y| > 314.67`), `Jaccard < 0.5`:

| Источник | Тип / Роль | Позиция / Вращение | Интенсивность / Радиус | Цвет | Мерцание / Примечание |
|---|---|---|---|---|---|
| `key` | Directional (тени ВКЛ, CSM `3600 UU`, 2 каскада) | rot `[-55, 30, 0]` | `3.2 lux` | linear `[0.54, 0.68, 0.96]` | Холодный штормовой лунный свет Атлантики, `contactShadowLength: 0.1` |
| `sky` | Movable SkyLight (`TC_S08_AmbientDome`) | — | `2.3` | linear `[0.46, 0.60, 0.88]` | `lowerHemisphereIsBlack: false` |
| `atlantic-storm-fill` | Point #1 (профиль, без теней) | `[0, 0, 740]` | `190 cd` / `r 1250 UU` | linear `[0.68, 0.80, 0.98]` | Общий холодный купол (`surround/map ≈ 0.58`) |
| `sw-helipad-beacon-amber` | Point #2 (раскладка, тёплый) | `[-495, 255, 96]` | `54 cd` / `r 420 UU` | `#FFA042` | Прожектор и посадочные огни ЮЗ площадки «5» на оранжевом вертолёте, `amp 0.14 @ 1.6 Hz` |
| `north-cellblock-cyan` | Point #3 (раскладка, холодный) | `[0, -345, 118]` | `52 cd` / `r 450 UU` | `#86D4EC` | Резкий люминесцентный свет северного блока камер, `amp 0.05 @ 5.1 Hz` |
| `nw-seawall-flood-cool` | Point #4 (раскладка, холодный) | `[-520, -195, 132]` | `46 cd` / `r 440 UU` | `#8EB8E8` | Холодный прожектор СЗ вышки, цепляющий пену волн и ступени, `amp 0.04 @ 2.3 Hz` |
| `east-console-emerald` | Point #5 (раскладка, акцентный) | `[520, -15, 108]` | `48 cd` / `r 430 UU` | `#64D4A0` | Тактическое зелёно-бирюзовое свечение мониторов и серверов восточного крыла, `amp 0.06 @ 3.7 Hz` |
| `se-alarm-strobe-amber` | Point #6 (раскладка, тёплый) | `[465, 335, 104]` | `46 cd` / `r 400 UU` | `#FF943C` | Вращающийся оранжевый маяк тюремной тревоги за ЮВ кромкой, `amp 0.22 @ 1.37 Hz` |

*(Примечание: `se-alarm-strobe-amber` расположен на `Y = +335 UU > 314.67 UU`, строго вне рамки!)*

### 4.2 Подсветка миниатюр (`heroLight`, Channel 1 only, `litPedestal: false`)
- **H-key**: `23.5 lux`, `#FFF0E0`, `azimuthDeg: 60`, `elevationDeg: 42`, `aimHeight: 0.55`, конусы `22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.26`, `contactShadowLength: 0.1` — держит читаемость белого плаща Moon Knight (без выбивания `D3 ≤ 0.5%`), тёмной куртки/огня Ghost Rider и жёлто-тёмного силуэта Luke Cage.
- **H-rim**: `11.5 lux`, `#A4CCFF`, `azimuthDeg: 165`, `elevationDeg: 22`, конусы `16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.52`.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`.

### 4.3 `mapGrade`, `ExponentialHeightFog` и точный CIELAB-аудит `ΔE76 ≥ 23.2` (8 зон!)
- **`mapGrade`**: `nightEV: -0.24`, `nightSaturation: 0.85`, `lift: 1.60`, `nightTintLinear: [0.98, 1.0, 1.04]`, `maskSaturation: 1.38`, `liftSaturation: 1.24`, `maskInverseTintLinear: [1.03, 1.0, 0.94]`.
- **`ExponentialHeightFog`**: `colorLinear: [0.10, 0.16, 0.28]`, `density: 0.28`, `heightFalloff: 0.20`, `heightZ: -250`, `startDistanceUU: 2860`, `endDistanceUU: 6000`, `maxOpacity: 0.75`, volumetric OFF.
- **Точные значения CIELAB `ΔE76` (8 зон — критический аудит холодных оттенков!)**:
  1. **Выявленный риск на сыром эскизе**: `blue-dark (#144C6D)` ↔ `blue (#59738A)` = **`18.93 < 23.2`** (напрямую смежны на западном переходе к паноптикуму!). *Калибровка `T_TheRaft_Map_BC_4K` + `zoneIconSrgb`*: углубляем океанскую пристань `blue-dark` в `#0E4263`, приподнимаем стальное кольцо `blue` до `#617C94`, а южную сталь `gray` — до `#AAB7BD` и северную сетку `blue-light` — до `#4BB4CA`!
  2. **Результат после калибровки (все 28 пар 8 зон `≥ 25.54`!)**:
     - `blue (#617C94)` ↔ `gray (#AAB7BD)` = **`25.54`**
     - `blue-dark (#0E4263)` ↔ `blue (#617C94)` = **`25.66`** *(поднято с `18.93`!)*
     - `blue-light (#4BB4CA)` ↔ `gray (#AAB7BD)` = **`26.00`**
     - `blue-light (#4BB4CA)` ↔ `blue (#617C94)` = **`26.80`**
     - `brown (#A1563C)` ↔ `yellow (#C6863C)` = **`27.63`**
     - `blue (#617C94)` ↔ `violet (#6D5FA6)` = **`33.60`**
     - `yellow (#C6863C)` ↔ золотое кольцо `#FFC857` = **`28.02`** (чисто + `strokeUU: 1.5` `#14110C`).

---

## §5. Живое движение, внешние VFX и Ambient SFX

### 5.1 VFX и анимации (строго вне маркеров, `reducedMotion: "off"|"freeze"`)
- **Шейдер `AnimMask` RGBA (`T_TheRaft_ConceptAnim`, при откате на `paste`)**:
  - **R** — пульсация оранжевого маяка тревоги (`1.37 Hz`), лёгкий гул люминесцентных ламп камер (`5.1 Hz`) и мерцание индикаторов серверных стоек (`6–20%`).
  - **G** — колыхание причальных канатов и антенн под штормовым ветром (`ampPx 0.35`, `0.32 Hz`).
  - **B** — штормовая океаническая мгла над южным и западным волнорезами (`opacity 0.26`, `panPxPerS [9.0, 2.5]`, `colorSrgb #1A2D42`, `ΔL* 3–7`).
  - **A** — штормовая пена и накат волн вокруг стен Рафта (`flow.regions`, `ampPx 1.8`).
- **Внешние CPU Niagara-эмиттеры (`warmupS: 4.0`, заморожены в `-Bench`, строго вне `|X| ≤ 471.67, |Y| ≤ 314.67`)**:
  1. `NS_Env_RaftOceanSpray` (×2, на СЗ и южном волнорезах `X < -495 UU` и `Y > 335 UU`) — солёные штормовые брызги, взлетающие от ударов волн о бетон (`≤ 26` частиц).
  2. `NS_Env_RaftStormRain` (×2, строго по внешним флангам за рамкой, редкие косые струи штормового дождя в лучах прожекторов `≤ 28` частиц, не мешают обзору поля!).
- **Анимации акторов (`anims`)**: вращение луча `rotating-alarm-strobe` (`1.37 Hz`), медленное вращение радара `offshore-radar-comms-tower` (`0.14 Hz`), поворот `cctv-panopticon-camera` (`±18° @ 0.09 Hz`), штормовое покачивание буя `offshore-warning-buoy` (`3.2° @ 0.34 Hz`).

### 5.2 Ambient SFX (`02-audio-design.md` §4.8, `Ambience` bus)
- **Музыкальная совместимость**: тоника **A** (A Phrygian / A Minor, 84–96 BPM); расчистка `150–650 Hz` для тяжёлого прибоя Атлантики и `> 6 kHz` для шипения солёного ветра.
- **Stereo bed** (90 с луп, `-38 LUFS`): тяжёлый мерный гул океанского прибоя о бетонный бункер + приглушённый индустриальный гул вентиляции, серверов и люминесцентных ламп внутри Рафта.
- **Точечные one-shots** (макс. **3**, `-30 ± 3 LUFS`, без резких сирен и звуков ударов):
  1. `sfx_raft_wave_breaker_surge` (интервал 16–36 с, pan `-0.65`, Запад) — тяжёлый глухой накат штормовой волны на западный волнорез.
  2. `sfx_raft_cell_relay_hum` (интервал 26–60 с, pan `+0.45`, Восток) — приглушённый электромагнитный щелчок реле шлюза и короткий пинг монитора охраны.
  3. `sfx_raft_buoy_foghorn_distant` (интервал 50–120 с, pan `-0.5`, СЗ) — далёкий низкий морской гудок/колокол буя в штормовом тумане (строго в тонике **A**).

---

## §6. Полный каталог пропсов (38 уникальных позиций)

100% соответствие ключей, приоритетов, размеров, лимитов треугольников и маршрутов с [props.json](props.json) и [sourcing.json](sourcing.json):

| # | Key | Название RU / EN | Приор. | Роль | `sizeM` (м) → `H` (UU) | Размещение | Tris cap | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---|---|---|
| 1 | `raft-transport-helicopter` | Оранжевый вертолёт Рафта / Offshore prison rescue-orange transport helicopter | P0 | hero | `4.2×7.4×2.55` → `76.5` | `perimeter_west` | 14000 | `free_kitbash` |
| 2 | `reinforced-cellblock-tier` | Бункерный ярус камер / Brutalist concrete supermax cellblock tier | P0 | backdrop | `13.5×3.6×5.4` → `162` | `perimeter_north` | 20000 | `blender_procedural` |
| 3 | `barred-containment-cell-door` | Решётчатая дверь камеры / Heavy steel barred prison cell and hallway door | P0 | hero | `1.4×0.35×2.35` → `70.5` | `perimeter_north` | 3500 | `free_direct` |
| 4 | `armored-blast-door` | Гидравлическая бронедверь / Heavy hydraulic steel containment blast door | P0 | hero | `2.6×0.55×2.8` → `84` | `perimeter_east` | 4500 | `free_kitbash` |
| 5 | `panopticon-control-console` | Пульты восточной пультовой / Multi-monitor security panopticon control consoles | P0 | animated | `2.6×1.05×1.65` → `49.5` | `perimeter_east` | 7500 | `free_kitbash` |
| 6 | `steel-grating-catwalk` | Стальной мостик-переход / Expanded-metal steel security catwalk grating | P0 | backdrop | `4.0×1.5×0.72` → `21.6` | `perimeter_south` | 5000 | `free_direct` |
| 7 | `watchtower-floodlight-mast` | Прожекторная вышка охраны / Offshore security watchtower floodlight mast | P0 | animated | `1.1×1.1×4.6` → `138` | `perimeter_west` | 4000 | `free_direct` |
| 8 | `rotating-alarm-strobe` | Маяк тревоги блокировки / Caged amber prison lockdown alarm strobe beacon | P0 | animated | `0.35×0.35×0.45` → `13.5` | `perimeter_east` | 1500 | `blender_procedural` |
| 9 | `offshore-seawall-bulkhead` | Бункерный волнорез / Brutalist offshore prison seawall and hull drop | P0 | backdrop | `12.0×2.8×0.7` → `21` | `perimeter_south` | 14000 | `blender_procedural` |
| 10 | `prison-cell-interior-unit` | Оборудование камеры / Supermax detention cell steel bunk and fixture | P0 | dressing | `2.1×1.35×1.25` → `37.5` | `perimeter_north` | 5500 | `free_kitbash` |
| 11 | `server-rack-cabinet` | Серверная стойка охраны / Ventilated security mainframe server rack cabinet | P0 | animated | `0.9×1.0×2.2` → `66` | `perimeter_east` | 5000 | `free_direct` |
| 12 | `cctv-panopticon-camera` | Камера паноптикума / Armored prison panopticon CCTV surveillance camera | P0 | animated | `0.35×0.55×0.35` → `10.5` | `perimeter_all` | 2200 | `free_direct` |
| 13 | `storm-atlantic-ocean-ring` | Штормовая Атлантика / Churning stormy nocturnal Atlantic ocean water | P0 | animated | `38.0×24.0×0.3` → `9` | `perimeter_south` | 1600 | `reuse_existing` |
| 14 | `tactical-item-slots-plate` | 6 слотов жетонов предметов / Marvel Battlefield Item token slot markers (6) | P0 | dressing | `0.85×0.85×0.02` → `0.6` | `plate_baked` | 120 | `blender_procedural` |
| 15 | `fluorescent-cellblock-lightbar` | Люминесцентная лампа камер / Mounted industrial fluorescent cellblock strip light | P1 | animated | `1.6×0.25×0.22` → `6.6` | `perimeter_north` | 1800 | `free_direct` |
| 16 | `caged-industrial-pendant` | Решётчатый фонарь / Caged industrial prison pendant and wall sconce | P1 | animated | `0.42×0.42×0.68` → `20.4` | `perimeter_all` | 2200 | `free_direct` |
| 17 | `security-operator-chair` | Кресло оператора охраны / Industrial security control operator stool and chair | P1 | dressing | `0.52×0.52×0.92` → `27.6` | `perimeter_east` | 2500 | `free_direct` |
| 18 | `guard-duty-desk` | Пост дежурного офицера / Steel prison guard duty desk with CRT monitor | P1 | dressing | `1.55×0.8×1.25` → `37.5` | `perimeter_east` | 4200 | `free_direct` |
| 19 | `helipad-perimeter-lights` | Огни вертолётной площадки «5» / Flush helipad 5 landing edge beacons | P1 | animated | `0.32×0.32×0.32` → `9.6` | `perimeter_south` | 1200 | `blender_procedural` |
| 20 | `chainlink-detention-cage` | Ограждение сеткой-рабицей / Galvanized security chainlink detention fence | P1 | backdrop | `3.0×0.25×2.45` → `73.5` | `perimeter_west` | 2800 | `free_direct` |
| 21 | `concrete-security-barriers` | Бетонные блоки Джерси / Weathered concrete prison security Jersey barriers | P1 | dressing | `2.2×0.65×0.85` → `25.5` | `perimeter_west` | 2400 | `free_direct` |
| 22 | `industrial-ventilation-ducts` | Вентиляционные короба / Prison life-support HVAC ducts and flanged pipes | P1 | dressing | `3.4×0.85×1.75` → `52.5` | `perimeter_north` | 3800 | `free_direct` |
| 23 | `high-voltage-cable-trays` | Высоковольтные кабели / Armored high-voltage prison containment cables | P1 | dressing | `2.8×1.2×0.16` → `4.8` | `perimeter_east` | 2000 | `free_direct` |
| 24 | `bulkhead-power-panels` | Силовые щиты блокировки / Bolted steel cellblock circuit-breaker cabinets | P1 | dressing | `0.78×0.35×1.15` → `34.5` | `perimeter_north` | 2000 | `free_direct` |
| 25 | `offshore-radar-comms-tower` | Радарная вышка контроля / Offshore maritime radar and air-control dish | P1 | animated | `2.4×2.4×3.6` → `108` | `perimeter_north` | 6500 | `free_direct` |
| 26 | `prison-emergency-fire-post` | Пост пожарной тревоги / Institutional fire alarm, extinguisher and caution sign | P1 | dressing | `0.85×0.55×1.1` → `33` | `perimeter_east` | 2600 | `free_kitbash` |
| 27 | `coastal-wave-breaker-rocks` | Камни волнореза / Wet dark basalt coastal wave-breaker rocks | P1 | backdrop | `3.2×2.4×1.4` → `42` | `perimeter_west` | 5000 | `reuse_existing` |
| 28 | `dockside-lifebuoy-station` | Кнехт и спасательный круг / Sea-dock cast-iron bollard and rescue lifebuoy | P1 | dressing | `0.85×0.65×0.72` → `21.6` | `perimeter_west` | 3500 | `free_direct` |
| 29 | `helipad-fuel-drums` | Топливные бочки площадки / Helipad aviation fuel steel drums and jerrycans | P2 | dressing | `1.3×0.85×0.92` → `27.6` | `perimeter_west` | 2800 | `free_direct` |
| 30 | `backup-diesel-generator` | Аварийный дизель-генератор / Offshore standby emergency diesel generator | P2 | animated | `1.35×0.85×0.95` → `28.5` | `perimeter_west` | 3800 | `free_direct` |
| 31 | `industrial-parts-shelving` | Стеллаж экипировки охраны / Steel security armory rack with bins and medkit | P2 | dressing | `1.45×0.65×1.95` → `58.5` | `perimeter_east` | 3800 | `free_direct` |
| 32 | `prison-pa-megaphone-wall` | Громкоговоритель и часы / Prison PA loudspeaker horn and analog wall clock | P2 | dressing | `0.55×0.45×0.55` → `16.5` | `perimeter_east` | 2200 | `free_direct` |
| 33 | `tactical-comms-transceiver` | Радиостанция и телеметрия / Rugged prison radio transceiver and telemetry dials | P2 | dressing | `0.65×0.45×0.42` → `12.6` | `perimeter_east` | 2800 | `free_direct` |
| 34 | `detention-rolling-cart` | Хозяйственная тележка / Weathered steel prison utility cart and hand truck | P2 | dressing | `1.15×0.65×1.15` → `34.5` | `perimeter_north` | 3200 | `free_direct` |
| 35 | `dock-storm-drain-grate` | Штормовой дренажный люк / Oxidized cast-iron dock and helipad drain cover | P2 | dressing | `0.78×0.78×0.05` → `1.5` | `perimeter_west` | 1000 | `free_direct` |
| 36 | `helipad-supply-crates` | Контейнеры снабжения / Offshore transport supply crates and gear lockers | P2 | dressing | `1.25×0.85×0.75` → `22.5` | `perimeter_west` | 2600 | `free_direct` |
| 37 | `offshore-warning-buoy` | Океанский буй запретной зоны / Bobbing Atlantic exclusion-zone warning buoy | P2 | animated | `1.4×1.4×2.3` → `69` | `perimeter_west` | 3500 | `free_direct` |
| 38 | `maintenance-steel-ladder` | Стальной наружный трап / External steel dock stair and vertical access ladder | P2 | dressing | `1.6×2.2×3.2` → `96` | `perimeter_west` | 4500 | `free_direct` |

**Сводка маршрутов**: `free_direct` — **26**, `free_kitbash` — **5**, `blender_procedural` — **5**, `reuse_existing` — **2**, `custom_tripo` — **0**.

---

## §7. Реестр проверенных бесплатных 3D-ассетов (CC0 / NASA Public Domain / CC BY 4.0)

> **Контроль NoAI и гейт Sketchfab**: 26 групп моделей Poly Haven проверены по живому API `api.polyhaven.com/assets?t=models` (CC0-1.0); 2 модели NASA проверены в `nasa/NASA-3D-Resources` (Public Domain); 10 моделей Sketchfab проверены 2026-12-04 по `api.sketchfab.com/v3/search` (`isDownloadable=true`, CC BY 4.0, 0 тегов `noai`/`createdwithai`/`stylized`/`cartoon`/`toy`/`lowpoly`). Перед скачиванием бинарников Sketchfab обязательно повторно проверить `tags` на `/v3/models/<uid>`.

| Ключ в `sourcing.json` | Источник | Лицензия | NoAI | Целевые пропсы | Ссылка и заметки |
|---|---|---|---|---|---|
| `ext-sf-ec135-helicopter` | Sketchfab (GRIP420) | CC BY 4.0 | ОК | `raft-transport-helicopter` | `ec30f802c6ac43a8843948fbadb674d2` — децимация `≤14k`, перекраска в оранжево-графитовую ливрею площадки «5» |
| `ext-sf-prison-cell-door`, `ext-sf-prison-hallway-door`, `ext-sf-prison-cell-unit` | Sketchfab (Rivaldragon, Mark Peters, TK Officials) | CC BY 4.0 | ОК | `barred-containment-cell-door`, `prison-cell-interior-unit` | `f8148fab4dc44903b9644170edf0e58c`, `3d935e066f374738a224106bfb3ade8e`, `6fe3431df8cf473e89eeb70658a08b2c` |
| `ext-sf-blast-door`, `ext-sf-grating-walkway` | Sketchfab (Terran Orion, anandaruliff) | CC BY 4.0 | ОК | `armored-blast-door`, `steel-grating-catwalk` | `961c1907a5c84ff9a5e17ffa5e5a0de4`, `85eac7fdaa2c4932905a2c1ce7b5432a` |
| `ext-sf-weathered-workstation`, `ext-sf-server-rack-cabinet`, `ext-sf-surveillance-cam`, `ext-sf-mooring-bollard` | Sketchfab (Lee Johansson, OPENETICS, Marcel Schanz, ldwo) | CC BY 4.0 | ОК | `panopticon-control-console`, `server-rack-cabinet`, `cctv-panopticon-camera`, `dockside-lifebuoy-station` | `dc877404be0445f0a855e37f2747794a`, `8b1784bbb0424c5faf48fc3c9c7fc5db`, `3d7f98993ee340179af212e465dd8b4e`, `1571bbf7938a45199d7e44fb2e9de885` |
| `ext-nasa-jsc-mission-control`, `ext-nasa-tall-dish` | NASA 3D Resources | Public Domain | ОК | `panopticon-control-console`, `offshore-radar-comms-tower` | `JSC Mission Control Room.glb`, `Tall Dish` |
| `ext-ph-*` (26 групп Poly Haven CC0) | Poly Haven | CC0-1.0 | ОК | 25 целевых индустриальных, охранных и морских пропсов | Полный реестр URL и доработок в `sourcing.json` |
| `reuse-ph-rock-face-02`, `reuse-fab-ai-allowed-packs` | Проект / Fab | CC0 / CC BY 4.0 | ОК | `coastal-wave-breaker-rocks`, `storm-atlantic-ocean-ring` | Уже в проекте без дозагрузки |

- **EN-поисковые запросы для добора**: `"maximum security prison cellblock PBR"`, `"offshore rescue helicopter realistic 3d model"`, `"industrial security control room console CC0"`, `"steel grating catwalk walkway PBR"`.

---

## §8. Черновик профиля `S08ArtBoardProfiles.json` и QA-чеклист

### 8.1 Черновик светового профиля (`raft-storm`) и записи доски (`raft-original`)
```json
{
  "lightProfile": {
    "id": "raft-storm",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": {
      "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
      "intensity": 3.2, "colorLinear": [0.54, 0.68, 0.96], "castShadows": true,
      "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
    },
    "sky": {
      "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
      "lowerHemisphereIsBlack": false, "intensity": 2.3, "colorLinear": [0.46, 0.60, 0.88]
    },
    "fog": {
      "colorLinear": [0.10, 0.16, 0.28], "density": 0.28, "heightFalloff": 0.20,
      "heightZ": -250, "startDistanceUU": 2860, "endDistanceUU": 6000, "maxOpacity": 0.75
    },
    "mapGrade": {
      "nightEV": -0.24, "nightSaturation": 0.85, "lift": 1.60,
      "nightTintLinear": [0.98, 1.0, 1.04], "maskSaturation": 1.38,
      "liftSaturation": 1.24, "maskInverseTintLinear": [1.03, 1.0, 0.94]
    },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": {
      "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
      "key": { "lux": 23.5, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.26, "contactShadowLength": 0.1 },
      "rim": { "lux": 11.5, "colorSrgb": "#A4CCFF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.52 },
      "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
    },
    "points": [
      { "name": "atlantic-storm-fill", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 190, "radiusUU": 1250, "colorLinear": [0.68, 0.80, 0.98] }
    ]
  },
  "boardDraft": {
    "id": "raft-original",
    "surface": "map-image",
    "srcSize": [1337, 866],
    "uuPerPx": 0.666667,
    "k1DistanceMul": 1.25,
    "mapFrame": { "kit": "frame-002" },
    "conceptPaste": { "default": "on", "mode": "lit3d" },
    "expect": { "spaces": 31, "zones": 8, "itemSlots": { "scheme": 3, "combatVersatile": 3 } },
    "zoneIconSrgb": {
      "blue-dark": "#0E4263", "brown": "#A1563C", "blue-light": "#4BB4CA", "yellow": "#C6863C",
      "blue": "#617C94", "gray": "#AAB7BD", "green": "#3B8F56", "violet": "#6D5FA6"
    }
  }
}
```

### 8.2 Чеклист QA при сборке и приёмке
- [ ] **Logo Paint-Out**: `UNMATCHED | THE RAFT` (ЮЗ) и `MARVEL` (ЮВ) полностью удалены на `T_TheRaft_Map_BC_4K`.
- [ ] **`layout_check.py`**: 0 пропсов/эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; южный ближний пояс (`offshore-seawall-bulkhead`, `steel-grating-catwalk`, `helipad-perimeter-lights`) строго `≤ 25 UU`; все 5 практических Point Lights вне рамки (`se-alarm-strobe-amber` на `Y = +335 UU`); клиренс `≥ 4 px` от всех 31 клеток и 6 слотов.
- [ ] **Свет и читаемость (`T1/T2/T3/D3/G5`)**: `1` Directional `[-55,30,0]` + `6` Point Lights (`EV100=2.05`, `litPedestal=false`); калибровка 8 зон держит `min ΔE76 = 25.54 ≥ 23.2` (`blue-dark ↔ blue` поднято с `18.93` до `25.66`); `D3` highlight clip `≤ 0.5%` (особый контроль белого плаща Moon Knight).
- [ ] **Производительность (`EN-15/G8`)**: K1 GPU `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарно `≤ 450k` трис, 60 FPS.
- [ ] **Атрибуция и NoAI**: 0 ассетов NoAI; 10 CC BY 4.0 моделей Sketchfab и `WaterMaterials` занесены в `CREDITS` после повторного гейта `tags`.
