# Независимый аудит системы погоды (29 карт) и план исправлений

**Итоговый статус:** **ОДОБРЕНО К РЕЛИЗУ (`APPROVED FOR SHIP`)** — единогласная приёмка в **Раунде 3** от всех 3 независимых аудиторов (**`29 / 29 PASS >= 8.5`**, средняя **8.99 / 10**, **`0` P0, `0` P1**).  
**Даты и раунды:** 2026-12-06 — **Раунд 1** (`#320`–`#322`, `0/29`) → **Раунд 2** (`#347`–`#349`, `24/29`, `0` P0, `3` P1) → **Раунд 3 Финал** (`#358`–`#361`, **`29/29`**, `0` P0, `0` P1).  
**Контур проверки:** Unreal Engine 5.9 (реальные 1920×1080 K1-рендеры всех 29 карт, 8 глубоких мульти-состояний `deep/*` включая `sanctum-sanctorum:anomaly`, 13/13 водных `rain-check`, карты движения `weather-motion-diff`, 29 исходных WAV-ассетов и 37 записанных живых миксов `ue5-weather-audio-mix.wav`, 30/30 UE 5.9 Automation тестов, сборка `UnmatchedEditor Win64 Development`, исходный код C++ `S08Weather*` / `S08AudioDirectorComponent` / `S08FlowGameMode*` / `S08BoardActor` / `UmScreenPause` / `UmText`, конфиг `S08WeatherProfiles.json` и билдеры VFX/аудио).  
**Независимые аудиторы (Раунды 1 / 2 / 3):**
- `art-director-a` (`#321` / `#348` / `#359`) — слепой визуальный AAA-аудит карт **1–15** + 5 глубоких сьютов;
- `art-director-b` (`#320` / `#347` / `#361`) — слепой визуальный AAA-аудит карт **16–29** + 3 глубоких сьюта;
- `game-designer` (`#322` / `#349` / `#360`) — системный, геймдизайнерский, UX- и аудио-аудит **всех 29 карт**, рантайма и микса WAV.

---

## Раздел 1. Сводка независимого аудита (Раунд 1)

### 1.1. Сводные оценки Раунда 1

| Аудитор / срез | Охват | Средняя оценка (/10) | Диапазон (мин – макс) | Карт `>= 8.5 / 10` | Вердикт |
|---|---|:---:|:---:|:---:|---|
| Арт-директор A (`#321`) | Карты 1–15 | **5.12** (`5.1`) | `3.5` – `6.4` | **0 / 15** | **НЕ ПРИНЯТО** |
| Арт-директор B (`#320`) | Карты 16–29 | **4.70** (`4.7`) | `3.8` – `5.8` | **0 / 14** | **НЕ ПРИНЯТО** |
| **Сводно: Арт-директора (A + B)** | **Все 29 карт** | **4.92** (`4.9`) | `3.5` – `6.4` | **0 / 29** | **НЕ ПРИНЯТО** |
| Геймдизайнер (`#322`, карты 1–15) | Карты 1–15 | **6.67** (`6.7`) | `4.0` – `8.5` | 1 / 15 (`soho`) | **НЕ ПРИНЯТО** |
| Геймдизайнер (`#322`, карты 16–29) | Карты 16–29 | **6.61** (`6.6`) | `3.5` – `8.0` | 0 / 14 | **НЕ ПРИНЯТО** |
| **Сводно: Геймдизайнер** | **Все 29 карт** | **6.64** (`6.6`) | `3.5` – `8.5` | **1 / 29** | **НЕ ПРИНЯТО** |
| **Общий итог Раунда 1 (среднее АД и ГД)** | **Все 29 карт** | **5.78** (`5.8`) | `4.50` – `7.20` | **0 / 29 (по обоим)** | **ДОРАБОТКА (РАУНД 2)** |

### 1.2. Что работает хорошо (сильный фундамент)

1. **Чистая архитектура и изоляция `-Bench`:** world-free контроллер (`S08Weather.h/.cpp`), детерминированное поведение, бит-идентичная изоляция бенчмарка, отсутствие падений и утечек движка.
2. **Высокая тактическая читаемость игрового поля (29/29):** ячейки, границы зон, переходы, специальные иконки (порталы, стрелки, замочные скважины, конвейеры, маркеры возвышенностей, токены Marvel/Co-Op) и миниатюры читаются чисто на всех 29 картах (`ringDLPass = true`, `figLocalContrast >= 0.967`, `dE76 >= 24.46`, визуальная оценка читаемости поля `9.0–9.5 / 10`).
3. **Техническая гигиена исходного аудио-DSP (28 WAV):** бесшовные лупы всех 19 погодных бедов (шов `<= 0.2 dB`), идеальный баланс `L/R = 0.0 dB`, отсутствие клиппинга и паразитного высокочастотного шипения (`6–20 kHz <= 2.6%`), хорошо различимые тембры (`WTH-RAIN-HEAVY` vs `WTH-RAIN-ROOF` vs `WTH-ABYSS-PRESSURE` vs `WTH-FOG-LOW`).
4. **Визуальная фоточувствительная безопасность:** режим `bReducedMotion` корректно обнуляет визуальные вспышки и дуги молний.

### 1.3. Ключевой вердикт: почему Раунд 1 НЕ принят

Несмотря на крепкий технический каркас, **сама система погоды не проходит пользовательскую и AAA-приёмку** ни визуально (`0 / 29` у арт-директоров), ни по живому аудио-миксу и рантайм-логике (`1 / 29` у геймдизайнера; `0 / 29` по двойному порогу `>= 8.5`):

- **Критические пространственные и архитектурные пробои (`P0-01`, `P0-02`, `P0-03`):**
  - На **всех** `indoor_windowed` картах (`sanctum-sanctorum`, `the-bronze`, `santas-workshop`) и `semi_open` картах (`baskerville-manor`, `globe-theatre`) дождь, снег и туман льются **прямо внутрь помещений** (на ковры, рояль, диван, барные стойки, деревянные полы и крытые галереи), а `WeatherWetness` протекает в интерьеры.
  - Карты `the-raft` (открытая океанская палуба с волнами по всем 4 углам) и `heorot` (открытый снежный двор крепости вокруг зала) неверно классифицированы как `underground` и `indoor_windowed`, а гроза в `underground` (`king-solomons-mine`, `the-raft`) — это пустой no-op (`0` частиц, `0` грома, тот же аудио-бед, что у тумана, при выводе субтитра `[Надвигается гроза]`).
  - `NS_Weather_RainRipples` рисует вертикальные биллборды-«мишени» (`◎`) прямо на **сухих палубах кораблей, каменных набережных, деревянных рамках доски, 2D-арте поля и чёрных полях леттербокса**, игнорируя `waterBounds[].extent` в пользу 3D-сферы `110 uu`.
- **Системная невидимость и провал художественной выразительности (`P0-04`, `P0-05`, `P1-01`):**
  - Четыре наложенных бага (двойное возведение альфы в квадрат, спавн 30–70% частиц под плоскостью `ConceptPaste` `Z = -3`, короткий прогрев `0.8 с` при жизни частиц `3.0–6.2 с`, субпиксельная ширина капель `half_w = 0.036` под TAA, `MinFogStartDistanceUU = 2400` за сценой и зажатый `MaxMoodTintLumOutdoor = 0.12`) доводят туман (`8–12` частиц), снег (`24–38`), бриз (`20–28`) и дождь (`movSur>=8 = 0.11–0.55%`) почти до полной невидимости.
  - `blizzard` выглядит как редкие серые иглы дождя, а сигнатурные аномалии (`wild_hunt_aurora`, `ufo_ion_storm`, `arcane_maelstrom`) практически неотличимы от `clear` (дуги `ufo_ion_storm` невидимы и захардкожены в сине-белый цвет вместо изумрудного).
  - Игровая 3D-доска `M_MapBoard` темнеет в **2×–13× сильнее**, чем окружение `ConceptPaste`, из-за двойного затемнения (`dirIntensityMul` + `MapNightEVDelta`).
- **Критические сбои аудио-микса и рантайма (`P0-06`, `P0-07`, `P1-04`..`P1-11`):**
  - Все **18** настроенных `audio.spots` (включая 100% новых ассетов `WTH-BLIZZARD-GUST`) являются мёртвыми данными и никогда не воспроизводятся в игре.
  - Все 19 погодных бедов смастерены на `-38.0 LUFS-I` и в живом миксе UE 5.9 опускаются до `-42.4..-46.4 LUFS` (**на 18–24 дБ тише микса `-22.4..-27.4 LUFS-I`**), из-за чего погода почти не слышна, а LPF в помещениях и подземельях статистически неизмерим (`indoor_windowed >2 kHz = -11.2 dB / 922 Hz`, `underground = -12.6 dB / 864 Hz` против `outdoor = -13.3 dB / 726 Hz`).
  - Выявлены живые баги: срыв 1.5 с фейд-ина на 2-м кадре, мгновенный обрыв при переключении в `clear/off`, невыключаемая погода после `GAME_OVER`, отключение звука грома при `bReducedMotion`, преждевременный субтитр грома (до 2.75 с до звука) с затиранием VO героев, неработающий `Final Stand` из-за клэмпов `1.0`, дублирующийся гром базового эмбиента, идентичные чипы `Ясно`/`Выкл` в меню паузы, рассинхрон сида при передаче `marmoreal` из меню и порча `BaseSnapshot`.

---

## Раздел 2. Полная таблица оценок всех 29 карт (Раунд 1)

> **Примечание:** Оценки карт 1–15 выставлены `art-director-a` (`#321`), карт 16–29 — `art-director-b` (`#320`), оценки Геймдизайнера по всем 29 картам — `game-designer` (`#322`). В колонке «Укрытие» указана текущая классификация в `S08WeatherProfiles.json` (с пометкой ошибок; `hasWater*` означает флаг `hasWater: true` при отсутствии дождевых пресетов с рябью в пуле карты).

