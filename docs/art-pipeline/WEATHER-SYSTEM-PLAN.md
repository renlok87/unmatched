# План реализации системы погоды на 29 картах Unmatched (VFX + Audio)

**Статус:** Архитектурный и производственный план (готов к старту Phase W0)  
**Дата:** 2026-12-06  
**Целевая ветка:** `fix/admin-panel`  
**Движок / стек:** Unreal Engine 5.9 (C++ модуль `Unmatched` / `S08`, CPU Niagara, `M_ConceptPaste` HLSL, Audio Mixer + `US08AudioDirectorComponent`, встроенный `Runtime/Metasound`)  
**Ключевой принцип:** **≥ 80% переиспользования** уже имеющихся ассетов проекта и бесплатных коммерчески-чистых библиотек (`$0` бюджета), `< 1.5 ms` GPU-нагрузки, нулевая деградация читаемости игрового поля (`K1`) и 100% детерминизм `-Bench` и мультиплеера.

---

## 1. Резюме и архитектурная философия

### 1.1 Почему «обычная open-world погода» не подходит Unmatched
В Unmatched **28 из 29 карт** работают в режиме **`ConceptPaste`** (`M_ConceptPaste` / `MI_ConceptPaste_Anim`, см. [ue_concept_material.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/art/concept_paste/ue_concept_material.py) и [S08ConceptPasteAnim.h](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08ConceptPasteAnim.h)): окружение вокруг деревянной рамки представляет собой **unlit C0-проекцию 4K-живописи**, а освещаются физически только игровое поле (`MapPlane`), рамка (`SM_MapFrame002_*`), 3D-фигурки и 1 карта в режиме `lit3d` — **`sarpedon`**.

Отсюда следуют **4 жёстких архитектурных правила** системы погоды:
1. **Единая синхронизация «Поле + Окружение»:** изменение только `DirectionalLight` / `SkyLight` затронет доску и миниатюры, но **не изменит unlit-окружение `ConceptPaste`**. Поэтому контроллер погоды обязан синхронно модулировать параметры материала `ConceptRuntime.SheetMid` (`GradeScale`, `GainLinear`, `WindParams`, `MistColor`, `MistParams`, `LanternFlicker_0..7` + 3 легковесных параметра Graph 5) **вместе** со светом, `ExponentialHeightFog` и `MapPlaneMaterial`.
2. **Защита читаемости игрового поля (`K1`):** камера фиксирована на настольном угле (`pitch -55°`, `yaw -90°`, `hfov 35°`). Сплошные тяжёлые осадки или блики поверх игрового поля нарушат чтение зон и колец. Погода должна работать по схеме **«Плотное кольцо периметра + разрежённый высотный купол»** с сохранением всех порогов QA (`minAdjZoneDE76 >= 23.0`, `sur/map <= 0.78`, `mapClipPct <= 0.5%`, `ringDL50` PASS).
3. **Строгий CPU-детерминизм и лимит 60 FPS:** как и 27 уже работающих диорамных систем (`NS_Diorama_*` / `NS_Burst_*`), все погодные Niagara-системы должны быть `SimTarget = CPUSim`, `bDeterminism = true`, `disableLightRenderers = true` и привязаны к `/Game/S08/FX/EffectTypes/NET_UM_Board`. В режиме `-Bench` погода замирает детерминированно на фиксированном тике, не ломая регрессионные сравнения.
4. **Аудио-дисциплина `AU-S5` и доступность:** погодные звуковые подложки должны вписываться в существующий микс (`-38.0 LUFS-I` для `AMB-*` бедов, общий микс матча `-20 ± 2 LUFS-I` после `GS08DirectorMixMakeupDb = +5.0 dB` и `FS08PeakLimiter` с потолком `-1.5 dBFS`), корректно приглушаться в закрытых интерьерах (`LPF 1200–1600 Hz`), а при `bReducedMotion = true` (`US08UserSettings`) — полностью отключать вспышки молний (защита от фоточувствительности) и снижать интенсивность частиц.

---

## 2. Аудит готовых библиотек и матрица переиспользования

Перед созданием любого нового ассета проведён полный аудит локального `Content/`, встроенных плагинов UE 5.9 (`C:\Program Files\Epic Games\UE_5.9\Engine\Plugins`) и внешних коммерчески-безопасных библиотек.

### 2.1 Уровень 0 — уже в репозитории (`$0`, 0 загрузок)

| Локальный пакет / путь в `unreal/Unmatched/Content/` | Объём | Что забираем в систему погоды | Ограничения адаптации |
|---|---|---|---|
| `EnvKit/FX/Diorama/` ([ue_build_diorama_vfx.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/art/diorama/ue_build_diorama_vfx.py)) | 27 CPU Niagara + 2 master mat + 7 MI | Прямые доноры и базовые слои: `NS_Diorama_RainStreaks`, `NS_Diorama_SnowFlurries`, `NS_Diorama_FallingLeaves`, `NS_Diorama_SakuraPetals`, `NS_Diorama_WaterSpray`, `NS_Diorama_ElectricArc`, `NS_Diorama_AlienSpores`, `NS_Burst_FrostMist`, `NS_Burst_WaterSplash`, `NS_Burst_ElectricZap`, `M_Diorama_Particle_{Translucent,Additive}`, `MI_Diorama_{RainStreak,SoftSmoke,SoftGlow,SparkStreak,LeafPetal}` | Уже под `/Game/EnvKit` (`DirectoriesToAlwaysCook`), `CPUSim`, `NET_UM_Board`. |
| `Particles_Wind_Control_System/` | 114 uasset (72 текстуры, 15 MI листьев, 5 матов) | **Текстуры и меши:** `T_Clouds` (слоистый туман/облака), `T_Dandelion_B/Mask` (пыльца/пух), `M_Snow`, `M_Smoke`, 14 видов PBR-листьев (`T_Leaf_Birch`, `T_Leaf_Aspen`, `T_Leaf_Maple`/`Acer_Negundo`, `T_Leaf_Cherry`, `T_Leaf_Elm`, `T_Leaf_Apple`, и др.), `SM_Leaf` | **ЗАПРЕЩЕНО** спаунить legacy Cascade (`P_Snow`, `P_Leaves`, `P_Smoke`) и `BP_Particle_*`! Забираем только текстуры/материалы и переносим в наши CPU Niagara под `/Game/EnvKit/FX/Weather/` (папка `Particles_Wind_Control_System` не добавляется в cook целиком — дублируем нужные текстуры в `/Game/EnvKit/FX/Weather/Textures/`). |
| `WaterMaterials/` | 106 uasset (46 текстур, 45 матов) | **Текстуры воды и шторма:** `T_Noise_Stormy` (штормовые волны/наложения), `T_WaterSplash2` + `T_WaterSplash2_N` (круги и всплески капель на воде), `T_Waterfall_Foam`, `T_Caustics`, `T_Ocean_Waves01/02_Normals` | Аналогично: копируем 4–5 нужных текстур в `/Game/EnvKit/FX/Weather/Textures/`, чтобы не тащить в pak 106 тяжёлых водных ассетов. |
| `FreeParticle_SoftTofu/` и `EnvKit/FX/` | 53 + 12 uasset | Доноры `NS_leaf`, `NS_feather`, `NS_Env_Fireflies`, `NS_Env_FallsSpray`, `NS_Env_CherryPetals` | Уже используются пайплайном `US08EnvFxAuthoringLibrary`. |
| `Audio/Amb/` и `Audio/Diorama/` | 73 + 62 SoundWave | **Готовые погодные звуки:** `SW_AMB_BASKERVILLEMANOR_THUNDER_01..03`, `SW_AMB_MARMOREAL_GUST_01..04`, `SW_AMB_SHERWOODFOREST_RUSTLE_01..04`, `SW_AMB_SOHO_FOGHORN_01..02`, `SW_AMB_DIORAMA_{WINTER,JUNGLE,HARBOR,URBAN,RURAL,ARCANE,CAVERN,SCIFI}`, `SW_DIO_ELECTRIC_ZAP_01..02`, `SW_DIO_ICE_CRACK_01..02`, `SW_DIO_CHIMNEY_PUFF_01..02` | Уже нормализованы, включены в `/Game/Audio` (`DirectoriesToAlwaysCook`) и зарегистрированы в `S08AudioBankData.inl` / `S08DioramaAudioBankData.inl`. |

### 2.2 Уровень 1 — бесплатные внешние и встроенные библиотеки (`$0`, коммерчески чистые)

