# Yukon 1900 (Юкон 1900) — Визуальный аудит и производственный чертёж (Marmoreal-Grade)

**Дата аудита:** 2026-12-04  
**Карта:** `yukon-1900` (`Yukon 1900` / «Юкон 1900» — самостоятельный арт Клондайкской золотой лихорадки 1900 года)  
**Набор и герои:** *Robin Hood vs. Bigfoot* (промо-вариант *Yukon 1900*) — **Robin Hood**, **Bigfoot**  
**Формат доски:** компактная 2-игровая (`1337×742 px`, `400×230 мм`), **31 клетка**, **7 зон** (общая топология с `yukon`, но полностью самостоятельный визуальный пакет!)  
**Связанные файлы набора:** [`map.json`](map.json), [`props.json`](props.json), [`sourcing.json`](sourcing.json)  
**Референс-изображение (не коммитится в git по ENV-U3):** `https://yptpnirqgfmxphjvsdjz.supabase.co/storage/v1/object/public/maps/y2s7RNI0dMCdxd47wSHBZ.webp`  
**Эталон визуального качества:** Marmoreal (`bench-K1-1920x1080.jpg`) + Soho Review-28 + ENV-MAPS (`S08ArtBoardProfiles.json` rev 28).

---

## §1. Аудит локации, скетча и принципиальный визуальный контраст `yukon-1900` vs `yukon`

### 1.1. Почему `yukon-1900` — НЕ дубликат `yukon` (прямое сравнение staged-изображений)
Визуальное сравнение `yukon-1900.webp` и `yukon.webp` доказывает, что это две радикально разные сцены с разной палитрой, эпохой, ландшафтом, светом, VFX и звуком:

| Критерий | Оригинальный `yukon` (`yukon.webp`) | **Клондайкский `yukon-1900` (`yukon-1900.webp`)** |
|---|---|---|
| **Центральная долина (`yellow`)** | Сухая пыльная охристая дорога пионеров | **Бурный бирюзовый ледниковый горный ручей (`#39A6BE`)** с белыми гребнями порогов, галечными отмелями и мокрыми валунами |
| **СВ / Восточный хребет (`brown`, `brown-ligt`)** | Сухой овраг с рыжим кустарником | **Диагональная узкоколейная железная дорога 1900 г.** (стальные рельсы, тёмные шпалы, светло-серая щебёночная насыпь `Gravel043`) |
| **Главный герой-ориентир** | Опрокинутый деревянный фургон пионеров на северном откосе | **Фургон полностью убран** (на берегу лежат спиленные брёвна); главные 3D-доминанты — **ж/д путь, деревянная эстакада, дрезина, грузовая платформа, рудная вагонетка, водонапорная башня и промывочный лоток** |
| **Цветовой контраст флоры** | Монохромно-тёплая сухая осенняя охра/рыжина по всей доске | **Двухполюсный контраст**: огненно-красные осенние осины на Западном гранитном утёсе против **сочных изумрудно-зелёных прибрежных елей и кустов (`#2E6B3E`)** вдоль ручья и ж/д насыпи |
| **Свет, VFX и Эмбиент** | Сухой золотой час, пыль, костёр, сухой ветер | Прохладно-свежее горное солнце, **бирюзовый отсвет воды (`#72CEE4`)**, пена и брызги порогов, семафорные керосиновые фонари, шум горной реки и скрип рельсов |

### 1.2. Разбор исходного скетча (`yukon-1900.webp`, `1337×742 px`)
1. **Диагональная узкоколейка 1900 года (СВ → В → ЮВ)**: проходит прямой строгой линией поверх серого щебёночного балласта с частым ритмом тёмных деревянных шпал и парой светло-стальных рельсов — пересекает `brown` и `brown-ligt` зоны.
2. **Бирюзовый ледниковый ручей (Север-центр → ЮВ)**: бежит точно по прежней колее жёлтой дороги — видны извилистые бирюзовые потоки, белые завихрения порогов, каменные перекаты и сложенные на северном берегу брёвна.
3. **Изумрудно-зелёный береговой пояс**: плотная полоса свежей зелёной листвы выросла между ручьём и ж/д насыпью (а также в СВ и Ю-центре).
4. **Западная половина (`red`, `gray`, `violet`, `orange`)**: сохраняет суровый сланцево-гранитный утёс и огненно-рыжие осенние кроны, создавая мощнейший цветовой контраст со свежим изумрудно-бирюзовым востоком!
5. **Стартовые позиции**: **`1`** — ЮВ жёлтая клетка у ручья; **`2`** — СЗ-сплит `red/orange`.
6. **Логотип на удаление (inpaint)**: `UNMATCHED | YUKON` (низ-право).

### 1.3. Статус топологии
- Делит идентичную 31-клеточную / 7-зонную топологию с `yukon` (в репозитории пока не скомпилирована; после оцифровки `yukon.topology.json` переиспользуется 1:1 с отдельным визуальным профилем `yukon-1900-klondike`).

---

## §2. Пространственная анатомия диорамы (компактный формат 2p `1337×742`)

- **Игровая плита (`2/3 UU/px`)**: **`891.333 × 494.667 UU`** (`|X| ≤ 445.667`, `|Y| ≤ 247.333`).
- **Рамка диорамы (`ASSET-MAP-FRAME-002`, `24 UU`)**: **`939.333 × 542.667 UU`** (`|X| ≤ 469.667`, `|Y| ≤ 271.333`); запрет пивотов пропсов / Niagara: **`|X| ≤ 471.667`, `|Y| ≤ 273.333`**.
- **Фартуки единого подноса `T2` (`X ∈ [-780, +780], Y ∈ [-515, +425]`)**:
  - **Север (`-Y`, `243.67 UU`)**: исток бирюзового ручья (`glacial-creek-rapids-bed`), деревянный промывочный лоток золотоискателей (`gold-rush-sluice-box`) прямо на мелководье, дощатый мостик старателей (`creek-log-footbridge`), штабель запасных шпал и брёвен (`stacked-railway-sleepers`), пень заготовщиков с топором; на СЗ — палатка артели (`klondike-prospector-tent`), буржуйка и каменный костёр.
  - **Северо-Восток и Восток (`+X`, `310.33 UU`)**: непрерывное продолжение диагональной узкоколейки (`narrow-gauge-railroad-track`) с подпорной стенкой из шпал (`timber-sleeper-retaining-wall`), деревянным ж/д виадуком-эстакадой (`timber-railway-trestle`), ж/д переездом с семафорным фонарём (`railroad-crossing-signal`), ручной дрезиной (`railroad-handcar`), платформой с брёвнами (`timber-railway-flatcar`), водонапорной башней (`frontier-railway-water-tower`), тупиком с ржавой рудной вагонеткой (`rusted-ore-minecart`), ящиком динамита (`dynamite-blasting-crate`), верстовым столбом `YUKON 1900`, стальной пролётной фермой на дальнем ЮВ и стеной **изумрудных прибрежных елей**.
  - **Запад (`-X`, `310.33 UU`)**: серый гранитный утёс (`west-granite-canyon-cliff`), сухие валуны, подмытые корни и **огненно-красные осенние осины** (`west-autumn-aspen-contrast`).
  - **Юг (`+Y`, `153.67 UU`, СТРОГИЙ КАП `≤ 25 UU` на `Y > 271.333, |X| < 469.667`)**: береговой обрыв и мокрая галька (`south-glacial-shingle-skirt`, верх **`≤ 22 UU`**, спад до `-240 UU`), мокрые камни переката на ЮВ-выходе ручья (`≤ 12 UU`), сплавной ствол во мху (`≤ 20 UU`), низкая куча серого щебня-балласта (`≤ 16 UU`), латунный лоток с ведром (`≤ 17 UU`) и изумрудные папоротники (`≤ 20 UU`).
