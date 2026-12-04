# Аудит карты и производственный план: Сарпедон (Sarpedon)

- **Слаг / Map ID:** `sarpedon` (`boardId: c7fa64a26c29a0835f2383e63`)
- **Набор / Герои:** *Battle of Legends, Volume One* — Alice, King Arthur, Medusa, Sinbad
- **Дата аудита:** 2026-12-04
- **Эталон качества:** Мармореаль (`ENV-U16` / `GD-058`, `bench-K1-1920x1080.jpg`) vs текущая UE5-сцена Сарпедона (`p10b-sarpedon-2026-10-09`, `lit3d` путь 1, rev 28)
- **Референс официальной доски (Docker / Supabase, в git не коммитится по ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/wXY3UjRnLE112sSEaf3Kc.webp` (`1337×866 px`)
- **Связанные файлы:** [map.json](map.json) · [props.json](props.json) · [sourcing.json](sourcing.json) · [sarpedon.topology.json](../../../../backend/prisma/fixtures/boards/sarpedon.topology.json) · [Отчёт P10b](../../../game-design/evidence/ENV-MAPS/p10b-sarpedon-2026-10-09/README.md)

---

## §1. Аудит локации, эскиза и пробелов текущей UE5-сцены (Location, Sketch & UE5 Gap Audit)

### 1.1 Визуальное чтение официального эскиза (`sarpedon.webp`, `1337×866 px`)

Официальная иллюстрация Сарпедона — это **мифический скалистый остров горгон в Эгейском море, к берегу которого пришвартован деревянный пиратский галеон** (символическая встреча античной Греции Медузы и морских странствий Синдбада):

1. **Северо-западная дубрава и руины святилища (`green` — 8 клеток, Старт 3 в `S03`):** густая тёмная прибрежная зелень (кусты, сосны и дубы), серые скальные выступы, полуразрушенные **древнегреческие каменные стены** и культовая **окаменевшая плачущая статуя** (жертва взгляда Медузы, `x ≈ 215–255, y ≈ 290–365`) на границе между рощей и двориком.
2. **Юго-западный античный дворик (`blue` — 6 клеток, Старт 1 в `S20`):** светлое серо-голубое клетчатое мощение древнегреческого святилища в обрамлении обрушенных мраморных/известняковых руин и раскидистого прибрежного дерева у южного края.
3. **Центральный песчаный пляж, речной пролив и два мостика (`yellow` — 8 клеток + `purple` — 11 клеток, включая 4 мультизонные):** тёплый золотистый песок (`yellow`) переходит в сумеречную лилово-бурую приливную отмель (`purple`); по диагонали СВ→ЮЗ остров рассекает **стремительная кобальтово-синяя река** с белой пеной вдоль берегов, через которую перекинуты **два дощатых мостка-сходней** на палубу корабля.
4. **Восточная палуба пиратского галеона (`brown` — 5 клеток, Старт 4 в `S14`; `purple` мидель, Старт 2 в `S32`; `red` корма — 6 клеток):**
   - вдоль левого борта через орудийные порты выставлены **3 чугунные пушки** с деревянными ящиками и пирамидами ядер;
   - на центральной палубе стоит **шестиручный деревянный корабельный шпиль (capstan)**, рядом — дубовые бочки и решётчатые ящики;
   - на корме у `S32` расположен **капитанский стол** с развёрнутой картой сокровищ, компасом, рассыпанными золотыми монетами, малым сундуком и бухтой каната;
   - в правом нижнем углу (`red`) лежит **сложенный алый с золотым геометрическим орнаментом парус-тент**.

### 1.2 Измеренная топология (`sarpedon.topology.json`, `status: «измерено»`)

| Параметр | Значение |
|---|---|
| Игровая плита | `1337×866 px` × `2/3 UU/px` = **`891.333 × 577.333 UU`** (`spaceRadiusPx = 63`, `Ø ≈ 84 UU`) |
| Клетки / рёбра / старты | **38 клеток** (`S01`–`S38`), **61 двустороннее ребро** (100% единогласие 3 независимых проходов + the-unmatched.club), **4 старта** (`1: S20`, `2: S32`, `3: S03`, `4: S14`) |
| Зоны (6 шт.) | `green` (8, `#2F8564`), `yellow` (8, `#DCC88E`), `brown` (5, `#8C6034`), `red` (6, `#A43839`), `purple` (11, `#B182A2`), `blue` (6, `#90AABB`) |
| Мультизонные клетки | 4 шт.: `S21` (`yellow/purple`), `S24` (`yellow/purple`), а также **2 ключевые тройные клетки палубы** `S22` и `S25` (`yellow/brown/purple`) |
| Спецмеханики правил | Стандартные правила *Battle of Legends, Vol. 1* (без дверей, стрелок высоты или тайных ходов; тактический фокус — два узких мостика через реку и контроль тройных зон `S22`/`S25`) |

### 1.3 Критический аудит пробелов текущей UE5-сцены (`p10b-sarpedon-2026-10-09`) против эталона Мармореаль

Инспекция кадров `bench-K1-1920x1080.jpg`, `sarpedon-packaged/bench-K2x1p6-1920x1080.jpg` и `bench-Fitx1p45-1920x1080.jpg` вместе с замерами `gates-packaged.json`, `crit-packaged.json` и `bench-summary.json` показывает сильную техническую базу (`G5` PASS: `mapY = 105.3`, `blue-purple ΔE76 = 25.14 ≥ 23.2`, `warm = 0.137 ≥ 0.12`, `ringDL50 = 36.5 ≥ 30`; `G8` PASS: GPU `K1 = 2.59 ms ≤ 3.50`, `K2×1.6 = 2.52 ms ≤ 3.80`; `EN-19` 3 струи водопада PASS; `EN-21` 6/6 фонарей PASS), но выявляет **6 конкретных визуальных разрывов** vs эталон Мармореаль:

| # | Пробел в UE5 P10b | Факты из кадров `K1` / `K2×1.6` / `Fitx1.45` и замеров | Как решено в эталоне Мармореаль | Предписание по доработке Сарпедона |
|---|---|---|---|---|
| **S1** | **Низкая детализация мачты, такелажа и знамени галеона (`EN-23` / `EN-20` FAIL)** | `EN-23`: `ssimShipPoly = 0.4446 < 0.45` (слабые зоны — верхняя мачта, такелаж, свёрнутый парус `0.26–0.37` и палуба под `cannon-3` `0.13–0.20`). `EN-20`: `IoU` алого знамени `0.32–0.50 < 0.60`, а живое движение G7 в packaged просело до `3.8% < 5%`. | В Мармореали архитектура заднего плана и живой ветер крон (`G7 = 16.2–17.3%`) чётко читаются на всех зумах. | Дособрать геометрию мачты/вант/свёрнутого паруса из CC0 `dutch_ship_large_01`, добавить `wooden-ship-capstan`, `ship-helm-wheel`, `ship-cannonball-rack`, `captains-chart-table` и `crimson-awning-drape`; расширить верх знамени `SM_Env_S_Banner` и поднять WPO-амплитуду ветра до `G7 = 6–12%`. |
| **S2** | **Пересвет северного пляжа и чрезмерно тёмный периметр (`G4` FAIL `0.4879 < 0.49`)** | На `K1` патч `sand-beach` имеет `ΔE76 = 9.09` (`dL* = +7.7`, RGB `[147, 106, 72]`) из-за `lantern-bay` (`95 cd`), тогда как общий `surround/map = 0.385` (у Мармореали `0.59`), а лес слева проваливается в почти чёрный (`forest-w` RGB `[12, 14, 8]`). | Сбалансированное соотношение `surround/map ≈ 0.59`, мягкая читаемость листвы и камня в тенях без чёрных провалов. | Снизить `lantern-bay` `95 → 75–80 cd` и проложить сырую приливную кромку `damp_beach_sand`; подсветить западный рельеф мягким лунным rim-откликом (`SkyLight` `3.0 → 3.2`) и заменить плоскую шлюпку на 3D PBR `shipwrecked-rowboat` + `iron-ship-anchor`. |
| **S3** | **Тёмные зазоры вдоль западной рамы на `K2×1.6` и тень Медузы (`G2` FAIL)** | `frame-west-K2x1p6`: **4 разрыва (`gapLines luma < 8`)** на стыке `ASSET-MAP-FRAME-002` с западной полкой (`ratio = 0.503`); `medusaK2x1p6`: `0.837` (FAIL > 0.75). | Плавное прилегание мраморных плит, мха и лепестков к раме без чёрных щелей на `K2×1.6` и `K2×2.5`. | Уложить DBuffer-декали `wet-coastal-algae-decal` (`Leaking012A` + `Moss002`) и поднять внешний край меша острова под `frame-west` на `+1.5 UU` (строго под «юбкой» рамы), чтобы обнулить `gapLines = 0`. |
| **S4** | **Потеря греческой античной идентичности и замыливание `M_EnvScene` на `K2×1.6`** | На `K2×1.6` скалы, форт (`SM_Env_S_Fort`) и частокол (`SM_Env_S_Palisade`) проецируют de-lit 2D-концепт и размываются на скользящих углах. В 3D-периметре вообще исчезли **греческие дорические колонны и окаменевшая статуя Медузы** с эскиза! | В Мармореали и Soho Review-28 периметр читается чётко даже на `K2×2.5` за счёт настоящих 2K PBR-нормалей и профильных архитектурных ассетов. | Заменить запечённый альбедо-камень на честные 2K PBR (`seaworn_sandstone_brick`, `cliff_side`, `Rock030`), добавить на западный и северо-западный периметр `doric-temple-ruin-columns`, `petrified-medusa-statue`, `greek-ruin-architrave-blocks`, `greek-terracotta-amphora` и `broken-classical-marble-bust`. |
| **S5** | **Конфликт стилизованной листвы (`StylizedForest` / `Fantasy_Forest`) с реалистичным PBR** | В `sarpedon.scene.layout.json` стоят 20 инстансов `SM_EnvFab_OakDark/ForestRound/ForestNarrow/Bush` (мультяшно-пухлые кроны) и 18 `SM_EnvFab_RockWet`, выбивающихся рядом с фотореалистичным деревом корабля. | Единый реалистичный/тактильный PBR-язык без «игрушечных» силуэтов (как после чистки Soho Review-28). | Поэтапно заменить деревья и кусты на CC0 Poly Haven `island_tree_01`, `island_tree_02`, `pine_tree_01`, `fern_02`, `shrub_01/02`, добавить прибрежную пальму `coconut-beach-palm`, а камни — на `coast_rocks_01/02` и `rock_moss_set_01` (строго соблюдая EN-24: чистая полоса 0–120 UU у W/N рамы). |
| **S6** | **Отсутствие пакета Art Hub `map-kits/sarpedon`, пена водопада и `fire-brazier` G7** | До текущего аудита у Сарпедона не было структурированного каталога пропсов и бесплатного сорсинга; пена подножия водопада делит один MI с уступами (ВР-VS8-46); `fire-brazier` в EN-25 показал G7 `1.85 < 2.0` (исправлено в rev 28 переводом `1.6 → 1.37 Гц`). | Полная документация, воспроизводимый реестр CC0/CC-BY ассетов и чистый контроль NoAI. | Закрепить rev 28 `fire-brazier 1.37 Hz`, разделить MI пены водопада (`0.5 → 0.65` у подножия), ввести 38-пропсовый PBR-комплект и строго исключить NoAI-паки (`Megaplant_Library`, `StyleHex_Studio`). |

---

## §2. Пространственная анатомия и диорама (Spatial & Diorama Anatomy)

### 2.1 Геометрический контракт плиты, рамы и подноса `T2`

| Слой | Координаты / габариты UE5 | Правила и реализация |
|---|---|---|
| **Игровая 4K-плита (`map-image`)** | `891.333 × 577.333 UU` (`1337×866 px` × `2/3 UU/px`), `Z = -0.5 UU`; клетки `Ø ≈ 84 UU`, подставка героя `Ø 40 UU`, кольцо команды `Ø 57 UU` | `T_Sarpedon_Map_BC_4K` (`4096×4096` sRGB, логотип «UNMATCHED SARPEDON» в ЮЗ углу аккуратно ретуширован), `GameMask_4K` (+6 px гало), `GameSDF_4K`, `SpaceID_4K`. Все 38 кругов, 61 связь, 2 мостика, 3 пушки на плите и стол сокровищ остаются нетронутыми и 100% читаемыми. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур `\|X\| ≤ 469.667`, `\|Y\| ≤ 312.667` | 20 модулей тёмного состаренного дерева (`M_MapFrameWood`, `valueScaleSrgb 0.7`, `saturation 0.75`) + стальные накладки (`MI_MapFrame002_Iron`, `+2 UU`). Жёсткий визуальный рубеж между игровой доской и 3D-островом. |
| **Поднос `T2` и кольцо моря** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU`, `top Z = -3 UU`; морское кольцо на `Z = -300 UU` (`radius = 1900 UU`) | Полки вокруг рамы: **Север (`-Y`) = `202.33 UU`**, **Юг (`+Y`) = `112.33 UU`**, **Запад / Восток (`±X`) = `310.33 UU`**. Остров опускается скальными обрывами вниз к ночному морю. |

### 2.2 Композиция четырёх сторон периметра (апгрейд до плотности Мармореаль)

1. **Северный фланг (`Y = -315..-515`, глубина `202.33 UU`, высокий силуэт до `210 UU`):**
   - *Северо-запад:* каменная руина форта `island-fort-ruin` (перетекстурированная в `seaworn_sandstone_brick`), кострище `fort-campfire-pit` (`fire-fort`), увитый плющом `ruin-climbing-ivy` бревенчатый частокол `timber-palisade-wall`, щит/сабля `pirate-cutlass-and-shield`, дубовые бочки `wooden-cargo-barrels`.
   - *Северная бухта (центр):* песчаный пляж с тёмной мокрой кромкой (`damp_beach_sand`), полузанесённая разбитая шлюпка `shipwrecked-rowboat`, ржавый адмиралтейский якорь `iron-ship-anchor`, портовый фонарь на столбе `ship-deck-lantern` (`lantern-bay`), плавник `beach-driftwood-snags`, раковины/галька `sea-conch-and-pebbles` и прибой бухты.
   - *Северо-восток:* деревянные сваи причала `timber-wharf-pilings`, сходни `wooden-gangplank-bridge`, прибрежная пальма `coconut-beach-palm`, штабель ящиков `slatted-cargo-crates` и бухты каната `coiled-mooring-rope`.
2. **Западный фланг (`X = -475..-780`, ширина `310.33 UU` — возврат античной Греции!):**
   - *Ближняя кромка (`X = -475..-590`):* чистая полоса EN-24 (без размытых камней и бликов ≥ 230 у рамы!), DBuffer-стык `wet-coastal-algae-decal` (закрытие G2 gapLines), столб фонаря `lantern-left` (`[-549, 30, 190]`), юго-западная жаровня `iron-cliff-brazier` (`[-600, 139.9, 90]`).
   - *Средний план (`X = -560..-680`):* **руины греческого святилища** — сломанные дорические колонны `doric-temple-ruin-columns`, обломки антаблемента `greek-ruin-architrave-blocks`, **окаменевшая статуя жертвы Медузы** `petrified-medusa-statue`, упавший мраморный бюст `broken-classical-marble-bust` и греческие амфоры `greek-terracotta-amphora`.
   - *Дальний край (`X = -650..-780`):* плотная стена реалистичных прибрежных дубов и средиземноморских сосен `dark-coastal-oak-tree`, папоротники `coastal-fern-undergrowth` и скалы `coastal-mossy-boulders`.
3. **Восточный фланг (`X = +475..+780`, ширина `310.33 UU` — пиратский галеон):**
   - Борт галеона `pirate-galleon-hull` с обновлённой мачтой, вантами и свёрнутым парусом; **3 чугунные пушки** `broadside-iron-cannon` + пирамиды ядер `ship-cannonball-rack` и вёдра `wooden-deck-buckets`; 6-ручный шпиль `wooden-ship-capstan`; штурвал `ship-helm-wheel` на юте; капитанский стол с картой и кладом `captains-chart-table`; сундук с золотом `pirate-treasure-chest`; **алое знамя** `crimson-ship-banner` (WPO ветер) и сложенный алый парус-тент `crimson-awning-drape`; 3 корабельных фонаря (`lantern-rail` с покачиванием 4°, `lantern-deck-n`, `lantern-deck-se` на ящиках).
4. **Южная кромка (`Y = +315..+425`, глубина `112.33 UU`, жёсткий потолок `≤ 25 UU` при `\|X\| < 469.67`):**
   - Строго никаких высоких преград над линией рамы: скальный обрыв `coastal-cliff-island-base` и верхушки свай `timber-wharf-pilings` не превышают **`+22 UU`** (`≤ 25 UU`), а **трёхструйный водопад** `south-cliff-waterfall-cascade` и мокрые прибрежные скалы `coastal-mossy-boulders` уходят вниз (`Z = -3 → -300 UU`) в ночное море.

### 2.3 Выбор режима задника (`lit3d` vs `paste`) и жёсткие инварианты `layout_check.py`

- **Выбранный режим:** **`lit3d` путь 1** (`S08ArtBoardProfiles.json` `sarpedon-original.conceptPaste.mode = "lit3d"`, `EnvLayouts/sarpedon.scene.layout.json`) — доказал лучшую 3D-глубину корабля, водопада и объёмного света факелов без «зловещей долины» плоской вклейки при GPU `2.59 ms ≤ 3.50 ms` (`G8` PASS). Режим `paste` (`-ConceptPaste=paste`) сохраняется как быстрый эталонный фоллбэк.
- **Инварианты `layout_check.py`:** `0` пивотов 3D-пропов и Niagara внутри `\|X\| ≤ 471.67, \|Y\| ≤ 314.67`; ближняя полоса `Y > 312.67, \|X\| < 469.67` строго `≤ 25 UU`; зазор OBB от всех 38 кругов `≥ 4 px` на `K1` (`D0 = 2340.2 UU`) и зумах `300..2880.2 UU`; тени ключа `[-55, 30, 0]` от `casters` (`scene-island`, `scene-ship`, `scene-fort`, `scene-palisade`, `doric-temple-ruin-columns`) не касаются крайних клеток `S01–S07` и `S18/S23/S28`.

---

## §3. Поверхности, палитра материалов и микро-сторителлинг (Surfaces & Materials)

### 3.1 Цветовая палитра и материальные контрасты

Драматургия Сарпедона строится на тройном контрасте: **холодное лунное Эгейское море и мокрый базальт (`#142234`, `#295872`) ↔ древнегреческий выветренный мрамор и тёмная дубрава (`#90AABB`, `#2F8564`) ↔ тёплый янтарный огонь костров/фонарей и выцветший алый парус (`#FFA552`, `#8C6034`, `#A43839`)**.

### 3.2 Повторно используемые CC0-материалы проекта (`material-library/sources.json`)

| ID (`sources.json`) | Класс проекта | Применение на Сарпедоне | Шероховатость (под `EV100 = 2.05`) |
|---|---|---|---|
| `Planks023A` | `deck_planks` | Палуба пиратского галеона, капитанский стол, ящики | `0.72–0.88` (сухая палуба), `0.42–0.58` (у воды) |
| `Bark012` | `bark_logs` | Брёвна частокола, сваи пристани, стволы дубов/сосен, плавник | `0.62–0.85` |
| `Ground055S` | `sand_beach` | Сухой верхний песок северного пляжа бухты | `0.58–0.72` |
| `Ground076` | `earth_soil` | Лесная подстилка западной дубравы и просветы у руин | `0.62–0.78` |
| `Grass005` | `grass` | Ночная прибрежная трава под дубами | `0.68–0.86` |
| `Moss002` | `moss_forest_floor` | Сырой прибрежный мох на дорических колоннах, форте и скалах | `0.60–0.76` |
| `LeafSet024` | `foliage` | Альфа-карточки крон дубов/сосен, папоротников и плюща | `0.48–0.65` (субсурфейс приглушён) |
| `Gravel021` | `river_rock` | Мокрая речная и пляжная галька, дно у водопада | `0.26–0.52` |
| `Rock058` | `rough_rock` | Скальные утёсы острова, очаг костра, основание жаровни | `0.65–0.88` |
| `PavingStones138` | `stone_paving` | Каменные плиты вокруг западного греческого святилища | `0.56–0.72` |
| `Marble012` | `stone_base` | Выветренный прожилковый мрамор колонн, статуи Медузы и бюста | `0.48–0.68` (состаренный, без полировки) |
| `Wood051` | `wood` | Бочки, лафеты пушек, шпиль, штурвал, вёдра, сундук | `0.50–0.68` |
| `Metal038` | `steel_blued` | Чугунные пушки, ядра, железная жаровня, якорь, корпуса фонарей | `0.36–0.50` |
| `Metal009` | `metal_forged` | Обручи бочек, скобы сундука, цепи и кованые петли | `0.42–0.58` |
| `Metal012` | `steel_polished` | Лезвие абордажной сабли (приглушённый блик) | `0.18–0.28` |
| `Metal042A` / `Metal048A` | `gold_antique` / `brass` | Золотые монеты клада, компас, ступица штурвала, окантовка фонарей | `0.18–0.32` |
| `Leather030` | `leather_worn` | Рукоять сабли, ремни щита и сундука | `0.45–0.65` |
| `Fabric030` / `Fabric061` | `wool_coarse` / `linen` | Алое знамя, сложенный алый тент, свёрнутый парус и пергамент карты | `0.78–0.92` |
| `water_ripple` | `water_ripple` | Процедурная FFT-нормаль `T_Ground_WaterRipple_N` для моря и каскада | `0.06–0.14` |

### 3.3 Новые CC0 PBR-текстуры (без дублирования `sources.json`)

| ID | Библиотека | Лицензия | Назначение и микро-сторителлинг |
|---|---|---|---|
| `seaworn_sandstone_brick` | Poly Haven Textures | CC0-1.0 | Выеденный морской солью античный известняк руин форта и храма (замена размытого проекционного альбедо S4) |
| `castle_brick_01` | Poly Haven Textures | CC0-1.0 | Грубая старинная кладка бастиона СЗ-форта |
| `marble_01` | Poly Haven Textures | CC0-1.0 | Вторичный греческий мрамор для барабанов дорических колонн и бюста |
| `damp_beach_sand` | Poly Haven Textures | CC0-1.0 | Мокрая тёмная приливная полоса песка у шлюпки и бухты (гасит пересвет `sand-beach ΔE 9.09`) |
| `cliff_side` | Poly Haven Textures | CC0-1.0 | Слоистая скальная порода береговых обрывов на `K2×1.6` |
| `low_tide_rocks` | Poly Haven Textures | CC0-1.0 | Покрытые ракушками и тёмными водорослями скалы у подножия водопада и линии прибоя |
| `weathered_planks` | Poly Haven Textures | CC0-1.0 | Выбеленные солью доски обшивки и ящиков (вариативность к `Planks023A`) |
| `Planks039` | AmbientCG | CC0-1.0 | Тёмные просмолённые мокрые доски корпуса галеона, шлюпки и сходней |
| `Rock030` | AmbientCG | CC0-1.0 | Тёмный трещиноватый базальт западных и южных утёсов |
| `Rock020` | AmbientCG | CC0-1.0 | Гладкий мокрый камень под струями водопада (шероховатость `0.18–0.35`, ловит лунные блики) |
| `Rope001` | AmbientCG | CC0-1.0 | Плетёные пеньковые канаты шпиля, вант, бухт и обвязки частокола |
| `Leaking012A` | AmbientCG (Decal) | CC0-1.0 | DBuffer-подтёки сырости и прибрежного мха по стыку западной рамы `frame-002` |

---

## §4. Архитектура освещения и контроль читаемости зон (Lighting & ΔE76 Audit)

### 4.1 Бюджет освещения (`1` Directional Key + строго `6` Point Lights, `EV100 = 2.05`)

- **Время суток:** Ясная лунная эгейская ночь (`sarpedon-night`, DX12/SM6 + Lumen + TSR 100%, `histogram-fixed EV100 = 2.05`, `min = max = 4.14106`, `bias = 0.0`).
- **Направленный ключ (1 шт., тени ON):** rotation **`[-55, 30, 0]`**, `3.5 lux`, `colorLinear [0.60, 0.71, 0.97]`, `CSM distanceUU = 3600`, 2 каскада.
- **Небо (`SkyLight`):** `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, текущее `3.0` → целевой тюнинг **`3.2`** (`colorLinear [0.58, 0.70, 1.00]`) для мягкого подъёма проваленных теней западного леса (`forest-w` RGB `[12,14,8] → ~[20,24,18]`, `surround/map 0.385 → ~0.48–0.55`).
- **Точечные источники (строго 6 шт., тени OFF, все 5 практиков за рамой `\|X\| > 471.67` или `\|Y\| > 314.67`):**

| # | ID | Позиция `[X, Y, Z]` (UU) | Роль / источник | Цвет sRGB / Linear | Сила (cd) | Радиус (UU) | Мерцание (`amp` / `Hz`) | Примечание аудита |
|---|---|---|---|---|---|---|---|---|
| 1 | `moon-pool` | `[0, 0, 750]` (профиль) | Холодный лунный пул поля | `[0.82, 0.88, 1.00]` | `260` | `1250` | нет | Держит `mapY ≈ 105.3`, поле ярче окружения |
| 2 | `fire-fort` | `[-492.3, -400.0, 45.0]` | Костёр у руин форта (СЗ) | `#FF8A3D` | `30` | `460` | `0.18` / `6.0` | EN-22 PASS: стена форта не выжигается (`≥245 = 0%`) |
| 3 | `fire-brazier` | `[-600.0, 139.9, 90.0]` | Жаровня на ЮЗ утёсе | `#FF9A4A` | `140` | `180` | `0.50` / **`1.37`** | Rev 28: радиус не касается поля, декорреляция 1.37 Гц даёт G7 `3.39` (2..8) |
| 4 | `lantern-left` | `[-549.0, 30.0, 190.0]` | Фонарь у греческих руин (З) | `#FFA552` | `45` | `300` | `0.04` / `4.0` | EN-21 PASS (`G6 = 1.13`), дополнительно подсветит дорические колонны и статую |
| 5 | `lantern-bay` | `[-129.7, -397.7, 150.0]` | Фонарь на столбе бухты (С) | `#FFA552` | **`78`** *(было 95)* | `400` | `0.08` / `4.5` | Снижение `95 → 78 cd` убирает пересвет пляжа (`sand-beach ΔE 9.09 → ≤5.5`) при сохранении G6 ≥ 1.5 |
| 6 | `lantern-deck-se` | `[622.9, 228.1, 104.0]` | Палубный фонарь галеона (ЮВ) | `#FFA552` | `60` | `400` | `0.08` / `5.0` | Освещает стол сокровищ, ящики, корму и нижний край алого знамени |

*Примечание:* 3 остальных фонаря (`lantern-stern`, `lantern-rail`, `lantern-deck-n`) работают на **эмиссивном стекле + `NS_Env_LanternFlame`** без добавления PointLight (бюджет `1 + 6` строго соблюдён, `Jaccard < 0.5`).

### 4.2 Свет миниатюр (`heroLight`, Lighting Channel 1), `mapGrade` и туман

- **`heroLight` (`litPedestal: false`):** `H-key` `7.0 lux` `#FFF0E0` (`az +60°`, `el 42°`, `cones 22°/32°`, `spec 0.5`, `contactShadowLength 0.1`); `H-rim` `3.5 lux` `#A8C0FF` (`az +165°`, `el 22°`, `cones 16°/30°`, `spec 0.8`); `activeMul 1.15`, `breath 0.4 Hz ± 0.04` (заморожен в `-Bench`).
- **`mapGrade`:** `nightEV = -0.35`, `nightSaturation = 0.75`, `lift = 1.70`, `nightTintLinear = [0.97, 1.00, 1.05]`, `maskSaturation = 1.07`, `liftSaturation = 1.10`, `maskInverseTintLinear = [1.05, 0.996, 0.891]`.
- **`fog`:** В `lit3d` штатный туман скрыт (горизонт закрывает морское кольцо `M_EnvSea` с отражением ночного неба), а при откате `-EnvLayoutVariant=p5c` активируется `ExponentialHeightFog` (`startDistanceUU = 2900`, `endDistanceUU = 6000`, `heightZ = -400`, `density = 0.32`, `colorLinear [0.20, 0.255, 0.46]`, volumetric OFF).

### 4.3 Аудит рисков разделения соседних зон (`ΔE76 ≥ 23.2`)

| Соседняя пара зон | Исходный `ΔE76` (`zoneIconSrgb`) | Факт K1 packaged (`EN-25`) | Риск и контрмера |
|---|---|---|---|
| **`blue` (`#90AABB`) ↔ `purple` (`#B182A2`)** | `29.74` | **`25.14` (PASS ≥ 23.2)** | Главная критическая пара Сарпедона (`S20–S24`, `S29–S30`, `S28–S34`). Сильный тёплый разлив от `fire-brazier`/`lantern-left` сближает их — радиус `fire-brazier` жёстко ограничен `180 UU` и пивот вынесен на `X = -600`. |
| **`red` (`#A43839`) ↔ `brown` (`#8C6034`)** | `32.85` | `> 28.0` (PASS) | Граница кормы и передней палубы (`S06–S15`, `S07–S15`). Контроль: не завышать красный канал в `lantern-deck-se`. |
| **`yellow` (`#DCC88E`) ↔ `brown` (`#8C6034`)** | `39.24` | `> 33.0` (PASS) | Тройные клетки `S22`/`S25`; золотое кольцо досягаемости `#FFC857` защищено тёмной обводкой `#14110C` `1.5 UU` (`ringDL50 = 36.5 ≥ 30`). |

---

## §5. Живое движение, VFX и эмбиент-звук (Live Motion, VFX & Ambient SFX)

### 5.1 Наружные Niagara VFX, шейдерное движение и `reducedMotion`

Все эмиттеры строго за контуром `\|X\| ≤ 471.67, \|Y\| ≤ 314.67`, работают на CPU с детерминированным `warmupS = 1.5`, замораживаются в `-Bench` и отключаются/замораживаются при `reducedMotion: "off" | "freeze"`:

- **Слоистый огонь (`EN-22`, 2 точки — `fire-fort` и `fire-brazier`):** 4 системы на каждый очаг — ядро `NS_Env_FireCore` (жёлто-золотое, без пересвета красного `≤ 5%`), языки `NS_Env_FireTongues`, угольки `NS_Env_FireEmbers` (CC BY 4.0 SoftTofuVFX), тонкий ночной дым `NS_Env_FireSmoke`.
- **Огоньки 6 фонарей (`EN-21`):** `NS_Env_LanternFlame` внутри каждого из 6 корпусов + физическое покачивание `lantern-rail` (`swayDeg: 4.0`, `swayHz: 0.4`, ось X).
- **Водопад и прибой (`EN-19`):** шейдер течения `M_EnvWaterfall` на `SM_Env_S_Cascade` (`G7 = 25.8–28.5%`) + 3 эмиттера брызг `NS_Env_FallsSpray` (`falls-mist-1/2/3`) у подножия + шейдер ночного моря `M_EnvSea` (`WaterMaterials` CC BY 4.0 + `T_Ground_WaterRipple_N`).
- **Ветер (WPO `MPC_EnvScene`):** алое знамя `banner-ship` (поднять амплитуду WPO до целевого `G7 = 6–12%` в packaged), кроны западных деревьев и прибрежная пальма (`tree*`, `bush*`, `G7 = 8.5–12.5%`).
- **Ночная жизнь:** 2 деликатных эмиттера светлячков `NS_Env_FirefliesDot` в глубоком западном лесу (`X ≈ -700`, `≥ 120 UU` от фонарей, без гало).

### 5.2 Амбиент-звук (`docs/game-design/audio/02-audio-design.md` §4.8)

- **Шина:** `Ambience` (громкость по умолчанию 60%, `−4 дБ` в бою, `−10 дБ` на паузе, mute в `-Bench` и при `reducedMotion`).
- **Стерео-постель (петля 90 с, `−38 LUFS`):** ровный ночной эгейский прибой с широкой стереобазой + мягкий шум южного трёхструйного водопада (панорама по центру-чуть-влево `−0.12`).
- **Точечные one-shots (макс. 3 одновременно, `−30 ± 3 LUFS`, фиксированная панорама):**
  1. Треск костра форта и жаровни (панорама `−0.75`, периодические мягкие всполохи раз в `18–45 с`).
  2. Скрип корабельных снастей/дерева галеона + мягкий хлопок алого знамени в такт ветру `0.35 Гц` (панорама `+0.75`, раз в `22–50 с`).
  3. Далёкие ночные чайки / звон корабельной цепи у борта (панорама `+0.45`, раз в `75–160 с`).
- **Строгий запрет:** никаких пушечных выстрелов или звона клинков (конфликт с боевыми сигналами `SFX_Combat`).
- **Музыкальная совместимость:** тоника **A** (*A Aeolian* — эгейские щипковые и низкая перкуссия); частотное «окно» в музыке: приглушить диапазон `200–800 Гц` под шум прибоя/водопада и `> 6 кГц` под треск огня и сверчков.

---

## §6. Полный комплект пропсов (Complete Prop Kit — 38 пропсов)

Все габариты даны в реальных метрах `sizeM = [Ш, Г, В]` → игровая высота `H_UU = H_m × 30` (`MAP_KIT_HEIGHT_FACTOR = 0.3`; герой `1.8 м = 55 UU`).

| # | Ключ (`key`) | Название (RU / EN) | Роль | Приор. | `sizeM` → `H (UU)` | Размещение | Трис max | Маршрут (`acquisition`) | Источники (`sourcingKeys`) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `pirate-galleon-hull` | Корпус и такелаж пиратского галеона / Weathered wooden pirate galleon hull and mast rigging | `backdrop` | P0 | `3.2×11.0×6.2` → `186` | `perimeter_e` | 38000 | `reuse_existing` | `envkit-sarp-ship`, `ph-dutch-ship-large-01`, `ph-dutch-ship-medium` |
| 2 | `broadside-iron-cannon` | Бортовая чугунная пушка / Broadside dark cast-iron naval cannon on wooden carriage | `hero` | P0 | `0.85×2.2×0.95` → `28.5` | `perimeter_e` | 6500 | `reuse_existing` | `envkit-sarp-cannon`, `ph-cannon-01` |
| 3 | `crimson-ship-banner` | Алое корабельное знамя / Tattered crimson-and-gold pirate ship banner | `animated` | P0 | `0.95×0.15×3.6` → `108` | `perimeter_e` | 3500 | `reuse_existing` | `envkit-sarp-banner`, `sf-long-banner` |
| 4 | `island-fort-ruin` | Руина каменного форта / Weathered stone island fort bastion ruin | `backdrop` | P0 | `4.2×3.4×3.8` → `114` | `perimeter_nw` | 18000 | `reuse_existing` | `envkit-sarp-fort`, `ph-modular-fort-01` |
| 5 | `doric-temple-ruin-columns` | Руины греческих дорических колонн / Fractured Greek Doric temple marble columns | `hero` | P0 | `2.6×1.8×3.4` → `102` | `perimeter_w_nw` | 12000 | `free_direct` | `sf-doric-order-columns`, `sf-corinthian-column` |
| 6 | `petrified-medusa-statue` | Окаменевшая античная статуя / Petrified classical Greek stone statue (Medusa victim) | `hero` | P0 | `0.8×0.8×2.05` → `61.5` | `perimeter_w` | 10000 | `free_kitbash` | `sf-medusa-statue`, `sf-caryatid-greece` |
| 7 | `timber-palisade-wall` | Деревянный частокол форта / Sharpened weathered timber palisade wall | `backdrop` | P0 | `4.5×0.5×2.6` → `78` | `perimeter_nw_w` | 9000 | `reuse_existing` | `envkit-sarp-palisade`, `sf-palisade-logs` |
| 8 | `ship-deck-lantern` | Корабельный и портовый фонарь / Wrought-iron and brass maritime lantern head | `animated` | P0 | `0.45×0.45×0.85` → `25.5` | `perimeter_n_w_e` | 3500 | `reuse_existing` | `envkit-sarp-lantern`, `ph-wooden-lantern-01`, `ph-lantern-01` |
| 9 | `fort-campfire-pit` | Кострище у руин форта / Stone-ringed island campfire pit with charred logs | `animated` | P0 | `1.3×1.3×0.55` → `16.5` | `perimeter_nw` | 3500 | `reuse_existing` | `envkit-sarp-campfire`, `ph-stone-fire-pit`, `fab-stylish-fire-vfx` |
| 10 | `iron-cliff-brazier` | Железная жаровня на скальном столбе / Wrought-iron cliffside fire brazier on timber-rock post | `animated` | P0 | `0.95×0.95×1.65` → `49.5` | `perimeter_sw` | 4500 | `free_kitbash` | `sf-iron-fire-brazier`, `ph-stone-fire-pit`, `fab-stylish-fire-vfx` |
| 11 | `south-cliff-waterfall-cascade` | Трёхструйный южный водопад / Three-stream nocturnal cliffside waterfall cascade and foam | `animated` | P0 | `7.8×2.2×4.0` → `-120` *(вниз)* | `perimeter_s_drop` | 2200 | `reuse_existing` | `envkit-sarp-cascade`, `fab-water-materials`, `fab-softtofu-vfx` |
| 12 | `timber-wharf-pilings` | Деревянные сваи пристани / Barnacle-encrusted tarred timber wharf pilings | `backdrop` | P0 | `0.45×0.45×2.8` → `≤22` *(над Z=0)* | `perimeter_n_s_low` | 3000 | `reuse_existing` | `envkit-sarp-piles`, `ph-modular-wooden-pier` |
| 13 | `coastal-cliff-island-base` | Скальное основание и обрывы острова / Nocturnal coastal basalt and limestone cliff base | `backdrop` | P0 | `16.0×10.0×4.5` → `-135` *(юбка)* | `perimeter_all_skirt` | 35000 | `reuse_existing` | `envkit-sarp-island`, `ph-coastal-cliff-01`, `ph-coastal-cliff-02`, `ph-coastal-cliff-04` |
| 14 | `dark-coastal-oak-tree` | Прибрежный дуб и средиземноморская сосна / Dark nocturnal Mediterranean oak and coastal pine tree | `animated` | P0 | `4.2×4.2×6.0` → `180` | `perimeter_w_nw` | 65000 | `free_direct` | `ph-island-tree-01`, `ph-island-tree-02`, `ph-pine-tree-01` |
| 15 | `shipwrecked-rowboat` | Разбитая шлюпка на пляже бухты / Weathered wrecked wooden ship rowboat half-buried in cove sand | `hero` | P1 | `1.45×3.6×0.85` → `25.5` | `perimeter_n` | 6500 | `free_direct` | `sf-old-boat`, `sf-victorian-row-boat`, `sf-stern-ss-rifle` |
| 16 | `wooden-ship-capstan` | Корабельный деревянный шпиль / Six-spoke wooden ship anchor capstan winch | `hero` | P1 | `1.8×1.8×1.25` → `37.5` | `perimeter_e` | 5500 | `free_direct` | `sf-ship-capstan` |
| 17 | `captains-chart-table` | Капитанский стол с картой и кладом / Weathered timber captain deck table with map, compass and coins | `hero` | P1 | `1.8×1.1×0.85` → `25.5` | `perimeter_e_se` | 6000 | `free_kitbash` | `ph-wooden-table-01`, `ph-seadogs-compass`, `ph-treasure-chest`, `sf-pile-of-coins` |
| 18 | `pirate-treasure-chest` | Сундук с пиратскими сокровищами / Ironbound oak pirate treasure chest brimming with gold coins | `hero` | P1 | `1.0×0.65×0.68` → `20.4` | `perimeter_e_n` | 5500 | `free_kitbash` | `ph-treasure-chest`, `sf-spilled-gold-hoard`, `sf-pile-of-coins` |
| 19 | `wooden-cargo-barrels` | Дубовые корабельные бочки / Weathered oak ship cargo and gunpowder barrels | `dressing` | P1 | `0.72×0.72×0.96` → `28.8` | `perimeter_n_e_nw` | 3500 | `reuse_existing` | `envkit-sarp-barrel`, `ph-wooden-barrels-01`, `ph-wine-barrel-01` |
| 20 | `slatted-cargo-crates` | Корабельные грузовые ящики / Weathered slatted timber maritime supply crates | `dressing` | P1 | `0.95×0.95×0.85` → `25.5` | `perimeter_e_n` | 2800 | `reuse_existing` | `envkit-sarp-crates`, `ph-wooden-crate-01`, `ph-wooden-crate-02` |
| 21 | `coiled-mooring-rope` | Бухты корабельного каната / Heavy coiled hemp ship mooring hawser | `dressing` | P1 | `0.85×0.85×0.35` → `10.5` | `perimeter_e_n_s` | 2500 | `reuse_existing` | `envkit-sarp-rope` |
| 22 | `coastal-mossy-boulders` | Прибрежные скальные валуны / Wet coastal mossy boulders and shore rock clusters | `dressing` | P1 | `1.8×1.5×1.15` → `34.5` *(Ю ≤22)* | `perimeter_all_outer` | 4000 | `reuse_existing` | `envkit-sarp-rock`, `ph-coast-rocks-01`, `ph-coast-rocks-02`, `ph-rock-moss-set-01` |
| 23 | `iron-ship-anchor` | Тяжёлый железный корабельный якорь / Corroded forged-iron admiralty ship anchor | `hero` | P1 | `1.2×0.65×1.75` → `52.5` *(накл. ≤24)* | `perimeter_n_se` | 3500 | `free_direct` | `sf-anchor-isprogfun`, `sf-medieval-anchor` |
| 24 | `coconut-beach-palm` | Прибрежная эгейская пальма / Curved coastal coconut and Mediterranean palm tree | `animated` | P1 | `3.2×3.2×5.4` → `162` | `perimeter_ne_n` | 14000 | `free_direct` | `sf-coconut-palm`, `fab-date-palm-barsh` |
| 25 | `wooden-gangplank-bridge` | Дощатые сходни причала / Weathered timber ship gangplank and jetty walkway | `backdrop` | P1 | `1.4×3.8×0.35` → `10.5` | `perimeter_e_n` | 3200 | `free_kitbash` | `ph-modular-wooden-pier` |
| 26 | `ship-helm-wheel` | Штурвал пиратского галеона / Carved hardwood ship steering helm wheel | `hero` | P1 | `1.1×0.55×1.35` → `40.5` | `perimeter_e` | 4000 | `free_direct` | `sf-ship-wheel` |
| 27 | `greek-ruin-architrave-blocks` | Обломки античного антаблемента / Tumbled Greek temple limestone architrave and frieze blocks | `dressing` | P1 | `2.2×1.2×0.75` → `22.5` | `perimeter_w_nw` | 4000 | `free_kitbash` | `sf-ancient-corinth`, `sf-doric-order-columns` |
| 28 | `coastal-fern-undergrowth` | Папоротники и кустарник дубравы / Nocturnal coastal ferns and wild island scrub undergrowth | `animated` | P1 | `1.2×1.2×0.75` → `22.5` | `perimeter_w_nw_s` | 3500 | `reuse_existing` | `ph-fern-02`, `ph-shrub-01`, `ph-shrub-02` |
| 29 | `ship-cannonball-rack` | Пирамида пушечных ядер в раме / Wooden garland rack with stacked cast-iron cannonballs | `dressing` | P2 | `0.7×0.7×0.45` → `13.5` | `perimeter_e` | 1500 | `blender_procedural` | `proc-sarp-cannonball-rack` |
| 30 | `greek-terracotta-amphora` | Античные греческие амфоры / Weathered ancient Greek terracotta neck amphorae | `dressing` | P2 | `0.45×0.45×0.85` → `25.5` | `perimeter_w_n` | 2500 | `free_direct` | `sf-cleveland-neck-amphora`, `ph-antique-ceramic-vase-01`, `ph-ceramic-vase-03` |
| 31 | `broken-classical-marble-bust` | Поваленный мраморный античный бюст / Fallen weathered classical marble bust in ruins | `dressing` | P2 | `0.45×0.35×0.65` → `19.5` | `perimeter_w` | 3500 | `free_direct` | `ph-marble-bust-01` |
| 32 | `pirate-cutlass-and-shield` | Абордажная сабля и щит у лагеря / Weathered pirate cutlass saber and ancient kite shield | `dressing` | P2 | `0.65×0.25×1.05` → `31.5` | `perimeter_nw_e` | 3000 | `free_direct` | `ph-wooden-handle-saber`, `ph-kite-shield` |
| 33 | `wooden-deck-buckets` | Деревянные палубные вёдра / Iron-banded wooden ship swabbing buckets | `dressing` | P2 | `0.38×0.38×0.42` → `12.6` | `perimeter_e_n` | 1800 | `free_direct` | `ph-wooden-bucket-01`, `ph-wooden-bucket-02` |
| 34 | `beach-driftwood-snags` | Прибрежный плавник и коряги / Salt-bleached beach driftwood trunks and dead branches | `dressing` | P2 | `2.2×0.75×0.55` → `16.5` | `perimeter_n_w_s` | 3500 | `free_direct` | `ph-dead-tree-trunk`, `ph-dead-tree-trunk-02`, `ph-bark-debris-01` |
| 35 | `sea-conch-and-pebbles` | Морские раковины и прибрежная галька / Aegean conch shells and wet beach pebble clusters | `dressing` | P2 | `0.65×0.65×0.18` → `5.4` | `perimeter_n_s_low` | 1500 | `free_kitbash` | `ph-lambis-shell`, `ph-sand-rocks-small-01` |
| 36 | `ruin-climbing-ivy` | Плющ на руинах и частоколе / Trailing coastal ivy vines over fort ruins and columns | `dressing` | P2 | `1.8×0.45×2.2` → `66` | `perimeter_nw_w` | 3500 | `reuse_existing` | `fab-vine-plants`, `sf-modular-vines` |
| 37 | `crimson-awning-drape` | Сложенный алый парус-тент / Folded crimson-and-gold sailcloth awning on aft rail | `dressing` | P2 | `1.4×3.2×0.75` → `22.5` | `perimeter_se` | 2400 | `blender_procedural` | `proc-sarp-crimson-awning` |
| 38 | `wet-coastal-algae-decal` | Декали мокрой кромки, пены и мха у рамы / DBuffer wet tide-line, sea foam and frame-edge moss decal | `dressing` | P2 | `2.5×2.5×0.05` → `1.5` | `perimeter_frame_seam` | 200 | `blender_procedural` | `proc-sarp-wet-decal` |

**Сводка маршрутов (38/38):** `reuse_existing: 16` · `free_direct: 12` · `free_kitbash: 7` · `blender_procedural: 3` · `custom_tripo: 0` (нулевой расход кредитов Tripo!).

---

## §7. Каталог реалистичных бесплатных 3D-ассетов (Verified Free 3D Sourcing)

> **Гейт NoAI и проверка Sketchfab (`sketchfabPreImportGate`):** Паки с флагом NoAI (`Megaplant_Library`, `StyleHex_Studio`, Quixel Megascans, NelloF Age of Sail ship) строго исключены. Все 39 моделей Poly Haven CC0 и 12 новых текстур Poly Haven/AmbientCG CC0 верифицированы по живому API `2026-12-04`. Все 20 кандидатов Sketchfab прошли проверку `isDownloadable=true`, лицензии (`CC0-1.0` / `CC BY 4.0`), отсутствие тегов `noai`/`stylized`/`cartoon`/`lowpoly` в результатах живого поиска API v3 и `HTTP 200` через `sketchfab.com/oembed`. Перед скачиванием любого Sketchfab-меша обязательна повторная проверка массива `tags` через `/v3/models/<uid>` на отсутствие `noai` (при отклонении — откат на указанный на том же пропсе CC0 Poly Haven / проектный EnvKit).

### 7.1 Главные проверенные внешние модели (полный список URL и авторов — в [sourcing.json](sourcing.json))

| Ключ | Название и автор | Библиотека | Лицензия | Пропсы (`targetPropKeys`) |
|---|---|---|---|---|
| `ph-dutch-ship-large-01` | Dutch Ship Large 01 (James Ray Cock, Rico Cilliers) | Poly Haven | CC0-1.0 | `pirate-galleon-hull` |
| `ph-cannon-01` | Cannon 01 (James Ray Cock) | Poly Haven | CC0-1.0 | `broadside-iron-cannon` |
| `ph-modular-fort-01` | Modular Fort 01 (Rico Cilliers) | Poly Haven | CC0-1.0 | `island-fort-ruin` |
| `ph-modular-wooden-pier` | Modular Wooden Pier (Rico Cilliers) | Poly Haven | CC0-1.0 | `timber-wharf-pilings`, `wooden-gangplank-bridge` |
| `ph-coastal-cliff-01/02/04` | Coastal Cliff 01 / 02 / 04 (Rico Cilliers и др.) | Poly Haven | CC0-1.0 | `coastal-cliff-island-base` |
| `ph-coast-rocks-01/02` | Coast Rocks 01 / 02 (Rob Tuytel, Rico Cilliers) | Poly Haven | CC0-1.0 | `coastal-mossy-boulders` |
| `ph-island-tree-01/02`, `ph-pine-tree-01` | Island Tree 01 / 02, Pine Tree 01 | Poly Haven | CC0-1.0 | `dark-coastal-oak-tree` |
| `ph-treasure-chest`, `ph-seadogs-compass` | Treasure Chest, Seadogs Compass | Poly Haven | CC0-1.0 | `pirate-treasure-chest`, `captains-chart-table` |
| `ph-marble-bust-01` | Marble Bust 01 | Poly Haven | CC0-1.0 | `broken-classical-marble-bust` |
| `sf-doric-order-columns` | Doric Order Columns - Asset Pack (Oneironauticus, `e27b5b5c…`) | Sketchfab | CC BY 4.0 | `doric-temple-ruin-columns`, `greek-ruin-architrave-blocks` |
| `sf-medusa-statue` / `sf-caryatid-greece` | Medusa Statue (Igrium, `050017bf…`), Caryatid (3Dystopia, `fc0ac58d…`) | Sketchfab | CC BY 4.0 | `petrified-medusa-statue` |
| `sf-ship-capstan` / `sf-ship-wheel` | Capstan / Anchor Winches (`e8537c1d…`), Ship Wheel (`eda936bf…`) | Sketchfab | CC BY 4.0 | `wooden-ship-capstan`, `ship-helm-wheel` |
| `sf-stern-ss-rifle` / `sf-old-boat` | Stern Of SS Rifle (Scottish Maritime Museum, `a985cbd6…`), Old Boat (`a9ce4ca0…`) | Sketchfab | **CC0-1.0** / CC BY 4.0 | `shipwrecked-rowboat` |
| `sf-cleveland-neck-amphora` | 1970.16 Neck Amphora (Cleveland Museum of Art, `0bb2525b…`) | Sketchfab | **CC0-1.0** | `greek-terracotta-amphora` |
| `sf-anchor-isprogfun` | Anchor (isprogfun, `c9ba1a9f…`) | Sketchfab | CC BY 4.0 | `iron-ship-anchor` |
| `sf-coconut-palm` | Coconut Palm (evolveduk, `26e787f2…`) | Sketchfab | CC BY 4.0 | `coconut-beach-palm` |

---

## §8. Интеграция в UE5 и чек-лист приёмки (S08 Profile Upgrade & QA Checklist)

### 8.1 Актуальные параметры и целевые правки `S08ArtBoardProfiles.json` (`sarpedon-original` / `sarpedon-night`)

```json
{
  "lightProfile": {
    "id": "sarpedon-night",
    "units": { "point": "candelas", "directional": "lux" },
    "directional": { "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0], "intensity": 3.5, "colorLinear": [0.60, 0.71, 0.97], "castShadows": true, "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.08 } },
    "sky": { "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome", "lowerHemisphereIsBlack": false, "intensity": 3.2, "colorLinear": [0.58, 0.70, 1.00] },
    "fog": { "colorLinear": [0.09, 0.14, 0.25], "density": 0.26, "heightFalloff": 0.24, "heightZ": -250, "startDistanceUU": 2860, "endDistanceUU": 6400, "maxOpacity": 0.62 },
    "mapGrade": { "nightEV": -0.35, "nightSaturation": 0.75, "lift": 1.70, "nightTintLinear": [0.98, 1.00, 1.04], "maskSaturation": 1.07, "liftSaturation": 1.10, "maskInverseTintLinear": [1.05, 0.996, 0.891] },
    "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
    "heroLight": { "enabled": true, "litPedestal": false, "key": { "lux": 7.0, "colorSrgb": "#FFF0E0", "azimuthDeg": 60, "elevationDeg": 42, "specularScale": 0.42, "contactShadowLength": 0.1 }, "rim": { "lux": 3.5, "colorSrgb": "#A8C0FF", "azimuthDeg": 165, "elevationDeg": 22, "specularScale": 0.78 } },
    "points": [{ "name": "moon-pool", "role": "cool", "at": [0.0, 0.0, 750], "intensity": 260, "radiusUU": 1250, "colorLinear": [0.76, 0.84, 1.00] }]
  },
  "boardDraft": {
    "id": "sarpedon-original",
    "surface": "map-image",
    "light": "sarpedon-night",
    "k1DistanceMul": 1.25,
    "mapFrame": { "kit": "frame-002" },
    "mapImage": { "srcSize": [1337, 866], "uuPerPx": 0.6666667, "frameUU": 24 },
    "expect": { "spaces": 38, "edges": 61, "zones": ["blue", "brown", "green", "purple", "red", "yellow"], "starts": 4 },
    "conceptPaste": {
      "mode": "lit3d",
      "lights": [
        { "id": "fire-fort", "loc": [-492.3, -400.0, 45.0], "colorSrgb": "#FF8A3D", "intensityCd": 30, "radius": 460, "flicker": { "amp": 0.18, "hz": 6.0 } },
        { "id": "fire-brazier", "loc": [-600.0, 139.9, 90.0], "colorSrgb": "#FF9A4A", "intensityCd": 140, "radius": 180, "flicker": { "amp": 0.50, "hz": 1.37 } },
        { "id": "lantern-left", "loc": [-549.0, 30.0, 190.0], "colorSrgb": "#FFA552", "intensityCd": 45, "radius": 300, "flicker": { "amp": 0.04, "hz": 4.0 } },
        { "id": "lantern-bay", "loc": [-129.7, -397.7, 150.0], "colorSrgb": "#FFA552", "intensityCd": 78, "radius": 400, "flicker": { "amp": 0.08, "hz": 4.5 } },
        { "id": "lantern-deck-se", "loc": [622.9, 228.1, 104.0], "colorSrgb": "#FFA552", "intensityCd": 60, "radius": 400, "flicker": { "amp": 0.08, "hz": 5.0 } }
      ]
    }
  }
}
```

### 8.2 Чек-лист приёмки (Gates T1–T5 / D1–D6 / G2 / G4 / G5 / G7 / G8)

- [ ] **Топология и плита:** 38 клеток, 61 ребро, 4 старта (`S20`/`S32`/`S03`/`S14`) без изменений; `0` пропов/эмиттеров внутри `\|X\| ≤ 471.67, \|Y\| ≤ 314.67`.
- [ ] **Ближняя полоса и окклюзия:** на Юге (`Y > 312.67, \|X\| < 469.67`) все объекты строго `≤ 25 UU`; зазор OBB от всех 38 кругов `≥ 4 px` на `K1` и всех зумах.
- [ ] **Закрытие хвостов P10b:** `EN-23` `ssimShipPoly ≥ 0.46` (было `0.4446`), `EN-20` `IoU ≥ 0.60` и `G7 ≥ 6%`, `G4` `ssimQuarter ≥ 0.49` и `sand-beach ΔE ≤ 5.5` (было `9.09`), `G2` `frame-west-K2x1p6 gapLines = 0` (было `4`).
- [ ] **Читаемость `G5` / `D1–D6`:** `blue-purple ΔE76 ≥ 23.2` (удержать `~25.1`), `ringDL50 ≥ 30`, пересвет `≥ 245` на борту/форте `≤ 0.5%`, `D4edge ≥ 1.15`, `litPedestal: false`.
- [ ] **Производительность `G8`:** K1 GPU `≤ 3.50 ms` (цель `≤ 2.85 ms` после PBR-апгрейда), K2×1.6 `≤ 3.80 ms`, суммарный полигонаж инстансов `≤ 450k` tris, `60 FPS`.
- [ ] **NoAI и Art Hub:** `0` NoAI-ассетов в раскладке; `npx vitest run art-hub/__tests__/map-kits.test.ts` — 100% PASS.
