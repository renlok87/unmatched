# Нагльфар (`naglfar`) — производственный аудит, дизайн диорамы и сорсинг 3D-ассетов

- **Официальное название / набор:** Naglfar (*Нагльфар*) — *Unmatched: The Witcher — Realms Fall* (`scrapedId: 25`)
- **Герои коробки:** Eredin (Эредин), Philippa (Филиппа), Yennefer & Triss (Йеннифэр и Трисс)
- **Эталон качества:** Marmoreal (`docs/art-pipeline/map-kits/marmoreal/`, `bench-K1-1920x1080.jpg`, ENV-U16) + локально-практический свет Soho Review-28
- **Дата аудита и живой проверки каталогов:** `2026-12-04`
- **Связанные файлы:** [map.json](map.json) · [props.json](props.json) · [sourcing.json](sourcing.json)

---

## §1. Визуальный аудит эскиза, лор и уникальные механики доски

### 1.1. Официальная топология и планировка-разрез (визуальная инспекция `naglfar.webp`)
Исходная графика доски (`1337 × 866 px`, ссылка в `map.json -> referenceImageUrl`, файл эскиза в git не кладётся) представляет собой **единственную во всей серии двухуровневую вертикальную планировку-разрез** флагманского спектрального корабля Дикой Охоты «Нагльфар»:
- **28 игровых клеток**, **7 зон** (`blue`, `green`, `violet`, `white`, `yellow`, `pink`, `brown`), **4 стартовые клетки** (`1` и `3` на верхней палубе, `2` и `4` в нижнем трюме).
- **Горизонтальная чёрная перемычка разреза** точно по центру (`Y ≈ 0`) делит карту на два радикально контрастных мира:
  1. **Верхняя половина (`Y < 0`) — открытая обледеневшая палуба и арктические льдины у носа:**
     - По всему верхнему и боковому контуру корпуса видны **шипастые костяные рёбра фальшборта**, покрытые сосульками и снегом.
     - Три вертикальные **мачты** (бизань, грот, фок) с рваными графитово-серыми парусами, заснеженными вантами и резным окованным носом-бушпритом на Востоке (`Start 1`).
     - На западной корме — **готический кованый кормовой фонарь** с холодным светом, в центре палубы — **ящики груза** и **павшие обледеневшие воины Дикой Охоты**.
     - У правого (восточного) носа дрейфуют **две треснувшие белые арктические льдины** (`white` зона — 2 клетки) с **вмёрзшей деревянной шлюпкой** в правом верхнем углу.
     - Зоны верхней половины: `blue` (корма, `#9CD0F0`), `green` (мидель-палуба, `#93B0A9`, `Start 3`), `violet` (бак с круглым рунным знаком на палубе, `#7073AE`, `Start 1`), `white` (2 льдины за носом, `#E1FAFF`).
  2. **Нижняя половина (`Y > 0`) — тёплый разрез нижнего грузового трюма над тёмным морем:**
     - Внутренние просмолённые **переборки, 3 обрезанных в разрезе ствола мачт** в канатах, **деревянный трап** на ЮЗ, **настенные масляные фонари** с тёплым янтарным светом, **ящики, дубовые бочки, мешки** и лежащая в носовой каюте фигура в пурпурном плаще; слева у кормы — пролом с клубами морозного пара, а снаружи справа внизу в тёмной воде пришвартована **вторая деревянная шлюпка**.
     - Зоны нижней половины: `yellow` (кормовой отсек с оккультным кругом, `#DBB58E`, `Start 2`), `pink` (левый борт и центральный коридор, `#DBABAB`), `brown` (правый носовой грузовой отсек, `#9F714E`, `Start 4`).

### 1.2. Уникальная игровая механика: 4 цветных вертикальных перехода между палубами
По официальным правилам *Unmatched: The Witcher — Realms Fall* палубы соединяют **4 парных цветовых символа**:
1. **Пурпурная звезда (`✦`):** кормовой пролом — верхняя крайняя левая клетка (`blue`) ↔ нижняя крайняя левая (`yellow`/`pink`).
2. **Зелёная спираль (`🌀`):** трап мидель-палубы — верхний центр (`green`) ↔ нижний ЮЗ трап (`yellow`).
3. **Бирюзовый крест (`✕`):** палубный люк левого борта — верхний СВ (`green`/`violet`) ↔ нижний СВ (`pink`).
4. **Оранжевая вспышка (`✴`):** носовой люк правого борта — верхний нос (`violet`/`white`) ↔ нижний нос (`brown`).

> **КРИТИЧЕСКОЕ ПРАВИЛО (отличие от тайных проходов Cobble & Fog):** клетки Нагльфара, соединённые одинаковым цветным символом, **считаются смежными ДЛЯ ВСЕХ ЦЕЛЕЙ** (перемещение, ближние атаки, дальность и эффекты карт). В `unmatched.board-topology/1` это стандартные двунаправленные рёбра смежности с дополнительным метатегом `deckConnectorColor` для UI-подсветки связи при наведении. На 4K-плите все 4 символа и белые соединительные линии обязаны сохранять высокий контраст (`ΔL* ≥ 32`) и двойную тёмную обводку, чтобы мгновенно читаться и на ледяном синем, и на янтарном дереве.

### 1.3. Очистка плиты и маркеры
- Официальный логотип в углу эскиза и случайные артефакты полиграфии зачищаются при подготовке 4K/8K-плиты `T_Board_Naglfar_BC`.
- Разделительная чёрная плашка между палубами не режется 3D-геометрией: она остаётся идеально чётким графическим горизонтом разреза на плите, а 3D-переборки и внешняя обшивка огибают корпус снаружи рамы.

