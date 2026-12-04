# Аудит и производственный чертёж карты: Navy Pier (Военно-морской пирс)

- **Статус**: Визуальный аудит эскиза, каталог пропсов (36) и манифест реальных бесплатных 3D/PBR ассетов (Batch D)
- **Дата аудита**: 2026-12-04
- **Визуальный эталон**: Marmoreal (`docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K1-1920x1080.jpg`) + Soho Review-28 + правила `ENV-MAPS-PLAN.md` / `ENV-BACKDROP-RULES.md` / `ENV-HERO-LIGHT.md`
- **Связанные файлы**: [map.json](map.json) (`unmatched.map-kit/1`), [props.json](props.json) (`unmatched.map-kit.props/1`), [sourcing.json](sourcing.json) (`unmatched.map-kit.sourcing/1`)

---

## §1. Изучение локации и визуальный аудит эскиза

### 1.1 Идентификация карты и статус в репозитории
- **Ключ / Slug**: `navy-pier`
- **Название EN / RU**: Navy Pier / Военно-морской пирс
- **Набор Unmatched**: *Unmatched: Teen Spirit* (Marvel)
- **Герои набора**: Cloak & Dagger (`Cloak Dagger` в каталоге), Ms. Marvel (Мисс Марвел), Squirrel Girl (Девушка-Белка)
- **Ссылочный эскиз каталога**: `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/ztVO81E93axYHrNsmlAWX.webp` (`1337×866 px`, формат 2–4 игроков, `420×275 мм`, `scrapedId: 19`; в git не коммитится по ENV-U3).
- **Официальная топология**: **30 игровых клеток**, **6 зон**, **4 стартовые позиции (`1`–`4`)**, **6 слотов жетонов предметов Marvel**. В `backend/prisma/fixtures/boards/`, `S08ArtBoardProfiles.json` и `EnvLayouts/` карта ещё не заведена.
- **Логотипы для обязательного logo paint-out**: нижний левый угол — `UNMATCHED | NAVY PIER`; нижний правый угол — `MARVEL` (`© MARVEL`). При запекании `T_NavyPier_Map_BC_4K` закрашиваются газоном/листвой парка (ЮЗ) и плиткой аркадной террасы (ЮВ).

### 1.2 Полный визуальный разбор 6 зон (30 клеток) по эскизу `navy-pier.webp`
Каждая зона обладает собственным тактильным рисунком внутри кругов:

| # | Ключ зоны | Опорный HEX | Паттерн внутри кругов | Клеток (вкл. мультизоны) | Локация на пирсе |
|---|---|---|---|---|---|
| 1 | `green` | `#1F7663` | Густая закрученная изумрудная листва | 6 (3 чистые + 3 дуальные, Старт `1` на СЗ) | Северо-западный и западный парк Полк-Брос |
| 2 | `yellow` | `#E2AF42` | Золотой точечный свет + белые лучи гирлянд | 6 (2 чистые + 4 дуальные, Старт `4` в СВ углу) | Северный праздничный променад с киосками и гирляндами |
| 3 | `orange` | `#CE642C` | Тёплая терракотовая волнистая фактура | 9 (2 чистые + 7 мультизон) | Центральная площадь карусели и колеса обозрения |
| 4 | `green-light` | `#A1AA4B` | Оливково-лаймовый травяной узор | 7 (3 чистые + 4 мульти, Старт `3` на ЮЗ) | Южная приозёрная аллея с деревьями и скамьями |
| 5 | `blue` | `#6CA6C0` | Вертикальные рёбра остекления кровли | 6 (3 чистые + 3 дуальные) | Восточная крыша павильона Crystal Gardens / Festival Hall |
| 6 | `purple` | `#8C75B0` | Сиренево-лавандовый паттерн в крупный горох | 5 (3 чистые + 2 дуальные, Старт `2` на ЮВ) | Юго-восточная терраса аркад и летних кафе |