| № | Карта | Укрытие | Оценка Арт-директора (/10) | Оценка Геймдизайнера (/10) | Средняя | Главные выявленные недочёты |
|---:|---|---|:---:|:---:|:---:|---|
| 1 | `marmoreal` | `outdoor` | **5.5** | **7.0** | **6.25** | `overcast_breeze` (20 част.) и `arcane_maelstrom` (32 част., `dSurY=-2.3`) почти неотличимы от `clear`; частицы тонут под `Z=-3`; мёртвый спот `AMB-MARMOREAL-GUST` (`P0-06`); тихий бед (`P0-07`); рассинхрон сида при передаче из меню (`P1-11`). |
| 2 | `sarpedon` | `outdoor` (`hasWater`) | **4.0** | **8.0** | **6.00** | **P0:** `RainRipples` рисует мишени `◎` на сухой палубе корабля, пирсе, ящиках и рамке доски (`P0-03`); `overcast_breeze` невидим; в грозу ~15 тонких штрихов при просадке доски `dBrdY=-10.1` vs `dSurY=-3.9` (`P1-01`); мёртвый `DIO-WOOD-CREAK` (`P0-06`); тихие беды (`P0-07`). |
| 3 | `baskerville-manor` | `semi_open` | **3.5** | **6.5** | **5.00** | **P0:** дождь и `WeatherWetness` заливают интерьер библиотеки (диван, рояль, ковёр, полки), каминный зал и правую часть доски (`P0-01`); двойное затемнение доски (`mapY=76.4`, `dBrdY=-10.9`, `P1-01`); несинхронный базовый гром `AMB-BASKERVILLEMANOR-THUNDER` (`P1-09`); нет ряби в левом фонтане; тихие беды (`P0-07`). |
| 4 | `sherwood-forest` | `outdoor` (`hasWater`) | **4.5** | **7.0** | **5.75** | **P0:** `sherwood-brook-s` спавнит мишени `◎` на деревянной рамке, сухих камнях и в чёрном леттербоксе, правая часть ручья пуста (`P0-03`); ~10 тонких царапин дождя; затемнение доски (`mapY=82.2`); мёртвый `AMB-SHERWOODFOREST-RUSTLE` (`P0-06`); `motion-diff` снят в `clear` (`P2-01`); `default=clear` (`P2-04`). |
| 5 | `soho` | `outdoor` (`hasWater`) | **4.2** | **8.5** | **6.35** | **P0:** `soho-thames-s` рисует мишени `◎` поверх 2D-арта доски, рамки и лодки, левая половина Темзы пуста (`P0-03`); `heavy_fog` (8 част.) почти неотличим от `clear` (`P0-04`); доска темнеет в 2× сильнее окружения (`dBrdY=-13.0` storm / `-6.5` fog, `P1-01`); мёртвый `AMB-SOHO-FOGHORN` (`P0-06`); тихие беды (`P0-07`). |
| 6 | `azuchi-castle` | `outdoor` (`hasWater`) | **5.5** | **7.5** | **6.50** | `overcast_breeze` (20 част.) почти невидим (`P0-04`); **латентный P0 под дождём:** `azuchi-moat-s` (`Y=345 ± 110`) наезжает на сухой двор, каменную стену, рамку и юг доски (`P0-03`); беды тихие в миксе (`P0-07`). |
| 7 | `venice` | `outdoor` (`hasWater`) | **5.0** | **6.5** | **5.75** | `heavy_fog` (8 част.) неотличим от `clear` (`P0-04`); **латентный P0 под дождём:** `venice-canal-s/sw` залезают на рамку, доску, каменные ступени и аркаду (`P0-03`); анахроничный `AMB-SOHO-FOGHORN` + мёртвый спот (`P0-06`, `P2-04`); нет грозы, `default=clear`; `motion-diff` в `clear` (`P2-01`). |
| 8 | `globe-theatre` | `semi_open` | **4.5** | **6.0** | **5.25** | **P0:** `semi_open` спавнит 4-сторонний периметр внутри крытых 3-ярусных галерей вместо открытого центрального двора (`P0-01`); `heavy_fog` (8 част.) невидим (`P0-04`); нет шекспировской грозы, `clear=40%` (`P2-04`); `motion-diff` в `clear` (`P2-01`); тихие беды (`P0-07`). |
| 9 | `yukon` | `outdoor` (`hasWater`*) | **5.5** | **6.5** | **6.00** | Снегопад почти невидим (`37` част., мелкие белые точки теряются на снегу, `P0-04`); доска затемнена (`mapY=81.0`, `P1-01`); мёртвые `WTH-BLIZZARD-GUST` и `DIO-ICE-CRACK` (`P0-06`); тихие беды (`P0-07`); мёртвые `hasWater/waterBounds` без дождевых пресетов (`P2-05`). |
| 10 | `yukon-1900` | `outdoor` | **5.8** | **6.5** | **6.15** | `blizzard` выглядит как ~12–15 редких серых игл дождя вместо пушистой метели и позёмки (`P0-05`), 4 эмиттера `FogDrifts` невидимы, частицы падают под `Z=-3` (`P0-04`); мёртвые `WTH-BLIZZARD-GUST` и `DIO-ICE-CRACK` (`P0-06`); тихий бед (`P0-07`). |
| 11 | `heorot` | `indoor_windowed` *(ошибка -> `semi_open`)* | **5.2** | **4.5** | **4.85** | **P0:** ошибочное укрытие `indoor_windowed` — весь внешний снежный двор и река мертвы (`24` част. в 4 слотах, `heorot-door-n` смещён на `X=140`), `1350 Hz` LPF излишне глушит двор (`P0-02`); `blizzard` спавнит `FogDrifts` внутри зала (`P0-01`); мёртвый `WTH-BLIZZARD-GUST` (`P0-06`); невидимый снег (`P0-04`). |
| 12 | `hanging-gardens` | `outdoor` (`hasWater`) | **5.2** | **6.0** | **5.60** | `heavy_fog` (8 част.) неотличим от `clear` (`P0-04`); северный туман и `WTH-RAIN-LIGHT` не подходят Вавилону с водопадами (`P2-04`); **латентный P0/P1:** `hg-pool-s` смещён вправо, нет восточного бассейна (`P0-03`); `default=clear` (40%); `motion-diff` в `clear` (`P2-01`). |
| 13 | `king-solomons-mine` | `underground` | **5.8** | **4.0** | **4.90** | **P0:** `thunderstorm` (15%) — сломанный no-op (`0` частиц, `0` грома, тот же бед, что у тумана, но субтитр грозы, `P0-02`); сильное затемнение доски (`mapY=76.9`, `dBrdY=-9.5` vs `dSurY=-5.2`, `P1-01`); нулевой туман над подземным озером; мёртвый `DIO-ARCANE-CHIME` (`P0-06`); LPF неизмерим (`P0-07`). |
| 14 | `raptor-paddock` | `outdoor` | **6.2** | **7.5** | **6.85** | Живой дождь (`82` част.) еле виден на краю и летит под углом `\` **наперекрест** запечённому дождю `/` (`P1-03`, `P0-04`); мёртвый `DIO-ELECTRIC-ZAP` (`P0-06`); несинхронный базовый гром (`P1-09`); тихие беды (`P0-07`); пограничный `dE76 = 24.46`. |
| 15 | `t-rex-paddock` | `outdoor` | **6.4** | **8.0** | **7.20** | ~90% шторма даёт статика ConceptPaste, живой дождь (`143` част., `mov4=0.75%`) — ~10–14 тонких штрихов без углового покрытия (`P0-04`, `P1-02`); просадка `mapY=81.9` (`P1-01`); мёртвый `DIO-ELECTRIC-ZAP` (`P0-06`); базовый гром (`P1-09`); тихие беды (`P0-07`). |
| 16 | `hells-kitchen` | `outdoor` | **5.8** | **8.0** | **6.90** | ~6–8 едва заметных штрихов по краям (`ptcl=94`, `movSur>=8=0.55%`), canopy убит двойной альфой (`0.18²=0.032`), субпиксельный `half_w=0.036` съеден TAA (`P0-04`); `wetness=0.45` незаметен; несинхронный базовый гром (`P1-09`); тихие беды (`P0-07`). |
| 17 | `helicarrier` | `outdoor` | **4.5** | **7.0** | **5.75** | `overcast_breeze` на 100% невидим (`ptcl=20`, `P0-04`); на стальном авианосце в воздухе заспавнены берёзовые листья `T_Leaf_Birch_B` (`P1-03`), `windAllowed: false` отключает шейдерный ветер; мёртвый `DIO-ELECTRIC-ZAP` (`P0-06`); тихие беды (`P0-07`). |
| 18 | `navy-pier` | `outdoor` (`hasWater`) | **4.8** | **7.5** | **6.15** | `overcast_breeze` на 100% невидим (`ptcl=20`, `P0-04`); берёзовые листья на пирсе (`P1-03`); `navypier-dock-w` перекрывает деревянный пирс/павильоны вместо открытой воды на востоке и ЮЗ (`P0-03`); рябь не проверена (`P2-02`); мёртвый `AMB-SOHO-FOGHORN` (`P0-06`); тихие беды (`P0-07`). |
| 19 | `sanctum-sanctorum` | `indoor_windowed` | **4.2** | **5.5** | **4.85** | **P0:** фейковые слоты `sanctum-window-nw/ne` поливают дождём интерьер библиотеки (ковры, балконы, колонны), `wetness=0.85` течёт внутрь (`P0-01`); дождь за Печатью Вишанти еле виден; доска темнеет в 2× сильнее (`dBrdY=-10.5` vs `-5.0`, `P1-01`); `1300 Hz` LPF двойным образом глушит `WTH-RAIN-GLASS` и неизмерим (`P0-07`); мёртвый `DIO-ARCANE-CHIME` (`P0-06`); `default=clear`. |
| 20 | `the-raft` | `underground` *(ошибка -> `semi_open`)* | **5.5** | **3.5** | **4.50** | **P0:** худшее несоответствие укрытия — открытая морская палуба с волнами тегирована `underground` + `hasWater: false`; 25% `thunderstorm` даёт `0` VFX и `0` грома, все 3 активных пресета играют один и тот же утопленный бед `WTH-ABYSS-PRESSURE` (`P0-02`, `P0-07`); `motion-diff` в `clear` (`P2-01`). |
| 21 | `kaer-morhen` | `outdoor` | **5.2** | **7.0** | **6.10** | Снегопад почти невидим (`ptcl=38`, `movSur>=8=0.18%`, ~15 точек по краям, север/юг/canopy сухие из-за `0.8 с` прогрева и двойной альфы, `P0-04`); `wild_hunt_aurora` редкая (10%) и без сияния (`P0-05`, `P2-04`); мёртвые `WTH-BLIZZARD-GUST` и `DIO-ICE-CRACK` (`P0-06`); тихие беды (`P0-07`). |
| 22 | `fayrlund-forest` | `outdoor` | **4.0** | **7.5** | **5.75** | **P0:** под `heavy_fog` лес на 100% кристально прозрачен (`ptcl=8`, `movSur>=8=0.21%` — только светлячки и костёр): `MinFogStartDistanceUU=2400` за сценой, двойная альфа `0.148`, `MaxMoodTintLumOutdoor=0.12` (`P0-04`); мёртвый `DIO-ARCANE-CHIME` (`P0-06`); тихий бед (`P0-07`). |
| 23 | `streets-of-novigrad` | `outdoor` (`hasWater`) | **4.5** | **7.0** | **5.75** | **P0:** `novigrad-harbor-s` спавнит вертикальные овалы-мишени на сухой каменной набережной и деревянной лодке (`P0-03`); слабые серые штрихи грозы (`movSur>=8=0.12%`, `P0-04`); анахроничный `AMB-SOHO-FOGHORN` + мёртвый спот (`P0-06`, `P2-04`); `motion-diff` в `clear` (`P2-01`). |
| 24 | `naglfar` | `outdoor` (`hasWater`*) | **5.0** | **7.5** | **6.25** | **P0:** `blizzard` выглядит как редкие серые иглы дождя, а `wild_hunt_aurora` на 98% идентична `clear` (`dSurY=-2.3`, нет сияния, `P0-05`); доска темнеет в 2.2× сильнее (`dBrdY=-7.8` vs `-3.6`, `P1-01`); мёртвые `WTH-BLIZZARD-GUST`/`DIO-ICE-CRACK` (`P0-06`); тихий бед (`P0-07`); мёртвые `waterBounds` (`P2-05`). |
| 25 | `sunnydale-high` | `outdoor` | **5.4** | **6.5** | **5.95** | Крайне слабые штрихи дождя (`movSur>=8=0.27%`, `p99=1.7`, `P0-04`), залетают над крышей вырезанной библиотеки; просадка доски (`mapY=83.3`, `P1-01`); мёртвый `DIO-NEON-BUZZ` (`P0-06`); тихие беды (`P0-07`); `default=clear` (35%), слабый вес `hellmouth_crimson` (15%, `P2-04`); `motion-diff` в `clear` (`P2-01`). |
| 26 | `the-bronze` | `indoor_windowed` | **3.8** | **5.5** | **4.65** | **P0:** все 3 `windowSlots` льют резкие косые полосы дождя прямо на танцпол, бочки и бары внутри ночного клуба, а реальная внешняя южная аллея (`Y=+355..+420`) сухая, `wetness=0.85` течёт внутрь (`P0-01`); затемнение доски (`mapY=80.4`, `P1-01`); `1250 Hz` LPF неизмерим (`P0-07`); `clear=45%`, нет `hellmouth_crimson` (`P2-04`); `motion-diff` в `clear` (`P2-01`). |
| 27 | `santas-workshop` | `indoor_windowed` | **4.0** | **5.5** | **4.75** | **P0:** все 3 `windowSlots` сыплют снег внутрь мастерской на деревянный пол, минуя 3 огромных южных морозных окна (`Y=+355..+415`) и углы с елями, а `blizzard` спавнит `FogDrifts` внутри (`P0-01`); снег (`ptcl=27`) невидим (`P0-04`); высшая энергия `>2 kHz` (`-7.2 dB` / `1511 Hz`) при `1400 Hz` LPF (`P0-07`); мёртвый `WTH-BLIZZARD-GUST` (`P0-06`). |
| 28 | `mcminnville-or` | `outdoor` (`T2-LG`) | **4.3** | **7.0** | **5.65** | **P0:** `ufo_ion_storm` полностью провален — **0 видимых изумрудных дуг** (хардкод сине-белого + невидимость), **0 ионной дымки** (`dSurY=-0.4`, `movSur>=8=0.13%`, `P0-05`); `overcast_breeze` невидим (`P0-04`); широкие края/углы `T2-LG` пустые (`P1-02`); доска темнеет в 13× сильнее (`-5.2` vs `-0.4`, `P1-01`); берёзовые листья в ионной буре (`P1-03`); мёртвые `DIO-UFO-HUM`/`DIO-ELECTRIC-ZAP` (`P0-06`). |
| 29 | `point-pleasant` | `outdoor` (`T2-LG`, `hasWater`) | **4.8** | **7.5** | **6.15** | **P0:** на огромной карте `T2-LG` под `heavy_fog` всего **12 частиц тумана** (`movSur>=8=0.12%`), нет речного тумана над Огайо (`P0-04`, `P1-02`); аномалия Мотмана названа баффивской `hellmouth_crimson` (`P2-04`); мёртвый `DIO-NEON-BUZZ` (`P0-06`); рябь воды не проверена (`P2-02`); тихие беды (`P0-07`). |
| — | **ИТОГО / СРЕДНЕЕ (29 карт)** | **21 out / 2 semi / 4 ind / 2 und** | **4.92** | **6.64** | **5.78** | **0 / 29 карт прошли порог `>= 8.5` от обоих аудиторов (7 P0, 12 P1, 5 P2).** |

---

## Раздел 3. Реестр системных недочётов (P0 / P1 / P2)

### 3.1. Критические дефекты (P0 — блокеры приёмки)

#### `P0-01` — Протекание осадков, тумана и влажности (`WeatherWetness`) внутрь помещений (`indoor_windowed` и `semi_open`)
- **Источники:** `#320` (P0-1), `#321` (P0-2), `#322` (P1-6).
- **Затронутые карты:** `baskerville-manor`, `globe-theatre`, `sanctum-sanctorum`, `the-bronze`, `santas-workshop`, `heorot`.
- **Затронутые файлы:** `unreal/Unmatched/Source/Unmatched/S08/S08Weather.cpp` (`:1264, :1801-1851, :1942`), `unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json` (`:1135, :1712-1716, :1940-1944, :1978-1982`).
- **Корневая причина:**
  1. `S08Weather.cpp:1821-1851` обрабатывает `semi_open` идентично `outdoor` (все 4 края + полный canopy над доской), заливая библиотеку/рояль в `baskerville-manor` и крытые галереи в `globe-theatre`.
  2. `S08Weather.cpp:1801-1839` пропускает `NS_Weather_FogDrifts` (`bIsPrecip == false`) мимо ветки `IndoorWindowed`, спавня туман внутри `santas-workshop` и `heorot` при `blizzard`.
  3. Координаты `windowSlots` в `S08WeatherProfiles.json` расставлены поверх интерьеров (`sanctum-window-nw/ne` — несуществующие боковые окна; все 3 слота `the-bronze` — над танцполом/баром вместо южной уличной аллеи `Y=+355..+420`; все 3 слота `santas-workshop` — над внутренним полом вместо 3 южных морозных окон `Y=+355..+415`).
  4. `WeatherWetness` применяется без обнуления для `indoor_windowed` и внутренней зоны `semi_open`.