---

## §2. Пространственная анатомия диорамы (масштаб Мармореали, `paste` / `lit3d`)

### 2.1. Метрика поля и периметра (`2/3 UU/px`, `ASSET-MAP-FRAME-002`)
| Параметр | Значение | Примечание |
|---|---|---|
| Исходный аспект эскиза | `1337 × 866 px` (`1.544 : 1`) | Соответствует стандартному широкому полю Unmatched |
| Размер доски в UE5 | `891.333 × 577.333 UU` | `2/3 UU/px`; центр доски `(0, 0, 0)` |
| Рама доски `ASSET-MAP-FRAME-002` | `939.333 × 625.333 UU` (`±469.67 X`, `±312.67 Y`; охранная зона `+2 UU` → `±471.67 X`, `±314.67 Y`) | Вылет рамы `frameUU = 24 UU` + буфер `2 UU` по периметру; внутренняя зона без 3D-пропсов и источников света |
| Внешние фартуки диорамы | Север `-Y: 202.33 UU` · Юг `+Y: 112.33 UU` · Запад `-X: 310.33 UU` · Восток `+X: 310.33 UU` | Идентично сетке Мармореали (`1564 × 944 UU` полный стол) |
| Масштаб 3D-пропсов | `1 м реальный = 30 UU` (`hero = 1.83 м реальный = 0.55 м на столе = 55 UU`, базовый шаг масштаба `0.3×`) | Согласовано с `props.json -> scale` |

### 2.2. Режим задника: `paste` по умолчанию + план отката `lit3d`
- **По умолчанию (`paste`, ENV-BACKDROP-RULES EN-18):** зарегистрированная 8K-плита Нагльфара + `AnimMask` RGBA (мерцание холодных/тёплых фонарей, колебание парусов, рябь тёмной воды и морозного пара) + **38 модульных 3D-пропсов** строго за внешней границей рамы.
- **Откат в `lit3d`:** предусмотрен, если при тестовой прогонке T5 смещение стыка плиты и 3D-костяного фальшборта / носа превысит `6 px` или если двухцветное освещение верх/низ даст резкий шов на раме.

### 2.3. Композиция четырёх периметров и строгий южный ближний пояс (`≤ 25 UU`)
1. **Север (`-Y`, дальний силуэт — 3D-горизонт):**
   - Ледяная стена арктического ледника (`arctic-glacier-wall-north`, `7.6 м`) и вздыбленные голубоватые торосы (`arctic-sea-ice-ridge`) задают монументальный северный край вместо дворца Мармореали.
   - Над верхним бортом поднимаются три обледеневшие мачты Нагльфара (`naglfar-frost-mast-rig`, `8.8 м`) с рваными графитовыми парусами (`tattered-frozen-sail`), вантами (`rope-rigging-ladder`), вымпелом Дикой Охоты (`tattered-wild-hunt-banner`), костяным фальшбортом (`bone-ribcage-gunwale-railing`) и трофейным шестом с черепами (`bone-skull-trophy-rack`).
2. **Восток (`+X`, нос корабля и ледяное поле):**
   - Знаковая резная костяно-драконья носовая фигура с бушпритом (`naglfar-dragon-skull-prow`), навесы сосулек (`icicle-curtain-cluster`) и светящийся рунный навигационный портал Дикой Охоты (`wild-hunt-frost-portal`).
   - В битом льду у носа — вмёрзшая шлюпка (`ice-trapped-wooden-skiff`), массивный якорь с дубовым штоком (`frozen-warship-anchor`), замёрзшие останки воинов и вмёрзшее оружие (`frost-coated-war-weapons`).
3. **Запад (`-X`, корма и разрез нижнего трюма):**
   - Верхняя часть: высокий костяной фальшборт, обледеневший штурвал (`naglfar-ship-helm-wheel`), готический кормовой фонарь (`gothic-stern-ship-lantern`), морская пушка на лафете (`naval-iron-cannon`), рогатый шлем (`wild-hunt-horned-helm`) и штурманский компас (`navigator-brass-compass`).
   - Нижняя часть (отзеркаливает тёплый трюм): переборка (`cutaway-hold-bulkhead-wall`), трап с люковой решёткой (`companionway-hatch-stairs`), настенный масляный фонарь (`hold-bulkhead-oil-lantern`), ящики, сундук (`iron-bound-loot-chest`), мешки и дубовый стол с латунными свечами (`ship-galley-table-stool`).
4. **Юг (`+Y`, ближний пояс камеры — СТРОГО `≤ 25 UU / ≤ 0.83 м`):**
   - Тёмная ледяная вода северного моря (`fab_water_materials` + `water_ripple`) с плоскими треснувшими льдинами (`cracked-sea-ice-floe-south`, `0.45 м = 13.5 UU`), дрейфующими обломками досок (`drifting-wreckage-planks-south`, `0.42 м = 12.6 UU`), бухтами промёрзших канатов (`frozen-rope-coils`, `0.38 м = 11.4 UU`), тяжёлой якорной цепью (`heavy-frost-iron-chain`, `0.35 м = 10.5 UU`), низкими базальтовыми рифами на ЮЗ (`rime-encrusted-sea-rocks-south`, `0.65 м = 19.5 UU`) и притопленной шлюпкой на ЮВ (`moored-hold-skiff-south`, `0.72 м = 21.6 UU`).
   - **Ни один южный проп не превышает `25 UU`** — клетки нижнего трюма (`yellow`, `pink`, `brown`) и все 4 цветных коннектора читаются на 100% без параллакс-перекрытия!