### 1.3 Ключевые ориентиры (Landmarks) и 6 слотов жетонов предметов
1. **Северный променад с гирляндами (North Promenade)**: непрерывный ряд ярмарочных и закусочных киосков с **бирюзово-кремовыми полосатыми навесами**, над которыми крест-накрест натянуты светящиеся золотые **гирлянды огней**, освещающие кафе со столиками в СВ углу (Старт `4`).
2. **Центральная красно-золотая карусель (Center-West Carousel)**: круглый шатёр классической карусели с красно-золотыми клиньями, обведённый квадратной подсвеченной площадкой с четырьмя угловыми растяжками.
3. **Колесо обозрения Centennial Wheel (Center-East, ось С–Ю)**: драматичный вид сверху на гигантский стальной обод колеса с рядами светящихся жёлто-голубых кабинок, расходящихся А-образных опор и зелёных газонных островков у подножия.
4. **Восточный павильон Crystal Gardens и ЮВ терраса (East / SE Wing)**: ребристая стеклянно-бирюзовая крыша выставочного комплекса с тёплым боковым остеклением к колесу обозрения, переходящая на юге в террасу с терракотово-бурыми гофрированными козырьками и столиками (Старт `2`).
5. **Западный парк Полк-Брос и Южная набережная (West & South Park)**: ступенчатые лестницы спуска к западной площади, изогнутые зелёные клумбы, деревянные скамьи вдоль аллей и густые кроны деревьев, обрамляющие спуск к сумеречной воде озера Мичиган.
6. **Особая игровая механика — 6 слотов жетонов предметов Marvel** *(3 Scheme с золотой молнией + 3 Combat/Versatile с фиолетовым щитом-вспышкой; случайная раскладка в начале матча по официальным правилам Restoration Games)*:
   - **3 золотых слота Scheme (молния)**: (1) крайний СЗ угол парка; (2) западно-центральная площадь над каруселью; (3) ЮВ терраса между стеклянной стеной павильона и сиреневыми клетками.
   - **3 фиолетовых слота Combat/Versatile (щит-вспышка)**: (1) север-центр под променадом у северного края колеса обозрения; (2) центр-восток строго между каруселью и осью колеса обозрения; (3) крайний ЮЗ угол парка.

---

## §2. Пространственная и диорамная анатомия

### 2.1 Игровая плита, рамка и поднос
- **Игровая плита (`map-image`)**: `1337×866 px` при **`2/3 UU/px` = `891.333 × 577.333 UU`** на `Z = -0.5 UU`. Вся графика 30 клеток, 6 слотов предметов, диагональных лучей гирлянд, проекции карусели и колеса обозрения внутри доски запекается в `T_NavyPier_Map_BC_4K` + `GameMask_4K` + `GameSDF_4K` + `SpaceID_4K`.
- **Рамка диорамы (`ASSET-MAP-FRAME-002`)**: `frameUU = 24 UU` (`|X| ≤ 469.667`, `|Y| ≤ 312.667`). Дерево `M_MapFrameWood` тонируется под тёмную пропитанную доску чикагского пирса (`valueScaleSrgb 0.68`, `saturation 0.65`), скобы `MI_MapFrame002_Iron` — тёмный морской чугун (`ΔL* ≥ 19`).
- **Поднос диорамы (`T2`)**: `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU`, `top Z = -3 UU`. Южный ближний пояс (`Y > 312.67`) строго ограничен **`≤ 25 UU` над `Z = 0`**.

### 2.2 Композиция периметра (N / S / E / W)
| Фартук | Композиционная роль | Высоты пропсов (игровые UU, `×0.3`) | Ключевые пропсы |
|---|---|---|---|
| **Север (`-Y`)** | Ярмарочный променад и верхний силуэт аттракционов | `95–246 UU` (3–4.4× фигурки `55 UU`) | Верхний обод `centennial-ferris-wheel` (строго вне проекции клеток!), шатёр `boardwalk-carousel-pavilion`, ряд киосков `carnival-food-booth-row` с бирюзовыми навесами, опоры гирлянд `festoon-string-light-poles`, тележка сладкой ваты `candy-floss-concession-cart`, столики `boardwalk-cafe-table-set`, кирпичный корпус `pavilion-brick-service-wing` и далекие огни `chicago-skyline-water-reflection`. |
| **Запад (`-X`)** | Сумеречный парк Полк-Брос | `30–162 UU` (снижается к югу) | Взрослые деревья `polk-park-deciduous-tree`, чикагские чугунные фонари `chicago-lakefront-lamp-post`, клумбы `park-shrub-planter-bed`, скамьи `waterfront-park-bench`, бумбокс `teen-boombox-prop`, гидрант и ливневые люки. |
| **Восток (`+X`)** | Павильон Crystal Gardens и ЮВ терраса аркад | `55–174 UU` | Стеклянный фасад `crystal-gardens-pavilion` с кровельными `pavilion-rooftop-hvac`, терракотовый навес `se-terrace-awning-pergola`, светящиеся `arcade-cabinet-cluster` и `fortune-teller-booth`, кофейный киоск `boardwalk-coffee-cart`, вазоны цветов и уличный таксофон. |
| **Юг (`+Y`, ближний)** | **Строго `≤ 25 UU` над `Z = 0`!** Обрыв в озеро Мичиган | `0..23 UU` над `Z=0`; вниз `Z = -3 → -220 UU` | Свайный край пирса `lakeside-pier-decking` (`+19.5 UU`), тросовые перила `lakeside-safety-railing` (`+22.8 UU`), чугунные кнехты `cast-iron-mooring-bollard` (`+15.6 UU`), спасательный круг `lakeside-lifebuoy-ring` (`+20.4 UU`), а ниже `Z = -26 UU` — живая гладь `lake-michigan-water-plane` с покачивающимся буем `lake-michigan-navigation-buoy`. |

