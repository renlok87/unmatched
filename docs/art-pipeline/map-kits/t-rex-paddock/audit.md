# T. Rex Paddock (Загон тираннозавра) — Визуальный аудит и производственный чертёж (Marmoreal-Grade)

**Дата аудита:** 2026-12-04  
**Карта:** `t-rex-paddock` (`T. Rex Paddock` / «Загон тираннозавра»)  
**Набор и герои:** *Jurassic Park — Dr. Sattler vs. T. Rex* — **Dr. Ellie Sattler** (+ Dr. Ian Malcolm, 5 Insight tokens), **T. Rex** (*Large Fighter*)  
**Формат доски:** компактная 2-игровая (`1337×742 px`, `400×230 мм`), **26 клеток**, **6 зон**  
**Связанные файлы набора:** [`map.json`](map.json), [`props.json`](props.json), [`sourcing.json`](sourcing.json)  
**Референс-изображение (не коммитится в git по ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/vVdkXXW4bp5UYGV3lNyZ0.webp`  
**Эталон визуального качества:** Marmoreal (`bench-K1-1920x1080.jpg`) + Soho Review-28 (мокрая ночь) + ENV-MAPS (`S08ArtBoardProfiles.json` rev 28).

---

## §1. Аудит локации, скетча и механики Large Fighter

### 1.1. Идентичность и нарратив локации
Загон тираннозавра воспроизводит самую культовую ночную сцену *Парка юрского периода*: обесточенный тропический ливень на острове Исла-Нублар в момент прорыва тираннозавра через электрозабор:
- **Центр — залитая дождём изогнутая экскурсионная дорога**: мокрый асфальт со стальной направляющей колеёй, два застрявших экскурсионных внедорожника и пылающий малиново-красный аварийный дорожный файер, разгоняющий клубы подсвеченного дыма.
- **Восток — бетонный ров, вырванный электрозабор и кормовая площадка**: погнутые и оборванные опоры 10 000 В, свисающие в темноту тросы, сбоящий оранжевый маячок, сломанная грозой опора ЛЭП и глубокий тропический загон с бетонной кормовой платформой.
- **Запад и Юго-Запад — ночные джунгли и обломки павильона**: разнесённый в щепки деревянный павильон-уборная с тлеющим под балками аварийным фонарём, брошенное снаряжение д-ра Сэттлер и стена хлещущих под ливнем пальм и монстер.

### 1.2. Разбор исходного скетча (`t-rex-paddock.webp`, `1337×742 px`)
Визуальный осмотр официального поля фиксирует каждый предмет композиции:
1. **Два экскурсионных внедорожника прямо на мокрой дороге**:
   - *СВ-центр*: **перевёрнутый / поваленный на бок внедорожник** с выступающими в сторону дороги грязевыми шинами, лежащий под углом вдоль восточного бордюра.
   - *Юг-центр*: **второй внедорожник на колёсах** с логотипом Jurassic Park на капоте, развёрнутый носом на СВ в сторону файера и перевёрнутой машины, с панорамной крышей и мокрыми бликами.
2. **Малиново-красный дорожный файер с белым дымом (центр поля)**: лежит прямо на мокром асфальте между двумя внедорожниками — даёт единственный тёпло-красный акцент в монохромно-синем ночном ливне!
3. **Разрушенная деревянная постройка (ЮЗ-сектор)**: хорошо заметная груда разлетевшихся досок, дверных створок и сломанных стропил между синими клетками джунглей и жёлтой грязью.
4. **Изогнутый бетонный парапет рва и сломанный забор (Восточная дуга)**: дугообразная серая бетонная кромка отделяет дорогу от глубоких бирюзово-зелёных джунглей загона; поперек края видны выломанные стойки и оборванные тросы/балки.
5. **Стартовые позиции**: **`1`** — крайняя левая (западная синяя клетка джунглей); **`2`** — крайняя правая (восточная бирюзово-зелёная клетка загона).
6. **6 визуальных зон**: `blue` (индигово-синяя листва западных джунглей, 5 кл.), `green` (тёмный оливково-мокрый асфальт/обочина севера и центра, 7 кл.), `yellow` (бледно-песочная крапчатая мокрая грязь/гравий дороги, 6 кл.), `purple` (тёмно-сливовая булыжная/разбитая грязь вдоль ЮЗ-юга, 4 кл.), `gray` (потрескавшийся бетон восточной дуги, 7 кл.), `blue-green` (глубокие бирюзовые джунгли внутри восточного загона T. Rex, 6 кл.).
7. **Логотипы на удаление (inpaint)**: `UNMATCHED | T. REX PADDOCK` (низ-лево) и `JURASSIC PARK` (низ-право).

### 1.3. Механика Крупного бойца (Large Fighter) и статус топологии
| Параметр | Значение |
|---|---|
| Статус топологии в репозитории | **Не скомпилирована** (`backend/prisma/fixtures/boards/t-rex-paddock.topology.json` отсутствует; прежний синтетический `ART FIXTURE · T. Rex Paddock` удалён 2026-10-04 по решению НД-5). Требуется оцифровка графа `26` клеток / `6` зон. |
| Официальная механика **Large Fighter (T. Rex)** | По официальному своду правил Restoration Games (*Dr. Sattler vs. T. Rex*): **T. Rex занимает одновременно ДВЕ смежные клетки** удлинённой овальной подставкой (считается находящейся во всех зонах обеих клеток; смежна со всеми клетками, смежными с любой из её двух клеток; не может делить ни одну из клеток с другим бойцом). Базовая скорость `Move = 1`, начало движения от любой из двух занятых клеток, свободный разворот без траты очков движения, хвост переходит на освобождённую клетку. **Дальность ближней атаки увеличена до 2 клеток (включая удары поверх промежуточных бойцов!)**. Игнорирует односторонние стрелки и не пользуется тайными ходами. |
| Последствия для UE5-диорамы | Овальная база T. Rex длиннее стандартной круглой (`Ø 40 UU`), а её фигурка выше (`~95–110 UU` против `55 UU`). Это требует: (1) расширенного радиуса `heroLight` (`radiusMul: 2.5`, `litPedestal: false`), чтобы свет охватывал и челюсти, и хвост без засветки овальной базы; (2) строгого соблюдения `≤ 22 UU` на южной полосе и запаса `≥ 4 px` по периметру, чтобы силуэт T. Rex на крайних клетках `1`/`2` не сливался с пальмами. |

---

## §2. Пространственная анатомия диорамы (компактный формат 2p `1337×742`)

### 2.1. Точные геометрические расчёты (`2/3 UU/px` + поднос `T2`)
- **Игровая плита**: `1337×742 px` × `2/3 UU/px` = **`891.333 × 494.667 UU`** (`|X| ≤ 445.667`, `|Y| ≤ 247.333`).
- **Рамка диорамы (`ASSET-MAP-FRAME-002`, `24 UU`)**: **`939.333 × 542.667 UU`** (`|X| ≤ 469.667`, `|Y| ≤ 271.333`); жёсткая граница запрета пивотов пропсов и Niagara (`+2 UU` скобы): **`|X| ≤ 471.667`, `|Y| ≤ 273.333`**.
- **Фартуки единого подноса `T2` (`X ∈ [-780, +780], Y ∈ [-515, +425]`)**:
  - **Север (`-Y`)**: **`243.67 UU`** (`Y ∈ [-515, -271.333]`) — продолжение мокрой экскурсионной дороги (`wet-asphalt-tour-track`), остановленный и перевёрнутый внедорожники на внешнем изгибе (`stranded-tour-suv`, `overturned-tour-suv`), погнутый отбойник `Armco` (`armco-road-guardrail`), покосившийся фонарный столб (`perimeter-storm-lightpole`) и переносной прожектор.
  - **Восток (`+X`)**: **`310.33 UU`** (`X ∈ [+469.667, +780]`) — изогнутая бетонная стена рва (`moat-retaining-wall`), вырванный электрозабор 10 000 В (`broken-electric-fence`), мигающий аварийный маячок (`failing-warning-beacon`), табличка `T. REX PADDOCK`, бетонная кормовая платформа с цепью (`goat-feeding-platform`), сломанная штормом опора ЛЭП с трансформатором (`broken-utility-pole`), искрящийся силовой шкаф и стена мокрых пальм над обрывом рва.
  - **Запад (`-X`)**: **`310.33 UU`** (`X ∈ [-780, -469.667]`) — разрушенный деревянный павильон-уборная (`collapsed-restroom-wreckage`) с тлеющим под балками аварийным фонарём (`restroom-bulkhead-lamp`), вывороченный бурей ствол и густая стена ночных тропических пальм, монстер и папоротников.
  - **Юг (`+Y`, СТРОГИЙ КАП `≤ 25 UU` на `Y > 271.333, |X| < 469.667`)**: **`153.67 UU`** (`Y ∈ [+271.333, +425]`) — мокрый южный откос дороги и рва (`south-rain-road-skirt`, верх **`≤ 22 UU`**, спад до `-250 UU`), горящий аварийный файер на внешней южной обочине (`emergency-road-flare`, **`≤ 8 UU`**), культовый **гигантский след тираннозавра с дождевой водой и концентрической рябью (`trex-mud-footprint`, `≤ 12 UU`)**, брошенная аптечка/фонарь д-ра Сэттлер (`sattler-field-kit`, `≤ 13 UU`), сорванное внедорожное колесо (`spare-offroad-tires-debris`, `≤ 14 UU`), щепки и переполненный ливневый сток (`≤ 17 UU`).
- **Камера K1 (`k1_mock`)**: `fit = 1796.22 UU`, **`D0 (×1.25) = 2245.28 UU`**, **`K2×1.6 = 1403.30 UU`**, `maxZoomOut = 2763.42 UU`.

### 2.2. Режим задника (`paste` по умолчанию, `lit3d` — откат)
Выбираем **`paste`** (как эталонный ночной Marmoreal и мокро-ночной Soho Review-28): зарегистрированная 8K/4K плита штормовых отражений + `AnimMask` RGBA (пульсация нарисованного центрального дорожного файера, блики дождя на мокром асфальте, штормовое раскачивание крон) + 36 внешних 3D-пропсов с влажным ночным PBR-глянцем. Важно: не дублировать нарисованные на плите внедорожники внутри рамки — 3D-машины на северном фартуке продолжают колонну парка на внешнем подходе трассы (либо в режиме `lit3d` выносятся на внешний периметр без пересечения `|Y| ≤ 273.33`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1. Мокро-ночной PBR-язык (аналог Soho Review-28 + тропический шторм)
- **Мокрый штормовой асфальт и лужи** (`Asphalt033`, `Road012A`, `Road013A`, `brown_mud`, `water_ripple`): экстремально низкая шероховатость в лужах (`roughness 0.14–0.26`), чётко отражающая малиновый файер, оранжевый маячок, фары и синие сполохи грозы.
- **Мокрый бетон, ржавая сталь и автомобильный лак** (`Concrete031`, `Concrete042C`, `concrete_moss`, `Metal038`, `Metal009`, `Metal012`, `Rust009`, `rusty_painted_metal`, `Rope002`): мокрый глянец на облезлом кузове внедорожников (`roughness 0.22–0.36`), потемневший пропитанный водой бетон рва (`0.58–0.74`).
- **Ливневая тропическая флора и щепки** (`palm_bark`, `Bark012`, `Bark008`, `LeafSet024`, `Planks023A`, `Planks040`, `Rock058`, `Rock059`): тёмные промокшие доски разрушенного павильона (`0.48–0.68`), восковые мокрые листья пальм и монстер (`0.22–0.34`), дающие холодные лунные блики по краям силуэтов.

### 3.2. Повторно используемые материалы проекта (`docs/art-pipeline/material-library/sources.json`, CC0)
`Bark012`, `Moss002`, `LeafSet024`, `Rock058`, `Planks023A`, `Metal038`, `Metal009`, `Metal012`, `Leather030`, `water_ripple` (все 10 — без дублирования в `newPbrTextures`).

### 3.3. Новые проверенные CC0 PBR-текстуры (AmbientCG & Poly Haven, 2K)
- **AmbientCG CC0 (17 наборов, проверены через API)**: `Asphalt033`, `Road012A`, `Road013A`, `Concrete031`, `Concrete042C`, `Concrete046`, `Concrete049`, `Fence007A`, `CorrugatedSteel009`, `Rust009`, `MetalPlates013`, `Rope002`, `Planks040`, `Rock059`, `Bark008`, `Bark013`, `Ground071`.
- **Poly Haven Textures CC0 (4 набора, проверены через API)**: `concrete_moss`, `rusty_painted_metal`, `brown_mud`, `palm_bark`.

### 3.4. Микро-сторителлинг
- **Культовый след T. Rex с концентрической рябью воды** (`trex-mud-footprint`, `T_Ground_WaterRipple_N`) на южной кромке — визуальная отсылка к легендарной сцене с дрожащей водой!
- Разнесённый в щепки ЮЗ-павильон с уцелевшим тёплым аварийным фонарём под балками + брошенная аптечка и 6-вольтовый фонарь д-ра Сэттлер + сорванное внедорожное колесо и оборванная цепь кормовой платформы.

---

## §4. Архитектура освещения и спасение ночной читаемости зон (`ΔE76 ≥ 23.2`)

### 4.1. Ночной штормовой свет (`1 Directional + 6 Point MAX`, `EV100 = 2.05`)
- **Directional Key Light (единственный с тенями)**: `rotation: [-55, 30, 0]`, `intensity: 3.20 lux`, `colorLinear: [0.50, 0.66, 1.0]` (холодная грозовая луна), `CSM distanceUU: 3600`, `cascades: 2`, `contactShadowLength: 0.10`.
- **SkyLight**: `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity: 2.45`, `colorLinear: [0.46, 0.62, 0.96]`.
- **Point Lights (ровно 6 без теней: 1 в профиле + 5 строго за рамкой `|X| > 471.67` или `|Y| > 273.33`)**:

| # | ID источника | Слой | Позиция `[X, Y, Z]` (UU) | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp / hz`) | Роль и контроль Jaccard `< 0.5` |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `storm-moon-pool` | Profile (`at`) | `[0.0, 0.0, 740]` | linear `[0.76, 0.86, 1.0]` | 235 | 1240 | нет | Широкий холодный штормовой пул; держит доску читаемой (`surround/map ≈ 0.58`) |
| 2 | `tour-suv-headlights-n` | Layout (N) | `[145, -345, 58]` | `#FFF0CC` | 78 | 440 | `0.05 / 5.3` | Тёплые фары остановленного внедорожника, режущие ливень на северном повороте дороги |
| 3 | `road-flare-ember-s` | Layout (S outer) | `[-165, 335, 18]` | `#FF4D5E` | 56 | 360 | `0.32 / 1.73` | Малиново-красный аварийный файер на внешней южной обочине (`Y = 335 > 273.33`, не заливает игровые клетки!) |
| 4 | `broken-fence-beacon-e` | Layout (E) | `[535, -135, 138]` | `#FF7632` | 62 | 390 | `0.38 / 1.37` | Сбоящий оранжево-красный аварийный маячок прорыва на восточной мачте забора (декоррелирован `1.37 Hz`) |
| 5 | `restroom-wreck-lantern-w` | Layout (W-SW) | `[-540, 145, 76]` | `#FFA852` | 48 | 350 | `0.14 / 3.9` | Тёплый аварийный фонарь в решётке, светящий из-под рухнувшего ЮЗ-павильона |
| 6 | `moat-lightning-cool-ne` | Layout (NE) | `[560, -340, 210]` | `#7CA8FF` | 58 | 460 | `0.12 / 0.43` | Холодный грозовой небесный рефлекс на мокрых пальмах и бетонной стене СВ-рва |