---

## §3. Материалы PBR и микро-сторителлинг тёмного морского фэнтези

### 3.1. Цвето-материальная контрастная пара «Ледяной ад наверху / Тёплый сырой трюм внизу»
| Материальная группа | Физические ID (CC0 / Project) | Настройка PBR (`EV100 = 2.05`, DirectX Normal) | Микро-сторителлинг |
|---|---|---|---|
| Просмолённый корпус и мачты | `Planks023A`, `Planks023C`, `dark_planks`, `Bark012` | Albedo линейный `0.03–0.09`, Roughness `0.48–0.84` (ниже на мокрой ватерлинии) | Соляные разводы, заклёпки, иней в пазах стыков |
| Выбеленная кость (фальшборт, нос, черепа) | `Wood012` (fibrous bone override), `Snow014` | Тёпло-серая выветренная слоновая кость (`0.38–0.52`), Roughness `0.62–0.78`, без пластикового глянца | Трещины, кованые железные хомуты, корка инея по верху |
| Арктический лёд, льдины и сосульки | `Ice001`–`Ice004`, `Snow004`, `Snow006`, `Snow014` | **Жёсткий потолок альбедо снега `≤ 0.80` linear Y** (защита от D3-клиппинга!); лёд Roughness `0.16–0.36`, тонкий голубой SSS-отлив `#5FA8D6` | Слои сжатия в леднике, ломаная мокрая кромка льдин |
| Тёмный трюм и снасти | `dark_wooden_planks`, `Wood051`, `weathered_planks`, `Rope001`, `Rope003`, `rough_linen` | Тёплая смоляная охра/умбра (`0.06–0.16`), Roughness `0.65–0.88` | Подтёки смолы, затёртые ступени трапа, промёрзший пролом слева |
| Воронёная сталь, ржавое железо, латунь | `Metal038`, `Metal009`, `Metal012`, `Metal022`, `rusty_metal_04`, `Metal048A`, `Metal042A` | Металличность `0.92–1.0`, Roughness `0.28–0.56` (латунь трюма `0.22–0.34`, ржавые цепи `0.62–0.78`) | Следы морской коррозии, царапины на рогатом шлеме, наледь на якоре |
| Ледяная вода северного моря | `fab_water_materials` + `water_ripple` + `Rock058`/`Gravel021` | Глубокий ночной индиго `#07111C`, Roughness `≥ 0.16` (без точечного D3-блика от луны) | Шуга и битый лёд у борта |

---

## §4. Освещение (стандарт Мармореали `1 + 6`), `mapGrade` и аудит рисков `ΔE76` / `D3`

### 4.1. Архитектура света (`naglfar-frost-storm`, бюджет строго `1` направленный + `6` точечных)
- **Экспозиция:** фиксированная `EV100 = 2.05` (Lumen + DX12/SM6, автоэкспозиция заблокирована).
- **Единственный направленный свет (с тенями, CSM `3600 UU`):** `rotation = [-55, 30, 0]`, `intensityLux = 3.4`, `colorLinear = [0.54, 0.72, 1.0]` (холодная арктическая штормовая луна).
- **SkyLight:** `intensity = 2.8`, `colorLinear = [0.50, 0.68, 0.98]`.
- **HeroLight (Lighting Channel 1, `litPedestal: false`):** ключевой `6.0 lux` (`#EEF4FF` — нейтрально-холодный для металлической брони Эредина и мантий чародеек) + морозный контровый рим `3.1 lux` (`#78BEFF`).

| # | Имя источника | Позиция UE5 `[X, Y, Z]` (строго вне `±471.67 / ±314.67`) | Сила (`cd`) | Цвет sRGB | Радиус (`UU`) | Тени | Роль и мерцание |
|---|---|---|---|---|---|---|---|
| 1 | `arctic-storm-pool` | `[0, 0, 510]` | `215` | `#7AC0FF` | `1680` | OFF | Сдержанный верхний пул (на 25 cd тише Каэр Морхена, чтобы не засветить `white` льдины `L*=96.7`) |
| 2 | `stern-lantern-nw` | `[-560, -210, 128]` | `64` | `#5CC4FF` | `720` | OFF | Готический кормовой фонарь Дикой Охоты (мерцание `1.7 Hz`, amp `0.16`) |
| 3 | `frost-portal-ne` | `[565, -205, 138]` | `72` | `#48AEFF` | `760` | OFF | Ледяно-голубой навигационный портал у драконьего носа (пульсация `0.85 Hz`, amp `0.22`) |
| 4 | `mainmast-rime-n` | `[10, -405, 155]` | `52` | `#86C8FF` | `800` | OFF | Ледниковый контровой свет на рваных парусах и северной стене торосов |
| 5 | `hold-sconce-sw` | `[-535, 225, 92]` | `68` | `#FFA044` | `680` | OFF | Тёплый масляный фонарь ЮЗ-переборки трюма (мерцание `2.1 Hz`; вынесен за `-535 X`, чтобы не размывать пару `yellow↔pink` на поле!) |
| 6 | `hold-sconce-se` | `[545, 220, 90]` | `64` | `#FF9838` | `680` | OFF | Тёплый фонарь ЮВ-трюма и подсветка пришвартованной шлюпки (мерцание `1.5 Hz`) |

