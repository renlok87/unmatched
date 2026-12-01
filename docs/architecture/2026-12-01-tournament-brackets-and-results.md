# Турнирные сетки и результаты сквозного тестирования Unmatched (Brackets 1–3)

**Дата:** 2026-12-01  
**Базовый коммит:** `ef05d6772` (ветка `fix/admin-panel`)  
**Статус:** Все 3 параллельные турнирные сетки завершены; телеметрия агрегирована и перепроверена по исходному коду  
**Связанные документы:**
- Реестр верифицированных багов: `docs/architecture/2026-12-01-tournament-bug-list.md`
- Волновой план исправлений и релизные ворота: `docs/architecture/2026-12-01-tournament-bugfix-plan.md`

---

## 1. Executive Summary и методология

Для выявления скрытых дефектов правил, гонок многопользовательского бэкенда, проблем в данных PostgreSQL и регрессий упакованного Win64-клиента Unreal Engine 5 проведён **трёхуровневый турнир «каждый с каждым»** на базовом коммите `ef05d6772` по всем **84** записям героев БД и всем **5** реальным топологическим доскам.

### 1.1 Сводные показатели по трём уровням турнира

| Уровень (Bracket) | Контур исполнения | Прогоны / матчи | Нагрузка / объём | Завершено (`GAME_OVER`) | Сбои / краши | Главный итог |
|---|---|---:|---|---:|---:|---|
| **Bracket 1** — Production Engine 70×70 | Прямой запуск production-движка (`GameActionExecutor` + `GameInitializationService` + `replayGame`) + статический аудит БД/парсера/способностей | **2 485** матчей + **14** проб без карт = **2 499** | **341 379** команд движка, **182/182** проверок детерминизма `replayGame` (195.8 с на 8 шардах) | **2 484 / 2 485** (`99.96%`) | **1** дедлок (`seed=100419`), **0** throws, **0** инвариантов, **0** утечек приватности | Выявлен 1 P1-дедлок в `SchemeActionHandler`/`CardEffectExecutor` + системные аномалии БД Tier-2 и 23 stale-сайдкика |
| **Bracket 2** — Live GraphQL API 36×36 + `VS_AI` + Smoke | Живой NestJS + Apollo GraphQL + `GqlAuthGuard` + Prisma PostgreSQL + Redis (`:3001` для 2A/2B/2C, немодифицированный Docker `:3000` для 5-board smoke) | **630** PvP + **36** `VS_AI` + **14** проб без карт + **5** Docker `:3000` smoke = **685** *(+ 9 калибровочных)* | **79 904** официальных HTTP GraphQL-вызовов *(+ 864 в калибровке)*, **139/139** проверок журнала `eventsSince` | **671 / 671** игр (`100%`), **14 / 14** чистых отказов `startGame` | **0** HTTP non-200, **0** утечек, **2** lock-race 500 в калибровке, **24** живых события ghost-карты Houdini | Подтверждены 3 P1-дефекта (`GqlThrottlerGuard` IP-бакет, Houdini `Set the Stage`, Redis lock `INTERNAL_SERVER_ERROR`), `selectHero` zero-card UX и хвост латентности `>500 ms` |
| **Bracket 3** — UE5 Live Packaged Client | Реальный упакованный Win64 `Development` `Unmatched.exe` (`-RenderOffScreen`, 2 клиента на матч строго последовательно) ↔ Docker `:3000` | **18** матчей ростера UE5 + **1** бонусный non-UE5 = **19** матчей (**38** клиентских запусков) | **205** атак, **127** защит, **61** схема, **191** разрешённый бой, **62/63** 3D-фигур `TabletopMetal` live | **38 / 38** чистых выходов (`rc=0`), **7/19** `GAME_OVER` в окне 48–64 с, **19/19** сходимость `seq` | **0** крашей/Ensure/ассертов; **18** `LogMaterial: Error` на Soho (`6/6` клиентов) | 100% 3D-маппинг и `4/4` клипов на ростере UE5, 0 аудио/UMG-ошибок; выявлен P1-брак материалов/Nanite Soho + 4 P2 (HUD боя, Trick Локи, портреты, `RunS09Auto`) + 2 P3 |
| **ИТОГО (Официальный зачёт)** | Все 3 контура | **3 189** игровых сессий и API-проб + **14** engine-проб = **3 203** прогона *(3 175 полных матчей + 28 негативных проб)* | **341 379** команд + **79 904** GraphQL HTTP + **38** UE5-клиентов | **3 155 / 3 156** авто-матчей до `GAME_OVER` (`99.97%`) | **0** P0, **5** P1, **9** P2, **4** P3 (**18** уникальных `TBUG-*`) | См. `2026-12-01-tournament-bug-list.md` и `2026-12-01-tournament-bugfix-plan.md` |

### 1.2 Алгоритм формирования круговых сеток и 5 реальных досок

Обе круговые сетки (Bracket 1: `N = 70`, 69 раундов × 35 пар + раунд 70 зеркал; Bracket 2A: `N = 36`, 35 раундов × 18 пар) построены по **круговому алгоритму Бергера (Berger circle method)**, гарантирующему ровно одну встречу для каждой неупорядоченной пары героев $\binom{N}{2}$ без повторов:
- **Ротация досок:** `BOARDS[(roundIdx * 7 + matchIdx) % 5]` — даёт строго равномерную нагрузку по всем 5 доскам (ровно **497** матчей/доска в Bracket 1 и ровно **126** матчей/доска в Bracket 2A).
- **Чередование первого хода (seat alternation):** `(roundIdx + matchIdx) % 2 === 0 ? u1 : u2` в Bracket 1 и инверсия P1/P2 по чётности раунда в алгоритме Бергера в Bracket 2A.

**5 реальных топологических досок (`hasTopology = true`, 1 компонента связности, 0 недостижимых клеток, 0 асимметричных рёбер):**

| # | Доска (БД) | Профиль UE5 | Board ID (Prisma CUID) | Набор | Сетка | Клеток | Старты | Зон | Связность / дефекты графа |
|---:|---|---|---|---|---:|---:|---:|---:|---|
| 1 | `Marmoreal · original map` | `marmoreal-original` | `c121b47f8d6eb28daccb76d05` | `battle-of-legends-volume-one` | 7×6 | 31 | 4 | 8 | 1 комп., 0 ошибок графа |
| 2 | `Sarpedon · original map` | `sarpedon-original` | `c7fa64a26c29a0835f2383e63` | `battle-of-legends-volume-one` | 9×6 | 38 | 4 | 6 | 1 комп., 0 ошибок графа |
| 3 | `Baskerville Manor · authored map` | `baskerville-manor-authored` | `c925f5c36344a7239262d4c44` | `cobble-and-fog` | 6×5 | 26 | 2 | 5 | 1 комп., 0 ошибок графа *(только 1v1 старты)* |
| 4 | `Sherwood Forest · authored map` | `sherwood-forest-authored` | `c21e8cafc978d16d3f55accd4` | `robin-hood-vs-bigfoot` | 6×5 | 23 | 2 | 4 | 1 комп., 0 ошибок графа *(только 1v1 старты)* |
| 5 | `Soho · authored map` | `soho-authored` | `cc92745cc858c94223a24c9be` | `cobble-and-fog` | 9×5 | 29 | 2 | 7 | 1 комп., 0 ошибок графа *(только 1v1 старты)* |

---

## 2. Классификация ростера БД (84 героя / 880 карточных записей / 2 094 копии)

По результатам сверки PostgreSQL с `unreal/Unmatched/Config/Heroes/S08HeroesV2.json` (**63** 3D-фигуры, **0** несопоставленных слагов) все 84 записи таблицы `Hero` делятся на 3 чётких тира:

| Тир | Кол-во | Признак | Покрытие в UE5 (`S08HeroesV2.json` / `S08CardMedia.json`) | Способности движка | Парсер карт | Участие в турнирах |
|---|---:|---|---|---|---|---|
| **Tier-1: UE5 Playable** | **36** | Полностью собранные герои со своими 3D-фигурами, анимациями, сканами карт и аудио | **36 / 36** (63 3D-фигуры, 937 медиа-записей) | **36 / 36 (100%)** (`19` в `registerHeroAbilities` + `17` bespoke-модулей) | **35 / 36** на 100% + `Little Red` (1 wild-напоминание нативно в `little-red-basket.ts`) → **фактически 100%** | Bracket 1 (70×70), Bracket 2 (36×36 + `VS_AI`), Bracket 3 (18 матчей) |
| **Tier-2: Extended DB** | **34** | Записи в БД с колодами, ещё не подключённые в UE5-ростер | **0 / 34** (рендерятся как серый blockout + fallback-карты) | **14 / 34** (`41.2%`); **20 / 34** полностью `UNIMPLEMENTED` | **0 / 34** на 100% (**197** карт с 0 эффектов + **71** частичная, **387** `UNSUPPORTED`) | Bracket 1 (70×70), Bracket 3 Match 19 (`Deadpool` vs `Geralt of Rivia`) |
| **Tier-3: Zero-Card Stubs** | **14** | Злодеи/миньоны из *Unmatched Adventures* (`MINION`: 12, `VILLAIN`: 2), `card_rows == 0` | **0 / 14** | Не применимо (0 карт) | 0 карт | Bracket 1 (14 engine-проб), Bracket 2C (14 API-проб) |
| **ИТОГО** | **84** | — | **36** UE5-ready / **48** non-UE5 | **50 / 70** с колодой (`71.4%`) | **592 / 861** текстовых карт (`68.76%`) | 100% записей БД протестировано |

### 2.1 Полный состав тиров

- **Tier-1 UE5 Playable (36 героев):** `Achilles`, `Alice`, `Ancient Leshen`, `Angel`, `Annie Christmas`, `Beowulf`, `Bigfoot`, `Blackbeard`, `Bloody Mary`, `Bruce Lee`, `Chupacabra`, `Dr. Jill Trent`, `Dracula`, `Golden Bat`, `Hamlet`, `Harry Houdini`, `Invisible Man`, `Jekyll & Hyde`, `King Arthur`, `Little Red`, `Loki`, `Medusa`, `Muhammad Ali`, `Nikola Tesla`, `Oda Nobunaga`, `Pandora`, `Robin Hood`, `Shakespeare`, `Sherlock Holmes`, `Sinbad`, `Sun Wukong`, `The Genie`, `The Wayward Sisters`, `Titania`, `Tomoe Gozen`, `Yennenga`.
- **Tier-2 Extended DB (34 героя):** `Black Panther`, `Black Widow`, `Buffy`, `Bullseye`, `Ciri`, `Cloak Dagger`, `Daredevil`, `Deadpool`, `Doctor Strange`, `Donatello`, `Dr. Sattler`, `Elektra`, `Eredin`, `Geralt of Rivia`, `Ghost Rider`, `Krang`, `Leonardo`, `Luke Cage`, `Michelangelo`, `Moon Knight`, `Ms. Marvel`, `Philippa`, `Raphael`, `Raptors`, `Robert Muldoon`, `She Hulk`, `Shredder`, `Spiderman`, `Spike`, `Squirrel Girl`, `T. Rex`, `Willow`, `Winter Soldier`, `Yennefer & Triss`.
- **Tier-3 Zero-Card DB Rows (14 записей):**