| Библиотека / инструмент | Лицензия | Конкретная роль в проекте | Способ интеграции |
|---|---|---|---|
| **UE 5.9 `Runtime/Metasound` + `Runtime/AudioModulation`** (уже установлены в `Engine/Plugins/Runtime/`) | Unreal Engine EULA (встроено) | Процедурный бесконечный ветер без швов (`MS_Weather_WindBed`: PinkNoise + LFO + Biquad BPF/LPF) и бесшовный морфинг интенсивности дождя (`MS_Weather_RainBlend`) | Включаем в `Unmatched.uproject` и `Unmatched.Build.cs` (опционально на Phase W2b; базовый LPF работает вообще без плагинов через `UAudioComponent::SetLowPassFilterEnabled`). |
| **Epic Games `Niagara Examples Pack` (Fab — Free)** | Fab Standard / Unreal Engine EULA (`$0`, коммерческая) | Эталонные модули дуг молний (`Lightning/Tesla` ribbon/beam), многослойных туманных карт, всплесков дождя и настройки `UNiagaraEffectType` Scalability | Выборочная миграция 2–3 референсных систем в `/Game/EnvKit/FX/Weather/` с прогонкой через `US08EnvFxAuthoringLibrary::TuneNiagaraSystem` (перевод в `CPUSim`, `bDeterminism=true`, `0` light renderers). |
| **Sonniss GDC Game Audio Archive** (ежегодный бесплатный пакет GDC) | Royalty-Free Commercial (без атрибуции, без редистрибуции сырых исходников) | Полевые записи высокого качества: `light_rain`, `heavy_rain`, `rain_on_roof_wood`, `rain_on_window_glass`, `blizzard_howl`, `distant_thunder_01..04`, `close_thunder_crack_01..03`, `fog_wind_low` | Отобрать ~16–20 клипов, нарезать на бесшовные 18–24 s петли (`tools/audio/loop.py`), привести к `-38.0 LUFS-I` (беды) и `-24.0 LUFS-I` (споты грома) через `tools/audio/ue_import_audio.py`, записать в `tools/audio/ledger.py`. |
| **Freesound.org (строго фильтр `CC0 1.0`) + Signature Sounds Free Rain & Thunder Pack (`CC0`)** | Public Domain (`CC0 1.0`) | Точечные микро-слои, если в Sonniss не хватит фактуры: дождь по витражному стеклу (`Sanctum Sanctorum`), капли в пещере (`King Solomon's Mine`), дождь по стальной палубе (`Helicarrier`, `The Raft`), хруст ледяной крошки (`Naglfar`) | Аналогичный импорт + проверка лицензии `CC0` и запись в `THIRD_PARTY_NOTICES.txt` / `tools/audio/ledger.py`. |

### 2.3 Уровень 2 — существующие подписки проекта (правило `AGENTS.md`, опционально)
Для 3–4 редких сверхъестественных погодных аномалий, которых нет в полевых записях (`Hellmouth` багровый инфразвук, `UFO` электромагнитная буря, `Mothman` радиопомехи в грозу, арканная буря `Sanctum/Fayrlund`), используем уже оплаченные сервисы согласно `AGENTS.md`: **SYNTX** (`syntx-ai`), **stiva.ai (ElevenLabs SFX)** или встроенные сервисы **Gemini Audio** с обязательным логированием в `tools/art/visual/ledger.py` и `tools/audio/ledger.py`.

### 2.4 Уровень 3 — оценка популярных платных/тяжёлых решений (почему НЕ берём целиком)

| Внешнее решение | Почему НЕ внедряем «как есть» | Какие приёмы заимствуем бесплатно |
|---|---|---|
| **Ultra Dynamic Sky / Weather (UDS/UDW, Fab)** | 1) На 28/29 карт небо вообще не видно (камера `-55°`, окружение — unlit `ConceptPaste`). 2) Volumetric Clouds + SkyAtmosphere + тяжёлые Blueprint-тики съедают `3–5 ms` GPU и конфликтуют с нашей жёсткой фиксированной экспозицией `AEM_Histogram` (`S08BoardActor.cpp:932`) и детерминизмом `-Bench`. 3) Платный пакет с избыточным Blueprint-графом. | Концепцию **единого Weather State Blend** (плавная интерполяция всех подсистем за `4–8 s`), **sheet-lightning** через кратковременный контролируемый импульс `SkyLight` + детерминированный `WeatherFlash`, и **рамочную завесу осадков**. |
| **EasyRain (William Faucher, Fab)** | Ориентирован на photoreal open-world сцены с GPU-частицами и сложными decal-лужами (у нас `MapPlane` — плоский unlit/graded арт без PBR-поверхности луж). | Приём **двухслойного дождя** (мелкие частые штрихи по периметру + редкие быстрые передние капли) + кольца всплесков `NS_Weather_RainRipples` только на водных зонах. |
| **UE 5.9 `FX/NiagaraFluids`** | 2D/3D GPU Grid Fluid simulation несовместим с контрактом `SimTarget = CPUSim` и детерминированным `-Bench`, даёт лишние `2–4 ms` GPU. | Иллюзию объёмного дрейфующего тумана даёт комбинация **уже работающего** `M_ConceptPaste` `MistParams` (канал `AnimMask.B`) + `ExponentialHeightFog` + лёгкий CPU-эмиттер `NS_Weather_FogDrifts` (`<= 28` мягких спрайтов с `T_Clouds`). |

---

## 3. Таксономия погодных пресетов и режимов укрытия

### 3.1 8 базовых погодных пресетов

| Preset ID | Русское название | Частицы (CPU Niagara) | `M_ConceptPaste` (окружение) | Свет / `MapPlane` / `Fog` | Аудио-слой (`Ambience` bus) |
|---|---|---|---|---|---|
| `clear` | Ясно (база карты) | 0 погодных (только штатные `EnvLayout` эмиттеры карты) | `WeatherTint = (1,1,1)`, `WindMul = 1.0`, `MistAdd = 0` | 100% штатный `lightProfile` карты | Только штатные `AmbBeds` и `AmbSpots` карты |
| `overcast_breeze` | Пасмурный ветер | `NS_Weather_WindDebris` (листья/лепестки/пыль по биому) | `WeatherTint = (0.94, 0.96, 1.01)`, `WindMul = 1.65` (clamp `<= 4 px`), `MistAdd = +0.04` | `DirLight` × `0.86`, `SkyLight` слегка холоднее, `LanternFlicker` amp × `1.25` | Бед `WTH-WIND-BREEZE` (`-38 LUFS`, `-3 dB` на базовый бед) + споты `AMB-MARMOREAL-GUST` / `AMB-SHERWOODFOREST-RUSTLE` |
| `light_rain` | Моросящий дождь | `NS_Weather_RainLight` (периметр + тонкий купол) + `NS_Weather_RainRipples` (если `water != none`) | `WeatherTint = (0.88, 0.92, 1.00)`, `WeatherWetness = 0.45`, `WindMul = 1.35`, `MistAdd = +0.08` | `DirLight` × `0.80` (чуть холоднее), `MapPlane` `NightEV -0.06`, `Frame` чуть темнее/влажнее | Бед `WTH-RAIN-LIGHT` (или `WTH-RAIN-INDOOR` для крытых карт с LPF `1450 Hz`) |
| `thunderstorm` | Гроза | `NS_Weather_RainHeavy` + `NS_Weather_RainRipples` + редкая периферийная `NS_Weather_LightningArc` (OFF при `ReducedMotion`) | `WeatherTint = (0.80, 0.86, 0.98)`, `WeatherWetness = 0.85`, `WindMul = 1.95`, `MistAdd = +0.12`, импульс `WeatherFlash` (`<= 0.30`, `<= 180 ms`, cooldown `>= 12 s`) | `DirLight` × `0.72`, `SkyLight` импульс × `1.35` синхронно с `WeatherFlash`, `LanternFlicker` amp × `1.5`, `Exposure` **жёстко зафиксирован** | Бед `WTH-RAIN-HEAVY` + `WTH-WIND-STORM` + синхронизированные раскаты `WTH-THUNDER-DIST` / `WTH-THUNDER-CLOSE` / `AMB-BASKERVILLEMANOR-THUNDER` (задержка `0.4–2.8 s` после вспышки!) |
| `heavy_fog` | Густой туман | `NS_Weather_FogDrifts` (медленные клубы `T_Clouds` по периметру, `Z` ниже рамки) | `WeatherTint = (0.90, 0.93, 0.98)`, `MistAdd = +0.22` (clamp `<= 0.38`), `MistPanMul = 1.35` | `ExponentialHeightFog` `Density` × `1.8`, `StartDistance` строго за доской (`>= 2400 uu` — доска остаётся чистой!) | Бед `WTH-FOG-LOW` + редкие споты `AMB-SOHO-FOGHORN` (только портовые/городские карты) / приглушённый ветер |
| `snowfall` | Снегопад | `NS_Weather_SnowGentle` (кристаллические снежинки из `Particles_Wind_Control_System` `M_Snow`) | `WeatherTint = (0.93, 0.96, 1.04)`, `WindMul = 1.25`, `MistAdd = +0.06` | `SkyLight` чуть ярче холодный fill (`× 1.08`), тёплые костры/окна контрастируют сильнее | Бед `WTH-SNOW-SOFT` + существующий `AMB-DIORAMA-WINTER` (если ещё не активен) |
| `blizzard` | Метель / вьюга | `NS_Weather_Blizzard` (косые быстрые снежные полосы по периметру) + `NS_Weather_FogDrifts` (ледяная позёмка) | `WeatherTint = (0.84, 0.90, 1.04)`, `WindMul = 2.0`, `MistAdd = +0.18` | `DirLight` × `0.76`, `Fog` голубовато-белый за рамкой, `LanternFlicker` amp × `1.6` | Бед `WTH-BLIZZARD-HOWL` + споты `DIO-ICE-CRACK` + порывы вьюги |
| `anomaly` | Аномалия биома | Комбинация биотропного эмиттера (`NS_Diorama_AlienSpores` / `ArcaneSparks` / `ElectricArc`) + профильная `NS_Weather_*` | Сигнатурный цветной грейд (см. §3.3), плавная пульсация без резких стробоскопов | Акцентный цвет `SkyLight` / `Fog` + синхронное дыхание локальных практических ламп | Сигнатурный бед аномалии (`WTH-ANOMALY-*`) + редкие тематические споты |