### 4.2. Измеренные цвета зон CIELAB и аудит критических рисков `ΔE76 ≥ 23.2` и `D3 ≤ 0.5%`
На основе точного замера sRGB/CIELAB (`witcher_zone_colors.json`) по `naglfar.webp` выявлены **ДВА критических риска** и **ДВА повышенных**:
| Пара зон | Цвета (sRGB → `L*`) | Сырой `ΔE76` | Смежность / мультизоны | Оценка риска и меры коррекции |
|---|---|---|---|---|
| **`yellow` ↔ `pink`** | `#DBB58E` (`76.1`) ↔ `#DBABAB` (`74.3`) | **`20.58`** | **ДА (2 мультизонные клетки в ЮЗ трюме!)** | **КРИТИЧЕСКИЙ (`< 23.2`)**: почти одинаковая светлота `ΔL*=1.8`! Коррекция: `maskSaturation = 1.44`, `liftSaturation = 1.26`, `maskInverseTintLinear = [0.97, 1.0, 1.04]`, плюс на 4K-плите развести оттенки колец на `±4°` (тёплая охра vs прохладная пыльная роза) и усилить внутренний контур-кольцо → ожидаемый `ΔE76 ≥ 25.4`. |
| **`blue` ↔ `white`** | `#9CD0F0` (`81.0`) ↔ `#E1FAFF` (`96.7`) | **`22.46`** | Нет (разделены `green`/`violet`), но **экстремальный `L*=96.7` на `white`** | **КРИТИЧЕСКИЙ (`< 23.2` + `D3` клиппинг!)**: `white` почти в потолке яркости (`RGB 225,250,255`). Коррекция: `nightEV = -0.36`, `lift = 1.36`, потолок `arctic-storm-pool = 215 cd` + линейный clamp белой льдины `≤ 0.80` удерживают `D3 ≤ 0.5%`, а `maskSaturation = 1.44` уводит `blue` в насыщенный ледяной кобальт → `ΔE76 ≥ 26.8`. |
| **`blue` ↔ `green`** | `#9CD0F0` (`81.0`) ↔ `#93B0A9` (`69.6`) | **`24.36`** | **ДА (смежны на верхней палубе)** | **ВЫСОКИЙ (запас всего +1.16):** `nightTintLinear = [0.95, 0.99, 1.06]` и высокая насыщенность маски разводят голубую корму и серо-шалфейную мидель-палубу до `ΔE76 ≥ 28.5`. |
| **`yellow` ↔ `brown`** | `#DBB58E` (`76.1`) ↔ `#9F714E` (`51.5`) | **`25.26`** | **ДА (смежны в нижнем трюме)** | **СРЕДНИЙ:** стабильное разделение по яркости (`ΔL* = 24.6`), безопасно удерживается `≥ 29.0`, если `hold-sconce-sw/se` не засвечивают центр трюма. |

---

## §5. Внешние VFX (`AnimMask` / Niagara / `reducedMotion`) и Ambience SFX

### 5.1. Карта `AnimMask` (RGBA) и Niagara-эмиттеры (строго внешний периметр)
- **`R` (мерцание огней):** двойная частота — ледяно-голубое дыхание кормового фонаря/портала (`0.85–1.7 Hz`) на верхних краях и тёплое пламя масляных ламп трюма (`1.5–2.1 Hz`) на ЮЗ/ЮВ.
- **`G` (ветер на парусах и такелаже):** порывистое полоскание рваных парусов, вант и боевого вымпела Дикой Охоты (`ampPx = 0.40` при `0.36 Hz`).
- **`B` (вода и морозный пар):** мелкая штормовая рябь тёмной воды вокруг южных льдин и клубы холодного тумана у кормового пролома (`opacity = 0.28`, `#12283E`).
- **`A` (маска спавна Niagara):**
  1. `NS_Env_NaglfarBlizzard` (CPU косая северная пурга и позёмка над тёмными С/З/В полями, `≤ 46` частиц).
  2. `NS_Env_NaglfarFrostMotes` (CPU редкие светящиеся ледяные искры у носового портала и драконьего носа, `≤ 28` частиц).
  3. `NS_Env_NaglfarSpectralFlame` (холодно-синий инстанс `Stylish_Fire_VFX` в кормовом фонаре и жаровне, **встроенные PointLight отключены**).
  4. `NS_Env_NaglfarSeaSpray` (лёгкая водяная пыль и ледяной дымок ниже `Z < -10 UU` над южной водой).
- **WPO-колебания акторов:** `tattered-frozen-sail` (`0.42 Hz`), `tattered-wild-hunt-banner` (`0.55 Hz`), маятник `gothic-stern-ship-lantern` (`2.1° @ 0.48 Hz`), лёгкий крен `hold-bulkhead-oil-lantern` (`1.1° @ 0.31 Hz`), микровибрация `rope-rigging-ladder`.
- **`reducedMotion` и `-Bench`:** все Niagara-эмиттеры, WPO-свинг и пульсация света мгновенно замораживаются на опорном кадре (`t = 0`), гарантируя детерминированный `bench-K1`.

### 5.2. Ambience SFX (шина `Ambience`, тональность Tonic A)
- **Стереоподложка (`90 s` бесшовный цикл, `-38 LUFS`):** пронизывающий северный штормовой ветер, свистящий в натянутых вантах + тяжёлые плески ледяной океанской волны о просмолённый борт и тихий шелест шуги.
- **Точечные one-shots (максимум 3, строго без резких ударных звуков, похожих на боевые):**
  1. Низкий скрип тяжёлых дубовых шпангоутов и натужный стон обледеневшей мачты (`pan -0.45 / +0.35`, каждые `18–42 s`, `-30 LUFS`, HPF `90 Hz`).
  2. Скрежет трущихся морских льдин и сухой треск мороза у восточного носа (`pan +0.62`, каждые `26–58 s`, `-31 LUFS`).
  3. Далёкий приглушённый гул рога Дикой Охоты в ветре или глухой хлопок рваного паруса (`pan -0.55 / +0.50`, каждые `75–150 s`, `-32 LUFS`).