- **Владельцы:** `fix-config` (переразметка `windowSlots` строго по 1080p-рендерам; добавление `precipEdges`, `canopyMaxX`/`canopyHalf` для `baskerville-manor` и `globe-theatre`), `fix-cpp-runtime` (строгий запрет `FogDrifts=0` и `WeatherWetness=0` внутри `indoor_windowed`, поддержка пространственных масок `precipEdges`/`canopyMaxX`/`canopyHalf`).

#### `P0-02` — Ошибочная классификация укрытий (`heorot`, `the-raft`) и сломанный no-op `thunderstorm` в `underground` (`king-solomons-mine`, `the-raft`)
- **Источники:** `#322` (P0-2), `#320` (P1-8), `#321` (P1-3).
- **Затронутые карты:** `the-raft`, `heorot`, `king-solomons-mine`.
- **Затронутые файлы:** `unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json` (`:1405, :1471-1501, :1740-1770`), `unreal/Unmatched/Source/Unmatched/S08/S08Weather.cpp` (`:898-902, :1308`).
- **Корневая причина:**
  1. На реальном 1080p-рендере `the-raft` — открытая океанская палуба с волнами по всем 4 углам, а не подземелье; `heorot` — открытый снежный двор крепости викингов вокруг центрального зала (`semi_open`), а не `indoor_windowed` (к тому же `heorot-door-n` смещён на `X=140`).
  2. В `S08Weather.cpp:898-902, :1308` отключённая вспышка в `underground` одновременно убивает аудио грома (`ThunderEvents`), а все VFX-эмиттеры обнуляются (`emitters=0, liveParticles=0`), превращая `thunderstorm` в немой дубликат `heavy_fog` с ложным субтитром `[Надвигается гроза]`.
- **Владельцы:** `fix-config` (`heorot` -> `semi_open`, `allowBoardCanopy: false`, `lpfCutoffHz: 2600`; `the-raft` -> `semi_open`, `hasWater: true`, океанские `waterBounds`, `WTH-RAIN-METAL`, полный морской пул с `light_rain`/`thunderstorm`/`overcast_breeze`/`heavy_fog`/`abyssal_surge`; `king-solomons-mine` -> `bUndergroundSafe` подземный туман/пыль/капель), `fix-cpp-runtime` (разделить `bVisualFlashAllowed` и `bThunderAudioAllowed` для приглушённого грома при строго `VisualFlash == 0`; поддержка `bUndergroundSafe` слоёв VFX).

#### `P0-03` — `NS_Weather_RainRipples`: вертикальные биллборды-«мишени» (`◎`) и утечка ряби на сушу, рамки и доску
- **Источники:** `#320` (P0-2), `#321` (P0-1), `#322` (P2-2).
- **Затронутые карты:** `sarpedon`, `sherwood-forest`, `soho`, `streets-of-novigrad` (активные P0); `azuchi-castle`, `venice`, `navy-pier`, `hanging-gardens`, `point-pleasant`, `the-raft` (латентные/неполные `waterBounds`).
- **Затронутые файлы:** `tools/art/diorama/ue_build_weather_vfx.py` (`:629`), `/Game/EnvKit/FX/Weather/NS_Weather_RainRipples`, `unreal/Unmatched/Source/Unmatched/S08/S08Weather.cpp` (`:693-719, :1683`), `unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json`.
- **Корневая причина:**
  1. `NS_Weather_RainRipples` использует `spriteAlignment: "unaligned"` (биллборд к камере) и жёсткую двойную текстуру-мишень `T_Weather_RainRipple`.
  2. `S08Weather.cpp:709-710, :1683` отбрасывает `waterBounds[].extent` и подставляет жёсткий 3D-шар `User.Sphere Radius = 110.0f` (разброс по Z и на `±110 uu` за границы воды).
  3. Географические ошибки в `waterBounds` (`sarpedon-sea-e` на корабле/пирсе, `soho-thames-s` на доске/лодке, `venice-canal-sw` на аркаде, `azuchi-moat-s` на гравии, `navypier-dock-w` на деревянном пирсе, `novigrad-harbor-s` на каменной набережной, отсутствие восточного бассейна `hanging-gardens`).
- **Владельцы:** `fix-vfx-audio` (плоскость XY `CustomFacingVector = (0,0,1)`, натуралистичная мягкая текстура `T_Weather_RainRipple`, точный параметр бокса/радиуса), `fix-cpp-runtime` (соблюдение `waterBounds[].extent` через компактный радиус/тайлинг по вытянутым каналам на `Z=+4..+8`, отказ от 110 uu сферы), `fix-config` (пиксельно точные `waterBounds` по 1080p-рендерам на всех `hasWater`-картах + проверка в валидаторе на отсутствие пересечения с `frameHalf`).

#### `P0-04` — Системная невидимость и «голодание» погодных VFX на всех 29 картах
- **Источники:** `#320` (P0-3), `#321` (P0-3), `#322` (P2-1, P2-2).
- **Затронутые карты:** Все 29 карт (наиболее критично — `heavy_fog` с 8–12 частицами, `snowfall` с 24–38, `overcast_breeze` с 20–28, тонкий дождь `movSur>=8 = 0.11–0.55%`).
- **Затронутые файлы:** `unreal/Unmatched/Source/Unmatched/S08/S08Weather.h` (`:46, :58, :64-67`), `unreal/Unmatched/Source/Unmatched/S08/S08Weather.cpp` (`:176-178, :290, :455, :467, :1684-1692, :1827-1832, :1905, :1968-1984`), `tools/art/diorama/ue_build_weather_vfx.py` (`:216` и др.).
- **Корневая причина (5 суммирующихся дефектов):**
  1. Двойное умножение альфы (`S08Weather.cpp:455` `User.Alpha = Alpha` + `:467` `User.Color.A *= Alpha`), превращающее `0.58` тумана в `0.148`, а `0.18` canopy — в `0.032`.
  2. Низкая высота спавна (`Z=95..125` со сферой `185 uu` и `Gravity=-980`; `FogDrifts` на `Z=38` со сферой `140 uu`) — 30–70% частиц рождаются или проваливаются ниже плоскости `ConceptPaste` (`Z=-3`).
  3. Урезанный прогрев `BenchSimTicks = 24` (`0.8 с`) при времени жизни частиц `3.0–6.2 с`.
  4. Субпиксельная ширина капель `half_w = 0.036` (`<0.6 px` на K1), уничтожаемая TAA.
  5. `MinFogStartDistanceUU = 2400` расположен за сценой (`1100–1300 uu`, к тому же HeightFog скрыт `ConceptPaste` на 28/29 карт), а `MaxMoodTintLumOutdoor = 0.12f` давит цвет дымки `MistColor` в почти чёрный.
- **Владельцы:** `fix-cpp-runtime` (устранить двойную альфу, поднять Z спавна: осадки `220..300`, `FogDrifts +50..+75`, `Wind +80..+110`; увеличить `BenchSimTicks` `24 -> 96`; поднять `MaxMoodTintLumOutdoor` `0.12 -> 0.28..0.32`), `fix-vfx-audio` (утолщить `T_Weather_RainStreak` до `half_w ~ 0.09–0.14`, усилить `NS_Weather_RainLight`/`RainHeavy`, `NS_Weather_SnowGentle` 2.5–3×, `NS_Weather_FogDrifts` `OpacityMul 0.60–0.75` и спрайты `220–380 uu`).

#### `P0-05` — Провал визуальной идентичности `blizzard` и сигнатурных аномалий (`wild_hunt_aurora`, `ufo_ion_storm`, `arcane_maelstrom`)
- **Источники:** `#320` (P0-4), `#321` (`marmoreal`, `yukon-1900`), `#322` (P2-1).
- **Затронутые карты:** `yukon-1900`, `naglfar`, `kaer-morhen`, `mcminnville-or`, `marmoreal`, `sanctum-sanctorum`, `fayrlund-forest`.
- **Затронутые файлы:** `tools/art/diorama/ue_build_weather_vfx.py` (`:691-728`), `unreal/Unmatched/Source/Unmatched/S08/S08Weather.cpp` (`:1742`), `unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json` (`:756`).
- **Корневая причина:** `NS_Weather_Blizzard` использует жёсткие серые иглы без слоистых снежинок и позёмки; `wild_hunt_aurora` не имеет полярной завесы; `S08Weather.cpp:1742` хардкодит сине-белый цвет дуги `(0.75, 0.88, 1.0)` вместо изумрудного `[0.45, 1.80, 1.15]` из JSON, и ионные дуги/дымка на `mcminnville-or` невидимы; `arcane_maelstrom` не выделяется от `clear`.
- **Владельцы:** `fix-vfx-audio` (многослойный снежный `NS_Weather_Blizzard`, новые системы `NS_Weather_AuroraVeil` и `NS_Weather_IonArc` / `User.Color` на `NS_Weather_LightningArc`), `fix-config` (подключение новых ассетов к аномалиям), `fix-cpp-runtime` (уважать цвет/систему дуги аномалии и повышенный лимит `MistColor`).

#### `P0-06` — 100% игнорирование `audio.spots` в рантайме (все 18 погодных спотов и новые `WTH-BLIZZARD-GUST` мертвы)
- **Источники:** `#322` (P0-1).
- **Затронутые карты:** Все карты с `audio.spots` в `S08WeatherProfiles.json` (включая `WTH-BLIZZARD-GUST_01..03`, `DIO-ICE-CRACK`, `DIO-ELECTRIC-ZAP`, `AMB-SOHO-FOGHORN`, `DIO-NEON-BUZZ`, `DIO-UFO-HUM`, `DIO-ARCANE-CHIME`, `DIO-WOOD-CREAK`, `AMB-MARMOREAL-GUST`, `AMB-SHERWOODFOREST-RUSTLE`).
- **Затронутые файлы:** `unreal/Unmatched/Source/Unmatched/S08/S08Weather.h` (`:258-302`), `unreal/Unmatched/Source/Unmatched/S08/S08Weather.cpp` (`:414, :777, :889, :1295-1305`), `unreal/Unmatched/Source/Unmatched/S08/S08AudioDirectorComponent.h/.cpp`, `S08FlowGameModeAudio.cpp`.
- **Корневая причина:** `FS08WeatherAudioSpec::Spots` парсится, но не планируется в `FS08WeatherController::Tick`, не передаётся через `FS08WeatherFrameState` и не проигрывается в `AudioDirector`.
- **Владелец:** `fix-cpp-runtime` (детерминированные таймеры спотов в контроллере, `SpotEvents` в `FS08WeatherFrameState`, воспроизведение через `PlayFilteredBankSfx` с учётом `Ambience`-шины, `AmbDuck` и LPF).

#### `P0-07` — Погодные аудио-беды утоплены на 18–24 дБ под миксом UE 5.9, а indoor/underground LPF неизмерим
- **Источники:** `#322` (P0-3).
- **Затронутые карты:** Все 29 карт (особенно `indoor_windowed` `>2 kHz = -11.2 dB` / `922 Hz`, `santas-workshop` `-7.2 dB` / `1511 Hz`, `sanctum-sanctorum` двойное приглушение `WTH-RAIN-GLASS`, `underground` `-12.6 dB` / `864 Hz`).
- **Затронутые файлы:** `tools/audio/weather_audio_build.py` (`:57`), `/Game/Audio/Weather/*`, `S08WeatherAudioBankData.inl`, `S08AudioDirectorComponent.cpp` (`:375, :409`), `S08FlowGameModeAudio.cpp` (`:357`), `S08WeatherProfiles.json`.
- **Корневая причина:** Таргет мастеринга `-38.0 LUFS-I` после `-4.4 dB` (`AmbiencePercent=60`), `-3..-4.8 dB` (`1/sqrt(N)`) и `-4 dB` боевого дакинга даёт `-42.4..-46.4 LUFS` под `-23 LUFS` музыкой и базовыми бедами.
- **Владельцы:** `fix-vfx-audio` (перемастеринг всех 19 лупов до `-30.5 ± 0.5 LUFS-I`, `TP <= -4.0 dBTP`, шов `<= 0.5 dB`, `|L-R| <= 0.5 dB`), `fix-cpp-runtime` (чистый гейн-стейджинг `WeatherBeds` и измеримое применение `SetLowPassFilterEnabled/Frequency`), `fix-config` (корректные `lpfCutoffHz`, исключающие двойное глушение `WTH-RAIN-GLASS`).

