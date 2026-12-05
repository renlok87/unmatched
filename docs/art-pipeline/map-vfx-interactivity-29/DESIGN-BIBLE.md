# Библия VFX, анимаций и интерактивного окружения всех 29 карт Unmatched (UE 5.9) — v2.1

> **Статус:** **`v2.1 — Все замечания Iter-06 закрыты (15 цветоаутентичных всплесков, попиксельная доводка ориентиров, баланс mov4%)`**.
> **Машиночитаемый SSOT:** [`map-vfx-specs.json`](./map-vfx-specs.json) · **Отчёт аудита:** [`DESIGN-REVIEW.md`](./DESIGN-REVIEW.md)

## 1. Художественное видение и 4 слоя оживления диорамы

Каждая из **29 официальных карт Unmatched** получает живой атмосферный VFX, синхронные световые/шейдерные микро-анимации, 4 кликабельных интерактивных хотспота в духе Hearthstone и полноценный 29/29 звуковой ландшафт при строгом сохранении **100% читаемости игрового поля**:

1. **Слой 1 — Многослойный атмосферный Niagara VFX (`12` систем в `/Game/EnvKit/FX/Diorama/`):** **143** эмиттеров на 28 concept-paste картах (на `sarpedon` в режиме `lit3d` сохраняется эталонный ручной набор `sarpedon.scene.layout.json` без дублирования!). Все доноры проверены: никаких листьев в дожде, никаких полумесяцев на НЛО, мягкие радиальные спрайты с честным `User.Color`, HDR зажат `<= 2.0`, южный край `0.75×`.
2. **Слой 2 — Шейдерные микро-анимации (`MI_ConceptPaste_Anim` + `US08ConceptPasteAnimComponent`):** ветер `G = 0.0` на всех 16 архитектурных картах, живой ветер листвы на 13 природных картах, живая вода на 11 водных картах, синхронные световые импульсы через `US08ConceptPasteAnimComponent::TriggerLightPulse`.
3. **Слой 3 — Интерактивные хотспоты (`C++ S08DioramaHotspots`):** **116 попиксельно выверенных хотспотов** (4 на каждую из 29 карт), **63** точно привязаны к активным лампам в радиусе `<= 180 UU`, **15** цепных комбо между двумя объектами, **59** реагируют на бой. Все 116 кругов математически гарантированно **не касаются 3D-рамы** (`dist_to_frame >= R + 8 UU`).
4. **Слой 4 — Полный звук 29/29 карт:** развязаны `S08Ambience::MapKeyOf` и `S08Ambience::MusicKeyOf`, добавлено **31 интерактивных банков `DIO-*`** (62 WAV), **10 бесшовных стерео-подушек `AMB-DIORAMA-*`**, `GainMul = 0.28` для всех фоновых `DIO-*` спотов и фикс выгрузки кэша `/Audio/Amb/` + `/Audio/Diorama/`.

## 2. Неприкосновенные гейты читаемости, клик-безопасности и производительности

| Метрика / Инвариант | Жёсткий порог | Способ контроля |
|---|---|---|
| Читаемость поля (`sur/map` luma) | `<= 0.78` | Автозамер `metrics.json` + ambient HDR `<= 2.0` |
| Контраст границы (`D4edge`) | `>= 1.15` | Автозамер `metrics.json` в UE 5.9 |
| Цветовая дистанция фишек (`ΔE76`) | `>= 23` | Автозамер `metrics.json` в UE 5.9 |
| Засветы на поле (`D3`, `mapClipPct`) | `<= 0.5%`, `0%` | Автозамер `metrics.json` в UE 5.9 |
| Клиренс клик-зоны до 3D-рамы | `dist_to_frame >= R + 8 UU` | Валидатор `author_design_bible.py` + C++ отсекатель `|X|<=fhx+8 && |Y|<=fhy+8` |
| Бюджет точечных ламп | `<= 6` на карту | `TriggerLightPulse` усиливает только существующую лампу (`<= 1.6x`) |
| Точность привязки ламп | `dist2D(hotspot, activeLight) <= 180 UU` | Автопривязка по `lit3d.lights` / `conceptPaste.lights` |
| Колебания архитектуры (`G` wind) | `0.0` на 16 каменных/городских картах | Контракт шейдера + temporal diff heatmap |
| `reducedMotion` | Ambient `off/freeze`, 0 вспышек света, 0 авто-боя | `S08IconMotion::IsReducedMotion()` в C++ |

## 3. Архитектурный контракт C++ (`S08DioramaHotspots`, `S08ConceptPaste`, `S08Ambience`, `Unmatched.Build.cs`)

1. **Хранилище и UFS-упаковка (`Unmatched.Build.cs`):**
   - Конфиги хотспотов лежат в `unreal/Unmatched/Config/ArtBoards/DioramaHotspots/<slug>.hotspots.json` (схема `unmatched.diorama-hotspots/1`).
   - В `Unmatched.Build.cs` добавляется `RuntimeDependencies.Add("$(ProjectDir)/Config/ArtBoards/DioramaHotspots/*.json", StagedFileType.UFS);`.
2. **Двухступенчатый тайминг Hearthstone-кликов и комбо (`S08DioramaHotspots.h/.cpp`):**
   - `tapDebounceS = 0.45f`: быстрые клики 1→2→3 свободно регистрируются с нарастанием масштаба (`0.85× → 1.05× → 1.45×`)!
   - `comboCooldownS = 4.5f`: после срабатывания пасхалки 3-го касания (в окне `10.0s`) объект уходит в короткую перезарядку.
   - Поддержка `pulseLightIds[]`, `combo.pulseLightIds[]` (волна света по сцене!), `combo.secondarySfxBankId` + `secondaryDelayMs` (двухтактные аудио-гэги) и `combo.chainHotspotId` (цепная реакция на второй хотспот с задержкой `260ms`).
   - Глобальный лимит активных всплесков: `<= 4` одновременно на карту (для `-BenchHotspot=all` — ровно 4).
3. **Приоритет ввода (`S08FlowGameModeDraftInput.cpp`):**
   - Обработка хотспота срабатывает строго на `bLeftUp`, когда `!bCursorOverHud && !HasModalInput() && !ArtView.IsValid() && Cell.X < 0 && HitFighterId.IsEmpty() && !Result.bHandled`.
   - **Жёсткий прямоугольник отсечения рамы:** если проекция луча на `Z=0` попадает в `|X| <= FrameHalf.X + 8.0 && |Y| <= FrameHalf.Y + 8.0`, клик игнорируется (никогда не сработает при промахе по крайней клетке!).
   - Клик по диораме работает и **во время хода соперника**, не сбрасывает выбранного бойца и не проигрывает `UI-REJECT`.
   - Мягкий hover-отклик: при наведении курсора вне поля на хотспот — лёгкий `+8%` импульс привязанной лампы и курсор-рука (если нет активного модального выбора).
4. **Световой импульс без конфликта с тиком (`US08ConceptPasteAnimComponent` + `AS08BoardActor`):**
   - В `US08ConceptPasteAnimComponent` регистрируются ВСЕ лампы активного режима (`paste` и `lit3d`, включая немерцающие `FlickerAmp == 0`) с их `BaseIntensity` и `LightId`.
   - Новый метод `TriggerLightPulse(const FString& LightId, float BoostMul, float DurationS)` (вызываемый через `AS08BoardActor::TriggerDioramaLightPulse(...)`) применяет плавную огибающую (`0.08s` атака + `0.57s` спад), жёстко клампит `<= BaseIntensity * 1.6f` и синхронно передаёт тот же множитель в `LanternFlicker_i` на `PasteMids`!
5. **Реактивность на бой (`NotifyCombatImpact`):**
   - Тяжёлый удар (`Damage >= 3`): мягкий отклик `0.7×` ближайшего `combatReactive`-хотспота (без комбо-звука, тихий акцент `0.35×` gain).
   - Нокаут бойца (`bLethal`): драматичный `1.1×` отклик до 2 `combatReactive`-хотспотов с задержкой `350ms` (после пика `CMB-HIT-LETHAL`).
   - При `S08IconMotion::IsReducedMotion() == true`: **0 световых вспышек**, **0 авто-реакций на бой**, на ручной клик — мягкий SFX и сдержанный немигающий всплеск `0.5×`.
6. **Детерминированная верификация (`-BenchHotspot=<id|all>`):**
   - В `S08FlowGameModeBench.cpp` после `SyncBoardFromApplied()` спавнит все 4 всплеска карты с фиксированным `SetRandomSeedOffset(FCrc::StrCrc32(*Hotspot.Id))`, прогоняет ровно `AdvanceSimulation(11, 1.0f / 30.0f)` (`0.367s`) и **морозит строго через `SetCustomTimeDilation(0.0f)`** (безопасно для cooked PSO precaching, как в `S08EnvLayout.cpp:1471-1480`!), плюс применяет статический пик света `+35%`.
7. **Аудио и музыка 29/29 карт (`S08Ambience`, `S08FlowGameModeAudio`, `S08AudioDirectorComponent`):**
   - `S08Ambience::MapKeyOf` распознаёт все 29 карт; отдельный `S08Ambience::MusicKeyOf(MapKey)` маршрутизирует музыку на одну из 5 оркестровых тем `MUS-MAP-*`.
   - `FS08AmbSpot::GainMul` (`0.28f` для `DIO-*`, `1.0f` для `AMB-*`) гарантирует чистый фоновый микс `-38 LUFS-I`.
   - `IsPerMatchAudioAssetPath` в `S08AudioDirectorComponent.cpp` обновляется на `/Audio/Amb/` и `/Audio/Diorama/`.
8. **Расширение `S08EnvFxAuthoring.cpp`:**
   - Добавить поддержку `spriteAlignment` (`unaligned` | `velocity`) и `nonUniformSpriteSize` в `TuneNiagaraSystem`, чтобы дождь `NS_Diorama_RainStreaks` и электроискры `NS_Diorama_ElectricArc` вытягивались строго вдоль вектора скорости.

## 4. Палитра новых Niagara VFX систем (`/Game/EnvKit/FX/Diorama/`)

### Атмосферные системы (12)
| Система | Донор | Материал / Выравнивание | Роль | Частиц |
|---|---|---|---|---:|
| `NS_Diorama_RainStreaks` | `NS_Env_Fireflies` | `MI_Diorama_RainStreak` (`velocity`) | Fine velocity-aligned diagonal rain drizzle / storm streaks (soft rain streak MI, zero leaf sprites) | ~42 |
| `NS_Diorama_SnowFlurries` | `NS_Env_Fireflies` | `MI_Diorama_SoftGlow` (`unaligned`) | Soft drifting crystalline snow flurries (replaces inappropriate sakura petals on winter maps) | ~38 |
| `NS_Diorama_ChimneySmoke` | `NS_Env_Fireflies` | `MI_Diorama_SoftSmoke` (`unaligned`) | Slow rising translucent charcoal/warm chimney smoke plume (with exposed User.Color & low alpha) | ~24 |
| `NS_Diorama_FallingLeaves` | `NS_leaf` | `donor-native` (`unaligned`) | Gentle woodland/autumn falling leaves drifting through forest canopies | ~22 |
| `NS_Diorama_SakuraPetals` | `NS_Env_CherryPetals` | `MI_Diorama_SakuraPetal` (`unaligned`) | Lush pink cherry blossom petals swirling slowly around Marmoreal & Azuchi Castle (neutral blush MI_Diorama_SakuraPetal) | ~30 |
| `NS_Diorama_ArcaneSparks` | `NS_Env_Fireflies` | `MI_Diorama_SoftGlow` (`unaligned`) | Mystical floating golden/emerald/violet arcane motes (soft radial glow, no cartoon stars) | ~24 |
| `NS_Diorama_ElectricArc` | `NS_Env_Fireflies` | `MI_Diorama_SparkStreak` (`velocity`) | Crisp intermittent high-voltage fence / turbine / neon spark bursts | ~20 |
| `NS_Diorama_EmberRise` | `NS_Env_FireEmbers` | `donor-native` (`unaligned`) | Warm rising hearth / brazier / torch / forge ember motes | ~26 |
| `NS_Diorama_WaterSpray` | `NS_Env_FallsSpray` | `donor-native` (`unaligned`) | Subtle mist & spray droplets over canals, rivers, fountains, and harbor docks | ~26 |
| `NS_Diorama_SteamVent` | `NS_Env_Fireflies` | `MI_Diorama_SoftSmoke` (`unaligned`) | Light rising cool-white steam wisps from urban grates, turbines, and vents (exposed User.Color!) | ~24 |
| `NS_Diorama_SunDustMotes` | `NS_Env_Fireflies` | `MI_Diorama_SoftGlow` (`unaligned`) | Delicate drifting golden dust / pollen / firefly motes (honors User.Color, soft radial alpha!) | ~18 |
| `NS_Diorama_AlienSpores` | `NS_Env_Fireflies` | `MI_Diorama_SoftGlow` (`unaligned`) | Eerie hovering emerald/crimson/spectral glow spores (soft radial orb — ZERO cartoon moons!) | ~22 |