- **Музыкальная совместимость:** тональность `A minor / Locrian` (тагельхарпа, низкие духовые и хор); прибрана область `3–5 kHz` свиста ветра и `≤ 90 Hz` скрипа корпуса; затухание `-4 dB` в бою, `-10 dB` на паузе, mute в `-Bench` и `reducedMotion`.

---

## §6. Полный каталог пропсов (`38` уникальных пропсов — 100% паритет с `props.json` и `sourcing.json`)

| # | Ключ (`props.json`) | Название (RU) | Приор. | Роль | Зона размещения | Габариты `[w,d,h]` м | Путь получения (`acquisition`) |
|---|---|---|---|---|---|---|---|
| 1 | `naglfar-dragon-skull-prow` | Резная костяно-драконья носовая фигура | P0 | hero | `perimeter_e` | `[4.6, 2.2, 4.2]` | `custom_tripo` |
| 2 | `bone-ribcage-gunwale-railing` | Костяной шипастый фальшборт Нагльфара | P0 | backdrop | `perimeter_n_w` | `[4.8, 0.7, 1.8]` | `custom_tripo` |
| 3 | `naglfar-frost-mast-rig` | Обледеневшая мачта с реей и такелажем | P0 | backdrop | `perimeter_n` | `[2.6, 2.6, 8.8]` | `free_kitbash` |
| 4 | `tattered-frozen-sail` | Рваный промёрзший парус | P0 | animated | `perimeter_n` | `[5.2, 0.8, 5.4]` | `free_kitbash` |
| 5 | `naglfar-hull-bulwark-section` | Обшивка корпуса и кормовой надстройки | P0 | backdrop | `perimeter_n_e` | `[6.8, 2.4, 3.6]` | `reuse_existing` |
| 6 | `arctic-glacier-wall-north` | Арктическая ледниковая стена и торосы | P0 | backdrop | `perimeter_n` | `[12.5, 4.5, 7.6]` | `free_direct` |
| 7 | `wild-hunt-frost-portal` | Навигационный рунный портал Дикой Охоты | P0 | animated | `perimeter_n_e` | `[2.2, 2.2, 3.8]` | `custom_tripo` |
| 8 | `cracked-sea-ice-floe-south` | Плоская треснувшая морская льдина (юг) | P0 | backdrop | `perimeter_s_near` | `[5.4, 3.6, 0.45]` | `free_kitbash` |
| 9 | `arctic-sea-ice-ridge` | Вздыбленный ледяной торос | P0 | backdrop | `perimeter_n_w` | `[4.4, 2.8, 2.4]` | `free_direct` |
| 10 | `ice-trapped-wooden-skiff` | Вмёрзшая деревянная шлюпка у носа | P0 | hero | `perimeter_e` | `[4.2, 1.7, 1.25]` | `free_direct` |
| 11 | `moored-hold-skiff-south` | Пришвартованная низкая шлюпка (ЮВ) | P1 | dressing | `perimeter_s_near` | `[3.6, 1.5, 0.72]` | `free_direct` |
| 12 | `gothic-stern-ship-lantern` | Готический кормовой фонарь Нагльфара | P0 | animated | `perimeter_w` | `[0.55, 0.55, 1.35]` | `free_direct` |
| 13 | `hold-bulkhead-oil-lantern` | Тёплый масляный фонарь переборки трюма | P0 | animated | `perimeter_w` | `[0.42, 0.42, 0.92]` | `free_direct` |
| 14 | `naglfar-ship-helm-wheel` | Обледеневший штурвал Нагльфара | P1 | hero | `perimeter_w` | `[1.3, 0.65, 1.65]` | `free_direct` |
| 15 | `cutaway-hold-bulkhead-wall` | Тёмная переборка нижнего трюма | P1 | backdrop | `perimeter_w` | `[4.4, 0.85, 2.8]` | `free_kitbash` |
| 16 | `companionway-hatch-stairs` | Трап и люковая решётка между палубами | P1 | dressing | `perimeter_w` | `[2.1, 1.5, 2.2]` | `free_kitbash` |
| 17 | `frozen-warship-anchor` | Обледеневший корабельный якорь | P1 | hero | `perimeter_e` | `[1.9, 1.2, 2.4]` | `free_kitbash` |
| 18 | `heavy-frost-iron-chain` | Тяжёлая якорная цепь в инее | P1 | dressing | `perimeter_s_near` | `[3.4, 0.45, 0.35]` | `free_direct` |
| 19 | `wild-hunt-horned-helm` | Рогатый шлем воина Дикой Охоты | P1 | dressing | `perimeter_n_w` | `[0.52, 0.55, 0.68]` | `free_direct` |
| 20 | `frozen-fallen-warrior-remains` | Замёрзшие останки павших воинов | P1 | dressing | `perimeter_n_e` | `[1.85, 0.85, 0.52]` | `free_kitbash` |
| 21 | `naval-iron-cannon` | Корабельная чугунная пушка на лафете | P1 | dressing | `perimeter_n_w` | `[2.1, 1.15, 1.2]` | `reuse_existing` |
| 22 | `hold-cargo-crates` | Грузовые корабельные ящики | P1 | dressing | `perimeter_w` | `[1.5, 1.2, 1.25]` | `reuse_existing` |
| 23 | `tarred-ship-barrels` | Просмолённые корабельные бочки | P1 | dressing | `perimeter_e` | `[1.35, 1.25, 1.15]` | `reuse_existing` |
| 24 | `iron-bound-loot-chest` | Окованный железом корабельный сундук | P1 | dressing | `perimeter_w` | `[1.25, 0.78, 0.82]` | `free_direct` |
| 25 | `frozen-rope-coils` | Промёрзшие бухты корабельного каната | P1 | dressing | `perimeter_s_near` | `[1.1, 1.1, 0.38]` | `blender_procedural` |
| 26 | `rope-rigging-ladder` | Обледеневшие ванты и верёвочный трап | P1 | animated | `perimeter_n` | `[1.15, 0.35, 4.4]` | `free_direct` |
| 27 | `wild-hunt-spectral-brazier` | Корабельная жаровня ледяного пламени | P1 | animated | `perimeter_n_w` | `[0.95, 0.95, 1.45]` | `free_direct` |
| 28 | `tattered-wild-hunt-banner` | Изорванное знамя Дикой Охоты | P1 | animated | `perimeter_n_e` | `[1.05, 0.45, 3.2]` | `free_direct` |
| 29 | `icicle-curtain-cluster` | Завеса ледяных сосулек | P1 | dressing | `perimeter_n_e` | `[2.6, 0.4, 1.4]` | `free_kitbash` |
| 30 | `navigator-brass-compass` | Штурманский компас и астролябия | P2 | dressing | `perimeter_w` | `[0.55, 0.55, 0.42]` | `free_direct` |
| 31 | `frost-coated-war-weapons` | Оружие Дикой Охоты в инее | P2 | dressing | `perimeter_e` | `[1.45, 0.65, 0.45]` | `free_kitbash` |
| 32 | `bone-skull-trophy-rack` | Костяной трофейный шест с черепами | P2 | dressing | `perimeter_n` | `[1.3, 0.65, 1.85]` | `free_kitbash` |
| 33 | `stowed-provision-sacks` | Мешки с припасами в трюме | P2 | dressing | `perimeter_w` | `[1.3, 0.95, 0.85]` | `free_direct` |
| 34 | `ship-galley-table-stool` | Стол, табурет и канделябр трюма | P2 | dressing | `perimeter_w` | `[1.6, 0.95, 0.88]` | `free_direct` |
| 35 | `drifting-wreckage-planks-south` | Дрейфующие обломки обшивки (юг) | P2 | dressing | `perimeter_s_near` | `[3.2, 1.4, 0.42]` | `blender_procedural` |
| 36 | `rime-encrusted-sea-rocks-south` | Обледеневшие базальтовые рифы (юг) | P2 | dressing | `perimeter_s_near` | `[2.8, 1.9, 0.65]` | `reuse_existing` |
| 37 | `frost-battered-ship-shield` | Побитый бортовой щит в инее | P2 | dressing | `perimeter_n_w` | `[0.82, 0.25, 0.92]` | `free_direct` |
| 38 | `bilge-water-bucket-cask` | Обледеневшее корабельное ведро и бочонок | P2 | dressing | `perimeter_e` | `[0.72, 0.68, 0.65]` | `free_direct` |