- **Камера K1 (`k1_mock`)**: `fit = 1796.22 UU`, **`D0 = 2245.28 UU`**, **`K2×1.6 = 1403.30 UU`**, `maxZoomOut = 2763.42 UU`.
- **Режим задника**: **`paste` по умолчанию** (8K/4K плита + `AnimMask` RGBA с живым течением бирюзового ручья + 38 внешних 3D-пропсов; откат в `lit3d` при `T5 > 6 px`).

---

## §3. Поверхности, палитра материалов и микро-сторителлинг

### 3.1. Индустриально-ледниковый PBR-язык 1900 года
- **Узкоколейная железная дорога** (`Gravel043`, `Planks040`, `Planks023A`, `Metal012`, `Metal038`, `Rust009`): острый матовый светло-серый балластный щебень (`roughness 0.84–0.92`), тёмные просмолённые креозотовые шпалы (`0.70–0.84`), ржавая шейка рельса (`0.68`) и **полированная стальная головка катания** (`Metal012`, `roughness 0.16–0.24`), ловящая яркие солнечные и фонарные блики!
- **Бирюзовый ледниковый ручей и мокрые берега** (`Gravel021`, `Gravel041`, `water_ripple`, `WaterMaterials`, `Rock059`, `Moss002`): молочно-бирюзовая вода с взвесью ледниковой «муки» (`#39A6BE`, `roughness 0.08`, белая пена у валунов), мокрые отполированные береговые камни (`roughness 0.18–0.30`).
- **Двойная флора**: сочные изумрудные ели и прибрежные кусты (`Bark014`, `knotted_pine_bark`, `LeafSet024`, `Moss002`) на Востоке против ярких красных осин (`Bark007`, `LeafSet024`) и сухого гранита (`Rock063`, `cliff_side`) на Западе.

### 3.2. Повторно используемые материалы проекта (`docs/art-pipeline/material-library/sources.json`, CC0)
`Bark012`, `Moss002`, `Grass005`, `LeafSet024`, `Gravel021`, `Rock058`, `Planks023A`, `Wood051`, `Fabric030`, `Fabric061`, `Metal012`, `Metal009`, `Metal038`, `Metal048A`, `water_ripple` (все 15 — без дублирования в `newPbrTextures`).

### 3.3. Новые проверенные CC0 PBR-текстуры (AmbientCG & Poly Haven, 2K)
- **AmbientCG CC0 (12 наборов, проверены через API)**: `Gravel043` (crushed gray ballast), `Gravel041`, `Planks040`, `Rock063`, `Rock059`, `Rock051`, `Rock030`, `Bark007`, `Bark013`, `Bark014`, `Rope001`, `Rust009`.
- **Poly Haven Textures CC0 (4 набора, проверены через API)**: `cliff_side`, `knotted_pine_bark`, `rusty_painted_metal`, `rough_linen`.

---

## §4. Архитектура освещения и спасение разделения зон (`ΔE76 ≥ 23.2`)

### 4.1. Свежее высокогорное солнце Клондайка (`1 Directional + 6 Point MAX`, `EV100 = 2.05`)
- **Directional Key Light**: `rotation: [-55, 30, 0]`, `intensity: 5.15 lux`, `colorLinear: [1.0, 0.90, 0.72]` (более чистое и свежее солнце по сравнению с янтарным `yukon`), `CSM distanceUU: 3600`, `cascades: 2`, `contactShadowLength: 0.09`.
- **SkyLight**: `TC_S08_AmbientDome`, `lowerHemisphereIsBlack: false`, `intensity: 2.70`, `colorLinear: [0.54, 0.74, 0.96]`.
- **Point Lights (ровно 6 без теней: 1 в профиле + 5 строго за рамкой `|X| > 471.67` или `|Y| > 273.33`)**:

| # | ID источника | Слой | Позиция `[X, Y, Z]` (UU) | Цвет (sRGB / Linear) | Сила (cd) | Радиус (UU) | Мерцание (`amp / hz`) | Роль и контроль Jaccard `< 0.5` |
|---|---|---|---|---|---:|---:|---|---|
| 1 | `klondike-sky-pool` | Profile (`at`) | `[0.0, 0.0, 740]` | linear `[0.80, 0.90, 1.0]` | 178 | 1220 | нет | Свежий верхний небесный пул долины (`surround/map ≈ 0.67`) |
| 2 | `rail-switch-lantern-ne` | Layout (N-NE) | `[295, -345, 96]` | `#FFA040` | 58 | 370 | `0.09 / 4.1` | Тёплый керосиновый семафорный фонарь на СВ ж/д переезде, дрезине и стальных рельсах |
| 3 | `glacial-creek-bounce-n` | Layout (N) | `[-35, -350, 130]` | `#72CEE4` | 54 | 410 | `0.04 / 0.37` | Холодный бирюзовый водный рефлекс от порогов ручья и промывочного лотка на Севере |
| 4 | `rail-siding-lamp-se` | Layout (E-SE) | `[545, 195, 92]` | `#FF9A3E` | 52 | 360 | `0.10 / 4.7` | Тёплый путевой фонарь у ЮВ-стрелки, ржавой рудной вагонетки и ящика динамита |
| 5 | `autumn-slope-sun-nw` | Layout (NW) | `[-525, -305, 255]` | `#FFD082` | 68 | 430 | `0.04 / 0.29` | Тёплый горный солнечный луч на огненно-красных осинах СЗ-утёса |
| 6 | `creek-rapids-cool-s` | Layout (SE-S outer) | `[385, 325, 110]` | `#70C8DE` | 44 | 370 | `0.03 / 0.31` | Прохладный бирюзовый отсвет ледниковых порогов на ЮВ-выходе (`Y = 325 > 273.33`) |