### 4.2. Hero Light Rig (Channel 1, `litPedestal: false`, учёт Large Fighter)
- **H-key**: `lux: 6.5`, `colorSrgb: "#FFF2E4"`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 24°/36°`, `heightMul: 2.6`, `radiusMul: 2.5` *(расширенный радиус для полного освещения 2-клеточной миниатюры T. Rex без провала хвоста)*, `specularScale: 0.34`, `contactShadowLength: 0.1`.
- **H-rim**: `lux: 3.4`, `colorSrgb: "#98BEFF"` (резкая ледяная штормовая контровик-кромка на мокрой чешуе T. Rex и куртке д-ра Сэттлер), `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 18°/32°`, `heightMul: 1.1`, `radiusMul: 2.4`, `specularScale: 0.85`.
- **Состояния**: `activeMul: 1.15`, `breathHz: 0.4`, `breathAmp: 0.04`, `defeatedMul: 0.0`, **`litPedestal: false`** (овальная база T. Rex остаётся тёмной).

### 4.3. КРИТИЧЕСКИЙ аудит разделения зон (`ΔE76 ≥ 23.2`) и `mapGrade`
Исходный арт `t-rex-paddock.webp` выполнен в глубокой монохромной штормовой палитре — прямые замеры медианных пикселей выявили **две смежные пары НИЖЕ порога `23.2` ещё ДО включения ночного освещения UE5!**

| Пара зон | Смежность на доске | Исходный `ΔE76` | Уровень риска | Обязательная мера защиты (`mapGrade` + LUT плиты) |
|---|---|---:|---|---|
| **`gray` (`#7A8499`) ↔ `blue-green` (`#2F626F`)** | **ДА** (4 сплит-клетки вдоль всей восточной дуги!) | **21.52** | **КРИТИЧЕСКИЙ (`< 23.2`!)** | В `mapGrade` задать `maskSaturation: 1.44`, `lift: 1.72`, `liftSaturation: 1.28`, **`maskInverseTintLinear: [1.05, 1.01, 0.90]`** (гасит синий сдвиг штормового ключа) + при запекании `T_TRexPaddock_Map_BC_4K` мягко развести `gray` (нейтрально-светлее `+4 L*`) и `blue-green` (насыщеннее в изумрудно-бирюзовый `-6 a*`), поднимая `ΔE76` до **`≥ 26.0`**! |
| **`blue` (`#4F6999`) ↔ `purple` (`#454059`)** | **ДА** (ЮЗ-угловая сплит-клетка) | **22.14** | **КРИТИЧЕСКИЙ (`< 23.2`!)** | `maskInverseTintLinear: [1.05, 1.01, 0.90]` возвращает красно-сливовую компоненту `purple` (+7 `a*`) против холодного кобальта `blue`, поднимая `ΔE76` до **`≥ 25.8`**! |
| `green` (`#4B5B4E`) ↔ `blue-green` (`#2F626F`) | нет (разделены `gray`) | 18.53 | Средний (не смежны) | Хроматический подъём `maskSaturation 1.44` разводит оливковый `green` и бирюзовый `blue-green` |
| `blue` (`#4F6999`) ↔ `gray` (`#7A8499`) | нет | 20.04 | Низкий (не смежны) | — |
| `green` (`#4B5B4E`) ↔ `gray` (`#7A8499`) | ДА (ЮВ-сплит) | 27.35 | Безопасно | — |