**Сводка по маршрутам получения (`38/38`):** `reuse_existing = 5`, `free_direct = 18`, `free_kitbash = 10`, `blender_procedural = 2`, `custom_tripo = 3` (все 3 позиции Tripo имеют детальный 0-кредитный китбаш-фолбэк из CC0/CC-BY моделей).

---

## §7. Каталог живых проверенных бесплатных 3D-ассетов и PBR-текстур

### 7.1. Правила проверки и политика NoAI
- **100% живая верификация `2026-12-04`:** все слаги Poly Haven проверены по `https://api.polyhaven.com/assets?t=models` и `?t=textures`, все ID AmbientCG проверены по live API, все 32-символьные UID Sketchfab проверены по `api.sketchfab.com/v3/search` (`isDownloadable=true`, лицензия `CC0-1.0` или `CC BY 4.0`, **ноль** тегов `noai`, `stylized`, `cartoon`, `toy`, `lowpoly`, `quixel`, `ai-generated`).
- **Pre-import gate для Sketchfab:** перед скачиванием в продакшен повторно сверить `GET /v3/models/<uid>` (на момент аудита листинг `/v3/models/<uid>` находился под временным HTTP 429 cooldown после 79 поисковых запросов; при изменении лицензии или появлении `noai` модель немедленно заменяется указанным CC0/Blender фолбэком из `sourcing.json`).
- **Жёсткие исключения NoAI:** `Content/Megaplant_Library`, `Content/StyleHex_Studio`, Quixel Megascans, а также отсеянные при аудите `b176be00622c4469a176f42df8e24c2f` и `8bbd59c0b71d40a799f5bb7d87e3c013` (`ai-generated` / `createdwithai`) и `4ca1b6580bc045d28b78edd23629bd35` (стилизация *Sea of Thieves*).

