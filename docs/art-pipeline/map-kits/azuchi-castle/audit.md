# Аудит карты и производственный план: Замок Адзути (Azuchi Castle)

- **Слаг / Map ID:** `azuchi-castle` *(scrapedId: 13; `azuchi-castle.topology.json` — планируется)*
- **Набор / Герои:** *Sun's Origin* — **Oda Nobunaga**, **Tomoe Gozen** (2 игрока, компактная дуэльная доска `sm`, `400×230 мм`)
- **Дата аудита:** 2026-12-04
- **Эталон качества:** Мармореаль (`ENV-U16`, `bench-K1-1920x1080.jpg`) + база UE5 `Soho Review-28`
- **Референс эскиза (вне git, ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/0LiAoqfEGJCBNpApi2UGZ.webp` (`1337×742 px`)
- **Связанные файлы:** [map.json](map.json) · [props.json](props.json) · [sourcing.json](sourcing.json)

---

## §1. Аудит локации, эскиза и механик (Location & Sketch Audit)

### 1.1 Историческая идентичность и детальное чтение официального эскиза (`azuchi-castle.webp`)

Замок Адзути (1576–1579, провинция Оми, берег озера Бива) — первая монументальная каменная цитадель Японии эпохи Сэнгоку, возведённая Одой Нобунагой. Официальная иллюстрация (`1337×742 px`) показывает **горизонтальный архитектурный разрез знаменитого полого многоярусного центрального атриума *тэнсю***, окружённого верхними лаковыми галереями и залами с татами:

1. **Центральный углублённый атриум-колодец (Dark Hinoki Atrium — зоны `violet #322F48` и `brown #64442E`):**
   - Нижний ярус выстлан тёмными промасленными досками кипариса *хиноки* и огорожен ломаными перегородками с белёной штукатуркой *сиккуй*.
   - **Главная доминанта центра:** квадратный приподнятый подиум в тёмной окантовке с золотыми угловыми навершиями, внутри которого возвышается **миниатюрная ярусная деревянная пагода-святилище (*хото*)** — историческая отсылка к полому четырёхъярусному атриуму подлинного Адзути.
   - **Вертикальные связи:** две длинные **деревянные приставные лестницы** перекинуты из нижнего колодца на верхние галереи (западная ведёт к жёлто-индиговой клетке, восточная — к багряной галерее), плюс короткая деревянная лестница на юге спускается прямо в южный коридор татами.
   - **Две стойки самурайских доспехов с напольными подсвечниками *сёкудай*:**
     - *СЗ угол атриума:* полный **тёмно-синий (индиго) доспех *до-мару* / *о-ёрой*** на светлой подложке в окружении двух горящих подсвечников.
     - *ЮВ угол атриума:* **алый лакированный доспех *акадзонаэ*** на багряном полу в окружении двух подсвечников.
   - У восточной стены атриума стоит низкий лакированный оружейный сундук/стойка; на западном верхнем уступе — деревянная консоль.
2. **Северная багряно-лаковая галерея (Crimson Lacquer Gallery — зоны `orange #AD592F` с узором облаков и `red #7F2A2E` с узором *асаноха* / кубов):**
   - Весь верхний северный край доски покрыт **насыщенными киноварно-лаковыми досками** вдоль галереи, вдоль наружной стены которой выстроен ритмичный ряд из **7 горящих напольных подсвечников *сёкудай***, дающих тёплые золотые блики на полу.
   - **СВ-альков (*Токонома* / Ставка Нобунаги):** на правом верхнем углу видны **вертикальная расписная ширма *бёбу* / *цуитатэ*** с золотисто-тушевым горным пейзажем и сосной, **низкий лакированный письменный столик *фудзукуэ*** со свитком и тушечницей и пара подсвечников.
   - **Три широкие деревянные лестницы** соединяют северную лаковую галерею с западным крылом (СЗ), центральным колодцем (С-центр) и восточным крылом татами (СВ).
3. **Западное, южное и восточное крылья залов татами (Tatami Wings — зоны `purple #BDAFC4` с ромбами, `biege #F7DBBD` с плетением татами и `green #84AC6D` с узором волн *сэйгайха*):**
   - Тёплые светлые плетёные циновки **татами** с тёмной тканевой каймой *хэри*, разделённые пропилами направляющих раздвижных дверей *сёдзи* / *фусума*.
   - **Западный зал (`purple`):** низкий тёмно-лаковый столик с чайным/писчим подносом и **фиолетовая шёлковая подушка *дзабутон*** рядом; через западные окна косо падают длинные тёплые полосы вечернего света.
   - **Южный коридор (`biege`, 3 клетки):** самый светлый участок всей плиты (`L* = 89.0`!), вдоль южной кромки расставлены **3 напольных подсвечника *сёкудай***.
   - **Восточный зал (`green`, Старт 1 в ЮВ углу):** крыло татами с **2 подсвечниками** вдоль восточной стены, а у южного обреза — **тёмный лакированный алтарный столик-консоль с бронзовой курильницей *коро* и парой свечей**; по циновкам ложатся косые тени кроны и свесов крыши.
4. **Стартовые позиции и зачистка логотипа:**
   - **Старт `1`** — ЮВ зелёная клетка татами; **Старт `2`** — левая-нижняя тёмно-синяя (`violet`) клетка центрального атриума под западной лестницей.
   - Логотип **`UNMATCHED | AZUCHI CASTLE`** в левом нижнем углу (`biege/purple` угол) при запекании 4K-плиты аккуратно закрашивается продолжением плетёных татами и тёмной каймы *хэри*.

### 1.2 Топология и официальные игровые механики (*Sun's Origin*)

| Параметр | Значение |
|---|---|
| Формат плиты | Компактная дуэльная `sm` (`400×230 мм`), исходник `1337×742 px` → **`891.333 × 494.667 UU`** при `2/3 UU/px` |
| Клетки / зоны / старты | **31 клетка**, **8 зон** (`orange`, `yellow`, `red`, `violet`, `brown`, `purple`, `biege`, `green`), **2 старта** (`1`, `2`) |
| Спецмеханики самой доски | **Отсутствуют** (проверено по официальному буклету Restoration Games *Sun's Origin*): нет дверей, односторонних стрелок или жетонов предметов — вся тактическая острота задана многоуровневой схемой узких проходов и перекрытия зон. |
| Связь с механиками героев | **Oda Nobunaga** (флангование 2 Почётными стражами + бонус `+1` к картам союзников в его зоне) и **Tomoe Gozen** (урон при выходе вражеского героя из её зоны *Attack of Opportunity*) делают **безупречную читаемость границ всех 8 зон и мультизонных клеток** критичнейшим геймплейным требованием! |
| Статус топологии в репозитории | Фикстура `backend/prisma/fixtures/boards/azuchi-castle.topology.json` отсутствует (следующий шаг после аудита). |

---

## §2. Пространственная анатомия и диорама (Spatial & Diorama Anatomy)

### 2.1 Компактная геометрия плиты `sm` на подносе `T2`

В отличие от стандартных 4-игроковых карт (`1337×866 px`), **Замок Адзути — компактная 2-игроковая доска (`1337×742 px`)**, что даёт более глубокие северную и южную полки на стандартном подносе `T2`:

| Слой | Координаты / размер в UE5 | Правила и реализация |
|---|---|---|
| **Игровая 4K-плита (`map-image`)** | **`891.333 × 494.667 UU`** (`1337×742 px` × `2/3 UU/px`), `|X| ≤ 445.667`, `|Y| ≤ 247.333`, `Z = -0.5 UU` | `T_AzuchiCastle_Map_BC_4K` (`4096×4096`, sRGB, Lanczos + subtle unsharp, логотип в ЮЗ углу зачищен) + `GameMask_4K` (+6 px ореол) + `GameSDF_4K` + `SpaceID_4K`. Вся внутренняя утварь (атриум, пагода, доспехи, лестницы, ширма, столики, свечи) остаётся строго на 4K-плите — 0 3D-препятствий на поле. |
| **Рамка диорамы (`ASSET-MAP-FRAME-002`)** | `frameUU = 24 UU`, внешний контур **`|X| ≤ 469.667`, `|Y| ≤ 271.333`** | 20 модулей тёмного состаренного дерева (`M_MapFrameWood`, `valueScaleSrgb 0.7`, `saturation 0.75`) + железные скобы (`MI_MapFrame002_Iron`, `+2 UU`, `ΔL* = 19.8`). Масштаб по Y адаптируется под `494.667 UU` плиты. |
| **Поднос `T2` и четыре полки** | `halfX = 780`, `halfY = 470`, `offsetY = -45 UU` (`Y ∈ [-515, +425]`), `top Z = -3 UU` | **Север (`-Y`) = `243.67 UU`** *(+41.3 UU к Мармореали!)* · **Юг (`+Y`) = `153.67 UU`** *(+41.3 UU!)* · **Запад/Восток (`±X`) = `310.33 UU`**. |

### 2.2 Композиция четырёх сторон периметра (снаружи `ASSET-MAP-FRAME-002`)

1. **Северный фланг (`Y = -273..-515`, глубина `243.67 UU`, силуэт до `225–245 UU`):**
   - *Дальний силуэт:* монументальный внешний карниз верхнего яруса тэнсю — загнутые керамические кровли `tenshu-curved-eaves-roof`, белая крепостная стена `shikkui-plaster-wall-bay` с бойницами *сама* и тёмно-кедровым цоколем, а по центру оси — позолоченная многоярусная башенка-святилище `atrium-pagoda-shrine` (эхо центральной пагоды на эскизе).
   - *Галерея и альков (`Y = -290..-390`):* наружная деревянная галерея `engawa-veranda-railing` с тёплыми раздвижными экранами `shoji-sliding-screen`, золотой ширмой `golden-byobu-screen`, стойками доспехов `samurai-armor-stand-indigo` / `samurai-armor-stand-crimson`, стойкой катан `katana-sword-rack`, комодом `tansu-drawer-chest`, подсвечниками `shokudai-floor-candle` и подвесными фонарями `hanging-chochin-lantern`.
   - *СЗ и СВ углы:* гранитные фонари `kasuga-stone-lantern` (`toro-lantern-nw`, `toro-lantern-ne`) и узловатые сосны `daimyo-black-pine`.
2. **Западный фланг (`X = -475..-780`, ширина `310.33 UU`):**
   - Веранда `engawa-veranda-railing` со столиком `lacquered-fuzukue-desk`, чайным сервизом `ceramic-tea-set`, подушкой `silk-zabuton-cushion` и фонарём `hanging-chochin-lantern` (`engawa-lantern-w`), переходящая в бамбуковую ограду `bamboo-garden-fence`, замшелые ступени `stone-castle-steps`, крепостные ворота `castle-wood-gate`, бочонки `sake-storage-cask`, пышный багряный клён `japanese-red-maple` и сумеречную сакуру `twilight-sakura-tree`.
3. **Восточный фланг (`X = +475..+780`, ширина `310.33 UU`):**
   - Восточная галерея `engawa-veranda-railing` с алтарным столом `lacquered-altar-console`, дымящейся бронзовой курильницей `bronze-koro-incense-burner` (CC0 Smithsonian), стойкой `naginata-polearm-rack` (Томоэ Годзэн), бонсай `bonsai-pine-planter`, гранитным фонарём `kasuga-stone-lantern` (`engawa-lantern-e`), приставной лестницей `wooden-mezzanine-ladder`, а на дальнем краю — багряный клён `japanese-red-maple`, киноварные ворота `vermilion-torii-gate` и замшелые валуны `mossy-garden-boulder`.
4. **Южная ближняя полоса (`Y = +273..+425`, глубина `153.67 UU`, жёсткий потолок `≤ 25 UU` при `|X| < 469.67`):**
   - Верхний край сухой гранитной стены **`ishigaki-castle-wall-south` (`maxZ ≤ 22 UU`)**, спускающейся крутым наклонным бастионом до `Z = -280 UU` прямо в синюю сумеречную дымку озера Бива!
   - На самой южной кромке — только плоские DBuffer-декали опавших листьев `fallen-maple-petals-decal` (`≤ 1 UU`), низкие куртины `garden-fern-moss-cluster` (`≤ 16 UU`), одиночные низкие гранитные камни `mossy-garden-boulder` (`≤ 21 UU`) и пожарная бадья `wooden-water-bucket` (`13.5 UU`) у юго-восточного угла. **Ни одного фонаря, дерева или крыши в центральной южной полосе!**

### 2.3 Выбор режима задника (`paste` vs `lit3d`) и инварианты `layout_check.py`

- **Рекомендуемый режим:** **`paste` по умолчанию** (`ENV-BACKDROP-RULES.md` EN-18: `T_AzuchiCastle_ConceptPlateB` `8064×4536` + `AnimMask RGBA` + внешние 3D-анимированные/геройские пропсы без дублирования нарисованных двойников).
- **Резерв (`lit3d`):** откат `-NoConceptPaste` / `offVariant = lit3d` задействуется только если `T4 < 0.8` или `T5 > 6 px` на многоярусной северной крыше тэнсю при зуме `K2×1.6`.
- **Жёсткие инварианты `layout_check.py`:**
  - Запрет пивотов 3D-пропсов и Niagara внутри рамки **`|X| ≤ 471.67, |Y| ≤ 273.33`**.
  - Южная ближняя полоса (`Y > 271.33, |X| < 469.67`): строго **`maxZ ≤ 25 UU`**.
  - Зазор OBB всех пропсов до 31 круга клеток **`≥ 4 px`** на K1 (`D0 ≈ 2340 UU`, `HFOV 35°`, `pitch -55°`, `yaw -90°`) и всех зумах; тени ключа `[-55,30,0]` (падают в `+X/+Y`) от СЗ-сосен и северных свесов не должны касаться северных клеток `orange`/`red` и западного ряда `purple`.

---

## §3. Поверхности, палитра материалов и микро-сторителлинг (Surfaces & Materials)

### 3.1 Палитра и тактильные переходы

Замок Адзути строится на благородном контрасте **тёплых рукотворных природных материалов Сэнгоку** (лак *уруси*, неокрашенный кипарис *хиноки*, соломенное плетение *татами*, старое золото) и **прохладного камня/сумерек озера Бива**:
- Сумеречное небо и туман озера Бива: `#1E2438` → `#303C5C`
- Тёмный кипарис атриума и обугленный кедр *суги*: `#2E221B` → `#64442E`
- Киноварный лак северной галереи и перил: `#7F2A2E` → `#AD592F`
- Золочёные детали *бёбу*, доспехов и пагоды: `#A88038` → `#D6A74C`
- Белёная известковая штукатурка *сиккуй*: `#CFCBC2` *(подавлена ниже `210 sRGB`, без клиппинга)*
- Гранитная кладка *исигаки* со мхом: `#464C52` + `#3C543A`
- Плетёные циновки *татами*: `#DFC8A6` → `#F7DBBD` (на 4K-плите — под жёстким контролем экспозиции `D3 ≤ 0.5%`)
- Тёплый янтарь фонарей *торо* и свечей *сёкудай*: `#FF9A44` → `#FFB25C`

### 3.2 Повторно используемые CC0-материалы проекта (`material-library/sources.json`)

| ID (`sources.json`) | Класс | Применение в Замке Адзути | Калибровка шероховатости |
|---|---|---|---|
| `Wood066` | `lacquered_wood` | Киноварный и чёрный лак *уруси* (перила, столы, сундуки, стойки оружия) | `0.28–0.40` (глубокий благородный лак, не пластик) |
| `Wood051` | `wood` | Несущие балки, древки нагинаты, подставки шлемов и лестницы | `0.48–0.66` |
| `Planks023A` | `deck_planks` | Состаренные чёрные настилы хозяйственных террас | `0.78–0.88` |
| `Bark012` | `bark_logs` | Кора хвойных сосен и садовых опор | `0.58–0.84` |
| `Rock058` | `rough_rock` | Блоки гранитных фонарей *торо*, валуны и грубая кладка *исигаки* | `0.62–0.88` |
| `PavingStones138` | `stone_paving` | Каменные садовые ступени и отмостка у подножия стен | `0.55–0.72` |
| `Gravel021` | `river_rock` | Мелкая тёмная садовая галька вдоль отмостки *энгава* | `0.48–0.68` |
| `Moss002` | `moss_forest_floor` | Густой замшелый налёт на *исигаки*, *торо* и валунах | `0.55–0.74` |
| `Ground076` | `earth_soil` | Тёмная влажная земля под корнями сосен и клёнов | `0.58–0.78` |
| `LeafSet024` | `foliage` | Атлас карточек листвы для клёнов *момидзи*, сакуры и опавших декалей | `0.40–0.56` |
| `Metal038` | `steel_blued` | Воронёное железо пластин доспехов, оковки *тансу* и стоек *сёкудай* | `0.34–0.44` |
| `Metal009` | `metal_forged` | Кованые скобы ворот *отэмон* и крепления лестниц | `0.40–0.56` |
| `Metal012` | `steel_polished` | Полированная сталь *тамахаганэ* клинков катан и нагинаты | `0.08–0.18` |
| `Metal042A` | `gold_antique` | Кованое сусальное золото ширм *бёбу*, гребней *кувагата* и пагоды | `0.18–0.30` |
| `Metal048A` | `brass` | Латунные навершия *гибоси* на перилах и чашечки подсвечников | `0.16–0.28` |
| `Metal008` | `bronze` | Патинированная античная бронза курильницы *коро* (Smithsonian CC0) | `0.24–0.38` |
| `Fabric061` | `linen` | Шнуровка *одоси* доспехов, тесьма свитков, окантовка *хэри* | `0.74–0.88` |
| `silk` | `silk` *(procedural)* | Атласный отлив шёлковых подушек *дзабутон* | `0.38–0.52` |

### 3.3 Новые проверенные CC0 PBR-текстуры (Poly Haven и AmbientCG — 0 дублей с `sources.json`)

| ID | Библиотека | Проверенный URL | Назначение |
|---|---|---|---|
| `tatami_mat` | Poly Haven (CC0) | `https://polyhaven.com/a/tatami_mat` | Плетёные циновки *татами* с каймой для апгрейда 4K-плиты и порогов |
| `japanese_stone_wall` | Poly Haven (CC0) | `https://polyhaven.com/a/japanese_stone_wall` | Аутентичная сухая полигональная каменная кладка *исигаки* |
| `hinoki_planks` | Poly Haven (CC0) | `https://polyhaven.com/a/hinoki_planks` | Японский кипарис *хиноки* для *энгава*, рам *сёдзи* и лестниц |
| `japanese_cedar_planks` | Poly Haven (CC0) | `https://polyhaven.com/a/japanese_cedar_planks` | Выветренный кедр *суги* для наружной обшивки, ворот и комодов *тансу* |
| `japanese_cedar_bark` | Poly Haven (CC0) | `https://polyhaven.com/a/japanese_cedar_bark` | Кора вековых японских сосен *куроматсу* |
| `sakura_bark` | Poly Haven (CC0) | `https://polyhaven.com/a/sakura_bark` | Характерная полосчатая кора сакуры и японского клёна *момидзи* |
| `bamboo_wall` | Poly Haven (CC0) | `https://polyhaven.com/a/bamboo_wall` | Натуральный бамбук для оград *такэгаки* |
| `ceramic_roof_01` | Poly Haven (CC0) | `https://polyhaven.com/a/ceramic_roof_01` | Тёмно-серая керамическая черепица *кавара* крыши тэнсю и пагоды |
| `grey_roof_tiles_02` | Poly Haven (CC0) | `https://polyhaven.com/a/grey_roof_tiles_02` | Вторичная черепица для разбивки повторов между ярусами свесов |
| `white_stucco` | Poly Haven (CC0) | `https://polyhaven.com/a/white_stucco` | Белёная штукатурка *сиккуй* крепостных стен тэнсю |
| `velour_velvet` | Poly Haven (CC0) | `https://polyhaven.com/a/velour_velvet` | Тканевая основа шёлковой подушки *дзабутон* |
| `Bamboo001C` / `Bamboo002B` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Bamboo001C` · `Bamboo002B` | Состаренный тёмный и расщеплённый бамбук для *кэнниндзи-гаки* |
| `Paper001` / `Paper003` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Paper001` · `Paper003` | Просвечивающая бумага *васи* для *сёдзи*, фонарей и подложки *бёбу* |
| `Plaster004` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Plaster004` | Микрорельеф матовой известковой штукатурки *сиккуй* |
| `Rope001` / `Wicker008A` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Rope001` · `Wicker008A` | Пальмовые шнуры *сюро-нава* и соломенная оплётка бочонков *комодару* |
| `Leaking013A` | AmbientCG (CC0) | `https://ambientcg.com/view?id=Leaking013A` | Подтёки дождя и озёрной сырости под карнизами *сиккуй* и кромкой *исигаки* |

### 3.4 Микро-сторителлинг (читаем на `K2×1.6` и `K2×2.5`)

1. **Ставка Оды Нобунаги (Северная терраса):** полуоткрытые светящиеся экраны *сёдзи*, за которыми просвечивает золотая ширма *бёбу*, пара клинков на стойке *катана-какэ*, лакированный сундук *гусоку-бицу* и ритм подсвечников *сёкудай*.
2. **Восточный алтарь Томоэ Годзэн:** нагината на стойке, курящаяся бронзовая курильница *коро* (Smithsonian CC0), карликовый бонсай на перилах и падающие багряные листья клёна *момидзи* на досках *энгава*.
3. **Западная чайная комната и подход:** низкий столик *фудзукуэ* с раку-чайником и фиолетовой подушкой *дзабутон*, пожарная кедровая бадья *окэ* и замшелый гранитный фонарь *торо* у ворот *отэмон*.
4. **Южный обрыв над озером Бива:** сырая замшелая кладка *исигаки* с единичными красными листьями клёна, уходящая в холодную озёрную дымку без единого препятствия для камеры.

---

## §4. Архитектура освещения и читаемость (Lighting Architecture)

### 4.1 Базовый рендер-контракт и направленный ключ

- **Контур:** DX12/SM6 + Lumen + TSR 100%, фиксированная экспозиция **`EV100 = 2.05`** (`histogram-fixed`, `minBrightness = maxBrightness = 4.14106`, `bias = 0.0`).
- **Время суток:** **Сумерки на озере Бива («Тасогарэ»)** — глубокая прохладная синева ранних сумерек снаружи замка подчёркивает золотисто-янтарный жар свечей *сёкудай* и гранитных фонарей *торо*, создавая аутентичный контраст уровня Мармореали.
- **Directional Key (1 шт., shadows ON):** rotation **`[-55, 30, 0]`**, `intensity = 3.35 lux`, `colorLinear = [0.64, 0.72, 0.94]`, `CSM distanceUU = 3600`, `cascades = 2`, `contactShadowLength = 0.05`.
- **SkyLight:** `/Game/S08/Render/TC_S08_AmbientDome`, `lowerHemisphereIsBlack = false`, `intensity = 2.7`, `colorLinear = [0.58, 0.68, 0.96]`.

### 4.2 Точная таблица точечных источников света (бюджет строго ≤ 6 Point Lights, shadows OFF)

Суммарно: **1 профильный источник** (`azuchi-twilight.points`) + **5 локальных практических пулов** строго за пределами рамки (`|X| > 471.67` или `Y < -273.33`) = **6 Point Lights**.

| # | ID источника | Привязка к объекту периметра | Координаты `[X, Y, Z]` (UU) | Цвет sRGB / Linear | Сила (cd) | Радиус (UU) | Мерцание (`amp` / `hz`) | Контроль зон (`Jaccard < 0.5`) |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `biwa-twilight-pool` *(profile)* | Широкий холодный сумеречный купол над доской | `[0, 0, 740]` | `[0.80, 0.86, 1.0]` | **235** | 1250 | нет | Равномерно освещает все 8 зон (`surround/map ≈ 0.62`) |
| 2 | `toro-lantern-nw` *(local)* | СЗ гранитный фонарь *торо* у ворот и клёна | `[-512, -295, 88]` | `#FF9B42` | **68** | 410 | `0.09` / `4.1 Гц` | Освещает СЗ клён, *исигаки* и край `yellow`/`purple` |
| 3 | `tenshu-portal-n` *(local)* | Тёплое свечение верхних *сёдзи* северного тэнсю | `[0, -335, 110]` | `#FFB25C` | **62** | 420 | `0.07` / `3.7 Гц` | Гразинг северных свесов, ширмы *бёбу* и края `orange` (не сжигает `red`) |
| 4 | `toro-lantern-ne` *(local)* | СВ гранитный фонарь *торо* у сосны и токонома | `[+516, -285, 88]` | `#FF9E46` | **64** | 400 | `0.10` / `4.7 Гц` | Подсвечивает СВ сосну, *энгава* и угол `red` |
| 5 | `engawa-lantern-w` *(local)* | Западный подвесной фонарь *тётин* на *энгава* | `[-530, +95, 76]` | `#FFA44A` | **52** | 380 | `0.11` / `5.1 Гц` | Западная веранда и столик; не доходит до светлого `biege` |
| 6 | `engawa-lantern-e` *(local)* | Восточный садовый фонарь *торо* у алтаря и клёна | `[+528, +85, 76]` | `#FF9A44` | **54** | 380 | `0.09` / `4.3 Гц` | Освещает алтарь *коро*, нагинату и край `green` |

### 4.3 Свет миниатюр (`heroLight`, Channel 1, `litPedestal: false`)

- **H-key:** `lux = 6.0`, `#FFF0E0`, `azimuthDeg = +60°`, `elevationDeg = 42°`, `cones = 22°/32°`, `heightMul = 2.5`, `radiusMul = 2.2`, `specularScale = 0.45`, `contactShadowLength = 0.1`.
- **H-rim:** `lux = 3.0`, `#C8D8FF`, `azimuthDeg = +165°`, `elevationDeg = 22°`, `cones = 16°/30°`, `heightMul = 1.0`, `radiusMul = 2.0`, `specularScale = 0.85`.
- **Состояния:** `activeMul = 1.15`, `breathHz = 0.4`, `breathAmp = 0.04` (заморожено в `-Bench`), `defeatedMul = 0.0`.
- **Контроль на светлых татами:** у Оды Нобунаги и Томоэ Годзэн тёмные лаковые доспехи с золотым орнаментом — мягкий ключ `6.0 lux` удерживает `D4edge ≥ 1.15` как на тёмно-индиговом центре (`violet #322F48`), так и на светлых татами (`biege #F7DBBD`), без пересвета золота (`D3 ≤ 0.3%`).

### 4.4 `mapGrade`, `fog` и точный CIELAB `ΔE76` аудит 8 зон (`ΔE76 ≥ 23.2`)

Замеры реальных пикселей официальной иллюстрации `azuchi-castle.webp` дают точные базовые цвета всех 8 зон: `orange #AD592F` (`L*=47.3`), `yellow #D6A74C` (`L*=71.2`), `red #7F2A2E` (`L*=30.3`), `violet #322F48` (`L*=20.7`), `brown #64442E` (`L*=31.9`), `purple #BDAFC4` (`L*=73.2`), `biege #F7DBBD` (`L*=89.0`), `green #84AC6D` (`L*=66.1`).

| Смежная пара зон | Цвета (из эскиза) | Базовый CIELAB `ΔE76` | Уровень риска и меры защиты |
|---|---|---:|---|
| **`red` ↔ `brown`** *(атриум / лестницы)* | `#7F2A2E` ↔ `#64442E` | **26.09** | **Главный риск смежных зон (запас +2.89):** оба цвета тёмные (`L* = 30.3` vs `31.9`), разделяются красным каналом `a*`. **Мера:** `maskSaturation = 1.38`, `maskInverseTintLinear = [0.99, 1.01, 0.96]`, не допускать жёлтого свечения в центр. |
| **`orange` ↔ `red`** *(северная галерея)* | `#AD592F` ↔ `#7F2A2E` | **27.90** | **Риск перегрева севера:** сильный оранжевый пул `tenshu-portal-n` способен сблизить `red` и `orange`. **Мера:** радиус `tenshu-portal-n ≤ 420 UU`, сила `≤ 62 cd`, `Y = -335`. |
| **`purple` ↔ `biege`** *(ЮЗ татами)* | `#BDAFC4` ↔ `#F7DBBD` | **31.63** | Уверенный запас, но оба светлые (`L* = 73.2 / 89.0`). Сохранять холодный оттенок лаванды в `maskInverseTintLinear`. |
| **`violet` ↔ `brown`** *(центральный колодец)* | `#322F48` ↔ `#64442E` | **35.76** | Хороший цветовой контраст; избегать избыточного `nightEV < -0.35`, чтобы тёмный индиго `L*=20.7` не провалился в чёрный. |
| **`biege` (`#F7DBBD`, `L*=89.0`) ↔ клиппинг `D3` и кольцо `T2`** | `#F7DBBD` vs `#FFC857` | `ΔL* = 5.8` (без обводки!) | **Критический риск `D3` и `T2`:** `biege` крайне светлый! При `lift = 1.75` (как в Мармореали) южный коридор уйдёт в пересвет `≥ 245 sRGB`. **Мера:** снизить **`mapGrade.lift = 1.40`**, `nightEV = -0.30`, `nightSaturation = 0.80`, `liftSaturation = 1.24`; усилить тёмную обводку кольца выбора **`reach.strokeUU = 1.8`** (`#14110C`), чтобы `T2 ΔL* ≥ 30` держался на светлом татами. |

- **`ExponentialHeightFog`** (для rollback/lit3d): `colorLinear = [0.16, 0.21, 0.38]`, `density = 0.28`, `heightFalloff = 0.22`, `heightZ = -340`, `startDistanceUU = 2860` (строго позади доски!), `endDistanceUU = 6200`, `maxOpacity = 0.85`, volumetric OFF.

---

## §5. Живое движение, VFX и эмбиент-SFX (Live Motion, VFX & Ambient SFX)

### 5.1 Внешние Niagara VFX, `AnimMask` и `reducedMotion` (строго вне `|X| ≤ 471.67, |Y| ≤ 273.33`)

- **`AnimMask` RGBA (`T_AzuchiCastle_ConceptAnim`):**
  - **`R` (мерцание огней):** синхронная модуляция (`6–14%` размах) 4 гранитных фонарей *торо*, подвесных *тётин* и свечения верхних *сёдзи* в такт 5 локальным пулам (`3.7–5.1 Гц`).
  - **`G` (ветер крон):** мягкий UV-сдвиг листвы клёнов *момидзи*, хвои сосен *куроматсу* и сумеречной сакуры (`ampPx 0.42 @ 0.24 Hz`; `G7 3–18%` в кронах, `≤ 0.1%` на стенах).
  - **`B` (озёрный туман Бива):** медленный дрейф сине-сланцевой дымки под южным обрывом *исигаки* (`opacity 0.24`, `panPxPerS [5.5, -0.8]`, `ΔL* 2–7`).
  - **`A` (маска спавна частиц):** оффлайн-зона крон клёнов/сакуры и восточной курильницы.
- **CPU Niagara эмиттеры (`warmupS = 4.0`, заморожены в `-Bench`, отключаются при `reducedMotion`):**
  1. `NS_Env_AzuchiMapleLeaves` *(2 эмиттера на З и В флангах, база `SoftTofuVFX/NS_leaf`)*: багряные листья клёна + редкие бледно-розовые лепестки (`3.5/с`, `≤ 36` живых частиц над тёмным деревом и камнем).
  2. `NS_Env_AzuchiFireflies` *(2 эмиттера на СЗ/СВ краю сада, база `NS_Sparkling_Animate_2`)*: редкие тёпло-золотые сумеречные светлячки у озера (`2.5/с`, `≤ 20` частиц, `≥ 80 UU` от фонарей, без ореола).
  3. `NS_Env_AzuchiIncenseWisp` *(1 эмиттер на восточной курильнице `bronze-koro-incense-burner`, база `Stylish_Fire_VFX` дым `_2`)*: тончайшая полупрозрачная струйка благовоний (`≤ 12` частиц, `alpha 0.16`).
- **Анимации пропсов (`anims`):** покачивание подвесных фонарей `hanging-chochin-lantern` (`swayDeg 1.6 @ 0.26 Hz`), WPO-ветер веток клёнов и сосен. При `reducedMotion = "off"|"freeze"` все частицы, покачивания и мерцания фиксируются в статичном кадре.

### 5.2 Эмбиент-SFX и музыкальная совместимость (`02-audio-design.md` §4.8)

- **Шина:** `Ambience` (по умолчанию `60%`, `-4 dB` в бою, `-10 dB` на паузе, mute в `-Bench` и `reducedMotion`).
- **Стерео-постель (`60–120 с`, `-38 LUFS`):** мягкий вечерний ветер в соснах и кронах клёнов + тихие сумеречные сверчки побережья озера Бива + едва слышный далёкий плеск озёрной воды под бастионом.
- **Точечные one-shots (максимум 3, `-30 ± 3 LUFS`, фиксированная панорама, без боевых звуков!):**
  1. *Шелест листьев клёна и бамбуковой ограды* (порыв ветра раз в `18–42 с`, панорама `±0.55`, синхронизировано с порывом `G`).
  2. *Мягкий деревянный скрип энгава / потрескивание фитиля фонаря* (раз в `25–55 с`, панорама `±0.40`).
  3. *Далёкий глухой удар храмового деревянного колокола / сова над Бивой* (раз в `90–170 с`, очень тихо `-33 LUFS`, панорама `+0.65`; строго без звона стали или резких барабанов, которые можно спутать с `CUE-008/011`!).
- **Музыка (Тоника A):** лад **A Hirajoshi / A Dorian** (`82–90 BPM`, сямисэн, сякухати, приглушённые струнные); частотное окно `> 6 кГц` оставляется чистым для сверчков и шелеста листвы, `250–600 Гц` — сдержанным для озёрного гула.

---

## §6. Полный кит пропсов (`props.json` — 38 позиций, 100% паритет с `sourcing.json`)

Формула масштаба: `gameHeightUU = sizeM[2] × 30` (`MAP_KIT_HEIGHT_FACTOR = 0.3`; крупные деревья сжаты коэффициентом `0.18–0.22×` при расстановке).

| # | `key` | Название (RU / EN) | Роль | Приор. | `sizeM` (м) → H (UU) | Размещение | `trisMax` | Маршрут (`acquisition`) |
|---:|---|---|---|---|---|---:|---:|---|
| 1 | `tenshu-curved-eaves-roof` | Загнутая черепичная крыша тэнсю / Curved tenshu kawara roof eaves | backdrop | P0 | `10.0×4.8×7.2` → 216 | N skyline | 24000 | `free_kitbash` |
| 2 | `ishigaki-castle-wall-south` | Каменная крепостная стена исигаки / Battered ishigaki granite wall | hero | P0 | `5.5×1.4×0.72` → **21.6** | S near-band | 5500 | `blender_procedural` |
| 3 | `kasuga-stone-lantern` | Гранитный фонарь торо / Mossy granite Kasuga toro lantern | animated | P0 | `0.85×0.85×2.2` → 66 | N/W/E corners | 4500 | `free_direct` |
| 4 | `samurai-armor-stand-indigo` | Самурайский доспех (индиго) / Indigo do-maru armor stand | hero | P0 | `0.95×0.85×1.75` → 52.5 | N/W veranda | 9500 | `free_direct` |
| 5 | `samurai-armor-stand-crimson` | Алый самурайский доспех акадзонаэ / Crimson akazonae armor stand | hero | P0 | `0.95×0.85×1.75` → 52.5 | N/E veranda | 9500 | `free_kitbash` |
| 6 | `golden-byobu-screen` | Золотая расписная ширма бёбу / Gilded byobu folding screen | hero | P0 | `2.6×0.45×1.75` → 52.5 | N gallery | 4200 | `free_kitbash` |
| 7 | `shoji-sliding-screen` | Раздвижная перегородка сёдзи / Hinoki & washi shoji screen | hero | P0 | `1.8×0.12×2.2` → 66 | N/W/E facade | 2400 | `free_direct` |
| 8 | `atrium-pagoda-shrine` | Ярусная пагода-святилище тэнсю / Gilded hoto pagoda spire | hero | P0 | `3.2×3.2×5.4` → 162 | N central skyline | 12000 | `free_kitbash` |
| 9 | `engawa-veranda-railing` | Галерея энгава с красными перилами / Lacquered engawa veranda | hero | P0 | `4.0×1.8×1.1` → 33 | N/W/E frame | 3600 | `blender_procedural` |
| 10 | `japanese-red-maple` | Багряный японский клён момидзи / Crimson Japanese maple tree | animated | P0 | `4.8×4.6×6.2` → 186 | W/E/N flanks | 65000 | `free_direct` |
| 11 | `daimyo-black-pine` | Даймёская чёрная сосна куроматсу / Japanese black pine tree | animated | P0 | `5.2×4.8×6.8` → 204 | NW/NE ramparts | 75000 | `free_direct` |
| 12 | `shokudai-floor-candle` | Напольный подсвечник сёкудай / Iron & lacquer shokudai stand | animated | P0 | `0.35×0.35×0.95` → 28.5 | N/W/E veranda | 2200 | `free_kitbash` |
| 13 | `katana-sword-rack` | Стойка для катан катана-какэ / Lacquered katana-kake sword rack | hero | P0 | `0.95×0.35×0.65` → 19.5 | N/W armory | 4800 | `free_kitbash` |
| 14 | `twilight-sakura-tree` | Сумеречная сакура на бастионе / Pale twilight cherry tree | animated | P0 | `4.5×4.2×5.8` → 174 | W/E outer corners | 60000 | `reuse_existing` |
| 15 | `naginata-polearm-rack` | Стойка с нагинатой Томоэ Годзэн / Samurai naginata rack | hero | P1 | `1.8×0.35×0.85` → 25.5 | N/E gallery | 4200 | `free_kitbash` |
| 16 | `vermilion-torii-gate` | Киноварные ворота тории / Weathered vermilion torii gate | backdrop | P1 | `3.8×0.9×4.6` → 138 | Far E/N path | 7500 | `free_direct` |
| 17 | `bronze-koro-incense-burner` | Бронзовая курильница коро / Cast bronze lidded koro censer | animated | P1 | `0.42×0.42×0.55` → 16.5 | E altar / N | 3800 | `free_direct` |
| 18 | `lacquered-fuzukue-desk` | Низкий лаковый столик фудзукуэ / Low black-lacquered desk | dressing | P1 | `1.1×0.7×0.42` → 12.6 | W/NE veranda | 3200 | `free_direct` |
| 19 | `lacquered-altar-console` | Лаковый алтарный стол-консоль / Dark lacquered console table | dressing | P1 | `1.45×0.55×0.92` → 27.6 | E/N alcove | 3800 | `free_direct` |
| 20 | `tansu-drawer-chest` | Сундук-комод тансу с оковкой / Iron-bound cedar tansu chest | dressing | P1 | `1.15×0.52×1.05` → 31.5 | N/W corridors | 3800 | `free_direct` |
| 21 | `lacquered-armor-coffer` | Лакированный сундук гусоку-бицу / Antique gold-inlaid coffer | dressing | P1 | `0.75×0.58×0.62` → **18.6** | N/W/E/S corners | 3600 | `free_direct` |
| 22 | `wooden-mezzanine-ladder` | Деревянная приставная лестница / Dark cedar castle ladder | dressing | P1 | `0.6×0.25×2.8` → 84 | N/W/E walls | 2200 | `free_direct` |
| 23 | `hanging-chochin-lantern` | Подвесной фонарь тётин / Hanging wooden-frame veranda lantern | animated | P1 | `0.45×0.45×0.72` → 21.6 | N/W/E eaves | 3200 | `free_kitbash` |
| 24 | `mossy-garden-boulder` | Замшелые гранитные валуны сада / Mossy Japanese boulders | dressing | P1 | `1.4×1.1×0.7` → **21.0** | All aprons | 3500 | `reuse_existing` |
| 25 | `bamboo-garden-fence` | Бамбуковая изгородь такэгаки / Bound bamboo takegaki fence | dressing | P1 | `2.4×0.22×1.65` → 49.5 | W/E perimeter | 2400 | `blender_procedural` |
| 26 | `shikkui-plaster-wall-bay` | Белая стена сиккуй с бойницами / White shikkui wall with sama | backdrop | P1 | `4.5×0.75×4.2` → 126 | N/W/E upper | 4200 | `blender_procedural` |
| 27 | `stone-castle-steps` | Каменные ступени бастиона / Worn granite rampart steps | dressing | P1 | `2.4×2.2×0.72` → **21.6** | W/E/S flanks | 2200 | `blender_procedural` |
| 28 | `castle-wood-gate` | Крепостные ворота отэмон / Iron-studded cedar otemon gate | hero | P1 | `2.8×0.65×3.2` → 96 | W approach | 6000 | `free_kitbash` |
| 29 | `ceramic-tea-set` | Каменный чайный сервиз тядо / Dark stoneware Japanese tea set | dressing | P2 | `0.45×0.35×0.22` → 6.6 | W table | 2200 | `free_direct` |
| 30 | `antique-ceramic-jar` | Глазурованный сосуд цубо / Glazed stoneware tsubo jar | dressing | P2 | `0.48×0.48×0.65` → **19.5** | N/W/E/S corners | 2000 | `free_direct` |
| 31 | `bonsai-pine-planter` | Карликовая сосна бонсай / Trained pine bonsai in stoneware tray | dressing | P2 | `0.65×0.5×0.68` → **20.4** | Veranda / S corner | 4500 | `free_direct` |
| 32 | `kabuto-display-helmet` | Парадный шлем кабуто / Horned Sengoku iron kabuto on stand | dressing | P2 | `0.5×0.5×0.62` → 18.6 | N/E war-room | 4200 | `free_direct` |
| 33 | `noh-demon-wall-mask` | Резная маска Но сиси-гути / Carved Edo Noh theatre wall mask | dressing | P2 | `0.3×0.22×0.38` → 11.4 | N gallery wall | 2400 | `free_direct` |
| 34 | `silk-zabuton-cushion` | Шёлковая подушка дзабутон / Quilted purple silk floor cushion | dressing | P2 | `0.68×0.68×0.14` → 4.2 | W veranda | 1200 | `blender_procedural` |
| 35 | `wooden-water-bucket` | Кедровая пожарная бадья окэ / Cedar fire-watch bucket oke | dressing | P2 | `0.42×0.42×0.45` → **13.5** | W/E/S corners | 1800 | `free_direct` |
| 36 | `sake-storage-cask` | Бочонок сакэ комодару / Straw-wrapped komodaru sake barrel | dressing | P2 | `0.65×0.65×0.7` → 21.0 | NW terrace | 2600 | `free_kitbash` |
| 37 | `garden-fern-moss-cluster` | Папоротники и куртины мха / Shade ferns, moss & garden shrubs | dressing | P2 | `1.1×1.0×0.55` → **16.5** | All aprons | 3200 | `reuse_existing` |
| 38 | `fallen-maple-petals-decal` | Декали опавших листьев клёна / Fallen maple & petal decals | dressing | P2 | `2.2×1.8×0.02` → **0.6** | All aprons | 120 | `blender_procedural` |

**Сводка маршрутов (38 / 38):** `reuse_existing`: **3** · `free_direct`: **18** · `free_kitbash`: **10** · `blender_procedural`: **7** · `custom_tripo`: **0** *(нулевые затраты кредитов Tripo!)*.

---

## §7. Проверенные бесплатные реалистичные 3D-ассеты (Free 3D Asset Sourcing)

### 7.1 Политика NoAI и обязательный пред-импортный гейт Sketchfab

- **Чёрный список `NoAI`:** строго исключены `Megaplant_Library` (Quixel Yoshino Cherry и Japanese Cypress), Quixel Megascans Japanese Stone Lantern / Mossy Boulder, `StyleHex_Studio` и Glowbox3D.
- **Пред-импортный гейт Sketchfab:** все перечисленные ниже модели Sketchfab проверены 2026-12-04 через живой поиск v3 (`downloadable=true`, `license=cc0`/`by`, 0 тегов `noai`/`stylized`/`cartoon`/`toy`/`createdwithai`) и подтверждены `HTTP 200` через `sketchfab.com/oembed`. Перед скачиванием каждого файла выполняется контрольная проверка полного `description` через `v3/models/<uid>` на отсутствие скрытых оговорок NoAI; при отказе любого листинга используется парный CC0-аналог Poly Haven или процедурный модуль Blender.

### 7.2 Проверенная таблица бесплатных 3D-моделей (Poly Haven CC0 + Smithsonian CC0 + Sketchfab CC-BY)

| Ключ (`sourcing.json`) | Название и автор | Площадка / Лицензия | Проверенный URL | Полигоны (исх.) | Целевые `props.json` | Доработка / `UM_FBX_v1` |
|---|---|---|---|---:|---|---|
| `sf-smithsonian-incense-burner` | Lidded incense burner (xianglu) — *The Smithsonian Institution* | Smithsonian / Sketchfab · **CC0-1.0** | `https://sketchfab.com/models/6469bce920fc45abbb065eb6915d7ce4` | 150 000 | `bronze-koro-incense-burner` | Музейный скан CC0; децимация/бейк ≤3.8k + `Metal008` + Niagara-дымок |
| `ph-antique-katana-01` | Antique Katana 01 — *Tal Swicegood* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/antique_katana_01` | 2K glTF | `katana-sword-rack` | Пара клинков (катана + вакидзаси) на лаковой подставке `Wood066` |
| `ph-chinese-screen-panels` | Chinese Screen Panels — *Kirill Sannikov* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/chinese_screen_panels` | 2K glTF | `golden-byobu-screen` | Перекраска вставок в сусальное золото `Metal042A` + тушевый пейзаж |
| `ph-chinese-console-table` | Chinese Console Table — *Kirill Sannikov* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/chinese_console_table` | 2K glTF | `lacquered-altar-console` | Прямое попадание под ЮВ алтарную консоль (`Wood066` + `Metal008`) |
| `ph-chinese-tea-table` / `cabinet` / `stool` | Chinese Tea Table / Cabinet / Stool — *Kirill Sannikov* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/chinese_tea_table` · `chinese_cabinet` · `chinese_stool` | 2K glTF | `lacquered-fuzukue-desk`, `tansu-drawer-chest`, `katana-sword-rack` | CC0-варианты и донор стоек под оружие/сундуки |
| `ph-chinese-chandelier` / `wooden_lantern_01` | Chinese Chandelier (*Kirill Sannikov*) & Wooden Lantern 01 (*James Ray Cock*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/chinese_chandelier` · `wooden_lantern_01` | 2K glTF | `hanging-chochin-lantern` | Выделить корпус фонаря, заменить стекло на просвечивающую *васи* `Paper001` |
| `ph-wooden-candlestick` / `brass_candleholders` | Wooden Candlestick (*Josh Dean*) & Brass Candleholders (*Tina*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/wooden_candlestick` · `brass_candleholders` | 2K glTF | `shokudai-floor-candle` | Сборка высокого напольного *сёкудай* с треногой (`Metal038/048A`) |
| `ph-wooden-ladder` / `02` | Wooden Ladder (*Miroslav Turura*) & 02 (*JN_3DPRINTINGNERD*) | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/wooden_ladder` · `wooden_ladder_02` | 2K glTF | `wooden-mezzanine-ladder` | Тонировка в тёмный *хиноки* под лестницы атриума |
| `ph-pine-tree-01` / `pine_sapling_medium` | Pine Tree 01 & Pine Sapling Medium — *Rob Tuytel, Rico Cilliers* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/pine_tree_01` · `pine_sapling_medium` | 2K glTF | `daimyo-black-pine` | Фотореал-хвойники периметра и CC0-фолбэк к скану сосны |
| `ph-jacaranda-tree` | Jacaranda Tree — *Rob Tuytel, Rico Cilliers* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/jacaranda_tree` | 2K glTF | `twilight-sakura-tree` | CC0-замена NoAI Yoshino Cherry: сдвиг кроны в палево-розовый цвет + `sakura_bark` |
| `ph-large-castle-door` | Large Castle Door — *Tina* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/large_castle_door` | 2K glTF | `castle-wood-gate` | Тёмный кедр `japanese_cedar_planks` + воронёные полосы `Metal038` |
| `ph-antique-ceramic-vase-01` / `01` / `02` | Antique Ceramic Vase 01 & Ceramic Vase 01/02 — *James Ray Cock* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/antique_ceramic_vase_01` · `ceramic_vase_01` · `ceramic_vase_02` | 2K glTF | `antique-ceramic-jar` | Тёмная зольная глазурь под сосуды *цубо* |
| `ph-wooden-bucket-01` / `wooden_barrels_01` | Wooden Bucket 01 & Wooden Barrels 01 — *James Ray Cock* | Poly Haven · **CC0-1.0** | `https://polyhaven.com/a/wooden_bucket_01` · `wooden_barrels_01` | 2K glTF | `wooden-water-bucket`, `sake-storage-cask` | Пожарная бадья *окэ* и бочонок *комодару* в соломе `Wicker008A` |
| `sf-samurai-armor-domaru` | Armadura Samurai Do-maru, BMVB — *Giravolt* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/b35366f45556412d98b70276e03853af` | 1 055 313 | `samurai-armor-stand-indigo`, `samurai-armor-stand-crimson` | Подлинный музейный скан Каталонии! Ретопо/бейк ≤9.5k, 2 MI (индиго и алый *акадзонаэ*) |
| `sf-samurai-kabuto-helmet` | Samurai Helmet (Game Res) — *Sigil0fSaturn* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/4fd37a6195c74ffdb749ff55f89e9510` | 27 857 | `kabuto-display-helmet`, `samurai-armor-stand-*` | Substance PBR *кабуто*; децимация ≤4.2k на деревянной стойке |
| `sf-japanese-stone-lantern` / `set` | Japanese Stone Lantern (*Sahir Virmani*) & Set (*patrakeevasveta*) | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/e0417d1e05984727a50f9ab1451d162d` · `bc153f0de79442289c449141834703c0` | 3 140 / 19 686 | `kasuga-stone-lantern` | Готовые гранитные *торо* (≤4.5k); отдельный слот тёплой топки |
| `sf-japanese-temple` | Japanese Temple — *Jainesh Pathak (`spectraut2`)* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/a210febbec4f454dbd0df1d142be06bc` | 29 702 | `tenshu-curved-eaves-roof`, `atrium-pagoda-shrine` | Выделить загнутые ярусные свесы и навершие пагоды + `ceramic_roof_01` |
| `sf-shoji-screen` | Shoji Screen — *Geraldo Pratama (`juyo`)* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/d3dec406af444af7b5025134005a9696` | 1 672 | `shoji-sliding-screen`, `golden-byobu-screen` | Игровой меш 1.6k; тёплая эмиссивная бумага *васи* `Paper001` |
| `sf-edo-garden-pine` | A pine tree in Japanese garden (Kyu-Shiba Edo) — *TerraPictures* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/ad9727462fad4835a12c7601aaa395ad` | 1 500 000 | `daimyo-black-pine` | Фотограмметрия сада эпохи Эдо; ретопо ствола + карточки хвои ≤75k |
| `sf-japanese-red-maple` | Japanese Red Maple — *Tokuwa* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/7593d53e3e954240ad69220da9a6e9ff` | 93 176 | `japanese-red-maple` | Оптимизация ≤65k; приглушённо-багряный сумеречный MI листвы |
| `sf-japanese-torii-gate` | Japanese Torii gate Game Asset — *Bazylonator* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/e12d2fa1b2b94928b8b87cb7787e2462` | 15 564 | `vermilion-torii-gate` | Децимация ≤7.5k; приглушённая киноварь под ночной баланс |
| `sf-antique-lacquered-box` / `drawer-chest` | Antique lacquered box (*Insta3D*) & Drawer Chest (*GiyoP*) | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/dd3e0b0a5ef24803ac0608b2264ad53f` · `8fa883cbdee34379a25384442da0ab62` | 10 808 / 6 350 | `lacquered-armor-coffer`, `tansu-drawer-chest` | Игровые PBR лаковый сундук *гусоку-бицу* и комод *тансу* |
| `sf-japanese-tea-table` / `tea-set` | Japanese Tea Table & Tea Set — *Geraldo Pratama (`juyo`)* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/c59fbfc80a7f4cc7b691934359eb4b9e` · `99c0bcbb59fa4efebbb918df747e86a5` | 8 760 / 9 566 | `lacquered-fuzukue-desk`, `ceramic-tea-set` | Децимация ≤3.2k / ≤2.2k; тёмный лак и глазурь раку |
| `sf-edo-noh-mask` | Edo Dynasty Noh Theatre Mask - Shishi-guchi — *xanscan* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/5fa38a9c6b2a420ca4b679caf73ac8f5` | 787 534 | `noh-demon-wall-mask` | Музейный скан маски Но; бейк нормалей + децимация ≤2.4k |
| `sf-pine-bonsai-tree` | Pine bonsai tree — *lannoo.niels* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/526fa2b9bc344bfdb663d0a16e308b8a` | 107 305 | `bonsai-pine-planter` | Децимация ≤4.5k для веранды *энгава* |
| `sf-ten-polearms` | 10 Polearms — *Gintoki1234* | Sketchfab · **CC BY 4.0** | `https://sketchfab.com/models/31f7cd2d75914dc2af54a360039a1a05` | 27 531 | `naginata-polearm-rack` | Извлечь японскую нагинату (≤2.5k) на лаковую стойку Томоэ Годзэн |

> **EN Search Terms для добора:** `Sengoku Japanese castle tenshu kawara roof eaves PBR`, `ishigaki dry stone castle rampart wall photogrammetry`, `Kasuga granite toro stone lantern CC0`, `do-maru samurai armor display stand scan`, `Kano school gold leaf byobu folding screen`, `hinoki cypress engawa veranda railing`, `shokudai Japanese iron floor candlestand`, `gusoku-bitsu lacquered samurai armor coffer`, `Kyu-Shiba Japanese garden kuromatsu black pine`, `Acer palmatum crimson Japanese maple PBR`.

### 7.3 Шортлист Custom / Tripo3D

**`0` позиций (0 кредитов Tripo):** все 38 пропсов на 100% закрыты проверенными бесплатными CC0-моделями (Poly Haven + Smithsonian 3D), музейными сканами Sketchfab CC BY 4.0, уже установленными AI-разрешёнными ассетами проекта и 7 процедурными модулями Blender на базе CC0 PBR.

---

## §8. Интеграция в UE5 и чеклист приёмки QA (UE5 Integration & QA Checklist)

### 8.1 Черновик профиля `S08ArtBoardProfiles.json` (`azuchi-castle-original` / `azuchi-twilight`)

```json
{
  "lightProfiles": {
    "azuchi-twilight": {
      "units": { "point": "candelas", "directional": "lux" },
      "directional": {
        "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
        "intensity": 3.35, "colorLinear": [0.64, 0.72, 0.94], "castShadows": true,
        "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.05 }
      },
      "sky": {
        "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
        "lowerHemisphereIsBlack": false, "intensity": 2.7, "colorLinear": [0.58, 0.68, 0.96]
      },
      "fog": {
        "colorLinear": [0.16, 0.21, 0.38], "density": 0.28, "heightFalloff": 0.22,
        "heightZ": -340, "startDistanceUU": 2860, "endDistanceUU": 6200, "maxOpacity": 0.85
      },
      "mapGrade": {
        "nightEV": -0.30, "nightSaturation": 0.80, "lift": 1.40,
        "nightTintLinear": [0.98, 1.0, 1.04], "maskSaturation": 1.38,
        "liftSaturation": 1.24, "maskInverseTintLinear": [0.99, 1.01, 0.96]
      },
      "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
      "heroLight": {
        "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
        "key": { "lux": 6.0, "colorSrgb": "#FFF0E0", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.45, "contactShadowLength": 0.1 },
        "rim": { "lux": 3.0, "colorSrgb": "#C8D8FF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.85 },
        "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
      },
      "points": [
        { "name": "biwa-twilight-pool", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 235, "radiusUU": 1250, "colorLinear": [0.80, 0.86, 1.0] }
      ]
    }
  },
  "boards": [
    {
      "id": "azuchi-castle-original",
      "surface": "map-image",
      "srcSize": [1337, 742],
      "uuPerPx": 0.6666666667,
      "k1DistanceMul": 1.25,
      "lightProfile": "azuchi-twilight",
      "mapFrame": { "kit": "frame-002", "frameUU": 24 },
      "expect": { "spaces": 31, "zones": 8, "starts": 2 },
      "readability": { "reach": { "colorSrgb": "#FFC857", "strokeSrgb": "#14110C", "strokeUU": 1.8 }, "contactShadow": { "diameterUU": 52, "strength": 0.25 } },
      "zoneIconSrgb": {
        "orange": "#AD592F", "yellow": "#D6A74C", "red": "#7F2A2E", "violet": "#322F48",
        "brown": "#64442E", "purple": "#BDAFC4", "biege": "#F7DBBD", "green": "#84AC6D"
      },
      "conceptPaste": {
        "default": "on", "mode": "paste", "offVariant": "lit3d",
        "lights": [
          { "id": "toro-lantern-nw", "loc": [-512, -295, 88], "colorSrgb": "#FF9B42", "intensityCd": 68, "radius": 410, "flicker": { "amp": 0.09, "hz": 4.1 } },
          { "id": "tenshu-portal-n", "loc": [0, -335, 110], "colorSrgb": "#FFB25C", "intensityCd": 62, "radius": 420, "flicker": { "amp": 0.07, "hz": 3.7 } },
          { "id": "toro-lantern-ne", "loc": [516, -285, 88], "colorSrgb": "#FF9E46", "intensityCd": 64, "radius": 400, "flicker": { "amp": 0.10, "hz": 4.7 } },
          { "id": "engawa-lantern-w", "loc": [-530, 95, 76], "colorSrgb": "#FFA44A", "intensityCd": 52, "radius": 380, "flicker": { "amp": 0.11, "hz": 5.1 } },
          { "id": "engawa-lantern-e", "loc": [528, 85, 76], "colorSrgb": "#FF9A44", "intensityCd": 54, "radius": 380, "flicker": { "amp": 0.09, "hz": 4.3 } }
        ]
      }
    }
  ]
}
```

### 8.2 Чеклист приёмки QA (`Win64 Development -Bench`, DX12 SM6, Lumen, TSR 100%)

- **Раскладка и габариты (`layout_check.py`):**
  - [ ] `skippedInsideMap = 0`, `intrusions = 0`, `outsideTray = 0` с учётом компактной рамки **`|X| ≤ 471.67, |Y| ≤ 273.33`**.
  - [ ] Южная ближняя полоса (`Y > 271.33, |X| < 469.67`): строго **`maxZ ≤ 25 UU`** (`ishigaki-castle-wall-south ≤ 22 UU`).
  - [ ] Клиренс OBB до всех 31 круга клеток `≥ 4 px` на K1 и зумах `300..2880 UU`; тени ключа `[-55,30,0]` не задевают клетки; общий бюджет `≤ 450k` tris; все меши `UM_FBX_v1`.
- **Свет и читаемость (`T1–T5`, `D1–D6`, `H2`, `G5`, `G7`, `G8`):**
  - [ ] `combinedPoints = 6 ≤ 6`, `EV100 = 2.05`, `Jaccard < 0.5`, логотип в ЮЗ углу полностью зачищен на `T_AzuchiCastle_Map_BC_4K`.
  - [ ] **`T1 / G5`:** все смежные пары 8 зон **`ΔE76 ≥ 23.2`** (особый контроль `red↔brown` и `orange↔red`).
  - [ ] **`T2 / G5` и `D3`:** кольцо выбора `ΔL* ≥ 30` на светлом южном коридоре `biege #F7DBBD` (`strokeUU = 1.8`), пересвет `D3 ≤ 0.5%` (`lift = 1.40`).
  - [ ] **`T3 / D4`:** `D4edge ≥ 1.15`, `D1 ≥ 1.0`, `D2 ≥ 0.97`, `H2 ≤ 0.5`, `litPedestal: false`.
  - [ ] **`T4 / T5` (`paste`):** плотность `≥ 0.8 texel/px` у рамки, параллакс `≤ 6 px` K1→K2×1.6; при FAIL — документированный переход на `lit3d`.
  - [ ] **`G7 / G8 / AU1–AU10`:** K1 GPU `≤ 2.60 ms` (`paste`), FX delta `≤ 0.15 ms`, 60 FPS (`p95 ≤ 16.7 ms`); 0 `NoAI`-ассетов, атрибуция CC BY 4.0 записана, `Ambience` mute в `-Bench` и `reducedMotion`.