### 2.3 Выбор режима задника и инварианты `layout_check.py`
- **Рекомендуемый режим**: **`paste`** (Marmoreal ENV-U16 + Soho Review-28): запечённый панорамный вечерний залив озера Мичиган и горизонт Чикаго (`8064×4536` + `AnimMask`) + 36 внешних 3D PBR-пропсов.
- **Откат на `lit3d`**: только при превышении параллакса `T5 > 6 px` на восточном стеклянном павильоне или северном ободе колеса обозрения.
- **Инварианты**: 0 пропсов/эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; клиренс `≥ 4 px` от всех 30 клеток и 6 слотов на K1 и зумах `300..2880.2 UU`; тени от западных деревьев (`[-55,30,0]`) проверяются на непопадание на клетки (при необходимости `CastShadow=false` у ближних крон).

---

## §3. Поверхности, PBR-палитра материалов и микро-сторителлинг

### 3.1 Художественная планка и повторное использование `material-library`
Стиль — **фотореалистичная сумеречная PBR-диорама чикагского пирса** (солево-выветренные доски набережной, рельефные бетонные плиты, плотная парусина навесов, влажный тёмный чугун и стеклянный атриум с отражением огней; строго без игрушечного/мультяшного пластика).

- **Повторно используемые CC0-наборы из `docs/art-pipeline/material-library/sources.json` (13)**: `Planks023A`, `Wood051`, `Wood066`, `Metal038`, `Metal009`, `Metal042A`, `Metal048A`, `Bark012`, `LeafSet024`, `Grass005`, `Ground076`, `Moss002`, `water_ripple`.

### 3.2 Новые проверенные CC0 PBR-текстуры (AmbientCG 2K)
Все 13 ID проверены по живому API AmbientCG 2026-12-04 (0 дубликатов с `sources.json`):
- `Planks019` & `Planks031A` — выветренные доски пирса с гвоздями и чистая обшивка киосков/кадок.
- `PavingStones081` — фигурная бетонная плитка северного променада и дорожек парка.
- `Concrete042A` — гладкий архитектурный бетон причальной стенки и цоколя павильона.
- `Facade006` & `Facade015` — отражающий стеклянный фасад Crystal Gardens и ночные небоскрёбы Чикаго.
- `CorrugatedSteel007A` & `CorrugatedSteel005` — бирюзово-голубой гофролист павильона/рольставней и терракотовые навесы ЮВ террасы.
- `Bricks059` — исторический чикагский красный кирпич корпуса пирса.
- `Fabric036` — плотная тканая парусина для бирюзовых навесов и красно-золотого шатра карусели.
- `PaintedMetal014`, `PaintedMetal008`, `Rust004` — крашеная сталь колеса обозрения, буи/спасательные круги и лёгкая коррозия у воды.

### 3.3 Микро-сторителлинг и переходы
- **Переходы**: влажный газон парка Полк-Брос → бетонный бордюр клумб → плитка променада → выветренные доски пирса → тёмная бетонная стенка с полосой водорослей (`Moss002`) → рябь озера Мичиган; на северной аллее — брызги тёплого света гирлянд, штендеры с меню, раскладные столики и ретро-бумбокс на скамье парка.

---

## §4. Архитектура освещения и читаемость игрового поля

### 4.1 Базовый риг света (строгий бюджет: 1 Directional + 6 Point Lights, `EV100 = 2.05`)
Все 5 практических источников раскладки строго вне рамки (`|X| > 471.67` или `|Y| > 314.67`), `Jaccard < 0.5`:

| Источник | Тип / Роль | Позиция / Вращение | Интенсивность / Радиус | Цвет | Мерцание / Примечание |
|---|---|---|---|---|---|
| `key` | Directional (тени ВКЛ, CSM `3600 UU`, 2 каскада) | rot `[-55, 30, 0]` | `3.4 lux` | linear `[0.60, 0.72, 0.96]` | Холодный чикагский сумеречный свет с озера Мичиган, `contactShadowLength: 0.1` |
| `sky` | Movable SkyLight (`TC_S08_AmbientDome`) | — | `2.6` | linear `[0.54, 0.68, 0.94]` | `lowerHemisphereIsBlack: false` |
| `lakemichigan-twilight-fill` | Point #1 (профиль, без теней) | `[0, 0, 740]` | `205 cd` / `r 1250 UU` | linear `[0.76, 0.84, 0.98]` | Ровный сумеречный купол (`surround/map ≈ 0.65`) |
| `north-festoon-warm-w` | Point #2 (раскладка, тёплый) | `[-230, -345, 108]` | `58 cd` / `r 440 UU` | `#FFB248` | Золотые гирлянды левой части северного променада, `amp 0.06 @ 4.3 Hz` |
| `north-festoon-warm-e` | Point #3 (раскладка, тёплый) | `[245, -345, 112]` | `56 cd` / `r 440 UU` | `#FFB854` | Гирлянды СВ кафе и киосков, `amp 0.06 @ 3.7 Hz` |
| `ferris-north-glow-amber` | Point #4 (раскладка, тёплый) | `[60, -360, 145]` | `52 cd` / `r 460 UU` | `#FFA644` | Светодиодная подсветка колеса обозрения, `amp 0.09 @ 1.8 Hz` |
| `west-park-lamp-warm` | Point #5 (раскладка, тёплый) | `[-530, 85, 102]` | `44 cd` / `r 410 UU` | `#FFA856` | Чугунный парковый фонарь у скамей и деревьев, `amp 0.08 @ 4.9 Hz` |
| `pavilion-east-cool` | Point #6 (раскладка, холодный) | `[530, -55, 128]` | `48 cd` / `r 440 UU` | `#78C4DC` | Остекление Crystal Gardens и неоновые витрины аркад, `amp 0.05 @ 3.1 Hz` |