---

### 3.2. Высокоприоритетные дефекты (P1 — обязательны к исправлению в Раунде 2)

| ID | Дефект | Источники | Корневая причина и файлы | Затронутые карты | Владелец |
|---|---|---|---|---|---|
| **`P1-01`** | **Инвертированное затемнение доски:** `M_MapBoard` темнеет в 2×–13× сильнее `ConceptPaste` (`mapY` падает до `76.4–81.0`) | `#320` (P1-5), `#321` (P1-1) | `S08Weather.cpp:1891, :1926` + `S08WeatherProfiles.json`: на освещаемую 3D-доску суммируются `dirIntensityMul` (`0.72–0.86`) и отрицательный `MapNightEVDelta` (`-0.02..-0.08`), а unlit surround получает мягкий тинт | `sanctum-sanctorum`, `sarpedon`, `baskerville-manor`, `soho`, `king-solomons-mine`, `naglfar`, `mcminnville-or`, `the-bronze`, `yukon`, `sherwood-forest`, `t-rex-paddock`, `sunnydale-high` | `fix-config`, `fix-cpp-runtime` |
| **`P1-02`** | **Пустые углы и недостаточное покрытие периметра на широких картах `T2-LG`** | `#320` (P1-6), `#321` (P1-2) | `S08Weather.cpp:1827-1832`: лишь 4 точечные сферы по серединам сторон (`SphereRadius=140–185`), не масштабируемые под `FrameHalf.X > 500` (`569.7×401.0 uu`) | `mcminnville-or`, `point-pleasant` (критично); все `outdoor`-карты (углы) | `fix-cpp-runtime` |
| **`P1-03`** | **Несоответствие биома ветровых частиц (`T_Leaf_Birch_B` повсюду) и перекрещенный дождь на `raptor-paddock`** | `#320` (P1-7), `#321` (P1-2), `#322` (P2-4) | `MI_WEATHER_WIND_LEAF` захардкожен на берёзовые листья для всех карт; нет `windDirOverride` для совмещения живого дождя `\` с запечённым `/` на `raptor-paddock` | `helicarrier`, `navy-pier`, `sarpedon`, `mcminnville-or`, `soho`, `the-raft`; `raptor-paddock` | `fix-vfx-audio` (`NS_Weather_WindWisps`), `fix-config`, `fix-cpp-runtime` |
| **`P1-04`** | **`bReducedMotion` отключает звук грома вместе с визуальными вспышками** | `#322` (P1-1) | `S08Weather.cpp:1307-1308`: `bLightningAllowed` завязан на `!bReducedMotion` и блокирует `ThunderEvents` | Все карты с `thunderstorm` / молниями | `fix-cpp-runtime` |
| **`P1-05`** | **Срыв 1.5 с фейд-ина на 2-м кадре, мёртвый `StopWeatherAudio` fade-out, жёсткий обрыв VFX/аудио при переключении `WeatherMode` -> `clear/off`** | `#322` (P1-2) | `S08AudioDirectorComponent.cpp:328-331, :377, :414` (`\|\|` вместо `&&`, немедленный `DestroyAudioComp`, пропуск `AmbDuck`); `S08Weather.cpp:1296-1304, :1560, :1760, :2007-2017` (мгновенная очистка `Beds` и `ClearEmitters()` на 1-м кадре) | Все 29 карт (живое переключение в паузе/настройках) | `fix-cpp-runtime` |
| **`P1-06`** | **Погодное аудио, молнии и гром продолжают работать после `GAME_OVER`**, перебивая 2 с `FadeOut` в `AudioOnResult` | `#322` (P1-3) | `S08FlowGameModeAudio.cpp:940-942` vs `S08FlowGameMode.cpp:616, :618` (`TickBoardWeather` и `TickAudioRuntime` продолжают тикать при `Hud.bGameOver`) | Все 29 карт | `fix-cpp-runtime` |
| **`P1-07`** | **Субтитр `[Раскат грома]` появляется на вспышке (до 2.75 с раньше звука) и затирает активные реплики VO героев** | `#322` (P1-4) | `S08Weather.cpp:1346-1349`, `S08FlowGameModeAudio.cpp:1188-1209` (не привязан к `DueMs` отложенного `weather-thunder`, игнорирует `bVoPlaying` и `SubtitleUntilMs`) | Все карты с грозой / молниями | `fix-cpp-runtime` |
| **`P1-08`** | **Эскалация `Final Stand` (+20% при `<=25% HP`) незаметна из-за клэмпов `<= 1.0f`** | `#322` (P1-5) | `S08Weather.cpp:1253, :1262, :1275, :1298, :1865-1866` обрезают `AudioIntensity`, `LightBlendW`, `Alpha` и `Wind` по `1.0f` | Все 29 карт | `fix-cpp-runtime` |
| **`P1-09`** | **Конфликт базового эмбиента `AMB-BASKERVILLEMANOR-THUNDER` с системой погоды** (гром в `clear`/`off`/`fog` и дубль в грозу) | `#322` (P1-7) | `S08Ambience.cpp:45, :100, :104, :111`, `S08FlowGameModeAudio.cpp` | `baskerville-manor`, `raptor-paddock`, `t-rex-paddock`, `hells-kitchen` | `fix-cpp-runtime`, `fix-config` |
| **`P1-10`** | **Чипы меню паузы `Ясно` (`clear`) и `Выкл` (`off`) на 100% идентичны + рассинхрон с CLI `-S08Weather=`** | `#322` (P1-8) | `UI/UmScreenPause.cpp:174-178`, `S08Weather.cpp:1061-1072, :1250-1255`, `S08FlowGameModeUmPause.cpp:403` vs `S08FlowGameMode.cpp:413` | Все 29 карт (UI паузы) | `fix-cpp-runtime` |
| **`P1-11`** | **Рассинхрон RNG-сида при передаче `marmoreal` из меню в матч + порча `BaseSnapshot` в `UpdateWeather()`** | `#322` (P1-9) | `S08Weather.cpp:1488-1492` (`if (!bSameMap)`), `S08BoardActor.cpp:1714-1715` (повторный `CaptureLightBase` уже затемнённого света) | `marmoreal` (handover); все 29 карт (повторный `UpdateWeather`) | `fix-cpp-runtime` |
| **`P1-12`** | **`LanternFlickerMul` вычисляется, но никогда не применяется к `ConceptLights` / `ConceptAnim`** | `#320` (P1-8), `#322` (P2-2) | `S08Weather.h:130, :291`, `S08Weather.cpp:357, :1290` | Все карты с фонарями/светильниками (`soho`, `baskerville-manor`, `sanctum-sanctorum`, `the-raft`, `king-solomons-mine` и др.) | `fix-cpp-runtime` |

---

### 3.3. Полировка, аудио-тембр и QA-инструментарий (P2)

| ID | Дефект | Источники | Корневая причина и файлы | Затронутые карты | Владелец |
|---|---|---|---|---|---|
| **`P2-01`** | **`weather-motion-diff-960x540.jpg` снимается в `clear` вместо `activePreset`** на картах с `defaultPreset == "clear"` | `#320` (P2-9), `#321` (P2-1) | `tools/art/diorama/run_weather_qa_sweep.py` снимает diff движения на `defaultPreset`, а не на `activePreset` | `sherwood-forest`, `venice`, `globe-theatre`, `hanging-gardens`, `the-raft`, `streets-of-novigrad`, `sunnydale-high`, `the-bronze` и др. `clear`-default | `qa-rerun` |
| **`P2-02`** | **Карты `hasWater: true` без дождевого `activePreset` не проверяются визуально на рябь** + расширение метрик отчёта | `#320` (P2-10), `#321` | `tools/art/diorama/run_weather_qa_sweep.py` не снимает дополнительный дождевой кадр проверки `RainRipples` и не логирует спектральную метрику `>2 kHz` WAV / баланс `dBrdY` vs `dSurY` | `navy-pier`, `point-pleasant`, `azuchi-castle`, `venice`, `hanging-gardens`, `soho` и все `hasWater`-карты | `qa-rerun` |
| **`P2-03`** | **`WTH-THUNDER-CLOSE` не хватает резкого высокочастотного щелчка (`2–7 kHz`) перед раскатом** | `#322` (P2-3) | `tools/audio/weather_audio_build.py`: `WTH-THUNDER-CLOSE_01..03.wav` имеет центроид `90–97 Hz` (`0.0% >2 kHz`), в атаке `0–120 ms` лишь `4.9–7.7% >2 kHz`, пик на `205–283 ms` | Все карты с грозой | `fix-vfx-audio` |
| **`P2-04`** | **Тематический и весовой тюнинг 29-карточного ростера** (перекос `clear`, редкие аномалии, анахронизмы IP/биома) | `#322` (P2-4) | `S08WeatherProfiles.json`: `point-pleasant` использует баффивскую `hellmouth_crimson` (нужна `mothman_crimson`); анахроничный `AMB-SOHO-FOGHORN` в `venice` и `streets-of-novigrad`; нет `thunderstorm` в `globe-theatre`/`venice`; холодный туман и `WTH-RAIN-LIGHT` в `hanging-gardens`; 10/29 карт с `default=clear` и аномалии 10–15% | `point-pleasant`, `venice`, `streets-of-novigrad`, `globe-theatre`, `hanging-gardens`, `the-bronze`, `sunnydale-high`, `mcminnville-or`, `sherwood-forest`, `kaer-morhen`, `marmoreal`, `sarpedon` | `fix-config` (+ `fix-vfx-audio` при новом банке Мотмана) |
| **`P2-05`** | **Гигиена схемы и неиспользуемых параметров** (`yukon`/`naglfar` `hasWater`, клэмп `MaxCanopyAlphaSnow`, правила валидатора) | `#322` (P2-2), `#321` | `S08WeatherProfiles.json`, `tools/art/diorama/validate_weather_profiles.py`, `S08Weather.h:42-43` vs `S08Weather.cpp:290` (`0.30f` обрезалось до `0.25f`); опциональная рябь луж/фонтанов (`t-rex-paddock`, `sunnydale-high`, `baskerville-manor`) | `yukon`, `naglfar`, `baskerville-manor`, `sunnydale-high`, `t-rex-paddock`; валидатор | `fix-config`, `fix-cpp-runtime` |

---

### 3.4. Матрица распределения дефектов по владельцам

| Владелец | Закреплённые файлы | ID дефектов |
|---|---|---|
| **`fix-vfx-audio`** | `ue_build_weather_vfx.py`, `/Game/EnvKit/FX/Weather/*`, `weather-vfx-report.json`, `weather_audio_build.py`, `/Game/Audio/Weather/*`, `S08WeatherAudioBankData.inl`, `weather-audio-audit.json` | `P0-03`, `P0-04`, `P0-05`, `P0-07`, `P1-03`, `P2-03` (+ `P2-04` аудио-банк Мотмана при необходимости) |
| **`fix-config`** | `unreal/Unmatched/Config/ArtBoards/S08WeatherProfiles.json`, `tools/art/diorama/validate_weather_profiles.py` | `P0-01`, `P0-02`, `P0-03`, `P0-05`, `P0-07`, `P1-01`, `P1-03`, `P1-09`, `P2-04`, `P2-05` |
| **`fix-cpp-runtime`** | `S08Weather.h/.cpp`, `S08WeatherTests.cpp`, `S08BoardActor.h/.cpp`, `S08AudioDirectorComponent.h/.cpp`, `S08FlowGameMode*.h/.cpp`, `S08UserSettings.h/.cpp`, `UI/UmScreenPause.h/.cpp`, `S08LiveTune.h/.cpp`, сборка `UnmatchedEditor` | `P0-01`, `P0-02`, `P0-03`, `P0-04`, `P0-05`, `P0-06`, `P0-07`, `P1-01`, `P1-02`, `P1-03`, `P1-04`, `P1-05`, `P1-06`, `P1-07`, `P1-08`, `P1-09`, `P1-10`, `P1-11`, `P1-12`, `P2-05` |
| **`qa-rerun`** | `tools/art/diorama/run_weather_qa_sweep.py`, пересборка доказательной базы в `docs/art-pipeline/evidence/weather-qa-2026-12-06/` (29 карт + 8 deep + контакт-листы + отчёты) | `P2-01`, `P2-02` + полный живой прогон UE 5.9 Раунда 2 |

---

## Раздел 4. План исправлений и целевые критерии приёмки Раунда 2

### 4.1. Пошаговый план исправлений по владельцам