### 7.2. Ключевые проверенные источники (EN search terms & listings)
- **Переиспользуемые проектные CC0-материалы (`sources.json`, без дублирования в `newPbrTextures`):** `Planks023A`, `Wood051`, `Bark012`, `Rock058`, `Gravel021`, `Fabric030`, `Fabric061`, `Leather030`, `Metal038`, `Metal009`, `Metal012`, `Metal042A`, `Metal048A` + процедурный `water_ripple`.
- **Переиспользуемые проектные Poly Haven CC0 (`CREDITS-fab.md` P8 / `mapkit_polyhaven.json`):** `dutch_ship_large_01`, `dutch_ship_medium`, `modular_wooden_pier`, `cannon_01`, `wooden_crate_01`, `wooden_crate_02`, `wooden_barrels_01`, `wooden_lantern_01`, `rock_face_01`, `rock_face_02`, `coastal_cliff_01`.
- **Переиспользуемые AI-allowed Fab-паки:** `Stylish_Fire_VFX` (VfxSTOCK), `FreeParticle_SoftTofu` (SoftTofuVFX, CC BY 4.0), `Water Materials` (tharlevfx, CC BY 4.0, `063155ea-d9d2-4f29-b09f-33270b0bc861`).
- **Новые живые Poly Haven CC0 модели (`19`):** `dutch_ship_large_02`, `ship_pinnace`, `Lantern_01`, `vintage_oil_lamp`, `lantern_chandelier_01`, `wooden_ladder`, `wooden_military_crate`, `wine_barrel_01`, `treasure_chest`, `seadogs_compass`, `antique_estoc`, `ornate_war_hammer`, `wooden_axe`, `compost_bags`, `wooden_table_02`, `wooden_stool_01`, `brass_candleholders`, `kite_shield`, `wooden_bucket_01`.
- **Новые живые Sketchfab CC0 / CC BY 4.0 модели (`25`, только реалистичные PBR / фотограмметрия):**
  - *Корабль, нос, мачты, трюм:* `74e181fdd13c4189b7c6ac6767fda2e0` (*Longboat*, kreinin), `fb547b2a57804d92a66df5da25abef11` (*Dragon Winestopper*, pedbra — фотоскан головы дракона драккара), `37dbe6fb6d1f44caa68a19388c5393ba` (*Drakkar*, fan3d), `d02fad37dc324d6a810ed07e1390aed4` (*Knorr*, Derlvenner), `8490acd37fe24074a827d7c5897a3871` (*Sailing ship*, cyc3w), `ea432335d28047babcd13853c60281fd` (*Ghost of the Seas - galleon*, CMBC), `019353daa98b4bbd89a4b1339fcddf34` (*Ship Helm*, sidouw), `004ccfbb76e6402d800b9cae28d4edae` (*Lost Pirate Treasure in the Hold*, Arran_Brocklehurst_Uni), `c059990bf02a4e4496ce723049d18a8e` (*One half of a wooden anchor stock*, vikingshipmuseum), `fccedd90e6f54e6398e2746fbc0e492e` (*Iron Chain*, mrkamyar), `c7503317f03946d4b0743a5a425a8f8f` (*Ladder wooden rope-13MB*, ahmagh2e).
  - *Арктический лёд и шлюпки:* `5e85cea18e0d453d878ce089da4b0a92` (*Svalbard Ausfonna Glacier Wall*, Sircher), `293eff95dafc409f8d203374e0ff45be` (*Ice Castles NY — Ice Formations*, kalois), `933b3c2ee51c48bb958d06655d1ff8bd` (*Ice Glacier*, gwenchana3), `9922d5678af84adeb1c9b479856446ca` (*Old Rowboat*, toomanydemons), `a9ce4ca0cac14f448c72bb94ad193437` (*Old Boat*, donnichols).
  - *Кость, Дикая Охота, реквизит:* `1aa94c70fc4f40cda0c4ef23c0f44d03` (*Human Spine and Rib-cage*, Cry11y), `d04e251ee8a242fcb57db58f3989def4` (*Human Skeleton 3D Model*, NeyoZ), `7081b32caeda47b5a0ef4d039f244b6e` (*Human skull FREE*, roxyjungle), `16d37d5b94194d8d80518eab17edb3ff` (*Warrior helmet with Hornes*, bhagath2005), `5ae3c72285474862a89d69c2f2ad2246` (*Crates And Barrels*, jeandiz), `f688f86a0fd346c18a66f582fe0629d8` (*Medieval Era Chest*, Geeky_kek), `1e1d14f791dc4196acc413f4a727b759` (*Brazier*, Gatturnart), `0a87672db9ef4059ae559d25f199baf2` (*Medieval banner*, ejtam), `b98b8f64d935415aab0fe9b70074511f` (*Medieval Shield*, CGArtem).
- **Новые живые CC0 PBR-текстуры (`20`):** AmbientCG `Snow004`, `Snow006`, `Snow014`, `Ice001`, `Ice002`, `Ice003`, `Ice004`, `Planks023C`, `Wood012`, `Metal022`, `Rope001`, `Rope003`; Poly Haven `dark_planks`, `dark_wooden_planks`, `weathered_planks`, `wood_planks_grey`, `rough_linen`, `rusty_metal_04`, `burned_ground_01`, `cliff_side`.
- **Поисковые запросы EN (для добора альтернатив):** `"viking longship drakkar realistic pbr"`, `"arctic glacier ice wall photogrammetry"`, `"wooden rowboat skiff pbr"`, `"ribcage spine skeleton bone pbr"`, `"medieval iron lantern cc0"`, `"ship helm steering wheel oak"`.

---

## §8. Черновик `S08ArtBoardProfiles.json` и контрольный чеклист QA