| # | Имя | Slug | Hero ID (CUID) | FighterType | HP | Набор | Карт в БД |
|---:|---|---|---|---|---:|---|---:|
| 1 | Ant Queen | `ant-queen` | `cmq7d5h7l0019wiosjq9osl7f` | `MINION` | 10 | Adventures: Tales to Amaze | 0 |
| 2 | Baxter Stockman | `baxter-stockman` | `cmq7d5h700013wiosn6yi1472` | `MINION` | 10 | Adventures: Teenage Mutant Ninja Turtles | 0 |
| 3 | Bebop & Rocksteady | `bebop-rocksteady` | `cmq7d5h6x0012wiosikuoa8ko` | `MINION` | 10 | Adventures: Teenage Mutant Ninja Turtles | 0 |
| 4 | Blob | `blob` | `cmq7d5h7h0018wios7gtrtbg0` | `MINION` | 10 | Adventures: Tales to Amaze | 0 |
| 5 | Jersey Devil | `jersey-devil` | `cmq7d5h7e0017wiose9lmhfk5` | `MINION` | 10 | Adventures: Tales to Amaze | 0 |
| 6 | Leatherhead | `leatherhead` | `cmq7d5h6t0011wioshxkqc5io` | `MINION` | 10 | Adventures: Teenage Mutant Ninja Turtles | 0 |
| 7 | Martian Invader | `martian-invader` | `cmq7d5h6c000wwiosl5lwahtr` | `VILLAIN` | 10 | Adventures: Tales to Amaze | 0 |
| 8 | Mothman | `mothman` | `cmq7d5h6f000xwiosxq6lryov` | `VILLAIN` | 10 | Adventures: Tales to Amaze | 0 |
| 9 | Rat King | `rat-king` | `cmq7d5h6q0010wiosj3z7mldj` | `MINION` | 10 | Adventures: Teenage Mutant Ninja Turtles | 0 |
| 10 | Skunk Ape | `skunk-ape` | `cmq7d5h7a0016wiostbdxhs63` | `MINION` | 10 | Adventures: Tales to Amaze | 0 |
| 11 | Slash | `slash` | `cmq7d5h6m000zwiosn3czg0zq` | `MINION` | 10 | Adventures: Teenage Mutant Ninja Turtles | 0 |
| 12 | Tarantula | `tarantula` | `cmq7d5h770015wiosxf3rnkkx` | `MINION` | 10 | Adventures: Tales to Amaze | 0 |
| 13 | The Loveland Frog | `the-loveland-frog` | `cmq7d5h730014wiosmshsy2bz` | `MINION` | 10 | Adventures: Tales to Amaze | 0 |
| 14 | Wingnut | `wingnut` | `cmq7d5h6j000ywiosvxif1txj` | `MINION` | 10 | Adventures: Teenage Mutant Ninja Turtles | 0 |

---

## 3. Bracket 1 — Турнир Production-движка 70×70 и статический аудит БД

**Формат сетки:** Алгоритм Бергера — `69 раундов × 35 = 2 415` уникальных пар + Раунд 70 из `70` зеркальных матчей = **`2 485` полных партий** (`maxCommands = 1200`), выполненных на 8 параллельных шардах за **195.8 с** (в среднем `623.7 ms/матч`), плюс **14** негативных engine-проб для Tier-3 (`vs Medusa @ Marmoreal`).

### 3.1 Основные метрики Bracket 1

| Метрика | Значение |
|---|---:|
| Всего сыграно матчей | **2 485** (2 415 уникальных пар + 70 зеркал) |
| Завершено (`GAME_OVER`) | **2 484** (`99.96%`) |
| Достигнут лимит `maxCommands = 1200` (Turn Cap) | **0** |
| Нарушения инвариантов движка | **0** |
| Дедлоки (Liveness failures) | **1** (`B1-CL-01` → `TBUG-001`, `seed=100419`, Dracula vs Sherlock Holmes @ Baskerville Manor) |
| Исключения / краши движка | **0** |
| Ошибки инициализации (decked-герои) | **0** |
| Детерминированный реплей (`replayGame` hash match) | **182 / 182 (100%)**, **0** расхождений (каждый из 70 героев проверен 3–26×) |
| Необработанные `PendingEffect.type` | **0** |
| Реальные утечки приватных данных (`filterPrivateData`) | **0** *(42 первичных regex-флага индивидуально проверены и очищены; 42/42 доиграны до `FINISHED` и `replayGame PASS`)* |
| Пробы 14 героев без карт (Tier-3 vs Medusa) | **14 / 14** контролируемый `BadRequestException` («У героя «…» нет карт в БД — играть нечем») |
| Всего выполнено команд движка | **341 379** (в среднем **137.4** команд и **28.2** хода на матч) |
| Процент побед первого игрока (решённые партии) | **43.52%** (`1 081` P1 vs `1 403` P2, `0` ничьих) |

### 3.2 Разбивка по парам тиров и матрица 5 досок

| Группа пар | Матчи | Завершено | Turn Cap | Инварианты | Дедлоки | Краши | Replay Fail |
|---|---:|---:|---:|---:|---:|---:|---:|
| `tier1_vs_tier1` | 630 | 629 | 0 | 0 | **1** | 0 | 0 |
| `tier1_vs_tier2` | 1 224 | 1 224 | 0 | 0 | 0 | 0 | 0 |
| `tier2_vs_tier2` | 561 | 561 | 0 | 0 | 0 | 0 | 0 |
| `mirror_tier1` | 36 | 36 | 0 | 0 | 0 | 0 | 0 |
| `mirror_tier2` | 34 | 34 | 0 | 0 | 0 | 0 | 0 |

| Доска | Матчи | Завершено | Turn Cap | Инварианты | Дедлоки | Краши | Ср. команд | P1 Win% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Marmoreal · original map | 497 | 497 (`100%`) | 0 | 0 | 0 | 0 | 134.0 | 45.07% |
| Sarpedon · original map | 497 | 497 (`100%`) | 0 | 0 | 0 | 0 | 139.1 | 43.06% |
| Baskerville Manor · authored map | 497 | 496 (`99.8%`) | 0 | 0 | **1** | 0 | 137.6 | 43.35% |
| Sherwood Forest · authored map | 497 | 497 (`100%`) | 0 | 0 | 0 | 0 | 136.1 | 44.06% |
| Soho · authored map | 497 | 497 (`100%`) | 0 | 0 | 0 | 0 | 140.1 | 42.05% |

### 3.3 Полная таблица результатов и статических аномалий по всем 70 героям (Bracket 1)

*(Сортировка по Win% в незеркальных партиях при случайной легальной политике self-play; `NM` — non-mirror, `M` — mirror. Аномально высокий винрейт `Yennefer & Triss` (91.3%) и низкий винрейт `Elektra` (2.9%) / `Cloak Dagger` (11.6%) / `Raptors` (20.3%) напрямую коррелируют с багами спавна и размеров колод `TBUG-011`/`TBUG-012`.)*