#### 1. `fix-vfx-audio` — Ассеты Niagara VFX и мастеринг аудио *(выполнено: `#336`, `#354`)*
- [x] **`P0-03` (`NS_Weather_RainRipples`):** перевести ориентацию спрайтов в горизонтальную плоскость XY (`M_Weather_RainRipple_Flat` + `ShapeLocation.NonUniformScale=[1,1,0]`), перерисовать `T_Weather_RainRipple` в мягкое натуралистичное полупрозрачное кольцо без «мишени `◎`», поддержать компактный параметр зоны спавна (`User.Sphere Radius`) и согласовать точное имя с `fix-cpp-runtime`.
- [x] **`P0-04` (Дождь, снег, туман):** расширить `T_Weather_RainStreak` (`half_w ~ 0.09–0.14`) с мягким сглаживанием против TAA, перевести спрайты в `FACE_CAMERA`, поднять плотность/размер `NS_Weather_RainLight` и `NS_Weather_RainHeavy`; усилить и смягчить `NS_Weather_SnowGentle` (органичные мягкие снежинки `[9.5..21]`, `#354`); поднять `MI_Weather_FogDrift` `OpacityMul` до `0.68`, размер спрайтов `220–380 uu` и базовый `SpawnRate`.
- [x] **`P0-05` & `P1-03` (Метель, аномалии и биомный ветер):** переделать `NS_Weather_Blizzard` в настоящую полярную метель (снежинки `T_Weather_Snowflake` + мягкая позёмка); создать **`NS_Weather_WindWisps`** (мягкие шёлковые воздушные потоки без берёзовых листьев, `#354`), **`NS_Weather_AuroraVeil`** (изумрудно-бирюзовая завеса для `wild_hunt_aurora`, `#354`), **`NS_Weather_IonArc`** (одиночная изумрудная HDR-дуга для `ufo_ion_storm.lightning.arcSystem`) и **`NS_Weather_IonCrackles`** (постоянные потрескивающие изумрудные ионные разряды по периметру для `mcminnville-or`). Соблюсти все жёсткие инварианты (`12/12` `NS_Weather_*`, `37/37` ассетов, `0` ошибок).
- [x] **`P0-07` & `P2-03` (Аудио-мастеринг):** перемастерить все 20 погодных бедов (19 существующих + новый **`WTH-ANOMALY-MOTHMAN`** / `SW_WTH_ANOMALY_MOTHMAN` для `mothman_crimson`) до **`-30.5 ± 0.0 LUFS-I`** (`TP <= -13.0 dBTP`, шов `<= 0.20 dB`, `|L-R| = 0.000 dB`); добавить резкий `2–7 kHz` whip-crack транзиент к `WTH-THUNDER-CLOSE_01..03` (`-22.0 LUFS-I`, `38.8–43.9% >2 kHz` в атаке `0–120 ms`). Пересобрать и провалидировать ассеты в UE 5.9 (`23` банка / `29/29` SoundWaves, `0` ошибок).

#### 2. `fix-config` — 29-карточный конфиг и валидатор *(выполнено: `#335`, `#341`, `#343`, `#345`, `#355`)*
- [x] **`P0-01` & `P0-02` (Укрытия и геометрия помещений):** перевести `heorot` -> `semi_open` (`allowBoardCanopy: false`, `lpfEnabled: true`, `lpfCutoffHz: 2600`); перевести `the-raft` -> `semi_open` (`hasWater: true`, 4 океанских угла в `waterBounds`, `WTH-RAIN-METAL`, `DIO-ELECTRIC-ZAP`, морской пул пресетов); задать пространственные маски для `baskerville-manor` (`precipEdges: ["west", "south"]`, `canopyMaxX: -10.0`, `waterBounds` на левый фонтан) и `globe-theatre` (`precipEdges: []`, `canopyCenter: [0, 10]`, `canopyHalf: [200, 165]`, `defaultPreset: "light_rain"`).
- [x] **`P0-01` (Переразметка `windowSlots` по 1080p-рендерам):** на `sanctum-sanctorum` удалить фейковые NW/NE-слоты и оставить только северную Печать Вишанти (`[0, -405]`); на `the-bronze` перенести слоты на внешнюю южную аллею (`Y=375`, `extent.Y=50`); на `santas-workshop` перенести слоты на 3 южных морозных окна (`Y=418/424` вне подоконника).
- [x] **`P0-03` (Пиксельно точные `waterBounds`):** проверить по 1080p-рендерам и исправить координаты/размеры на всех 13 активных водных картах (`sarpedon`, `sherwood-forest`, `soho`, `venice`, `navy-pier`, `azuchi-castle`, `hanging-gardens` с 3 бассейнами, `streets-of-novigrad`, `point-pleasant`, `the-raft`, `baskerville-manor`, `sunnydale-high`, `yukon` с `light_rain`); перевести замёрзший `naglfar` в `hasWater: false`, `waterBounds: []`.
- [x] **`P1-01`, `P1-03`, `P0-05`, `P2-04`, `P2-05` (Освещение, биомы, пулы, валидатор):** ослабить затемнение доски (`dirIntensityMul 0.86–0.94`, компенсация `mapNightEVDelta`, точный key-to-fill `light_rain` для `raptor-paddock`); добавить `windDirOverride: [1.5, 1.0, 1.0]` на `raptor-paddock`; перевести 15 нелесных карт на `NS_Weather_WindWisps`; привязать `NS_Weather_AuroraVeil`, `NS_Weather_IonArc`/`IonCrackles`, `indoorWindowSafe: true` для аномалий и `undergroundSafe: true` на `king-solomons-mine`; заменить `hellmouth_crimson` на `mothman_crimson` (`Багровый Мотылёк` / `Crimson Mothman`) в `point-pleasant`; убрать `AMB-SOHO-FOGHORN` из `streets-of-novigrad` и `venice`; смягчить `baseAmbDuckDb` (`-1.8 / -2.2 dB`); обновить `validate_weather_profiles.py` (`PASS`, `0` ошибок, `0` предупреждений).

#### 3. `fix-cpp-runtime` — Рантайм C++, аудио, UI, сборка и юнит-тесты *(выполнено: `#337`, `#356`)*
- [x] **VFX и пространственный рантайм (`P0-01`..`P0-05`, `P1-01`..`P1-03`, `P1-12`, `P2-05` + `R2-P1-1`..`R2-P1-3`):** убрана двойная альфа; подняты Z спавна и `BenchSimTicks` `24 -> 96`; добавлены 6- и 8-эмиттерные кольца с углами под `T2-LG`; строгое клиппирование/тайлинг `RainRipples` по `waterBounds[].extent`; поддержаны `precipEdges`, `canopyMaxX`/`canopyCenter`/`canopyHalf`, `windDirOverride`, `undergroundSafe`, `indoorWindowSafe`; строгая изоляция `indoor_windowed` (`FogDrifts=0`, `Wetness=0`, `bSuppressSurroundMistTint=true` для `IndoorWindowed` и yard-only `globe-theatre`, `PerWinRateScale=0.24`); дифференцированный `LumLiftWeight` (`0.16`/`0.34`/`0.48`); `+40 uu` вынос `AuroraVeil`; компенсация `ComputeBoardNightEvDelta`; `LanternFlickerMul` привязан к `ConceptLights`/`ConceptAnim` с жёсткой WCAG-блокировкой `= 1.0f` при `bReducedMotion || bFrozen`.
- [x] **Аудио, геймплей и UX (`P0-06`, `P0-07`, `P1-04`..`P1-11` + `R2-P2-1`, `R2-P2-2`):** реализован детерминированный планировщик `audio.spots` (`SpotEvents` + `PlayFilteredBankSfx`); развязаны `bVisualFlashAllowed` и `bThunderAudioAllowed` (`underground` + `bReducedMotion`); настроен баланс микса (`GS08WeatherBedMixBoost = 1.50f` / `+3.52 dB`, `N^0.35`, измеримый LPF); починены `ApplyWeatherAudio:462` (`&&`), `FadingWeatherBeds`, плавный 4-секундный переход к `clear/off`, остановка при `GAME_OVER`, синхронный субтитр грома по `DueMs` с защитой VO, разблокированный `Final Stand`, подавление `AMB-BASKERVILLEMANOR-THUNDER`, паритет `Clear` vs `Off` + i18n ключ `settings.graphics.weather.note` (`UI/UmText.cpp`), handover RNG-сида `marmoreal` и защита `BaseSnapshot`.
- [x] **Сборка и автоматические тесты:** `UnmatchedEditor Win64 Development` собран чисто (`58/58`, `0` ошибок); `UE 5.9 Automation` пройдены **`30 / 30 PASS`** (`0` ошибок, `0` предупреждений), включая расширенные регрессионные тесты `Unmatched.S08.Weather` (`4/4`) + `ConceptPaste` (`13/13`) + `Audio` (`7/7`) + `LiveTune` (`5/5`) + `Pause.Model` (`1/1`).

#### 4. `qa-rerun` — Исправление QA-харнесса и полный повторный прогон UE 5.9 *(выполнено: `#332`, `#346`, `#358`)*
- [x] **`P2-01` & `P2-02` (Доработка `run_weather_qa_sweep.py`):** `weather-motion-diff-960x540.jpg` всегда снимается на `activePreset` (`0/29` на `clear`); добавлены `bench-K1-rain-check-1920x1080.jpg` + `sheet_weather_water_rain_check.jpg` (`13/13` водных карт); добавлен `deep/sanctum-sanctorum:anomaly` с гейтом `indoorWindowSafe`; добавлены спектральные WAV-метрики `>2 kHz` / `dLUFS` / `dQuiet`, `liveParticles`, `lumaBalance` и гейт предупреждений движка.
- [x] **Полные живые прогоны Раунда 2 (`#346`) и Раунда 3 (`#358`) в UE 5.9:** перегенерированы все 8 `deep/*`, все 29 `maps/*`, все контакт-листы, все 37 WAV-миксов и `weather-qa-report.json` (`37/37` сессий PASS, `0` P0/P1, `0` ошибок/варнингов движка, `0` оставшихся процессов UE5).

---

### 4.2. Целевые критерии приёмки Раунда 2 (Pass Bar)

Раунд 2 считается **ПРИНЯТЫМ** только при одновременном выполнении **всех** следующих условий:

1. **Ноль открытых P0 и P1 дефектов:** все 7 групп `P0-01`..`P0-07` и все 12 дефектов `P1-01`..`P1-12` закрыты, подтверждены кодом, ассетами, тестами и живыми артефактами UE 5.9.
2. **Независимая оценка каждой из 29 карт `>= 8.5 / 10`:**
   - Арт-директор (`art-director-a` для 1–15, `art-director-b` для 16–29): **`>= 8.5 / 10` на каждой карте (`29 / 29 PASS`)**;
   - Геймдизайнер (`game-designer` для всех 29 карт): **`>= 8.5 / 10` на каждой карте (`29 / 29 PASS`)**.
3. **Реальная визуальная верификация в UE 5.9 на всех 29 картах (+ 8 `deep/*` + `rain-check` на водных картах):**
   - `29 / 29 PASS` в `weather-qa-report.json`, `0` ошибок и предупреждений движка;
   - Читаемость поля сохранена (`minAdjZoneDE76 >= 23`, `sur/map <= 0.78`, `mapClipPct <= 0.5%`, `ringDLPass = true`, `figLocalContrast >= 0.95`, доска не затемняется в 2×+ сильнее окружения);
   - Живая видимость погоды (`liveParticles > 0` на всех активных пресетах, чётко читаемый дождь/снег/метель/туман/бриз и выразительные сигнатурные аномалии);
   - `0` протечек дождя/снега/тумана/влажности внутрь `indoor_windowed` и закрытых частей `semi_open`;
   - Плоская водная рябь `NS_Weather_RainRipples` строго внутри водных границ (`0` артефактов на суше/рамках/доске/леттербоксе).
4. **Реальная аудио- и системная верификация в UE 5.9:**
   - Погодные беды отчётливо слышны поверх музыки, при этом не клиппируют (`TP <= -1.0 dBTP`), а LPF в `indoor_windowed` и `underground` даёт измеримое ослабление ВЧ `>2 kHz` в записанных `ue5-weather-audio-mix.wav`;
   - `audio.spots` (включая `WTH-BLIZZARD-GUST`), `WTH-THUNDER-CLOSE` с чётким щелчком, `bReducedMotion` (`flash == 0` при работающем громе), плавные фейды, `GAME_OVER` stop, синхронные субтитры с защитой VO, `Final Stand` и `Pause UI` подтверждены живыми записями и UE Automation тестами (`100% PASS`).

---

## Раздел 5. Финальные результаты Раунда 2 и Раунда 3 (ПРИНЯТО — 29 / 29 PASS)

### 5.1. Сводная динамика оценок и критериев (`Раунд 1 → Раунд 2 → Раунд 3 Финал`)