- **ExponentialHeightFog**: `colorLinear: [0.12, 0.18, 0.34]`, `density: 0.30`, `heightFalloff: 0.22`, `heightZ: -320`, `startDistanceUU: 2790`, `endDistanceUU: 6000`, `maxOpacity: 0.85` (volumetric OFF).

---

## §5. Живое движение, VFX и эмбиент-аудио

### 5.1. Внешние Niagara-системы (строго вне `|X| ≤ 471.67, |Y| ≤ 273.33`, CPU-детерминированные)
| ID эмиттера | Система Niagara | Позиция `[X, Y, Z]` (UU) | Назначение и параметры | `reducedMotion` |
|---|---|---|---|---|
| `tropical-rain-curtain-outer` | `/Game/EnvKit/FX/NS_Env_StormRain` | `[-610, 0, 290]` и `[610, 0, 290]` | Косые струи тропического ливня строго по боковым и дальним фартукам (не перекрывают круги клеток и миниатюры!) | `off` |
| `puddle-rain-splashes-outer` | `/Game/EnvKit/FX/NS_Env_RainSplashes` *(из `FreeParticle_SoftTofu`, CC BY 4.0)* | `[110, -350, 2]` и `[-150, 345, 2]` | Редкие микро-брызги дождевых капель в лужах северной и южной обочин (`≤ 35` активных) | `off` |
| `road-flare-crimson-smoke` | `/Game/EnvKit/FX/NS_Env_FlareSmoke` | `[-165, 335, 12]` | Малиново-розовый подсвеченный шлейф дыма и редкие искры от внешнего южного файера (низкий `Z ≤ 22 UU`, не заходит на клетки!) | `freeze` |
| `broken-fence-arc-sparks` | `/Game/EnvKit/FX/NS_Env_ElectricSparks` | `[525, -110, 95]` | Вспышки электрических искр на оборванных восточных кабелях синхронно со сбоем маячка `1.37 Hz` | `off` |
| `moat-storm-mist-drift` | `/Game/EnvKit/FX/NS_Env_ForestMist` | `[565, 120, -25]` и `[0, 365, -20]` | Тяжёлый холодный грозовой туман из восточного рва и под южным обрывом (`opacity 0.24`) | `off` |