### Одноразовые интерактивные всплески (15 — все от Engine `DirectionalBurst` `LoopBehavior=Once`)
| Система | Спрайт-материал | Роль | Длительность |
|---|---|---|---:|
| `NS_Burst_SparkFlare` | `MI_Diorama_SparkStreak` | One-shot click burst: warm upward hearth/torch/lantern ember shower | 1.6s |
| `NS_Burst_ElectricZap` | `MI_Diorama_SparkStreak` | One-shot click burst: snappy high-voltage radial cyan electric arc sparks | 1.2s |
| `NS_Burst_WaterSplash` | `MI_Diorama_SoftGlow` | One-shot click burst: fountain/canal/river upward droplet splash crown | 1.4s |
| `NS_Burst_SmokePuff` | `MI_Diorama_SoftSmoke` | One-shot click burst: airy rising chimney smoke puff / pressurized steam plume | 1.9s |
| `NS_Burst_LeafFlurry` | `MI_Diorama_LeafPetal` | One-shot click burst: startled green woodland/tropical canopy leaves & feathers | 1.8s |
| `NS_Burst_ArcanePulse` | `MI_Diorama_SoftGlow` | One-shot click burst: expanding violet mystic artifact halo (Sanctum Sanctorum) | 1.6s |
| `NS_Burst_GoldGlint` | `MI_Diorama_SoftGlow_Add` | One-shot click burst: crisp additive golden treasure / marble / festive sparkle spray | 1.5s |
| `NS_Burst_UfoBeam` | `MI_Diorama_SoftGlow_Add` | One-shot click burst: vivid emerald UFO tractor beam pulse (strictly McMinnville, OR) | 1.8s |
| `NS_Burst_SakuraGust` | `MI_Diorama_SakuraPetal` | One-shot click burst: airy pink cherry-blossom sakura petal swirl (Marmoreal & Azuchi Castle) | 1.8s |
| `NS_Burst_FrostMist` | `MI_Diorama_SoftGlow_Add` | One-shot click burst: icy cyan-blue spectral frost mist / Aard pulse / glacier spray | 1.7s |
| `NS_Burst_GoldPulse` | `MI_Diorama_SoftGlow_Add` | One-shot click burst: radiant warm golden temple/portal/sunlit aura pulse | 1.6s |
| `NS_Burst_CrimsonOmen` | `MI_Diorama_SoftGlow_Add` | One-shot click burst: ominous ruby-crimson supernatural flare (Mothman & Hellmouth) | 1.7s |
| `NS_Burst_CrimsonZap` | `MI_Diorama_SparkStreak` | One-shot click burst: fiery crimson-red neon spark discharge (Hell's Kitchen & Point Pleasant Diner) | 1.2s |
| `NS_Burst_EmeraldRune` | `MI_Diorama_SoftGlow_Add` | One-shot click burst: enchanted woodland emerald rune shimmer (Fayrlund Forest) | 1.6s |
| `NS_Burst_MagentaGlint` | `MI_Diorama_SoftGlow_Add` | One-shot click burst: electric 90s club magenta-pink neon sparkle burst (The Bronze) | 1.5s |

## 5. Каталог новых SFX (`31` банков × 2 = `62` WAV) и эмбиент-подушек (`10`)

| Bank ID | Описание | Целевой LUFS |
|---|---|---:|
| `DIO-TORCH-FLARE` | Warm whoosh & crackling resin flame flare | -23 LUFS |
| `DIO-LANTERN-CLINK` | Brass/glass lantern tap & gentle flame flutter | -24 LUFS |
| `DIO-CHIMNEY-PUFF` | Soft smoky bellows puff & soot draft | -24 LUFS |
| `DIO-WATER-SPLASH` | Clean stone/oar water plop & soft ripple | -24 LUFS |
| `DIO-BELL-TOLL` | Distant resonant bronze bell / clock chime | -24 LUFS |
| `DIO-ELECTRIC-ZAP` | Crisp high-voltage fence arc & capacitor snap | -22 LUFS |
| `DIO-ARCANE-CHIME` | Crystalline harmonic mystic chime & shimmer tail | -23 LUFS |
| `DIO-WOOD-CREAK` | Old timber staircase / ship deck / shutter creak | -24 LUFS |
| `DIO-BIRD-FLUTTER` | Startled woodland bird / crow / pigeon wing flurry | -24 LUFS |
| `DIO-LEAF-GUST` | Breezy sakura petal / foliage canopy swoosh | -25 LUFS |
| `DIO-SNOW-CRUNCH` | Crisp glacial snowdrift crunch & arctic wind whisp | -24 LUFS |
| `DIO-GOLD-CLINK` | Metallic gold coins / nugget pan / treasure clink | -23 LUFS |
| `DIO-STEAM-HISS` | Pressurized urban grate / pipe / turbine steam hiss | -24 LUFS |
| `DIO-NEON-BUZZ` | Flickering glass neon transformer hum & pop | -24 LUFS |
| `DIO-UFO-HUM` | Retro sci-fi theremin warble & low saucer pulse | -23 LUFS |
| `DIO-DINO-RUMBLE` | Low distant prehistoric tremor / subterranean sub-rumble | -22 LUFS |
| `DIO-GONG-SOFT` | Muted Japanese/temple bronze gong resonance | -24 LUFS |
| `DIO-SHIP-BELL` | Nautical brass ship bell & rigging knock | -24 LUFS |
| `DIO-TARGET-THWACK` | Archery arrow thud into straw bullseye target | -23 LUFS |
| `DIO-LUTE-CHORD` | Warm Elizabethan/Venetian lute chord strum | -24 LUFS |
| `DIO-TURBINE-WHINE` | Helicarrier VTOL jet rotor spool-up pulse | -23 LUFS |
| `DIO-SLEIGH-BELLS` | Bright festive brass sleigh bells jingle (Santa exclusive) | -24 LUFS |
| `DIO-SCHOOL-BELL` | Classic Sunnydale metallic hallway bell ring | -24 LUFS |
| `DIO-CLUB-SYNTH` | 90s alternative club guitar/bass chord swell | -24 LUFS |
| `DIO-ICE-CRACK` | Deep fjord glacier ice fracture & crystalline ping | -23 LUFS |
| `DIO-MOTH-FLUTTER` | Eerie dark leathery wing flutter & static click (Point Pleasant exclusive) | -24 LUFS |
| `DIO-CAR-HORN-SHORT` | Wet metallic Explorer/pickup horn chirp & radio click | -24 LUFS |
| `DIO-KLAXON-BEEP` | Submerged prison Raft / bunker security sonar ping | -24 LUFS |
| `DIO-WAR-HORN` | Low resonant Nordic Viking war horn (Heorot exclusive) | -23 LUFS |
| `DIO-WOLF-HOWL` | Distant cold mountain wolf howl (Yukon / Kaer Morhen) | -24 LUFS |
| `DIO-FAIR-CHIME` | Warm summer boardwalk / Ferris wheel carousel bell chime (Navy Pier) | -24 LUFS |

| Ambience Bed ID | Описание | Длительность |
|---|---|---:|
| `AMB-DIORAMA-WINTER` | Howling arctic/mountain wind & crisp snow frost bed | 18s |
| `AMB-DIORAMA-CAVERN` | Deep subterranean echo chamber & slow stone water drips | 18s |
| `AMB-DIORAMA-JUNGLE` | Tropical nocturnal rainstorm & dense Jurassic insects/frogs | 18s |
| `AMB-DIORAMA-SCIFI` | Low-frequency metallic hull hum, turbine air & radar ambience | 18s |
| `AMB-DIORAMA-URBAN` | Distant rainy NYC/city nocturnal street hush & neon buzz | 18s |
| `AMB-DIORAMA-ARCANE` | Warm hushed library hall with subtle ethereal resonant shimmer | 18s |
| `AMB-DIORAMA-TAVERN` | Cozy hearth crackle, distant timber hall warmth & soft murmur | 18s |
| `AMB-DIORAMA-HARBOR` | Gentle canal/lake lapping waves against stone quays & wooden hulls | 18s |
| `AMB-DIORAMA-RURAL` | Midnight countryside crickets, pine breeze & eerie radio static hush | 18s |
| `AMB-DIORAMA-CLUB` | Muffled low-pass 90s warehouse bass pulse & warm indoor reverb | 18s |

## 6. Детальные паспорта всех 29 карт Unmatched (v2.1 — попиксельно выверены)

### 01. `marmoreal` — Marmoreal (Battle of Legends vol. 1) (Gold Anchor)
- **Атмосфера:** Лунный мраморный дворец в цветущей сакуре: живые лепестки, тёплые каменные фонари и золотое сияние портальной лестницы.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `6/6` · Ветер: `Только листва` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-MARMOREAL-L1/L2` · подушки: `AMB-MARMOREAL-BED` · споты: `AMB-MARMOREAL-GUST` (×1.0), `AMB-MARMOREAL-PETALS` (×1.0), `AMB-MARMOREAL-LANTERN` (×1.0), `AMB-MARMOREAL-BIRD` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SakuraPetals` @ `(-655, -185, 55)`, `NS_Diorama_SakuraPetals` @ `(655, -185, 55)`, `NS_Diorama_SunDustMotes` @ `(-640, 55, 42)`, `NS_Diorama_SunDustMotes` @ `(640, 55, 42)`, `NS_Diorama_ArcaneSparks` @ `(0, -395, 40)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Портальная арка** (`hs-marm-portal`) | Центральная золотая арка и мраморная лестница (север) | `(0, -395, 30)` R=68 | `0.50, 0.12` | `NS_Burst_GoldPulse` + `DIO-ARCANE-CHIME` + 💡`portal-glow` | ⚡ Да | Три касания пробуждают золотую волну света по всем фонарям Мармореали |
| **Западный фонарь** (`hs-marm-lantern-w`) | Тёплый каменный фонарь среди сакуры у западного края | `(-655, 55, 45)` R=65 | `0.04, 0.52` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` + 💡`lantern-w` | — | Вспышка западного фонаря перекидывает искру прямо на восточный фонарь! → 🔗`hs-marm-lantern-e` |
| **Восточный фонарь** (`hs-marm-lantern-e`) | Тёплый каменный фонарь среди сакуры у восточного края | `(655, 55, 45)` R=65 | `0.96, 0.52` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` + 💡`lantern-e` | ⚡ Да | Ответное сияние фонаря будит ночную сову над дворцом + ⏱`DIO-BIRD-FLUTTER` |
| **Крона сакуры** (`hs-marm-sakura-nw`) | Цветущая крона сакуры у северо-западной балюстрады | `(-650, -185, 55)` R=70 | `0.07, 0.28` | `NS_Burst_SakuraGust` + `DIO-LEAF-GUST` | — | Порыв ветра закручивает праздничный вихрь розовых лепестков + ⏱`AMB-MARMOREAL-PETALS` |

### 02. `sarpedon` — Sarpedon (Battle of Legends vol. 1) (Gold Anchor)
- **Атмосфера:** Греческий скалистый остров-крепость в ночном море (lit3d): эталонные 4-слойные костры форта и жаровни, южный каскад водопада и пиратский галеон.
- **Режим / Геометрия:** `lit3d` · Рама `±470 × ±313 UU` · Свет `6/6` · Ветер: `Только листва` · Вода: `ocean`
- **Музыка и Эмбиент:** тема `MUS-MAP-SARPEDON-L1/L2` · подушки: `AMB-SARPEDON-BED`, `AMB-SARPEDON-FALLS`, `AMB-SARPEDON-FIRE-FORT`, `AMB-SARPEDON-FIRE-BRAZIER`, `AMB-SARPEDON-BANNER` · споты: `AMB-SARPEDON-RIGGING` (×1.0), `AMB-SARPEDON-GULLS` (×1.0), `AMB-SARPEDON-CHAIN` (×1.0)
- **Слой 1 — Атмосферный VFX:** Эталонный ручной `sarpedon.scene.layout.json` (`lit3d`, 20+ FX сохранены без дублей)
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Костёр крепости** (`hs-sarp-fortfire`) | Пылающий сигнальный костёр у северо-западного форта (fire-fort-core) | `(-490, -425, 20)` R=72 | `0.20, 0.11` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`fire-fort` | ⚡ Да | Сигнальный огонь форта взметает сноп углей и подаёт сигнал кормовому фонарю галеона! → 🔗`hs-sarp-ship-bell` + ⏱`DIO-TORCH-FLARE` |
| **Южный водопад** (`hs-sarp-waterfall`) | Бурный водопадный каскад у южной скалы острова (scene-cascade) | `(-115, 395, 5)` R=64 | `0.41, 0.93` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Мощный всплеск каскада окатывает скалы и спугивает морских чаек + ⏱`DIO-BIRD-FLUTTER` |
| **Кормовой фонарь галеона** (`hs-sarp-ship-bell`) | Светящийся кормовой фонарь пиратского корабля справа внизу (lantern-deck-se) | `(650, 165, 40)` R=68 | `0.97, 0.64` | `NS_Burst_SparkFlare` + `DIO-SHIP-BELL` + 💡`lantern-deck-se` | ⚡ Да | Корабельный колокол отбивает склянки под скрип снастей галеона |
| **Носовая палуба галеона** (`hs-sarp-bow-deck`) | Носовая часть пиратского галеона и якорная цепь справа сверху (выше борта) | `(565, -185, 130)` R=64 | `0.88, 0.23` | `NS_Burst_SmokePuff` + `AMB-SARPEDON-CHAIN` | — | Якорная цепь с грохотом натягивается под звон корабельного колокола |

### 03. `baskerville-manor` — Baskerville Manor (Wave 1)
- **Атмосфера:** Готическое поместье Дартмура в грозовую полночь: треск камина холла, дождь в саду у статуи Баскервильского пса, пыль библиотеки и гроза.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `3/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-BASKERVILLEMANOR-L1/L2` · подушки: `AMB-BASKERVILLEMANOR-BED`, `AMB-BASKERVILLEMANOR-FIREPLACE` · споты: `AMB-BASKERVILLEMANOR-CREAK` (×1.0), `AMB-BASKERVILLEMANOR-THUNDER` (×1.0), `AMB-BASKERVILLEMANOR-HOUND` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_EmberRise` @ `(-195, -360, 32)`, `NS_Diorama_ChimneySmoke` @ `(-195, -405, 55)`, `NS_Diorama_RainStreaks` @ `(-595, -60, 70)`, `NS_Diorama_RainStreaks` @ `(-585, 130, 70)`, `NS_Diorama_SunDustMotes` @ `(625, -210, 42)`, `NS_Diorama_WaterSpray` @ `(-560, 15, 18)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Камин холла** (`hs-bask-fireplace`) | Пылающий каменный камин в северном крыле особняка (внутри очага) | `(-195, -360, 24)` R=38 | `0.38, 0.16` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-2` | ⚡ Да | Сквозняк раздувает пламя камина под отдалённый раскат грозы |
| **Статуя Баскервильского пса** (`hs-bask-hound`) | Бронзовая статуя гончей в дождливом западном саду поместья | `(-595, 185, 30)` R=68 | `0.07, 0.67` | `NS_Burst_FrostMist` + `AMB-BASKERVILLEMANOR-HOUND` | ⚡ Да | Вспышка молнии озаряет сад под раскат грома и леденящий вой пса! + ⏱`AMB-BASKERVILLEMANOR-HOUND` |
| **Дубовая лестница** (`hs-bask-stairs`) | Скрипучая парадная лестница на северном балконе | `(175, -395, 35)` R=68 | `0.61, 0.12` | `NS_Burst_SmokePuff` + `AMB-BASKERVILLEMANOR-CREAK` | — | Невидимые шаги поднимаются по старым ступеням под бой напольных часов + ⏱`DIO-WOOD-CREAK` |
| **Торшер библиотеки** (`hs-bask-library`) | Книжные стеллажи и светящийся торшер кабинета справа сверху (lantern-1) | `(625, -210, 42)` R=64 | `0.91, 0.27` | `NS_Burst_GoldGlint` + `DIO-LANTERN-CLINK` + 💡`lantern-1` | — | Торшер вспыхивает, приоткрывая тайный механизм книжного шкафа |

### 04. `sherwood-forest` — Sherwood Forest (Wave 1)
- **Атмосфера:** Золотой час в Шервудском лесу: лагерь разбойников с мишенями, древние дубы, падающая листва, золотые светлячки и журчащий ручей.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `2/6` · Ветер: `Только листва` · Вода: `river`
- **Музыка и Эмбиент:** тема `MUS-MAP-SHERWOODFOREST-L1/L2` · подушки: `AMB-SHERWOODFOREST-BED`, `AMB-SHERWOODFOREST-BROOK` · споты: `AMB-SHERWOODFOREST-BIRDS` (×1.0), `AMB-SHERWOODFOREST-RUSTLE` (×1.0), `AMB-SHERWOODFOREST-HORN` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_EmberRise` @ `(45, -385, 32)`, `NS_Diorama_FallingLeaves` @ `(-565, -205, 55)`, `NS_Diorama_FallingLeaves` @ `(595, -90, 55)`, `NS_Diorama_WaterSpray` @ `(-130, 372, 10)`, `NS_Diorama_SunDustMotes` @ `(595, 75, 40)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Мишени лучников** (`hs-sher-targets`) | Соломенные мишени и костёр лагеря Робин Гуда на севере | `(45, -385, 25)` R=64 | `0.53, 0.13` | `NS_Burst_SparkFlare` + `DIO-TARGET-THWACK` + 💡`lantern-1` | ⚡ Да | Точное попадание в яблочко и победный клич рога Робин Гуда! + ⏱`DIO-TARGET-THWACK` |
| **Древний дуб** (`hs-sher-oak`) | Могучий ствол и раскидистая крона Шервудского дуба слева сверху | `(-565, -205, 45)` R=70 | `0.13, 0.27` | `NS_Burst_LeafFlurry` + `DIO-BIRD-FLUTTER` | ⚡ Да | С кроны срывается стайка лесных птиц под переливы Шервуда |
| **Лесной ручей** (`hs-sher-brook`) | Прозрачная бирюзовая вода лесного ручья вдоль южного края | `(-130, 372, 8)` R=50 | `0.40, 0.90` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Всплеск речной форели осыпает берег серебристыми искрами + ⏱`DIO-WATER-SPLASH` |
| **Солнечная поляна** (`hs-sher-glade`) | Мшистые валуны и золотая опушка справа | `(595, 75, 30)` R=68 | `0.92, 0.55` | `NS_Burst_GoldPulse` + `DIO-LEAF-GUST` | — | Золотой рой светлячков взлетает под шорох дубовых листьев |

### 05. `soho` — Soho (Wave 1)
- **Атмосфера:** Туманный викторианский Лондон: моросящий дождь, клубы дыма из печных труб, шипение газовых фонарей и плеск Темзы у причала.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `4/6` · Ветер: `G=0.0 архитектура` · Вода: `river`
- **Музыка и Эмбиент:** тема `MUS-MAP-SOHO-L1/L2` · подушки: `AMB-SOHO-BED`, `AMB-SOHO-GASLAMP` · споты: `AMB-SOHO-CARRIAGE` (×1.0), `AMB-SOHO-CHIME` (×1.0), `AMB-SOHO-FOGHORN` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_RainStreaks` @ `(-575, -120, 75)`, `NS_Diorama_RainStreaks` @ `(580, -100, 75)`, `NS_Diorama_ChimneySmoke` @ `(240, -455, 85)`, `NS_Diorama_SteamVent` @ `(620, 195, 32)`, `NS_Diorama_SunDustMotes` @ `(-508, 15, 38)`, `NS_Diorama_WaterSpray` @ `(155, 385, 10)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Вывеска таверны** (`hs-soho-tavern`) | Тёплая освещённая вывеска и козырёк викторианской таверны на севере (lantern-1) | `(-35, -365, 34)` R=40 | `0.48, 0.14` | `NS_Burst_GoldGlint` + `DIO-CHIMNEY-PUFF` + 💡`lantern-1` | — | Вспышка золотых искр над таверной и торжественный бой Вестминстерских курантов! + ⏱`DIO-CHIMNEY-PUFF` |
| **Фонарь лавки Сохо** (`hs-soho-lamp-w`) | Тёплый уличный фонарь и освещённая витрина у западного фасада | `(-508, 15, 35)` R=30 | `0.15, 0.49` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` | ⚡ Да | Стук дверного молотка в тумане под цокот проезжающего кэба |
| **Восточный газовый фонарь** (`hs-soho-lamp-e`) | Яркий газовый фонарь у правого кирпичного угла (lantern-2/3) | `(625, 210, 35)` R=65 | `0.95, 0.70` | `NS_Burst_SparkFlare` + `DIO-STEAM-HISS` + 💡`lantern-3`,`lantern-2` | ⚡ Да | Газовый рожок вспыхивает искрами с шипением лондонского вентиля |
| **Лодка на Темзе** (`hs-soho-rowboat`) | Деревянная шлюпка, покачивающаяся у южной пристани Темзы | `(155, 385, 8)` R=60 | `0.62, 0.91` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Лодка качается на волне под протяжный гудок баржи в тумане |

### 06. `azuchi-castle` — Azuchi Castle (Sun's Origin) (Wave 2)
- **Атмосфера:** Замок Адзути в сумерках периода Сэнгоку: алые врата Тории, угловые фонари торо, цветущая сакура и эхо храмового гонга.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±271 UU` · Свет `6/6` · Ветер: `Только листва` · Вода: `canal`
- **Музыка и Эмбиент:** тема `MUS-MAP-MARMOREAL-L1/L2` · подушки: `AMB-MARMOREAL-BED` · споты: `AMB-MARMOREAL-GUST` (×1.0), `AMB-MARMOREAL-PETALS` (×1.0), `DIO-GONG-SOFT` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SakuraPetals` @ `(-630, -315, 50)`, `NS_Diorama_SakuraPetals` @ `(630, -315, 50)`, `NS_Diorama_SakuraPetals` @ `(-580, 220, 42)`, `NS_Diorama_EmberRise` @ `(0, -345, 38)`, `NS_Diorama_SunDustMotes` @ `(504, 262, 34)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Врата Тории** (`hs-azu-torii`) | Алые священные врата Тории и экраны сёдзи на севере | `(0, -345, 35)` R=64 | `0.50, 0.15` | `NS_Burst_GoldPulse` + `DIO-GONG-SOFT` + 💡`lantern-1` | ⚡ Да | Глубокий удар храмового гонга зажигает все огни замка Адзути! |
| **Юго-западный фонарь торо** (`hs-azu-toro-w`) | Светящийся каменный фонарь торо у юго-западного угла замка | `(-504, 262, 30)` R=26 | `0.11, 0.77` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` + 💡`lantern-2` | — | Искра торо срывает рой лепестков и перекидывает свет на восточный торо → 🔗`hs-azu-toro-e` |
| **Юго-восточный фонарь торо** (`hs-azu-toro-e`) | Светящийся каменный фонарь торо у юго-восточного угла замка | `(504, 262, 30)` R=26 | `0.89, 0.77` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` + 💡`lantern-3` | ⚡ Да | Вспышка фонаря отзывается хрустальным звоном ветряного колокольчика |
| **Северо-восточная сакура** (`hs-azu-sakura-ne`) | Пышная розовая крона сакуры у северо-восточного угла замка | `(630, -315, 45)` R=72 | `0.92, 0.17` | `NS_Burst_SakuraGust` + `DIO-LEAF-GUST` + 💡`lantern-4` | — | Обильный сакуровый снегопад проносится вдоль резного карниза |

### 07. `venice` — Venice (Battle of Legends, Vol. 3) (Wave 2)
- **Атмосфера:** Золотой вечер в Венеции: мерцающая рябь Гранд-канала, чёрная гондола в юго-западном канале, мраморный мост и тёплые арки палаццо.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `6/6` · Ветер: `G=0.0 архитектура` · Вода: `canal`
- **Музыка и Эмбиент:** тема `MUS-MAP-SOHO-L1/L2` · подушки: `AMB-DIORAMA-HARBOR` · споты: `AMB-SARPEDON-GULLS` (×1.0), `DIO-BELL-TOLL` (×0.28), `DIO-WATER-SPLASH` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_WaterSpray` @ `(-20, 390, 10)`, `NS_Diorama_WaterSpray` @ `(-555, 345, 12)`, `NS_Diorama_SunDustMotes` @ `(-15, -385, 35)`, `NS_Diorama_EmberRise` @ `(630, -55, 38)`, `NS_Diorama_SunDustMotes` @ `(-570, -140, 38)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Мраморный мост** (`hs-ven-bridge`) | Балюстрада арочного мраморного моста над Гранд-каналом | `(-15, -425, 32)` R=64 | `0.49, 0.10` | `NS_Burst_GoldGlint` + `DIO-BELL-TOLL` | ⚡ Да | Вечерний перезвон кампанилы и вспорхнувшие с перил голуби |
| **Венецианская гондола** (`hs-ven-gondola`) | Чёрная гондола, пришвартованная в юго-западном канале | `(-555, 345, 10)` R=64 | `0.09, 0.87` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Всплеск весла и романтичный перебор венецианской лютни |
| **Аркада палаццо** (`hs-ven-palazzo`) | Светящийся кованый настенный фонарь у арки палаццо справа (lantern-4) | `(630, -55, 38)` R=65 | `0.93, 0.42` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` + 💡`lantern-4` | ⚡ Да | Тёплая вспышка фонаря с венецианским аккордом лютни |
| **Огни Гранд-канала** (`hs-ven-canal`) | Золотое отражение фонарей на южной воде канала (lantern-1) | `(-20, 390, 8)` R=62 | `0.48, 0.92` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` + 💡`lantern-1` | — | Искристая волна расходится золотой рябью под крик морских чаек |

### 08. `globe-theatre` — Globe Theatre (Slings and Arrows) (Wave 2)
- **Атмосфера:** Елизаветинский театр «Глобус»: золотая пыль в лучах рампы, факелы деревянных галерей, реквизит кулис и струны лютни.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `3/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SOHO-L1/L2` · подушки: `AMB-DIORAMA-TAVERN` · споты: `DIO-WOOD-CREAK` (×0.28), `DIO-LUTE-CHORD` (×0.28), `AMB-MARMOREAL-LANTERN` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SunDustMotes` @ `(20, -390, 42)`, `NS_Diorama_EmberRise` @ `(-518, 170, 36)`, `NS_Diorama_EmberRise` @ `(518, 170, 36)`, `NS_Diorama_EmberRise` @ `(-105, -405, 42)`, `NS_Diorama_SunDustMotes` @ `(-290, 385, 24)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Авансцена и кулисы** (`hs-globe-stage`) | Светящийся портал сцены под балдахином на севере (lantern-1/2) | `(20, -390, 35)` R=68 | `0.51, 0.12` | `NS_Burst_GoldGlint` + `DIO-WOOD-CREAK` + 💡`lantern-2`,`lantern-1` | ⚡ Да | Вспышка всей театральной рампы и триумфальный аккорд лютни! |
| **Западный канделябр** (`hs-globe-balcony-w`) | Пылающий напольный канделябр у западной галереи театра | `(-518, 170, 32)` R=40 | `0.13, 0.65` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` | — | Пламя канделябра вспыхивает и перекидывает искру в восточную ложу! → 🔗`hs-globe-balcony-e` |
| **Восточный канделябр** (`hs-globe-balcony-e`) | Пылающий напольный канделябр у восточной галереи театра | `(518, 170, 32)` R=40 | `0.87, 0.65` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` | ⚡ Да | Сценический светильник разбрасывает золотые искры под перебор лютни |
| **Сундук реквизита** (`hs-globe-props`) | Театральные ящики и реквизит у юго-западного входа | `(-290, 385, 20)` R=62 | `0.28, 0.91` | `NS_Burst_SmokePuff` + `DIO-WOOD-CREAK` | — | Из реквизитного сундука вылетает облако театральной пудры и золотой звон |

### 09. `yukon` — Yukon (Robin Hood vs. Bigfoot) (Wave 2)
- **Атмосфера:** Осенне-зимний каньон Юкона: мягкие снежинки, дымок фургона старателей, костёр переправы, ледяная река и вой горных волков.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±271 UU` · Свет `6/6` · Ветер: `Только листва` · Вода: `river`
- **Музыка и Эмбиент:** тема `MUS-MAP-SHERWOODFOREST-L1/L2` · подушки: `AMB-DIORAMA-WINTER`, `AMB-SHERWOODFOREST-BROOK` · споты: `AMB-MARMOREAL-GUST` (×1.0), `DIO-SNOW-CRUNCH` (×0.28), `DIO-WOLF-HOWL` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SnowFlurries` @ `(-560, -160, 60)`, `NS_Diorama_SnowFlurries` @ `(560, -150, 60)`, `NS_Diorama_ChimneySmoke` @ `(-535, -15, 48)`, `NS_Diorama_WaterSpray` @ `(-40, 360, 10)`, `NS_Diorama_EmberRise` @ `(-535, -15, 34)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Фургон старателей** (`hs-yuk-wagon`) | Фонарь и крытый фургон зимней стоянки на северо-западе (lantern-1) | `(-220, -340, 28)` R=58 | `0.36, 0.16` | `NS_Burst_GoldGlint` + `DIO-LANTERN-CLINK` + 💡`lantern-1` | — | Фонарь фургона озаряет мешок самородков под звон золотого лотка старателей |
| **Костёр старателей** (`hs-yuk-camp-w`) | Пылающий костёр у западной тропы (lantern-4) | `(-535, -15, 30)` R=54 | `0.12, 0.46` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-4` | ⚡ Да | Костёр взметает сноп искр в морозный воздух со хрустом снега |
| **Фонарь восточной палатки** (`hs-yuk-tent-e`) | Светящийся походный фонарь у входа в восточную палатку (lantern-5) | `(508, -45, 28)` R=30 | `0.86, 0.43` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` + 💡`lantern-5` | ⚡ Да | Фонарь палатки вспыхивает в морозном тумане, а в горах отвечает далёкий волчий вой |
| **Ледяная река Юкон** (`hs-yuk-river`) | Бурная голубая горная река на юге | `(-40, 360, 8)` R=65 | `0.47, 0.90` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Ледяная волна окатывает берег с треском речного льда |

### 10. `yukon-1900` — Yukon 1900 (Klondike Gold Rush) (Wave 2)
- **Атмосфера:** Золотая лихорадка Клондайка 1900 года: метель над рублеными избами, дым печей, железнодорожная эстакада и золотодобывающий копёр.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±271 UU` · Свет `4/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SHERWOODFOREST-L1/L2` · подушки: `AMB-DIORAMA-WINTER` · споты: `DIO-WOOD-CREAK` (×0.28), `DIO-GOLD-CLINK` (×0.28), `DIO-STEAM-HISS` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SnowFlurries` @ `(-575, -130, 62)`, `NS_Diorama_SnowFlurries` @ `(580, 120, 58)`, `NS_Diorama_ChimneySmoke` @ `(-385, -375, 48)`, `NS_Diorama_ChimneySmoke` @ `(330, -355, 48)`, `NS_Diorama_SteamVent` @ `(-545, 20, 28)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Изба золотоискателей** (`hs-y19-cabin-nw`) | Заснеженная бревенчатая изба с тёплыми окнами (lantern-2) | `(-385, -375, 42)` R=68 | `0.25, 0.12` | `NS_Burst_SmokePuff` + `DIO-CHIMNEY-PUFF` + 💡`lantern-2` | — | Труба пыхтит искрами, а из избы доносится весёлый звон золотых монет |
| **Пробирная палата** (`hs-y19-assay-ne`) | Светящийся сруб пробирной конторы Клондайка (lantern-1) | `(330, -355, 35)` R=68 | `0.72, 0.14` | `NS_Burst_GoldGlint` + `DIO-GOLD-CLINK` + 💡`lantern-1` | ⚡ Да | Взвешивание крупного самородка Клондайка под удар станционного колокола! |
| **Железнодорожный мост** (`hs-y19-trestle`) | Заснеженная деревянная ж/д эстакада и рельсы слева | `(-545, 20, 25)` R=60 | `0.11, 0.50` | `NS_Burst_SmokePuff` + `DIO-STEAM-HISS` | ⚡ Да | Скрип промёрзших шпал и мощный выхлоп пара невидимого паровоза + ⏱`DIO-STEAM-HISS` |
| **Шахтный копёр** (`hs-y19-minehead`) | Деревянная вышка прииска с фонарём справа | `(605, -105, 35)` R=68 | `0.92, 0.37` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` + 💡`lantern-3` | — | Шахтный подъёмник звякает цепью и осыпает золотую породу |

### 11. `heorot` — Heorot (Little Red Riding Hood vs. Beowulf) (Wave 2)
- **Атмосфера:** Скандинавский пиршественный зал Хеорот среди заснеженных фьордов: пылающие жаровни, угли, метель, боевой рог викингов и треск льда.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±271 UU` · Свет `5/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SARPEDON-L1/L2` · подушки: `AMB-DIORAMA-WINTER`, `AMB-SARPEDON-FIRE-FORT` · споты: `DIO-ICE-CRACK` (×0.28), `DIO-WOOD-CREAK` (×0.28), `DIO-WAR-HORN` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_EmberRise` @ `(-180, -345, 35)`, `NS_Diorama_ChimneySmoke` @ `(-180, -365, 52)`, `NS_Diorama_EmberRise` @ `(570, 75, 35)`, `NS_Diorama_SnowFlurries` @ `(-575, -140, 58)`, `NS_Diorama_SnowFlurries` @ `(575, -140, 58)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Очаг Хеорота** (`hs-heo-bonfire`) | Пылающий костёр у северного фронтона зала викингов (lantern-4) | `(-180, -345, 30)` R=64 | `0.38, 0.15` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-4`,`lantern-3` | ⚡ Да | Языки пламени взвиваются под грозный зов скандинавского рога викингов! |
| **Западная жаровня** (`hs-heo-brazier-w`) | Пылающая жаровня у заснеженных скал слева (lantern-1) | `(-570, 15, 30)` R=68 | `0.09, 0.49` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-1` | — | Смоляной огонь вспыхивает и зажигает парную восточную жаровню! → 🔗`hs-heo-brazier-e` |
| **Восточная жаровня** (`hs-heo-brazier-e`) | Жаркий костёр и воинские щиты справа (lantern-2) | `(570, 75, 30)` R=68 | `0.92, 0.56` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-2` | ⚡ Да | Сноп искр разлетается по сугробам под леденящий рык Гренделя во тьме |
| **Лёд фьорда** (`hs-heo-fjord`) | Замёрзший голубой фьорд вдоль южного края | `(-120, 355, 8)` R=66 | `0.41, 0.90` | `NS_Burst_WaterSplash` + `DIO-ICE-CRACK` | — | Мощная трещина пробегает по ледяному панцирю фьорда со скрипом снега |

### 12. `hanging-gardens` — Hanging Gardens (Battle of Legends, Vol. 2) (Wave 3)
- **Атмосфера:** Висячие сады Вавилона в лучах заката: лазурная аркада Иштар, ступенчатый водопад, южная жаровня благовоний и бирюзовый оазис.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `5/6` · Ветер: `Только листва` · Вода: `waterfall`
- **Музыка и Эмбиент:** тема `MUS-MAP-MARMOREAL-L1/L2` · подушки: `AMB-SHERWOODFOREST-BROOK`, `AMB-MARMOREAL-BED` · споты: `AMB-SHERWOODFOREST-BIRDS` (×1.0), `DIO-LEAF-GUST` (×0.28), `DIO-WATER-SPLASH` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_WaterSpray` @ `(-575, 35, 28)`, `NS_Diorama_WaterSpray` @ `(60, 390, 10)`, `NS_Diorama_SunDustMotes` @ `(0, -395, 42)`, `NS_Diorama_FallingLeaves` @ `(575, -135, 48)`, `NS_Diorama_EmberRise` @ `(615, 345, 35)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Аркада Иштар** (`hs-hg-ishtar`) | Центральная лазурная вавилонская аркада и факелы на севере (lantern-4) | `(0, -395, 35)` R=68 | `0.50, 0.12` | `NS_Burst_GoldGlint` + `DIO-GONG-SOFT` + 💡`lantern-4` | ⚡ Да | Солнечный луч вспыхивает на лазурной плитке Иштар под храмовый звон! |
| **Террасный водопад** (`hs-hg-terrace-w`) | Ступенчатый песчаниковый водопад среди пальм слева | `(-575, 35, 30)` R=70 | `0.10, 0.51` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Каскад оживает радужной дымкой и пением экзотических птиц |
| **Вавилонская жаровня** (`hs-hg-brazier-e`) | Пылающая храмовая чаша с благовониями в юго-восточном углу (lantern-3) | `(615, 345, 30)` R=70 | `0.96, 0.85` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-3` | ⚡ Да | Вспышка пряных благовоний окутывает террасу золотой дымкой |
| **Оазисный бассейн** (`hs-hg-oasis`) | Бирюзовый зеркальный водоём у южной ступени | `(60, 390, 8)` R=64 | `0.55, 0.92` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Водная гладь оазиса вспыхивает золотыми искрами на закате |

### 13. `king-solomons-mine` — King Solomon's Mine (Houdini vs. The Genie) (Wave 3)
- **Атмосфера:** Подземная сокровищница царя Соломона: пылающие алтарные чаши, светящиеся голубые кристаллы грота, звон золота и эхо бездны.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±271 UU` · Свет `6/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SARPEDON-L1/L2` · подушки: `AMB-DIORAMA-CAVERN`, `AMB-SARPEDON-FIRE-BRAZIER` · споты: `DIO-GOLD-CLINK` (×0.28), `DIO-WATER-SPLASH` (×0.28), `DIO-ARCANE-CHIME` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_EmberRise` @ `(-180, -330, 36)`, `NS_Diorama_EmberRise` @ `(185, -330, 36)`, `NS_Diorama_ArcaneSparks` @ `(-535, 65, 28)`, `NS_Diorama_ArcaneSparks` @ `(535, 65, 28)`, `NS_Diorama_WaterSpray` @ `(0, 360, 12)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Западная чаша алтаря** (`hs-ksm-vault`) | Пылающая золотая чаша сокровищницы слева на севере (lantern-2) | `(-180, -330, 30)` R=50 | `0.38, 0.16` | `NS_Burst_GoldGlint` + `DIO-GOLD-CLINK` + 💡`lantern-2` | ⚡ Да | Тайник Соломона озаряется каскадом золота и зажигает парную чашу! → 🔗`hs-ksm-brazier-ne` |
| **Восточная чаша алтаря** (`hs-ksm-brazier-ne`) | Пылающая ритуальная чаша справа на севере (lantern-1) | `(185, -330, 30)` R=50 | `0.62, 0.16` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-1` | ⚡ Да | Древний огонь вспыхивает и отдаётся гулким ударом гонга в сводах |
| **Западное кристальное озеро** (`hs-ksm-grotto-w`) | Светящееся голубое озеро у западной стены грота (lantern-4) | `(-535, 65, 25)` R=54 | `0.11, 0.55` | `NS_Burst_FrostMist` + `DIO-ARCANE-CHIME` + 💡`lantern-4` | — | Кристаллы отзываются перезвоном и всплеском подземного ключа + ⏱`DIO-ARCANE-CHIME` |
| **Восточное кристальное озеро** (`hs-ksm-pool-e`) | Светящееся бирюзовое озеро справа у рудника | `(535, 65, 25)` R=54 | `0.89, 0.55` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Капля с потолка вызывает бирюзовый всплеск и блеск самородков |

### 14. `raptor-paddock` — Raptor Paddock (Jurassic Park: InGen vs. Raptors) (Wave 3)
- **Атмосфера:** Тропический загон велоцирапторов Парка Юрского периода: ливень, северные вышки электрозабора с красными маяками и тени в папоротниках.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±271 UU` · Свет `4/6` · Ветер: `Только листва` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SARPEDON-L1/L2` · подушки: `AMB-DIORAMA-JUNGLE` · споты: `DIO-DINO-RUMBLE` (×0.28), `AMB-BASKERVILLEMANOR-THUNDER` (×1.0), `DIO-LEAF-GUST` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_RainStreaks` @ `(-575, -80, 68)`, `NS_Diorama_RainStreaks` @ `(575, -80, 68)`, `NS_Diorama_RainStreaks` @ `(-565, 165, 68)`, `NS_Diorama_ElectricArc` @ `(-355, -355, 40)`, `NS_Diorama_ElectricArc` @ `(345, -355, 40)`, `NS_Diorama_SteamVent` @ `(0, -355, 38)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Смотровой бункер** (`hs-rap-bunker`) | Подсвеченная бетонная смотровая башня наверху по центру (lantern-1) | `(0, -342, 30)` R=60 | `0.50, 0.15` | `NS_Burst_ElectricZap` + `DIO-KLAXON-BEEP` + 💡`lantern-1` | ⚡ Да | Прожектор бункера моргает тревогой по всему периметру загона! |
| **Северо-западный электрозабор** (`hs-rap-fence-w`) | Высоковольтная вышка ограждения с красным маяком на севере слева (lantern-2) | `(-355, -355, 40)` R=68 | `0.27, 0.13` | `NS_Burst_ElectricZap` + `DIO-ELECTRIC-ZAP` + 💡`lantern-2` | ⚡ Да | Перегрузка 10 000 вольт пробивает дугу на восточную вышку под рык раптора! → 🔗`hs-rap-fence-e` |
| **Северо-восточный маяк** (`hs-rap-fence-e`) | Высоковольтные ворота и красный маяк тревоги на севере справа (lantern-3) | `(345, -355, 40)` R=68 | `0.73, 0.13` | `NS_Burst_ElectricZap` + `DIO-ELECTRIC-ZAP` + 💡`lantern-3` | — | Ограждение искрит, из тропических зарослей доносится тревожный шорох |
| **Заросли папоротника** (`hs-rap-jungle-s`) | Густые тропические папоротники и монстера у юго-восточной обочины | `(225, 355, 22)` R=66 | `0.68, 0.89` | `NS_Burst_LeafFlurry` + `DIO-LEAF-GUST` | — | Папоротники резко раздвигаются под низкий рык затаившегося хищника |

### 15. `t-rex-paddock` — T. Rex Paddock (Jurassic Park: Dr. Sattler vs. T. Rex) (Wave 3)
- **Атмосфера:** Ночной шторм в загоне Ти-Рекса: ливень, пробитый электрозабор, застрявший внедорожник Explorer со светящимися фарами и дрожь луж.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±271 UU` · Свет `3/6` · Ветер: `Только листва` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SARPEDON-L1/L2` · подушки: `AMB-DIORAMA-JUNGLE` · споты: `AMB-BASKERVILLEMANOR-THUNDER` (×1.0), `DIO-DINO-RUMBLE` (×0.28), `DIO-WATER-SPLASH` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_RainStreaks` @ `(-570, -140, 72)`, `NS_Diorama_RainStreaks` @ `(575, 120, 72)`, `NS_Diorama_ElectricArc` @ `(-80, -355, 38)`, `NS_Diorama_SteamVent` @ `(-565, 130, 30)`, `NS_Diorama_WaterSpray` @ `(-100, 355, 10)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Пробитый электрозабор** (`hs-trex-fence`) | Разорванные высоковольтные тросы забора на севере | `(-80, -355, 35)` R=68 | `0.45, 0.14` | `NS_Burst_ElectricZap` + `DIO-ELECTRIC-ZAP` | ⚡ Да | Обрыв кабеля взрывается синей дугой под оглушительный раскат грома! |
| **Внедорожник Explorer** (`hs-trex-suv`) | Стоящий на колёсах жёлто-зелёный Ford Explorer со светящимися фарами слева (lantern-2) | `(-565, 130, 25)` R=68 | `0.08, 0.62` | `NS_Burst_ElectricZap` + `DIO-CAR-HORN-SHORT` + 💡`lantern-2` | ⚡ Да | Фары мигают, гудок внедорожника будит грозный рёв Ти-Рекса! + ⏱`DIO-DINO-RUMBLE` |
| **Аварийный бункер** (`hs-trex-shelter`) | Бетонное укрытие с тёплым аварийным прожектором справа (lantern-1) | `(595, -120, 30)` R=68 | `0.91, 0.36` | `NS_Burst_SparkFlare` + `DIO-KLAXON-BEEP` + 💡`lantern-1` | — | Аварийный прожектор мигает, выхватывая струи тропического ливня |
| **Дрожащая лужа** (`hs-trex-puddle`) | Дождевая лужа на южной дороге парка | `(-100, 355, 8)` R=66 | `0.42, 0.90` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | ⚡ Да | Концентрическая рябь вздымается от тяжёлой поступи Ти-Рекса! |

### 16. `hells-kitchen` — Hell's Kitchen (Marvel: Hell's Kitchen) (Wave 3)
- **Атмосфера:** Ночной дождь в Адской Кухне Нью-Йорка: багровый неон, культовая вывеска Josie's Bar, парящие уличные решётки и гул мегаполиса.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `6/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SOHO-L1/L2` · подушки: `AMB-DIORAMA-URBAN`, `AMB-SOHO-BED` · споты: `DIO-NEON-BUZZ` (×0.28), `DIO-STEAM-HISS` (×0.28), `AMB-BASKERVILLEMANOR-THUNDER` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_RainStreaks` @ `(-580, -110, 72)`, `NS_Diorama_RainStreaks` @ `(580, -110, 72)`, `NS_Diorama_SteamVent` @ `(150, 412, 16)`, `NS_Diorama_ChimneySmoke` @ `(-260, -390, 52)`, `NS_Diorama_ElectricArc` @ `(-10, -390, 42)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Багровый неон** (`hs-hk-neon`) | Яркая красная неоновая вывеска на северном фасаде (lantern-1) | `(-10, -390, 40)` R=64 | `0.49, 0.12` | `NS_Burst_CrimsonZap` + `DIO-NEON-BUZZ` + 💡`lantern-1` | ⚡ Да | Неоновая трубка искрит замыканием и перемаргивается с Josie's Bar! → 🔗`hs-hk-josies` |
| **Вывеска Josie's Bar** (`hs-hk-josies`) | Культовая светящаяся вывеска «JOSIE'S BAR» в западном переулке | `(-545, 15, 35)` R=60 | `0.12, 0.49` | `NS_Burst_SparkFlare` + `DIO-NEON-BUZZ` + 💡`lantern-2` | — | Неон бара мигает, с крыши срывается стая ночных голубей |
| **Угловая витрина** (`hs-hk-corner-e`) | Оранжевый свет витрины и уличный угол справа (lantern-3) | `(585, 190, 35)` R=68 | `0.92, 0.67` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` + 💡`lantern-3` | ⚡ Да | Витрина вспыхивает под короткий клаксон ночного такси на перекрёстке |
| **Паровая решётка** (`hs-hk-grate`) | Мокрый тротуар и люк теплотрассы у южной кромки | `(150, 405, 12)` R=64 | `0.61, 0.94` | `NS_Burst_SmokePuff` + `DIO-STEAM-HISS` | — | Мощный столб горячего нью-йоркского пара вырывается под грохот люка! + ⏱`DIO-STEAM-HISS` |

### 17. `helicarrier` — Helicarrier (Marvel: Redemption Row / S.H.I.E.L.D.) (Wave 3)
- **Атмосфера:** Парящий авианосец Щ.И.Т.а в облаках: четыре голубые VTOL-турбины, квинджет на стоянке, вихри пара и высоковольтные разряды.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `3/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SARPEDON-L1/L2` · подушки: `AMB-DIORAMA-SCIFI` · споты: `DIO-TURBINE-WHINE` (×0.28), `DIO-STEAM-HISS` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SteamVent` @ `(-620, -340, 38)`, `NS_Diorama_SteamVent` @ `(615, -330, 38)`, `NS_Diorama_ElectricArc` @ `(-600, 260, 38)`, `NS_Diorama_ElectricArc` @ `(590, 250, 38)`, `NS_Diorama_SteamVent` @ `(-280, -385, 34)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Турбина №1 (СЗ)** (`hs-heli-turb-nw`) | Центр ступицы гигантской голубой подъёмной турбины (северо-запад) | `(-620, -340, 35)` R=76 | `0.11, 0.16` | `NS_Burst_ElectricZap` + `DIO-TURBINE-WHINE` | ⚡ Да | Форсаж ротора поднимает плазменную дугу и столб высокого давления! |
| **Турбина №4 (ЮВ)** (`hs-heli-turb-se`) | Центр ступицы светящейся подъёмной турбины (юго-восток) | `(590, 250, 35)` R=76 | `0.93, 0.74` | `NS_Burst_ElectricZap` + `DIO-TURBINE-WHINE` | ⚡ Да | Обороты взлетают до максимума с разрядом статики по кожуху |
| **Квинджет Щ.И.Т.а** (`hs-heli-quinjet`) | Припаркованный реактивный квинджет на северной палубе | `(-280, -385, 30)` R=64 | `0.32, 0.13` | `NS_Burst_SmokePuff` + `DIO-STEAM-HISS` | — | Квинджет прогревает сопла и синхронно раскручивает турбину №1! → 🔗`hs-heli-turb-nw` |
| **Командный маяк** (`hs-heli-beacon`) | Золотой сигнальный маяк командной палубы сверху (lantern-2) | `(-10, -385, 35)` R=64 | `0.49, 0.13` | `NS_Burst_GoldGlint` + `DIO-KLAXON-BEEP` + 💡`lantern-2` | — | Сигнал палубной готовности — радарный импульс и золотой всполох |

### 18. `navy-pier` — Navy Pier (Marvel: Teen Spirit) (Wave 3)
- **Атмосфера:** Ночной чикагский пирс Нэви-Пир на озере Мичиган: парадный купол павильона, деревянные пристани, огни променада и летний бриз.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `3/6` · Ветер: `G=0.0 архитектура` · Вода: `ocean`
- **Музыка и Эмбиент:** тема `MUS-MAP-SOHO-L1/L2` · подушки: `AMB-DIORAMA-HARBOR` · споты: `AMB-SARPEDON-GULLS` (×1.0), `AMB-SOHO-FOGHORN` (×1.0), `DIO-FAIR-CHIME` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_WaterSpray` @ `(0, 390, 10)`, `NS_Diorama_WaterSpray` @ `(-545, 95, 14)`, `NS_Diorama_SunDustMotes` @ `(0, -385, 44)`, `NS_Diorama_SunDustMotes` @ `(525, 70, 34)`, `NS_Diorama_SunDustMotes` @ `(-580, -135, 38)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Купол павильона** (`hs-np-pavilion`) | Празднично освещённый купол Нэви-Пир на севере (lantern-1) | `(0, -385, 40)` R=64 | `0.50, 0.12` | `NS_Burst_GoldGlint` + `DIO-BELL-TOLL` + 💡`lantern-1` | ⚡ Да | Праздничная иллюминация вспыхивает фейерверком под ярмарочный перезвон! |
| **Западный причал-павильон** (`hs-np-dock-w`) | Освещённый деревянный павильон и пристань слева сверху | `(-580, -135, 30)` R=70 | `0.12, 0.35` | `NS_Burst_SparkFlare` + `DIO-LANTERN-CLINK` | — | Огни набережной подмигивают под крик озёрных чаек Мичигана |
| **Огни восточного променада** (`hs-np-promenade-e`) | Светящийся ярмарочный павильон и гирлянды на деревянном пирсе справа | `(525, 70, 25)` R=46 | `0.87, 0.55` | `NS_Burst_GoldGlint` + `DIO-LANTERN-CLINK` | ⚡ Да | Гирлянды восточного променада вспыхивают искрами под звон корабельного колокола |
| **Огни озера Мичиган** (`hs-np-lake`) | Золотая дорожка света на тёмной воде южнее поля | `(0, 390, 8)` R=64 | `0.50, 0.92` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Сверкающий всплеск и отдалённый басовый гудок теплохода |

### 19. `sanctum-sanctorum` — Sanctum Sanctorum (Marvel: Brains and Brawn) (Wave 3)
- **Атмосфера:** Святая Святых Доктора Стрэнджа на Бликкер-стрит: золотая Печать Вишанти, парящие руны, витрина Плаща левитации и книга заклинаний.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `6/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-BASKERVILLEMANOR-L1/L2` · подушки: `AMB-DIORAMA-ARCANE` · споты: `DIO-ARCANE-CHIME` (×0.28), `DIO-WOOD-CREAK` (×0.28), `AMB-MARMOREAL-LANTERN` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_ArcaneSparks` @ `(0, -390, 44)`, `NS_Diorama_ArcaneSparks` @ `(-535, 75, 38)`, `NS_Diorama_ArcaneSparks` @ `(540, 85, 38)`, `NS_Diorama_SunDustMotes` @ `(15, 385, 24)`, `NS_Diorama_EmberRise` @ `(502, -14, 42)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Окно Миров** (`hs-sanc-window`) | Знаменитое круглое золотое окно с Печатью Вишанти на севере (lantern-1) | `(0, -390, 40)` R=68 | `0.50, 0.12` | `NS_Burst_GoldPulse` + `DIO-ARCANE-CHIME` + 💡`lantern-1` | ⚡ Да | Печать Вишанти раскручивается порталом и пробуждает витрину Плаща! → 🔗`hs-sanc-cloak` |
| **Витрина Плаща левитации** (`hs-sanc-cloak`) | Светящаяся золотая витрина артефактов у западной стены (lantern-4) | `(-535, 75, 35)` R=54 | `0.13, 0.55` | `NS_Burst_GoldGlint` + `DIO-ARCANE-CHIME` + 💡`lantern-4` | ⚡ Да | Плащ левитации отзывается алым всполохом магических искр |
| **Пьедестал артефакта** (`hs-sanc-artifact`) | Светящаяся магическая витрина артефакта справа (lantern-5) | `(540, 85, 35)` R=54 | `0.88, 0.56` | `NS_Burst_ArcanePulse` + `DIO-ARCANE-CHIME` + 💡`lantern-5` | — | Артефакт испускает фиолетовое кольцо мистической энергии |
| **Книга Вишанти** (`hs-sanc-tome`) | Антикварный стол с раскрытым гримуаром на юге (lantern-3) | `(15, 385, 25)` R=62 | `0.51, 0.90` | `NS_Burst_GoldPulse` + `DIO-ARCANE-CHIME` + 💡`lantern-3` | — | Страницы перелистываются сами собой в вихре золотых рун |

### 20. `the-raft` — The Raft (Marvel: Redemption Row) (Wave 3)
- **Атмосфера:** Подводная супертюрьма «Рафт»: бронированные переборки, стальные мостики, выбросы гидравлического пара и глухой пинг сонара.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `6/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-BASKERVILLEMANOR-L1/L2` · подушки: `AMB-DIORAMA-SCIFI` · споты: `DIO-STEAM-HISS` (×0.28), `AMB-SARPEDON-CHAIN` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SteamVent` @ `(-590, 50, 38)`, `NS_Diorama_SteamVent` @ `(-160, 418, 20)`, `NS_Diorama_ElectricArc` @ `(590, -40, 38)`, `NS_Diorama_SteamVent` @ `(10, -390, 40)`, `NS_Diorama_ElectricArc` @ `(-585, -180, 36)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Шлюз управления** (`hs-raft-gantry`) | Бронированный вентиляционный коллектор сверху по центру (lantern-3) | `(10, -390, 35)` R=64 | `0.51, 0.12` | `NS_Burst_SmokePuff` + `DIO-STEAM-HISS` + 💡`lantern-3` | — | Сброс давления подводного шлюза под двойной пинг сонара! |
| **Западная переборка** (`hs-raft-bulkhead-w`) | Тяжёлый силовой кабель-канал у западной камеры | `(-590, 50, 35)` R=68 | `0.09, 0.53` | `NS_Burst_ElectricZap` + `DIO-ELECTRIC-ZAP` | ⚡ Да | Сбой силового поля камеры — яркая дуга и сирена изоляции! → 🔗`hs-raft-sector-e` |
| **Восточный мостик и шлюз** (`hs-raft-sector-e`) | Стальная решётка восточного мостика и цепной шлюз | `(590, -40, 35)` R=68 | `0.90, 0.44` | `NS_Burst_ElectricZap` + `DIO-KLAXON-BEEP` | ⚡ Да | Запирание магнитных задвижек с грохотом стали и искрой |
| **Гидравлический клапан** (`hs-raft-vent-s`) | Подводный клапан сброса пара на южном борту (lantern-1) | `(-160, 412, 15)` R=64 | `0.38, 0.94` | `NS_Burst_SmokePuff` + `DIO-STEAM-HISS` + 💡`lantern-1` | — | Облако конденсата и тяжёлый металлический стук затвора |

### 21. `kaer-morhen` — Kaer Morhen (The Witcher: Steel & Silver) (Wave 3)
- **Атмосфера:** Заснеженная ведьмачья крепость Каэр Морхен: горная метель, костёр во дворе, тренировочный маятник, угловая жаровня и знак Аард.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `4/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-BASKERVILLEMANOR-L1/L2` · подушки: `AMB-DIORAMA-WINTER`, `AMB-SARPEDON-FIRE-BRAZIER` · споты: `DIO-SNOW-CRUNCH` (×0.28), `DIO-WOLF-HOWL` (×0.28), `DIO-ARCANE-CHIME` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SnowFlurries` @ `(-575, -170, 62)`, `NS_Diorama_SnowFlurries` @ `(580, 120, 62)`, `NS_Diorama_EmberRise` @ `(185, -375, 36)`, `NS_Diorama_EmberRise` @ `(615, 300, 34)`, `NS_Diorama_ArcaneSparks` @ `(-580, 90, 36)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Костёр цитадели** (`hs-km-hearth`) | Пылающий каменный очаг под заснеженными зубцами на севере (lantern-1) | `(185, -375, 30)` R=54 | `0.62, 0.14` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-1` | ⚡ Да | Знак Игни раздувает очаг и озаряет медальон Волка золотым столбом! |
| **Ведьмачий маятник** (`hs-km-pendulum`) | Культовый деревянный тренировочный маятник и чучела слева | `(-580, 90, 35)` R=68 | `0.09, 0.57` | `NS_Burst_FrostMist` + `DIO-WOOD-CREAK` | ⚡ Да | Удар Знака Аард раскачивает маятник, осыпая снег и синие искры! |
| **Угловая жаровня** (`hs-km-brazier-se`) | Горящая угловая жаровня на юго-востоке двора (lantern-2) | `(615, 300, 30)` R=70 | `0.95, 0.80` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-2` | — | Пламя жаровни вспыхивает в снежной буре под звон ведьмачьей стали |
| **Снежный двор** (`hs-km-snow-s`) | Заснеженные плиты южного двора крепости | `(-220, 390, 12)` R=64 | `0.33, 0.92` | `NS_Burst_SmokePuff` + `DIO-SNOW-CRUNCH` | — | Морозная позёмка с отдалённым воем горных волков Каэр Морхена |

### 22. `fayrlund-forest` — Fayrlund Forest (The Witcher: Steel & Silver) (Wave 3)
- **Атмосфера:** Зачарованный лес Фейрлунд: древняя эльфийская арка, огромный медный фонарь фей в корнях, лесной костёр и изумрудные споры магии.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `3/6` · Ветер: `Только листва` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SHERWOODFOREST-L1/L2` · подушки: `AMB-SHERWOODFOREST-BED`, `AMB-DIORAMA-ARCANE` · споты: `AMB-SHERWOODFOREST-BIRDS` (×1.0), `DIO-ARCANE-CHIME` (×0.28), `AMB-SHERWOODFOREST-RUSTLE` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_EmberRise` @ `(220, -385, 32)`, `NS_Diorama_ArcaneSparks` @ `(-565, -185, 42)`, `NS_Diorama_ArcaneSparks` @ `(625, -150, 42)`, `NS_Diorama_FallingLeaves` @ `(-580, 120, 50)`, `NS_Diorama_SunDustMotes` @ `(-100, 390, 20)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Каменный костёр** (`hs-fay-campfire`) | Круглый каменный костёр путников на северной опушке (lantern-2) | `(220, -385, 25)` R=64 | `0.64, 0.13` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-2` | ⚡ Да | Огонь вспыхивает изумрудно-золотыми искрами лесной магии |
| **Фонарь фей** (`hs-fay-lantern`) | Большой подвесной латунный фонарь в древних корнях слева (lantern-1) | `(-565, -185, 35)` R=68 | `0.13, 0.30` | `NS_Burst_GoldGlint` + `DIO-LANTERN-CLINK` + 💡`lantern-1` | ⚡ Да | Из фонаря вылетает рой золотых фей и пробуждает эльфийскую арку! → 🔗`hs-fay-arch` |
| **Эльфийские руины** (`hs-fay-arch`) | Проём поросшей мхом древней каменной арки справа вверху | `(625, -150, 35)` R=68 | `0.91, 0.33` | `NS_Burst_EmeraldRune` + `DIO-ARCANE-CHIME` | — | На древнем камне на миг вспыхивают изумрудные руны под храмовый звон |
| **Корни и грибы** (`hs-fay-roots`) | Заросший мхом и грибами южный край чащи | `(-100, 390, 15)` R=64 | `0.42, 0.92` | `NS_Burst_LeafFlurry` + `DIO-LEAF-GUST` | — | Лесная чаща отзывается шорохом листвы и голосом ночной совы |

### 23. `streets-of-novigrad` — Streets of Novigrad (The Witcher: Realms Fall) (Wave 3)
- **Атмосфера:** Вольный город Новиград в сумерках: фахверковые таверны, дым очагов, пылающие жаровни площади, торговые лавки и лодка в гавани.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `6/6` · Ветер: `G=0.0 архитектура` · Вода: `canal`
- **Музыка и Эмбиент:** тема `MUS-MAP-SOHO-L1/L2` · подушки: `AMB-DIORAMA-TAVERN`, `AMB-DIORAMA-HARBOR` · споты: `DIO-BELL-TOLL` (×0.28), `DIO-LUTE-CHORD` (×0.28), `AMB-SARPEDON-GULLS` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_EmberRise` @ `(-170, -385, 36)`, `NS_Diorama_EmberRise` @ `(145, -385, 36)`, `NS_Diorama_ChimneySmoke` @ `(-20, -400, 56)`, `NS_Diorama_EmberRise` @ `(-518, 50, 36)`, `NS_Diorama_WaterSpray` @ `(280, 405, 10)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Таверна площади** (`hs-nov-inn`) | Пылающие жаровни у входа в фахверковую таверну на севере (lantern-3) | `(-170, -385, 30)` R=64 | `0.39, 0.13` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-3` | ⚡ Да | Из таверны доносится задорный аккорд барда и звон новиградских крон! + ⏱`DIO-GOLD-CLINK` |
| **Жаровня переулка** (`hs-nov-torch-w`) | Пылающая уличная жаровня на мостовой слева (lantern-1) | `(-518, 50, 35)` R=40 | `0.14, 0.53` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-1` | — | Искра жаровни озаряет улочку под бой ратушных часов Новиграда |
| **Лавка купца** (`hs-nov-stall-e`) | Торговый навес и прилавок купца справа (lantern-2) | `(590, -75, 35)` R=65 | `0.90, 0.40` | `NS_Burst_GoldGlint` + `DIO-GOLD-CLINK` + 💡`lantern-2` | ⚡ Да | Купец ссыпает пригоршню крон в сундук под звонкий перебор лютни |
| **Лодка гавани** (`hs-nov-boat`) | Деревянная лодка у каменной набережной гавани внизу справа | `(280, 405, 8)` R=60 | `0.71, 0.94` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Всплеск весла и звон портового корабельного колокола |

### 24. `naglfar` — Naglfar (The Witcher: Realms Fall) (Wave 3)
- **Атмосфера:** Корабль Дикой Охоты «Нагльфар» во льдах: резная голова ледяного дракона на носу, полярная вьюга, айсберги и синий иней.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `4/6` · Ветер: `G=0.0 архитектура` · Вода: `ocean`
- **Музыка и Эмбиент:** тема `MUS-MAP-SARPEDON-L1/L2` · подушки: `AMB-DIORAMA-WINTER`, `AMB-SARPEDON-BED` · споты: `DIO-ICE-CRACK` (×0.28), `AMB-SARPEDON-RIGGING` (×1.0), `AMB-SARPEDON-CHAIN` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SnowFlurries` @ `(-570, -160, 62)`, `NS_Diorama_SnowFlurries` @ `(575, -150, 62)`, `NS_Diorama_AlienSpores` @ `(-655, -75, 48)`, `NS_Diorama_WaterSpray` @ `(595, 160, 14)`, `NS_Diorama_EmberRise` @ `(-320, -430, 38)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Пасть ледяного дракона** (`hs-nag-prow`) | Резная пасть ледяного дракона на носу Нагльфара слева вверху | `(-655, -75, 45)` R=72 | `0.06, 0.40` | `NS_Burst_FrostMist` + `DIO-ICE-CRACK` | ⚡ Да | Ледяная пасть выдыхает морозную бурю Дикой Охоты! + ⏱`DIO-WAR-HORN` |
| **Призрачная жаровня** (`hs-nag-brazier-nw`) | Северная надстройка палубы с полярным огнём (lantern-1) | `(-315, -420, 35)` R=64 | `0.30, 0.10` | `NS_Burst_FrostMist` + `DIO-ARCANE-CHIME` + 💡`lantern-1` | ⚡ Да | Холодный полярный вихрь вспыхивает над жаровней под грохот якорных цепей |
| **Ледяные торосы** (`hs-nag-floes-e`) | Острые дрейфующие льдины у правого борта | `(595, 160, 12)` R=68 | `0.92, 0.66` | `NS_Burst_WaterSplash` + `DIO-ICE-CRACK` | — | Айсберг раскалывается с треском и брызгами ледяной воды |
| **Чёрное полярное море** (`hs-nag-waves-s`) | Ледяные волны и плавучие глыбы у южного борта | `(-80, 390, 8)` R=64 | `0.44, 0.92` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Морская волна бьётся о борт под скрип обледеневших снастей |

### 25. `sunnydale-high` — Sunnydale High (Buffy the Vampire Slayer) (Wave 3)
- **Атмосфера:** Школа Саннидейл в сумерках над Пастью Ада: два журчащих фонтана во дворе, золотые испанские арки, опадающие листья и гул бездны.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `3/6` · Ветер: `Только листва` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-BASKERVILLEMANOR-L1/L2` · подушки: `AMB-MARMOREAL-BED`, `AMB-SHERWOODFOREST-BROOK` · споты: `AMB-MARMOREAL-BIRD` (×1.0), `DIO-LEAF-GUST` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_WaterSpray` @ `(-585, 85, 26)`, `NS_Diorama_WaterSpray` @ `(585, 85, 26)`, `NS_Diorama_SunDustMotes` @ `(20, -390, 42)`, `NS_Diorama_FallingLeaves` @ `(-580, -180, 48)`, `NS_Diorama_AlienSpores` @ `(15, 408, 20)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Главный вход школы** (`hs-sun-arch`) | Золотая освещённая арка главного входа школы сверху (lantern-1) | `(20, -390, 35)` R=68 | `0.51, 0.12` | `NS_Burst_GoldGlint` + `DIO-SCHOOL-BELL` + 💡`lantern-1` | ⚡ Да | Звенит школьный звонок Саннидейла и вспыхивают вечерние фонари! |
| **Западный фонтан** (`hs-sun-fountain-w`) | Центр водной чаши мраморного фонтана в левом дворике | `(-585, 85, 25)` R=68 | `0.09, 0.57` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Струя фонтана взлетает выше и будит парный восточный фонтан! → 🔗`hs-sun-fountain-e` |
| **Восточный фонтан** (`hs-sun-fountain-e`) | Центр водной чаши мраморного фонтана в правом дворике | `(585, 85, 25)` R=68 | `0.91, 0.57` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Брызги фонтана спугивают ночную птицу с пальм школьного двора |
| **Тень Пасти Ада** (`hs-sun-hellmouth`) | Сумеречные ступени над Пастью Ада у южного входа | `(15, 408, 20)` R=64 | `0.51, 0.94` | `NS_Burst_CrimsonOmen` + `DIO-ARCANE-CHIME` | ⚡ Да | Из-под фундамента школы пробивается багровый всполох и подземный гул! |

### 26. `the-bronze` — The Bronze (Buffy the Vampire Slayer) (Wave 3)
- **Атмосфера:** Культовый ночной клуб 90-х «Бронза»: малиновые и бирюзовые софиты сцены, дым-машина, неоновые вспышки и риффы инди-рока.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `3/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SOHO-L1/L2` · подушки: `AMB-DIORAMA-CLUB` · споты: `DIO-CLUB-SYNTH` (×0.28), `DIO-NEON-BUZZ` (×0.28), `DIO-STEAM-HISS` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SunDustMotes` @ `(15, -385, 42)`, `NS_Diorama_SteamVent` @ `(-280, -385, 38)`, `NS_Diorama_SteamVent` @ `(300, -385, 38)`, `NS_Diorama_ElectricArc` @ `(-585, 40, 38)`, `NS_Diorama_ElectricArc` @ `(585, 40, 38)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Главная сцена** (`hs-brz-stage`) | Малиновый софит и живая сцена клуба на севере по центру | `(15, -385, 40)` R=64 | `0.51, 0.12` | `NS_Burst_MagentaGlint` + `DIO-CLUB-SYNTH` | ⚡ Да | Энкор! Вспыхивают все софиты клуба «Бронза» в залпе сценического дыма! + ⏱`DIO-CLUB-SYNTH` |
| **Янтарный софит** (`hs-brz-spot-nw`) | Тёплый золотой прожектор и балки слева сверху (lantern-1) | `(-280, -385, 35)` R=64 | `0.32, 0.13` | `NS_Burst_SparkFlare` + `DIO-NEON-BUZZ` + 💡`lantern-1` | — | Дым-машина выпускает подсвеченное янтарное облако над танцполом |
| **Бирюзовый софит** (`hs-brz-spot-ne`) | Неоновый голубой прожектор и мостики справа сверху | `(300, -385, 35)` R=64 | `0.69, 0.13` | `NS_Burst_ElectricZap` + `DIO-ELECTRIC-ZAP` | ⚡ Да | Электрический стробоскоп вспыхивает неоновой дугой под гитарный рифф |
| **Неоновая барная стойка** (`hs-brz-bar-w`) | Светящаяся барная стойка и усилитель у западной стены (lantern-2) | `(-585, 40, 35)` R=68 | `0.09, 0.52` | `NS_Burst_MagentaGlint` + `DIO-CLUB-SYNTH` + 💡`lantern-2` | — | Басовый удар встряхивает неоновый бар и выпускает облако дыма |

### 27. `santas-workshop` — Santa's Workshop (Battle of Legends, Vol. 3) (Wave 3)
- **Атмосфера:** Волшебная мастерская Санты на Северном полюсе: сани с подарками, горящий северо-западный камин, стол подарков, верстак эльфов и снег за окнами.
- **Режим / Геометрия:** `paste` · Рама `±470 × ±313 UU` · Свет `6/6` · Ветер: `G=0.0 архитектура` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-SHERWOODFOREST-L1/L2` · подушки: `AMB-DIORAMA-TAVERN`, `AMB-DIORAMA-WINTER` · споты: `DIO-SLEIGH-BELLS` (×0.28), `DIO-WOOD-CREAK` (×0.28), `DIO-GOLD-CLINK` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_SnowFlurries` @ `(-645, -190, 56)`, `NS_Diorama_SnowFlurries` @ `(645, -190, 56)`, `NS_Diorama_ArcaneSparks` @ `(20, -385, 42)`, `NS_Diorama_EmberRise` @ `(-285, -460, 36)`, `NS_Diorama_SunDustMotes` @ `(590, 110, 35)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Сани Санты** (`hs-san-sleigh`) | Нарядные красно-золотые сани у ёлки на севере по центру (lantern-4) | `(20, -385, 35)` R=64 | `0.51, 0.13` | `NS_Burst_GoldGlint` + `DIO-SLEIGH-BELLS` + 💡`lantern-4` | ⚡ Да | Волшебные бубенцы заливаются звоном и зажигают все гирлянды мастерской! + ⏱`DIO-SLEIGH-BELLS` |
| **Стол подарков** (`hs-san-gifts-w`) | Заваленный подарками и лентами верстак у западного окна сверху | `(-585, -135, 30)` R=68 | `0.11, 0.35` | `NS_Burst_GoldGlint` + `DIO-ARCANE-CHIME` | — | Из подарочной коробки вылетает рождественский сноп золотых звёздочек! |
| **Верстак игрушек** (`hs-san-bench-e`) | Алый столярный верстак эльфов и санки справа (lantern-5) | `(590, 110, 30)` R=68 | `0.92, 0.59` | `NS_Burst_SparkFlare` + `DIO-GOLD-CLINK` + 💡`lantern-5` | ⚡ Да | Механическая игрушка заводится с весёлым перезвоном и клубом пара |
| **Камин мастерской** (`hs-san-hearth-nw`) | Пылающий каменный очаг камина на северо-западной стене мастерской (lantern-3) | `(-285, -460, 32)` R=68 | `0.32, 0.07` | `NS_Burst_SparkFlare` + `DIO-TORCH-FLARE` + 💡`lantern-3` | — | Угли вспыхивают рождественским теплом с весёлым дымком из трубы |

### 28. `mcminnville-or` — McMinnville, OR (Unmatched Adventures: Tales to Amaze) (Wave 4 Co-Op)
- **Атмосфера:** Ночная ферма Макминнвилла 1950 года: парящая над полями изумрудная летающая тарелка НЛО, красный амбар, дом фермера и сверчки Орегона.
- **Режим / Геометрия:** `paste` · Рама `±570 × ±401 UU` · Свет `2/6` · Ветер: `Только листва` · Вода: `none`
- **Музыка и Эмбиент:** тема `MUS-MAP-BASKERVILLEMANOR-L1/L2` · подушки: `AMB-DIORAMA-RURAL` · споты: `DIO-UFO-HUM` (×0.28), `AMB-MARMOREAL-BIRD` (×1.0), `DIO-WOOD-CREAK` (×0.28)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_AlienSpores` @ `(5, -490, 55)`, `NS_Diorama_ElectricArc` @ `(5, -470, 42)`, `NS_Diorama_ChimneySmoke` @ `(405, -475, 50)`, `NS_Diorama_SunDustMotes` @ `(-695, -160, 42)`, `NS_Diorama_SunDustMotes` @ `(705, 80, 42)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Летающая тарелка НЛО** (`hs-mcm-ufo`) | Светящийся изумрудно-белый диск и луч НЛО строго по центру над северным полем | `(5, -468, 50)` R=58 | `0.50, 0.13` | `NS_Burst_UfoBeam` + `DIO-UFO-HUM` | ⚡ Да | Включается притягивающий луч НЛО — электромагнитный импульс бьёт в силосную башню! → 🔗`hs-mcm-silo-e` + ⏱`DIO-UFO-HUM` |
| **Красный амбар** (`hs-mcm-barn`) | Классический красный деревянный амбар на северо-западе | `(-430, -475, 40)` R=64 | `0.28, 0.13` | `NS_Burst_LeafFlurry` + `DIO-BIRD-FLUTTER` | — | Напуганные совы взлетают с крыши амбара под протяжный скрип ворот |
| **Фермерский дом** (`hs-mcm-farmhouse`) | Светящийся дом фермера и пикап на северо-востоке (lantern-1) | `(405, -475, 35)` R=64 | `0.70, 0.13` | `NS_Burst_SparkFlare` + `DIO-CAR-HORN-SHORT` + 💡`lantern-1` | ⚡ Да | Пикап мигает фарами и сигналит в сторону зависшего НЛО! + ⏱`DIO-CAR-HORN-SHORT` |
| **Восточная силосная башня** (`hs-mcm-silo-e`) | Металлическая силосная башня на краю тёмного леса справа | `(705, -175, 38)` R=75 | `0.88, 0.34` | `NS_Burst_ElectricZap` + `DIO-NEON-BUZZ` | — | Башня резонирует электромагнитной наводкой от притягивающего луча НЛО |

### 29. `point-pleasant` — Point Pleasant (Unmatched Adventures: Tales to Amaze) (Wave 4 Co-Op)
- **Атмосфера:** Загадочный Пойнт-Плезант 1966 года: багровые крылья Мотылька, ретро-вывеска DINER, купол TNT-бункера и туман над рекой Огайо.
- **Режим / Геометрия:** `paste` · Рама `±570 × ±401 UU` · Свет `3/6` · Ветер: `Только листва` · Вода: `river`
- **Музыка и Эмбиент:** тема `MUS-MAP-BASKERVILLEMANOR-L1/L2` · подушки: `AMB-DIORAMA-RURAL`, `AMB-DIORAMA-URBAN` · споты: `DIO-MOTH-FLUTTER` (×0.28), `DIO-NEON-BUZZ` (×0.28), `AMB-SOHO-FOGHORN` (×1.0)
- **Слой 1 — Атмосферный VFX:** `NS_Diorama_AlienSpores` @ `(-375, -475, 45)`, `NS_Diorama_ElectricArc` @ `(505, -475, 45)`, `NS_Diorama_RainStreaks` @ `(-700, 40, 72)`, `NS_Diorama_WaterSpray` @ `(-380, 485, 12)`, `NS_Diorama_WaterSpray` @ `(250, 485, 12)`
- **Слой 3 — Интерактивные хотспоты (4):**

| Хотспот | Ориентир в сцене | Координаты (UU) | K1 UV | Всплеск + SFX + Свет | Бой | Пасхалка 3-го клика |
|---|---|---|---|---|---|---|
| **Знак Мотылька** (`hs-pp-moth-w`) | Светящийся багровый знак с крыльями Мотылька слева на Мейн-стрит (lantern-2) | `(-375, -475, 40)` R=64 | `0.31, 0.13` | `NS_Burst_CrimsonOmen` + `DIO-MOTH-FLUTTER` + 💡`lantern-2` | ⚡ Да | Два рубиновых глаза вспыхивают над улицей, гася неон дайнера помехами! → 🔗`hs-pp-diner` + ⏱`DIO-MOTH-FLUTTER` |
| **Ретро-дайнер DINER** (`hs-pp-diner`) | Светящаяся ретро-вывеска «DINER» на северо-востоке улицы (lantern-1) | `(505, -475, 40)` R=64 | `0.75, 0.13` | `NS_Burst_CrimsonZap` + `DIO-NEON-BUZZ` | ⚡ Да | Вывеска дайнера искрит, а радио на секунду ловит таинственный багровый сигнал |
| **Купол зоны TNT** (`hs-pp-bunker-w`) | Заброшенный бетонный бункер и сосновый склон на западной окраине | `(-635, 95, 35)` R=56 | `0.14, 0.56` | `NS_Burst_LeafFlurry` + `DIO-MOTH-FLUTTER` | — | Ветви сосен тревожно вздрагивают — крылатая тень проносится над бункером! |
| **Река Огайо** (`hs-pp-ohio`) | Сумеречные воды реки Огайо под опорами Серебряного моста на юге | `(-380, 485, 10)` R=65 | `0.27, 0.92` | `NS_Burst_WaterSplash` + `DIO-WATER-SPLASH` | — | Речная волна бьётся о быки моста под далёкий туманный гудок баржи |