### 3.2 4 режима укрытия (`Enclosure Mode`) — защита здравого смысла
Чтобы дождь никогда не шёл сквозь потолок театра или дома Доктора Стрэнджа, каждой карте назначается строгий `enclosure`:

| `enclosure` | Поведение VFX | Поведение освещения и `ConceptPaste` | Поведение аудио (`US08AudioDirectorComponent`) |
|---|---|---|---|
| `outdoor` | Полное кольцо периметра (75%) + разрежённый высотный купол над доской (25%, `alpha <= 0.22`). | Полная модуляция `WeatherTint`, `WindParams`, `MistParams`, `WeatherFlash`, `ExponentialHeightFog`. | Полнодиапазонные погодные беды (`LPF` выкл.). |
| `semi_open` | Осадки и туман по внешнему периметру и в открытом дворе/палубе; крытые галереи/навесы прикрыты маской. | Умеренный `WeatherTint` (× `0.75`), активный сквозняк на фонарях (`LanternFlicker`). | Лёгкий `LPF 4500 Hz` или смесь открытого + крышного дождя. |
| `indoor_windowed` | **Ноль осадков над игровым полем!** Дождь/снег спаунятся ТОЛЬКО в 2–4 узких слотах снаружи окон/дверей на периметре. Внутри — только пыль/сквозняк/мерцание свечей. | `WeatherTint` применяется к уличной зоне через `AnimMask.B` / мягкий прохладный `SkyLight`; вспышка молнии видна мягким отблеском в окнах (× `0.45`). | Автоматический **`LPF 1350 Hz`** на `WeatherBeds` + вариант `WTH-RAIN-ROOF` (стук дождя по крыше/стеклу), глухие раскаты грома (`LPF 900 Hz`). |
| `underground` | **Ноль дождя/снега.** Погодные пресеты заменяются на подземные эквиваленты: `heavy_fog` → сырая дымка грота, `thunderstorm` → подземный гул/капель/микро-осыпь пыли, `anomaly` → резонанс кристаллов / глубинное давление. | Без `WeatherFlash` (кроме мягкого бирюзового/аварийного мерцания), усиленный `MistParams` у расщелин. | Сильный **`LPF 1100 Hz`** + кавернозная капель/гул (`AMB-DIORAMA-CAVERN` / `WTH-UNDERGROUND-DRIP`). |

### 3.3 5 сигнатурных погодных аномалий (`anomaly` sub-variants)
1. **`hellmouth_crimson`** (`sunnydale-high`, `point-pleasant`): багровый сумеречный туман (`#4A1018`), восходящий пепел и споры (`NS_Diorama_AlienSpores`), глухой инфразвуковой гул + редкое багровое мерцание неона.
2. **`ufo_ion_storm`** (`mcminnville-or`): изумрудный электромагнитный ветер (`#184A32`), высоковольтные разряды на периметре (`NS_Weather_LightningArc` + `NS_Diorama_ElectricArc`), радиостатический гул (`DIO-UFO-HUM`).
3. **`arcane_maelstrom`** (`sanctum-sanctorum`, `fayrlund-forest`, `marmoreal`): золотисто-фиолетовая/изумрудная пыльца маны (`NS_Diorama_ArcaneSparks`), мягкий вихревой туман и резонансный колокольный гул (`AMB-DIORAMA-ARCANE`).
4. **`wild_hunt_aurora`** (`naglfar`, `kaer-morhen`): ледяной циан-изумрудный полярный свет (`#1C485A`), колючая ледяная взвесь (`NS_Weather_Blizzard` + `NS_Burst_FrostMist`), треск льда и далёкий вой Дикой Охоты.
5. **`abyssal_surge`** (`the-raft`, `sarpedon`): штормовой прибой / глубинное давление переборок, усиливающаяся водяная пыль (`NS_Diorama_WaterSpray`), скрип металла/корпуса и низкий грохот волн.

---

## 4. Полная матрица погоды для всех 29 карт Unmatched