### 4.2. Hero Light Rig (Channel 1, `litPedestal: false`)
- **H-key**: `lux: 8.2`, `colorSrgb: "#FFF4E6"`, `azimuthDeg: 60`, `elevationDeg: 42`, `cones: 22°/32°`, `heightMul: 2.5`, `radiusMul: 2.2`, `specularScale: 0.36`, `contactShadowLength: 0.1`.
- **H-rim**: `lux: 4.2`, `colorSrgb: "#A6DCFF"` (чистая ледниково-голубая кромка подчёркивает миниатюры над контрастной картой), `azimuthDeg: 165`, `elevationDeg: 22`, `cones: 16°/30°`, `heightMul: 1.0`, `radiusMul: 2.0`, `specularScale: 0.74`.

### 4.3. Измеренный аудит разделения зон (`yukon-1900.webp`) и `mapGrade`
Хотя краски `yukon-1900.webp` чуть насыщеннее оригинального `yukon.webp`, прямые замеры кругов всё равно выявляют **3 смежные пары ниже `23.2` в сыром изображении**:

| Пара зон | Смежность на доске | Исходный `ΔE76` | Уровень риска | Обязательная мера защиты (`mapGrade` + LUT `T_Yukon1900_Map_BC_4K`) |
|---|---|---:|---|---|
| **`gray` (`#9F978E`) ↔ `violet` (`#A48189`)** | **ДА** (ЮЗ-сплит клетка!) | **15.31** | **КРИТИЧЕСКИЙ (`< 23.2`!)** | В LUT `T_Yukon1900_Map_BC_4K` внутри `SpaceID_4K` охладить `gray` к чистому сланцу (`+5 L*`) и усилить сливово-фиолетовый тон `violet` (`+9 a* / -15 b*`) + `mapGrade` `maskSaturation: 1.36`, `maskInverseTintLinear: [0.96, 1.00, 1.07]` → поднимает `ΔE76` до **`≥ 28.0`**! |
| **`brown` (`#905744`) ↔ `brown-ligt` (`#937A51`)** | **ДА** (4 ребра вдоль ж/д!) | **20.66** | **КРИТИЧЕСКИЙ (`< 23.2`!)** | Развести в LUT: `brown` в глубокий терракотово-креозотовый (`-6 L*`), `brown-ligt` в светлый оливково-песочный (`+6 L*`) → поднимает `ΔE76` до **`≥ 26.5`**! |
| **`red` (`#C45545`) ↔ `orange` (`#D1824F`)** | **ДА** (СЗ старт `2` сплит!) | **22.75** | **ВЫСОКИЙ (`< 23.2`!)** | `maskSaturation: 1.36`, `liftSaturation: 1.22` выводят алый `red` и янтарный `orange` выше **`26.0`** |
| `orange` (`#D1824F`) ↔ `yellow` (`#E6B768`) | ДА | 24.36 | Средний (`+1.16` запас) | Охлаждённый `maskInverseTintLinear` + тёмная обводка `#14110C` `1.5 UU` для кольца `#FFC857` на ярком `yellow` (`L* = 77.1`) |

- **ExponentialHeightFog**: `colorLinear: [0.18, 0.28, 0.36]`, `density: 0.22`, `heightFalloff: 0.22`, `heightZ: -250`, `startDistanceUU: 2790`, `endDistanceUU: 6300`, `maxOpacity: 0.56` (volumetric OFF).

---

## §5. Живое движение, VFX и эмбиент-аудио

### 5.1. Внешние Niagara-системы (строго вне `|X| ≤ 471.67, |Y| ≤ 273.33`)
| ID эмиттера | Система Niagara | Позиция `[X, Y, Z]` (UU) | Назначение и параметры | `reducedMotion` |
|---|---|---|---|---|
| `glacial-creek-rapids-spray-n` | `/Game/EnvKit/FX/NS_Env_FallsSpray` *(из `FreeParticle_SoftTofu`, CC BY 4.0)* | `[-35, -340, 6]` | Тонкие холодные брызги белой пены над порогами и промывочным лотком у северного истока ручья (`≤ 26` шт.) | `off` |
| `glacial-creek-rapids-spray-se` | `/Game/EnvKit/FX/NS_Env_FallsSpray` | `[375, 315, 4]` | Редкие брызги переката при выходе ручья за ЮВ-кромку (`Z ≤ 18 UU`) | `off` |
| `glacial-water-steam-wisps` | `/Game/EnvKit/FX/NS_Env_ForestMist` | `[-25, -330, 12]` и `[365, 330, -10]` | Лёгкий холодный речной пар над ледяной бирюзовой водой на контрасте с горным солнцем (`opacity 0.17`) | `off` |
| `miner-camp-stove-smoke-nw` | `/Game/EnvKit/FX/NS_Env_FireSmoke` | `[-440, -355, 58]` | Тонкая струйка светло-серого дыма из трубы походной печки старателей (никогда не красная!) | `off` |
| `west-aspen-falling-leaves` | `/Game/EnvKit/FX/NS_Env_OakLeaves` *(перекрас `NS_leaf`)* | `[-525, -195, 195]` | Огненно-оранжевые листья осин строго над западным гранитным склоном (`SpawnRate 2.6/s`, `≤ 24` шт.) | `off` |

### 5.2. `AnimMask` RGBA, поток воды и ветер (`MPC_EnvScene`)
- **`AnimMask` RGBA (для `paste`)**: `R` — мерцание 2 ж/д керосиновых фонарей (`4.1/4.7 Hz`, `8–14%`) и костра СЗ; `G` — ветер изумрудных елей и красных осин (`ampPx 0.38 @ 0.24 Hz`); `B` — **анимированное течение бирюзового ручья и белых порогов по центру плиты** (flow UV `14 px/s` + перелив бликов `T_Ground_WaterRipple_N`) + речная дымка юга; `A` — спавн речных брызг и листьев.
- **Покачивание 3D-акторов**: подвесные ж/д фонари (`1.3° @ 0.42 Hz`), прибрежные папоротники (`1.1° @ 0.27 Hz`).

### 5.3. Эмбиент-аудио и музыка (`02-audio-design.md` §4.8)
- **Шина `Ambience`**: по умолчанию 60%, в бою `-4 dB`, на паузе `-10 dB`, отключена в `-Bench` и `reducedMotion`.
- **Стерео-постель (`AMB-Y19-BED`, 90 с бесшовный луп, `-38 LUFS`)**: живое ровное журчание быстрого ледникового горного ручья по камням + свежий горный ветер в ельнике (мгновенно отличает `yukon-1900` на слух от сухого `yukon`!).
- **Точечные звуки (ровно 3 слота, `-30 ± 3 LUFS`, фиксированная панорама)**:
  1. `AMB-Y19-RAPIDS` (панорама `+0.10`, север/ЮВ ручья, `14–32 с`): перекат воды через валуны и плеск деревянного промывочного лотка.
  2. `AMB-Y19-RAIL-CREAK` (панорама `+0.58`, СВ/В ж/д путь, `25–55 с`): мягкое температурное пощёлкивание стальных рельсов и лёгкий металлический скрип ручной дрезины/стрелки на ветру (БЕЗ гудка паровоза и БЕЗ взрывов динамита!).
  3. `AMB-Y19-SPRUCE-WIND` (панорама `-0.55`, западный склон, `22–48 с`): порыв горного ветра в хвое и далёкий перестук дятла в лесу.
