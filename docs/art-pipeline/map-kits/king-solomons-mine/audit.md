# Аудит карты и производственный план: Копи царя Соломона (King Solomon's Mine)

- **Слаг / Map ID:** `king-solomons-mine`
- **Набор / Герои:** *Houdini vs. The Genie* — Harry Houdini, The Genie
- **Дата аудита:** 2026-12-04
- **Эталон качества:** Мармореаль (`ENV-U16` / `GD-058`, `bench-K1-1920x1080.jpg`)
- **Референс официальной доски (Docker / Supabase, в git не коммитится по ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/m05jiTT66JWG0Zjtoxvz8.webp` (`1337×742 px` — компактная 2-игроковая дуэльная плита!)
- **Связанные файлы:** [map.json](map.json) · [props.json](props.json) · [sourcing.json](sourcing.json)

---

## §1. Аудит локации, эскиза и игровых механик (Location, Sketch & Secret Passages Audit)

### 1.1 Визуальное чтение официального эскиза (`king-solomons-mine.webp`, `1337×742 px`)

Официальная иллюстрация Копей царя Соломона (*Houdini vs. The Genie*) — **атмосферная компактная подземная пещера-сокровищница с золотыми копями и затопленным изумрудным гротом**, объединяющая эстетику древнего ближневосточного храма и приключенческой экспедиции начала XX века:

1. **Северный храмовый портал и залитый солнцем верхний ярус (`yellow` `#DEC492` — 6 сплит-клеток):** строго по центру северной стены врезан **монументальный резной каменный портал царя Соломона** с бронзовыми панелями, откуда внутрь подземелья падает тёплый золотой сноп света (лучистая текстура в верхних половинках всех шести `yellow`-клеток от СЗ до СВ).
2. **Северо-западная золотая сокровищница (`gold` `#AE7E3A` — 6 клеток: 4 чистых + 1 тройная `gold/yellow/red` + 1 сплит `gold/brown`):** пещерный зал, усыпанный горами золотых монет, с каменными нишами и **Узлом 1 Тайного хода** (две плашки с замочной скважиной у верхних левых клеток, уходящих в расщелину СЗ стены).
3. **Центральный багровый храмовый зал и каменный круглый алтарь (`red` `#7A2032` — 7 клеток, включая центральный остров-алтарь `red/blue`):** тёмно-вишнёвые мозаичные/ковровые плиты с золотым орнаментом, ведущие к главному архитектурному фокусу поля — **круглому ступенчатому каменному алтарю-острову** над бездонной чёрной пропастью (вниз от алтаря на юг ведёт короткая каменная лестница).
4. **Северо-восточная шахта (`gray` `#66635F` — 6 клеток, Старт `2` на крайней верхней правой клетке `yellow/gray`):** в крайнем СВ углу видна **тяжёлая деревянная крепь входа в шахтный тоннель** (`mine-timber-shaft-portal`), растрескавшийся серый известняк, обломки досок и рудный инвентарь.
5. **Юго-западный лагерь и обрыв (`brown` `#42291A` — 6 клеток, Старт `1` в нижней левой чистой клетке `brown`):** тёмная утоптанная земляная порода пещеры, **Узел 3 Тайного хода** вдоль крайней западной скалы (две замочные скважины между `gold/brown` и нижней `brown`), сломанный сундук на западе и **деревянно-верёвочный мостик** через бездонную чёрную расселину к южно-центральной клетке `brown/blue`. В ЮЗ углу поля расположен логотип «UNMATCHED | KING SOLOMON'S MINE» (подлежит ретуши в `T_KingSolomonsMine_Map_BC_4K`).
6. **Южный каменный переход над бездной (`blue` `#4D6071` — 10 клеток, преимущественно сплиты и чистые мостовые плиты на юге):** тёмные сланцево-синие каменные уступы и мосты, висящие над абсолютно чёрной подземной расселиной (`#161414`).
7. **Юго-восточный затопленный изумрудный грот (`green` `#6F8B79` — 5 клеток, все кроме крайней ЮВ — сплиты `gray/green` и `blue/green`):** неглубокое бирюзово-изумрудное подземное озеро с мягкой рябью, карстовыми камнями, **вторым деревянным мостиком** на востоке и **Узлом 2 Тайного хода** через центрально-восточный скальный кряж (связывает чистую клетку `red` и сплит `blue/green`).

### 1.2 Каталожная топология и официальная механика **Secret Passages (Тайные ходы)**

| Параметр | Значение |
|---|---|
| Игровая плита и масштаб | **Компактная 2p-доска** `1337×742 px` × `2/3 UU/px` = **`891.333 × 494.667 UU`** *(на `82.67 UU` ниже по оси `Y`, чем стандартные `1337×866 px`!)* |
| Клетки / зоны / старты | **29 клеток**, **7 зон** (`blue`, `brown`, `gold`, `gray`, `green`, `red`, `yellow`), **2 старта** (`1` ЮЗ `brown`, `2` СВ `yellow/gray`), **6 клеток с тайными ходами** (3 каменных лаза с замочной скважиной) |
| Статус топологии UE5 | `hasTopologyFixture: false` — требуется оцифровка `king-solomons-mine.topology.json` (29 клеток, граф смежности + `secretPassageSpaces: [6 IDs]`) |

> **Официальные правила *Unmatched: Houdini vs. The Genie* — Secret Passages (Тайные ходы):**
> 1. **Свободное перемещение между всеми 6 клетками:** боец может переместиться с **любой** клетки со значком замочной скважины (Secret Passage) на **любую другую** клетку с таким же значком за **1 единицу движения** (это единая сеть подземных ходов, а не изолированные пары!).
> 2. **Ограничение для крупных бойцов:** крупные бойцы (*Large fighters*, занимающие 2 клетки) **не могут** пользоваться тайными ходами.
> 3. **НЕ считаются смежными (Not Adjacent):** клетки, соединённые только тайным ходом, **не являются смежными** ни для рукопашных атак, ни для каких-либо иных эффектов карт и способностей (кроме самого маневра за 1 движение).
>
> **Критическое требование к 4K-плите и `GameMask_4K`:** все **6 бело-серых медальонов замочной скважины** (`keyhole badges`) и каменные указатели входа в расщелину ОБЯЗАНЫ входить в `T_KingSolomonsMine_Map_GameMask_4K` (+6 px гало) с чётким контрастом, чтобы в пещерных тенях игроки мгновенно считывали все 6 узлов сети.

---

## §2. Пространственная анатомия и диорама (Spatial & Diorama Anatomy)

### 2.1 Слои сцены и габариты компактной 2p-плиты (`1337×742 px`)

| Слой | Координаты / габариты UE5 | Правила и реализация |
|---|---|---|
| **Игровая 4K-плита (`map-image`)** | **`891.333 × 494.667 UU`** (`1337×742 px` × `2/3 UU/px`), `\|X\| ≤ 445.667`, `\|Y\| ≤ 247.333`, `Z = -0.5 UU`; подставка `Ø 40 UU`, кольцо `Ø 57 UU` | `T_KingSolomonsMine_Map_BC_4K` (`4096×4096` sRGB, логотип «UNMATCHED KING SOLOMON'S MINE» в ЮЗ углу ретуширован + цветовая калибровка `blue`/`gray`/`green`), `GameMask_4K` (все 29 кругов + 6 значков Secret Passage), `GameSDF_4K`, `SpaceID_4K`. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур **`\|X\| ≤ 469.667`, `\|Y\| ≤ 271.333`** | 20 модулей тёмного дерева (`M_MapFrameWood`, `valueScaleSrgb 0.65`, `saturation 0.72`) + клёпаные стальные уголки (`MI_MapFrame002_Iron`). Визуально читается как тяжёлый шахтно-экспедиционный стол-рама. |
| **Поднос `T2` и расширенные полки** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU`, `top Z = -3 UU` | Из-за компактной высоты `742 px` полки шире по `Y`: **Север (`-Y`) = `243.67 UU`** (`-271.33 → -515`), **Юг (`+Y`) = `153.67 UU`** (`+271.33 → +425`), **Запад / Восток (`±X`) = `310.33 UU`**. |

### 2.2 Композиция четырёх сторон периметра (плотность уровня Мармореаль)

1. **Северный фланг (`Y = -274..-515`, щедрая глубина `243.67 UU`, высокий силуэт `160–195 UU`):**
   - *Центр (Храм царя Соломона):* монументальный резной песчаниково-бронзовый портал `solomon-temple-portal` в центре (`X = 0, Y = -410`), фланкированный парой кованых храмовых жаровен `iron-cavern-fire-brazier`, ветхими багрово-золотыми штандартами `crimson-solomon-banner-drape`, полуразрушенными древними колоннами `carved-temple-pillar-ruins` и пыльными терракотовыми амфорами `ancient-terracotta-urns` в скальных нишах; сквозь свод сверху падает тёплый золотой столб света (`solomon-portal-sunbeam`).
   - *Северо-запад (Золотая сокровищница):* скальные стены `subterranean-cavern-rock-walls` с блестящими самородными жилами `gold-ore-vein-outcrop`, раскрытые сундуки с горами монет `solomons-treasure-chest-hoard`, царские золотые чаши/кубки/кинжалы `ancient-golden-chalice-relics`, резной каменный ларец-саркофаг `ancient-stone-coffer-sarcophagus`, знаковая чеканная **лампа Джинна** `genies-antique-brass-lamp`, россыпь золотых самородков `spilled-gold-nuggets-scatter`, настенный факел `iron-cavern-wall-torch` (`vault-torch-nw`) и потайная арка-лаз с замочной скважиной `secret-passage-keyhole-arch`.
   - *Северо-восток (Шахта начала XX века):* аутентичный креплёный брёвнами вход в тоннель `mine-timber-shaft-portal`, бревенчатые рамы штрека `cavern-timber-shoring-bents`, узкоколейные рельсы `narrow-gauge-mine-rails`, клёпаная ржавая вагонетка с золотой рудой `rusted-iron-minecart`, шахтная латунная лампа `vintage-brass-miner-lantern` (`shaft-lantern-ne`), ящик с динамитом и бочонком пороха `dynamite-and-blasting-crate`, шахтёрские кирки/лопаты `mining-pickaxe-and-spade`, приставные лестницы `mine-timber-ladders` и деревянная лебёдка-ворот `wooden-mine-hoist-winch`.
2. **Западный фланг (`X = -475..-780`, ширина `310.33 UU`):**
   - Продолжение штрека и лагерь Гарри Гудини: скальные выходы с золотыми жилами, бревенчатые крепи с клетчатыми светильниками `caged-mine-gallery-lamp`, вторая ветка узкоколейных рельсов и ручная тележка для руды `ore-hand-barrow-cart`, деревянные ящики и бочки `mine-supply-crates-and-barrels`, тяжёлые кованые цепи на скальных анкерах `heavy-iron-chasm-chains` (визуальный мотив мастера побегов Гудини!), потёртый кожаный экспедиционный чемодан 1910-х с часами, лупой и дневниками `houdini-expedition-trunk`, инструмент/маслёнка `miners-tools-and-oil-can`, ЮЗ настенный факел (`tunnel-torch-sw`), потайная арка `secret-passage-keyhole-arch`, дощатые мостки `wooden-plank-catwalk-shoring` и подвесной верёвочный мост `chasm-rope-suspension-bridge` над западным ответвлением пропасти.
3. **Восточный и юго-восточный фланг (`X = +475..+780`, ширина `310.33 UU`):**
   - На севере-востоке — продолжение шахтных рельсов, лебёдка и арка Тайного хода; к юго-востоку скалы расступаются в **затопленный изумрудный подземный грот** `subterranean-emerald-grotto-pool` с реалистичными карстовыми сталагмитами `stalactite-stalagmite-clusters` (музейный CC0-скан!), гроздьями гранёных полупрозрачных изумрудно-кварцевых кристаллов `emerald-mineral-crystal-cluster`, влажным пещерным мхом и корнями `cave-moss-and-damp-roots`, восточным верёвочным мостиком `chasm-rope-suspension-bridge` и холодным бирюзовым отсветом (`grotto-emerald-pool`).
4. **Южный фланг (`Y = +274..+425`, глубина `153.67 UU`, строгий потолок `≤ 25 UU` при `\|X\| < 469.67`):**
   - Низкопрофильная южная кромка карстового обрыва `south-chasm-abyss-drop` (максимальная высота **`≤ 22 UU`**!) со сломанными досками и сваями старого моста, отвесно обрывающаяся вниз в **бездонную чёрную пропасть (`Z = -3 → -280 UU`)** — ни один камень или столб не перекрывает передние клетки `blue`/`brown`/`green` на `K1..K2×2.5`. По дальним углам (`\|X\| > 475`) — низкие осыпи `cavern-rubble-and-boulders` (`≤ 18 UU`) и DBuffer-декали сырости `wet-cavern-seepage-decal`.

### 2.3 Режим задника (`paste` vs `lit3d`) и ограничения `layout_check.py`

- **Рекомендуемый режим:** **`paste` + 38 внешних 3D PBR-пропсов** (`T_KingSolomonsMine_ConceptPlateB 8064×4536` + `AnimMask RGBA`; `GPU K1 ≤ 2.60 ms`, `T4 ≥ 0.8`, `T5 ≤ 6 px`). **Резерв `lit3d`:** для глубокого параллакса северного храмового портала и изумрудного грота на `K2×1.6`.
- **Инварианты:** `0` пивотов и Niagara-эмиттеров внутри **`\|X\| ≤ 471.67, \|Y\| ≤ 273.33`** (строго под габариты `1337×742`!); вся ближняя южная полоса (`Y > 271.33, \|X\| < 469.67`) строго **`≤ 25 UU`**; зазор OBB от всех 29 кругов `≥ 4 px`.

---

## §3. Поверхности, палитра материалов и микро-сторителлинг (Surfaces & Materials)

### 3.1 Цветовая драматургия и контраст подземных материалов

Палитра держится на **драматическом контрасте холодной тёмной пещеры и драгоценных локальных акцентов**: угольно-базальтовые и сланцевые стены (`#161414`, `#4D6071`, `#66635F`), тёплая древесина шахтных крепей и кожа снаряжения Гудини (`#42291A`), царский багрец храма Соломона (`#7A2032`), тёплое самородное золото и луч северного портала (`#AE7E3A`, `#DEC492`) и прохладный изумрудно-бирюзовый отсвет подземного грота (`#6F8B79` → `#54D2B8`).

### 3.2 Повторно используемые CC0-материалы проекта (`material-library/sources.json`, 16 наборов)

| ID (`sources.json`) | Класс проекта | Применение в Копях Соломона | Шероховатость (`EV100 = 2.05`) |
|---|---|---|---|
| `Rock058` / `Gravel021` | `rough_rock` / `river_rock` | Обломки породы, подставка жаровни, балласт рельсов и галька грота | `0.62–0.86` / `0.22–0.44` |
| `Moss002` / `Bark012` | `moss_forest_floor` / `bark_logs` | Сырой изумрудный мох в ЮВ гроте; кора брёвен шахтных крепей и корней | `0.58–0.84` |
| `Planks023A` / `Wood051` | `deck_planks` / `wood` | Ящики динамита, доски моста, бочки, сундуки, черенки кирок, ворот | `0.52–0.74` |
| `Metal038` / `Metal009` / `Metal012` | `steel_blued` / `metal_forged` / `steel_polished` | Факелы, накладки замочных скважин, цепи, анкеры, клинки реликвий | `0.26–0.52` |
| `Metal042A` / `Metal048A` / `Metal008` | `gold_antique` / `brass` / `bronze` | Царские чаши и монеты, лампа Джинна и шахтные лампы, рельеф портала | `0.18–0.38` |
| `Leather030` / `Fabric030` / `Fabric061` | `leather_worn` / `wool_coarse` / `linen` | Чемодан и ремни Гудини, плетёные корзины, подкладка штандарта, карты | `0.58–0.88` |
| `water_ripple` | `water_ripple` | `T_Ground_WaterRipple_N` для тихой ряби ЮВ изумрудного озера | `0.04–0.12` |

### 3.3 Новые CC0 PBR-текстуры (15 наборов, 0 пересечений с `sources.json`)

| ID | Библиотека | Лицензия | Назначение |
|---|---|---|---|
| `rock_wall_04` / `rock_wall_08` | Poly Haven Textures | CC0-1.0 | Слоистые подземные скалы у северного портала и СВ выработки |
| `old_stone_wall_02` | Poly Haven Textures | CC0-1.0 | Древняя резная кладка портала Соломона, колонн, арок лазов и ларца |
| `slate_floor` | Poly Haven Textures | CC0-1.0 | Тёмно-синий сланец уступов пропасти (рифма с зоной `blue`) |
| `excavated_soil_wall` | Poly Haven Textures | CC0-1.0 | Сырая земляная порода ЮЗ штрека и запылённые глиняные амфоры |
| `velour_velvet` | Poly Haven Textures | CC0-1.0 | Тёмно-багровый бархат ветхого штандарта (рифма с зоной `red`) |
| `Rock035` / `Rock031` / `Rock063` | AmbientCG | CC0-1.0 | Угольный базальт стен/обрыва (`035`/`031`) и серый карстовый известняк сталагмитов/пола (`063`) |
| `Planks039` | AmbientCG | CC0-1.0 | Сырые потемневшие сосновые брёвна крепей, шпалы, мосты и лестницы |
| `Metal053C` | AmbientCG | CC0-1.0 | Корродированное железо вагонетки, узкоколейных рельсов, кирок и лебёдки |
| `Metal048C` / `Metal042B` | AmbientCG | CC0-1.0 | Грубое самородное золото в кварцевых жилах (`048C`) и запылённое старое золото монет (`042B`) |
| `Rope001` | AmbientCG | CC0-1.0 | Потрёпанные пеньковые канаты подвесных мостов, лебёдки и бикфордовых шнуров |
| `Leaking013A` | AmbientCG (Decal) | CC0-1.0 | DBuffer-подтёки минеральной воды на сталагмитах, стенах грота и стыке рамы |

---

## §4. Архитектура освещения и аудит разделения зон (Lighting & ΔE76 Audit)

### 4.1 Бюджет освещения (`1` Directional Key + строго `6` Point Lights, `EV100 = 2.05`)

- **Время суток / среда:** **Подземная пещера с верхним солнечным проломом (Subterranean Cavern & Sunbeam Portal)** — жёсткий баланс между «теплотой золота и факелов» и «незалитой чернотой бездны», без провала тёмных клеток (`brown L* = 19.3`, `red L* = 27.9`).
- **Направленный ключ (1 шт., тени ON):** rotation **`[-55, 30, 0]`**, `3.1 lux`, `colorLinear [0.68, 0.76, 0.92]` (прохладный рассеянный свет из верхнего карстового свода), `CSM distanceUU = 3600`, 2 каскада.
- **Небо (`SkyLight`):** `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity = 2.1`, `colorLinear [0.50, 0.62, 0.82]` (глубокая пещерная полутьма вне локальных практиков).
- **Точечные источники (строго 6 шт., тени OFF; все 5 практиков строго за рамой `\|X\| > 471.67` или `\|Y\| > 273.33`!):**

| # | ID | Позиция `[X, Y, Z]` (UU) | Роль / источник | Цвет sRGB / Linear | Сила (cd) | Радиус (UU) | Мерцание (`amp` / `Hz`) |
|---|---|---|---|---|---|---|---|
| 1 | `cavern-shaft-fill` | `[0, 0, 760]` (профиль) | Холодно-нейтральный купол читаемости поля | `[0.80, 0.86, 0.96]` | `235` | `1200` | нет |
| 2 | `solomon-portal-sunbeam` | `[0, -385, 185]` | Золотой луч света сквозь северный портал Соломона + жаровни | `#FFD07A` | `78` | `460` | `0.06` / `2.4` |
| 3 | `vault-torch-nw` | `[-560, -180, 105]` | Кованый факел СЗ сокровищницы (блики на золотых жилах/сундуках) | `#FF983E` | `54` | `390` | `0.17` / `4.6` |
| 4 | `shaft-lantern-ne` | `[565, -225, 115]` | Латунная шахтная лампа у СВ тоннеля и вагонетки | `#FFA84C` | `48` | `370` | `0.11` / `3.2` |
| 5 | `tunnel-torch-sw` | `[-570, 175, 95]` | Факел ЮЗ лагеря Гудини и подхода к мосту | `#FF923B` | `50` | `380` | `0.16` / `5.1` |
| 6 | `grotto-emerald-pool` | `[555, 215, 35]` | Прохладный изумрудно-бирюзовый отсвет затопленного грота и кристаллов | `#54D2B8` | `46` | `380` | `0.05` / `1.8` |

*Подсветка миниатюр (`heroLight`, Channel 1, `litPedestal: false`):* `H-key` **`7.5 lux`** `#FFF2DC` (`az +58°`, `el 44°`, `spec 0.44`, `contactShadowLength 0.1`); `H-rim` **`3.75 lux`** `#98DCE0` (`az +162°`, `el 24°`, `spec 0.80` — прохладная бирюзовая контражурная кайма отделяет Гудини и Джинна от тёмной пещеры!); `activeMul 1.15`, `breath 0.4 Hz ± 0.04`.
*`mapGrade`:* `nightEV = -0.18`, `nightSaturation = 0.84`, `lift = 1.72` (критически важно, чтобы тёмные `brown` `L* = 19.3` и `red` `L* = 27.9` оставались уверенно читаемыми на `K1`!), `maskSaturation = 1.42`, `liftSaturation = 1.24`, `maskInverseTintLinear = [1.02, 1.00, 0.98]`.
*`fog`:* `ExponentialHeightFog` (`startDistanceUU = 2790`, `endDistanceUU = 6000`, `heightZ = -210`, `density = 0.30`, `maxOpacity = 0.72`, `colorLinear [0.06, 0.09, 0.14]`, volumetric OFF — стартует строго за дальней кромкой поля при макс. зуме `maxOut = 2763.4 UU` и сгущает бездонную тень в южной расселине ниже `Z = -80`).

### 4.2 Количественный аудит рисков разделения зон (`ΔE76 ≥ 23.2`) — прямые замеры `king-solomons-mine.webp`

| Соседняя пара зон | Измеренные цвета эскиза | Исходный `ΔE76` | Уровень риска | Контрмера `BC_4K` + `mapGrade` + света |
|---|---|---|---|---|
| **`blue` ↔ `gray`** | `#4D6071` ↔ `#66635F` | **`15.16`** *(ниже 23.2!)* | **КРИТИЧЕСКИЙ** | Оба оттенка десатурированы в эскизе (`b* = -12.0` vs `+2.7`) и встречаются на восточном стыке! В `T_KingSolomonsMine_Map_BC_4K` выполнить сдвиг: `blue` → более чистый сланцево-кобальтовый `#4A6F96`, `gray` → светлее и теплее пепельный известняк `#7E7B73` + `maskSaturation = 1.42` (целевой K1 **`ΔE76 ≥ 25.5`**). |
| **`gray` ↔ `green`** | `#66635F` ↔ `#6F8B79` | **`19.69`** *(ниже 23.2!)* | **КРИТИЧЕСКИЙ** | Прямые сплит-клетки на востоке (3 клетки `gray/green`!). Сдвинуть `green` в более чистую изумрудно-минеральную волну `#5FA886` + поддержка прохладного `grotto-emerald-pool #54D2B8` на ЮВ (целевой K1 **`ΔE76 ≥ 25.0`**). |
| **`blue` ↔ `green`** | `#4D6071` ↔ `#6F8B79` | `26.41` | **СРЕДНИЙ** | 2 сплит-клетки в ЮВ гроте: указанный развод `#4A6F96` vs `#5FA886` поднимает разрыв до `≥ 31`. |
| **`brown` ↔ `gray` / `abyss`** | `#42291A` (`L* 19.3`) ↔ `#66635F` / `#161414` | `27.36` | **РИСК ПРОВАЛА ТЕНЕЙ** | Самая тёмная зона `brown` (`L* = 19.3`) требует повышенного `lift = 1.72` + `cavern-shaft-fill = 235 cd` + тёплой подсветки `tunnel-torch-sw`, чтобы край кругов и значки Secret Passage не тонули в чёрной пропасти (`ringDL50 ≥ 32`). |
| **`gold` ↔ `yellow`** | `#AE7E3A` ↔ `#DEC492` | `29.71` | **НИЗКИЙ** | Удерживать `solomon-portal-sunbeam` (`78 cd`) строго севернее `Y = -385`, чтобы не «выбелить» `yellow` (`L* = 80.2`) выше клиппинга `≥ 245` (`≤ 0.35%`). |

---

## §5. Живое движение, VFX и эмбиент-звук (Live Motion, VFX & Ambient SFX)

### 5.1 Наружные Niagara VFX, `AnimMask` и `reducedMotion`

Все эффекты строго за контуром **`\|X\| ≤ 471.67, \|Y\| ≤ 273.33`**, CPU Niagara + `warmupS = 1.5`, заморожены в `-Bench`, уважают `reducedMotion: "off" | "freeze"`:

- **`AnimMask` RGBA (в режиме `paste`):** `R` — мерцание настенных факелов, храмовых жаровен и шахтных ламп (`amp 0.11–0.17`, размах `6–15%`); `G` — мягкое покачивание подвесных ламп, верёвочных мостов и багровых штандартов (`ampPx 0.32 @ 0.25 Гц`, G7 `5–14%` на объектах, `≤ 0.1%` вне); `B` — медленный туман над южной и боковой пропастью (`opacity 0.22`, `ΔL* 2–6`); `A` — зоны спавна золотых пылинок и капель воды.
- **Огонь и искры:** `NS_Env_FireCore/Tongues/Embers` (на базе `Stylish_Fire_VFX`) на 2 настенных факелах (СЗ/ЮЗ) и 2 храмовых жаровнях у северного портала.
- **Столб солнечной пыли у портала Соломона:** медленный CPU-эмиттер `NS_Env_PortalDustMotes` (`≤ 40` золотых пылинок, дрейфующих в снопе света у `X = 0, Y = -360..-450`).
- **Вода, капли и изумрудный грот:** медленная рябь `WaterMaterials` + `T_Ground_WaterRipple_N` в ЮВ озере; редкие падающие капли с расходящимися кругами (`NS_Env_CavernDrips`, `≤ 12` частиц) у сталагмитов; едва заметная пещерная дымка, тянущаяся из чёрной южной пропасти (`Z = -40..-160`).
- **Шейдерное движение (`anims`):** лёгкое колыхание подвесных шахтных ламп (`0.35 Гц`), верёвочных мостов (`0.22 Гц`) и багрового штандарта (`0.26 Гц`).

### 5.2 Амбиент-звук (`02-audio-design.md` §4.8)

- **Шина:** `Ambience` (60% по умолчанию, `−4 дБ` в бою, `−10 дБ` на паузе, mute в `-Bench` / `reducedMotion`).
- **Стерео-постель (петля 90 с, `−38 LUFS`):** глухой низкий гул подземного сквозняка в карстовой пропасти (`60–160 Гц`) + редкое эхо капель воды в изумрудном гроте.
- **Точечные one-shots (макс. 3 одновременно, `−30 ± 3 LUFS`, фиксированная панорама):**
  1. Потрескивание смоляных факелов и жаровен в своде (панорама `−0.58 / +0.05`, раз в `16–40 с`).
  2. Тихий скрип натягивающихся брёвен шахтной крепи и канатов верёвочного моста (панорама `−0.70 / +0.62`, раз в `35–85 с`).
  3. Чистый звонкий всплеск капли в пещерном озере с коротким каменным ревербом (панорама `+0.68`, раз в `22–55 с`).
- **Музыкальная совместимость:** тоника **A** (*A Harmonic Minor* — резонансные струнные, низкая медь, мистические колокольчики, `78–86 BPM`); расчистить суб-низ `< 140 Гц` под гул пропасти и середину `1–3 кГц` под эхо капель.

---

## §6. Полный комплект пропсов (Complete Prop Kit — 38 пропсов)

| # | Ключ (`key`) | Название (RU / EN) | Роль | Приор. | `sizeM` → `H (UU)` | Размещение | Трис max | Маршрут (`acquisition`) | Источники (`sourcingKeys`) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `solomon-temple-portal` | Древний резной храмовый портал Соломона / Carved ancient sandstone and bronze King Solomon temple portal | `backdrop` | P0 | `4.8×1.8×5.6` → `168` | `perimeter_n` | 24000 | `free_kitbash` | `sf-sunken-temple-doorway`, `sf-sandstone-archway-gate`, `ph-large-castle-door` |
| 2 | `mine-timber-shaft-portal` | Креплёный брёвнами вход в шахтный тоннель / Heavy timber-shored mine shaft tunnel entrance | `backdrop` | P0 | `3.6×2.4×4.2` → `126` | `perimeter_ne` | 18000 | `free_direct` | `sf-abandoned-mine-portal`, `sf-ferriere-mine-tunnels` |
| 3 | `rusted-iron-minecart` | Ржавая железная шахтная вагонетка с рудой / Weathered riveted iron minecart loaded with gold ore | `hero` | P0 | `1.15×1.85×1.25` → `37.5` | `perimeter_ne_w` | 6500 | `free_direct` | `sf-mine-cart-rusted`, `sf-gold-nuggets-pile` |
| 4 | `narrow-gauge-mine-rails` | Узкоколейные шахтные рельсы на шпалах / Corroded steel narrow-gauge mine railway track on timber sleepers | `backdrop` | P0 | `1.2×4.2×0.22` → `6.6` | `perimeter_ne_w` | 4500 | `free_direct` | `sf-train-track-modular`, `sf-rail-section` |
| 5 | `cavern-timber-shoring-bents` | Бревенчатые крепи и распорки штрека / Notched heavy mine tunnel timber shoring frames | `backdrop` | P0 | `2.8×1.4×4.4` → `132` | `perimeter_n_we` | 5500 | `blender_procedural` | `proc-ksm-timber-shoring` |
| 6 | `chasm-rope-suspension-bridge` | Подвесной верёвочно-дощатый мост над пропастью / Weathered plank-and-hemp rope suspension chasm footbridge | `animated` | P0 | `1.4×4.4×1.15` → `34.5` | `perimeter_sw_e` | 7500 | `free_direct` | `sf-modular-suspension-bridge`, `sf-wooden-rope-bridge` |
| 7 | `subterranean-cavern-rock-walls` | Скальные стены и своды подземной пещеры / Jagged dark karst limestone and basalt cavern cliffs | `backdrop` | P0 | `14.0×9.0×5.2` → `156` | `perimeter_all_skirt` | 36000 | `free_direct` | `ph-rock-face-01`, `ph-rock-face-02`, `ph-moon-rock-01`, `ph-moon-rock-02`, `ph-moon-rock-03`, `ph-boulder-01` |
| 8 | `stalactite-stalagmite-clusters` | Карстовые сталагмиты и натечные колонны / Natural limestone cavern stalagmites and karst formations | `hero` | P0 | `1.6×1.6×3.2` → `96` | `perimeter_se_n_we` | 9500 | `free_direct` | `sf-salt-stalagmite-cc0`, `sf-stalagmite-formation-1`, `sf-speleothem-stalactite` |
| 9 | `gold-ore-vein-outcrop` | Скальная порода с золотыми жилами / Dark mine rock wall veined with gleaming raw gold ore | `hero` | P0 | `2.2×1.6×1.85` → `55.5` | `perimeter_nw_w` | 6500 | `free_kitbash` | `sf-gold-nugget-single`, `sf-gold-nuggets-pile`, `ph-moon-rock-05`, `ph-moon-rock-06` |
| 10 | `emerald-mineral-crystal-cluster` | Кластеры изумрудных и кварцевых кристаллов / Subterranean emerald-teal mineral crystal clusters | `hero` | P0 | `1.1×1.1×1.35` → `40.5` | `perimeter_se_e` | 5500 | `free_direct` | `sf-ferruginous-quartz-cc0`, `sf-amethyst-crystal`, `sf-crystal-refraction` |
| 11 | `iron-cavern-wall-torch` | Настенный кованый факел пещеры / Forged black iron cavern wall torch sconce with flame | `animated` | P0 | `0.35×0.45×1.15` → `34.5` | `perimeter_nw_sw` | 2500 | `free_kitbash` | `sf-medieval-wall-torch`, `fab-stylish-fire-vfx` |
| 12 | `vintage-brass-miner-lantern` | Старинная латунная шахтёрская лампа / Early-1900s brass Davy safety oil miner lantern | `animated` | P0 | `0.32×0.32×0.58` → `17.4` | `perimeter_ne_w_n` | 3500 | `free_direct` | `sf-miners-lamp-1900s`, `sf-miners-oil-lamp`, `sf-hanging-mine-lamp`, `ph-lantern-01`, `ph-vintage-oil-lamp` |
| 13 | `secret-passage-keyhole-arch` | Арка тайного хода с резной замочной скважиной / Carved stone secret passage tunnel arch with iron keyhole lock | `hero` | P0 | `1.8×1.1×2.4` → `72` | `perimeter_nw_sw_e` | 6500 | `free_kitbash` | `sf-sandstone-archway-gate`, `sf-old-lock-and-key` |
| 14 | `south-chasm-abyss-drop` | Южный скальный обрыв в чёрную пропасть / Low-profile South chasm ledge plunging into subterranean abyss | `backdrop` | P0 | `13.0×2.8×0.72` → **`21.6`** *(≤25)* | `perimeter_s_low_drop` | 10000 | `blender_procedural` | `proc-ksm-south-chasm-drop` |
| 15 | `solomons-treasure-chest-hoard` | Сокровищница царя Соломона: сундуки и горы монет / Open ironbound treasure chests overflowing with ancient gold coins | `hero` | P1 | `1.4×1.1×0.85` → `25.5` | `perimeter_nw` | 6500 | `free_kitbash` | `ph-treasure-chest`, `sf-spilled-gold-hoard`, `sf-pile-of-coins` |
| 16 | `ancient-golden-chalice-relics` | Царские золотые чаши, кубки и реликвии / Ancient chased gold chalices, goblets and ceremonial weapons | `dressing` | P1 | `0.75×0.75×0.55` → `16.5` | `perimeter_nw_n` | 4000 | `free_direct` | `sf-chalice-cc0`, `sf-gothic-chalice`, `ph-brass-goblets`, `ph-ornate-medieval-dagger`, `ph-ornate-medieval-mace` |
| 17 | `genies-antique-brass-lamp` | Древняя латунная лампа Джинна / Ornate chased antique golden-brass Arabian genie oil lamp | `hero` | P1 | `0.42×0.24×0.28` → `8.4` | `perimeter_nw` | 3500 | `free_direct` | `sf-genie-lamp`, `sf-aladdin-golden-lamp`, `ph-brass-diya-lantern` |
| 18 | `houdini-expedition-trunk` | Экспедиционный сундук и снаряжение Гудини / 1910s leather-strapped expedition steamer trunk, pocket watch and glass | `hero` | P1 | `0.95×0.62×0.58` → `17.4` | `perimeter_sw_w` | 4800 | `free_kitbash` | `ph-vintage-suitcase`, `ph-vintage-pocket-watch`, `ph-magnifying-glass-01`, `ph-book-encyclopedia-set` |
| 19 | `wooden-mine-hoist-winch` | Деревянная шахтная лебёдка-ворот / Heavy wooden mine shaft pulley hoist and rope windlass | `hero` | P1 | `1.6×1.4×1.85` → `55.5` | `perimeter_ne_w` | 5500 | `free_direct` | `sf-sail-ship-winch`, `sf-medieval-winch` |
| 20 | `mining-pickaxe-and-spade` | Шахтёрские кирки, лопата и кувалда / Dirty iron mining pickaxe, rusted spade, sledgehammer and crowbar | `dressing` | P1 | `0.85×0.45×1.15` → `34.5` | `perimeter_ne_w` | 3200 | `free_direct` | `ph-picke-dirty-01`, `ph-rusted-spade-01`, `ph-sledgehammer-01`, `ph-crowbar-01` |
| 21 | `dynamite-and-blasting-crate` | Ящик с динамитом и бочонком пороха / Early-1900s blasting powder keg and bundled dynamite crate | `hero` | P1 | `0.85×0.72×0.68` → `20.4` | `perimeter_ne_e` | 4000 | `free_kitbash` | `sf-simple-dynamite`, `sf-gunpowder-keg-dynamite`, `ph-wooden-military-crate`, `ph-wooden-crate-01` |
| 22 | `mine-timber-ladders` | Шахтные приставные лестницы / Splintered timber mine access ladders propped on ledges | `dressing` | P1 | `0.58×0.25×3.2` → `96` | `perimeter_n_e` | 2400 | `free_direct` | `ph-wooden-ladder`, `ph-wooden-ladder-02` |
| 23 | `subterranean-emerald-grotto-pool` | Затопленный изумрудный подземный грот / Translucent dark seafoam-emerald subterranean cavern lagoon | `animated` | P1 | `6.5×4.8×0.25` → `-12` *(лагуна)* | `perimeter_se_water` | 2000 | `blender_procedural` | `proc-ksm-emerald-grotto`, `fab-water-materials` |
| 24 | `iron-cavern-fire-brazier` | Древняя храмовая жаровня у портала / Forged ancient iron tripod brazier flanking Solomon portal | `animated` | P1 | `0.85×0.85×1.45` → `43.5` | `perimeter_n` | 3500 | `free_kitbash` | `sf-iron-fire-brazier`, `ph-stone-fire-pit`, `fab-stylish-fire-vfx` |
| 25 | `mine-supply-crates-and-barrels` | Шахтные ящики снабжения и бочки / Weathered expedition timber crates, oak barrels and ore buckets | `dressing` | P1 | `1.1×0.95×0.85` → `25.5` | `perimeter_w_ne_s` | 3200 | `free_direct` | `ph-wooden-crate-01`, `ph-wooden-crate-02`, `ph-wooden-barrels-01`, `ph-wooden-bucket-01` |
| 26 | `carved-temple-pillar-ruins` | Обломки каменных колонн подземного храма / Ancient broken carved stone temple columns in cavern hall | `hero` | P1 | `1.2×1.2×3.6` → `108` | `perimeter_n_nw` | 8500 | `free_direct` | `sf-doric-order-columns`, `sf-ancient-corinth` |
| 27 | `cavern-rubble-and-boulders` | Каменные завалы и обломки породы / Fractured dark limestone cave rockfall rubble and boulders | `dressing` | P1 | `1.6×1.4×0.95` → `28.5` *(Ю ≤ 18)* | `perimeter_all_outer` | 3500 | `free_direct` | `ph-rock-07`, `ph-rock-09`, `ph-stone-01`, `ph-moon-rock-07`, `ph-sand-rocks-small-01` |
| 28 | `heavy-iron-chasm-chains` | Тяжёлые кованые железные цепи и анкеры / Heavy corroded iron anchor chains bolted to cave walls | `dressing` | P1 | `0.35×2.4×1.6` → `48` | `perimeter_w_ne` | 3200 | `blender_procedural` | `proc-ksm-iron-chains` |
| 29 | `caged-mine-gallery-lamp` | Клетчатый шахтный настенный светильник / Caged industrial oil and railroad mine wall sconces | `animated` | P2 | `0.28×0.35×0.52` → `15.6` | `perimeter_n_we` | 2500 | `free_direct` | `ph-caged-hanging-light`, `ph-industrial-caged-sconce`, `sf-railroad-oil-lamps`, `sf-rusty-oil-lantern` |
| 30 | `ancient-stone-coffer-sarcophagus` | Древний резной каменный ларец-саркофаг / Carved ancient stone treasury coffer with cracked lid | `dressing` | P2 | `1.4×0.85×0.82` → `24.6` | `perimeter_nw` | 3000 | `blender_procedural` | `proc-ksm-stone-coffer` |
| 31 | `ore-hand-barrow-cart` | Ручная тележка и корзины для руды / Expedition ore hand-truck, wooden bucket and woven baskets | `dressing` | P2 | `0.82×0.95×1.15` → `34.5` | `perimeter_ne_w` | 3500 | `free_direct` | `ph-hand-truck`, `ph-wooden-bucket-02`, `ph-wicker-basket-01` |
| 32 | `miners-tools-and-oil-can` | Ящик с инструментами и маслёнка шахтёра / Weathered metal tool chest, oil can, mallet and hatchet | `dressing` | P2 | `0.75×0.55×0.45` → `13.5` | `perimeter_ne_sw` | 2800 | `free_direct` | `ph-metal-tool-chest`, `ph-small-oil-can-01`, `ph-wooden-hammer-01`, `ph-hatchet` |
| 33 | `ancient-terracotta-urns` | Древние запылённые храмовые амфоры / Dust-covered ancient clay and bronze temple storage urns | `dressing` | P2 | `0.55×0.55×0.88` → `26.4` | `perimeter_n_nw` | 2500 | `free_direct` | `sf-cleveland-neck-amphora`, `ph-antique-ceramic-vase-01`, `ph-brass-vase-01` |
| 34 | `spilled-gold-nuggets-scatter` | Россыпь самородного золота и монет / Ultra-low-profile scattered raw gold nuggets and coins | `dressing` | P2 | `0.85×0.85×0.14` → `4.2` | `perimeter_nw_w_low` | 1800 | `free_direct` | `sf-gold-nugget-single`, `sf-gold-nuggets-pile`, `sf-pile-of-coins` |
| 35 | `wooden-plank-catwalk-shoring` | Дощатые настилы над сырыми ямами / Damp rough-sawn mine timber duckboard catwalks | `backdrop` | P2 | `1.2×3.2×0.25` → `7.5` | `perimeter_all_low` | 2200 | `free_kitbash` | `ph-modular-wooden-pier` |
| 36 | `cave-moss-and-damp-roots` | Пещерный мох и проросшие корни свода / Damp emerald cave moss cushions and gnarled penetrating roots | `dressing` | P2 | `1.8×1.4×0.85` → `25.5` | `perimeter_n_se` | 3500 | `free_direct` | `ph-moss-01`, `ph-root-cluster-01`, `ph-pine-roots` |
| 37 | `crimson-solomon-banner-drape` | Багровый ветхий штандарт храма Соломона / Tattered royal crimson-and-gold ancient temple wall tapestry | `animated` | P2 | `0.95×0.15×2.8` → `84` | `perimeter_n` | 2400 | `free_kitbash` | `sf-long-banner` |
| 38 | `wet-cavern-seepage-decal` | Декали пещерных подтёков, сажи и золотой пыли / DBuffer cave water seepage, torch soot and frame shadow decals | `dressing` | P2 | `2.4×2.4×0.05` → `1.5` | `perimeter_frame_seam` | 200 | `blender_procedural` | `proc-ksm-wet-decal` |

**Сводка маршрутов (38/38):** `reuse_existing: 0` · `free_direct: 22` · `free_kitbash: 10` · `blender_procedural: 6` · `custom_tripo: 0` (нулевой расход кредитов Tripo; 2 установленных AI-allowed Fab-пака `Stylish_Fire_VFX` / `WaterMaterials` и 16 CC0-материалов `sources.json` переиспользуются напрямую!).

---

## §7. Каталог реалистичных бесплатных 3D-ассетов (Verified Free 3D Sourcing)

> **Гейт NoAI и проверка Sketchfab (`sketchfabPreImportGate`):** Строго исключены NoAI-паки (`Quixel Megascans`, `StyleHex_Studio`, `Megaplant_Library`, `Dekogon Treasures VOL.1 NoAI`). Все **52 модели Poly Haven CC0** и **15 новых CC0 PBR-текстур** подтверждены по живому API `2026-12-04`. Все **39 кандидатов Sketchfab** прошли проверку `isDownloadable=true`, лицензии (`CC0-1.0` / `CC BY 4.0`), отсутствие `noai`/`stylized`/`cartoon`/`lowpoly` по v3 search и живой **`HTTP 200` через `sketchfab.com/oembed`**. Перед скачиванием обязательна повторная проверка массива `tags` через `/v3/models/<uid>` на отсутствие `noai` (с CC0-фоллбэками Poly Haven / Blender).

| Ключ | Название и автор | Библиотека | Лицензия | Пропсы |
|---|---|---|---|---|
| `sf-salt-stalagmite-cc0` | Salt stalagmite (Virtual Museums of Małopolska, `997b65c1…`) | Sketchfab | **CC0-1.0** | `stalactite-stalagmite-clusters` |
| `sf-ferruginous-quartz-cc0` | Ferruginous quartz (Virtual Museums of Małopolska, `8b0d1724…`) | Sketchfab | **CC0-1.0** | `emerald-mineral-crystal-cluster` |
| `sf-chalice-cc0` | Chalice (Virtual Museums of Małopolska, `18d6d563…`) | Sketchfab | **CC0-1.0** | `ancient-golden-chalice-relics` |
| `sf-cleveland-neck-amphora` | 1970.16 Neck Amphora (Cleveland Museum of Art, `0bb2525b…`) | Sketchfab | **CC0-1.0** | `ancient-terracotta-urns` |
| `sf-sunken-temple-doorway` | Sunken Temple Doorway (Lukas Bobor, `d8c51384…`) | Sketchfab | CC BY 4.0 | `solomon-temple-portal` |
| `sf-abandoned-mine-portal` | Abandoned mine entrance (Digitalis3D, `3610d41c…`) | Sketchfab | CC BY 4.0 | `mine-timber-shaft-portal` |
| `sf-mine-cart-rusted` | Mine Cart (PBR, `0b391322…`) | Sketchfab | CC BY 4.0 | `rusted-iron-minecart` |
| `sf-train-track-modular` / `sf-rail-section` | Train Track - Modular Pack (`e662a834…`) + Rail Section (`03567c43…`) | Sketchfab | CC BY 4.0 | `narrow-gauge-mine-rails` |
| `sf-modular-suspension-bridge` / `sf-wooden-rope-bridge` | Modular Suspension Bridge (`80f6c7d0…`) + Wooden Rope Bridge (`54773600…`) | Sketchfab | CC BY 4.0 | `chasm-rope-suspension-bridge` |
| `sf-miners-lamp-1900s` / `sf-miners-oil-lamp` | Miners Lamp 1900s (`2f19acd1…`) + Miner's Oil Lamp (`9cfb6d51…`) | Sketchfab | CC BY 4.0 | `vintage-brass-miner-lantern` |
| `sf-genie-lamp` / `sf-aladdin-golden-lamp` | Genie Lamp (`1f517175…`) + Golden Lamp (`26fbefd7…`) | Sketchfab | CC BY 4.0 | `genies-antique-brass-lamp` |
| `sf-old-lock-and-key` | Old Lock and Key (`4db4428c…`) | Sketchfab | CC BY 4.0 | `secret-passage-keyhole-arch` |
| `sf-simple-dynamite` / `sf-gunpowder-keg-dynamite` | Simple Dynamite (`d687651c…`) + Gunpowder Keg (`c75d997d…`) | Sketchfab | CC BY 4.0 | `dynamite-and-blasting-crate` |
| `ph-picke-dirty-01`, `ph-rusted-spade-01`, `ph-treasure-chest`, `ph-vintage-suitcase`, `ph-vintage-pocket-watch`, `ph-rock-face-01/02`, `ph-moon-rock-01..07` | Проверенные CC0-модели Poly Haven (полный список из 52 моделей — в [sourcing.json](sourcing.json)) | Poly Haven | **CC0-1.0** | инструменты, сундуки, чемодан Гудини, скалы, бочки, лестницы |

---

## §8. Черновик `S08ArtBoardProfiles.json` и чек-лист приёмки (UE5 Integration & QA)

### 8.1 Черновик профиля `king-solomons-mine-cavern` / `king-solomons-mine-original`

```json
{
  "lightProfile": {
    "id": "king-solomons-mine-cavern",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": { "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0], "intensity": 3.1, "colorLinear": [0.68, 0.76, 0.92], "castShadows": true, "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.08 } },
    "sky": { "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome", "lowerHemisphereIsBlack": false, "intensity": 2.1, "colorLinear": [0.50, 0.62, 0.82] },
    "fog": { "colorLinear": [0.06, 0.09, 0.14], "density": 0.30, "heightFalloff": 0.28, "heightZ": -210, "startDistanceUU": 2790, "endDistanceUU": 6000, "maxOpacity": 0.72 },
    "mapGrade": { "nightEV": -0.18, "nightSaturation": 0.84, "lift": 1.72, "nightTintLinear": [1.00, 1.00, 1.04], "maskSaturation": 1.42, "liftSaturation": 1.24, "maskInverseTintLinear": [1.02, 1.00, 0.98] },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": { "enabled": true, "litPedestal": false, "key": { "lux": 7.5, "colorSrgb": "#FFF2DC", "azimuthDeg": 58, "elevationDeg": 44, "specularScale": 0.44, "contactShadowLength": 0.1 }, "rim": { "lux": 3.75, "colorSrgb": "#98DCE0", "azimuthDeg": 162, "elevationDeg": 24, "specularScale": 0.80 } },
    "points": [{ "name": "cavern-shaft-fill", "role": "cool", "at": [0.0, 0.0, 760], "intensity": 235, "radiusUU": 1200, "colorLinear": [0.80, 0.86, 0.96] }]
  },
  "boardDraft": {
    "id": "king-solomons-mine-original",
    "surface": "map-image",
    "light": "king-solomons-mine-cavern",
    "k1DistanceMul": 1.22,
    "mapFrame": { "kit": "frame-002" },
    "mapImage": { "srcSize": [1337, 742], "uuPerPx": 0.6666667, "frameUU": 24 },
    "expect": { "spaces": 29, "zones": ["blue", "brown", "gold", "gray", "green", "red", "yellow"], "starts": 2, "secretPassageSpaces": 6, "secretPassagesAdjacent": false },
    "conceptPaste": {
      "mode": "paste",
      "lights": [
        { "id": "solomon-portal-sunbeam", "loc": [0, -385, 185], "colorSrgb": "#FFD07A", "intensityCd": 78, "radius": 460, "flicker": { "amp": 0.06, "hz": 2.4 } },
        { "id": "vault-torch-nw", "loc": [-560, -180, 105], "colorSrgb": "#FF983E", "intensityCd": 54, "radius": 390, "flicker": { "amp": 0.17, "hz": 4.6 } },
        { "id": "shaft-lantern-ne", "loc": [565, -225, 115], "colorSrgb": "#FFA84C", "intensityCd": 48, "radius": 370, "flicker": { "amp": 0.11, "hz": 3.2 } },
        { "id": "tunnel-torch-sw", "loc": [-570, 175, 95], "colorSrgb": "#FF923B", "intensityCd": 50, "radius": 380, "flicker": { "amp": 0.16, "hz": 5.1 } },
        { "id": "grotto-emerald-pool", "loc": [555, 215, 35], "colorSrgb": "#54D2B8", "intensityCd": 46, "radius": 380, "flicker": { "amp": 0.05, "hz": 1.8 } }
      ]
    }
  }
}
```

### 8.2 Чек-лист приёмки (Gates T1–T5 / D1–D6 / G5 / G8)

- [ ] **Топология и Secret Passages:** компактная плита `1337×742 px` (`891.333 × 494.667 UU`), 29 клеток, 7 зон, 2 старта (`1` ЮЗ `brown`, `2` СВ `yellow/gray`), все 6 замочных скважин Secret Passages в `GameMask_4K` (+6 px гало); перемещение между всеми 6 узлами за 1 движение (Large бойцы запрещены; не смежные для атак/эффектов).
- [ ] **Периметр и ближняя южная кромка:** `0` пивотов/Niagara внутри `\|X\| ≤ 471.67, \|Y\| ≤ 273.33`; на Юге (`Y > 271.33, \|X\| < 469.67`) всё строго `≤ 25 UU` (`south-chasm-abyss-drop ≤ 22 UU` → отвесный обрыв в `Z = -280 UU`), зазор OBB от всех 29 кругов `≥ 4 px`.
- [ ] **Гейты читаемости (`T1–T3` / `D1–D6` / `G5`):** после калибровки `BC_4K` + `maskSaturation 1.42` пары **`blue↔gray ΔE76 ≥ 23.2`** и **`gray↔green ΔE76 ≥ 23.2`**; тёмная зона `brown` уверенно читаема (`lift 1.72`, `ringDL50 ≥ 30`); клиппинг `≥ 245` на `yellow` `≤ 0.5%`; `D4edge ≥ 1.15`; `litPedestal: false`.
- [ ] **Гейты `paste` и GPU (`T4–T5` / `G8`):** плотность `T4 ≥ 0.8 texel/px`, параллакс `T5 ≤ 6 px`; K1 GPU `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, `≤ 450k` tris, `60 FPS`.
- [ ] **NoAI и Art Hub:** `0` NoAI-ассетов; `sketchfabPreImportGate` выполнен перед импортом; `map-kits.test.ts` PASS.