Матрица составлена на основе фактических данных [map-vfx-specs.json](file:///c:/Users/ren/WebstormProjects/unmached/unmached/docs/art-pipeline/map-vfx-interactivity-29/map-vfx-specs.json) и [S08ArtBoardProfiles.json](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Config/ArtBoards/S08ArtBoardProfiles.json).

| # | Map `slug` | Рендер | Укрытие (`enclosure`) | Базовая погода (`default`) | Допустимый пул (`allowed`) | Фирменный штрих / аномалия | Переиспользуем из репо (Tier 0) | Добираем (Tier 1/2) |
|---|---|---|---|---|---|---|---|---|
| 1 | `marmoreal` | `paste` | `outdoor` | `overcast_breeze` | `clear`, `overcast_breeze`, `light_rain`, `heavy_fog`, `anomaly` | `arcane_maelstrom`: вихрь сакуры + золотые искры портала | `NS_Diorama_SakuraPetals`, `ArcaneSparks`, `AMB-MARMOREAL-GUST`, `T_Leaf_Cherry` | `WTH-RAIN-LIGHT`, `WTH-WIND-BREEZE` |
| 2 | `sarpedon` | **`lit3d`** | `outdoor` | `overcast_breeze` | `clear`, `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog`, `anomaly` | `abyssal_surge`: штормовое море (`T_Noise_Stormy`) + реал-тайм свет молний на 3D-скалах | `AMB-SARPEDON-BED/FALLS/BANNER`, `WaterMaterials` (`T_Noise_Stormy`, `T_WaterSplash2`) | `WTH-RAIN-HEAVY`, `WTH-THUNDER-*` |
| 3 | `baskerville-manor` | `paste` | `semi_open` | `thunderstorm` | `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog` | Классическая готическая гроза Дартмура (дождь в саду, камин холла защищён) | `NS_Diorama_RainStreaks`, `AMB-BASKERVILLEMANOR-THUNDER_01..03`, `FIREPLACE` | `WTH-RAIN-HEAVY`, `WTH-RAIN-ROOF` |
| 4 | `sherwood-forest` | `paste` | `outdoor` | `clear` | `clear`, `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog` | Порывы листвы дубов (`T_Leaf_Birch/Elm`), капли на лесной реке | `NS_Diorama_FallingLeaves`, `AMB-SHERWOODFOREST-RUSTLE_01..04`, `BROOK` | `WTH-RAIN-FOREST` (Sonniss) |
| 5 | `soho` | `paste` | `outdoor` | `heavy_fog` | `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog` | Викторианский смог-туман + морось на Темзе + гудки тумана | `NS_Diorama_RainStreaks`, `ChimneySmoke`, `AMB-SOHO-FOGHORN_01..02`, `GASLAMP` | `WTH-FOG-LOW`, `WTH-RAIN-LIGHT` |
| 6 | `azuchi-castle` | `paste` | `outdoor` | `overcast_breeze` | `clear`, `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog`, `snowfall` | Вечерний ливень в сакуре или редкий зимний снег на черепице Сэнгоку | `NS_Diorama_SakuraPetals`, `EmberRise`, `T_Leaf_Cherry`, `M_Snow` | `WTH-RAIN-ROOF`, `WTH-SNOW-SOFT` |
| 7 | `venice` | `paste` | `outdoor` | `clear` | `clear`, `overcast_breeze`, `light_rain`, `heavy_fog` | Круги дождя на Гранд-канале, утренний лагунный туман | `NS_Diorama_WaterSpray`, `AMB-DIORAMA-HARBOR`, `T_WaterSplash2` | `WTH-RAIN-WATER`, `WTH-FOG-LOW` |
| 8 | `globe-theatre` | `paste` | `semi_open` | `clear` | `clear`, `overcast_breeze`, `light_rain`, `heavy_fog` | Открытый «колодец» елизаветинского театра: дождь только по центру/верхней кромке, галереи сухие, свечи дрожат | `NS_Diorama_SunDustMotes`, `EmberRise`, `AMB-DIORAMA-TAVERN` | `WTH-RAIN-ROOF` (LPF `2800 Hz`) |
| 9 | `yukon` | `paste` | `outdoor` | `snowfall` | `clear`, `overcast_breeze`, `snowfall`, `blizzard`, `heavy_fog` | Осенне-зимний ветер каньона, срывающийся в горную вьюгу | `NS_Diorama_SnowFlurries`, `ChimneySmoke`, `AMB-DIORAMA-WINTER`, `BROOK` | `WTH-SNOW-SOFT`, `WTH-BLIZZARD-HOWL` |
| 10 | `yukon-1900` | `paste` | `outdoor` | `blizzard` | `overcast_breeze`, `snowfall`, `blizzard`, `heavy_fog` | Клондайкская пурга над избами и железнодорожной эстакадой | `NS_Diorama_SnowFlurries`, `SteamVent`, `AMB-DIORAMA-WINTER`, `M_Snow` | `WTH-BLIZZARD-HOWL` |
| 11 | `heorot` | `paste` | `indoor_windowed` | `snowfall` | `clear`, `snowfall`, `blizzard` | Метель бушует строго за 4 дверными проёмами фьорда; внутри сквозняк раздувает жаровни | `NS_Diorama_SnowFlurries`, `EmberRise`, `AMB-DIORAMA-WINTER`, `SARPEDON-FIRE-FORT` | `WTH-BLIZZARD-HOWL` (LPF `1350 Hz`) |
| 12 | `hanging-gardens` | `paste` | `outdoor` | `clear` | `clear`, `overcast_breeze`, `light_rain`, `heavy_fog` | Тёплый тропический дождь в террасах и усиленная дымка водопада | `NS_Diorama_WaterSpray`, `FallingLeaves`, `AMB-SHERWOODFOREST-BROOK` | `WTH-RAIN-LIGHT`, `WTH-WIND-BREEZE` |
| 13 | `king-solomons-mine` | `paste` | `underground` | `clear` | `clear`, `heavy_fog`, `thunderstorm` (подземный гул), `anomaly` | Ноль дождя! Только подземный туман бездны, усиленная капель и резонанс голубых кристаллов | `NS_Diorama_ArcaneSparks`, `WaterSpray`, `AMB-DIORAMA-CAVERN` | `WTH-UNDERGROUND-DRIP` (CC0) |
| 14 | `raptor-paddock` | `paste` | `outdoor` | `light_rain` | `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog` | Тропический ливень Исла-Нублар + искрящий электрозабор при раскатах грома | `NS_Diorama_RainStreaks`, `ElectricArc`, `SteamVent`, `AMB-DIORAMA-JUNGLE` | `WTH-RAIN-HEAVY`, `WTH-THUNDER-CLOSE` |
| 15 | `t-rex-paddock` | `paste` | `outdoor` | `thunderstorm` | `light_rain`, `thunderstorm`, `heavy_fog` | Культовый ночной ураган с пробитым ограждением и вспышками молний | `NS_Diorama_RainStreaks`, `ElectricArc`, `WaterSpray`, `AMB-DIORAMA-JUNGLE` | `WTH-RAIN-HEAVY`, `WTH-THUNDER-CLOSE` |
| 16 | `hells-kitchen` | `paste` | `outdoor` | `light_rain` | `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog` | Неоновый ночной дождь Нью-Йорка, клубы пара из решёток, отражения вывески Josie's Bar | `NS_Diorama_RainStreaks`, `SteamVent`, `ElectricArc`, `AMB-DIORAMA-URBAN`, `SOHO-BED` | `WTH-RAIN-URBAN` (Sonniss) |
| 17 | `helicarrier` | `paste` | `outdoor` | `overcast_breeze` | `clear`, `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog` | Высотный полёт сквозь облачный фронт (`NS_Weather_FogDrifts` + горизонтальный ветер + разряды) | `NS_Diorama_ElectricArc`, `SteamVent`, `AMB-DIORAMA-SCIFI`, `T_Clouds` | `WTH-WIND-STORM`, `WTH-RAIN-METAL` |
| 18 | `navy-pier` | `paste` | `outdoor` | `overcast_breeze` | `clear`, `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog`, `snowfall` | Ветреный Чикаго на озере Мичиган: прибой, туман над водой, дождь или первый снег на пристани | `NS_Diorama_WaterSpray`, `SunDustMotes`, `AMB-DIORAMA-HARBOR`, `T_WaterSplash2` | `WTH-RAIN-WATER`, `WTH-WIND-BREEZE` |
| 19 | `sanctum-sanctorum` | `paste` | `indoor_windowed` | `clear` | `clear`, `light_rain`, `thunderstorm`, `snowfall`, `anomaly` | `arcane_maelstrom`: дождь/снег строго за круглым витражом Печати Вишанти, внутри глухой `LPF 1300 Hz` и искры реликвий | `NS_Diorama_ArcaneSparks`, `EmberRise`, `AMB-DIORAMA-ARCANE` | `WTH-RAIN-GLASS` (CC0), `WTH-ANOMALY-ARCANE` |
| 20 | `the-raft` | `paste` | `underground` | `clear` | `clear`, `heavy_fog`, `thunderstorm` (шторм снаружи корпуса), `anomaly` | `abyssal_surge`: подводный корпус! Ноль дождя — только глухой океанский гул (`LPF 1100 Hz`), аварийный пар и скрип переборок | `NS_Diorama_SteamVent`, `ElectricArc`, `AMB-DIORAMA-SCIFI`, `HARBOR` | `WTH-ABYSS-PRESSURE` (Sonniss/SYNTX) |
| 21 | `kaer-morhen` | `paste` | `outdoor` | `snowfall` | `clear`, `overcast_breeze`, `snowfall`, `blizzard`, `heavy_fog`, `anomaly` | `wild_hunt_aurora`: горная метель над бастионом ведьмаков или холодное сияние Дикой Охоты | `NS_Diorama_SnowFlurries`, `ArcaneSparks`, `EmberRise`, `AMB-DIORAMA-WINTER` | `WTH-BLIZZARD-HOWL`, `WTH-ANOMALY-FROST` |
| 22 | `fayrlund-forest` | `paste` | `outdoor` | `heavy_fog` | `clear`, `overcast_breeze`, `light_rain`, `heavy_fog`, `anomaly` | `arcane_maelstrom`: сказочный эльфийский туман, светящаяся пыльца и шёпот листвы | `NS_Diorama_FallingLeaves`, `ArcaneSparks`, `AMB-SHERWOODFOREST-BED`, `DIORAMA-ARCANE` | `WTH-FOG-LOW`, `WTH-RAIN-FOREST` |
| 23 | `streets-of-novigrad` | `paste` | `outdoor` | `clear` | `clear`, `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog` | Портовый дождь на булыжнике и каналах Новиграда, клубы дыма таверн, туман с гавани | `NS_Diorama_ChimneySmoke`, `WaterSpray`, `EmberRise`, `AMB-DIORAMA-TAVERN/HARBOR` | `WTH-RAIN-URBAN`, `WTH-FOG-LOW` |
| 24 | `naglfar` | `paste` | `outdoor` | `blizzard` | `snowfall`, `blizzard`, `heavy_fog`, `anomaly` | `wild_hunt_aurora`: вечная полярная вьюга во льдах, циановый туман и треск айсбергов | `NS_Diorama_SnowFlurries`, `AlienSpores`, `WaterSpray`, `AMB-DIORAMA-WINTER`, `DIO-ICE-CRACK` | `WTH-BLIZZARD-HOWL`, `WTH-ANOMALY-FROST` |
| 25 | `sunnydale-high` | `paste` | `outdoor` | `clear` | `clear`, `overcast_breeze`, `light_rain`, `thunderstorm`, `anomaly` | `hellmouth_crimson`: сумерки над Пастью Ада, багровая дымка и тревожный ветер в арках | `NS_Diorama_AlienSpores`, `FallingLeaves`, `WaterSpray`, `AMB-DIORAMA-RURAL` | `WTH-ANOMALY-HELLMOUTH` (SYNTX/stiva.ai) |
| 26 | `the-bronze` | `paste` | `indoor_windowed` | `clear` | `clear`, `light_rain`, `thunderstorm` | Ночной клуб 90-х: гроза и дождь только за высокими складскими окнами (`LPF 1250 Hz`), внутри дым-машина и пульс неона | `NS_Diorama_SteamVent`, `ElectricArc`, `AMB-DIORAMA-CLUB` | `WTH-RAIN-ROOF` (LPF) |
| 27 | `santas-workshop` | `paste` | `indoor_windowed` | `snowfall` | `clear`, `snowfall`, `blizzard` | Полярная вьюга строго за окнами мастерской (`LPF 1400 Hz`), внутри уютный камин и волшебные искры | `NS_Diorama_ArcaneSparks`, `EmberRise`, `AMB-BASKERVILLEMANOR-FIREPLACE`, `DIORAMA-WINTER` | `WTH-BLIZZARD-HOWL` (LPF) |
| 28 | `mcminnville-or` | `paste` | `outdoor` (T2-LG) | `overcast_breeze` | `clear`, `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog`, `anomaly` | `ufo_ion_storm`: изумрудная ионная буря 1950 года над полями фермы, разряды у амбара (увеличенный радиус периметра `571 × 403 uu`) | `NS_Diorama_AlienSpores`, `ElectricArc`, `AMB-DIORAMA-RURAL`, `NS_Burst_UfoBeam` | `WTH-ANOMALY-UFO` (SYNTX/stiva.ai), `WTH-WIND-STORM` |
| 29 | `point-pleasant` | `paste` | `outdoor` (T2-LG) | `heavy_fog` | `overcast_breeze`, `light_rain`, `thunderstorm`, `heavy_fog`, `anomaly` | `hellmouth_crimson` (Mothman): туман над рекой Огайо, гроза у TNT-бункера и багровое свечение (радиус `571 × 403 uu`) | `NS_Diorama_RainStreaks`, `AlienSpores`, `ElectricArc`, `WaterSpray`, `AMB-DIORAMA-RURAL/URBAN` | `WTH-FOG-LOW`, `WTH-THUNDER-DIST`, `WTH-ANOMALY-HELLMOUTH` |

> **Примечание по крупным кооперативным картам (`mcminnville-or`, `point-pleasant`):** обе используют увеличенную рамку `Frame002Lg` (`Frame002LgOuterHalfX = 569.67 uu`, `Frame002LgOuterHalfY = 401.00 uu`, см. [S08BoardArt.h](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08BoardArt.h#L147-L152)). Спаунер `FS08WeatherRuntime` автоматически читает `ActiveProfile.FrameHalf` и масштабирует кольцо периметра осадков без хардкода координат!

---

## 5. Техническая архитектура (C++, шейдеры, Niagara, аудио)

### 5.1 Общая схема потоков данных

```mermaid
flowchart LR
    CFG["S08WeatherProfiles.json\n(29 карт + 8 пресетов)"] --> CTRL
    SEED["GameId + MapSlug\n(CRC32 детерм. сид)"] --> CTRL
    SET["US08UserSettings\nWeatherMode + bReducedMotion\n+ bDescribeSounds + Ambience"] --> CTRL
    CLI["CLI / LiveTune\n-S08Weather= | action=weather"] --> CTRL

    CTRL["FS08WeatherController\n(чистая world-free логика\nS08Weather.h/.cpp)"]

    CTRL -->|"Smooth Blend + Lightning Pulse"| BOARD["AS08BoardActor\n(FS08WeatherRuntime)"]
    CTRL -->|"Beds + LPF + Delayed Thunder"| AUDIO["US08AudioDirectorComponent"]
    CTRL -->|"UI-ACC-016 Captions"| SUB["SubtitleBox (Slate/UMG)"]

    BOARD --> LIGHT["ArtLights\nDirLight / SkyLight / Fog\n(Exposure зафиксирован!)"]
    BOARD --> PASTE["ConceptRuntime.SheetMid\nM_ConceptPaste Graph 5\nGrade / Wind / Mist / Flash"]
    BOARD --> MAP["MapPlaneMaterial\nM_MapBoard + FrameWood"]
    BOARD --> VFX["NS_Weather_* (CPU Niagara)\nNET_UM_Board, 0 lights"]

    AUDIO --> BEDS["WeatherBeds[] (Ambience bus)\nSetLowPassFilterEnabled(LPF)\n-3 dB base ducking"]
    AUDIO --> META["Phase W2b: MetaSounds\nMS_Weather_WindBed\nMS_Weather_RainBlend"]
    AUDIO --> THUND["DelaySound(0.4..2.8 s)\nWTH-THUNDER-* + PeakLimiter"]
```

### 5.2 Шейдерная синхронизация `M_ConceptPaste` (Graph 4 → Graph 5)

Аудит [ue_concept_material.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/art/concept_paste/ue_concept_material.py#L107-L248) показал, что **`M_ConceptPaste` Graph 4 уже имеет 80% нужных нам каналов**:
- `WindParams` (`ampPx`, `hz`, `gustHz`, `gustAmp`) + `WindWavePx` — уже качают листву по `AnimMask.G` (жёсткий предел `<= 4 C0 px`).
- `MistColor` + `MistParams` (`opacity`, `panX`, `panY`, `noisePx`) — уже гоняют туман по `AnimMask.B` (предел `opacity <= 0.40`).
- `LanternFlicker_0..7` — уже модулируют до 8 практических фонарей/окон по `AnimMask.R`.
- `GradeScale` и `GainLinear` — уже управляют цветом и яркостью unlit-пластины.
- `AnimTime` — управляется с C++ через `US08ConceptPasteAnimComponent` (и замораживается в `0.0` при `-Bench` / `-EnvFxFreeze` / `bReducedMotion`).

**Что добавляем минимальным патчем Graph 5** (`GRAPH_VERSION = "5"` в [ue_concept_material.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/art/concept_paste/ue_concept_material.py), 6 строк HLSL + 3 параметра, 100% обратная совместимость при дефолтных значениях):
1. `WeatherTint` (`FLinearColor`, default `(1, 1, 1, 1)`): мягкий погодный мультипликатор на `col` **перед** `Mist` и `Grade`, чтобы холодный дождь/сумерки/багровый Hellmouth равномерно тонировали и окружение, и освещённую доску.
2. `WeatherFlash` (`float`, default `0.0`, clamp `0.0..0.35`): кратковременный голубовато-белый sheet-lightning импульс (`col += col * WeatherFlash * float3(0.85, 0.92, 1.15)`), синхронизированный с `SkyLight` на доске. Всегда `0.0` при `bReducedMotion` и `-Bench`.
3. `WeatherWetness` (`float`, default `0.0`, clamp `0.0..1.0`): мягкое углубление контраста/теней окружения под дождём (`col = lerp(col, pow(max(col, 1e-4), 1.08) * 0.94, WeatherWetness * 0.5)`), имитирующее потемнение мокрого камня/дерева/асфальта без зеркальных артефактов.

**Синхронизация с доской (`AS08BoardActor`):**
- `MapPlaneMaterial` (`M_MapBoard`): лёгкий сдвиг `NightEV` (`-0.08..0.0`), `NightTint` (до `12%` сдвига к холодному/аномальному) с **компенсацией `MaskInverseTint` и `MaskSaturation`** (уже есть в `S08BoardArt.h:100-102`!), чтобы цветные круги игровых зон сохраняли `minAdjZoneDE76 >= 23.0` при любой погоде!
- `ArtLights`: `DirectionalLight` (интенсивность × `0.72..1.0`), `SkyLight` (интенсивность + импульс молнии), `ExponentialHeightFog` (динамический спаун/обновление `Density`, `FogInscatteringColor`, `StartDistance >= 2400 uu` — доска вне тумана!).
- **`APostProcessVolume` (`AEM_Histogram`, `MinBrightness == MaxBrightness`) НЕ трогается при вспышках молнии:** фиксированная экспозиция гарантирует отсутствие «затемнения адаптацией» после вспышки и сохраняет стабильность `mapY`.

### 5.3 Библиотека CPU Niagara (`/Game/EnvKit/FX/Weather/`)

Все 8 систем создаются и валидируются единым воспроизводимым скриптом `tools/art/diorama/ue_build_weather_vfx.py` (по образцу [ue_build_diorama_vfx.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/art/diorama/ue_build_diorama_vfx.py)) с вызовом `US08EnvFxAuthoringLibrary::TuneNiagaraSystem` ([S08EnvFxAuthoring.h](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08EnvFxAuthoring.h)).

| Система (`/Game/EnvKit/FX/Weather/...`) | Донор / текстуры (Tier 0/1) | Выставляемые `User.*` параметры | Бюджет частиц | Поведение при `ReducedMotion` |
|---|---|---|---|---|
| `NS_Weather_RainLight` | Донор `NS_Diorama_RainStreaks` + `MI_Diorama_RainStreak` | `User.SpawnRate`, `User.Alpha`, `User.WindVec`, `User.Color` | 45–65 CPU | `SpawnRate × 0.35`, скорость × `0.5` |
| `NS_Weather_RainHeavy` | Донор `NS_Diorama_RainStreaks` (2 слоя: периметр + редкий купол) | `User.SpawnRate`, `User.Alpha`, `User.WindVec`, `User.Color` | 90–130 CPU | Деградирует до `NS_Weather_RainLight` × `0.35` |
| `NS_Weather_RainRipples` | Донор `NS_Diorama_WaterSpray` + `T_WaterSplash2` (`WaterMaterials`) | `User.SpawnRate`, `User.Scale`, `User.Color` | 24–36 CPU | `SpawnRate × 0.4` |
| `NS_Weather_SnowGentle` | Донор `NS_Diorama_SnowFlurries` + `M_Snow` (`Particles_Wind_Control_System`) | `User.SpawnRate`, `User.Alpha`, `User.WindVec`, `User.Color` | 45–65 CPU | `SpawnRate × 0.4`, мягкое парение |
| `NS_Weather_Blizzard` | Донор `NS_Diorama_SnowFlurries` (ускоренные диагональные полосы) + `M_Snow` | `User.SpawnRate`, `User.Alpha`, `User.WindVec`, `User.Color` | 95–130 CPU | Деградирует до `NS_Weather_SnowGentle` × `0.4` |
| `NS_Weather_FogDrifts` | Донор `NS_Diorama_SteamVent` + `T_Clouds` (`Particles_Wind_Control_System`) | `User.SpawnRate`, `User.Alpha`, `User.WindVec`, `User.Color` | 20–28 CPU | Замирает мягко (`Velocity × 0.2`) |
| `NS_Weather_WindDebris` | Донор `NS_Diorama_FallingLeaves` + `T_Leaf_*` (`Particles_Wind_Control_System`) | `User.SpawnRate`, `User.WindVec`, `User.Color`, `User.Scale` | 24–40 CPU | `SpawnRate × 0.3` |
| `NS_Weather_LightningArc` | Донор `NS_Burst_ElectricZap` + паттерн `Niagara Examples Pack` (one-shot дуга на периметре) | `User.Color`, `User.Scale` | 18–26 CPU (one-shot `0.35 s`) | **Полностью OFF (`0` спаунов)** |

**Суммарный бюджет производительности:** даже в пике `thunderstorm` / `blizzard` на сцене не более `+170..220` CPU-частиц сверх существующих `102..190` диорамных (`<= 410` CPU-частиц всего), `0` GPU-симуляций, `0` динамических источников света, `fixed_bounds` охватывает `[-950, -700, -120] .. [+950, +700, +650] uu` (покрывает и стандартные, и крупные `T2-LG` карты без вылетов frustum culling).

**Зонирование над игровой доской («Кольцо периметра»):**
Чтобы исключить визуальный шум поверх кругов зон:
- Эмиттеры периметра (`RainHeavy`, `Blizzard`, `FogDrifts`) размещаются по **4 боковым полосам** вокруг `FrameHalf` (`North / South / East / West` за рамкой `±FrameHalf`) и дают **75% визуальной плотности**.
- Центральный высотный слой над самой доской (`Z = +180..+420 uu`) получает жёстко ограниченный `User.Alpha <= 0.22` (для дождя) / `<= 0.30` (для снега) и `SpawnRate <= 25%` от периметра — игрок чётко чувствует, что на доске идёт дождь/снег, но 100% фигурок, полосок HP, колец и границ зон остаются кристально резкими.

### 5.4 Аудио-архитектура и бюджет микса (`AU-S5`)

Опирается напрямую на [S08AudioDirectorComponent.cpp](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08AudioDirectorComponent.cpp) и [S08Ambience.h](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08Ambience.h):

1. **Громкостные стандарты (совместимость с `tools/audio/diorama_audio_build.py`):**
   - Все погодные looping-беды (`SW_WTH_*_BED`, 48 kHz / 16-bit stereo, 18–24 s seamless loop): **`-38.0 LUFS-I`**, true peak `<= -6.0 dBTP`, seam delta `<= 0.5 dB`, L/R баланс `<= 0.5 dB`.
   - Погодные споты (раскаты грома, порывы вьюги, треск льда, `SW_WTH_*_01..04`): **`-24.0 LUFS-I`**, true peak `<= -2.0 dBTP`, проигрываются через `FS08SoundBag` (гарантия anti-repeat без повтора подряд).
2. **Совместный микс `AmbBeds` + `WeatherBeds`:**
   - В `US08AudioDirectorComponent` добавляется управляемый массив `TArray<TObjectPtr<UAudioComponent>> WeatherBeds` (автоматически очищается в `StopAmbienceBedsAndEvictPerMatch()` и `Shutdown()`, аналогично `AmbBeds`, с учётом фикса `AUD-P1-21/22` — пауза на нулевой громкости через `ApplyManagedAudioGain`).
   - При активном погодном беде интенсивностью `W ∈ [0..1]` базовые `AmbBeds` мягко приглушаются коэффициентом `lerp(1.0, 0.707, W)` (`-3 dB`), а сами `WeatherBeds` масштабируются `AmbBus * AmbDuck * W / sqrt(max(1, N_weather_beds))`.
   - Во время боя существующий `AmbDuck` (`-4 dB`) автоматически действует и на `WeatherBeds`, чтобы боевые SFX, музыка `L2` и реплики VO всегда оставались на первом плане.
3. **Акустика закрытых помещений (без дополнительных плагинов уже в Phase W2!):**
   - В UE 5.9 каждый `UAudioComponent` поддерживает встроенный программный фильтр:
     ```cpp
     Comp->SetLowPassFilterEnabled(bMuffled);
     Comp->SetLowPassFilterFrequency(MuffleCutoffHz); // indoor_windowed: 1350 Hz, underground: 1100 Hz, semi_open: 4500 Hz
     ```
   - Это мгновенно превращает один общий набор качественных записей дождя/вьюги/грома в убедительный «шторм за окном» без дублирования сотен МБ WAV-файлов!
4. **Физическая синхронизация «Молния → Гром»:**
   - Когда `FS08WeatherController` инициирует удар молнии с детерминированной дистанцией `DistKm ∈ [0.15, 0.95]`, контроллер сразу отдаёт визуальный импульс (`WeatherFlash` + `SkyLight` + опционально `NS_Weather_LightningArc`), а в `US08AudioDirectorComponent` планирует звук через **уже существующий механизм `DelaySound(NowMs, DelayMs, BankId, TEXT("Ambience"), TEXT("weather-thunder"))`** с `DelayMs = Round(DistKm * 2900)` (`435..2755 ms`) и выбором банка `WTH-THUNDER-CLOSE` (`< 0.45 km`) или `WTH-THUNDER-DIST` (`>= 0.45 km`).
5. **Опциональный слой MetaSounds (Phase W2b — встроенный `Runtime/Metasound`):**
   - `MS_Weather_WindBed`: процедурный генератор ветра на `Pink Noise` → 2 параллельных `Biquad Filter` (низкий гул + свист порывов), модулируемых `LFO` + `Perlin` от входного float-параметра `WindIntensity (0..1)` и `IndoorLPF (Hz)` → 0 КБ сэмплов, бесконечная нецикличность!
   - `MS_Weather_RainBlend`: плавный 3-точечный кроссфейд (`LightRain` ↔ `HeavyRain` ↔ `RoofRain`) по входным float-параметрам `RainIntensity` и `RoofMix` через `UAudioComponent::SetFloatParameter`.
6. **Субтитры для доступности (`UI-ACC-016` `bDescribeSounds`):**
   - Через существующий `UmHudShowSubtitle` ([S08FlowGameModeAudio.cpp:430](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeAudio.cpp#L430)) при включённом `bDescribeSounds` выводятся краткие локализованные подписи при смене погоды и сильном громе (не чаще 1 раза в `20 s`):
     - RU: `[Начинается дождь]`, `[Надвигается гроза]`, `[Раскат грома]`, `[Начинается снегопад]`, `[Поднимается метель]`, `[Сгущается туман]`
     - EN: `[Rain begins]`, `[Thunderstorm rolls in]`, `[Thunder rumbles]`, `[Snow begins to fall]`, `[Blizzard rises]`, `[Dense fog settles]`

### 5.5 Контракт данных, C++ модули, CLI, LiveTune и мультиплеер

#### 1. Конфигурация `unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json`
Стажится в pak строкой в [Unmatched.Build.cs](file:///c:/Users/ren/WebstormProjects/unmached/unmached/unreal/Unmatched/Source/Unmatched/Unmatched.Build.cs):
```csharp
RuntimeDependencies.Add("$(ProjectDir)/Config/ArtBoards/S08WeatherProfiles.json", StagedFileType.UFS);
```
Упрощённая схема JSON (`schema: "unmatched.weather-profiles/1"`):
```json
{
  "schema": "unmatched.weather-profiles/1",
  "presets": {
    "thunderstorm": {
      "vfx": [
        { "system": "/Game/EnvKit/FX/Weather/NS_Weather_RainHeavy", "zone": "perimeter_and_canopy", "canopyAlphaMax": 0.20, "windVec": [-180, 90, -520] },
        { "system": "/Game/EnvKit/FX/Weather/NS_Weather_RainRipples", "zone": "water_only" }
      ],
      "conceptPaste": { "tint": [0.80, 0.86, 0.98], "wetness": 0.85, "windMul": 1.95, "mistAdd": 0.12 },
      "lighting": { "dirIntensityMul": 0.72, "skyIntensityMul": 0.92, "skyTint": [0.82, 0.90, 1.05], "fogDensityMul": 1.5, "lanternFlickerMul": 1.5 },
      "lightning": { "enabled": true, "minIntervalS": 14.0, "maxIntervalS": 32.0, "flashPeak": 0.30, "flashDurationS": 0.16, "skyPulseMul": 1.35 },
      "audio": { "beds": ["WTH-RAIN-HEAVY", "WTH-WIND-STORM"], "thunderClose": "WTH-THUNDER-CLOSE", "thunderDist": "WTH-THUNDER-DIST", "baseAmbDuckDb": -3.0 }
    }
  },
  "maps": {
    "baskerville-manor": {
      "enclosure": "semi_open",
      "defaultPreset": "thunderstorm",
      "allowed": ["overcast_breeze", "light_rain", "thunderstorm", "heavy_fog"],
      "weights": [0.15, 0.25, 0.40, 0.20],
      "lpfCutoffHz": 3800.0,
      "waterBounds": [],
      "windowSlots": []
    }
  }
}
```

#### 2. Новые и обновляемые C++ файлы (`unreal/Unmatched/Source/Unmatched/S08/`)
- **Новые:**
  - `S08Weather.h` / `S08Weather.cpp`:
    - Pure world-free слой (по образцу `S08DioramaHotspots.h` и `S08Ambience.h`): парсер `FS08WeatherProfiles`, детерминированный выбор пресета `ResolveMatchWeather(MapSlug, GameId, UserMode, CliOverride)`, генератор интервалов молний и переходов `FS08WeatherController::Tick(DeltaS, NowS, bReducedMotion, bFrozen, OutFrameState)` — **100% покрывается юнит-тестами без спауна мира**.
    - Runtime-адаптер `FS08WeatherRuntime`: управляет пулом `UNiagaraComponent` (`NS_Weather_*`), применяет `FS08WeatherFrameState` к `ArtLights`, `MapPlaneMaterial`, `ConceptRuntime.SheetMid` (с уважением `ConceptAnim`), следит за границами `FrameHalf` и очищается на смене доски.
  - `S08WeatherAudioBankData.inl`: автогенерируемая таблица банков `WTH-*` (`tools/audio/weather_audio_build.py`), подключаемая в `S08AudioBank.cpp` рядом с `S08DioramaAudioBankData.inl`.
  - `S08WeatherTests.cpp`: автоматические тесты `Unmatched.S08.Weather.*` (валидность всех 29 карт в `S08WeatherProfiles.json`, детерминизм по `GameId`, запрет осадков над доской при `indoor_windowed`/`underground`, `flash == 0` при `bReducedMotion`, корректность `LPF`, расчёт задержки грома).
- **Точечные правки существующих файлов:**
  - `S08BoardActor.h/.cpp`: поле `FS08WeatherRuntime WeatherRuntime`, вызов `UpdateWeather()` после `UpdateConceptPaste()`/`ApplyEnvLayout()` и `TickWeather(...)` в тике, геттеры для LiveTune/трассировки (`ARTPREVIEW weather map=... preset=... enclosure=... lpf=... reduced=...`).
  - `S08AudioDirectorComponent.h/.cpp`: `TArray<TObjectPtr<UAudioComponent>> WeatherBeds`, методы `ApplyWeatherAudio(...)` (кроссфейд + `SetLowPassFilterEnabled/Frequency` + `-3 dB` на `AmbBeds`) и `TriggerWeatherThunder(...)` (через `DelaySound`).
  - `S08UserSettings.h/.cpp`: поле `UPROPERTY(config) FString WeatherMode = TEXT("auto");` (`auto | clear | off`), консольная настройка `s08.Settings weather=auto|clear|off`, автоматическая подписка через `US08UserSettings::OnChanged` без перезапуска матча.
  - `S08FlowGameModeUmPause.cpp` + `UI/UmScreenPause.*`: 1 строка-переключатель «Погода на доске: Авто / Ясно / Выкл» в настройках (`EUmPauseTab::Graphics` или `Game`), плюс поддержка `-S08PauseDrive=weather.off`.
  - `S08LiveTune.h/.cpp` + `S08FlowGameModeLiveTune.cpp`: новое действие `ES08LiveAction::Weather` (`{"action":"weather","preset":"thunderstorm","intensity":1.0,"flash":0.0}`) и CLI-флаг `-S08Weather=<preset|auto|off>` для мгновенного переключения погоды в одной сессии UE 5.9 при QA-прогоне всех 29 карт!

#### 3. Мультиплеерная синхронизация (0 правок бэкенда в v1!)
В `S08FlowController.h` оба клиента уже получают идентичные `GameId` и `BoardId`. Выбор погоды в режиме `WeatherMode = auto` вычисляется детерминированно:
```cpp
const uint32 Seed = FCrc::StrCrc32(*(GameId + TEXT("|") + MapSlug));
FRandomStream Rng(static_cast<int32>(Seed));
```
Оба игрока видят **одну и ту же погоду**, и даже расписание порывов/молний детерминировано от этого сида. При этом если у одного игрока выставлен `WeatherMode = off` или `bReducedMotion = true`, локальная настройка доступности безопасно отключает/смягчает эффекты только на его клиенте без рассинхронизации геймплея.

#### 4. Опциональная драматургия матча (Phase W3)
В `AS08FlowGameMode` уже отслеживается `AudioLowHpDone` (финальная фаза матча / «Final Stand»). В режиме `auto` можно плавно усиливать текущую погоду на `+20%` интенсивности при переходе в финальную фазу (например, `light_rain → thunderstorm` на штормовых картах или `snowfall → blizzard` на зимних) с плавным переходом `6.0 s` — это усиливает кульминацию партии, оставаясь полностью в рамках порогов читаемости.

---

## 6. Поэтапная дорожная карта реализации (5 фаз, ~9–12 дней)

| Фаза | Срок | Ключевые артефакты и задачи | Критерий приёмки (Definition of Done) |
|---|---|---|---|
| **Phase W0: Сбор и нормализация библиотек** | 1–2 дня | 1) Экстракция отобранных текстур (`T_Clouds`, `M_Snow`, 6 видов `T_Leaf_*`, `T_Noise_Stormy`, `T_WaterSplash2`) из `Particles_Wind_Control_System` и `WaterMaterials` в `/Game/EnvKit/FX/Weather/Textures/`.<br>2) Загрузка **Epic `Niagara Examples Pack` (Fab Free)** в локальную песочницу (не в cook), отбор модулей молнии/тумана.<br>3) Отбор ~16–20 WAV из **Sonniss GDC** + **Freesound CC0** (+ 2–3 аномалии через **SYNTX/stiva.ai** при необходимости).<br>4) Написание `tools/audio/weather_audio_build.py` (нарезка бесшовных 18–24 s лупов, нормализация `-38 LUFS` беды / `-24 LUFS` споты, импорт через `ue_import_audio.py`, генерация `S08WeatherAudioBankData.inl`).<br>5) Запись всех источников и лицензий в `tools/audio/ledger.py` и `unreal/Unmatched/Licenses/THIRD_PARTY_NOTICES.txt`. | Все `SW_WTH_*` прогружаются в UE 5.9 (`ue_verify_audio.py` = 0 ошибок), `-38.0 ± 0.5 LUFS` для бедов, seam `<= 0.5 dB`, 0 лицензионных долгов. |
| **Phase W1: Niagara-библиотека, шейдер Graph 5 и MetaSounds** | 2–3 дня | 1) Расширение `M_ConceptPaste` до Graph 5 (`WeatherTint`, `WeatherFlash`, `WeatherWetness`) в [ue_concept_material.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/art/concept_paste/ue_concept_material.py) + прогон `--check` и пересборка материала в `UnrealEditor-Cmd`.<br>2) Скрипт `tools/art/diorama/ue_build_weather_vfx.py` для автоматической генерации 8 CPU Niagara-систем `/Game/EnvKit/FX/Weather/NS_Weather_*` через `US08EnvFxAuthoringLibrary::TuneNiagaraSystem`.<br>3) *(Опционально W1b)* Включение `Metasound` в `Unmatched.uproject` и сборка `MS_Weather_WindBed` + `MS_Weather_RainBlend`. | `ue_concept_material.py --check` PASS; `DescribeNiagaraSystem` подтверждает для всех 8 систем `CPUSim`, `bDeterminism=true`, `0` light renderers, `NET_UM_Board`; при `clear` визуальная разница с Graph 4 = `0.000` (попиксельно идентично). |
| **Phase W2: C++ ядро и конфиг 29 карт** | 3–4 дня | 1) `S08Weather.h/.cpp` (`FS08WeatherProfiles`, `FS08WeatherController`, `FS08WeatherRuntime`) + `S08WeatherTests.cpp`.<br>2) Авторский конфиг `Config/ArtBoards/S08WeatherProfiles.json` для всех 29 карт по матрице §4 + добавление в `Unmatched.Build.cs`.<br>3) Интеграция в `AS08BoardActor` (свет, туман, `MapPlaneMaterial`, `ConceptRuntime.SheetMid`, `NS_Weather_*`, особая ветка `sarpedon` `lit3d`).<br>4) Интеграция в `US08AudioDirectorComponent` (`WeatherBeds`, `SetLowPassFilterEnabled/Frequency`, `-3 dB` ducking, `DelaySound` для грома).<br>5) CLI `-S08Weather=` и `ES08LiveAction::Weather` в `S08LiveTune`. | Компиляция `UnmatchedEditor` без ошибок/варнингов; все автотесты `Unmatched.S08.Weather.*` PASS; ручная проверка 5 репрезентативных карт (`marmoreal`, `sarpedon`, `baskerville-manor`, `sanctum-sanctorum`, `naglfar`, `mcminnville-or`) через LiveTune. |
| **Phase W3: Настройки, UI, доступность и мультиплеер** | 1–2 дня | 1) `US08UserSettings::WeatherMode` (`auto|clear|off`) + `s08.Settings weather=...`.<br>2) Переключатель «Погода на доске» в `UUmScreenPause` (`S08FlowGameModeUmPause.cpp`) + локализация RU/EN.<br>3) Субтитры `UI-ACC-016` (`bDescribeSounds`) для погодных переходов и грома.<br>4) Детерминированный сид `GameId + MapSlug` в `AS08FlowGameMode` + плавное усиление в фазе `Final Stand`. | `-S08PauseDrive` подтверждает переключение погоды на лету без рестарта; два клиента с одним `GameId` показывают идентичный пресет; при `bReducedMotion=1` вспышки молнии строго `0`. |
| **Phase W4: Полный UE 5.9 QA-прогон 29 карт и приёмка** | 2 дня | 1) Расширение [run_full_29_qa_sweep.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/art/diorama/run_full_29_qa_sweep.py) флагом `--weather-matrix` (для каждой карты: `clear` vs `defaultPreset` vs экстремальный допустимый пресет + замер `audioqa` WAV + тест `ReducedMotion`).<br>2) Сборка контакт-листов и вкладки «Погода» в веб-галерее 29 карт.<br>3) Адверсариальный визуальный и аудиальный аудит, точечная полировка параметров в `S08WeatherProfiles.json`, интеграция в `fix/admin-panel`. | **29/29 PASS**: `dE76 >= 23.0`, `sur/map <= 0.78`, `mapClipPct <= 0.5%`, `ringDL50` PASS, WAV true peak `<= -1.0 dBTP`, `-20 ± 2 LUFS-I`, `0` ошибок в `ue5-engine.log`, `<= 1.5 ms` GPU дельта при 60 FPS. |