| # | Герой | Тир | Матчи (NM+M) | Победы | Win% (NM) | Deadlocks | Колода | Способность | Парсер карт | Аномалии БД / Сайдкиков |
|---:|---|---|---:|---:|---:|---:|---:|---|---:|---|
| 1 | Yennefer & Triss | Tier-2 DB | 70 (69+1) | 63-6 | 91.3% | 0 | 30 | **UNIMPLEMENTED** | 4/11 (36.4%) | спавн 3 бойцов (герой+2 сайдкика); строковые hp/mv в JSON |
| 2 | Tomoe Gozen | Tier-1 UE5 | 70 (69+1) | 61-8 | 88.4% | 0 | 30 | ABILITY_CONFIG | 12/12 (100%) | stale sidekick (Unknown) |
| 3 | Yennenga | Tier-1 UE5 | 70 (69+1) | 60-9 | 87.0% | 0 | 30 | Bespoke engine | 12/12 (100%) | строковые hp/mv в JSON |
| 4 | Ancient Leshen | Tier-1 UE5 | 70 (69+1) | 58-11 | 84.1% | 0 | 30 | ABILITY_CONFIG | 11/11 (100%) | строковые hp/mv в JSON |
| 5 | Medusa | Tier-1 UE5 | 70 (69+1) | 58-11 | 84.1% | 0 | 30 | ABILITY_CONFIG | 11/11 (100%) | строковые hp/mv в JSON |
| 6 | Sherlock Holmes | Tier-1 UE5 | 70 (69+1) | 57-11 | 83.8% | **1** | 30 | ABILITY_CONFIG | 12/12 (100%) | строковые hp/mv в JSON |
| 7 | Nikola Tesla | Tier-1 UE5 | 70 (69+1) | 57-12 | 82.6% | 0 | 30 | Bespoke engine | 11/11 (100%) | stale sidekick (Unknown) |
| 8 | Geralt of Rivia | Tier-2 DB | 70 (69+1) | 56-13 | 81.2% | 0 | **36** | **UNIMPLEMENTED** | 4/14 (28.6%) | колода=36; строковые hp/mv в JSON |
| 9 | Annie Christmas | Tier-1 UE5 | 70 (69+1) | 55-14 | 79.7% | 0 | 30 | ABILITY_CONFIG | 12/12 (100%) | строковые hp/mv в JSON |
| 10 | Bullseye | Tier-2 DB | 70 (69+1) | 51-18 | 73.9% | 0 | 30 | ABILITY_CONFIG | 2/12 (16.7%) | stale sidekick (Unknown) |
| 11 | Robert Muldoon | Tier-2 DB | 70 (69+1) | 50-19 | 72.5% | 0 | 30 | **UNIMPLEMENTED** | 8/11 (72.7%) | строковые hp/mv в JSON |
| 12 | Achilles | Tier-1 UE5 | 70 (69+1) | 49-20 | 71.0% | 0 | 30 | ABILITY_CONFIG | 12/12 (100%) | строковые hp/mv в JSON |
| 13 | Black Widow | Tier-2 DB | 70 (69+1) | 49-20 | 71.0% | 0 | **31** | **UNIMPLEMENTED** | 5/15 (33.3%) | колода=31; строковые hp/mv в JSON |
| 14 | Golden Bat | Tier-1 UE5 | 70 (69+1) | 48-21 | 69.6% | 0 | 30 | ABILITY_CONFIG | 10/10 (100%) | stale sidekick (Daisy); строковые hp/mv в JSON |
| 15 | Invisible Man | Tier-1 UE5 | 70 (69+1) | 48-21 | 69.6% | 0 | 30 | Bespoke engine | 14/14 (100%) | stale sidekick (Unknown) |
| 16 | Ms. Marvel | Tier-2 DB | 70 (69+1) | 48-21 | 69.6% | 0 | 30 | Classic handler | 7/11 (63.6%) | hasSidekick=true при пустом JSON |
| 17 | King Arthur | Tier-1 UE5 | 70 (69+1) | 47-22 | 68.1% | 0 | 30 | Classic handler | 15/15 (100%) | строковые hp/mv в JSON |
| 18 | Muhammad Ali | Tier-1 UE5 | 70 (69+1) | 47-22 | 68.1% | 0 | 30 | ABILITY_CONFIG | 13/13 (100%) | stale sidekick (Unknown) |
| 19 | Philippa | Tier-2 DB | 70 (69+1) | 47-22 | 68.1% | 0 | 30 | ABILITY_CONFIG | 3/13 (23.1%) | строковые hp/mv в JSON |
| 20 | Beowulf | Tier-1 UE5 | 70 (69+1) | 46-23 | 66.7% | 0 | 30 | Bespoke engine | 12/12 (100%) | строковые hp/mv в JSON |
| 21 | Winter Soldier | Tier-2 DB | 70 (69+1) | 46-23 | 66.7% | 0 | 30 | ABILITY_CONFIG | 3/12 (25.0%) | stale sidekick (Unknown) |
| 22 | Blackbeard | Tier-1 UE5 | 70 (69+1) | 45-24 | 65.2% | 0 | 30 | Bespoke engine | 12/12 (100%) | строковые hp/mv в JSON |
| 23 | Shredder | Tier-2 DB | 70 (69+1) | 43-26 | 62.3% | 0 | 30 | **UNIMPLEMENTED** | 3/13 (23.1%) | строковые hp/mv в JSON |
| 24 | Loki | Tier-1 UE5 | 70 (69+1) | 41-28 | 59.4% | 0 | 30 | Bespoke engine | 11/11 (100%) | stale sidekick (Unknown) |
| 25 | T. Rex | Tier-2 DB | 70 (69+1) | 41-28 | 59.4% | 0 | 30 | ABILITY_CONFIG | 4/11 (36.4%) | stale sidekick (Unknown) |
| 26 | Squirrel Girl | Tier-2 DB | 70 (69+1) | 40-29 | 58.0% | 0 | 30 | **UNIMPLEMENTED** | 3/13 (23.1%) | строковые hp/mv в JSON |
| 27 | Buffy | Tier-2 DB | 70 (69+1) | 39-30 | 56.5% | 0 | **35** | **UNIMPLEMENTED** | 7/12 (58.3%) | колода=35; спавн обоих сайдкиков (Giles+Xander); строковые hp/mv в JSON |
| 28 | Luke Cage | Tier-2 DB | 70 (69+1) | 39-30 | 56.5% | 0 | 30 | ABILITY_CONFIG | 8/12 (66.7%) | строковые hp/mv в JSON |
| 29 | Spiderman | Tier-2 DB | 70 (69+1) | 39-30 | 56.5% | 0 | 30 | **UNIMPLEMENTED** | 6/12 (50.0%) | stale sidekick (Unknown) |
| 30 | Bigfoot | Tier-1 UE5 | 70 (69+1) | 38-31 | 55.1% | 0 | 30 | ABILITY_CONFIG | 10/10 (100%) | строковые hp/mv в JSON |
| 31 | Doctor Strange | Tier-2 DB | 70 (69+1) | 38-31 | 55.1% | 0 | 30 | **UNIMPLEMENTED** | 4/11 (36.4%) | строковые hp/mv в JSON |
| 32 | Sun Wukong | Tier-1 UE5 | 70 (69+1) | 38-31 | 55.1% | 0 | 30 | Bespoke engine | 12/12 (100%) | строковые hp/mv в JSON |
| 33 | Chupacabra | Tier-1 UE5 | 70 (69+1) | 37-32 | 53.6% | 0 | 30 | ABILITY_CONFIG | 11/11 (100%) | stale sidekick (Unknown) |
| 34 | Willow | Tier-2 DB | 70 (69+1) | 37-32 | 53.6% | 0 | 30 | **UNIMPLEMENTED** | 5/13 (38.5%) | строковые hp/mv в JSON |
| 35 | Dracula | Tier-1 UE5 | 70 (69+1) | 36-32 | 52.9% | **1** | 30 | ABILITY_CONFIG | 13/13 (100%) | строковые hp/mv в JSON |
| 36 | Little Red | Tier-1 UE5 | 70 (69+1) | 36-33 | 52.2% | 0 | 30 | Bespoke engine | 11/12 (91.7%) | строковые hp/mv в JSON; 1 wild-напоминание (нативно в `little-red-basket.ts`) |
| 37 | Raphael | Tier-2 DB | 70 (69+1) | 36-33 | 52.2% | 0 | 30 | ABILITY_CONFIG | 5/10 (50.0%) | строковые hp/mv в JSON |
| 38 | Krang | Tier-2 DB | 70 (69+1) | 34-35 | 49.3% | 0 | 30 | **UNIMPLEMENTED** | 1/10 (10.0%) | stale Unknown (hp=0, mv=0) |
| 39 | Dr. Jill Trent | Tier-1 UE5 | 70 (69+1) | 33-36 | 47.8% | 0 | 30 | Bespoke engine | 13/13 (100%) | строковые hp/mv в JSON |
| 40 | Black Panther | Tier-2 DB | 70 (69+1) | 32-37 | 46.4% | 0 | 30 | **UNIMPLEMENTED** | 6/13 (46.2%) | строковые hp/mv в JSON |
| 41 | Moon Knight | Tier-2 DB | 70 (69+1) | 32-37 | 46.4% | 0 | 30 | **UNIMPLEMENTED** | 4/12 (33.3%) | stale sidekick (Unknown) |
| 42 | Robin Hood | Tier-1 UE5 | 70 (69+1) | 32-37 | 46.4% | 0 | 30 | ABILITY_CONFIG | 10/10 (100%) | строковые hp/mv в JSON |
| 43 | She Hulk | Tier-2 DB | 70 (69+1) | 32-37 | 46.4% | 0 | 30 | **UNIMPLEMENTED** | 3/12 (25.0%) | stale sidekick (Unknown) |
| 44 | Ghost Rider | Tier-2 DB | 70 (69+1) | 31-38 | 44.9% | 0 | 30 | **UNIMPLEMENTED** | 1/12 (8.3%) | stale sidekick (Unknown) |
| 45 | Bloody Mary | Tier-1 UE5 | 70 (69+1) | 30-39 | 43.5% | 0 | 30 | ABILITY_CONFIG | 13/13 (100%) | stale sidekick (Patroclus); строковые hp/mv в JSON |
| 46 | Titania | Tier-1 UE5 | 70 (69+1) | 30-39 | 43.5% | 0 | 30 | Bespoke engine | 12/12 (100%) | строковые hp/mv в JSON |
| 47 | Angel | Tier-1 UE5 | 70 (69+1) | 29-40 | 42.0% | 0 | 30 | ABILITY_CONFIG | 11/11 (100%) | строковые hp/mv в JSON |
| 48 | Deadpool | Tier-2 DB | 70 (69+1) | 29-40 | 42.0% | 0 | 30 | ABILITY_CONFIG | 7/29 (24.1%) | stale sidekick (Unknown) |
| 49 | Donatello | Tier-2 DB | 70 (69+1) | 29-40 | 42.0% | 0 | 30 | **UNIMPLEMENTED** | 2/13 (15.4%) | строковые hp/mv в JSON |
| 50 | Leonardo | Tier-2 DB | 70 (69+1) | 29-40 | 42.0% | 0 | 30 | ABILITY_CONFIG | 4/10 (40.0%) | строковые hp/mv в JSON |
| 51 | Ciri | Tier-2 DB | 70 (69+1) | 27-42 | 39.1% | 0 | 30 | ABILITY_CONFIG | 2/11 (18.2%) | строковые hp/mv в JSON |
| 52 | Oda Nobunaga | Tier-1 UE5 | 70 (69+1) | 26-43 | 37.7% | 0 | 30 | ABILITY_CONFIG | 11/11 (100%) | строковые hp/mv в JSON |
| 53 | Bruce Lee | Tier-1 UE5 | 70 (69+1) | 24-45 | 34.8% | 0 | 30 | ABILITY_CONFIG | 17/17 (100%) | stale sidekick (Unknown) |
| 54 | Eredin | Tier-2 DB | 70 (69+1) | 22-47 | 31.9% | 0 | 30 | ABILITY_CONFIG | 2/11 (18.2%) | строковые hp/mv в JSON |
| 55 | Shakespeare | Tier-1 UE5 | 70 (69+1) | 20-49 | 29.0% | 0 | 30 | Bespoke engine | 16/16 (100%) | строковые hp/mv в JSON |
| 56 | Alice | Tier-1 UE5 | 70 (69+1) | 17-52 | 24.6% | 0 | 30 | ABILITY_CONFIG | 15/15 (100%) | строковые hp/mv в JSON |
| 57 | Jekyll & Hyde | Tier-1 UE5 | 70 (69+1) | 14-55 | 20.3% | 0 | 30 | Bespoke engine | 13/13 (100%) | stale sidekick (Unknown) |
| 58 | Raptors | Tier-2 DB | 70 (69+1) | 14-55 | 20.3% | 0 | 30 | ABILITY_CONFIG | 5/10 (50.0%) | спавн 1/3 бойцов (ломает Pack Tactics); stale sidekick (Unknown) |
| 59 | Daredevil | Tier-2 DB | 70 (69+1) | 13-56 | 18.8% | 0 | **22** | Classic handler | 4/8 (50.0%) | колода=22 (канонический размер) |
| 60 | Harry Houdini | Tier-1 UE5 | 70 (69+1) | 13-56 | 18.8% | 0 | 30 | Bespoke engine | 13/13 (100%) | строковые hp/mv в JSON |
| 61 | Sinbad | Tier-1 UE5 | 70 (69+1) | 13-56 | 18.8% | 0 | 30 | ABILITY_CONFIG | 16/16 (100%) | строковые hp/mv в JSON |
| 62 | The Wayward Sisters | Tier-1 UE5 | 70 (69+1) | 13-56 | 18.8% | 0 | 30 | Bespoke engine | 12/12 (100%) | stale sidekick (Unknown) |
| 63 | Dr. Sattler | Tier-2 DB | 70 (69+1) | 12-57 | 17.4% | 0 | 30 | **UNIMPLEMENTED** | 8/14 (57.1%) | строковые hp/mv в JSON |
| 64 | Michelangelo | Tier-2 DB | 70 (69+1) | 12-57 | 17.4% | 0 | 30 | ABILITY_CONFIG | 5/11 (45.5%) | строковые hp/mv в JSON |
| 65 | Spike | Tier-2 DB | 70 (69+1) | 12-57 | 17.4% | 0 | 30 | **UNIMPLEMENTED** | 5/12 (41.7%) | строковые hp/mv в JSON |
| 66 | The Genie | Tier-1 UE5 | 70 (69+1) | 10-59 | 14.5% | 0 | 30 | Bespoke engine | 12/12 (100%) | stale sidekick (Bess); строковые hp/mv в JSON |
| 67 | Pandora | Tier-1 UE5 | 70 (69+1) | 9-60 | 13.0% | 0 | 30 | Bespoke engine | 12/12 (100%) | строковые hp/mv в JSON |
| 68 | Cloak Dagger | Tier-2 DB | 70 (69+1) | 8-61 | 11.6% | 0 | 30 | **UNIMPLEMENTED** | 6/12 (50.0%) | спавн 1/2 бойцов; stale sidekick (Unknown) |
| 69 | Hamlet | Tier-1 UE5 | 70 (69+1) | 7-62 | 10.1% | 0 | 30 | Bespoke engine | 12/12 (100%) | строковые hp/mv в JSON |
| 70 | Elektra | Tier-2 DB | 70 (69+1) | 2-67 | 2.9% | 0 | **20** | **UNIMPLEMENTED** | 1/9 (11.1%) | колода=20; строковые hp/mv в JSON |

---

## 4. Bracket 2 — Живой GraphQL API турнир 36×36, `VS_AI`, пробы и Docker `:3000` Smoke