| Показатель | Раунд 1 (`#320`–`#322`) | Раунд 2 (`#347`–`#349`) | **Раунд 3 Финал (`#359`–`#361`)** | Прирост (`R1 → R3`) | Целевой порог | Статус |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Средняя оценка Арт-директора A (карты 1–15) | 5.10* | 8.81 | **8.97** | **+3.87** | `>= 8.5` (все 15) | **PASS (15/15)** |
| Средняя оценка Арт-директора B (карты 16–29) | 4.70 | 8.50* | **8.95** | **+4.25** | `>= 8.5` (все 14) | **PASS (14/14)** |
| **Средняя оценка Арт-директоров (все 29 карт)** | **4.92** | **8.66*** | **8.96** | **+4.04** | `>= 8.5` (все 29) | **PASS (29/29)** |
| **Средняя оценка Геймдизайнера (все 29 карт)** | **6.64** | **8.69** | **9.02** | **+2.38** | `>= 8.5` (все 29) | **PASS (29/29)** |
| **Общая средняя по 29 картам (АД + ГД)** | **5.78** | **8.68** | **8.99** | **+3.21** | `>= 8.5` | **PASS** |
| **Двойной проход `>= 8.5` от обоих аудиторов** | **0 / 29** | **24 / 29** | **29 / 29** | **+29 карт** | **29 / 29** | **PASS (100%)** |
| Открытые дефекты `P0` / `P1` | `7` / `12` | `0` / `3` | **`0` / `0`** | `-7` P0 / `-12` P1 | **`0` / `0`** | **PASS** |
| Живые сессии UE 5.9 QA (`deep` + `all29`) | с провалами | `37 / 37` PASS | **`37 / 37` PASS** | `0` logE / `0` logW | `37 / 37` PASS | **PASS** |
| UE 5.9 Automation тесты (`Weather` + смежные) | базовые | `30 / 30` PASS | **`30 / 30` PASS** | `+` R2/R3 регрессии | `100%` PASS | **PASS** |

> *Примечание по округлению:* в сводных заголовках отчётов `#359`/`#361` приведены округлённые значения `5.10` (`76.8 / 15 = 5.12` точно), `8.50` (`119.2 / 14 = 8.51` точно) и `8.66` (`251.4 / 29 = 8.67` точно). В Раунде 3 все итоговые средние совпадают точно до сотых: АД-A `134.5 / 15 = 8.97`, АД-B `125.3 / 14 = 8.95`, АД-все `259.8 / 29 = 8.96`, ГД `261.5 / 29 = 9.02`, общая `521.3 / 58 = 8.99`.

**Хронология итераций:**
- **Раунд 1 → Раунд 2 (`#335`–`#349`):** полностью закрыты **все 7 P0-блокеров** (`P0-01`..`P0-07`) и **12 P1-дефектов** Раунда 1; средняя оценка прыгнула с `5.78` до `8.68` (`24 / 29` dual PASS). Глубокий слепой аудит Раунда 2 выявил **3 хирургических P1** (`R2-P1-1`: утечка `LanternFlickerMul` под `bReducedMotion` в полосе WCAG 3–60 Гц; `R2-P1-2`: `0` VFX на аномалиях в `indoor_windowed`; `R2-P1-3`: меловое высветление `ParamMistColor` в помещениях/галереях и тёмных ночных картах) и 5 P2-улучшений (аудио-подъём `+3.52 dB`, мягкость `WindWisps`/`SnowGentle`/`AuroraVeil`, `the-bronze` аллея, `globe-theatre` двор, `Clear` паритет и `UmText`, `yukon`/`naglfar`/`the-raft`).
- **Раунд 2 → Раунд 3 (`#354`–`#361`):** все 3 хирургических P1 и все 5 P2 закрыты и подтверждены пересборкой UE 5.9, 30/30 тестами и полным живым прогоном `37/37` сессий (`#358`). Все 5 отстававших в Раунде 2 карт (`globe-theatre`, `king-solomons-mine`, `navy-pier`, `sanctum-sanctorum`, `the-bronze`) уверенно преодолели порог `>= 8.5` у обоих аудиторов — **единогласные `29 / 29 PASS` (`8.55–9.30` средние)**.

---

### 5.2. Полная таблица перепроверки всех 29 карт (`R1 → R2 → R3 Финал`)

> Точные оценки взяты из финальных протоколов `art-director-a` (`#359`, карты 1–15), `art-director-b` (`#361`, карты 16–29) и `game-designer` (`#360`, все 29 карт).

| № | Карта | Укрытие (R3) | Активный пресет (R3) | АД (`R1 → R2 → R3`) | ГД (`R1 → R2 → R3`) | Средняя R3 | Статус | Ключевые подтверждения Раунда 3 |
|---:|---|---|---|:---:|:---:|:---:|:---:|---|
| 1 | `marmoreal` | `outdoor` | `overcast_breeze` (+ `arcane_maelstrom`) | `5.5 → 8.7 →` **8.7** | `7.0 → 8.8 →` **9.0** | **8.85** | **PASS** | Выразительный `arcane_maelstrom` (`lp=376`), лепестки в `breeze`, `AMB-MARMOREAL-GUST` живой, `+1.30 LUFS / +1.60 dB quiet`, `R2-P1-1` WCAG-фикс. |
| 2 | `sarpedon` | `outdoor` (`hasWater`) | `overcast_breeze` (+ `thunderstorm`) | `4.0 → 8.8 →` **9.0** | `8.0 → 8.9 →` **9.1** | **9.05** | **PASS** | Шёлковые `WindWisps`, плоская рябь строго в воде (`0` на палубе/пирсе/рамке), `+0.77 dB quiet` в шторм, `WTH-THUNDER-CLOSE` whip-crack. |
| 3 | `baskerville-manor` | `semi_open` (`hasWater`) | `thunderstorm` | `3.5 → 9.0 →` **9.1** | `6.5 → 9.0 →` **9.2** | **9.15** | **PASS** | Библиотека/рояль/каминный зал **на 100% сухие**, ливень и рябь фонтана снаружи (`precipEdges W/S`, `canopyMaxX=-10`), `sur/map=0.595`, `+0.80 LUFS / +4.94 dB >2k`, базовый гром подавлен. |
| 4 | `sherwood-forest` | `outdoor` (`hasWater`) | `overcast_breeze` (+ `rain-check`) | `4.5 → 8.9 →` **8.9** | `7.0 → 8.9 →` **9.0** | **8.95** | **PASS** | Лесной бриз и дождь (`rain-check`), плоская рябь строго внутри ручья (`0` на рамке/в леттербоксе), живой `AMB-SHERWOODFOREST-RUSTLE`. |
| 5 | `soho` | `outdoor` (`hasWater`) | `heavy_fog` (+ `thunderstorm`) | `4.2 → 9.2 →` **9.2** | `8.5 → 9.2 →` **9.4** | **9.30** | **PASS** | **Эталон ростера:** густой викторианский туман (`lp=96`), плоская рябь по обеим половинам Темзы (`0` на доске/лодке), `+1.80 LUFS`, живой `AMB-SOHO-FOGHORN`. |
| 6 | `azuchi-castle` | `outdoor` (`hasWater`) | `overcast_breeze` (+ `rain-check`) | `5.5 → 8.6 →` **8.8** | `7.5 → 8.7 →` **8.9** | **8.85** | **PASS** | Яркие розовые лепестки сакуры (`[1.22, 0.72, 0.88]`), глубокий контраст двора (`sur/map=0.638`), плоская рябь строго во рву. |
| 7 | `venice` | `outdoor` (`hasWater`) | `overcast_breeze` (+ `rain-check`) | `5.0 → 8.8 →` **9.0** | `6.5 → 8.8 →` **9.0** | **9.00** | **PASS** | Шёлковые потоки ветра над Гранд-каналом, плоская рябь строго в воде (`0` на ступенях/гондоле), убран анахроничный `FOGHORN`, добавлена гроза. |
| 8 | `globe-theatre` | `semi_open` | `light_rain` | `4.5 → 8.0 →` **8.6** | `6.0 → 8.2 →` **8.7** | **8.65** | **PASS** | **Улучшено в R3:** крытые галереи **100% сухие и без туманной дымки** (`mov4=0.485%`), деликатный дождь (`lp=27`) строго в открытом дворе (`canopyHalf=[200, 165]`), добавлена шекспировская гроза (18%). |
| 9 | `yukon` | `outdoor` (`hasWater`) | `snowfall` (+ `rain-check`) | `5.5 → 8.7 →` **9.0** | `6.5 → 8.6 →` **8.9** | **8.95** | **PASS** | Мягкий органичный снег (`[9.5..21]`), добавлен `light_rain` (10%), активирующий плоскую рябь в южной реке, `+1.40 LUFS`, живые `BLIZZARD-GUST`/`ICE-CRACK`. |
| 10 | `yukon-1900` | `outdoor` | `blizzard` | `5.8 → 9.1 →` **9.1** | `6.5 → 9.0 →` **9.2** | **9.15** | **PASS** | **Витрина метели:** многослойная полярная буря (`lp=787`, пушистый снег + позёмка), чистая доска (`mapY=113.2`), живые `BLIZZARD-GUST` и `ICE-CRACK`. |
| 11 | `heorot` | `semi_open` | `snowfall` | `5.2 → 9.0 →` **9.2** | `4.5 → 9.0 →` **9.2** | **9.20** | **PASS** | Переведено в `semi_open`: обильный органичный снег (`lp=396`) во всём дворе викингов при **на 100% сухом медовом зале** (`allowBoardCanopy=false`), акустика `2600 Hz` LPF. |
| 12 | `hanging-gardens` | `outdoor` (`hasWater`) | `overcast_breeze` (+ `rain-check`) | `5.2 → 8.9 →` **8.9** | `6.0 → 8.8 →` **9.0** | **8.95** | **PASS** | Вавилонский бриз и террасный дождь (`WTH-RAIN-WATER`+`FOREST`), плоская рябь во **всех 3 бассейнах** (западном, центральном южном и новом восточном). |
| 13 | `king-solomons-mine` | `underground` | `heavy_fog` (+ `thunderstorm`) | `5.8 → 8.7 →` **8.9** | `4.0 → 8.1 →` **8.7** | **8.80** | **PASS** | **Улучшено в R3:** глубокий контраст пещеры (`sur/map 0.772→0.733`), `undergroundSafe` туман (`lp=90/54`), развязанный приглушённый гром при `flash=0`, слышимый микс (`+0.30..+0.40 LUFS / +0.89 dB quiet`). |
| 14 | `raptor-paddock` | `outdoor` | `light_rain` | `6.2 → 8.7 →` **9.0** | `7.5 → 8.8 →` **9.0** | **9.00** | **PASS** | Угол живого дождя `/` совмещён с запечённым (`windDirOverride=[1.5,1,1]`), глубокий изумруд джунглей (`sur/map 0.726→0.627`, `dE76=23.64`), живой `DIO-ELECTRIC-ZAP`, базовый гром подавлен. |
| 15 | `t-rex-paddock` | `outdoor` | `thunderstorm` | `6.4 → 9.1 →` **9.1** | `8.0 → 9.0 →` **9.2** | **9.15** | **PASS** | **Витрина грозы:** мощный юрский ливень (`lp=367`), чистая доска (`mapY=95.0`), добавлен `overcast_breeze` для паритета `Clear`, живой `ELECTRIC-ZAP` + whip-crack гром. |
| 16 | `hells-kitchen` | `outdoor` | `light_rain` | `5.8 → 8.6 →` **9.1** | `8.0 → 8.8 →` **9.1** | **9.10** | **PASS** | Восстановлены глубокие нуарные крыши (`sur/map 0.634→0.540`, `dSurY=+2.00`), чёткий дождь, `+0.70 LUFS / +1.39 dB tail`, базовый гром подавлен. |
| 17 | `helicarrier` | `outdoor` | `overcast_breeze` | `4.5 → 8.6 →` **9.0** | `7.0 → 8.7 →` **8.9** | **8.95** | **PASS** | Берёзовые листья заменены шёлковыми высотными `WindWisps` (`sur/map 0.750→0.717`), `WTH-RAIN-METAL`, живой `DIO-ELECTRIC-ZAP`. |
| 18 | `navy-pier` | `outdoor` (`hasWater`) | `overcast_breeze` (+ `rain-check`) | `4.8 → 8.3 →` **9.0** | `7.5 → 8.5 →` **8.9** | **8.95** | **PASS** | **Улучшено в R3:** исчез эффект «спидлайнов» — мягкие морские потоки над глубоким тёмно-синим оз. Мичиган (`sur/map 0.637→0.577`), плоская рябь строго в воде (`0` на пирсе), `+0.70 LUFS`. |
| 19 | `sanctum-sanctorum` | `indoor_windowed` | `light_rain` (+ `thunderstorm`, `anomaly`) | `4.2 → 7.6 →` **8.9** | `5.5 → 7.4 →` **8.8** | **8.85** | **PASS** | **Улучшено в R3:** `0` внутреннего тумана (`dSurY=-2.30/-2.46`, `mov4=0.43%`), тёплое дерево интерьера, дождь (`lp=330`) и искры `arcane_maelstrom` (`emit=2, lp=156`) строго за Печатью Вишанти, LPF `-4.63/-5.41 dB`. |
| 20 | `the-raft` | `semi_open` (`hasWater`) | `thunderstorm` | `5.5 → 8.9 →` **8.9** | `3.5 → 8.6 →` **9.0** | **8.95** | **PASS** | Переведено в `semi_open`: океанский шторм (`lp=482`), плоская рябь в волнах по 4 углам, `WTH-RAIN-METAL`, `DIO-ELECTRIC-ZAP` (вместо `WOOD-CREAK`), `+0.40 dB tail`. |
| 21 | `kaer-morhen` | `outdoor` | `snowfall` | `5.2 → 8.9 →` **9.2** | `7.0 → 9.0 →` **9.2** | **9.20** | **PASS** | Мягкий органичный альпийский снег (`lp=373`, без крупных «звёздочек»), 18% `wild_hunt_aurora`, живые `BLIZZARD-GUST`/`ICE-CRACK`, яркая доска (`mapY=99.5`). |
| 22 | `fayrlund-forest` | `outdoor` | `heavy_fog` | `4.0 → 8.7 →` **8.8** | `7.5 → 8.8 →` **9.0** | **8.90** | **PASS** | Атмосферные клубы сказочного лесного тумана (`lp=96`, `sur/map=0.647`, `dE=23.49`), 20% `arcane_maelstrom`, живой `DIO-ARCANE-CHIME`. |
| 23 | `streets-of-novigrad` | `outdoor` (`hasWater`) | `light_rain` | `4.5 → 8.7 →` **9.0** | `7.0 → 8.8 →` **9.0** | **9.00** | **PASS** | Глубокие ночные крыши (`sur/map 0.734→0.671`), косой дождь (`lp=248`), плоская рябь строго в канале (`0` на набережной/лодке), убран `AMB-SOHO-FOGHORN`. |
| 24 | `naglfar` | `outdoor` *(замёрзшая)* | `blizzard` (+ `wild_hunt_aurora`) | `5.0 → 8.8 →` **9.3** | `7.5 → 8.9 →` **9.3** | **9.30** | **PASS** | **Витрина ростера:** кинематографичная метель (`lp=868`, `9.4`), полярное сияние `AuroraVeil` вынесено `+40 uu` (`0` засвета белых ячеек), `hasWater: false`, паритет `Clear`. |
| 25 | `sunnydale-high` | `outdoor` (`hasWater`) | `overcast_breeze` (+ `rain-check`) | `5.4 → 8.6 →` **8.7** | `6.5 → 8.7 →` **8.9** | **8.80** | **PASS** | Глубокие ночные живые изгороди (`sur/map 0.563→0.539`), осенние листья (`lp=167`), плоская рябь в обоих фонтанах, 24% `hellmouth_crimson`, живой `DIO-NEON-BUZZ`. |
| 26 | `the-bronze` | `indoor_windowed` | `light_rain` | `3.8 → 7.3 →` **8.5** | `5.5 → 7.3 →` **8.6** | **8.55** | **PASS** | **Улучшено в R3:** `0` внутреннего тумана (`mov4 7.63%→0.54%`, `dSurY=-1.70`, `sur/map=0.555`), ровный дождь в южной аллее (`lp=179`, `Y=375`, `PerWinRateScale=0.24`), `hellmouth_crimson` `indoorWindowSafe`, LPF `-1.87 dB`. |
| 27 | `santas-workshop` | `indoor_windowed` | `snowfall` | `4.0 → 8.7 →` **9.0** | `5.5 → 8.6 →` **8.9** | **8.95** | **PASS** | 100% сухой и тёплый пол мастерской, мягкий органичный снег (`lp=495`) строго за 3 южными морозными окнами (`Y=418/424`, без наползания на подоконник), `+0.70 LUFS / -2.41 dB` LPF. |
| 28 | `mcminnville-or` | `outdoor` (`T2-LG`) | `overcast_breeze` (+ `ufo_ion_storm`) | `4.3 → 8.9 →` **9.2** | `7.0 → 9.0 →` **9.2** | **9.20** | **PASS** | **Витрина аномалии:** глубокие ночные сосны (`dSurY +9.6→+2.9`), шёлковые потоки ветра, эффектная изумрудная `ufo_ion_storm` (25%, `IonArc` + `IonCrackles` по всем углам `T2-LG`), живые `UFO-HUM`/`ELECTRIC-ZAP`. |
| 29 | `point-pleasant` | `outdoor` (`T2-LG`, `hasWater`) | `heavy_fog` (+ `rain-check`) | `4.8 → 8.6 →` **8.7** | `7.5 → 9.0 →` **9.2** | **8.95** | **PASS** | Аппалачский туман по широкому `T2-LG` (`sur/map=0.694`, `dE=32.89`), новая аномалия `mothman_crimson` + `WTH-ANOMALY-MOTHMAN`, плоская рябь на р. Огайо (`rain-check`). |
| — | **ИТОГО / СРЕДНЕЕ (29 карт)** | **21 out / 4 semi / 3 ind / 1 und** | **0 `clear`-default** | **`4.92 → 8.66 →` 8.96** | **`6.64 → 8.69 →` 9.02** | **8.99** | **29/29 PASS** | **Единогласное `29 / 29 PASS (>= 8.5)` от всех 3 независимых аудиторов (`0` P0, `0` P1).** |