---

## 7. Риски и меры митигации

| Риск | Вероятность / влияние | Конкретная митигация |
|---|---|---|
| **Разъезд освещения unlit `ConceptPaste` и 3D-доски** | Высокая / Критическая | Единый расчёт в `FS08WeatherController`: `WeatherTint` и `WeatherFlash` на `ConceptRuntime.SheetMid` связаны линейной калибровочной таблицей с `DirectionalLight` / `SkyLight` / `MapPlaneMaterial`; автоматическая проверка `sur/map <= 0.78` в Phase W4. |
| **Потеря читаемости кругов зон под дождём/туманом** | Средняя / Критическая | Схема «75% периметр / 25% тонкий высотный купол (`alpha <= 0.22`)», `Fog.StartDistance >= 2400 uu` (за пределами доски), сохранение `MaskInverseTint` на `M_MapBoard`, автоматический gate `minAdjZoneDE76 >= 23.0`. |
| **Фоточувствительность от вспышек молнии** | Средняя / Критическая | Жёсткие аппаратные лимиты в C++: cooldown `>= 12 s`, плавная рампа `<= 180 ms`, пик `<= +0.35 EV`, фиксированный `AutoExposure`, и **полное отключение** при `bReducedMotion = true` или `WeatherMode = clear/off`. |
| **Перегруз аудио-микса и клиппинг (`AU-S5`)** | Средняя / Высокая | Беды погоды мастерятся на `-38.0 LUFS-I`, базовые `AmbBeds` получают `-3 dB` ducking при активной погоде, работает `1/sqrt(N)` и мастер-лимитер `FS08PeakLimiter` (`-1.5 dBFS`); проверка реального WAV через `audioqa`. |
| **Осадки внутри крытых интерьеров** | Высокая (если не учесть) / Высокая | Явное поле `enclosure` (`outdoor`, `semi_open`, `indoor_windowed`, `underground`) + валидация в `S08WeatherTests.cpp` (запрет купольных эмиттеров над доской для `indoor_windowed` и `underground`) + `LPF 1100–1450 Hz`. |
| **Поломка `sarpedon` (`lit3d`) или `T2-LG` карт** | Средняя / Средняя | `sarpedon` пропускает ветку `ConceptPaste` и модулирует реальные 3D-материалы моря/света; `mcminnville-or` и `point-pleasant` берут реальный `ActiveProfile.FrameHalf` (`569.67 × 401.00 uu`) для расчёта кольца осадков. |
| **Нарушение детерминизма `-Bench` и раздувание `.pak`** | Средняя / Средняя | В `-Bench` без явного `-S08Weather=` погода заморожена на `clear`; в cook попадают ТОЛЬКО скопированные текстуры в `/Game/EnvKit/FX/Weather/` и `SW_WTH_*` в `/Game/Audio/Weather/` (`< 25 MB` в pak, не тащим целиком `Particles_Wind_Control_System` и `WaterMaterials`). |
| **Просадка FPS на средних GPU / iGPU** | Низкая / Высокая | Строгий потолок `<= 220` доп. CPU-частиц, `0` динамических источников света, `0` volumetric fog / GPU Niagara Fluids, привязка к `NET_UM_Board` (автоматическое масштабирование при `EffectsQuality = Low/Medium` из `UUmScreenPause`). |

---

## 8. Чеклист быстрого старта (Phase W0)

1. Зафиксировать список 10 текстур для извлечения из `Content/Particles_Wind_Control_System/Textures/` и `Content/WaterMaterials/Textures/` → копировать в `/Game/EnvKit/FX/Weather/Textures/`.
2. Скачать бесплатный **Epic `Niagara Examples Pack`** (Fab) и **Sonniss GDC Free Audio Bundle** + `CC0` клипы дождя по стеклу/крыше (завести строки в [tools/audio/ledger.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/audio/ledger.py)).
3. Собрать `tools/audio/weather_audio_build.py` по шаблону [tools/audio/diorama_audio_build.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/audio/diorama_audio_build.py) и прогнать импорт ~18–24 `SW_WTH_*` SoundWave.
4. Обновить [tools/art/concept_paste/ue_concept_material.py](file:///c:/Users/ren/WebstormProjects/unmached/unmached/tools/art/concept_paste/ue_concept_material.py) до Graph 5 (`WeatherTint`, `WeatherFlash`, `WeatherWetness`) и проверить `--check`.
5. После этого перейти к параллельной сборке `NS_Weather_*` (Phase W1) и C++ `FS08WeatherController` (Phase W2).