### 8.1. Черновик `S08ArtBoardProfiles.json` (не применяется в этом проходе)
```json
{
  "lightProfiles_draft": {
    "naglfar-frost-storm": {
      "source": "Naglfar spectral Wild Hunt warship in arctic sea storm (Marmoreal-grade PBR): cold storm-moon key [-55,30,0] 3.4 lux + sky 2.8 + restrained arctic-storm-pool 215 cd (protects white ice-floe L*=96.7 from D3 clipping) + 5 outer shadowless practicals (2 glacial frost-blue stern/portal + 1 northern glacier rim + 2 warm lower-hold oil sconces strictly outside frame) = 6/6 budget.",
      "units": { "point": "candelas", "directional": "lux" },
      "directional": {
        "name": "key",
        "posUU": [-350, -150, 600],
        "rotation": [-55, 30, 0],
        "intensity": 3.4,
        "colorLinear": [0.54, 0.72, 1.0],
        "castShadows": true,
        "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
      },
      "sky": { "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome", "lowerHemisphereIsBlack": false, "intensity": 2.8, "colorLinear": [0.50, 0.68, 0.98] },
      "fog": { "colorLinear": [0.09, 0.17, 0.28], "density": 0.30, "heightFalloff": 0.24, "heightZ": -280, "startDistanceUU": 2750, "endDistanceUU": 5900, "maxOpacity": 0.90 },
      "mapGrade": { "nightEV": -0.36, "nightSaturation": 0.84, "lift": 1.36, "nightTintLinear": [0.95, 0.99, 1.06], "maskSaturation": 1.44, "liftSaturation": 1.26, "maskInverseTintLinear": [0.97, 1.0, 1.04] },
      "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
      "heroLight": {
        "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
        "key": { "lux": 6.0, "colorSrgb": "#EEF4FF", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.44, "contactShadowLength": 0.1 },
        "rim": { "lux": 3.1, "colorSrgb": "#78BEFF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.85 },
        "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
      },
      "points": [{ "name": "arctic-storm-pool", "role": "cool", "at": [0.0, 0.0, 510], "intensity": 215, "radiusUU": 1680, "colorLinear": [0.48, 0.75, 1.0] }]
    }
  },
  "board_draft": {
    "id": "naglfar-authored",
    "label": "Naglfar (The Witcher: Realms Fall) - 28 spaces / 7 zones / 4 adjacent vertical deck connections",
    "fixture": "backend/prisma/fixtures/boards/naglfar.topology.json",
    "surface": "map-image",
    "light": "naglfar-frost-storm",
    "k1DistanceMul": 1.25,
    "zoneIconSrgb": {
      "blue": "#9CD0F0", "green": "#93B0A9", "violet": "#7073AE", "white": "#E1FAFF",
      "yellow": "#DBB58E", "pink": "#DBABAB", "brown": "#9F714E"
    },
    "mapFrame": { "kit": "frame-002" },
    "moveSelection": { "plate": { "colorSrgb": "#FFC857" }, "path": { "colorSrgb": "#FFC857" }, "choice": { "colorSrgb": "#4CD2DC", "token": "board.choice" } },
    "readability": {
      "labelPlates": true, "leaderPip": true,
      "reach": { "colorSrgb": "#FFC857", "strokeSrgb": "#14110C", "segments": 48, "widthUU": 3.5, "strokeUU": 1.5 },
      "contactShadow": { "diameterUU": 52, "strength": 0.25, "softness": 0.55 },
      "frameWood": { "valueScaleSrgb": 0.7, "saturation": 0.75 }
    },
    "conceptPaste": { "default": "on", "mode": "paste", "variant": "concept", "offVariant": "lit3d" }
  }
}
```

### 8.2. Обязательный чеклист QA перед приёмкой в UE5 (K1 / K2×1.6 / K2×2.5)
- [ ] **Геймплейная читаемость (`ΔE76 ≥ 23.2`):** измерить все 21 пару зон после применения `mapGrade` на рендере K1; особое внимание парам `yellow↔pink` (`20.58 → ≥25.4`), `blue↔white` (`22.46 → ≥26.8`) и `blue↔green` (`24.36 → ≥28.5`).
- [ ] **Контроль пересвета (`D3 ≤ 0.5%`):** проверить две белые восточные льдины (`white`, `L*=96.7`), северный ледник и блики на тёмной воде — ноль выбитых в `#FFFFFF` пятен.
- [ ] **Читаемость 4 вертикальных переходов (`✦`, `🌀`, `✕`, `✴`):** на K1 (`1920×1080`) и 2×-кропах все 4 пары символов имеют `ΔL* ≥ 32`, не обрезаны рамой и корректно отрабатывают как **полноценно смежные для атак и движения** в топологии.
- [ ] **Южный ближний пояс (`≤ 25 UU`):** ни один южный проп (`cracked-sea-ice-floe-south`, `moored-hold-skiff-south`, `heavy-frost-iron-chain`, `frozen-rope-coils`, `drifting-wreckage-planks-south`, `rime-encrusted-sea-rocks-south`) не перекрывает нижние клетки `yellow`/`pink`/`brown` с игровой камеры.
- [ ] **Бюджет света и теней:** ровно `1` directional + `6` shadowless point lights (все внешние за `|X| > 471.67`, `|Y| > 314.67`), встроенные PointLight внутри `Stylish_Fire_VFX` отключены, `heroLight.litPedestal == false`.
- [ ] **Чистота лицензий и `UM_FBX_v1`:** пройдена повторная проверка `noai` на Sketchfab перед импортом, все атрибуции CC BY 4.0 добавлены в `CREDITS-fab.md`, общий полигонаж инстансов `≤ 450 000 tris`, Nanite OFF, NoCollision, DirectX normal.
- [ ] **Детерминизм `-Bench` и `reducedMotion`:** все Niagara-эмиттеры, WPO-паруса и мерцание фонарей полностью заморожены; шина `Ambience` замьючена.