**Архитектура исполнения (Option A1, утверждено `#101`):**
- **2A (630 PvP) + 2B (36 `VS_AI`) + 2C (14 zero-card probes):** выполнены по живому HTTP GraphQL через изолированный локальный инстанс NestJS/Apollo (`http://127.0.0.1:3001/graphql`, 0 правок в репозитории, реальные `GqlAuthGuard`, все игровые гарды, живой PostgreSQL + Redis, ослаблен только `ThrottlerGuard` из-за выявленного P1-бага `TBUG-003` и чтобы не мешать Bracket 3 на `:3000`).
- **Docker `:3000` Live Smoke:** 5 живых PvP-матчей (по 1 на каждую из 5 реальных досок, темп `<= 2 startGame/min`, пауза `750 ms` между запросами) на немодифицированном production-контейнере `unmatched-backend`.

### 4.1 Сводный скоркард и латентность (79 904 официальных GraphQL-вызова)

| Набор | Матчи / пробы | Завершено (`GAME_OVER`) | Turn Cap / Дедлок | HTTP non-200 / 429 | GraphQL 500 | Утечки приватности | Пробелы `eventsSince` | Латентность `p50 / p95 / p99 / max` (ms) | Пики `>500 ms` |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| **2A — 36×36 All-vs-All PvP** (`:3001`, 4 воркера) | **630** | **630 (`100%`)** | 0 / 0 | 0 / 0 | 0 | **0** *(2 benign)* | **0** *(98 выборка)* | `95 / 161 / 208 / 820` | **68** / 75 299 |
| **2B — 36-Hero `VS_AI` Sweep** (`:3001`) | **36** | **36 (`100%`)** | 0 / 0 | 0 / 0 | 0 *(2 в кал.)* | **0** | **0** *(36 / 36)* | `39 / 145 / — / 422` | **0** / 3 478 |
| **2C — Zero-Card Probes** (`:3001`) | **14** | *14 отказов на `startGame`* | — | 0 / 0 | 0 | — | — | `16 / 40 / — / 135` | **0** / 290 |
| **Docker `:3000` 5-Board Smoke** (1 воркер) | **5** | **5 (`100%`)** | 0 / 0 | 0 / 0 | 0 | **0** | **0** *(5 / 5)* | `83 / 177 / — / 643` | **1** / 837 |
| **ИТОГО (Официальные прогоны)** | **685** *(671 игра + 14 проб)* | **671 / 671 (`100%`)** | **0 / 0** | **0 / 0** | **0** | **0** | **0** *(139 / 139)* | **79 904 HTTP-вызова** | **69** |
| *Калибровка (`:3001`, до основного прогона)* | *9 (5 PvP + 2 `VS_AI` + 2 пробы)* | *7 / 7 игр* | *0 / 0* | *0 / 0* | ***2*** *(lock race)* | *0* | *0 (7 / 7)* | *`40 / 151 / 195 / 266` (864 вызова)* | *0 / 864* |

**Покрытие механик по живому GraphQL (Bracket 2A):** `8 016` атак, `4 198` защит, `2 241` схем, `6 098` манёвров, `10 946` разрешений/отказов `pendingEffects`, `26` смен стоек `setStance` (`Alice`, `Muhammad Ali`), `87` сбросов `discardToLimit`.  
**Баланс `VS_AI` (Bracket 2B):** Human выиграл **24 / 36 (`66.7%`)**, `AiTurnService` — **12 / 36 (`33.3%`)** за `1 468` мутаций человека и `1 490` шагов ИИ (`0` ошибок `AI_FALLBACK`).  
**Журнал и логи сервера:** `139 / 139` проверенных матчей без пробелов `sequenceNumber` и со `100%` записью `GAME_ENDED`. В `qa-server-3001.log` (`47 705` строк) и `docker-unmatched-backend-smoke3000.log` (`2 926` строк): **0** Prisma-ошибок, **0** `Unhandled`/`TypeError`, **0** `Unexpected error`, **0** `AI_FALLBACK`; зафиксированы `6` строк `Could not acquire lock` (2 инцидента калибровки `TBUG-004`) и `1 325` отказов `Карты для возврата в колоду недоступны` от фантомной карты Houdini (`TBUG-002`).

### 4.2 Матрица 5 досок в Bracket 2A (126 матчей/доска) и Docker `:3000` Smoke

| Доска | Board ID | 2A Матчи | 2A Завершено | Ср. мутаций | Макс. мутаций | `:3000` Smoke матч (исход / `seq` / время) |
|---|---|---:|---:|---:|---:|---|
| Marmoreal · original map | `c121b47f8d6eb28daccb76d05` | 126 | 126 (`100%`) | 76.6 | 167 | King Arthur vs **Medusa** (`cmx4ac01703hvoh4matt9d7r5`, `seq=81`, `85 s`) |
| Sarpedon · original map | `c7fa64a26c29a0835f2383e63` | 126 | 126 (`100%`) | 68.9 | 135 | **Alice** vs Dracula (`cmx4adtva03owoh4mxjzkpykl`, `seq=79`, `107 s`) |
| Baskerville Manor · authored map | `c925f5c36344a7239262d4c44` | 126 | 126 (`100%`) | 75.2 | 182 | Sherlock Holmes vs **Invisible Man** (`cmx4ag42i03vroh4m7lexvxmr`, `seq=129`, `149 s`) |
| Sherwood Forest · authored map | `c21e8cafc978d16d3f55accd4` | 126 | 126 (`100%`) | 70.9 | 160 | **Robin Hood** vs Bigfoot (`cmx4ajata046soh4my0qahy3z`, `seq=52`, `73 s`) |
| Soho · authored map | `cc92745cc858c94223a24c9be` | 126 | 126 (`100%`) | 72.1 | 170 | **Sun Wukong** vs Jekyll & Hyde (`cmx4akusm04beoh4ma2lqqza4`, `seq=88`, `115 s`) |

### 4.3 Полная таблица результатов 36 героев Tier-1 в Bracket 2A (PvP) и Bracket 2B (`VS_AI`)