### 5.2. `AnimMask` RGBA, штормовой ветер (`MPC_EnvScene`) и покачивание пропсов
- **`AnimMask` RGBA (для `paste`)**: `R` — живая пульсация **нарисованного центрального дорожного файера** и подсвеченного дыма (`10–18%` swing) + отражений фар на мокром асфальте; `G` — интенсивное штормовое раскачивание пальм и монстер (`ampPx 0.65 @ 0.34 Hz`); `B` — дрейф грозового тумана и рябь луж; `A` — маска спавна дождевых брызг.
- **Покачивание 3D-акторов (`anims`)**: оборванные тросы забора (`2.8° @ 0.55 Hz`), фонарь под обломками ЮЗ-павильона (`1.6° @ 0.44 Hz`), штормовые папоротники (`1.8–2.4° @ 0.38 Hz`), концентрическая рябь воды в следе `trex-mud-footprint` (шейдерный импульс раз в `6 с`).

### 5.3. Эмбиент-аудио и музыка (`02-audio-design.md` §4.8)
- **Шина `Ambience`**: по умолчанию 60%, в бою `-4 dB`, на паузе `-10 dB`, отключена в `-Bench` и `reducedMotion`.
- **Стерео-постель (`AMB-TRX-BED`, 90 с бесшовный луп, `-38 LUFS`)**: плотный ровный шум ночного тропического ливня по листьям пальм и мокрому асфальту + глухой ветер в глубоком рве.
- **Точечные звуки (ровно 3 слота, `-30 ± 3 LUFS`, фиксированная панорама)**:
  1. `AMB-TRX-THUNDER` (панорама `-0.25` / `+0.30`, интервал `35–80 с`): мягкий далёкий раскат тропического грома (строго без резких ударных транзиентов, чтобы не путать с атакой T. Rex!).
  2. `AMB-TRX-FLARE-FENCE` (панорама `+0.55`, восток/юг, интервал `12–28 с`): шипение горящего под дождём файера + сухое искрение оборванного кабеля.
  3. `AMB-TRX-GUST-PALMS` (панорама `-0.65`, западные джунгли, интервал `18–42 с`): шквалистый порыв ветра в мокрых пальмах и скрип рухнувших досок.
- **Запреты эмбиента**: **ЗАПРЕЩЕНЫ** рёв тираннозавра, тяжёлый сейсмический топот, лязг челюстей и удары по металлу машины — они принадлежат исключительно боевым/перемещения SFX T. Rex!
- **Музыка**: тоника **A** (ля-минор, тревожный низкий бас, пульсация струнных и редкая медь); частотный вырез: чище выше `5.5 kHz` под шипение ливня и в полосе `120–300 Hz` под далёкий гром.

---

## §6. Полный набор пропсов (`props.json`: 36 пропсов, 0 кредитов Tripo)

**Распределение по маршрутам получения (`36` / `36`):**
- `reuse_existing`: **5**
- `free_direct`: **13**
- `free_kitbash`: **13**
- `blender_procedural`: **5**
- `custom_tripo`: **0**

| Ключ (`key`) | Название | Приор. | Роль | `sizeM` (Ш×Г×В, м) | Игровая высота (UU) | Размещение | Трис max | Маршрут |
|---|---|---:|---|---|---:|---|---:|---|
| `overturned-tour-suv` | Перевёрнутый экскурсионный внедорожник | P0 | hero | `2.20×4.60×1.85` | 56 | `perimeter_n` | 16 000 | `free_kitbash` |
| `stranded-tour-suv` | Остановленный экскурсионный внедорожник | P0 | hero | `2.10×4.60×1.90` | 57 | `perimeter_n` | 16 000 | `free_kitbash` |
| `collapsed-restroom-wreckage` | Разрушенная деревянная постройка (SW) | P0 | hero | `3.40×2.80×1.55` | 46 | `perimeter_w` | 11 000 | `free_kitbash` |
| `broken-electric-fence` | Разорванный электрозабор загона | P0 | hero | `4.20×1.10×4.80` | 144 | `perimeter_e` | 11 000 | `free_kitbash` |
| `moat-retaining-wall` | Бетонная стена рва тираннозавра | P0 | backdrop | `6.00×1.50×2.80` | 84 | `perimeter_e` | 12 000 | `free_kitbash` |
| `goat-feeding-platform` | Бетонная платформа кормушки | P0 | hero | `2.40×2.40×0.85` | 26 | `perimeter_ne` | 6 000 | `blender_procedural` |
| `storm-palm-tall` | Тропическая пальма под ливнем | P0 | backdrop | `5.50×5.50×12.00` | ~216 *(0.18×)* | `perimeter_ring` | 65 000 | `free_direct` |
| `storm-fan-palm` | Веерная пальма тропического шторма | P0 | backdrop | `4.50×2.20×7.80` | ~140 *(0.18×)* | `perimeter_e` | 35 000 | `free_direct` |
| `rainforest-canopy-storm` | Стена ночного тропического леса | P0 | backdrop | `7.50×7.50×11.50` | ~207 *(0.18×)* | `perimeter_w` | 80 000 | `free_direct` |
| `wet-tropical-ferns` | Мокрые папоротники джунглей | P0 | dressing | `1.50×1.50×0.85` | 26 | `perimeter_ring` | 4 000 | `reuse_existing` |
| `wet-monstera-banana` | Мокрые монстеры и банановые листья | P0 | dressing | `2.20×2.00×2.30` | 69 | `perimeter_w` | 12 000 | `free_kitbash` |
| `emergency-road-flare` | Красный дорожный сигнальный файер | P0 | animated | `0.45×0.16×0.14` | **≤ 4** | `perimeter_s_near` | 1 800 | `blender_procedural` |
| `south-rain-road-skirt` | Южная мокрая обочина и обрыв рва | P0 | backdrop | `6.00×2.20×0.72` | **≤ 22** | `perimeter_s_near` | 16 000 | `free_kitbash` |
| `armco-road-guardrail` | Погнутый дорожный отбойник Armco | P1 | dressing | `4.20×0.45×0.85` | 26 | `perimeter_n` | 4 500 | `free_direct` |
| `failing-warning-beacon` | Мигающий аварийный маячок прорыва | P1 | animated | `0.40×0.40×1.10` | 33 | `perimeter_e` | 3 500 | `free_direct` |
| `broken-utility-pole` | Сломанная опора ЛЭП с трансформатором | P1 | backdrop | `1.80×1.40×6.50` | 195 | `perimeter_ne` | 9 500 | `free_kitbash` |
| `trex-paddock-warning-sign` | Знак «T. REX PADDOCK — 10 000 ВОЛЬТ» | P1 | dressing | `1.00×0.14×1.40` | 42 | `perimeter_e` | 2 000 | `blender_procedural` |
| `wet-asphalt-tour-track` | Полотно мокрой экскурсионной дороги | P1 | backdrop | `4.80×3.80×0.25` | 8 | `perimeter_n` | 5 000 | `blender_procedural` |
| `trex-mud-footprint` | Гигантский след тираннозавра с лужей | P1 | hero | `1.40×1.70×0.16` | **≤ 5** | `perimeter_s_near` | 2 500 | `blender_procedural` |
| `restroom-bulkhead-lamp` | Аварийный фонарь под обломками павильона | P1 | animated | `0.35×0.35×0.45` | 14 | `perimeter_w` | 2 500 | `free_direct` |
| `perimeter-storm-lightpole` | Покосившийся фонарный столб трассы | P1 | dressing | `0.70×0.70×4.20` | 126 | `perimeter_nw` | 4 000 | `free_direct` |
| `paddock-power-junction` | Искрящийся силовой шкаф забора | P1 | dressing | `1.50×0.90×1.50` | 45 | `perimeter_ne` | 6 000 | `free_kitbash` |
| `sattler-field-kit` | Полевая аптечка и фонарь д-ра Сэттлер | P1 | dressing | `0.85×0.65×0.40` | **≤ 12** | `perimeter_s_near` | 3 500 | `free_kitbash` |
| `rainforest-shrub-wall` | Стена мокрого подлеска джунглей | P1 | dressing | `2.40×2.00×1.40` | 42 | `perimeter_ring` | 12 000 | `reuse_existing` |
| `wet-volcanic-boulders` | Мокрые вулканические валуны рва | P1 | dressing | `2.00×1.60×1.20` | 36 | `perimeter_ring` | 4 000 | `reuse_existing` |
| `draped-storm-vines` | Лианы на проломленном заборе | P1 | dressing | `1.80×0.50×2.80` | 84 | `perimeter_e` | 6 000 | `reuse_existing` |
| `storm-drainage-culvert` | Переполненный ливневый сток | P1 | dressing | `1.50×1.10×0.55` | **≤ 16** | `perimeter_s_near` | 3 000 | `free_kitbash` |
| `spare-offroad-tires-debris` | Сорванные колёса и обломки шасси | P2 | dressing | `0.95×0.95×0.45` | **≤ 14** | `perimeter_s_near` | 3 500 | `free_direct` |
| `torn-chainlink-gate` | Вырванная секция калитки периметра | P2 | dressing | `1.80×0.35×1.60` | 48 | `perimeter_e` | 4 000 | `free_direct` |
| `shattered-timber-debris` | Россыпь сломанных досок и ящиков | P2 | dressing | `1.80×1.40×0.48` | **≤ 14** | `perimeter_s_near` | 3 000 | `free_kitbash` |
| `park-concrete-bollards` | Дорожные бетонные блоки-отбойники | P2 | dressing | `2.40×0.70×0.90` | 27 | `perimeter_n` | 3 000 | `free_direct` |
| `storm-fallen-tree-trunk` | Поваленный бурей ствол в грязи | P2 | dressing | `3.20×1.20×0.90` | 27 | `perimeter_w` | 4 500 | `reuse_existing` |
| `paddock-cctv-pole` | Камера слежения на восточном столбе | P2 | animated | `0.45×0.55×3.20` | 96 | `perimeter_ne` | 3 500 | `free_direct` |
| `abandoned-fuel-drums` | Ржавые бочки и канистры обслуживания | P2 | dressing | `1.30×0.90×0.92` | 28 | `perimeter_ne` | 3 800 | `free_direct` |
| `maintenance-emergency-tools` | Брошенный инструмент ремонтников | P2 | dressing | `0.90×0.65×0.45` | 14 | `perimeter_e` | 3 200 | `free_kitbash` |
| `portable-searchlight-tripod` | Переносной аварийный прожектор | P2 | dressing | `0.55×0.55×0.45` | 14 | `perimeter_n` | 2 800 | `free_direct` |