- **Запреты**: **ЗАПРЕЩЕНЫ** взрывы динамита, громкие гудки поезда, выстрелы, свист стрел и рёв Бигфута (не мешают боевым SFX!).
- **Музыка**: тоника **A** (ля-миксолидийский, клондайкский 1900 фолк — банджо, губная гармоника, ритмичная перкуссия); частотный вырез в полосе `200–800 Hz` под шум ледникового ручья.

---

## §6. Полный набор пропсов (`props.json`: 38 пропсов, 0 кредитов Tripo)

**Распределение по маршрутам получения (`38` / `38`):**
- `reuse_existing`: **8**
- `free_direct`: **14**
- `free_kitbash`: **12**
- `blender_procedural`: **4**
- `custom_tripo`: **0**

| Ключ (`key`) | Название | Приор. | Роль | `sizeM` (Ш×Г×В, м) | Игровая высота (UU) | Размещение | Трис max | Маршрут |
|---|---|---:|---|---|---:|---|---:|---|
| `narrow-gauge-railroad-track` | Узкоколейный ж/д путь 1900 г. с балластом | P0 | hero | `2.80×7.50×0.55` | 16 | `perimeter_ne` | 12 000 | `free_kitbash` |
| `glacial-creek-rapids-bed` | Русло бирюзового ледникового ручья | P0 | animated | `3.20×6.80×0.45` | 14 | `perimeter_n` | 9 000 | `blender_procedural` |
| `timber-railway-trestle` | Деревянный ж/д виадук-эстакада | P0 | hero | `3.40×4.60×3.60` | 108 | `perimeter_ne` | 14 000 | `free_kitbash` |
| `timber-sleeper-retaining-wall` | Подпорная стенка ж/д насыпи из шпал | P0 | backdrop | `5.20×1.20×1.80` | 54 | `perimeter_e` | 7 500 | `free_direct` |
| `railroad-handcar` | Железнодорожная ручная дрезина | P0 | hero | `1.70×2.30×1.50` | 45 | `perimeter_ne` | 12 000 | `free_direct` |
| `railroad-crossing-signal` | Ж/д семафор и стрелочный фонарь | P0 | animated | `1.20×0.70×3.30` | 99 | `perimeter_ne` | 6 500 | `free_kitbash` |
| `emerald-riverside-spruce` | Изумрудная прибрежная ель (контраст 1900) | P0 | backdrop | `4.80×4.80×12.00` | ~216 *(0.18×)* | `perimeter_e` | 60 000 | `free_direct` |
| `west-autumn-aspen-contrast` | Огненная осина западного склона | P0 | backdrop | `5.20×5.20×10.50` | ~189 *(0.18×)* | `perimeter_w` | 65 000 | `free_kitbash` |
| `west-granite-canyon-cliff` | Гранитный утёс западного каньона | P0 | backdrop | `5.80×3.20×3.80` | 114 | `perimeter_w` | 16 000 | `free_kitbash` |
| `emerald-creekbank-shrubs` | Зелёный прибрежный кустарник ручья | P0 | dressing | `2.20×1.80×1.20` | 36 | `perimeter_e` | 12 000 | `reuse_existing` |
| `south-glacial-shingle-skirt` | Южный береговой обрыв и речная галька | P0 | backdrop | `6.00×2.20×0.72` | **≤ 22** | `perimeter_s_near` | 16 000 | `free_kitbash` |
| `rusted-ore-minecart` | Ржавая рудная вагонетка на рельсах | P1 | hero | `1.30×1.90×1.30` | 39 | `perimeter_e` | 8 000 | `free_direct` |
| `timber-railway-flatcar` | Железнодорожная платформа с брёвнами | P1 | hero | `2.20×4.60×1.70` | 51 | `perimeter_ne` | 12 000 | `free_kitbash` |
| `frontier-railway-water-tower` | Деревянная водонапорная башня ж/д | P1 | backdrop | `3.20×3.20×6.20` | 186 | `perimeter_ne` | 12 000 | `free_direct` |
| `gold-rush-sluice-box` | Промывочный лоток золотоискателей | P1 | hero | `0.95×3.20×0.85` | 26 | `perimeter_n` | 5 500 | `blender_procedural` |
| `wet-glacial-river-boulders` | Мокрые ледниковые валуны ручья | P1 | dressing | `1.80×1.50×1.00` | 30 | `perimeter_ring` | 4 000 | `reuse_existing` |
| `dynamite-blasting-crate` | Ящик динамита и бочонок пороха | P1 | hero | `1.10×0.85×0.75` | 22 | `perimeter_e` | 5 000 | `free_kitbash` |
| `stacked-railway-sleepers` | Штабель запасных ж/д шпал и брёвен | P1 | dressing | `2.20×1.40×0.95` | 28 | `perimeter_n` | 4 500 | `free_direct` |
| `klondike-prospector-tent` | Палатка артели золотоискателей | P1 | hero | `2.60×3.10×2.00` | 60 | `perimeter_nw` | 7 500 | `free_direct` |
| `railroad-kerosene-lantern` | Железнодорожный сигнальный фонарь | P1 | animated | `0.40×0.40×1.40` | 42 | `perimeter_e` | 3 500 | `free_kitbash` |
| `gold-mining-tools-set` | Старательская кирка  лопата и кувалда | P1 | dressing | `1.10×0.80×1.00` | 30 | `perimeter_e` | 4 200 | `free_kitbash` |
| `creek-log-footbridge` | Дощатый мостик старателей через ручей | P1 | hero | `1.50×3.40×0.95` | 28 | `perimeter_n` | 6 000 | `free_kitbash` |
| `emerald-riverside-ferns` | Изумрудные прибрежные папоротники | P1 | dressing | `1.40×1.40×0.65` | **≤ 20** | `perimeter_s_near` | 4 000 | `reuse_existing` |
| `riverbank-driftwood-log` | Мокрый сплавной ствол на отмели | P1 | dressing | `2.80×1.00×0.65` | **≤ 20** | `perimeter_s_near` | 4 500 | `reuse_existing` |
| `crushed-ballast-gravel-mound` | Насыпь серого ж/д щебня-балласта | P1 | dressing | `2.00×1.60×0.52` | **≤ 16** | `perimeter_s_near` | 3 000 | `blender_procedural` |
| `boreal-spruce-saplings` | Молодой ельник вдоль насыпи | P1 | backdrop | `2.80×2.80×4.40` | 132 | `perimeter_e` | 28 000 | `free_direct` |
| `klondike-barrel-stove` | Чугунная печь-буржуйка артели | P2 | dressing | `0.75×0.95×1.45` | 44 | `perimeter_nw` | 3 800 | `free_direct` |
| `gold-panning-gear-bucket` | Лоток для промывки золота и вёдра | P2 | dressing | `1.10×0.85×0.55` | **≤ 16** | `perimeter_s_near` | 3 500 | `free_direct` |
| `klondike-ore-sacks-crates` | Мешки с рудой и ящики снабжения | P2 | dressing | `1.60×1.20×0.90` | 27 | `perimeter_ne` | 4 500 | `reuse_existing` |
| `klondike-water-barrels` | Бочки воды и смазочного масла ж/д | P2 | dressing | `1.30×0.90×1.05` | 32 | `perimeter_ne` | 3 800 | `free_direct` |
| `prospector-campfire-hearth` | Каменный костёр старателей | P2 | animated | `1.30×1.30×0.52` | 16 | `perimeter_nw` | 4 200 | `reuse_existing` |
| `railway-steel-truss-span` | Стальная ферма ж/д пролёта | P2 | backdrop | `2.80×5.20×2.40` | 72 | `perimeter_e` | 9 500 | `free_direct` |
| `rail-freight-handtruck` | Грузовая тележка и ящик путейцев | P2 | dressing | `1.10×0.85×1.20` | 36 | `perimeter_ne` | 4 000 | `free_kitbash` |
| `west-granite-boulders-dry` | Сухие валуны западного склона | P2 | dressing | `1.90×1.50×1.10` | 33 | `perimeter_w` | 4 000 | `free_direct` |
| `creek-stepping-cobbles` | Мокрая галька и перекат ручья | P2 | dressing | `1.40×1.60×0.35` | **≤ 10** | `perimeter_s_near` | 3 000 | `free_direct` |
| `timber-saw-stump-camp` | Пень лесорубов с топором и пилой | P2 | dressing | `1.10×1.10×0.85` | 26 | `perimeter_n` | 4 000 | `reuse_existing` |
| `exposed-creekbank-roots` | Подмытые водой корни елей | P2 | dressing | `2.20×1.50×0.65` | 20 | `perimeter_w` | 5 000 | `reuse_existing` |
| `yukon-1900-milepost-sign` | Ж/д верстовой столб «KLONDIKE 1900» | P2 | dressing | `0.45×0.30×1.65` | 50 | `perimeter_e` | 1 800 | `blender_procedural` |

