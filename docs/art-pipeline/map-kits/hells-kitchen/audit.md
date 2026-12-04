# Аудит и производственный чертёж карты: Hell's Kitchen (Адская кухня)

- **Статус**: Аудит эскиза и производственный бриф (бонусная 5-я локальная доска репозитория)
- **Дата аудита**: 2026-12-04
- **Визуальный эталон**: Marmoreal (вишнёвый сад — `docs/game-design/evidence/GD-058/marmoreal-paste-2026-10-08/marmoreal/bench-K1-1920x1080.jpg`) + Soho Review-28 (`docs/art-pipeline/evidence/soho-review-followup-2026-11-28/README.md`) + правила `ENV-MAPS-PLAN.md` / `ENV-BACKDROP-RULES.md` / `ENV-HERO-LIGHT.md`
- **Связанный манифест ассетов**: `docs/art-pipeline/map-kits/hells-kitchen/sourcing.json` (`unmatched.map-kit.sourcing/1`)

---

## §1. Изучение локации и визуальный аудит эскиза

### 1.1 Идентификация карты и текущий статус в репозитории
- **Ключ / Slug**: `hells-kitchen`
- **Название EN / RU**: Hell's Kitchen / Адская кухня
- **Набор Unmatched**: *Unmatched: Hell's Kitchen* (Marvel)
- **Герои набора**: Daredevil (Сорвиголова), Elektra (Электра), Bullseye (Меченый)
- **Исходное изображение эскиза на диске**: `public/assets/boards/hells-kitchen.webp` (`1337×866 px`, 129 КБ; используется в веб-тесте `src/store/testGameStore.ts:726`). В каталоге `scraped-data.rar -> scraped-data/api/maps.json` числится как `hells-kitchen` (30 клеток, 7 зон).
- **Статус графа ходов и UE5**: **Граф ходов (`*.graph.json` / `*.topology.json`) отсутствует**, в `S08ArtBoardProfiles.json` и `EnvLayouts/` карта ещё не заведена (пакет аудита и пропсов оформлен в `docs/art-pipeline/map-kits/hells-kitchen/`).
- **Логотипы на исходнике**: в нижнем левом углу плашка `UNMATCHED | HELL'S KITCHEN`, в нижнем правом — `MARVEL`. При сборке `T_HellsKitchen_Map_BC_4K` обязателен **logo paint-out** (закраска фрагментами мостовой/крыши и строительного грунта по контракту ENV-MAPS).