### 4.2 Подсветка миниатюр (`heroLight`, Channel 1 only, `litPedestal: false`)
- **H-key**: `23.0 lux`, `#FFF0E0`, `azimuthDeg: 60`, `elevationDeg: 42`, `aimHeight: 0.55`, конусы `22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.26`, `contactShadowLength: 0.1` — мягко выделяет яркие и тёмные костюмы Ms. Marvel, Squirrel Girl и Cloak & Dagger без пересвета белой одежды Dagger (`D3 ≤ 0.5%`).
- **H-rim**: `10.5 lux`, `#B0D4FF`, `azimuthDeg: 165`, `elevationDeg: 22`, конусы `16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.48`.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`.

### 4.3 `mapGrade`, `ExponentialHeightFog` и точный CIELAB-аудит `ΔE76 ≥ 23.2`
- **`mapGrade`**: `nightEV: -0.22`, `nightSaturation: 0.86`, `lift: 1.56`, `nightTintLinear: [1.0, 1.0, 1.02]`, `maskSaturation: 1.30`, `liftSaturation: 1.20`, `maskInverseTintLinear: [1.01, 1.0, 0.96]`.
- **`ExponentialHeightFog`**: `colorLinear: [0.13, 0.20, 0.34]`, `density: 0.24`, `heightFalloff: 0.22`, `heightZ: -260`, `startDistanceUU: 2860`, `endDistanceUU: 6500`, `maxOpacity: 0.62`, volumetric OFF.
- **Точные значения CIELAB `ΔE76` (6 зон)**:
  1. `yellow (#E2AF42)` ↔ `green-light (#A1AA4B)` = **`28.96`** (минимальная пара карты — уверенно выше `23.2`).
  2. `green (#1F7663)` ↔ `blue (#6CA6C0)` = **`35.54`**; `blue (#6CA6C0)` ↔ `purple (#8C75B0)` = **`36.28`** (смежные на восточном краю); `yellow (#E2AF42)` ↔ `orange (#CE642C)` = **`38.08`**; `green (#1F7663)` ↔ `green-light (#A1AA4B)` = **`51.21`** — все межзонные пары чистые!
  3. **КРИТИЧЕСКИЙ UI-риск**: `yellow (#E2AF42)` ↔ золотое кольцо досягаемости `#FFC857` = **`9.40`**!! *Решение*: обязателен толстый тёмный контур кольца досягаемости `reach.strokeUU: 1.5` (`#14110C`), акцент выбора `choice: #4CD2DC` и жёсткая тёмная квадратная рамка вокруг 3 золотых слотов Scheme.

---

## §5. Живое движение, внешние VFX и Ambient SFX

### 5.1 VFX и анимации (строго вне маркеров, `reducedMotion: "off"|"freeze"`)
- **Шейдер `AnimMask` RGBA (`T_NavyPier_ConceptAnim`)**:
  - **R** — мягкое переливание лампочек гирлянд, обода колеса обозрения, витрин аркад и фонарей парка (`6–13%` размах).
  - **G** — покачивание листвы деревьев парка Полк-Брос и полотнищ навесов от озёрного бриза (`ampPx 0.38`, `0.24 Hz`).
  - **B** — лёгкая сумеречная дымка над водой озера Мичиган на южной кромке (`opacity 0.20`, `panPxPerS [5.0, 1.5]`, `colorSrgb #1F344D`, `ΔL* 2–6`).
  - **A** — отражающая рябь воды озера Мичиган (`flow.regions`, `ampPx 1.4`).
- **Внешние CPU Niagara-эмиттеры (`warmupS: 4.0`, заморожены в `-Bench`)**:
  1. `NS_Env_LakePierMist` (×2, вдоль южных свай ниже `Z = -18 UU`, `Y > 330 UU`) — тонкие брызги и влажный бриз от наката волн на сваи (`≤ 22` частиц).
  2. `NS_Env_CarnivalLightMotes` (×2, у фонарей парка и северных гирлянд вне `|X| ≤ 471.67, |Y| ≤ 314.67`) — редкие ночные мотыльки/пылинки в тёплом свете ламп (`≤ 18` точек, без ореолов).
- **Анимации акторов (`anims`)**: медленное вращение `centennial-ferris-wheel` (`0.08 rad/s`) и `boardwalk-carousel-pavilion` (`0.22 rad/s`), покачивание буя `lake-michigan-navigation-buoy` (`2.2° @ 0.28 Hz`), вращение лопастей `pavilion-rooftop-hvac`.

### 5.2 Ambient SFX (`02-audio-design.md` §4.8, `Ambience` bus)
- **Музыкальная совместимость**: тоника **A** (A Major / A Mixolydian, 96–106 BPM); расчистка `200–750 Hz` для плеска озера Мичиган и `> 6 kHz` для лёгкого шелеста крон.
- **Stereo bed** (90 с луп, `-38 LUFS`): мягкий мерный плеск озёрных волн о бетонные сваи пирса + тёплый вечерний ветер и приглушённый далёкий гул набережной.
- **Точечные one-shots** (макс. **3**, `-30 ± 3 LUFS`):
  1. `sfx_np_lakeside_gull_distant` (интервал 35–85 с, pan `-0.6`, ЮЗ) — далёкий крик озёрной чайки на закате.
  2. `sfx_np_ferris_cable_hum` (интервал 24–55 с, pan `+0.2`, Север) — мягкое поскрипывание стального механизма колеса и приглушённый перезвон карусели вдали.
  3. `sfx_np_buoy_bell_soft` (интервал 45–110 с, pan `+0.65`, ЮВ) — тихий приглушённый звон колокола навигационного буя на озере.

---

## §6. Полный каталог пропсов (36 уникальных позиций)

100% соответствие ключей, приоритетов, размеров, лимитов треугольников и маршрутов с [props.json](props.json) и [sourcing.json](sourcing.json):

| # | Key | Название RU / EN | Приор. | Роль | `sizeM` (м) → `H` (UU) | Размещение | Tris cap | Маршрут (`acquisition`) |
|---|---|---|---|---|---|---|---|---|
| 1 | `centennial-ferris-wheel` | Колесо обозрения Centennial Wheel / Illuminated waterfront steel-truss Ferris wheel | P0 | animated | `8.4×3.2×8.2` → `246` | `perimeter_north` | 22000 | `free_kitbash` |
| 2 | `boardwalk-carousel-pavilion` | Ярмарочная карусель / Carnival striped-canopy merry-go-round carousel | P0 | animated | `4.4×4.4×3.6` → `108` | `perimeter_north` | 14000 | `free_kitbash` |
| 3 | `crystal-gardens-pavilion` | Стеклянный павильон Crystal Gardens / Steel-and-glass lakefront conservatory pavilion | P0 | hero | `11.5×4.2×5.8` → `174` | `perimeter_east` | 18000 | `blender_procedural` |
| 4 | `carnival-food-booth-row` | Ряд ярмарочных киосков / Turquoise-awning boardwalk food and game stalls | P0 | hero | `5.2×2.2×3.1` → `93` | `perimeter_north` | 10000 | `free_kitbash` |
| 5 | `festoon-string-light-poles` | Опоры с золотыми гирляндами / Boardwalk festoon string-light stanchions | P0 | animated | `4.8×0.4×3.8` → `114` | `perimeter_north` | 4000 | `blender_procedural` |
| 6 | `arcade-cabinet-cluster` | Игровые автоматы аркады / Retro boardwalk video arcade cabinet cluster | P0 | animated | `1.5×0.85×1.85` → `55.5` | `perimeter_east` | 6000 | `free_direct` |
| 7 | `fortune-teller-booth` | Автомат-предсказатель / Vintage boardwalk glass fortune-teller machine | P0 | animated | `0.95×0.9×2.05` → `61.5` | `perimeter_east` | 7000 | `free_direct` |
| 8 | `lakeside-pier-decking` | Свайный край пирса / Timber-and-concrete Lake Michigan pier seawall skirt | P0 | backdrop | `10.0×2.8×0.65` → `19.5` | `perimeter_south` | 10000 | `free_kitbash` |
| 9 | `lakeside-safety-railing` | Озерные стальные перила / Navy Pier dark steel waterfront railing | P0 | backdrop | `3.5×0.25×0.76` → `22.8` | `perimeter_south` | 3000 | `blender_procedural` |
| 10 | `chicago-lakefront-lamp-post` | Чикагский парковый фонарь / Cast-iron Chicago lakefront globe lamp post | P0 | animated | `0.48×0.48×3.1` → `93` | `perimeter_west` | 3200 | `free_direct` |
| 11 | `polk-park-deciduous-tree` | Парковое дерево Полк-Брос / Lakefront park deciduous shade tree | P0 | animated | `3.6×3.6×5.4` → `162` | `perimeter_west` | 38000 | `reuse_existing` |
| 12 | `se-terrace-awning-pergola` | Гофрированный навес ЮВ террасы / Southeast arcade terrace corrugated steel awning | P0 | hero | `4.6×2.2×2.8` → `84` | `perimeter_east` | 3500 | `blender_procedural` |
| 13 | `tactical-item-slots-plate` | 6 слотов жетонов предметов / Marvel Battlefield Item token slot markers (6) | P0 | dressing | `0.85×0.85×0.02` → `0.6` | `plate_baked` | 120 | `blender_procedural` |
| 14 | `candy-floss-concession-cart` | Тележка сладкой ваты / Vintage wheeled boardwalk cotton-candy cart | P1 | hero | `1.5×0.9×2.15` → `64.5` | `perimeter_north` | 7000 | `free_direct` |
| 15 | `boardwalk-coffee-cart` | Кофейный киоск / Mobile boardwalk espresso and snack cart | P1 | dressing | `1.4×0.8×1.35` → `40.5` | `perimeter_east` | 4000 | `free_direct` |
| 16 | `cast-iron-mooring-bollard` | Чугунный причальный кнехт / Heavy cast-iron lakefront mooring bollard | P1 | dressing | `0.55×0.55×0.52` → `15.6` | `perimeter_south` | 3000 | `free_direct` |
| 17 | `waterfront-park-bench` | Скамья набережной парка / Weathered timber-and-iron waterfront park bench | P1 | dressing | `1.75×0.68×0.78` → `23.4` | `perimeter_west` | 3500 | `free_direct` |
| 18 | `boardwalk-cafe-table-set` | Уличные столики кафе / Boardwalk outdoor cafe table and folding chairs | P1 | dressing | `1.45×1.45×0.82` → `24.6` | `perimeter_north` | 3500 | `free_direct` |
| 19 | `lakeside-lifebuoy-ring` | Спасательный круг / Maritime rescue lifebuoy ring and jacket box | P1 | dressing | `0.68×0.25×0.68` → `20.4` | `perimeter_south` | 2200 | `free_direct` |
| 20 | `lake-michigan-navigation-buoy` | Навигационный буй / Bobbing Lake Michigan channel navigation buoy | P1 | animated | `1.35×1.35×0.8` → `24` | `perimeter_south` | 3500 | `free_direct` |
| 21 | `park-shrub-planter-bed` | Клумба кустарников / Curbed lakefront park ornamental shrub bed | P1 | dressing | `2.4×1.3×0.72` → `21.6` | `perimeter_west` | 4000 | `reuse_existing` |
| 22 | `carnival-menu-chalkboard` | Штендер-меню киоска / Wooden A-frame boardwalk menu chalkboard | P1 | dressing | `0.65×0.55×1.15` → `34.5` | `perimeter_north` | 1500 | `free_direct` |
| 23 | `pier-ticket-counter-register` | Кассовый аппарат киоска / Boardwalk ticket and concession counter register | P1 | dressing | `0.48×0.42×0.48` → `14.4` | `perimeter_north` | 2200 | `free_direct` |
| 24 | `pavilion-brick-service-wing` | Кирпичный корпус пирса / Historic Chicago red-brick Navy Pier headhouse facade | P1 | backdrop | `6.5×2.8×5.6` → `168` | `perimeter_north` | 12000 | `free_kitbash` |
| 25 | `lakeside-trash-receptacle` | Металлическая урна / Riveted metal waterfront promenade trash bin | P1 | dressing | `0.55×0.55×0.92` → `27.6` | `perimeter_all` | 1800 | `free_direct` |
| 26 | `pavilion-rooftop-hvac` | Кровельные кондиционеры / Festival Hall rooftop HVAC condenser and ducts | P1 | animated | `1.8×1.1×1.1` → `33` | `perimeter_east` | 3000 | `free_direct` |
| 27 | `chicago-skyline-water-reflection` | Огни горизонта Чикаго / Distant Chicago lakefront skyline cards | P2 | backdrop | `32.0×2.0×11.0` → `330` | `perimeter_north` | 800 | `blender_procedural` |
| 28 | `pier-fire-hydrant` | Чикагский пожарный гидрант / Weathered lakeside fire hydrant | P2 | dressing | `0.42×0.42×0.85` → `25.5` | `perimeter_west` | 2200 | `free_direct` |
| 29 | `boardwalk-utility-box` | Электрощит аттракционов / Boardwalk carnival electrical power box | P2 | dressing | `0.8×0.45×1.25` → `37.5` | `perimeter_north` | 2000 | `free_direct` |
| 30 | `teen-boombox-prop` | Ретро-бумбокс / Portable stereo boombox on park bench | P2 | dressing | `0.58×0.22×0.34` → `10.2` | `perimeter_west` | 1800 | `free_direct` |
| 31 | `park-flower-planter-pots` | Вазоны и кадки цветов / Boardwalk timber and terracotta floral planters | P2 | dressing | `0.85×0.55×0.78` → `23.4` | `perimeter_east` | 3500 | `free_kitbash` |
| 32 | `boardwalk-floodlight-bar` | Архитектурный прожектор / Ground uplight and attraction security floodlight | P2 | animated | `0.45×0.4×0.65` → `19.5` | `perimeter_north` | 2000 | `free_direct` |
| 33 | `pier-drain-manhole` | Ливневый люк / Cast-iron pier stormwater manhole cover | P2 | dressing | `0.78×0.78×0.05` → `1.5` | `perimeter_west` | 1000 | `free_direct` |
| 34 | `carnival-prize-crates` | Ящики снабжения / Boardwalk vendor supply and beverage crates | P2 | dressing | `1.1×0.75×0.85` → `25.5` | `perimeter_north` | 2500 | `reuse_existing` |
| 35 | `public-pier-payphone` | Уличный таксофон / Lakefront public payphone kiosk | P2 | dressing | `0.65×0.55×1.85` → `55.5` | `perimeter_east` | 2800 | `free_direct` |
| 36 | `lake-michigan-water-plane` | Сумеречная гладь озера / Twilight Lake Michigan animated water surface | P2 | animated | `38.0×24.0×0.2` → `6` | `perimeter_south` | 1200 | `reuse_existing` |

**Сводка маршрутов**: `free_direct` — **20**, `free_kitbash` — **6**, `blender_procedural` — **6**, `reuse_existing` — **4**, `custom_tripo` — **0**.

---

## §7. Реестр проверенных бесплатных 3D-ассетов (CC0 / CC BY 4.0)

> **Контроль NoAI и гейт Sketchfab**: все 24 модели Poly Haven проверены по живому API `api.polyhaven.com/assets?t=models` (CC0-1.0); 6 моделей Sketchfab проверены 2026-12-04 по `api.sketchfab.com/v3/search` (`isDownloadable=true`, CC BY 4.0, 0 тегов `noai`/`stylized`/`cartoon`/`toy`/`lowpoly`). Перед скачиванием бинарников Sketchfab обязательно повторно проверить массив `tags` на `/v3/models/<uid>`; при изменении — откат к CC0 Poly Haven + Blender procedural.

| Ключ в `sourcing.json` | Источник | Лицензия | NoAI | Целевые пропсы | Ссылка и заметки |
|---|---|---|---|---|---|
| `ext-sf-ferris-wheel` | Sketchfab (kand8998) | CC BY 4.0 | ОК | `centennial-ferris-wheel` | `https://sketchfab.com/3d-models/none-217ecd30faa54f20b03d8f0ad9ece9ee` — децимация `≤22k`, светлая решётка + синие кабинки + LED |
| `ext-sf-carousel` | Sketchfab (SkyeSladeUT) | CC BY 4.0 | ОК | `boardwalk-carousel-pavilion` | `https://sketchfab.com/3d-models/none-fa6e353954f8424f9f466571d8ae949e` — снять зимний декор, красно-золотой полосатый шатёр |
| `ext-sf-arcade-cabinet` | Sketchfab (Matthew) | CC BY 4.0 | ОК | `arcade-cabinet-cluster` | `https://sketchfab.com/3d-models/none-4a4685318d234aa5a88b4a2a8a7c5735` — 4K PBR → 2K, заменить графику экрана |
| `ext-sf-fortune-teller` | Sketchfab (Duznot) | CC BY 4.0 | ОК | `fortune-teller-booth` | `https://sketchfab.com/3d-models/none-2b875c75e4ee429cbf3b0ba9e39188ca` — децимация `≤7k`, тёплый свет витрины |
| `ext-sf-candy-floss-cart` | Sketchfab (VeinSyct) | CC BY 4.0 | ОК | `candy-floss-concession-cart` | `https://sketchfab.com/3d-models/none-14e1ce958cfb4a529002a332266b0eb0` — децимация `≤7k` |
| `ext-sf-mooring-bollard` | Sketchfab (ldwo) | CC BY 4.0 | ОК | `cast-iron-mooring-bollard` | `https://sketchfab.com/3d-models/none-1571bbf7938a45199d7e44fb2e9de885` — чугунный кнехт `≤16 UU` |
| `ext-ph-modular-wooden-pier`, `ext-ph-rollershutter-windows`, `ext-ph-street-lamp-01-02`, `ext-ph-island-trees`, `ext-ph-modular-factory-facade` | Poly Haven | CC0-1.0 | ОК | `lakeside-pier-decking`, `carnival-food-booth-row`, `chicago-lakefront-lamp-post`, `polk-park-deciduous-tree`, `pavilion-brick-service-wing` | База набережной, павильонов, парка и фонарей |
| `ext-ph-coffee-cart-01`, `ext-ph-street-seating-and-bench`, `ext-ph-outdoor-table-chair-set`, `ext-ph-wooden-picnic-table`, `ext-ph-lifebuoy-and-jacket`, `ext-ph-ocean-buoy-and-marker`, `ext-ph-shrubs-and-planters`, `ext-ph-standing-chalkboard-01`, `ext-ph-cash-register-01`, `ext-ph-metal-trash-can`, `ext-ph-exterior-aircon-and-ducts`, `ext-ph-fire-hydrant`, `ext-ph-utility-and-power-box`, `ext-ph-boombox`, `ext-ph-potted-plants-and-boxes`, `ext-ph-security-and-flood-lights`, `ext-ph-water-manhole-cover`, `ext-ph-plastic-crate-01`, `ext-ph-public-payphone` | Poly Haven | CC0-1.0 | ОК | все остальные пропсы P1/P2 | Полный перечень URL и доработок в `sourcing.json` |
| `reuse-ph-tree-small-02`, `reuse-ph-shrub-02`, `reuse-ph-wooden-crate-02`, `reuse-fab-ai-allowed-packs` | Проект / Fab | CC0 / CC BY 4.0 + Personal | ОК | `polk-park-deciduous-tree`, `park-shrub-planter-bed`, `carnival-prize-crates`, `lake-michigan-water-plane`, `park-flower-planter-pots` | Уже в проекте без дозагрузки |

- **EN-поисковые запросы для добора**: `"waterfront amusement pier boardwalk PBR"`, `"steel ferris wheel realistic 3d model"`, `"carnival food booth awning CC0"`, `"chicago lakefront cast iron lamp post"`.

---

## §8. Черновик профиля `S08ArtBoardProfiles.json` и QA-чеклист

### 8.1 Черновик светового профиля (`navypier-twilight`) и записи доски (`navypier-original`)
```json
{
  "lightProfile": {
    "id": "navypier-twilight",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": {
      "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
      "intensity": 3.4, "colorLinear": [0.60, 0.72, 0.96], "castShadows": true,
      "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
    },
    "sky": {
      "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
      "lowerHemisphereIsBlack": false, "intensity": 2.6, "colorLinear": [0.54, 0.68, 0.94]
    },
    "fog": {
      "colorLinear": [0.13, 0.20, 0.34], "density": 0.24, "heightFalloff": 0.22,
      "heightZ": -260, "startDistanceUU": 2860, "endDistanceUU": 6500, "maxOpacity": 0.62
    },
    "mapGrade": {
      "nightEV": -0.22, "nightSaturation": 0.86, "lift": 1.56,
      "nightTintLinear": [1.0, 1.0, 1.02], "maskSaturation": 1.30,
      "liftSaturation": 1.20, "maskInverseTintLinear": [1.01, 1.0, 0.96]
    },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": {
      "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
      "key": { "lux": 23.0, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.26, "contactShadowLength": 0.1 },
      "rim": { "lux": 10.5, "colorSrgb": "#B0D4FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.48 },
      "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
    },
    "points": [
      { "name": "lakemichigan-twilight-fill", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 205, "radiusUU": 1250, "colorLinear": [0.76, 0.84, 0.98] }
    ]
  },
  "boardDraft": {
    "id": "navypier-original",
    "surface": "map-image",
    "srcSize": [1337, 866],
    "uuPerPx": 0.666667,
    "k1DistanceMul": 1.25,
    "mapFrame": { "kit": "frame-002" },
    "conceptPaste": { "default": "on", "mode": "paste" },
    "expect": { "spaces": 30, "zones": 6, "itemSlots": { "scheme": 3, "combatVersatile": 3 } },
    "zoneIconSrgb": {
      "green": "#1F7663", "yellow": "#E2AF42", "orange": "#CE642C",
      "green-light": "#A1AA4B", "blue": "#6CA6C0", "purple": "#8C75B0"
    }
  }
}
```

### 8.2 Чеклист QA при сборке и приёмке
- [ ] **Logo Paint-Out**: `UNMATCHED | NAVY PIER` (ЮЗ) и `MARVEL` (ЮВ) удалены на `T_NavyPier_Map_BC_4K`.
- [ ] **`layout_check.py`**: 0 пропсов/эмиттеров внутри `|X| ≤ 471.67, |Y| ≤ 314.67`; южный ближний пояс (`lakeside-pier-decking`, `lakeside-safety-railing`, `cast-iron-mooring-bollard`, `lakeside-lifebuoy-ring`) строго `≤ 25 UU`; `centennial-ferris-wheel` и `crystal-gardens-pavilion` дают клиренс `≥ 4 px` от всех 30 клеток и 6 слотов.
- [ ] **Свет и читаемость (`T1/T2/T3/D3/G5`)**: `1` Directional `[-55,30,0]` + `6` Point Lights (`EV100=2.05`, `litPedestal=false`); минимальная межзонная пара `ΔE76 ≥ 23.2` (`yellow ↔ green-light = 28.96`); на жёлтой зоне северного променада (`yellow ↔ #FFC857 = 9.40`) обязательно проверена тёмная обводка кольца `strokeUU: 1.5` (`#14110C`).
- [ ] **Плотность и параллакс (`T4/T5`)**: `≥ 0.8 texels/px` у рамки; параллакс `≤ 6 px` K1→K2×1.6.
- [ ] **Производительность (`EN-15/G8`)**: K1 GPU `≤ 2.60 ms`, K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарно `≤ 450k` трис, 60 FPS.
- [ ] **Атрибуция и NoAI**: 0 ассетов NoAI; 6 CC BY 4.0 моделей Sketchfab и `WaterMaterials` / `SoftTofuVFX` занесены в `CREDITS`.