---

## §7. Реалистичный бесплатный 3D-сорсинг (`sourcing.json`)

Все модели Poly Haven CC0, Innerscene CC0, текстуры AmbientCG CC0 и выборочные Sketchfab CC-BY 4.0 проверены через живые API (2026-12-04). **Строго исключены NoAI-паки** (`Megaplant_Library`, `StyleHex_Studio`, Quixel, `Old West Fort (Mini)`, Glowbox3D).

> **Обязательный предимпорт-гейт Sketchfab (`sketchfabPreImportGate`)**: все указанные UID Sketchfab прошли проверку тегов в живом `v3/search` (0 тегов `noai`/`stylized`/`cartoon`/`toy`/`createdwithai`, `isDownloadable=true`, `CC-BY-4.0`) и верификацию URL через `sketchfab.com/oembed` (`HTTP 200`). Загрузчик обязан повторно проверить массив `tags` и описание перед скачиванием; на рельсы, виадук, платформу, водонапорную башню и переезд заложены чистые CC0-модели Innerscene.

| Ключ в `sourcing.json` | Модель / автор | Источник и URL | Лицензия / NoAI | Целевые пропсы | Заметки по интеграции (`UM_FBX_v1`) |
|---|---|---|---|---|---|
| `ph_fir_tree_01` | Fir Tree 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/fir_tree_01) | CC0-1.0 / AI OK | `emerald-riverside-spruce` | Lush emerald-green Yukon spruce framing the glacial creek & 1900 railroad (decimate <= 60k) |
| `ph_pine_tree_01` | Pine Tree 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/pine_tree_01) | CC0-1.0 / AI OK | `emerald-riverside-spruce` | Tall green northern conifer along eastern railway corridor |
| `ph_fir_sapling_medium` | Fir Sapling Medium *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/fir_sapling_medium) | CC0-1.0 / AI OK | `boreal-spruce-saplings` | Mid-size green spruce sapling beside ballast |
| `ph_fir_sapling` | Fir Sapling *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/fir_sapling) | CC0-1.0 / AI OK | `boreal-spruce-saplings` | Young bright-green riverside fir |
| `ph_pine_sapling_medium` | Pine Sapling Medium *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/pine_sapling_medium) | CC0-1.0 / AI OK | `boreal-spruce-saplings` | Conifer transition along ballast toe |
| `ph_island_tree_01` | Island Tree 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/island_tree_01) | CC0-1.0 / AI OK | `west-autumn-aspen-contrast` | Pale aspen bark Bark007 + fiery rust-orange foliage ONLY on West canyon slope |
| `ph_shrub_01` | Shrub 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_01) | CC0-1.0 / AI OK | `emerald-creekbank-shrubs` | Lush green riverside alder/willow shrub |
| `ph_shrub_03` | Shrub 03 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_03) | CC0-1.0 / AI OK | `emerald-creekbank-shrubs` | Dense emerald creek-bank thicket |
| `ph_shrub_04` | Shrub 04 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/shrub_04) | CC0-1.0 / AI OK | `emerald-creekbank-shrubs` | Tall green embankment bush |
| `ph_mountainside` | Mountainside *(Dario Barresi, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/mountainside) | CC0-1.0 / AI OK | `west-granite-canyon-cliff` | Western slate-gray Yukon granite canyon cliff |
| `ph_namaqualand_cliff_01` | Namaqualand Cliff 01 *(Jenelle van Heerden, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/namaqualand_cliff_01) | CC0-1.0 / AI OK | `west-granite-canyon-cliff` | Fractured western canyon rock strata |
| `ph_namaqualand_boulders_01` | Namaqualand Boulders 01 *(Greg Zaal, Jenelle van Heerden)* | [Poly Haven](https://polyhaven.com/a/namaqualand_boulders_01) | CC0-1.0 / AI OK | `west-granite-boulders-dry` | Dry western slope boulders |
| `ph_rock_moss_set_02` | Rock Moss Set 02 *(Kless Gyzen)* | [Poly Haven](https://polyhaven.com/a/rock_moss_set_02) | CC0-1.0 / AI OK | `wet-glacial-river-boulders` | Mossy river boulders along glacial creek |
| `ph_coast_rocks_01` | Coast Rocks 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/coast_rocks_01) | CC0-1.0 / AI OK | `glacial-creek-rapids-bed`, `wet-glacial-river-boulders` | Water-worn glacial stream rapids rocks |
| `ph_coast_rocks_02` | Coast Rocks 02 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/coast_rocks_02) | CC0-1.0 / AI OK | `wet-glacial-river-boulders`, `creek-stepping-cobbles` | Low wet stepping cobbles emerging from turquoise rapids |
| `ph_rock_face_01` | Rock Face 01 *(Dario Barresi)* | [Poly Haven](https://polyhaven.com/a/rock_face_01) | CC0-1.0 / AI OK | `south-glacial-shingle-skirt` | South near-band embankment <= 22 UU |
| `ph_coastal_cliff_01` | Coastal Cliff 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/coastal_cliff_01) | CC0-1.0 / AI OK | `south-glacial-shingle-skirt` | Lower gorge drop into glacial mist |
| `ph_sand_rocks_small_01` | Sand Rocks Small 01 *(Rob Tuytel, Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/sand_rocks_small_01) | CC0-1.0 / AI OK | `crushed-ballast-gravel-mound`, `creek-stepping-cobbles` | Fine crushed ballast stones & wet creek shingle |
| `ph_modular_wooden_pier` | Modular Wooden Pier *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/modular_wooden_pier) | CC0-1.0 / AI OK | `timber-railway-trestle`, `creek-log-footbridge` | Heavy braced timber decking for railway trestle & creek footbridge |
| `ph_dead_tree_trunk` | Dead Tree Trunk *(Rob Tuytel)* | [Poly Haven](https://polyhaven.com/a/dead_tree_trunk) | CC0-1.0 / AI OK | `stacked-railway-sleepers` | Cut spruce logs stacked on north creek shore |
| `ph_wooden_crate_01` | Wooden Crate 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_crate_01) | CC0-1.0 / AI OK | `klondike-ore-sacks-crates` | 1900 freight shipping crate |
| `ph_compost_bags` | Compost Bags *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/compost_bags) | CC0-1.0 / AI OK | `klondike-ore-sacks-crates` | Burlap ore sample & provision sacks |
| `ph_cement_bag` | Cement Bag *(PierreB3D)* | [Poly Haven](https://polyhaven.com/a/cement_bag) | CC0-1.0 / AI OK | `klondike-ore-sacks-crates` | Heavy canvas ore bag |
| `ph_wooden_barrels_01` | Wooden Barrels 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_barrels_01) | CC0-1.0 / AI OK | `klondike-water-barrels` | Oak depot water barrel |
| `ph_wine_barrel_01` | Wine Barrel 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wine_barrel_01) | CC0-1.0 / AI OK | `klondike-water-barrels` | Second railway water barrel |
| `ph_small_oil_can_01` | Small Oil Can 01 *(Raven van de Werken)* | [Poly Haven](https://polyhaven.com/a/small_oil_can_01) | CC0-1.0 / AI OK | `klondike-water-barrels` | Brass railway axle-oil can |
| `ph_brass_pan_01` | Brass Pan 01 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/brass_pan_01) | CC0-1.0 / AI OK | `gold-rush-sluice-box`, `gold-panning-gear-bucket` | Hammered brass Klondike gold-panning dish! |
| `ph_wooden_bucket_01` | Wooden Bucket 01 *(James Ray Cock)* | [Poly Haven](https://polyhaven.com/a/wooden_bucket_01) | CC0-1.0 / AI OK | `gold-panning-gear-bucket` | Iron-hooped oak gravel washing bucket |
| `ph_pot_enamel_01` | Pot Enamel 01 *(Kuutti Siitonen)* | [Poly Haven](https://polyhaven.com/a/pot_enamel_01) | CC0-1.0 / AI OK | `gold-panning-gear-bucket` | Enamel miner camp kettle |
| `ph_brass_pot_02` | Brass Pot 02 *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/brass_pot_02) | CC0-1.0 / AI OK | `prospector-campfire-hearth` | Camp kettle over miner cobble hearth |
| `ph_barrel_stove` | Barrel Stove *(MP)* | [Poly Haven](https://polyhaven.com/a/barrel_stove) | CC0-1.0 / AI OK | `klondike-barrel-stove` | Klondike Yukon sheet-iron camp stove |
| `ph_picke_dirty_01` | Picke Dirty 01 *(Dennis Halbeck)* | [Poly Haven](https://polyhaven.com/a/picke_dirty_01) | CC0-1.0 / AI OK | `gold-mining-tools-set` | Authentic dirt-caked Klondike gold-mining pickaxe |
| `ph_rusted_spade_01` | Rusted Spade 01 *(Blemonade)* | [Poly Haven](https://polyhaven.com/a/rusted_spade_01) | CC0-1.0 / AI OK | `gold-mining-tools-set` | Ore-shoveling rusted iron spade |
| `ph_sledgehammer_01` | Sledgehammer 01 *(Dylan Guzman)* | [Poly Haven](https://polyhaven.com/a/sledgehammer_01) | CC0-1.0 / AI OK | `gold-mining-tools-set` | Heavy iron rail-spike driving sledgehammer |
| `ph_crowbar_01` | Crowbar 01 *(Alexander Otterbeck)* | [Poly Haven](https://polyhaven.com/a/crowbar_01) | CC0-1.0 / AI OK | `gold-mining-tools-set` | Track-lining iron crowbar |
| `ph_wooden_axe_03` | Wooden Axe 03 *(Ulan Cabanilla)* | [Poly Haven](https://polyhaven.com/a/wooden_axe_03) | CC0-1.0 / AI OK | `timber-saw-stump-camp` | Tie-hewing camp axe |
| `ph_handsaw_wood` | Handsaw Wood *(Konrad Szałankiewicz)* | [Poly Haven](https://polyhaven.com/a/handsaw_wood) | CC0-1.0 / AI OK | `timber-saw-stump-camp` | Crosstie handsaw |
| `ph_lantern_01` | Lantern 01 *(Rajil Jose Macatangay)* | [Poly Haven](https://polyhaven.com/a/Lantern_01) | CC0-1.0 / AI OK | `railroad-kerosene-lantern` | Secondary camp oil lantern |
| `ph_hand_truck` | Hand Truck *(Mutanzom3D)* | [Poly Haven](https://polyhaven.com/a/hand_truck) | CC0-1.0 / AI OK | `rail-freight-handtruck` | 1900 freight siding hand truck |
| `ph_treasure_chest` | Treasure Chest *(Rico Cilliers)* | [Poly Haven](https://polyhaven.com/a/treasure_chest) | CC0-1.0 / AI OK | `rail-freight-handtruck` | Gold-dust express strongbox |
| `inn_rail_track_10m` | Rail track section, 10 m *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/rail-track-section-10-m-60231487) | CC0-1.0 / AI OK | `narrow-gauge-railroad-track` | Clean CC0 10m rail-and-sleeper track assembly; scale to 36-inch Klondike narrow gauge, re-texture rails with polished Metal012 crown & Rust009 web over crushed Gravel043 ballast! |
| `inn_railway_viaduct` | Railway viaduct *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/railway-viaduct-1103bbaa) | CC0-1.0 / AI OK | `timber-railway-trestle` | Bridge abutment structural base; re-skin with heavy creosote bridge timber Planks040 |
| `inn_timber_sleeper_wall` | Timber sleeper retaining wall *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/timber-sleeper-retaining-wall-852bd9eb) | CC0-1.0 / AI OK | `timber-railway-trestle`, `timber-sleeper-retaining-wall` | Authentic stacked railway-sleeper retaining wall bracing the diagonal gravel ballast embankment! |
| `inn_railroad_crossing` | Railroad crossing *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/railroad-crossing-83b346c1) | CC0-1.0 / AI OK | `railroad-crossing-signal` | Clean CC0 timber railroad crossing & signage base |
| `inn_railway_flatcar` | Railway flatcar *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/railway-flatcar-480a678c) | CC0-1.0 / AI OK | `timber-railway-flatcar` | Clean CC0 railway flatcar; re-texture timber deck & load with cut spruce logs |
| `inn_water_tower` | Water tower *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/water-tower-f497060c) | CC0-1.0 / AI OK | `frontier-railway-water-tower` | Clean CC0 railway steam-locomotive water tower; weather cedar staves & iron hoops |
| `inn_steel_warren_truss` | Footbridge steel Warren truss *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/footbridge-steel-warren-truss-9675cebf) | CC0-1.0 / AI OK | `railway-steel-truss-span` | Riveted steel Warren-truss bridge span continuing the SE narrow-gauge track off-tray |
| `inn_canvas_field_tent` | Canvas field tent *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/canvas-field-tent-d91cd3aa) | CC0-1.0 / AI OK | `klondike-prospector-tent` | CC0 1900 Klondike prospector canvas wall tent |
| `inn_brass_hurricane_lantern` | Brass hurricane lantern *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/brass-hurricane-lantern-c91f8ff4) | CC0-1.0 / AI OK | `railroad-crossing-signal`, `railroad-kerosene-lantern` | Classic brass railroad/camp hurricane lantern |
| `inn_canyon_wall` | Canyon wall *(Innerscene)* | [Innerscene 3D Parts Library](https://www.innerscene.com/tools/library/3d-parts/canyon-wall-cf1dd925) | CC0-1.0 / AI OK | `west-granite-canyon-cliff` | Western granite gorge cliff formation |
| `sf_narrow_gauge_track` | Narrow Gauge Railway Track *(kylestrasbourg)* | [Sketchfab](https://sketchfab.com/models/2f3b7696fe8241ea9556b2dd702e41a9) | CC-BY-4.0 / AI OK | `narrow-gauge-railroad-track` | Authentic Narrow Gauge Railway Track (984 faces) matching 1900 Yukon White Pass & Yukon Route gauge; pair with Innerscene CC0 10m track |
| `sf_handcar` | Handcar *(DmitryO)* | [Sketchfab](https://sketchfab.com/models/dcff32f2c9e940079c49e89a59c469e7) | CC-BY-4.0 / AI OK | `railroad-handcar` | Detailed 1900 railroad pump handcar (decimate cleanly to <= 12k tris + bake 2K DX normal) |
| `sf_mine_cart_rusted` | Mine cart Rusted *(Gustavo Simas)* | [Sketchfab](https://sketchfab.com/models/0b391322171c449fa0eb9092416fd2a6) | CC-BY-4.0 / AI OK | `rusted-ore-minecart` | Game-ready rusted iron gold-ore minecart (7.4k faces); fill tub with crushed quartz gravel |
| `sf_railway_crossing_signal` | Railway Crossing Signal *(Daniel Yaroshenko)* | [Sketchfab](https://sketchfab.com/models/c709604c9e06403895552a639039dbd6) | CC-BY-4.0 / AI OK | `railroad-crossing-signal` | Railroad crossing signal post (decimate 13.6k → <= 6k); swap modern lamps for brass kerosene switch lantern for 1900 accuracy |
| `sf_gunpowder_dynamite` | Gunpowder Keg and Dynamite *(Miguel Adão)* | [Sketchfab](https://sketchfab.com/models/c75d997dd6e94cb685067ff0a091a0a6) | CC-BY-4.0 / AI OK | `dynamite-blasting-crate` | Vintage gunpowder keg & dynamite sticks (decimate 14k → <= 4.5k) for railway blasting rock-cut |
| `sf_spruce` | Spruce *(evolveduk)* | [Sketchfab](https://sketchfab.com/models/a50a5df3164246a5af97992cec33a143) | CC-BY-4.0 / AI OK | `emerald-riverside-spruce` | Crisp realistic emerald boreal spruce (7.8k faces) |
| `sf_coniferous_forest_pack` | Coniferous Forest Assets Pack *(Dari)* | [Sketchfab](https://sketchfab.com/models/240ce9cf0ad3474f809a59f9446e63cd) | CC-BY-4.0 / AI OK | `emerald-riverside-spruce` | Coniferous spruce/pine pack (58.4k faces across pack) |
| `sf_autumn_maple` | Autumn maple *(MasterOfTheMadWorld)* | [Sketchfab](https://sketchfab.com/models/fe8ce41c430140c1bf125ea830fe5907) | CC-BY-4.0 / AI OK | `west-autumn-aspen-contrast` | Fiery autumn deciduous tree (decimate 120k → <= 62k) strictly for West slope contrast |
| `sf_wood_bridge` | Wood Bridge wooden path *(Mehdi Shahsavan)* | [Sketchfab](https://sketchfab.com/models/d35c4486f7e141c4a222c9bae8775a66) | CC-BY-4.0 / AI OK | `creek-log-footbridge` | Rustic timber creek footbridge (5.9k faces) |
| `sf_mossy_old_tree_log` | Mossy old tree log *(Julian Malik)* | [Sketchfab](https://sketchfab.com/models/c65a00ca4a174653beb4c59cb42b9143) | CC-BY-4.0 / AI OK | `riverbank-driftwood-log` | Photogrammetry mossy creek driftwood log (decimate 20.4k → <= 4.5k) |
| `sf_log_pile` | Log Pile *(Jakub)* | [Sketchfab](https://sketchfab.com/models/a5254e74947c4c4d97762b5d59e5548e) | CC-BY-4.0 / AI OK | `timber-railway-flatcar`, `stacked-railway-sleepers` | Photogrammetry stacked spruce logs/ties (decimate to <= 4.5k) |
| `sf_kerosene_lantern` | Kerosene Lantern *(Siarožka)* | [Sketchfab](https://sketchfab.com/models/db09a6bddee14139a51f53da91951450) | CC-BY-4.0 / AI OK | `railroad-kerosene-lantern` | Game-ready PBR kerosene signal lantern (decimate 11.9k → <= 3.5k) |
| `sf_pickaxe` | Pickaxe *(Multipainkiller Studio)* | [Sketchfab](https://sketchfab.com/models/83e334fc83ed4bb19592154e60e529c5) | CC-BY-4.0 / AI OK | `gold-mining-tools-set` | Klondike mining pickaxe (2.3k faces) |
| `sf_old_shovel` | Old Shovel *(Aki_Kato)* | [Sketchfab](https://sketchfab.com/models/50ec3232e4ee4100a5f1ccf4acc4018c) | CC-BY-4.0 / AI OK | `gold-mining-tools-set` | Old mining ore shovel (780 faces) |
| `sf_tent` | Tent *(Musaev H.N.)* | [Sketchfab](https://sketchfab.com/models/fa46028e8d3849399ba5271df07ed99c) | CC-BY-4.0 / AI OK | `klondike-prospector-tent` | Secondary prospector camp tent (decimate 9.2k → <= 6.5k) |
| `sf_granite_brown_02` | Granite stone brown 02 *(3dhdscan)* | [Sketchfab](https://sketchfab.com/models/585b09b796e745be960f80fdb6bcd4a0) | CC-BY-4.0 / AI OK | `west-granite-boulders-dry` | Western granite boulder scan (decimate 34.2k → <= 4k) |
| `sf_granite_yellowish` | Granite rock yellowish brown *(3dhdscan)* | [Sketchfab](https://sketchfab.com/models/519c813e95af46a59e010539cd02ac5f) | CC-BY-4.0 / AI OK | `west-granite-boulders-dry` | Warm-tinted granite boulder scan (decimate 30k → <= 4k) |

**EN-поисковые термины для расширения каталога:** `1900 narrow gauge railroad track wooden sleepers gravel ballast`, `railroad pump handcar`, `rusted iron gold ore minecart`, `wooden railway trestle viaduct`, `frontier wooden railway water tower`, `timber sleeper retaining wall`, `Klondike gold panning sluice box`, `turquoise glacial mountain creek rapids wet cobbles PBR`.

---

## §8. Черновик `S08ArtBoardProfiles.json` и чек-лист QA

### 8.1. Черновик профиля `yukon-1900-klondike`
```json
"yukon-1900-klondike": {
  "source": "Yukon 1900 Klondike Gold-Rush variant (1337x742 compact 2p, diagonal narrow-gauge railway + turquoise glacial creek + emerald spruce): crisp mountain sun (-55,30,0) vs glacial creek cyan bounce & warm railroad switch lanterns (1+5=6 points max)",
  "units": { "point": "candelas", "directional": "lux" },
  "directional": {
    "name": "key", "posUU": [-350, -150, 600], "rotation": [-55, 30, 0],
    "intensity": 5.15, "colorLinear": [1.0, 0.90, 0.72], "castShadows": true,
    "shadow": { "distanceUU": 3600, "cascades": 2, "contactShadowLength": 0.09 }
  },
  "sky": {
    "source": "cubemap", "cubemap": "/Game/S08/Render/TC_S08_AmbientDome",
    "lowerHemisphereIsBlack": false, "intensity": 2.70, "colorLinear": [0.54, 0.74, 0.96]
  },
  "fog": {
    "colorLinear": [0.18, 0.28, 0.36], "density": 0.22, "heightFalloff": 0.22,
    "heightZ": -250, "startDistanceUU": 2790, "endDistanceUU": 6300, "maxOpacity": 0.56
  },
  "exposure": { "method": "histogram-fixed", "ev100": 2.05, "minBrightness": 4.14106, "maxBrightness": 4.14106, "bias": 0.0 },
  "heroLight": {
    "enabled": true, "cameraAzimuthDeg": 90, "aimHeight": 0.55, "litPedestal": false,
    "key": { "lux": 8.2, "colorSrgb": "#FFF4E6", "innerConeDeg": 22, "outerConeDeg": 32, "heightMul": 2.5, "azimuthDeg": 60, "elevationDeg": 42, "radiusMul": 2.2, "specularScale": 0.36, "contactShadowLength": 0.1 },
    "rim": { "lux": 4.2, "colorSrgb": "#A6DCFF", "innerConeDeg": 16, "outerConeDeg": 30, "heightMul": 1.0, "azimuthDeg": 165, "elevationDeg": 22, "radiusMul": 2.0, "specularScale": 0.74 },
    "states": { "activeMul": 1.15, "breathHz": 0.4, "breathAmp": 0.04, "defeatedMul": 0.0 }
  },
  "points": [
    { "name": "klondike-sky-pool", "role": "cool", "at": [0.0, 0.0, 740], "intensity": 178, "radiusUU": 1220, "colorLinear": [0.80, 0.90, 1.0] }
  ],
  "mapGrade": {
    "nightEV": -0.14, "nightSaturation": 0.88, "lift": 1.40, "nightTintLinear": [0.97, 1.0, 1.04],
    "maskSaturation": 1.36, "liftSaturation": 1.22, "maskInverseTintLinear": [0.96, 1.0, 1.07]
  }
}
```
*(Компактный блок доски: `srcSize: [1337, 742]`, `uuPerPx: 0.666667`, `k1DistanceMul: 1.25`, `expect: { "spaces": 31, "zones": 7 }`.)*

### 8.2. Обязательный чек-лист QA (K1 / K2×1.6 / K2×2.5)
- [ ] **`T1 / G5` (КРИТИЧНО)**: проверить LUT + `mapGrade` на смежных парах **`gray ↔ violet`** (`raw 15.31 → ≥ 28.0`), **`brown ↔ brown-ligt`** (`raw 20.66 → ≥ 26.5`), **`red ↔ orange`** (`raw 22.75 → ≥ 26.0`) и **`orange ↔ yellow`** (`24.36 → ≥ 26.5`).
- [ ] **`T2 / G5`**: контраст кольца `#FFC857` + `#14110C` `ΔL* ≥ 30` на светло-жёлтой полосе `yellow` (`L* = 77.1`) и светло-сером балласте.
- [ ] **`T3 / D1–D6 / H2`**: `D4edge ≥ 1.15`, `D3 ≤ 0.5%` (контроль бликов на головках стальных рельсов и белой пене порогов!), `litPedestal: false`.
- [ ] **`layout_check.py`**: 0 перекрытий 31 круга (`≥ 4 px` на `300..2763.42 UU`), южная полоса `Y > 271.333` строго `≤ 25 UU`, `6/6` источников, 0 NoAI-паков.
- [ ] **`EN-15 / G8`**: K1 GPU `≤ 2.60 ms` (`paste`) / `≤ 3.50 ms` (`lit3d`), K2×1.6 `≤ 3.80 ms`, FX delta `≤ 0.15 ms`, суммарные инстансы `≤ 450 000 tris`, `60 FPS`.