---

### 5.3. Матрица 100% закрытия дефектов (Раунд 1 + Раунд 2 → Раунд 3 Финал)

#### A. Все 7 критических дефектов Раунда 1 (`P0-01`..`P0-07`)

| ID | Дефект | Статус | Затронутые файлы / фиксы | Подтверждение (посты, тесты и живые метрики UE 5.9) |
|---|---|---:|---|---|
| **`P0-01`** | Протекание осадков, тумана и `WeatherWetness` в `indoor_windowed` и `semi_open` | **CLOSED** | `S08WeatherProfiles.json` (переразметка `windowSlots` на `sanctum`, `the-bronze`, `santas-workshop`; `precipEdges`/`canopyMaxX`/`canopyHalf` на `baskerville-manor`, `globe-theatre`), `S08Weather.h/.cpp` (`FogDrifts=0`, `Wetness=0`, `bSuppressSurroundMistTint`), `validate_weather_profiles.py` | `#335`, `#337`, `#355`, `#356`, `#358`–`#361`: `canopy=0` на всех `indoor_windowed`/`heorot`, `0` протечек дождя/снега/тумана в 1080p, `S08WeatherTests` (`4/4` PASS). |
| **`P0-02`** | Ошибочные укрытия (`heorot`, `the-raft`) и мёртвый no-op `thunderstorm` в `underground` | **CLOSED** | `S08WeatherProfiles.json` (`heorot` & `the-raft` -> `semi_open`, `king-solomons-mine` `undergroundSafe` туман), `S08Weather.cpp` (развязка `bVisualFlashAllowed` и `bThunderAudioAllowed`, `Lpf<=900`, `bForceDistant=true`) | `#335`, `#337`, `#349`, `#358`–`#361`: `heorot` `lp=396` (`9.2/9.2`), `the-raft` `lp=482` (`8.9/9.0`), `king-solomons-mine` `lp=90/54` (`8.9/8.7`) с `flash=0` и приглушённым громом. |
| **`P0-03`** | `NS_Weather_RainRipples`: вертикальные «мишени `◎`» и разлёт по суше/рамкам | **CLOSED** | `ue_build_weather_vfx.py` (`M_Weather_RainRipple_Flat`, `T_Weather_RainRipple`, `NonUniformScale=[1,1,0]`), `S08Weather.cpp` (тайлинг по `waterBounds[].extent`, `Z=+6`), `S08WeatherProfiles.json` + валидатор (`0` пересечений с `frameHalf`) | `#335`, `#336`, `#337`, `#346`, `#358`: `13/13` активных водных карт визуально подтверждены в `sheet_weather_water_rain_check.jpg` (`0` артефактов на суше/рамках/лодках). |
| **`P0-04`** | Системная невидимость VFX (двойная альфа, `Z<-3`, `0.8 с` прогрев, TAA, `MistColor`) | **CLOSED** | `ue_build_weather_vfx.py` (`FACE_CAMERA` на 8 системах, утолщённый `T_Weather_RainStreak`, богатый `SnowGentle`/`FogDrifts`), `S08Weather.h/.cpp` (одинарная альфа, `Z=265/72/100`, `BenchSimTicks=96`, `MaxMoodTintLumOutdoor=0.30` с `LumLiftWeight`) | `#336`, `#337`, `#354`, `#356`, `#358`: `liveParticles` `29/29` активны (`min=27` в яме `globe-theatre`, `max=868`, `zeros=[]`), `AD` вырос `4.92 → 8.96`. |
| **`P0-05`** | Провал идентичности `blizzard` и аномалий (`wild_hunt_aurora`, `ufo_ion_storm`, `arcane_maelstrom`) | **CLOSED** | `ue_build_weather_vfx.py` (`NS_Weather_Blizzard` со снежинками, новые `NS_Weather_AuroraVeil`, `NS_Weather_IonArc`, `NS_Weather_IonCrackles`), `S08WeatherProfiles.json`, `S08Weather.cpp` (`arcSystem`/`arcColor`, `+40 uu` вынос `AuroraVeil`) | `#335`, `#336`, `#354`, `#356`, `#358`–`#361`: `naglfar` `9.3/9.3` (`lp=868`), `mcminnville-or` `9.2/9.2`, `yukon-1900` `9.1/9.2`, `marmoreal` `8.7/9.0`. |
| **`P0-06`** | 100% игнорирование `audio.spots` (`WTH-BLIZZARD-GUST` и др. 17 спотов мертвы) | **CLOSED** | `S08Weather.h/.cpp` (`SpotEvents` + детерминированные таймеры в `FS08WeatherController::Tick`), `S08FlowGameModeAudio.cpp` (`PlayFilteredBankSfx` с `AmbDuck` и LPF) | `#337`, `#349`, `#360`: все 17 спотов проверены по коду и 102/102 банков в `S08WeatherAudioBankData.inl`, покрыты в `S08WeatherTests.cpp` (`4/4` PASS). |
| **`P0-07`** | Погодные беды утоплены на `-18..-24 dB`, LPF неизмерим | **CLOSED** | `weather_audio_build.py` (20 бедов `-30.5 ± 0.0 LUFS-I`), `S08AudioDirectorComponent.cpp` (`GS08WeatherBedMixBoost=1.50f` / `+3.52 dB`, `N^0.35`), `S08WeatherProfiles.json` (`baseAmbDuckDb -1.8/-2.2 dB`, `lpfCutoffHz=1550` на `sanctum`) | `#336`, `#355`, `#356`, `#358`, `#360`: `37/37` WAV PASS (`maxPeak=-8.93 dBFS`, `0` клиппинга), `21/29 dLUFS>=0` & `23/29 dQuiet>=0`, чёткий LPF на 3/3 `indoor_windowed` (`-4.63/-5.41`, `-2.41`, `-1.87 dB >2 kHz`). |

#### B. Все 12 высокоприоритетных дефектов Раунда 1 (`P1-01`..`P1-12`)