*(В Bracket 2B противник ИИ — `King Arthur`, кроме матча #1 `King Arthur` vs `Medusa` AI. Все 36/36 матчей `VS_AI` завершились `FINISHED` с `0` утечек и `0` пробелов `eventsSince`.)*

| # | Герой (Tier-1 UE5) | 2A PvP (W-L / игры) | 2A Win% | 2A Ср. мутаций | 2B `VS_AI` (доска · исход · мут. / шаги AI · длит.) |
|---:|---|---:|---:|---:|---|
| 1 | Sinbad | 30-5 (35) | 85.7% | 68.5 | Sherwood Forest · **Human** (27 mut / 40 AI, 8 329 ms) |
| 2 | Achilles | 28-7 (35) | 80.0% | 74.1 | Soho · **Human** (37 mut / 43 AI, 10 087 ms) |
| 3 | Alice | 27-8 (35) | 77.1% | 75.8 | Marmoreal · **Human** (40 mut / 44 AI, 10 101 ms) |
| 4 | The Genie | 27-8 (35) | 77.1% | 63.5 | Sarpedon · **Human** (23 mut / 16 AI, 4 848 ms) |
| 5 | The Wayward Sisters | 27-8 (35) | 77.1% | 99.8 | Soho · **Human** (52 mut / 49 AI, 7 649 ms) |
| 6 | Golden Bat | 26-9 (35) | 74.3% | 58.2 | Marmoreal · **Human** (29 mut / 34 AI, 4 741 ms) |
| 7 | Bruce Lee | 25-10 (35) | 71.4% | 75.5 | Sarpedon · **Human** (57 mut / 45 AI, 14 174 ms) |
| 8 | Medusa | 25-10 (35) | 71.4% | 67.1 | Sarpedon · **Human** (45 mut / 46 AI, 12 615 ms) |
| 9 | Robin Hood | 24-11 (35) | 68.6% | 68.4 | Sherwood Forest · **Human** (29 mut / 39 AI, 6 696 ms) |
| 10 | Nikola Tesla | 23-12 (35) | 65.7% | 63.7 | Sarpedon · **Human** (32 mut / 31 AI, 6 115 ms) |
| 11 | Oda Nobunaga | 22-13 (35) | 62.9% | 77.7 | Soho · **Human** (22 mut / 30 AI, 6 194 ms) |
| 12 | Ancient Leshen | 21-14 (35) | 60.0% | 71.1 | Sherwood Forest · **Human** (40 mut / 42 AI, 9 669 ms) |
| 13 | Angel | 21-14 (35) | 60.0% | 65.3 | Baskerville Manor · **Human** (32 mut / 38 AI, 8 711 ms) |
| 14 | Bigfoot | 20-15 (35) | 57.1% | 64.5 | Baskerville Manor · **Human** (46 mut / 47 AI, 8 995 ms) |
| 15 | Beowulf | 19-16 (35) | 54.3% | 72.6 | Marmoreal · **Human** (35 mut / 38 AI, 12 080 ms) |
| 16 | Dracula | 19-16 (35) | 54.3% | 62.7 | Sherwood Forest · **Human** (45 mut / 48 AI, 11 056 ms) |
| 17 | Tomoe Gozen | 19-16 (35) | 54.3% | 60.8 | Marmoreal · **AI** (34 mut / 39 AI, 8 538 ms) |
| 18 | Muhammad Ali | 17-18 (35) | 48.6% | 75.8 | Baskerville Manor · **Human** (34 mut / 35 AI, 10 308 ms) |
| 19 | Shakespeare | 17-18 (35) | 48.6% | 52.2 | Baskerville Manor · **Human** (37 mut / 41 AI, 7 165 ms) |
| 20 | Sun Wukong | 17-18 (35) | 48.6% | 94.3 | Baskerville Manor · **AI** (43 mut / 55 AI, 11 121 ms) |
| 21 | Yennenga | 17-18 (35) | 48.6% | 76.5 | Sherwood Forest · **Human** (41 mut / 41 AI, 9 084 ms) |
| 22 | Annie Christmas | 15-20 (35) | 42.9% | 68.5 | Marmoreal · **Human** (41 mut / 42 AI, 6 564 ms) |
| 23 | Bloody Mary | 15-20 (35) | 42.9% | 72.5 | Marmoreal · **AI** (48 mut / 48 AI, 12 189 ms) |
| 24 | Loki | 15-20 (35) | 42.9% | 68.5 | Soho · **Human** (25 mut / 30 AI, 4 205 ms) |
| 25 | Hamlet | 14-21 (35) | 40.0% | 86.0 | Sarpedon · **AI** (76 mut / 72 AI, 13 739 ms) |
| 26 | Blackbeard | 12-23 (35) | 34.3% | 76.8 | Sarpedon · **Human** (27 mut / 28 AI, 7 113 ms) |
| 27 | Dr. Jill Trent | 12-23 (35) | 34.3% | 74.2 | Baskerville Manor · **AI** (52 mut / 56 AI, 8 200 ms) |
| 28 | King Arthur | 12-23 (35) | 34.3% | 79.2 | Marmoreal · **AI** (38 mut / 34 AI, 9 717 ms) |
| 29 | Harry Houdini | 11-24 (35) | 31.4% | 72.7 | Baskerville Manor · **Human** (47 mut / 45 AI, 11 935 ms) |
| 30 | Little Red | 10-25 (35) | 28.6% | 67.1 | Sarpedon · **Human** (22 mut / 24 AI, 7 407 ms) |
| 31 | Titania | 9-26 (35) | 25.7% | 70.1 | Sherwood Forest · **Human** (49 mut / 37 AI, 6 437 ms) |
| 32 | Jekyll & Hyde | 8-27 (35) | 22.9% | 82.1 | Marmoreal · **AI** (64 mut / 49 AI, 14 017 ms) |
| 33 | Pandora | 8-27 (35) | 22.9% | 73.3 | Sherwood Forest · **AI** (48 mut / 30 AI, 6 053 ms) |
| 34 | Chupacabra | 7-28 (35) | 20.0% | 73.4 | Soho · **AI** (32 mut / 25 AI, 5 850 ms) |
| 35 | Sherlock Holmes | 6-29 (35) | 17.1% | 74.6 | Soho · **Human** (48 mut / 43 AI, 11 217 ms) |
| 36 | Invisible Man | 5-30 (35) | 14.3% | 91.4 | Soho · **AI** (48 mut / 51 AI, 11 956 ms) |

### 4.4 Полная круговая сетка Бергера Bracket 2A (35 раундов × 18 пар = 630 уникальных PvP-матчей)

*(Обозначения досок: `M` = Marmoreal, `Sa` = Sarpedon, `B` = Baskerville Manor, `Sh` = Sherwood Forest, `So` = Soho. Все 630/630 матчей завершились `FINISHED`.)*

| Раунд | Матчи | Доски (M/Sa/B/Sh/So) | Все 18 пар раунда (`P1 vs P2 (Доска)`) |
|---:|---:|---:|---|
| R01 | #1–#18 | 4/4/4/3/3 | King Arthur vs Golden Bat (M); Loki vs Medusa (Sa); Angel vs Titania (B); Dr. Jill Trent vs Ancient Leshen (Sh); Achilles vs Nikola Tesla (So); Annie Christmas vs Beowulf (M); Bruce Lee vs The Wayward Sisters (Sa); Pandora vs Muhammad Ali (B); Sinbad vs Shakespeare (Sh); Hamlet vs Sherlock Holmes (So); Alice vs Jekyll & Hyde (M); Invisible Man vs The Genie (Sa); Bigfoot vs Dracula (B); Harry Houdini vs Robin Hood (Sh); Chupacabra vs Blackbeard (So); Tomoe Gozen vs Bloody Mary (M); Little Red vs Oda Nobunaga (Sa); Yennenga vs Sun Wukong (B) |
| R02 | #19–#36 | 3/3/4/4/4 | Loki vs King Arthur (B); Golden Bat vs Titania (Sh); Dr. Jill Trent vs Medusa (So); Angel vs Nikola Tesla (M); Annie Christmas vs Ancient Leshen (Sa); Achilles vs The Wayward Sisters (B); Pandora vs Beowulf (Sh); Bruce Lee vs Shakespeare (So); Hamlet vs Muhammad Ali (M); Sinbad vs Jekyll & Hyde (Sa); Invisible Man vs Sherlock Holmes (B); Alice vs Dracula (Sh); Harry Houdini vs The Genie (So); Bigfoot vs Blackbeard (M); Tomoe Gozen vs Robin Hood (Sa); Chupacabra vs Oda Nobunaga (B); Yennenga vs Bloody Mary (Sh); Little Red vs Sun Wukong (So) |
| R03 | #37–#54 | 4/4/3/3/4 | King Arthur vs Titania (So); Dr. Jill Trent vs Loki (M); Golden Bat vs Nikola Tesla (Sa); Annie Christmas vs Medusa (B); Angel vs The Wayward Sisters (Sh); Pandora vs Ancient Leshen (So); Achilles vs Shakespeare (M); Hamlet vs Beowulf (Sa); Bruce Lee vs Jekyll & Hyde (B); Invisible Man vs Muhammad Ali (Sh); Sinbad vs Dracula (So); Harry Houdini vs Sherlock Holmes (M); Alice vs Blackbeard (Sa); Tomoe Gozen vs The Genie (B); Bigfoot vs Oda Nobunaga (Sh); Yennenga vs Robin Hood (So); Chupacabra vs Sun Wukong (M); Little Red vs Bloody Mary (Sa) |
| R04 | #55–#72 | 3/4/4/4/3 | Dr. Jill Trent vs King Arthur (Sa); Titania vs Nikola Tesla (B); Annie Christmas vs Loki (Sh); Golden Bat vs The Wayward Sisters (So); Pandora vs Medusa (M); Angel vs Shakespeare (Sa); Hamlet vs Ancient Leshen (B); Achilles vs Jekyll & Hyde (Sh); Invisible Man vs Beowulf (So); Bruce Lee vs Dracula (M); Harry Houdini vs Muhammad Ali (Sa); Sinbad vs Blackbeard (B); Tomoe Gozen vs Sherlock Holmes (Sh); Alice vs Oda Nobunaga (So); Yennenga vs The Genie (M); Bigfoot vs Sun Wukong (Sa); Little Red vs Robin Hood (B); Chupacabra vs Bloody Mary (Sh) |
| R05 | #73–#90 | 4/3/3/4/4 | King Arthur vs Nikola Tesla (Sh); Annie Christmas vs Dr. Jill Trent (So); Titania vs The Wayward Sisters (M); Pandora vs Loki (Sa); Golden Bat vs Shakespeare (B); Hamlet vs Medusa (Sh); Angel vs Jekyll & Hyde (So); Invisible Man vs Ancient Leshen (M); Achilles vs Dracula (Sa); Harry Houdini vs Beowulf (B); Bruce Lee vs Blackbeard (Sh); Tomoe Gozen vs Muhammad Ali (So); Sinbad vs Oda Nobunaga (M); Yennenga vs Sherlock Holmes (Sa); Alice vs Sun Wukong (B); Little Red vs The Genie (Sh); Bigfoot vs Bloody Mary (So); Chupacabra vs Robin Hood (M) |
| R06 | #91–#108 | 4/4/4/3/3 | Annie Christmas vs King Arthur (M); Nikola Tesla vs The Wayward Sisters (Sa); Pandora vs Dr. Jill Trent (B); Titania vs Shakespeare (Sh); Hamlet vs Loki (So); Golden Bat vs Jekyll & Hyde (M); Invisible Man vs Medusa (Sa); Angel vs Dracula (B); Harry Houdini vs Ancient Leshen (Sh); Achilles vs Blackbeard (So); Tomoe Gozen vs Beowulf (M); Bruce Lee vs Oda Nobunaga (Sa); Yennenga vs Muhammad Ali (B); Sinbad vs Sun Wukong (Sh); Little Red vs Sherlock Holmes (So); Alice vs Bloody Mary (M); Chupacabra vs The Genie (Sa); Bigfoot vs Robin Hood (B) |
| R07 | #109–#126 | 3/3/4/4/4 | King Arthur vs The Wayward Sisters (B); Pandora vs Annie Christmas (Sh); Nikola Tesla vs Shakespeare (So); Hamlet vs Dr. Jill Trent (M); Titania vs Jekyll & Hyde (Sa); Invisible Man vs Loki (B); Golden Bat vs Dracula (Sh); Harry Houdini vs Medusa (So); Angel vs Blackbeard (M); Tomoe Gozen vs Ancient Leshen (Sa); Achilles vs Oda Nobunaga (B); Yennenga vs Beowulf (Sh); Bruce Lee vs Sun Wukong (So); Little Red vs Muhammad Ali (M); Sinbad vs Bloody Mary (Sa); Chupacabra vs Sherlock Holmes (B); Alice vs Robin Hood (Sh); Bigfoot vs The Genie (So) |
| R08 | #127–#144 | 4/4/3/3/4 | Pandora vs King Arthur (So); The Wayward Sisters vs Shakespeare (M); Hamlet vs Annie Christmas (Sa); Nikola Tesla vs Jekyll & Hyde (B); Invisible Man vs Dr. Jill Trent (Sh); Titania vs Dracula (So); Harry Houdini vs Loki (M); Golden Bat vs Blackbeard (Sa); Tomoe Gozen vs Medusa (B); Angel vs Oda Nobunaga (Sh); Yennenga vs Ancient Leshen (So); Achilles vs Sun Wukong (M); Little Red vs Beowulf (Sa); Bruce Lee vs Bloody Mary (B); Chupacabra vs Muhammad Ali (Sh); Sinbad vs Robin Hood (So); Bigfoot vs Sherlock Holmes (M); Alice vs The Genie (Sa) |
| R09 | #145–#162 | 3/4/4/4/3 | King Arthur vs Shakespeare (Sa); Hamlet vs Pandora (B); The Wayward Sisters vs Jekyll & Hyde (Sh); Invisible Man vs Annie Christmas (So); Nikola Tesla vs Dracula (M); Harry Houdini vs Dr. Jill Trent (Sa); Titania vs Blackbeard (B); Tomoe Gozen vs Loki (Sh); Golden Bat vs Oda Nobunaga (So); Yennenga vs Medusa (M); Angel vs Sun Wukong (Sa); Little Red vs Ancient Leshen (B); Achilles vs Bloody Mary (Sh); Chupacabra vs Beowulf (So); Bruce Lee vs Robin Hood (M); Bigfoot vs Muhammad Ali (Sa); Sinbad vs The Genie (B); Alice vs Sherlock Holmes (Sh) |
| R10 | #163–#180 | 4/3/3/4/4 | Hamlet vs King Arthur (Sh); Shakespeare vs Jekyll & Hyde (So); Invisible Man vs Pandora (M); The Wayward Sisters vs Dracula (Sa); Harry Houdini vs Annie Christmas (B); Nikola Tesla vs Blackbeard (Sh); Tomoe Gozen vs Dr. Jill Trent (So); Titania vs Oda Nobunaga (M); Yennenga vs Loki (Sa); Golden Bat vs Sun Wukong (B); Little Red vs Medusa (Sh); Angel vs Bloody Mary (So); Chupacabra vs Ancient Leshen (M); Achilles vs Robin Hood (Sa); Bigfoot vs Beowulf (B); Bruce Lee vs The Genie (Sh); Alice vs Muhammad Ali (So); Sinbad vs Sherlock Holmes (M) |
| R11 | #181–#198 | 4/4/4/3/3 | King Arthur vs Jekyll & Hyde (M); Invisible Man vs Hamlet (Sa); Shakespeare vs Dracula (B); Harry Houdini vs Pandora (Sh); The Wayward Sisters vs Blackbeard (So); Tomoe Gozen vs Annie Christmas (M); Nikola Tesla vs Oda Nobunaga (Sa); Yennenga vs Dr. Jill Trent (B); Titania vs Sun Wukong (Sh); Little Red vs Loki (So); Golden Bat vs Bloody Mary (M); Chupacabra vs Medusa (Sa); Angel vs Robin Hood (B); Bigfoot vs Ancient Leshen (Sh); Achilles vs The Genie (So); Alice vs Beowulf (M); Bruce Lee vs Sherlock Holmes (Sa); Sinbad vs Muhammad Ali (B) |
| R12 | #199–#216 | 3/3/4/4/4 | Invisible Man vs King Arthur (B); Jekyll & Hyde vs Dracula (Sh); Harry Houdini vs Hamlet (So); Shakespeare vs Blackbeard (M); Tomoe Gozen vs Pandora (Sa); The Wayward Sisters vs Oda Nobunaga (B); Yennenga vs Annie Christmas (Sh); Nikola Tesla vs Sun Wukong (So); Little Red vs Dr. Jill Trent (M); Titania vs Bloody Mary (Sa); Chupacabra vs Loki (B); Golden Bat vs Robin Hood (Sh); Bigfoot vs Medusa (So); Angel vs The Genie (M); Alice vs Ancient Leshen (Sa); Achilles vs Sherlock Holmes (B); Sinbad vs Beowulf (Sh); Bruce Lee vs Muhammad Ali (So) |
| R13 | #217–#234 | 4/4/3/3/4 | King Arthur vs Dracula (So); Harry Houdini vs Invisible Man (M); Jekyll & Hyde vs Blackbeard (Sa); Tomoe Gozen vs Hamlet (B); Shakespeare vs Oda Nobunaga (Sh); Yennenga vs Pandora (So); The Wayward Sisters vs Sun Wukong (M); Little Red vs Annie Christmas (Sa); Nikola Tesla vs Bloody Mary (B); Chupacabra vs Dr. Jill Trent (Sh); Titania vs Robin Hood (So); Bigfoot vs Loki (M); Golden Bat vs The Genie (Sa); Alice vs Medusa (B); Angel vs Sherlock Holmes (Sh); Sinbad vs Ancient Leshen (So); Achilles vs Muhammad Ali (M); Bruce Lee vs Beowulf (Sa) |
| R14 | #235–#252 | 3/4/4/4/3 | Harry Houdini vs King Arthur (Sa); Dracula vs Blackbeard (B); Tomoe Gozen vs Invisible Man (Sh); Jekyll & Hyde vs Oda Nobunaga (So); Yennenga vs Hamlet (M); Shakespeare vs Sun Wukong (Sa); Little Red vs Pandora (B); The Wayward Sisters vs Bloody Mary (Sh); Chupacabra vs Annie Christmas (So); Nikola Tesla vs Robin Hood (M); Bigfoot vs Dr. Jill Trent (Sa); Titania vs The Genie (B); Alice vs Loki (Sh); Golden Bat vs Sherlock Holmes (So); Sinbad vs Medusa (M); Angel vs Muhammad Ali (Sa); Bruce Lee vs Ancient Leshen (B); Achilles vs Beowulf (Sh) |
| R15 | #253–#270 | 4/3/3/4/4 | King Arthur vs Blackbeard (Sh); Tomoe Gozen vs Harry Houdini (So); Dracula vs Oda Nobunaga (M); Yennenga vs Invisible Man (Sa); Jekyll & Hyde vs Sun Wukong (B); Little Red vs Hamlet (Sh); Shakespeare vs Bloody Mary (So); Chupacabra vs Pandora (M); The Wayward Sisters vs Robin Hood (Sa); Bigfoot vs Annie Christmas (B); Nikola Tesla vs The Genie (Sh); Alice vs Dr. Jill Trent (So); Titania vs Sherlock Holmes (M); Sinbad vs Loki (Sa); Golden Bat vs Muhammad Ali (B); Bruce Lee vs Medusa (Sh); Angel vs Beowulf (So); Achilles vs Ancient Leshen (M) |
| R16 | #271–#288 | 4/4/4/3/3 | Tomoe Gozen vs King Arthur (M); Blackbeard vs Oda Nobunaga (Sa); Yennenga vs Harry Houdini (B); Dracula vs Sun Wukong (Sh); Little Red vs Invisible Man (So); Jekyll & Hyde vs Bloody Mary (M); Chupacabra vs Hamlet (Sa); Shakespeare vs Robin Hood (B); Bigfoot vs Pandora (Sh); The Wayward Sisters vs The Genie (So); Alice vs Annie Christmas (M); Nikola Tesla vs Sherlock Holmes (Sa); Sinbad vs Dr. Jill Trent (B); Titania vs Muhammad Ali (Sh); Bruce Lee vs Loki (So); Golden Bat vs Beowulf (M); Achilles vs Medusa (Sa); Angel vs Ancient Leshen (B) |
| R17 | #289–#306 | 3/3/4/4/4 | King Arthur vs Oda Nobunaga (B); Yennenga vs Tomoe Gozen (Sh); Blackbeard vs Sun Wukong (So); Little Red vs Harry Houdini (M); Dracula vs Bloody Mary (Sa); Chupacabra vs Invisible Man (B); Jekyll & Hyde vs Robin Hood (Sh); Bigfoot vs Hamlet (So); Shakespeare vs The Genie (M); Alice vs Pandora (Sa); The Wayward Sisters vs Sherlock Holmes (B); Sinbad vs Annie Christmas (Sh); Nikola Tesla vs Muhammad Ali (So); Bruce Lee vs Dr. Jill Trent (M); Titania vs Beowulf (Sa); Achilles vs Loki (B); Golden Bat vs Ancient Leshen (Sh); Angel vs Medusa (So) |
| R18 | #307–#324 | 4/4/3/3/4 | Yennenga vs King Arthur (So); Oda Nobunaga vs Sun Wukong (M); Little Red vs Tomoe Gozen (Sa); Blackbeard vs Bloody Mary (B); Chupacabra vs Harry Houdini (Sh); Dracula vs Robin Hood (So); Bigfoot vs Invisible Man (M); Jekyll & Hyde vs The Genie (Sa); Alice vs Hamlet (B); Shakespeare vs Sherlock Holmes (Sh); Sinbad vs Pandora (So); The Wayward Sisters vs Muhammad Ali (M); Bruce Lee vs Annie Christmas (Sa); Nikola Tesla vs Beowulf (B); Achilles vs Dr. Jill Trent (Sh); Titania vs Ancient Leshen (So); Angel vs Loki (M); Golden Bat vs Medusa (Sa) |
| R19 | #325–#342 | 3/4/4/4/3 | King Arthur vs Sun Wukong (Sa); Little Red vs Yennenga (B); Oda Nobunaga vs Bloody Mary (Sh); Chupacabra vs Tomoe Gozen (So); Blackbeard vs Robin Hood (M); Bigfoot vs Harry Houdini (Sa); Dracula vs The Genie (B); Alice vs Invisible Man (Sh); Jekyll & Hyde vs Sherlock Holmes (So); Sinbad vs Hamlet (M); Shakespeare vs Muhammad Ali (Sa); Bruce Lee vs Pandora (B); The Wayward Sisters vs Beowulf (Sh); Achilles vs Annie Christmas (So); Nikola Tesla vs Ancient Leshen (M); Angel vs Dr. Jill Trent (Sa); Titania vs Medusa (B); Golden Bat vs Loki (Sh) |
| R20 | #343–#360 | 4/3/3/4/4 | Little Red vs King Arthur (Sh); Sun Wukong vs Bloody Mary (So); Chupacabra vs Yennenga (M); Oda Nobunaga vs Robin Hood (Sa); Bigfoot vs Tomoe Gozen (B); Blackbeard vs The Genie (Sh); Alice vs Harry Houdini (So); Dracula vs Sherlock Holmes (M); Sinbad vs Invisible Man (Sa); Jekyll & Hyde vs Muhammad Ali (B); Bruce Lee vs Hamlet (Sh); Shakespeare vs Beowulf (So); Achilles vs Pandora (M); The Wayward Sisters vs Ancient Leshen (Sa); Angel vs Annie Christmas (B); Nikola Tesla vs Medusa (Sh); Golden Bat vs Dr. Jill Trent (So); Titania vs Loki (M) |
| R21 | #361–#378 | 4/4/4/3/3 | King Arthur vs Bloody Mary (M); Chupacabra vs Little Red (Sa); Sun Wukong vs Robin Hood (B); Bigfoot vs Yennenga (Sh); Oda Nobunaga vs The Genie (So); Alice vs Tomoe Gozen (M); Blackbeard vs Sherlock Holmes (Sa); Sinbad vs Harry Houdini (B); Dracula vs Muhammad Ali (Sh); Bruce Lee vs Invisible Man (So); Jekyll & Hyde vs Beowulf (M); Achilles vs Hamlet (Sa); Shakespeare vs Ancient Leshen (B); Angel vs Pandora (Sh); The Wayward Sisters vs Medusa (So); Golden Bat vs Annie Christmas (M); Nikola Tesla vs Loki (Sa); Titania vs Dr. Jill Trent (B) |
| R22 | #379–#396 | 3/3/4/4/4 | Chupacabra vs King Arthur (B); Bloody Mary vs Robin Hood (Sh); Bigfoot vs Little Red (So); Sun Wukong vs The Genie (M); Alice vs Yennenga (Sa); Oda Nobunaga vs Sherlock Holmes (B); Sinbad vs Tomoe Gozen (Sh); Blackbeard vs Muhammad Ali (So); Bruce Lee vs Harry Houdini (M); Dracula vs Beowulf (Sa); Achilles vs Invisible Man (B); Jekyll & Hyde vs Ancient Leshen (Sh); Angel vs Hamlet (So); Shakespeare vs Medusa (M); Golden Bat vs Pandora (Sa); The Wayward Sisters vs Loki (B); Titania vs Annie Christmas (Sh); Nikola Tesla vs Dr. Jill Trent (So) |
| R23 | #397–#414 | 4/4/3/3/4 | King Arthur vs Robin Hood (So); Bigfoot vs Chupacabra (M); Bloody Mary vs The Genie (Sa); Alice vs Little Red (B); Sun Wukong vs Sherlock Holmes (Sh); Sinbad vs Yennenga (So); Oda Nobunaga vs Muhammad Ali (M); Bruce Lee vs Tomoe Gozen (Sa); Blackbeard vs Beowulf (B); Achilles vs Harry Houdini (Sh); Dracula vs Ancient Leshen (So); Angel vs Invisible Man (M); Jekyll & Hyde vs Medusa (Sa); Golden Bat vs Hamlet (B); Shakespeare vs Loki (Sh); Titania vs Pandora (So); The Wayward Sisters vs Dr. Jill Trent (M); Nikola Tesla vs Annie Christmas (Sa) |
| R24 | #415–#432 | 3/4/4/4/3 | Bigfoot vs King Arthur (Sa); Robin Hood vs The Genie (B); Alice vs Chupacabra (Sh); Bloody Mary vs Sherlock Holmes (So); Sinbad vs Little Red (M); Sun Wukong vs Muhammad Ali (Sa); Bruce Lee vs Yennenga (B); Oda Nobunaga vs Beowulf (Sh); Achilles vs Tomoe Gozen (So); Blackbeard vs Ancient Leshen (M); Angel vs Harry Houdini (Sa); Dracula vs Medusa (B); Golden Bat vs Invisible Man (Sh); Jekyll & Hyde vs Loki (So); Titania vs Hamlet (M); Shakespeare vs Dr. Jill Trent (Sa); Nikola Tesla vs Pandora (B); The Wayward Sisters vs Annie Christmas (Sh) |
| R25 | #433–#450 | 4/3/3/4/4 | King Arthur vs The Genie (Sh); Alice vs Bigfoot (So); Robin Hood vs Sherlock Holmes (M); Sinbad vs Chupacabra (Sa); Bloody Mary vs Muhammad Ali (B); Bruce Lee vs Little Red (Sh); Sun Wukong vs Beowulf (So); Achilles vs Yennenga (M); Oda Nobunaga vs Ancient Leshen (Sa); Angel vs Tomoe Gozen (B); Blackbeard vs Medusa (Sh); Golden Bat vs Harry Houdini (So); Dracula vs Loki (M); Titania vs Invisible Man (Sa); Jekyll & Hyde vs Dr. Jill Trent (B); Nikola Tesla vs Hamlet (Sh); Shakespeare vs Annie Christmas (So); The Wayward Sisters vs Pandora (M) |
| R26 | #451–#468 | 4/4/4/3/3 | Alice vs King Arthur (M); The Genie vs Sherlock Holmes (Sa); Sinbad vs Bigfoot (B); Robin Hood vs Muhammad Ali (Sh); Bruce Lee vs Chupacabra (So); Bloody Mary vs Beowulf (M); Achilles vs Little Red (Sa); Sun Wukong vs Ancient Leshen (B); Angel vs Yennenga (Sh); Oda Nobunaga vs Medusa (So); Golden Bat vs Tomoe Gozen (M); Blackbeard vs Loki (Sa); Titania vs Harry Houdini (B); Dracula vs Dr. Jill Trent (Sh); Nikola Tesla vs Invisible Man (So); Jekyll & Hyde vs Annie Christmas (M); The Wayward Sisters vs Hamlet (Sa); Shakespeare vs Pandora (B) |
| R27 | #469–#486 | 3/3/4/4/4 | King Arthur vs Sherlock Holmes (B); Sinbad vs Alice (Sh); The Genie vs Muhammad Ali (So); Bruce Lee vs Bigfoot (M); Robin Hood vs Beowulf (Sa); Achilles vs Chupacabra (B); Bloody Mary vs Ancient Leshen (Sh); Angel vs Little Red (So); Sun Wukong vs Medusa (M); Golden Bat vs Yennenga (Sa); Oda Nobunaga vs Loki (B); Titania vs Tomoe Gozen (Sh); Blackbeard vs Dr. Jill Trent (So); Nikola Tesla vs Harry Houdini (M); Dracula vs Annie Christmas (Sa); The Wayward Sisters vs Invisible Man (B); Jekyll & Hyde vs Pandora (Sh); Shakespeare vs Hamlet (So) |
| R28 | #487–#504 | 4/4/3/3/4 | Sinbad vs King Arthur (So); Sherlock Holmes vs Muhammad Ali (M); Bruce Lee vs Alice (Sa); The Genie vs Beowulf (B); Achilles vs Bigfoot (Sh); Robin Hood vs Ancient Leshen (So); Angel vs Chupacabra (M); Bloody Mary vs Medusa (Sa); Golden Bat vs Little Red (B); Sun Wukong vs Loki (Sh); Titania vs Yennenga (So); Oda Nobunaga vs Dr. Jill Trent (M); Nikola Tesla vs Tomoe Gozen (Sa); Blackbeard vs Annie Christmas (B); The Wayward Sisters vs Harry Houdini (Sh); Dracula vs Pandora (So); Shakespeare vs Invisible Man (M); Jekyll & Hyde vs Hamlet (Sa) |
| R29 | #505–#522 | 3/4/4/4/3 | King Arthur vs Muhammad Ali (Sa); Bruce Lee vs Sinbad (B); Sherlock Holmes vs Beowulf (Sh); Achilles vs Alice (So); The Genie vs Ancient Leshen (M); Angel vs Bigfoot (Sa); Robin Hood vs Medusa (B); Golden Bat vs Chupacabra (Sh); Bloody Mary vs Loki (So); Titania vs Little Red (M); Sun Wukong vs Dr. Jill Trent (Sa); Nikola Tesla vs Yennenga (B); Oda Nobunaga vs Annie Christmas (Sh); The Wayward Sisters vs Tomoe Gozen (So); Blackbeard vs Pandora (M); Shakespeare vs Harry Houdini (Sa); Dracula vs Hamlet (B); Jekyll & Hyde vs Invisible Man (Sh) |
| R30 | #523–#540 | 4/3/3/4/4 | Bruce Lee vs King Arthur (Sh); Muhammad Ali vs Beowulf (So); Achilles vs Sinbad (M); Sherlock Holmes vs Ancient Leshen (Sa); Angel vs Alice (B); The Genie vs Medusa (Sh); Golden Bat vs Bigfoot (So); Robin Hood vs Loki (M); Titania vs Chupacabra (Sa); Bloody Mary vs Dr. Jill Trent (B); Nikola Tesla vs Little Red (Sh); Sun Wukong vs Annie Christmas (So); The Wayward Sisters vs Yennenga (M); Oda Nobunaga vs Pandora (Sa); Shakespeare vs Tomoe Gozen (B); Blackbeard vs Hamlet (Sh); Jekyll & Hyde vs Harry Houdini (So); Dracula vs Invisible Man (M) |
| R31 | #541–#558 | 4/4/4/3/3 | King Arthur vs Beowulf (M); Achilles vs Bruce Lee (Sa); Muhammad Ali vs Ancient Leshen (B); Angel vs Sinbad (Sh); Sherlock Holmes vs Medusa (So); Golden Bat vs Alice (M); The Genie vs Loki (Sa); Titania vs Bigfoot (B); Robin Hood vs Dr. Jill Trent (Sh); Nikola Tesla vs Chupacabra (So); Bloody Mary vs Annie Christmas (M); The Wayward Sisters vs Little Red (Sa); Sun Wukong vs Pandora (B); Shakespeare vs Yennenga (Sh); Oda Nobunaga vs Hamlet (So); Jekyll & Hyde vs Tomoe Gozen (M); Blackbeard vs Invisible Man (Sa); Dracula vs Harry Houdini (B) |
| R32 | #559–#576 | 3/3/4/4/4 | Achilles vs King Arthur (B); Beowulf vs Ancient Leshen (Sh); Angel vs Bruce Lee (So); Muhammad Ali vs Medusa (M); Golden Bat vs Sinbad (Sa); Sherlock Holmes vs Loki (B); Titania vs Alice (Sh); The Genie vs Dr. Jill Trent (So); Nikola Tesla vs Bigfoot (M); Robin Hood vs Annie Christmas (Sa); The Wayward Sisters vs Chupacabra (B); Bloody Mary vs Pandora (Sh); Shakespeare vs Little Red (So); Sun Wukong vs Hamlet (M); Jekyll & Hyde vs Yennenga (Sa); Oda Nobunaga vs Invisible Man (B); Dracula vs Tomoe Gozen (Sh); Blackbeard vs Harry Houdini (So) |
| R33 | #577–#594 | 4/4/3/3/4 | King Arthur vs Ancient Leshen (So); Angel vs Achilles (M); Beowulf vs Medusa (Sa); Golden Bat vs Bruce Lee (B); Muhammad Ali vs Loki (Sh); Titania vs Sinbad (So); Sherlock Holmes vs Dr. Jill Trent (M); Nikola Tesla vs Alice (Sa); The Genie vs Annie Christmas (B); The Wayward Sisters vs Bigfoot (Sh); Robin Hood vs Pandora (So); Shakespeare vs Chupacabra (M); Bloody Mary vs Hamlet (Sa); Jekyll & Hyde vs Little Red (B); Sun Wukong vs Invisible Man (Sh); Dracula vs Yennenga (So); Oda Nobunaga vs Harry Houdini (M); Blackbeard vs Tomoe Gozen (Sa) |
| R34 | #595–#612 | 3/4/4/4/3 | Angel vs King Arthur (Sa); Ancient Leshen vs Medusa (B); Golden Bat vs Achilles (Sh); Beowulf vs Loki (So); Titania vs Bruce Lee (M); Muhammad Ali vs Dr. Jill Trent (Sa); Nikola Tesla vs Sinbad (B); Sherlock Holmes vs Annie Christmas (Sh); The Wayward Sisters vs Alice (So); The Genie vs Pandora (M); Shakespeare vs Bigfoot (Sa); Robin Hood vs Hamlet (B); Jekyll & Hyde vs Chupacabra (Sh); Bloody Mary vs Invisible Man (So); Dracula vs Little Red (M); Sun Wukong vs Harry Houdini (Sa); Blackbeard vs Yennenga (B); Oda Nobunaga vs Tomoe Gozen (Sh) |
| R35 | #613–#630 | 4/3/3/4/4 | King Arthur vs Medusa (Sh); Golden Bat vs Angel (So); Ancient Leshen vs Loki (M); Titania vs Achilles (Sa); Beowulf vs Dr. Jill Trent (B); Nikola Tesla vs Bruce Lee (Sh); Muhammad Ali vs Annie Christmas (So); The Wayward Sisters vs Sinbad (M); Sherlock Holmes vs Pandora (Sa); Shakespeare vs Alice (B); The Genie vs Hamlet (Sh); Jekyll & Hyde vs Bigfoot (So); Robin Hood vs Invisible Man (M); Dracula vs Chupacabra (Sa); Bloody Mary vs Harry Houdini (B); Blackbeard vs Little Red (Sh); Sun Wukong vs Tomoe Gozen (So); Oda Nobunaga vs Yennenga (M) |

### 4.5 Негативные пробы Bracket 2C (14 героев без карт)

Для всех **14 / 14** Tier-3 героев зафиксировано идентичное поведение по HTTP GraphQL (`0` HTTP 500, `0` запущенных битых матчей):
1. `catalogHeroes`: все 14 героев возвращаются клиенту без флага неиграбельности (`TBUG-010`).
2. `selectHero`: **ПРИНЯТО (HTTP 200)** — `GameService.validateHeroId` не проверяет наличие карт (`TBUG-010`).
3. `toggleReady`: оба игрока могут нажать готовность.
4. `startGame`: **ЧИСТЫЙ ОТКАЗ (HTTP 200, `extensions.code = "BAD_REQUEST"`)** — `"У героя «<Name>» нет карт в БД — играть нечем"`.

---

## 5. Bracket 3 — Турнир живого упакованного клиента Unreal Engine 5

**Исполняемый файл:** `unreal/Unmatched/Saved/StagedBuilds/Windows/Unmatched.exe` (Win64 `Development`, запуск `-RenderOffScreen -unattended -nopause -nosplash -NoSound -ResX=1280 -ResY=720`) ↔ живой Docker-бэкенд `http://127.0.0.1:3000/graphql` (изолированные аккаунты `tourney_ue_host@test.local` и `tourney_ue_joiner@test.local`, строго последовательно 1 матч = 2 клиента).

### 5.1 Полная таблица 19 матчей (36/36 героев UE5 + Match 19 non-UE5 бонус)

| # | Host Hero | Joiner Hero | Доска | `roomId` | Wall (s) | Exit (H/J) | Max Seq (H/J) | Финальная фаза | V2 (H/J) | Expect / Env | Atk / Def / Sch | Зафиксированные замечания |
|---:|---|---|---|---:|---:|:---:|:---:|---|:---:|:---:|:---:|---|
| 01 | King Arthur | Medusa | Marmoreal | `cmx48ye4q009noh4mx44v86oc` | 59.0 | `0/0` | `68/68` | `GAME_OVER` | `True(6)` / `True(6)` | `OK/OK` | 6+6 / 4+1 / 1+2 | 5 trace errs (dual-resolve phase race) |
| 02 | Sinbad | Robin Hood | Sarpedon | `cmx491c3100g9oh4mq157qz6q` | 62.1 | `0/0` | `66/66` | `COMBAT` | `True(7)` / `True(7)` | `OK/OK` | 7+6 / 5+3 / 2+1 | **490 trace errs** (`482× 429` на `resolveCombat` — `TBUG-003`/`009`) |
| 03 | Sherlock Holmes | Dracula | Baskerville Manor | `cmx492o8400mmoh4m1g5tlojf` | 64.0 | `0/0` | `60/60` | `COMBAT` | `True(6)` / `True(6)` | `OK/OK` | 3+5 / 3+0 / 4+5 | **702 trace errs** (`354+346× 429` + `1× Could not acquire lock` — `TBUG-003`/`004`/`009`) |
| 04 | Jekyll & Hyde | Alice | Sherwood Forest | `cmx499aox00spoh4mawv8flm0` | 55.7 | `0/0` | `66/66` | `GAME_OVER` | `True(3)` / `True(3)` | `OK/OK` | 6+5 / 2+5 / 0+1 | `CARD-ART`: `jekyll-hyde:the-other-side-of-the-mushroom`; `PORTRAIT`: `dr-jekyll`, `mr-hyde` |
| 05 | The Wayward Sisters | Invisible Man | Soho | `cmx49aqwm00ypoh4m73p83mzv` | 56.3 | `0/0` | `81/81` | `ACTION_MANEUVER` | `True(4)` / `True(4)` | `OK/OK` | 4+5 / 5+3 / 1+3 | **6 `LogMaterial: Error` (Soho)**; 3× 429 pending; `CARD-ART` (2); `PORTRAIT`: `wayward-sister-1` |
| 06 | Sun Wukong | Loki | Marmoreal | `cmx49x9nl03atoh4mwmviquic` | 57.9 | `0/0` | `66/67` | `ACTION_MANEUVER` | `True(5)` / `True(5)` | `OK/OK` | 7+7 / 4+4 / 1+1 | `CARD-ART`: 3 карты Trick Локи под `sun-wukong:*` (`TBUG-007`) + `sun-wukong:tricked-you` (`TBUG-006`) |
| 07 | Pandora | The Genie | Sarpedon | `cmx49dp3u016doh4m5d2fb1sh` | 56.0 | `0/0` | `70/71` | `ACTION_MANEUVER` | `True(4)` / `True(4)` | `OK/OK` | 3+5 / 4+1 / 3+0 | Чисто (`0` ошибок; `Kakodaemon` в резерве `alive=0` по правилам) |
| 08 | Oda Nobunaga | Yennenga | Baskerville Manor | `cmx49f5lk01cpoh4m7m1w23mh` | 55.6 | `0/0` | `73/73` | `GAME_OVER` | `True(6)` / `True(6)` | `OK/OK` | 3+7 / 5+3 / 5+2 | `CARD-ART`: `yennenga:volley` (`TBUG-006`) |
| 09 | Bigfoot | Little Red | Sherwood Forest | `cmx49gm3k01jaoh4mlab6e2r5` | 47.9 | `0/0` | `51/51` | `GAME_OVER` | `True(4)` / `True(4)` | `OK/OK` | 3+6 / 4+3 / 2+0 | Чисто (`0` ошибок) |
| 10 | Achilles | Tomoe Gozen | Soho | `cmx49hx2t01o1oh4mzj08iayo` | 59.4 | `0/0` | `70/72` | `ACTION_MANEUVER` | `True(3)` / `True(3)` | `OK/OK` | 4+8 / 6+5 / 1+1 | **6 `LogMaterial: Error` (Soho)**; `CARD-ART`: `achilles:confront-any-demon-or-god` |
| 11 | Beowulf | Chupacabra | Marmoreal | `cmx49jg8m01ugoh4m7sjqsr0w` | 58.4 | `0/0` | `66/66` | `ACTION_MANEUVER` | `True(3)` / `True(3)` | `OK/OK` | 5+6 / 2+3 / 4+0 | Чисто (`0` ошибок) |
| 12 | Bruce Lee | Muhammad Ali | Sarpedon | `cmx49lej2020loh4me2rh3a4u` | 51.5 | `0/0` | `55/55` | `GAME_OVER` | `True(2)` / `True(2)` | `OK/OK` | 7+5 / 2+4 / 2+1 | Чисто (`0` ошибок) |
| 13 | Bloody Mary | Harry Houdini | Baskerville Manor | `cmx49ms3x025ooh4mujs2xblr` | 57.3 | `0/0` | `52/56` | `COMBAT_RESOLVE` | `True(3)` / `True(3)` | `OK/OK` | 5+5 / 3+4 / 1+0 | 1× `STATE_CHANGED` + 2× `AutoDrive` pending confirm (`0 chosen`); `CARD-ART` (2) |
| 14 | Hamlet | Shakespeare | Sherwood Forest | `cmx49o9wn02aroh4m8u5l5abx` | 58.3 | `0/0` | `72/72` | `COMBAT_RESOLVE` | `True(6)` / `True(6)` | `OK/OK` | 7+5 / 4+4 / 3+0 | Чисто (`0` ошибок) |
| 15 | Blackbeard | Annie Christmas | Soho | `cmx49psq702h9oh4mgcsos1p3` | 58.4 | `0/0` | `62/62` | `GAME_OVER` | `True(5)` / `True(5)` | `OK/OK` | 6+3 / 1+4 / 0+2 | **6 `LogMaterial: Error` (Soho)** |
| 16 | Nikola Tesla | Dr. Jill Trent | Marmoreal | `cmx49rbhf02mxoh4m5jlhsxxr` | 57.9 | `0/0` | `78/80` | `ACTION_MANEUVER` | `True(3)` / `True(3)` | `OK/OK` | 7+5 / 4+4 / 0+0 | `CARD-ART`: `dr-jill-trent:polyphase-coils` (`TBUG-006`) |
| 17 | Titania | Ancient Leshen | Sarpedon | `cmx49stmy02u0oh4myih3z9ie` | 59.0 | `0/0` | `72/73` | `ACTION_MANEUVER` | `True(5)` / `True(5)` | `OK/OK` | 6+4 / 3+4 / 4+3 | `CARD-ART`: `ancient-leshen:whisked-away` (`TBUG-006`) |
| 18 | Angel | Golden Bat | Baskerville Manor | `cmx49ucj6030ioh4m2exekmeq` | 58.3 | `0/0` | `73/73` | `COMBAT` | `True(3)` / `True(3)` | `OK/OK` | 6+9 / 5+3 / 1+2 | `CARD-ART`: `golden-bat:wisdom-of-ages` (`TBUG-006`) |
| 19 | Deadpool *(Tier-2)* | Geralt of Rivia *(Tier-2)* | Marmoreal | `cmx49vvay0370oh4mo7jinx4t` | 52.2 | `0/0` | `37/37` | `GAME_OVER` | `False(3)` / `False(3)` | `OK/OK` | 4+4 / 1+2 / 1+1 | Ожидаемый non-UE5 fallback: 0/3 V2, 3 портрета, 7/4 fallback-карт (`TBUG-010`) |

### 5.2 Матрица ассетов, диорам, аудио и материалов по 5 доскам (Bracket 3)

| Профиль доски | Матчи (клиенты) | `ExpectOk` / `Lights` / `EnvLayout` | EnvLayout (props / lights / fieldProps / shadows) | Ground / ConceptPaste | Аудио (`AMB` / `MUSIC`) | Дефекты материалов и стриминга |
|---|---|:---:|---|---|---|---|
| `marmoreal-original` | 5 (`M01,06,11,16,19`, 10 кл.) | `10/10` / `10/10` / `10/10` | `props=0`, `lights=5` (`combined=6`), `shadows=0`, `missing=0` | `ground=10/10`, `paste=10/10` | `MARMOREAL` / `MUS-MAP-MARMOREAL` | **Чисто** (`0` ошибок, `0` предупреждений) |
| `sarpedon-original` | 4 (`M02,07,12,17`, 8 кл.) | `8/8` / `8/8` / `8/8` | `props=76`, `lights=5` (`combined=6`), `shadows=54`, `missing=0` | `ground=8/8`, `paste=0/8` | `SARPEDON` / `MUS-MAP-SARPEDON` | **Чисто** (`0` ошибок, `0` предупреждений) |
| `baskerville-manor-authored` | 4 (`M03,08,13,18`, 8 кл.) | `8/8` / `8/8` / `8/8` | `props=54`, `lights=2` (`combined=3`), `fieldProps=12`, `shadows=54` | `ground=0/8`, `paste=0/8` | `BASKERVILLEMANOR` / `MUS-MAP-BASKERVILLEMANOR` | `SkipPackage`: `MI_TableBase_T2b_Baskervillemanor` (`8/8` кл. — `TBUG-015`) |
| `sherwood-forest-authored` | 3 (`M04,09,14`, 6 кл.) | `6/6` / `6/6` / `6/6` | `props=79`, `lights=1` (`combined=2`), `fieldProps=10`, `shadows=79` | `ground=0/6`, `paste=0/6` | `SHERWOODFOREST` / `MUS-MAP-SHERWOODFOREST` | `SkipPackage`: `MI_TableBase_T2b_Sherwoodforest` (`6/6` кл. — `TBUG-015`) |
| `soho-authored` | 3 (`M05,10,15`, 6 кл.) | `6/6` / `6/6` / `6/6` | `props=46`, `lights=5` (`combined=6`), `shadows=42`, `missing=0` | `ground=0/6`, `paste=6/6` | `SOHO` / `MUS-MAP-SOHO` | **18 `LogMaterial: Error`** (`M_Soho_LitLampPBR` uncooked ShaderMap), **7 материалов без флага Nanite** (вкл. `M_ConceptPaste`, `MI_ConceptPaste_Anim`), **2 translucent-фонаря** (`M_Soho_WarmLampGlass` на `SM_PH_StreetLamp01/02`) (`TBUG-005`) + `SkipPackage`: `MI_TableBase_T2b_Soho` (`TBUG-015`) |

### 5.3 Покрытие 3D-фигур, анимаций, аудио, HUD и гигиена прогона

- **3D-фигуры и анимации (`ARTPREVIEW heroesV2`):** На всех **36 / 36** клиентах матчей M01–M18 зафиксировано `allV2Mapped=True`, **0** `missing=` фолбэков, **0** недостающих анимационных клипов (`4/4` клипов на каждой из **62 / 63** уникальных заспавненных мешей `SK_*_TabletopMetal`, включая живую трансформацию `SK_DrJekyll_TabletopMetal` → `SK_MrHyde_TabletopMetal` в M04, `SK_SunWukongClone_TabletopMetal` в M06, всех трёх `SK_WaywardSister{,2,3}_TabletopMetal` в M05 и всех сайдкиков). Единственная не заспавненная на доске фигура из 63 — `SK_Kakodaemon_TabletopMetal` (Pandora, M07), оставшаяся в резерве `alive=0` по правилам (портрет загружен, ассеты включены в `DirectoriesToAlwaysCook` в `DefaultGame.ini:255-256,275`).
- **Аудио, UMG HUD и строковые таблицы:** **0** предупреждений `LogS08AudioDirector`, **0** отсутствующих UMG-слотов, **0** ошибок `MISSING STRING TABLE` на всех 38 клиентских запусках. Единственное локализационное замечание — смешанные EN/RU строки в `MS-STATUS` (`TBUG-016`).
- **Гигиена среды:** `STRAY_PROCS=0`, временные директории `Unmatched/Saved` и `Engine/Saved` в `StagedBuilds/Windows` удалены (`exists=False`), у тестовых аккаунтов `tourney_ue_host@test.local` и `tourney_ue_joiner@test.local` осталось `0` активных матчей.