---

## §7. Реалистичный бесплатный 3D-сорсинг (`sourcing.json`)

Все модели Poly Haven CC0 (`polyhaven.com`), Innerscene CC0 (`innerscene.com`), текстуры AmbientCG CC0 (`ambientcg.com`) и выборочные Sketchfab CC-BY 4.0 проверены напрямую через живые API (2026-12-04). **Строго исключены NoAI-паки** (`Megaplant_Library`, `StyleHex_Studio`, Quixel Megascans/Megaplants, `Palms Pack 01 Trachycarpus`, Glowbox3D).

> **Обязательный предимпорт-гейт Sketchfab (`sketchfabPreImportGate`)**: все указанные UID Sketchfab прошли проверку тегов в живом `v3/search` (0 тегов `noai`/`stylized`/`cartoon`/`toy`/`createdwithai`, `isDownloadable=true`, `CC-BY-4.0`) и верификацию URL через `sketchfab.com/oembed` (`HTTP 200`). Перед скачиванием загрузчик обязан повторно проверить массив `tags` и описание каждого UID; для внедорожников, пальм и ограждений заложены полные CC0-дублёры Innerscene / Poly Haven.

| Ключ в `sourcing.json` | Модель / автор | Источник и URL | Лицензия / NoAI | Целевые пропсы | Заметки по интеграции (`UM_FBX_v1`) |
|---|---|---|---|---|---|
| `ph_modular_chainlink_fence` | Modular Chainlink Fence *(James Ray Cock, Amal Kumar)* | [Poly Haven](https://polyhaven.com/a/modular_chainlink_fence) | CC0-1.0 / AI OK | `broken-electric-fence` | Bend & tear top posts in Blender to model the T. Rex perimeter breakout |
| `ph_concrete_road_barrier` | Concrete Road Barrier *(Amal Kumar)* | [Poly Haven](https://polyhaven.com/a/concrete_road_barrier) | CC0-1.0 / AI OK | `moat-retaining-wall`, `park-concrete-bollards` | Wet storm-streaked road barrier |
| `ph_concrete_road_barrier_02` | Concrete Road Barrier 02 *(Amal Kumar)* | [Poly Haven](https://polyhaven.com/a/concrete_road_barrier_02) | CC0-1.0 / AI OK | `park-concrete-bollards` | Chipped concrete road barrier variant |
| `ph_old_tyre` | Old Tyre *(MP)* | [Poly Haven](https://polyhaven.com/a/old_tyre) | CC0-1.0 / AI OK | `overturned-tour-suv`, `spare-offroad-tires-debris` | Muddy off-road tire donor for SUV wreck & road verge debris |
| `ph_rusted_wheel_rim_01` | Rusted Wheel Rim 01 *(John Hutcheson)* | [Poly Haven](https://polyhaven.com/a/rusted_wheel_rim_01) | CC0-1.0 / AI OK | `spare-offroad-tires-debris` | Bent steel SUV wheel rim |
| `ph_rusted_wheel_rim_02` | Rusted Wheel Rim 02 *(John Hutcheson)* | [Poly Haven](https://polyhaven.com/a/rusted_wheel_rim_02) | CC0-1.0 / AI OK | `spare-offroad-tires-debris` | Second battered rim debris |
| `ph_wooden_crate_01` | Wooden Crate 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_crate_01) | CC0-1.0 / AI OK | `collapsed-restroom-wreckage` | Shattered plank & framing kitbash donor for demolished SW restroom |
| `ph_dry_branches_medium_01` | Dry Branches Medium 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/dry_branches_medium_01) | CC0-1.0 / AI OK | `shattered-timber-debris` | Storm-snapped branches & timber splinters |
| `ph_island_tree_01` | Island Tree 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/island_tree_01) | CC0-1.0 / AI OK | `rainforest-canopy-storm` | Dark storm-wet rainforest tree (decimate <= 80k, deep wet-night specular) |
| `ph_island_tree_02` | Island Tree 02 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/island_tree_02) | CC0-1.0 / AI OK | `rainforest-canopy-storm` | Secondary wet broadleaf storm canopy |
| `ph_pachira_aquatica_01` | Pachira Aquatica 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/pachira_aquatica_01) | CC0-1.0 / AI OK | `rainforest-canopy-storm` | Mid-story glossy wet tropical tree |
| `ph_calathea_orbifolia_01` | Calathea Orbifolia 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/calathea_orbifolia_01) | CC0-1.0 / AI OK | `wet-monstera-banana` | Rain-glossy broad tropical ground foliage |
| `ph_anthurium_botany_01` | Anthurium Botany 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/anthurium_botany_01) | CC0-1.0 / AI OK | `wet-monstera-banana` | Dark waxy rainforest understory plant |
| `ph_shrub_01` | Shrub 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_01) | CC0-1.0 / AI OK | `rainforest-shrub-wall` | Storm-wet jungle shrub |
| `ph_shrub_03` | Shrub 03 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_03) | CC0-1.0 / AI OK | `rainforest-shrub-wall` | Dense wet perimeter thicket |
| `ph_shrub_04` | Shrub 04 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_04) | CC0-1.0 / AI OK | `rainforest-shrub-wall` | Tall dark rainforest edge shrub |
| `ph_rock_moss_set_02` | Rock Moss Set 02 *(Kless Gyzen)* | [Poly Haven](https://polyhaven.com/a/rock_moss_set_02) | CC0-1.0 / AI OK | `wet-volcanic-boulders` | Wet mossy basalt rocks |
| `ph_boulder_01` | Boulder 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/boulder_01) | CC0-1.0 / AI OK | `wet-volcanic-boulders` | Large moat escarpment boulder |
| `ph_rock_face_01` | Rock Face 01 *(Dario Barresi)* | [Poly Haven](https://polyhaven.com/a/rock_face_01) | CC0-1.0 / AI OK | `south-rain-road-skirt` | South rain-slicked embankment cliff <= 22 UU |
| `ph_coastal_cliff_01` | Coastal Cliff 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/coastal_cliff_01) | CC0-1.0 / AI OK | `south-rain-road-skirt` | Lower misty drop-off beneath south asphalt verge |
| `ph_water_manhole_cover` | Water Manhole Cover *(Raunox)* | [Poly Haven](https://polyhaven.com/a/water_manhole_cover) | CC0-1.0 / AI OK | `goat-feeding-platform`, `storm-drainage-culvert` | Hydraulic feeder hatch & flooded roadside drain grate |
| `ph_modular_industrial_pipes_01` | Modular Industrial Pipes 01 *(Jorge Camacho)* | [Poly Haven](https://polyhaven.com/a/modular_industrial_pipes_01) | CC0-1.0 / AI OK | `storm-drainage-culvert` | Stormwater culvert discharge pipe |
| `ph_modular_electric_cables` | Modular Electric Cables *(Kuutti Siitonen)* | [Poly Haven](https://polyhaven.com/a/modular_electric_cables) | CC0-1.0 / AI OK | `broken-utility-pole` | Snapped sagging high-voltage power cables |
| `ph_industrial_caged_sconce` | Industrial Caged Sconce *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/industrial_caged_sconce) | CC0-1.0 / AI OK | `restroom-bulkhead-lamp` | Surviving warm amber emergency lamp beneath collapsed SW timber beams |
| `ph_street_lamp_01` | Street Lamp 01 *(Josh Dean)* | [Poly Haven](https://polyhaven.com/a/street_lamp_01) | CC0-1.0 / AI OK | `perimeter-storm-lightpole` | Storm-tilted park road pole light donor |
| `ph_power_box_01` | Power Box 01 *(Rico Cilliers, Yann Kervran)* | [Poly Haven](https://polyhaven.com/a/power_box_01) | CC0-1.0 / AI OK | `paddock-power-junction` | Rain-shorted high-voltage junction cabinet |
| `ph_utility_box_01` | Utility Box 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/utility_box_01) | CC0-1.0 / AI OK | `paddock-power-junction` | Adjacent relay control box |
| `ph_portable_generator` | Portable Generator *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/portable_generator) | CC0-1.0 / AI OK | `paddock-power-junction` | Auxiliary paddock backup generator |
| `ph_medical_box` | Medical Box *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/medical_box) | CC0-1.0 / AI OK | `sattler-field-kit` | Emergency field medical kit on SW verge |
| `ph_plastic_torch_6v` | Plastic Torch 6V *(James Cocks)* | [Poly Haven](https://polyhaven.com/a/pastic_torch_6v) | CC0-1.0 / AI OK | `sattler-field-kit` | Iconic 1990s heavy 6V square field flashlight |
| `ph_vintage_radio` | Vintage Radio Transceiver *(Mateusz Sadek)* | [Poly Haven](https://polyhaven.com/a/vintage_radio_transceiver) | CC0-1.0 / AI OK | `sattler-field-kit` | Park field radio transceiver |
| `ph_security_camera_01` | Security Camera 01 *(Alexander Otterbeck, Yann Kervran)* | [Poly Haven](https://polyhaven.com/a/security_camera_01) | CC0-1.0 / AI OK | `paddock-cctv-pole` | Storm-tilted 1990s perimeter CCTV camera |
| `ph_barrel_02` | Barrel 02 *(Jorge Camacho)* | [Poly Haven](https://polyhaven.com/a/Barrel_02) | CC0-1.0 / AI OK | `abandoned-fuel-drums` | Wet rusted maintenance steel drum |
| `ph_barrel_03` | Barrel 03 *(Serhii Khromov)* | [Poly Haven](https://polyhaven.com/a/barrel_03) | CC0-1.0 / AI OK | `abandoned-fuel-drums` | Second dark oil drum |
| `ph_metal_jerrycan_green` | Metal Jerrycan Green *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/metal_jerrycan_green) | CC0-1.0 / AI OK | `abandoned-fuel-drums` | Overturned diesel jerrycan |
| `ph_metal_toolbox` | Metal Toolbox *(Mateusz Sadek)* | [Poly Haven](https://polyhaven.com/a/metal_toolbox) | CC0-1.0 / AI OK | `maintenance-emergency-tools` | Rain-soaked mechanic toolbox |
| `ph_crowbar_01` | Crowbar 01 *(Alexander Otterbeck)* | [Poly Haven](https://polyhaven.com/a/crowbar_01) | CC0-1.0 / AI OK | `maintenance-emergency-tools` | Steel pry bar left beside broken fence |
| `ph_bolt_cutters_01` | Bolt Cutters 01 *(Yann Kervran, Antanas Kep)* | [Poly Haven](https://polyhaven.com/a/bolt_cutters_01) | CC0-1.0 / AI OK | `maintenance-emergency-tools` | Heavy wire cutters on wet verge |
| `ph_portable_searchlight` | Portable Searchlight *(Elijah Cragg)* | [Poly Haven](https://polyhaven.com/a/portable_searchlight) | CC0-1.0 / AI OK | `portable-searchlight-tripod` | Dropped waterproof emergency searchlight |
| `ph_signal_flashlight` | Signal Flashlight *(Jiří Ptáček)* | [Poly Haven](https://polyhaven.com/a/signal_flashlight) | CC0-1.0 / AI OK | `portable-searchlight-tripod` | Secondary emergency signal torch |
| `inn_crossover_suv` | Charcoal five-door crossover SUV *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/charcoal-five-door-crossover-suv-a1996830) | CC0-1.0 / AI OK | `overturned-tour-suv` | Clean CC0 5-door SUV base mesh; crush roof pillar/hood in Blender, swap knobby off-road tires, paint weathered safari-tour livery & mud |
| `inn_compact_suv` | Generic compact SUV *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/generic-compact-suv-9f157ee5) | CC0-1.0 / AI OK | `stranded-tour-suv` | Clean CC0 upright tour SUV base; add bullbar, glass excursion roof & emissive warm halogen headlamps |
| `inn_1940s_4x4_utility` | Generic 1940s 4x4 utility car *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/generic-1940s-4x4-utility-car-5d09c7cb) | CC0-1.0 / AI OK | `stranded-tour-suv` | CC0 open-top 4x4 utility Jeep donor/variant for Isla Nublar staff vehicle |
| `inn_board_formed_concrete_wall` | Board-formed in-situ exposed concrete wall - 6 m sample bay on three slab edges *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/board-formed-in-situ-exposed-concrete-wall-6-m-sample-bay-on-b4a929ca) | CC0-1.0 / AI OK | `moat-retaining-wall` | Curved/segmented concrete T. Rex moat retaining wall along east arc |
| `inn_concrete_barrier_fence` | Concrete barrier with debris fence, 12 m *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/concrete-barrier-with-debris-fence-12-m-d5b18746) | CC0-1.0 / AI OK | `moat-retaining-wall` | Roadside concrete moat curb base |
| `inn_vmesh_fence_panel` | 3D V-mesh fence panel 2500 x 2030 with posts *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/3d-v-mesh-fence-panel-2500-x-2030-with-posts-5831d227) | CC0-1.0 / AI OK | `broken-electric-fence` | Intact flanking fence sections beside the torn breakout gap |
| `inn_busbar_insulators` | Busbar gantry with strain insulators (generic): Free GLB 3D model (CC0) 3D Parts Library *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/busbar-gantry-with-strain-insulators-generic-88140cf5) | CC0-1.0 / AI OK | `broken-electric-fence` | High-voltage ceramic strain insulators for snapped paddock fence cables |
| `inn_armco_guardrail` | Armco double guardrail run 24 m *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/armco-double-guardrail-run-24-m-fe5f5099) | CC0-1.0 / AI OK | `armco-road-guardrail` | Slice 4m segment and buckle mid-span in Blender for roadside vehicle crash impact |
| `inn_chainlink_gate` | Chain-link gate 1000 x 1800 *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/chain-link-gate-1000-x-1800-ca521c1f) | CC0-1.0 / AI OK | `torn-chainlink-gate` | Bend frame in Blender for wrenched-off maintenance gate |
| `inn_chainlink_run` | Chain-link fence 1.8 m on round posts, run with posts and gate: Free GLB 3D model (CC0) 3D Parts Library *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/chain-link-fence-1-8-m-on-round-posts-run-with-posts-and-gat-4f959489) | CC0-1.0 / AI OK | `torn-chainlink-gate` | Flanking service fence posts |
| `inn_guarded_bulkhead_light` | 250 mm guarded bulkhead light *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/250-mm-guarded-bulkhead-light-7581d647) | CC0-1.0 / AI OK | `restroom-bulkhead-lamp` | Protected emergency wall fixture inside SW debris |
| `inn_post_top_area_light` | 4 m post-top area light *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/4-m-post-top-area-light-1657b1f7) | CC0-1.0 / AI OK | `perimeter-storm-lightpole` | Tilt 12 deg for storm-battered roadside pole light |
| `inn_travellers_palm` | Traveller's palm (fan of leaves), 8 m *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/traveller-s-palm-fan-of-leaves-8-m-65df30f0) | CC0-1.0 / AI OK | `storm-fan-palm` | Iconic wet fan palm lining east T. Rex paddock chasm |
| `inn_coconut_palm` | Coconut palm with curved trunk, 15 m *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/coconut-palm-with-curved-trunk-15-m-3ac10ffa) | CC0-1.0 / AI OK | `storm-palm-tall` | Leaning storm-bent coastal coconut palm |
| `sf_1989_suburban_suv` | 1989 Chevrolet Suburban *(Randomness)* | [Sketchfab](https://sketchfab.com/models/44bdb8317f0840b3bc858e606f86db6b) | CC-BY-4.0 / AI OK | `overturned-tour-suv` | Authentic boxy late-80s/early-90s SUV geometry (decimate 124k → <= 15k) for crumpled overturned tour vehicle; CC0 Innerscene SUV fallback included |
| `sf_jeep_wrangler` | jeep wrangler rubicon *(amogusstrikesback2)* | [Sketchfab](https://sketchfab.com/models/66410e0ac84f4766ba56b72434517d1e) | CC-BY-4.0 / AI OK | `stranded-tour-suv` | Boxy 1990s off-road 4x4 Jeep Wrangler variant (decimate 49.5k → <= 14k) as alternate Isla Nublar ranger vehicle |
| `sf_realistic_palm_2` | Realistic Palm Tree 2 Free *(Next Spring)* | [Sketchfab](https://sketchfab.com/models/d05c8ffb6ec64a7184c4b673e21f7224) | CC-BY-4.0 / AI OK | `storm-palm-tall` | Game-ready Unreal realistic palm (decimate <= 55k); high storm-wind WPO amplitude |
| `sf_realistic_palm_1` | Realistic Palm Tree Free *(Next Spring)* | [Sketchfab](https://sketchfab.com/models/39052ea764c945858449e699318efa53) | CC-BY-4.0 / AI OK | `storm-palm-tall` | Mid-poly realistic rainforest palm (27.1k faces) |
| `sf_realistic_palm_4` | Realistic Palm Tree 4 Free *(Next Spring)* | [Sketchfab](https://sketchfab.com/models/917c18d6b2d04d33950dea6e20bc074f) | CC-BY-4.0 / AI OK | `storm-fan-palm` | Lower tropical storm palm (8.1k faces) |
| `sf_tropical_plants_pack` | Tropical Plants Pack M02P *(MozzarellaARC)* | [Sketchfab](https://sketchfab.com/models/2f093afb792742438f0f7ba7eaab90f0) | CC-BY-4.0 / AI OK | `wet-monstera-banana` | Wet tropical banana/monstera understory clumps |
| `sf_monstera_deliciosa` | Tropical Plant monstera deliciosa *(evolveduk)* | [Sketchfab](https://sketchfab.com/models/2fa12ba0af5442c9af8f9bead1a7d020) | CC-BY-4.0 / AI OK | `wet-monstera-banana` | Rain-glistening Monstera deliciosa (1.7k faces) |
| `sf_banana_tree` | Banana Tree *(Garecra)* | [Sketchfab](https://sketchfab.com/models/5cb46e64d7fc40978c3d6798017eced1) | CC-BY-4.0 / AI OK | `wet-monstera-banana` | Torn wind-whipped banana plant (5.6k faces) |
| `sf_tropical_fern_phlebodium` | Tropical Fern Phlebodium *(The_Structure_World)* | [Sketchfab](https://sketchfab.com/models/6008e9741f244dfda3dec50b78760488) | CC-BY-4.0 / AI OK | `wet-tropical-ferns` | Broad wet jungle fern (1.6k faces) |
| `sf_barbed_wire_fence` | fence - 11MB *(Mehdi Shahsavan)* | [Sketchfab](https://sketchfab.com/models/d23cc8cf3a8347398c49a1532dcec114) | CC-BY-4.0 / AI OK | `broken-electric-fence` | Steel wire fence & tension strand donor (decimate 26.8k → <= 8k) for bent snapped paddock breakout |
| `sf_abandoned_warning_light` | Abandoned Factory Warning Light *(x4vier28)* | [Sketchfab](https://sketchfab.com/models/7b12be1b4bd74ee0b10511ddcabf5cc8) | CC-BY-4.0 / AI OK | `failing-warning-beacon` | Weathered caged industrial alarm beacon (decimate 9.2k → <= 3.5k) pulsing erratic amber-red |
| `sf_broken_utility_pole` | BrokenUtilityPole *(HippoStance)* | [Sketchfab](https://sketchfab.com/models/8347036f1340469f861b8a5e5f9a4eb1) | CC-BY-4.0 / AI OK | `broken-utility-pole` | Storm-broken concrete/wood electric pole with hanging cables (decimate 106k → <= 9k) |
| `sf_transformers` | Transformers *(rhcreations)* | [Sketchfab](https://sketchfab.com/models/dc8b41f6657b42209b63d88d293b26dc) | CC-BY-4.0 / AI OK | `broken-utility-pole` | Cylindrical pole-mounted high-voltage transformer drum (decimate 40.4k → <= 4.5k) |
| `sf_rusty_storage_shed` | Rusty Storage Shed *(Sam Constance)* | [Sketchfab](https://sketchfab.com/models/4dd95416d9e84bcd98ad4ea4bca4c9ca) | CC-BY-4.0 / AI OK | `collapsed-restroom-wreckage` | Collapse corrugated roof panels & framing in Blender into SW shattered restroom pile |
| `sf_surveillance_cam` | Surveillance Cam *(Marcel Schanz)* | [Sketchfab](https://sketchfab.com/models/3d7f98993ee340179af212e465dd8b4e) | CC-BY-4.0 / AI OK | `paddock-cctv-pole` | Lightweight perimeter security camera (1.37k faces) |

**EN-поисковые термины для расширения каталога:** `1993 boxy 4x4 tour SUV wrecked`, `wet asphalt road rain puddles PBR`, `snapped electrified security fence dangling cables`, `demolished wooden shack plank rubble`, `broken storm utility pole transformer`, `emergency crimson road flare`, `tropical rainforest storm palms monstera wet PBR`.

---

## §8. Черновик `S08ArtBoardProfiles.json` и чек-лист QA

### 8.1. Черновик профиля `t-rex-paddock-storm`
```json
"t-rex-paddock-storm": {
  "source": "T. Rex Paddock (Isla Nublar torrential storm night, 1337x742 compact 2p, Large Fighter): cold storm moon key (-55,30,0) vs warm SUV headlights, crimson south verge flare, failing east breach beacon & SW wreckage lamp (1+5=6 points max)",
  "units": { "point": "candelas", "directional": "lux" },
  "directional": {
    "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
    "intensity": 3.2, "colorLinear": [0.50, 0.66, 1.0], "castShadows": true,
    "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.1 }
  },
  "sky": {
    "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
    "lowerHemisphereIsBlack": false, "intensity": 2.45, "colorLinear": [0.46, 0.62, 0.96]
  },
  "fog": {
    "colorLinear": [0.12, 0.18, 0.34], "density": 0.30, "heightFalloff": 0.22,
    "heightZ": -320, "startDistanceUU": 2790, "endDistanceUU": 6000, "maxOpacity": 0.85
  },
  "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
  "heroLight": {
    "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
    "key": { "lux": 6.5, "colorSrgb": "#FFF2E4", "innerConeDeg": 24, "outerConeDeg": 36, "heightMul": 2.6, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.5, "specularScale": 0.34, "contactShadowLength": 0.1 },
    "rim": { "lux": 3.4, "colorSrgb": "#98BEFF", "innerConeDeg": 18, "outerConeDeg": 32, "heightMul": 1.1, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.4, "specularScale": 0.85 },
    "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
  },
  "points": [
    { "name": "storm-moon-pool", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 235, "radiusUU": 1240, "colorLinear": [0.76, 0.86, 1.0] }
  ],
  "mapGrade": {
    "nightEV": -0.24, "nightSaturation": 0.82, "lift": 1.72, "nightTintLinear": [0.96, 1.0, 1.06],
    "maskSaturation": 1.44, "liftSaturation": 1.28, "maskInverseTintLinear": [1.05, 1.01, 0.90]
  }
}
```
*(Компактный блок доски: `srcSize: [1337, 742]`, `uuPerPx: 0.666667`, `k1DistanceMul: 1.25`, `expect: { "spaces": 26, "zones": 6, "largeFighter": true }`.)*

### 8.2. Обязательный чек-лист QA (K1 / K2×1.6 / K2×2.5)
- [ ] **`T1 / G5` (КРИТИЧНО)**: смежный `ΔE76 ≥ 23.2` — обязательный замер **`gray ↔ blue-green`** (`raw 21.52 → целевой ≥ 26.0`) и **`blue ↔ purple`** (`raw 22.14 → целевой ≥ 25.8`) на всех K1/K2-кадрах!
- [ ] **`T2 / G5`**: контраст кольца досягаемости `#FFC857` + `#14110C` `ΔL* ≥ 30` на светло-жёлтой грязи `yellow` и тёмно-синих клетках `blue`/`purple`.
- [ ] **`T3 / D1–D6 / H2` (Large Fighter)**: проверка овальной 2-клеточной миниатюры T. Rex (`D4edge ≥ 1.15`, `litPedestal: false`, равномерный свет по всей длине корпуса, `D3` highlight clipping `≤ 0.5%` на мокром асфальте и фарах).
- [ ] **`T4 / T5`**: плотность `paste` `≥ 0.8 texels/screen px`, параллакс `≤ 6 px`.
- [ ] **`layout_check.py`**: 0 перекрытий 26 кругов (`≥ 4 px` на `300..2763.42 UU`), южная полоса `Y > 271.333` строго `≤ 25 UU`, 0 дождевых частиц/файера внутри `|X| ≤ 471.67, |Y| ≤ 273.33`, `6/6` источников, 0 NoAI-паков.
- [ ] **`EN-15 / G8`**: K1 GPU `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарные инстансы `≤ 450 000 tris`, `60 FPS`.