| ID | Дефект | Статус | Затронутые файлы / фиксы | Подтверждение |
|---|---|---:|---|---|
| **`P1-01`** | Инвертированное затемнение доски `M_MapBoard` (2×–13× сильнее окружения) | **CLOSED** | `S08WeatherProfiles.json` (`dirIntensityMul 0.86–0.94`, `mapNightEVDelta`), `S08Weather.cpp` (`ComputeBoardNightEvDelta`) | `#335`, `#337`, `#358`: `lumaBalance worstBoardDrop = -3.453`, `imbal29 = []`, `imbalDeep = []`, `mapClipPct <= 0.001%`. |
| **`P1-02`** | Пустые углы и слабое покрытие широких карт `T2-LG` | **CLOSED** | `S08Weather.cpp` (6-эмиттерное кольцо на стандартных и масштабированное 8-эмиттерное кольцо с углами на `T2-LG` `FrameHalf.X > 500`) | `#337`, `#358`, `#361`: `mcminnville-or` `9.2/9.2`, `point-pleasant` `8.7/9.2` — все 4 угла покрыты. |
| **`P1-03`** | Берёзовые листья на авианосце/пирсе/НЛО + встречный дождь `raptor-paddock` | **CLOSED** | `ue_build_weather_vfx.py` (`NS_Weather_WindWisps`), `S08WeatherProfiles.json` (15 нелесных карт на `WindWisps`; `raptor-paddock` `windDirOverride: [1.5,1,1]`), `S08Weather.cpp` | `#335`, `#336`, `#354`, `#359`, `#361`: `helicarrier` `9.0`, `navy-pier` `9.0`, `raptor-paddock` `9.0` (совпадение угла `/`). |
| **`P1-04`** | `bReducedMotion` отключал звук грома | **CLOSED** | `S08Weather.cpp` (разделение `bVisualFlashAllowed = !bReducedMotion` и `bThunderAudioAllowed`) | `#337`, `#349`, `#358`: `8/8` deep `ReducedMotion=1` `flash==0` при работающем громе; `S08WeatherTests` PASS. |
| **`P1-05`** | Срыв 1.5 с фейд-ина, мёртвый `StopWeatherAudio`, резкий обрыв `clear/off` | **CLOSED** | `S08AudioDirectorComponent.cpp` (`FadingWeatherBeds`, `AmbDuck` на `InitVol`, `:462 &&`), `S08Weather.cpp` (плавный 4 с спад `FromPreset` аудио и эмиттеров) | `#337`, `#349`: проверено инспекцией кода и регрессионным тестом в `S08WeatherTests.cpp` (`4/4` PASS). |
| **`P1-06`** | Погода и гром продолжались после `GAME_OVER` | **CLOSED** | `S08FlowGameModeAudio.cpp` (`StopWeatherAudio(2.0f)`, очистка очереди `weather-thunder`, гарды `Hud.bGameOver \|\| Result`) | `#337`, `#349`: подтверждено независимым код-аудитом (`#349`). |
| **`P1-07`** | Субтитр грома опережал звук и затирал VO героев | **CLOSED** | `S08Weather.cpp`, `S08AudioDirectorComponent.cpp`, `S08FlowGameModeAudio.cpp` (вывод на `DueMs` + гард `!bVoPlaying && Now >= SubtitleUntilMs`) | `#337`, `#349`: подтверждено код-аудитом и `S08WeatherTests.cpp`. |
| **`P1-08`** | Эскалация `Final Stand` (+20%) обрезалась клэмпами `1.0` | **CLOSED** | `S08Weather.cpp`, `S08AudioDirectorComponent.cpp` (`AudioIntensity` до `1.25×`, `0.75×` интервалы, `1.15×` alpha, `1.35×` wind) | `#337`, `#349`: подтверждено код-аудитом и `S08WeatherTests.cpp`. |
| **`P1-09`** | Конфликт базового грома `AMB-BASKERVILLEMANOR-THUNDER` | **CLOSED** | `S08WeatherProfiles.json` (`suppressBaseThunder: true`), `S08FlowGameModeAudio.cpp` | `#335`, `#337`, `#349`: подтверждено на `baskerville-manor`, `raptor-paddock`, `t-rex-paddock`, `hells-kitchen`. |
| **`P1-10`** | Пауза `Ясно` vs `Выкл` идентичны + рассинхрон с CLI | **CLOSED** | `S08Weather.cpp` (`Clear` = мягкий бриз `0.55`), `UI/UmScreenPause.cpp`, `UI/UmText.cpp` (`settings.graphics.weather.note` EN/RU), `S08WeatherProfiles.json` (`overcast_breeze` на `naglfar`/`t-rex-paddock`) | `#337`, `#355`, `#356`, `#360`: `25/25` (100%) `outdoor`/`semi_open` карт различают `Clear` vs `Off`; `Pause.Model` (`1/1` PASS). |
| **`P1-11`** | Рассинхрон RNG-сида `marmoreal` handover + порча `BaseSnapshot` | **CLOSED** | `S08Weather.cpp` (проверка `LastSeed`/`LastGameId`), `S08BoardActor.cpp` (гарды `!bLightsCaptured`/`!bMapGradeCaptured`) | `#337`, `#349`: подтверждено независимым код-аудитом (`#349`). |
| **`P1-12`** | Неиспользуемый `LanternFlickerMul` | **CLOSED** | `S08BoardActor.cpp` (`ConceptAnim->UpdateFlicker`) + WCAG-гард `bReducedMotion` в Раунде 3 (`S08Weather.cpp`, `S08BoardActor.cpp`) | `#337`, `#356`, `#360`: работает в шторм и безопасно запирается в `1.0f` при `bReducedMotion`. |

#### C. Все 5 дефектов полировки и QA Раунда 1 (`P2-01`..`P2-05`)

| ID | Дефект | Статус | Затронутые файлы / фиксы | Подтверждение |
|---|---|---:|---|---|
| **`P2-01`** | `weather-motion-diff` снимался в `clear` вместо `activePreset` | **CLOSED** | `tools/art/diorama/run_weather_qa_sweep.py` | `#332`, `#346`, `#358`: `29/29` motion-diff на `activePreset` (`0/29` на `clear`). |
| **`P2-02`** | Нет `rain-check` на водных картах и спектральных/luma метрик в отчёте | **CLOSED** | `tools/art/diorama/run_weather_qa_sweep.py` (`bench-K1-rain-check`, `sheet_weather_water_rain_check.jpg`, WAV `>2 kHz`/`dLUFS`/`dQuiet`, `liveParticles`, `lumaBalance`, `sanctum:anomaly`) | `#332`, `#346`, `#358`: `13/13` водных карт + `37/37` WAV/luma в `weather-qa-report.json`. |
| **`P2-03`** | `WTH-THUNDER-CLOSE` без резкого щелчка `2–7 kHz` | **CLOSED** | `tools/audio/weather_audio_build.py` + `S08WeatherAudioBankData.inl` | `#336`, `#349`: `0–120 ms` атака `2064–2205 Hz`, `38.8–43.9% >2 kHz` (против `0.0%` у `THUNDER-DIST`). |
| **`P2-04`** | Тематический тюнинг ростера (`mothman_crimson`, `FOGHORN`, веса/`clear`) | **CLOSED** | `S08WeatherProfiles.json`, `weather_audio_build.py` (`WTH-ANOMALY-MOTHMAN`), `S08WeatherAudioBankData.inl` | `#335`, `#336`, `#355`, `#360`: `0` карт с `default=clear`, `6` аномалий (вкл. `mothman_crimson`), убраны анахронизмы, `DIO-ELECTRIC-ZAP` на `the-raft`. |
| **`P2-05`** | Гигиена схемы (`yukon`/`naglfar` `hasWater`, клэмп, валидатор) | **CLOSED** | `S08WeatherProfiles.json` (`yukon` + `light_rain`, `naglfar` `hasWater: false`), `validate_weather_profiles.py`, `S08Weather.cpp` | `#335`, `#355`, `#360`: `validate_weather_profiles.py` -> `PASS` (`0` ошибок, `0` предупреждений), `13/13` активных водных карт. |

#### D. Все 3 хирургических P1 и 5 P2 Раунда 2 (`R2-P1-1`..`R2-P1-3`, `R2-P2-1`..`R2-P2-5`)

| ID (R2) | Выявлено в Раунде 2 (`#347`–`#349`) | Статус | Затронутые файлы / фиксы Раунда 3 | Подтверждение Раунда 3 (`#354`–`#361`) |
|---|---|---:|---|---|
| **`R2-P1-1`** | **WCAG-регрессия мерцания:** `LanternFlickerMul` пульсировал `4.7+ Hz` при `bReducedMotion=true` | **CLOSED** | `S08Weather.cpp:1524-1529`, `S08BoardActor.cpp:1744-1765`, `S08WeatherTests.cpp:359-365` | `#356`, `#360`: `LanternFlickerMul == 1.0f` при `bReducedMotion \|\| bFrozen`, мгновенный возврат `Specs[I]`, покрыто автотестом (`30/30` PASS). |
| **`R2-P1-2`** | **`IndoorWindowed` аномалии без VFX:** `sanctum-sanctorum` (25%) и `the-bronze` (20%) давали `0` частиц | **CLOSED** | `S08Weather.h/.cpp` (`bIndoorWindowSafe`, `PerWinRateScale=0.24`), `S08WeatherProfiles.json` (`indoorWindowSafe: true`, `bronze-alley` `Y=375, extY=50`), `validate_weather_profiles.py`, `run_weather_qa_sweep.py` | `#355`, `#356`, `#358`, `#360`, `#361`: `deep/sanctum-sanctorum:anomaly` жив в UE 5.9 (`emit=2, lp=156, canopy=0`); `the-bronze` `lp=179` (`8.5/8.6`). |
| **`R2-P1-3`** | **Внутренний/галерейный туман и молочная дымка на тёмных картах:** `ParamMistColor` высветлял интерьеры и ночные фоны | **CLOSED** | `S08Weather.h/.cpp` (`bSuppressSurroundMistTint` для `IndoorWindowed` и yard-only `globe-theatre`; `LumLiftWeight = 0.16/0.34/0.48`), `S08WeatherProfiles.json` (`globe-theatre` `default=light_rain`, `canopyHalf=[200,165]`, `king-solomons-mine` `conceptTintScale=0.88`) | `#355`, `#356`, `#358`–`#361`: `sanctum` `dSurY=-2.30/-2.46`, `the-bronze` `dSurY=-1.70` (`mov4 7.63%→0.54%`), `globe-theatre` `sur/map=0.647` (`8.6/8.7`), `navy-pier` `0.577` (`9.0/8.9`), `hells-kitchen` `0.540` (`9.1/9.1`), `raptor-paddock` `0.627` (`9.0/9.0`), `king-solomons-mine` `0.733` (`8.9/8.7`). |
| **`R2-P2-1`..`5`** | Баланс аудио-микса (`+3.52 dB` / `-1.8..-2.2 dB` duck), i18n `UmText` + `Clear` паритет, `yukon`/`naglfar` вода, `the-raft` `ELECTRIC-ZAP`, мягкие `WindWisps`/`SnowGentle`/`AuroraVeil` и сдвиг `santas-workshop` | **CLOSED** | `ue_build_weather_vfx.py` (`#354`), `S08WeatherProfiles.json` + `validate_weather_profiles.py` (`#355`), `S08AudioDirectorComponent.cpp` + `UI/UmText.cpp` + `S08Weather.cpp` (`#356`) | `#354`–`#361`: все 5 пунктов подтверждены в UE 5.9 (`37/37` WAV, `1080p` рендеры, `21/29 dLUFS>=0`, `23/29 dQuiet>=0`, `0` засвета на `naglfar`, `0` наезда снега на подоконник `santas-workshop`). |

---

### 5.4. Живые метрики UE 5.9 и доказательная база Раунда 3 (`#358`)

- **Сборка и автоматика:** `UnmatchedEditor Win64 Development` (`58/58`, `0` ошибок); UE 5.9 Automation **`30 / 30 PASS`** (`0` ошибок, `0` предупреждений); `validate_weather_profiles.py` **`PASS`** (`8` пресетов, `6` аномалий, `29` карт, `12/12 NS_Weather_*`, `23/23 WTH-*`, `0` ошибок, `0` предупреждений); `weather-vfx-report.json` (`37/37` на диске, `ok=True`); `weather-audio-audit.json` (`23` банка / `29/29` SoundWaves, `0` проблем).
- **Живой прогон UE 5.9 (`docs/art-pipeline/evidence/weather-qa-2026-12-06/weather-qa-report.json`):**
  - **Статус сьютов:** `DEEP: 8 / 8 PASS` (вкл. `sanctum-sanctorum:anomaly`), `ALL29: 29 / 29 PASS`, **`37 / 37` сессий PASS**, `0` P0/P1, `0` ошибок движка, `0` отслеживаемых предупреждений, `0` оставшихся процессов UE5.
  - **Читаемость поля:** `min dE76 = 23.49` (`fayrlund-forest:heavy_fog`; `raptor-paddock = 23.64`, все `>= 23.0`), `max sur/map = 0.733` (`king-solomons-mine:heavy_fog`, все `<= 0.78`), `max mapClipPct = 0.001%` (`<= 0.5%`), `ringDLPass = 37 / 37`.
  - **VFX, баланс яркости и вода:** `liveParticles` `29 / 29` активны (`min = 27`, `max = 868`, `zeros = []`); `lumaBalance worstBoardDrop = -3.453`, `imbal29 = []`, `imbalDeep = []`; `13 / 13` водных карт проверены (`sheet_weather_water_rain_check.jpg`).
  - **Живой Audio Mixer (`37 / 37` WAV PASS):** `maxTruePeak = -8.9 dBTP` (`0` клиппинга/NaN, баланс `L/R`); `21 / 29 dLUFS >= 0` и `23 / 29 dQuiet >= 0` (`soho +1.80`, `yukon +1.40`, `marmoreal +1.30`, `baskerville +0.80 LUFS / +4.94 dB >2k`, `king-solomons-mine +0.30..+0.40 / +0.89 dB quiet`); измеримый LPF `>2 kHz` на всех 3 `indoor_windowed` (`sanctum -4.63/-5.41 dB`, `santas -2.41 dB`, `the-bronze -1.87 dB`).
- **Обновлённые сводные артефакты Раунда 3:** `weather-qa-report.json`, `sheet_weather_all29.jpg`, `sheet_weather_active_all29.jpg`, `sheet_weather_motion_all29.jpg`, `sheet_weather_water_rain_check.jpg`, все 8 `deep/<slug>/*` и все 29 `maps/<slug>/*`.

---

### 5.5. Итоговый вердикт приёмки (Раунд 3 — ФИНАЛ)

**ВЕРДИКТ: ПРИНЯТО / ОДОБРЕНО К РЕЛИЗУ (`APPROVED FOR SHIP`).**  
Система динамической погоды на всех 29 картах прошла полный цикл независимого слепого аудита (`Раунд 1 → Раунд 2 → Раунд 3`) и соответствует **всем** целевым критериям приёмки из Раздела 4.2:
- **`0` P0 и `0` P1 дефектов** (100% закрытие всех дефектов Раунда 1 и Раунда 2);
- **`29 / 29 PASS (>= 8.5 / 10)`** единогласно от `art-director-a` (`8.97`), `art-director-b` (`8.95`) и `game-designer` (`9.02`), итоговая средняя **`8.99 / 10`** (`+3.21` к Раунду 1);
- Полная живая визуальная, аудио- и автоматизированная верификация в **Unreal Engine 5.9** (`37/37` сессий, `37/37` WAV, `30/30` Automation тестов, `0` ошибок).