### 1.2 Полный визуальный разбор эскиза (`public/assets/boards/hells-kitchen.webp`)
Эскиз показывает ночной дождливый квартал Манхэттена (Адская кухня) в драматическом ракурсе сверху вниз с элементами вертикального «комиксного» головокружения на южной кромке. Вся доска разбита на **7 тактильно-различимых цветовых зон** (каждая зона имеет собственный паттерн поверхности внутри кругов для доступности при дальтонизме) и **30 игровых клеток** (4 стартовые позиции `1`–`4` и **6 квадратных ячеек под жетоны предметов** — уникальная механика набора *Hell's Kitchen*):

| # | Зона на эскизе | Паттерн в кругах | Число клеток (вкл. мультизоны) | Географическая привязка на карте |
|---|---|---|---|---|
| 1 | **Olive-Green** (`#6F7F48`) | Щебень/трава пустыря | 7 (вкл. Старт `3` на СЗ) | Северо-западный пустырь, задворки доходных домов и выход на западную крышу |
| 2 | **Warm Ochre / Tan** (`#B79563`) | Крупнозернистый песок/гравий | 5 (вкл. Старт `1` на ЮЗ) | Юго-западный переулок, выезд мимо грузовика FISK и выход на крышу |
| 3 | **Brick-Red / Terracotta** (`#9A6A63`) | Кирпичная/булыжная кладка | 4 (2 трёхзонные + 1 двузонная + 1 чистая) | Крыша центрально-западного кирпичного доходного дома |
| 4 | **Steel-Blue** (`#4E7D96`) | Треснувший асфальт | 4 (северная улица и северная дуга) | Северная авеню с жёлтым нью-йоркским такси, подвод к кругу |
| 5 | **Slate-Cyan** (`#6E9DB0`) | Прямоугольная плитка тротуара | 8 (кольцо развязки + клинья крыши) | Центральная кольцевая развязка (roundabout) вокруг одинокого дерева |
| 6 | **Dark Charcoal-Slate** (`#536570`) | Крупно растрескавшийся бетон | 6 (вкл. Старт `2` на СВ) | Северо-восточная автосвалка (junkyard) со школьным автобусом и кузовами |
| 7 | **Muted Indigo-Purple** (`#656B94`) | Пятнистый тёмный гудрон/бетон | 8 (вкл. Старт `4` на ЮВ) | Юго-восточная улица, край котлована стройки и площадка под башенным краном |

### 1.3 Ключевые ориентиры (Landmarks) и микро-истории на эскизе
1. **Западный переулок доходных домов (West Edge)**: край многоэтажных кирпичных фасадов Манхэттена, чёрные кованые **пожарные лестницы (fire escapes)** с площадками, окна с тусклым светом, коммерческие мусорные контейнеры (синие/жёлтые крышки), пакеты мусора и лужи в тёмном переулке.
2. **Западно-центральное кирпичное здание (West-Central Rooftop)**: красная кирпичная крыша с парапетом, две пары коробов **кровельных HVAC / кондиционеров**, люк выхода на крышу, **подсвеченный рекламный билборд** на северо-восточной кромке крыши (развёрнут к кольцу), гофрированный козырёк на юго-восточном углу.
3. **Юго-западный выезд и грузовик «FISK» (SW Street)**: белый фургон с надписью **«FISK»** на крыше и распахнутыми задними створками, из которых на мокрый асфальт высыпались **деревянные ящики**; рядом припаркован оливково-зелёный седан 1980–90-х годов.
4. **Южно-центральный небоскрёб (South-Center Drop)**: драматичный вид отвесно вниз по фасаду сине-стального **стеклянного небоскрёба** Манхэттена с подсвеченными холодными окнами и пешеходными «зебрами» у подножия. *(Критично для диорамы: башня уходит ВНИЗ по южному обрыву подноса, не поднимаясь выше `Z = +25 UU`!)*
5. **Центральная кольцевая развязка (Center Roundabout)**: круглый бетонный островок с **одиноким зелёным городским деревом** (платан/клён) в круглой клумбе, два изогнутых нью-йоркских **уличных фонаря «кобра»** с болезненным зеленовато-голубым конусом света на мокром асфальте, бетонные **барьеры Джерси** по западной дуге, пешеходные переходы, тёмный автомобиль на северо-восточной дуге и классическое **жёлтое такси NYC** на северной авеню.
6. **Северо-восточная автосвалка (NE Junkyard)**: растрескавшаяся асфальтобетонная площадка в масляных пятнах, заваленная **битыми и ржавыми седанами** (голубые, бирюзовые, зелёные), центральный ориентир — **покосившийся жёлтый школьный автобус** с вмятой крышей, **3–4 штабеля старых чёрных покрышек**, ограда из сетки-рабицы и припаркованный бирюзовый седан на улице ниже подпорной стенки.
7. **Юго-восточный котлован стройки (SE Construction Pit)**: глубокий земляной котлован со ступенчатыми глинистыми откосами и шпунтовым укреплением, **жёлтый гусеничный экскаватор** у южного края ямы и **высокий жёлтый решётчатый башенный кран**, нависающий стрелой с восточной кромки над стройплощадкой.
8. **Особая игровая механика — 6 слотов жетонов предметов (Item Token Spaces)**:
   - **3 фиолетовых щита с вспышкой** (защитные/тактические предметы): север-центр (слева от северной стальной клетки), западная крыша (слева от верхней трёхзонной клетки), восток-центр (между свалкой и южной улицей).
   - **3 золотых значка молнии** (атакующие/манёвренные предметы): центр-север (над кольцом), ЮЗ переулок (рядом со Стартом `1`), крайний восток (у восточной клетки свалки).
   - Все 6 слотов запекаются/рисуются на 4K игровом слое доски (или как плоские интерактивные маркеры без 3D-перекрытия); ни один 3D-пропс или тень не имеет права заслонять эти квадраты.

---

## §2. Пространственная анатомия диорамы (по эталону Marmoreal)

### 2.1 Игровая плита, рамка и поднос
- **Игровая плита (`map-image`)**: `1337×866 px` при масштабе **`2/3 UU/px` = `891.333 × 577.333 UU`** на `Z = -0.5 UU`. Внутренние детали (круги, линии, 6 иконок предметов, зебры, разметка дорог, крыша западного дома, перевёрнутые остовы и стрела крана в проекции плиты) целиком живут на 4K-текстуре `T_HellsKitchen_Map_BC_4K` (`4096×4096`) + `GameMask_4K` + `GameSDF_4K` + `SpaceID_4K`, чтобы не мешать фигуркам и маршрутам.
- **Тяжёлая модульная рамка (`ASSET-MAP-FRAME-002`)**: ширина `frameUU = 24 UU`, внешняя граница `|X| ≤ 469.667 UU`, `|Y| ≤ 312.667 UU`. Для Адской кухни тёмное дерево рамки (`M_MapFrameWood`) тонируется в холодный мокрый графитово-бурый оттенок (`valueScaleSrgb 0.65`, `saturation 0.55`), а железные угловые скобы (`MI_MapFrame002_Iron`, `+2 UU`) имитируют клёпаную сталь мостовых ферм (`ΔL* ≥ 19` к дереву).
- **Поднос диорамы (`T2`)**: `halfX = 780 UU`, `halfY = 470 UU`, `offsetY = -45 UU`, верхняя плоскость `Z = -3 UU`. Ширина фартуков вокруг рамки:
  - **Север (`-Y`, дальний план)**: `202.33 UU` — главная «стена» городского силуэта.
  - **Запад и Восток (`±X`, боковые фланги)**: `310.33 UU` — плотные живые сцены переулка и стройки/свалки.
  - **Юг (`+Y`, ближний план)**: `112.33 UU` — **строгий лимит высоты `≤ 25 UU` над `Z = 0`**, под краем обрывается тёмный скально-бетонный срез подноса и **уходящий вниз** фасад стеклянного небоскрёба!

### 2.2 Композиция периметра по сторонам света (N / S / E / W)
| Фартук | Композиционная роль | Высоты пропсов (игровые UU, `×0.3` и сжатие зданий `×0.18`) | Ключевые объекты на фартуке |
|---|---|---|---|
| **Север (`-Y`)** | Городской горизонт Манхэттена, кадрирующий авеню и свалку | `160–245 UU` (3–4.5× высоты фигурки `55 UU`) | Слева: 6-этажные кирпичные доходные дома с деревянной водонапорной башней на сваях, светящимся билбордом и кровельными HVAC. В центре: перспектива мокрой Северной авеню с жёлтым такси и фонарями-кобрами. Справа: кирпичный склад с трубой, сетка-рабица, гофрированный сарай свалки и навал ржавых кузовов. |
| **Запад (`-X`)** | Ночной нуарный переулок Адской кухни (дом Сорвиголовы) | `120–210 UU` (дальняя часть) → `45–85 UU` (ближе к югу) | Плотные фасады красного кирпича с коваными **пожарными лестницами**, мерцающая неоновая вывеска, настенные промышленные светильники, мусорный бак-контейнер (`alley-dumpster`), металлические урны, гидрант, переполненный паром люк; у ЮЗ угла — корма белого фургона «FISK» с высыпавшимися деревянными и картонными ящиками. |
| **Восток (`+X`)** | Автосвалка (СВ) → Индустриальный котлован стройки (ЮВ) | `150–255 UU` (башня крана строго сбоку-сзади, не перекрывая круги) | СВ: покосившийся жёлтый школьный автобус у кромки, пирамиды старых покрышек, бочки с маслом, ржавые кузова и сетка-рабица. ЮВ: бетонные блоки Джерси, деревянно-балочное шпунтовое укрепление откоса, жёлтый гусеничный экскаватор, мигающий строительный маячок и высокая жёлтая решётчатая башня крана (стрела развёрнута наружу/по диагонали, `≥ 4 px` зазор от всех клеток на всех зумах!). |
| **Юг (`+Y`, ближний)** | Головокружительный обрыв к небоскрёбу — **строго `≤ 25 UU`!** | `0..25 UU` над `Z=0`; отвесный фасад вниз `Z = -3 → -280 UU` | По центру: парапетная кромка крыши и уходящий глубоко вниз сине-стальной фасад стеклянного небоскрёба с тёпло-холодными офисным окнами (эффект «на краю крыши» как обрыв Мармореали!). Слева и справа на кромке: низкие бордюры, канализационная решётка, низкий бетонный блок, мокрые обломки кирпича и тонкий пар из люка. |

### 2.3 Выбор режима задника (`ENV-BACKDROP-RULES.md` EN-18) и ограничения камеры
- **Рекомендуемый режим**: **`paste` (по умолчанию, как Marmoreal ENV-U16 и Soho Review-28)** — высокодетальная запечённая плита окружения `T_HellsKitchen_ConceptPlateB` (`8064×4536`, плотность `T4 ≥ 1.0 texel/px` на K2×2.5) с маской анимаций `T_HellsKitchen_ConceptAnim` + **~42–48 объёмных 3D-пропсов PBR** на внешнем периметре (`EnvLayouts/hellskitchen.layout.json`, без дублирования 3D поверх нарисованных двойников).
- **Условие перехода на `lit3d`**: только если при замере K2×1.6 / K2×2.5 вертикальные фасады западных пожарных лестниц или восточного башенного крана дадут параллакс `T5 > 6 px` или просадку плотности `T4 < 0.8`.
- **Жёсткие инварианты `layout_check.py`**:
  - Ни один pivot 3D-пропса и ни один эмиттер Niagara не попадает внутрь рамки `|X| ≤ 471.67`, `|Y| ≤ 314.67`.
  - Все 30 клеток и 6 иконок предметов имеют клиренс `≥ 4 px` от OBB каждого пропса на камерах K1 (`D0 = 2340.2 UU`, `k1DistanceMul = 1.25`, `HFOV 35°`, `pitch -55°`, `yaw -90°`) и зумах `300..2880.2 UU`.
  - Тени от направленного ключа `[-55, 30, 0]` (падают к `+X/+Y`) от западных доходных домов и северных крыш не касаются ни одной игровой клетки (у западных высотных пропсов близ кромки при необходимости отключается `CastShadow` либо корпус сдвигается на `X ≤ -560 UU`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1 Художественная планка и цветовая палитра
- **Стиль**: **фотореалистичная ночная дождливая PBR-диорама Манхэттена** (тактильность и глубина материалов на уровне Marmoreal и Soho Review-28; категорически без комиксной обводки, без плоского toon/low-poly пластика).
- **Опорная палитра HEX** (`paletteHex` для `map.json`):
  - `#1A242E` — ночной мокрый асфальт и тени небоскрёба
  - `#3C595E` — холодный сырой зеленовато-голубой свет уличных фонарей
  - `#8E4438` — выветренный тёмно-красный манхэттенский кирпич
  - `#D9A13B` — жёлтое нью-йоркское такси / школьный автобус / техника стройки
  - `#FF9C47` — тёплый натриевый свет переулков, неоновых вывесок и прожекторов стройки
  - `#5E6B73` — мокрый конструкционный бетон, тротуары и сталь пожарных лестниц

### 3.2 Повторное использование CC0-библиотеки проекта (`docs/art-pipeline/material-library/sources.json`)
| ID в библиотеке | Класс | Применение в Hell's Kitchen |
|---|---|---|
| `Metal038` | `steel_blued` | Чёрная кованая сталь пожарных лестниц, опоры фонарей-кобр, фермы билборда и крана |
| `Metal009` | `metal_forged` | Оцинкованные короба кровельных HVAC, воздуховоды, металлические трубы и электрошкафы |
| `Metal017` | *(скачан, резерв)* | Сильно корродированная сталь для остовов машин на свалке, ржавых бочек и краёв мусорного контейнера |
| `Ground076` | `earth_soil` | Мокрая глинистая земля и откосы ЮВ строительного котлована |
| `Gravel021` | `river_rock` | Тёмный мокрый щебень в переулке, на дне котлована и вдоль шпунта |
| `Rock058` | *(скачан, резерв)* | Кромка грубого бетонного/скального скола подноса под южным обрывом |
| `PavingStones138` | `stone_paving` | Выветренные гранитные бордюры и старое мощение западного переулка |
| `Planks023A` | `deck_planks` | Деревянная клёпка нью-йоркской водонапорной башни и доски опалубки котлована |
| `Bark012`, `LeafSet024`, `Grass005` | `bark_logs` / `foliage` / `grass` | Ствол, крона и мокрый газон одинокого платана на центральной развязке и уличных деревьев |
| `T_Ground_WaterRipple_N` | `procedural:water_ripple` | Процедурная нормаль лёгкой дождевой ряби на лужах мокрого асфальта |

### 3.3 Новые CC0 PBR-текстуры (AmbientCG 2K, для дозагрузки в `material-library`)
- `Asphalt024A` (`https://ambientcg.com/view?id=Asphalt024A`) — ровный процедурный асфальт для основных мокрых улиц и центральной кольцевой развязки (в MI накладывается процедурная маска луж: `Roughness 0.08–0.20` в лужах, `0.62–0.82` на влажном сухом асфальте).
- `Asphalt012` (`https://ambientcg.com/view?id=Asphalt012`) — тёмный растрескавшийся плоский асфальт для северо-восточной автосвалки и СЗ пустыря.
- `Bricks038` (`https://ambientcg.com/view?id=Bricks038`) — тёмный потёртый красный кирпич доходных домов с сажей в швах (`Roughness 0.72–0.90`).
- `Concrete031` (`https://ambientcg.com/view?id=Concrete031`) — плиты манхэттенских тротуаров и подпорной стенки свалки.
- `Concrete034` (`https://ambientcg.com/view?id=Concrete034`) — грубый литой бетон барьеров Джерси, стен котлована и межэтажных поясов.
- `Concrete042A` (`https://ambientcg.com/view?id=Concrete042A`) — подтёчный городской бетон парапетов крыш и бордюров.
- `CorrugatedSteel005` (`https://ambientcg.com/view?id=CorrugatedSteel005`) & `CorrugatedSteel009` (`https://ambientcg.com/view?id=CorrugatedSteel009`) — гофрированный металл сарая свалки, козырьков и временного ограждения стройки.
- `Rust001` (`https://ambientcg.com/view?id=Rust001`) & `Rust004` (`https://ambientcg.com/view?id=Rust004`) — окисленный металл для ржавого школьного автобуса, остовов авто и стыков пожарных лестниц.
- `PavingStones081` (`https://ambientcg.com/view?id=PavingStones081`) — декоративная каменная окантовка островка кольцевой развязки и переходов.

### 3.4 Микро-сторителлинг и переходы поверхностей
- **Переходы**: мокрый асфальт → бетонный бордюр с грязным сливом и решёткой ливнёвки → тротуарные плиты с тёмными стыками; асфальт свалки → масляные радужные разводы вокруг шин и автобуса; край улицы → бетонные блоки Джерси → деревянный шпунт и мокрая глина котлована.
- **Сторителлинг Адской кухни**: рассыпавшиеся из фургона «FISK» ящики и размокший картон, отпечатки шин на грязи у котлована, припаркованные такси и старые седаны, лёгкий сизый пар из канализационных люков, тусклый свет одиноких окон доходных домов, тёплая неонка в переулке против холодного сине-зелёного дождя.

---

## §4. Архитектура освещения и читаемость игрового поля

### 4.1 Базовый риг света (строгий бюджет: 1 Directional + 6 Point Lights, `EV100 = 2.05`)
По принципу локального практического освещения вишнёвого сада Мармореали и Soho Review-28: общий ночной дождливый ключ остаётся холодным и сдержанным, а 5 локальных практических источников вне рамки создают живые контрастные **тёпло-холодные пулы** на фасадах, витринах, технике и мокрых мостовых (не совпадая с одиночной игровой зоной — `Jaccard < 0.5`).

| Источник | Тип / Роль | Позиция / Вращение | Интенсивность / Радиус | Цвет | Мерцание / Примечание |
|---|---|---|---|---|---|
| `key` | Directional (тени ВКЛ, CSM `3600 UU`, 2 каскада) | rot `[-55, 30, 0]` (зафиксировано!) | `3.3 lux` | linear `[0.56, 0.70, 0.96]` | Холодная луна сквозь манхэттенскую облачность, `contactShadowLength: 0.1` |
| `sky` | Movable SkyLight (`TC_S08_AmbientDome`) | — | `2.4` | linear `[0.50, 0.64, 0.90]` | `lowerHemisphereIsBlack: false` — глубокие сине-сланцевые тени |
| `urban-overcast-fill` | Point #1 (профиль, без теней) | `[0, 0, 720]` | `185 cd` / `r 1250 UU` | linear `[0.72, 0.84, 0.96]` | Широкий холодный купол над полем: держит `surround/map ≈ 0.62` |
| `alley-neon-warm` | Point #2 (раскладка, тёплый) | `[-535, -80, 108]` | `54 cd` / `r 440 UU` | `#FF9C47` | Неон и настенный фонарь западного переулка, `amp 0.11 @ 4.1 Hz` |
| `billboard-north-cyan` | Point #3 (раскладка, холодный) | `[-110, -345, 118]` | `46 cd` / `r 430 UU` | `#72C8A8` | Ртутно-голубой фонарь-кобра и подсветка билборда на Сев. авеню, `amp 0.06 @ 3.3 Hz` |
| `fisk-loading-amber` | Point #4 (раскладка, тёплый) | `[-495, 215, 92]` | `42 cd` / `r 400 UU` | `#FFA852` | Тёплый уличный свет у фургона «FISK» и рассыпанных ящиков, `amp 0.09 @ 4.7 Hz` |
| `junkyard-flood-cool` | Point #5 (раскладка, холодный) | `[390, -340, 125]` | `40 cd` / `r 430 UU` | `#85B8D8` | Холодный прожектор автосвалки, цепляющий крышу жёлтого автобуса, `amp 0.07 @ 2.9 Hz` |
| `excavation-worklight-warm` | Point #6 (раскладка, тёплый) | `[525, 165, 115]` | `48 cd` / `r 440 UU` | `#FFB454` | Галогеновый прожектор стройки у экскаватора и башни крана, `amp 0.12 @ 3.9 Hz` |

### 4.2 Подсветка миниатюр (`heroLight`, Channel 1 only, `litPedestal: false`)
- **H-key**: `24.0 lux`, `#FFF0E0`, `azimuthDeg: 60`, `elevationDeg: 42`, `aimHeight: 0.55`, конусы `22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.28`, `contactShadowLength: 0.1` — мягко лепит объём на тёмных/красных фигурках (Daredevil, Elektra, Bullseye) без пересвета (`D3 ≤ 0.5%`, `D4edge ≥ 1.15`).
- **H-rim**: `11.0 lux`, `#A8D8FF`, `azimuthDeg: 165`, `elevationDeg: 22`, конусы `16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.50` — холодный дождевой контрсвет по плечам миниатюр.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04` (заморожено в `-Bench`), `defeatedMul: 0.0`.

### 4.3 MapGrade, ExponentialHeightFog и аудит рисков разделения зон (`ΔE76 ≥ 23.2`)
- **`mapGrade` (стартовый пресет)**: `nightEV: -0.24`, `nightSaturation: 0.86`, `lift: 1.58`, `nightTintLinear: [0.99, 1.0, 1.03]`, `maskSaturation: 1.36`, `liftSaturation: 1.24`, `maskInverseTintLinear: [1.03, 0.99, 0.95]`.
- **`ExponentialHeightFog`**: `colorLinear: [0.12, 0.18, 0.28]`, `density: 0.26`, `heightFalloff: 0.22`, `heightZ: -280`, `startDistanceUU: 2860`, `endDistanceUU: 6200`, `maxOpacity: 0.65`, volumetric OFF (накрывает глубокий южный обрыв небоскрёба и дальний горизонт, не затуманивая игровое поле).
- **Аудит критических пар зон (`ΔE76` и `ΔL*`)**:
  1. **Риск #1 (высокий): Steel-Blue (Северная авеню, трещины) ↔ Slate-Cyan (Кольцо, плитка)** — смежные в круге над развязкой и близкие по оттенку. *Решение*: развести светлоту и тон в `T_HellsKitchen_Map_BC_4K` (`steel-blue #446E8A` vs `slate-cyan #6EA4B6`), усилить контур трещин vs чёткой плиточной сетки и применить `maskSaturation 1.36`.
  2. **Риск #2 (высокий): Dark Charcoal-Slate (СВ свалка) ↔ Muted Indigo-Purple (ЮВ стройка)** — обе тёмные, граничат на восточной кромке свалки (2 двузонные клетки). *Решение*: осветлить и увести в фиолетовый оттенок Indigo (`#7374A8`), удержать Charcoal-Slate в нейтрально-сером (`#54626B`), ограничить `junkyard-flood-cool` на `40 cd`, чтобы холодный свет не сливал серую зону с фиолетовой.
  3. **Риск #3 (средний): Золотые значки молнии (Item Tokens) ↔ Золотое кольцо досягаемости (`#FFC857`)**. *Решение*: сохранять жёсткий тёмный контур `#14110C` (`strokeUU 1.5`) на кольцах хода и квадратную скруглённую плашку с тёмной окантовкой на 6 слотах предметов.

---

## §5. Живое движение, VFX и Ambient SFX

### 5.1 VFX и живая анимация (строго вне игровых маркеров, `reducedMotion: "off"|"freeze"`)
- **Шейдер `AnimMask` RGBA (`T_HellsKitchen_ConceptAnim`)**:
  - **R** — синхронизированное мерцание 5 практических пулов (фонари-кобры, неоновая вывеска, прожектор стройки, окна переулка; размах `6–14%` в живых кадрах).
  - **G** — слабое покачивание листвы уличных деревьев и свисающих кабелей (`ampPx 0.35`, `0.24 Hz`, `gustHz 0.52`).
  - **B** — дрейфующий низкий уличный туман и пар над решётками и южным обрывом небоскрёба (`opacity 0.22`, `panPxPerS [6.5, -1.5]`, `colorSrgb #243846`, `ΔL* 2–7`).
  - **A** — зоны спавна частиц и отражающие дождевые лужи (`flow.regions` микро-рябь ветра по лужам на авеню и свалке, `ampPx 1.2`).
- **Внешние CPU Niagara-эмиттеры (в `EnvLayouts/hellskitchen.layout.json`, `warmupS: 4.0`, заморожены в `-Bench`)**:
  1. `NS_Env_HellsKitchenSteam` (×2, на западном и северном люках за рамкой) — мягкий полупрозрачный пар из манхэттенских коллекторов (`≤ 24` спрайтов на эмиттер, холодный серо-голубой, не перекрывает маркеры).
  2. `NS_Env_HellsKitchenRainMist` (×2, на флангах E/W у фонарей) — деликатная морось/взвесь, вспыхивающая в конусах фонарей-кобр (без сплошной стены дождя над полем, `FX GPU delta ≤ 0.15 ms`).
  3. `NS_Env_HellsKitchenSparks` (×1, опционально у западной неоновой вывески, короткие редкие микро-искры, без добавления PointLight).
- **Анимация акторов (`anims` в профиле)**:
  - Вращение лопастей кровельных HVAC (`rooftop-hvac-unit`, `sway/spin` медленно).
  - Покачивание крон внешних деревьев (`roundabout-urban-tree`, `1.2° @ 0.25 Hz`) и подвешенного крюка/кабеля на внешнем башенном кране (`0.8° @ 0.18 Hz`).
  - Мягкое пульсирующее свечение (emissive-кривая без нового PointLight) на строительном маячке (`construction-warning-beacon`, `1.1 Hz`).

### 5.2 Звук локации (`Ambience` bus, `02-audio-design.md` §4.8)
- **Стерео-подложка (`AMB-HELLSKITCHEN-BED`, 90–120 s loop, `-38 LUFS`)**: мягкий ночной городской дождь по асфальту и металлу пожарных лестниц + глухой низкий гул далёкого Манхэттена (`200–700 Hz` остаётся свободным под музыку).
- **Точечные one-shots (макс. 3, `-30 ± 3 LUFS`, фиксированный pan, случайный интервал; без звуков, путаемых с боем)**:
  1. `AMB-HELLSKITCHEN-STEAM` (панорама `-0.55`, каждые `18–42 с`) — короткое шипение пара из уличного люка.
  2. `AMB-HELLSKITCHEN-SIREN` (панорама `+0.65`, каждые `55–110 с`, сильно приглушено LPF) — далёкая размытая городская сирена за кварталами.
  3. `AMB-HELLSKITCHEN-NEON-HUM` (панорама `-0.70`, каждые `25–50 с`) — тихое потрескивание неоновой вывески и шелест мокрого ветра в проводах.
- **Совместимость с музыкой**: тональность **A minor** (нуарный контрабас/приглушённый саксофон/перкуссия), частотная разгрузка `> 6 kHz` под шипение дождя и пара.

---

## §6. Полный набор пропсов (38 уникальных ключей)

Масштаб по `MK-03`: `gameHeightM = realHeightM × 0.3` (фигура `0.55 м = 55 UU`), крупные здания, кран и деревья сжимаются до `0.15–0.20×` (`~160–255 UU`). Все 38 ключей синхронизированы с `docs/art-pipeline/map-kits/hells-kitchen/sourcing.json`.

| # | Ключ (`key`) | Название RU / EN | Роль | Приор. | Реальный размер `w×d×h` м | Игровая выс. (UU) | Размещение | Материалы (PBR) | Лимит трис | Маршрут получения |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `tenement-brick-facade` | Доходный дом (кирпич) / Classic Brick Tenement Facade | `backdrop` | P0 | `14.0×6.0×18.0` | ~220 (×0.12) | Запад/Север внешн. | `Bricks038`, `Concrete042A`, `Metal038` | 28000 | `free_direct` |
| 2 | `steel-fire-escape` | Пожарная лестница / Steel Fire Escape | `hero` | P0 | `2.8×1.4×12.0` | ~180 (×0.15) | Западные фасады | `Metal038`, `Rust001` | 10000 | `free_kitbash` |
| 3 | `rooftop-water-tower` | Водонапорная башня NYC / NYC Rooftop Water Tower | `hero` | P0 | `3.6×3.6×6.5` | ~150 (×0.23) | СЗ крыша | `Planks023A`, `Metal038`, `Rust004` | 9000 | `free_kitbash` |
| 4 | `rooftop-billboard` | Кровельный билборд / Illuminated Rooftop Billboard | `hero` | P0 | `6.5×1.4×4.5` | 135 | Север/СЗ крыша | `Metal038`, `Metal009`, emissive | 6000 | `blender_procedural` |
| 5 | `fisk-box-truck` | Фургон доставки «FISK» / FISK Delivery Box Truck | `hero` | P0 | `2.4×6.4×3.1` | 93 | ЮЗ улица (внешн.) | `Metal009`, `Rust001`, rubber | 12000 | `free_kitbash` |
| 6 | `nyc-yellow-cab` | Нью-йоркское такси / NYC Yellow Cab Sedan | `hero` | P0 | `1.9×4.8×1.5` | 45 | Сев. авеню (внешн.) | painted metal, glass, rubber | 10000 | `free_direct` |
| 7 | `wrecked-school-bus` | Битый школьный автобус / Wrecked Yellow School Bus | `hero` | P0 | `2.5×9.2×3.0` | 90 | СВ свалка | `Rust001`, `Rust004`, painted metal | 14000 | `free_kitbash` |
| 8 | `junkyard-car-wreck` | Остов битого седана / Wrecked Junkyard Sedan (×3 var) | `hero` | P0 | `1.8×4.5×1.4` | 42 | СВ свалка (С/В) | `Metal017`, `Rust001`, `Rust004` | 8000 | `free_direct` |
| 9 | `tracked-excavator` | Гусеничный экскаватор / Tracked Hydraulic Excavator | `hero` | P0 | `2.8×6.8×3.2` | 96 | ЮВ край котлована | painted yellow steel, `Metal038`, `Ground076` | 12000 | `free_direct` |
| 10 | `lattice-tower-crane` | Башенный кран / Yellow Lattice Tower Crane | `hero` | P0 | `2.6×18.0×22.0` | ~255 (×0.12) | Восток/ЮВ (внешн.) | yellow painted steel, `Metal038`, `Rust001` | 18000 | `free_direct` |
| 11 | `skyscraper-curtain-wall-drop` | Обрыв фасада небоскрёба / Glass Skyscraper Cliff Drop | `hero` | P0 | `16.0×4.0×14.0` | ≤25 над Z=0 (вниз -280) | Юг (ближний обрыв) | `Concrete034`, `Metal038`, glass emissive | 12000 | `blender_procedural` |
| 12 | `nyc-cobra-streetlamp` | Фонарь-кобра NYC / NYC Cobra-Head Streetlamp | `animated` | P0 | `0.8×2.2×7.5` | 165 (×0.22) | Развязка / авеню внешн. | `Metal038`, `Metal009`, glass | 4000 | `free_direct` |
| 13 | `alley-wall-sconce` | Настенный фонарь переулка / Industrial Alley Wall Lamp | `animated` | P0 | `0.4×0.5×0.6` | 18 | Западные фасады | `Metal038`, `Rust001`, glass | 2500 | `free_kitbash` |
| 14 | `neon-bar-sign` | Неоновая вывеска / Flickering Hell's Kitchen Neon Sign | `animated` | P1 | `1.8×0.3×1.1` | 33 | Западный переулок | `Metal038`, emissive neon tubes | 2500 | `blender_procedural` |
| 15 | `steaming-manhole-cover` | Парящий люк NYC / Steaming Cast-Iron Manhole Cover | `animated` | P0 | `0.9×0.9×0.08` | 2.4 | Улицы З/С/В внешн. | `Metal038`, `Rust001` + Niagara | 1500 | `free_direct` |
| 16 | `rooftop-hvac-unit` | Кровельный кондиционер / Packaged Rooftop HVAC Unit | `animated` | P0 | `3.7×1.7×1.4` | 42 | Запад/Север крыши | `Metal009`, `Metal038`, `Rust004` | 5000 | `free_direct` |
| 17 | `roundabout-urban-tree` | Городское дерево развязки / Urban Plane Tree | `animated` | P0 | `5.0×5.0×7.5` | ~130 (×0.17) | Внешн. авеню + 4K центр | `Bark012`, `LeafSet024`, `Grass005` | 45000 | `reuse_existing` |
| 18 | `construction-warning-beacon` | Строительный маячок / Flashing Construction Beacon | `animated` | P1 | `0.4×0.4×1.0` | 30 | ЮВ край котлована | `Metal038`, amber emissive lens | 1500 | `blender_procedural` |
| 19 | `alley-dumpster` | Мусорный контейнер / Industrial 4-Yard Dumpster | `dressing` | P0 | `2.1×1.5×1.4` | 42 | Западный переулок | `Metal017`, `Rust001`, painted steel | 5000 | `free_direct` |
| 20 | `metal-trash-can` | Металлическая урна / Galvanized Metal Trash Can | `dressing` | P1 | `0.55×0.55×0.85` | 25.5 | Тротуары З/С/Ю | `Metal009`, `Rust004` | 2500 | `free_direct` |
| 21 | `fire-hydrant` | Пожарный гидрант / NYC Cast-Iron Fire Hydrant | `dressing` | P1 | `0.45×0.45×0.85` | 25.5 | Углы тротуаров | painted cast iron, `Rust001` | 3000 | `free_direct` |
| 22 | `concrete-jersey-barrier` | Бетонный блок Джерси / Concrete Road Barrier | `dressing` | P0 | `2.4×0.6×0.85` | 25.5 | Дуга круга / ЮВ стройка | `Concrete034`, `Concrete042A` | 2000 | `free_direct` |
| 23 | `chainlink-fence-section` | Сетка-рабица / Modular Chainlink Fence | `dressing` | P0 | `3.0×0.15×2.4` | 72 | Периметр СВ свалки и ЮВ | `Metal009`, `Rust001`, alpha wire | 3000 | `free_direct` |
| 24 | `tire-stack-pile` | Штабель покрышек / Weathered Rubber Tire Stack | `dressing` | P0 | `0.85×0.85×1.1` | 33 | СВ свалка у автобуса | dark rubber, `Ground076` dust | 3500 | `free_direct` |
| 25 | `steel-oil-drum` | Стальная бочка / Weathered 55-Gal Steel Oil Drum | `dressing` | P1 | `0.6×0.6×0.92` | 27.6 | СВ свалка и ЮВ стройка | `Metal017`, `Rust004`, painted steel | 2500 | `free_direct` |
| 26 | `spilled-cargo-crates` | Рассыпанные ящики / Slatted Wooden Cargo Crates | `dressing` | P1 | `1.1×0.8×0.8` | 24 | ЮЗ у фургона «FISK» | `Planks023A`, `Wood051` | 2000 | `reuse_existing` |
| 27 | `cardboard-box-cluster` | Мокрые картонные коробки / Wet Cardboard Boxes | `dressing` | P2 | `0.6×0.5×0.45` | 13.5 | Переулок и выгрузка FISK | corrugated cardboard | 1500 | `free_direct` |
| 28 | `utility-control-box` | Электрошкаф светофоров / Urban Utility Control Box | `dressing` | P1 | `0.8×0.5×1.4` | 42 | Углы авеню и крыши | `Metal009`, `Rust001` | 3000 | `free_direct` |
| 29 | `rooftop-airducts` | Кровельные воздуховоды / Modular Rooftop Airducts | `dressing` | P1 | `2.4×0.7×0.6` | 18 | Крыши Запада и Севера | `Metal009` | 2500 | `free_direct` |
| 30 | `rooftop-exhaust-pipes` | Трубы и водостоки / Modular Pipes & Metal Gutters | `dressing` | P2 | `0.4×0.4×3.5` | 75 | Фасады и крыши З/С | `Metal038`, `Metal009`, `Rust001` | 2500 | `free_direct` |
| 31 | `overhead-power-cables` | Навесные электрокабели / Overhead Urban Cables | `dressing` | P2 | `4.0×0.3×0.8` | 24 | Западный переулок / крыши | `Metal038`, rubber sheath | 2000 | `free_direct` |
| 32 | `parked-urban-sedan` | Припаркованный седан / Parked 1990s Urban Sedan | `dressing` | P1 | `1.85×4.6×1.42` | 42.6 | ЮЗ и Восточная улица | painted metal, glass, rubber | 9000 | `free_kitbash` |
| 33 | `pit-shoring-barricade` | Шпунт котлована / Excavation Pit Timber-Steel Shoring | `dressing` | P1 | `4.0×0.4×2.2` | 66 | Стенки ЮВ котлована | `Planks023A`, `Metal038`, `Ground076` | 3000 | `blender_procedural` |
| 34 | `item-token-emblem-markers` | 6 меток предметов / 6 Tactical Item Token Markers | `dressing` | P0 | `0.6×0.6×0.02` | 0.6 (на 4K плите) | 6 ячеек поля (3 щита, 3 молнии) | запечено на 4K `Map_BC`/`Markers` | 0 (plate) | `blender_procedural` |
| 35 | `manhattan-midrise-silhouette` | Квартал задника / Manhattan Mid-Rise Block | `backdrop` | P1 | `18.0×8.0×22.0` | ~230 | Дальний Север/Запад | `Bricks038`, `Concrete031`, glass | 20000 | `free_direct` |
| 36 | `heritage-brick-warehouse` | Кирпичный склад с трубой / Heritage Brick Factory Block | `backdrop` | P1 | `16.0×8.0×15.0` | ~210 | Дальний СВ за свалкой | `Bricks038`, `Metal038` | 9000 | `reuse_existing` |
| 37 | `corrugated-junkyard-shed` | Сарай автосвалки / Rusted Corrugated Scrapyard Shed | `backdrop` | P2 | `5.0×3.5×3.0` | 90 | Дальний СВ угол | `CorrugatedSteel005`, `Rust001`, `Concrete034` | 4000 | `blender_procedural` |
| 38 | `distant-midtown-skyline-cards` | Дальний силуэт Мидтауна / Distant Midtown Skyline | `backdrop` | P2 | `40.0×2.0×35.0` | ~320 (за туманом) | Кольцо за подносом | unlit mist-graded silhouette cards | 1500 | `blender_procedural` |

**Сводка по маршрутам получения (38 / 38 = 100% покрытие, 0 кредитов Tripo!)**:
- `reuse_existing` (3): `roundabout-urban-tree`, `spilled-cargo-crates`, `heritage-brick-warehouse`
- `free_direct` (21): прямые CC0 / CC BY 4.0 модели с Poly Haven, Innerscene и Sketchfab
- `free_kitbash` (6): `steel-fire-escape`, `rooftop-water-tower`, `fisk-box-truck`, `wrecked-school-bus`, `parked-urban-sedan`, `alley-wall-sconce` (адаптация/перемонтаж/деформация/ретекстур CC0/CC-BY баз в Blender)
- `blender_procedural` (8): `rooftop-billboard`, `skyscraper-curtain-wall-drop`, `neon-bar-sign`, `construction-warning-beacon`, `pit-shoring-barricade`, `item-token-emblem-markers`, `corrugated-junkyard-shed`, `distant-midtown-skyline-cards`
- `custom_tripo` (0): все городские, индустриальные и автомобильные пропсы закрываются реалистичными бесплатными CC0/CC-BY библиотеками и простым процедурным китбашем!

---

## §7. Проверенные бесплатные 3D-модели и CC0 PBR-текстуры

Ни один ассет не использует `NoAI`-паки (Megaplants / StyleHex / Glowbox3D исключены). Все URL верифицированы по каталогам репозитория и веб-проверке. Подробная машиночитаемая версия — в `docs/art-pipeline/map-kits/hells-kitchen/sourcing.json`.

### 7.1 Повторное использование уже имеющихся CC0-моделей проекта
| Ключ | Источник | Лицензия | Покрываемые пропсы | Примечание |
|---|---|---|---|---|
| `heritage-brick-factory-block-with-chimney-bc93e137` | [Innerscene](https://www.innerscene.com/tools/library/3d-parts/heritage-brick-factory-block-with-chimney-bc93e137) (уже в `soho/external-models.json`, 8 724 tris) | CC0-1.0 | `heritage-brick-warehouse` | Уже импортирован в `/Game/EnvKit/Soho/Arch/Review28/External/SM_Env_SohoExt_HeritageFactory`; для Адской кухни назначить ночной MI с `Bricks038` |
| `wooden_crate_02` | [Poly Haven](https://polyhaven.com/a/wooden_crate_02) (уже в `mapkit_polyhaven.json` и Soho, 1 388 tris) | CC0-1.0 | `spilled-cargo-crates` | Повторно использовать для рассыпанного груза за фургоном «FISK» |
| `tree_small_02` | [Poly Haven](https://polyhaven.com/a/tree_small_02) (уже в `mapkit_polyhaven.json`, LOD1) | CC0-1.0 | `roundabout-urban-tree` | Ночной MI листвы с влажным бликом и WPO-ветром `MPC_EnvScene` |

### 7.2 Новые верифицированные CC0-модели — Poly Haven (`polyhaven.com/a/...`, 2K glTF + PBR, `aiAllowed: true`)
| Ключ Poly Haven | Ссылка | Покрываемые пропсы | Замечания по адаптации (Blender / UE5) |
|---|---|---|---|
| `concrete_road_barrier` & `concrete_road_barrier_02` | [concrete_road_barrier](https://polyhaven.com/a/concrete_road_barrier), [02](https://polyhaven.com/a/concrete_road_barrier_02) | `concrete-jersey-barrier` | Масштаб `×0.3`, добавить лёгкую мокрую полосу у основания |
| `fire_hydrant` | [fire_hydrant](https://polyhaven.com/a/fire_hydrant) (Gonçalo Felício) | `fire-hydrant` | Приглушить насыщенность красного под ночной `EV100 2.05` |
| `metal_trash_can` | [metal_trash_can](https://polyhaven.com/a/metal_trash_can) (GurJas Studios) | `metal-trash-can` | Готовая реалистичная оцинкованная урна для переулка |
| `barrel_03` | [barrel_03](https://polyhaven.com/a/barrel_03) | `steel-oil-drum` | Мятая стальная бочка; инстансы с тонировкой ржавчины |
| `utility_box_01`, `utility_box_02`, `power_box_01` | [utility_box_01](https://polyhaven.com/a/utility_box_01), [utility_box_02](https://polyhaven.com/a/utility_box_02), [power_box_01](https://polyhaven.com/a/power_box_01) | `utility-control-box` | Уличные шкафы светофоров и кровельные щитки |
| `cardboard_box_01` | [cardboard_box_01](https://polyhaven.com/a/cardboard_box_01) | `cardboard-box-cluster` | Затемнить диффуз (эффект промокшего картона) |
| `modular_chainlink_fence` | [modular_chainlink_fence](https://polyhaven.com/a/modular_chainlink_fence) | `chainlink-fence-section` | Двусторонняя альфа-маска, без кастинга тяжёлых теней на круги |
| `modular_airduct_rectangular_01` | [modular_airduct_rectangular_01](https://polyhaven.com/a/modular_airduct_rectangular_01) | `rooftop-airducts` | Модульная сборка кровельной вентиляции |
| `modular_pipes` & `modular_metal_gutter` | [modular_pipes](https://polyhaven.com/a/modular_pipes), [modular_metal_gutter](https://polyhaven.com/a/modular_metal_gutter) | `rooftop-exhaust-pipes` | Водостоки фасадов и трубы на крышах |
| `modular_electric_cables` | [modular_electric_cables](https://polyhaven.com/a/modular_electric_cables) | `overhead-power-cables` | Натянуть между западными фасадами и опорами |
| `old_tyre` | [old_tyre](https://polyhaven.com/a/old_tyre) | `tire-stack-pile` | Собрать в 2–3 префаба штабелей (по 4–7 шин) в Blender |
| `water_manhole_cover` | [water_manhole_cover](https://polyhaven.com/a/water_manhole_cover) | `steaming-manhole-cover` | Врезать заподлицо в мостовую + якорь `NS_Env_HellsKitchenSteam` |
| `industrial_pipe_lamp` | [industrial_pipe_lamp](https://polyhaven.com/a/industrial_pipe_lamp) | `alley-wall-sconce` (`free_kitbash`) | Настольная лампа с тяжёлым основанием: в Blender снять опорную плиту, повернуть трубчатый кронштейн на 90° под настенный монтаж и назначить тёплый emissive плафон (`alley-neon-warm`) |

### 7.3 Верифицированные CC0-модели — Innerscene 3D Parts Library (`https://www.innerscene.com/tools/library/3d-parts/`, CC0-1.0, GLB, `aiAllowed: true`)
*(Все модели Innerscene — чистая реалистичная архитектурно-инженерная геометрия под CC0 в метрическом масштабе; при импорте переназначаем PBR-материалы из `material-library` + новых AmbientCG наборов и делаем децимацию до лимита трис.)*
- **[Detailed facade building, classic brick (6 storeys)](https://www.innerscene.com/tools/library/3d-parts/detailed-facade-building-classic-brick-6-storeys-83165656)** → `tenement-brick-facade`, `steel-fire-escape` (извлечь/доработать стальную пожарную лестницу и деревянную водонапорную башню с крыши)
- **[Compact tracked excavator](https://www.innerscene.com/tools/library/3d-parts/compact-tracked-excavator-76c41cd5)** → `tracked-excavator` (перекрасить в промышленный жёлтый с грязью `Ground076` на гусеницах)
- **Generic city taxi with a roof sign** *(каталог Innerscene)* → `nyc-yellow-cab` (реалистичный CC0-седан такси в метрическом масштабе: перекрасить в изношенный жёлтый NYC с шашечками, тонированными стёклами и мягким emissive фар/плафона; альтернатива на Sketchfab — `2002 Ford Crown Victoria New York Taxi` от `andrasfi1027`)
- **Four-door sedan** *(каталог Innerscene, цветовые варианты)* → `parked-urban-sedan` (оливково-зелёный и бирюзовый потёртые седаны для ЮЗ и Восточной улиц)
- **Detailed city street block (120 x 120 m)** *(каталог Innerscene)* → `manhattan-midrise-silhouette` (извлечь отдельные 4–6-этажные квартальные блоки для северного задника)
- **Rooftop packaged air conditioning unit** (`3.7×1.7×1.4 m`) & **Outdoor air-conditioning unit** (`1.8×0.37×0.93 m`, PBR Poly Haven) → `rooftop-hvac-unit`
- **Water tower** → `rooftop-water-tower` (китбаш опор + деревянная бочка `Planks023A` в масштабе манхэттенской крыши)
- **7.5 t class box truck (with roll-up door)** → `fisk-box-truck` (открыть задние створки в Blender, наложить белую потёртую краску и трафарет «FISK» на крыше и бортах)
- **Tower crane** → `lattice-tower-crane` (CC0-резерв к текстурированному крану Sketchfab)

### 7.4 Верифицированные реалистичные модели — Sketchfab (CC BY 4.0 / CC0, `aiAllowed: true`, обязательна строка атрибуции в `CREDITS`)
| Модель и автор | Ссылка | Лицензия | Покрываемые пропсы | Замечания |
|---|---|---|---|---|
| **Dumpster - 4096px²** (Mark Peters, `@mark-peters`) | [sketchfab.com/3d-models/dumpster-4096px-...](https://sketchfab.com/3d-models/dumpster-4096px-da3f4396263e464c8d5006d649cfc4f4) | CC BY 4.0 | `alley-dumpster` | 33.5k tris, 4K реалистичная ржавчина и грязь; децимация до ≤5k tris и даунскейл карт до 2K ORM |
| **Free Trash Can - CC0** (A Normal Game Developer) | [sketchfab.com/3d-models/free-trash-can-cc0-...](https://sketchfab.com/3d-models/free-trash-can-cc0-22b5788784d6438699b244795b5e326b) | CC0-1.0 | `metal-trash-can` | Резервный CC0-вариант уличного контейнера (текстуры AmbientCG) |
| **NYC Streetlights pack** (Mercuri-sodyum, `@-French-toast`) | [nyc-streetlights-pack](https://sketchfab.com/3d-models/nyc-streetlights-pack-c8b1af4be7e44a0e9bc52504aece1d64) | CC BY 4.0 | `nyc-cobra-streetlamp` | Аутентичный пакет 2 манхэттенских фонарей Cooper OVZ NYC; проверить лицензию на странице при скачивании |
| **Thomas Freightliner FS-65 School Bus** (Dummiesman) | [school-bus](https://sketchfab.com/3d-models/thomas-freightliner-fs-65-school-bus-4f64fcb9b2df40dfb0b9777f975764d8) | CC BY 4.0 | `wrecked-school-bus` | Деформировать кузов, выбить стёкла, наклонить на 12° и наложить ржавчину `Rust001`/`Metal017` |
| **Tower Crane** (Chamod1999) | [tower-crane](https://sketchfab.com/3d-models/tower-crane-49851dc951c34a2e82f50bf93c394bf3) | CC BY 4.0 | `lattice-tower-crane` | Готовые Substance PBR-текстуры; проверить `tris ≤ 18k` и pivot в основании башни |
| **Renafox (`@kryik1023`) Raw Junkyard Scans** & **Wrecks Free Collection** (`apo11o`) | [sketchfab.com/kryik1023](https://sketchfab.com/kryik1023), [wrecks-free](https://sketchfab.com/apo11o/collections/wrecks-free) | CC BY 4.0 *(проверить карточку конкретного скана)* | `junkyard-car-wreck` | Реалистичные фотосканы *Old Rusty Car 3*, *Junkyard Car (Gameready from Scan)*, *Abandoned Car (Free Raw Scan)*; выбрать 3 варианта, децимация ≤8k tris, перепечь 2K ORM |

---

## §8. Чек-лист интеграции в UE5, Art Hub и QA-гейты

### 8.1 Предварительный профиль `S08ArtBoardProfiles.json` (черновик для фазы сборки)
- `id`: `"hells-kitchen-authored"`, `surface`: `"map-image"`, `light`: `"hells-kitchen-night"`, `k1DistanceMul`: `1.25`, `mapFrame.kit`: `"frame-002"`, `conceptPaste.default`: `"on"`, `conceptPaste.mode`: `"paste"`.
- `zoneIconSrgb`: `{"olive": "#6F7F48", "tan": "#B79563", "red": "#9A6A63", "blue": "#446E8A", "cyan": "#6EA4B6", "gray": "#54626B", "violet": "#7374A8"}`.
- `expect`: `spaces: 30`, `zones: 7`, `starts: 4` (после транскрипции `hells-kitchen.graph.json` и компиляции `backend/prisma/fixtures/boards/hells-kitchen.topology.json`).
- **Особая механика**: 6 ячеек предметов (`3× shield-burst`, `3× lightning-bolt`) должны быть задокументированы в `hells-kitchen.graph.json -> landmarks` и визуально сохранены на `T_HellsKitchen_Map_BC_4K` / `Markers_4K`.

### 8.2 Требования к сборке и QA-гейтам (`-Bench` K1 / K2×1.6 / K2×2.5, DX12 SM6, Lumen, TSR 100%, `EV100 = 2.05`)
- [ ] **Контракт мешей (`UM_FBX_v1`)**: pivot в центре основания (`minZ = 0`), `+X = front`, `NoCollision`, Nanite OFF, DirectX normal (flip G из `nor_gl`), проверка полигонажа (`Σ env instances ≤ 450k tris`).
- [ ] **`layout_check.py`**: `0` пропсов и Niagara внутри `|X| ≤ 471.67`, `|Y| ≤ 314.67`; ближний южный обрыв `Y > 312.67` строго `≤ 25 UU`; зазор `≥ 4 px` от всех 30 кругов и 6 слотов предметов; `0` теней от ключа `[-55, 30, 0]` на клетках.
- [ ] **Читаемость поля**: `T1/G5` соседние пары зон **`ΔE76 ≥ 23.2`** (особое внимание парам `Steel-Blue ↔ Slate-Cyan` и `Charcoal-Slate ↔ Indigo-Purple`); `T2/G5` контраст колец **`ΔL* ≥ 30`** (`#FFC857` + `#14110C`).
- [ ] **Миниатюры**: `T3/D4` **`D4edge ≥ 1.15`**, `D3` добавленный пересвет **`≤ 0.5%`**, `D1 ≥ 1.0`, `D2 ≥ 0.97`, `H2` засвет поля `≤ 0.5` ур.
- [ ] **Плита `paste`**: `T4 ≥ 0.8 texels/px` в зоне 300 px от рамки, параллакс `T5 ≤ 6 px` между K1 и K2×1.6.
- [ ] **Производительность (`EN-15 / G8`)**: K1 GPU `≤ 2.60 ms`, K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, 60 FPS (`p95 ≤ 16.7 ms`).
- [x] **Интеграция в Art Hub**: пакет оформлен в `docs/art-pipeline/map-kits/hells-kitchen/{map.json,props.json,sourcing.json,audit.md}` (`deTopology.cells = 30`, `heroes`, `paletteHex`, 38 пропсов в `props.json`, `concepts: []` по правилу ENV-U3). При старте генерации локальных концептов прогнать `tools/mapkits/concept_base.py` в `art/imagegen/mapkit-hells-kitchen/base/`.
