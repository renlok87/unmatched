# Единый реестр верифицированных дефектов турнира Unmatched (`TBUG-001` .. `TBUG-018`)

**Дата:** 2026-12-01  
**Базовый коммит:** `ef05d6772`  
**Источники:** Дедуплицированная сводка всех находок Bracket 1 (`2 485` engine-матчей + статический аудит 84 героев / 880 карт / 5 досок), Bracket 2 (`685` официальных + `9` калибровочных GraphQL API прогонов, `79 904` HTTP-вызовов) и Bracket 3 (`19` матчей = `38` запусков Win64 UE5-клиента).  
**Политика верификации:** Каждая указанная ниже ссылка `file:line` и каждое имя символа проверены непосредственно по исходному коду репозитория на коммите `ef05d6772`.  
**Связанные документы:**
- Турнирные сетки и метрики: `docs/architecture/2026-12-01-tournament-brackets-and-results.md`
- Волновой план исправлений: `docs/architecture/2026-12-01-tournament-bugfix-plan.md`

---

## 1. Сводная панель дефектов (Summary Dashboard)

Всего после дедупликации кросс-уровневых пересечений (`B2-BUG-01` ↔ `UE-B3-05`, `B2-BUG-03` ↔ `M03`, `B2-BUG-04` ↔ `UE-B3-08`) и структурирования статического аудита БД зафиксировано и **полностью закрыто 18 из 18 дефектов** (**0 P0**, **5 P1**, **9 P2**, **4 P3**): **17** в статусе **`FIXED & VERIFIED`** и **1** (`TBUG-018`) в статусе **`CLOSED (Option A: Clean 36 Roster gating + Tier-2 DB hygiene)`**.

| Слой (Layer) | P0 (Блокер) | P1 (Крит.) | P2 (Высок.) | P3 (Низк./Дорожная карта) | Всего | Статус закрытия | ID дефектов |
|---|---:|---:|---:|---:|---:|---|---|
| **Engine / Rules** | 0 | 2 | 0 | 0 | **2** | **2/2 FIXED & VERIFIED** | `TBUG-001`, `TBUG-002` |
| **Backend API / Concurrency** | 0 | 2 | 1 | 1 | **4** | **4/4 FIXED & VERIFIED** | `TBUG-003`, `TBUG-004`, `TBUG-010`, `TBUG-017` |
| **DB / Content / Tier-2** | 0 | 0 | 4 | 1 | **5** | **4/4 FIXED & VERIFIED + 1 CLOSED (Option A)** | `TBUG-011`, `TBUG-012`, `TBUG-013`, `TBUG-014`, `TBUG-018` |
| **UE5 Assets / HUD / Localization** | 0 | 1 | 4 | 2 | **7** | **7/7 FIXED & VERIFIED** | `TBUG-005`, `TBUG-006`, `TBUG-007`, `TBUG-008`, `TBUG-009`, `TBUG-015`, `TBUG-016` |
| **ИТОГО** | **0** | **5** | **9** | **4** | **18** | **18 / 18 ЗАКРЫТО (100%)** | `TBUG-001` .. `TBUG-018` |

### 1.1 Матрица верификационного закрытия (Verification Closure Matrix)

Все 5 ворот верификации пройдены на **100%** после завершения Волн 1–3 (`2026-12-01`):

| Гейт / Источник | Охват (`TBUG-*`) | Результат | Ключевые подтверждённые метрики |
|---|---|---|---|
| **UE 5.9 Headless Asset Audit** (`fix-ue-assets`, `#126`) | `TBUG-005`, `TBUG-015` | **PASS** | `VERIFY_DONE ok=True failures=0 mats=13 mis=54 meshes=42 naniteOn=0`; `M_Soho_LitLampPBR` (`px=359, vx=153`), `0` `LogMaterial: Error`, `0` Nanite/Glass/Recompile warnings; `5/5` `MI_TableBase_T2b_*` загружены чисто; `test_concept_paste_assets.py` **34/34 OK**. |
| **UE5 C++ Build, Automation & Shipping 10-Flag Scan** (`verify-ue-build`, `#130`) | `TBUG-006`..`010`, `015`, `016` | **PASS** | `UnmatchedEditor Dev` (`251/251`, `0` err) & `Unmatched Shipping` (`181/181`, `0` err); UE5 Automation **`602/602 PASSED`** (`0` fail/fatal, `10/10` новых/расширенных тестов); Shipping 10-flag scan **`0/0`** (ASCII & UTF-16LE). |
| **Backend TS/Jest/Prisma, Admin, Contract Gate, Engine Sweep & Live Docker `:3000`** (`verify-backend`, `#132`) | `TBUG-001`..`004`, `007`, `010`..`014`, `017`, `018` | **PASS** | Backend Jest **`2,157 passed, 0 failed`** (`111/115` suites); Admin **`187/187`** + `typecheck:graphql` (`32 DTO / 308 fields`); `prisma migrate diff` clean; `contract_gate.py` **`7/7 PASS`**, `validate_registry` `errors: 0`, `pytest hud_contract` **`98/98`**; live DB: `0` string hp/mv, `0` stale solo sidekicks, `70/70` init (`Daredevil=22, Elektra=20, 68×30`), `seed=100419` **`FINISHED` (`replayOk=true`)** + **`100/100`** multi-hero engine sweep (`0` deadlocks/ghosts, `6 066/6 066` Loki Tricks `sourceHeroSlug="loki"`); Docker `:3000` live probes (`0` cross-user 429, `CONFLICT=2 / 500=0`, `14/14` zero-card blocked, `36/34/14` tiers, `3/3` live matches `p50=53.4ms, p95=245.5ms, 0` Prisma/500/429). |
| **Sequential Win64 Dev + Shipping Packaging** (`verify-ue-build`, `#133`) | `TBUG-005`..`010`, `015`, `016` | **PASS** | Dev (`UAT_EXIT=0`, `326s`, `0` cook errors) & Shipping (`UAT_EXIT=0`, `82.1s`, `0` cook errors, **`0 .pdb`**, packaged 10-flag scan **`0/0`**); `5/5` `MI_TableBase_T2b_*` + Soho материалы верифицированы в `Unmatched-Windows.utoc`. |
| **5/5 Live Packaged UE5 Re-Verification Matches** (`verify-ue-build`, `#137`) | `TBUG-001`..`010`, `015`..`017` | **PASS** | `5/5` последовательных матчей Win64 `Unmatched.exe` ↔ Docker `:3000` (`10/10` клиентов `exit=0`, `-S08Lang=ru`): **`0` `LogMaterial: Error` / `0` Nanite / `0` Glass / `0` `SkipPackage` / `0` `PORTRAIT fallback` / `0` `CARD-ART fallback` / `0` mixed EN/RU templates (`1 431` строк `MS-STATUS`) / `0` `429` / `0` `500` / `0` Prisma errors**; `5/5` `MI_TableBase_T2b_*` загружены; Loki Tricks (`2×`) и Houdini `Set the Stage` (`2×`, `16` `REVEALED_CARD_CHOICE`, `0` `0 chosen`) подтверждены вживую. |

### 1.2 Краткий индекс `TBUG-001` .. `TBUG-018`

| ID | Sev | Слой | Источник(и) | Волна | Статус | Краткое описание |
|---|---|---|---|---|---|---|
| `TBUG-001` | **P1** | Engine / Rules | `B1-CL-01` | Wave 1 | **FIXED & VERIFIED** | Постоянный дедлок при поражении бойца (уже стоящего в обязательном `PLACE`/`MOVE`/`TARGET_FIGHTER`) подэффектом схемы или exhaustion |
| `TBUG-002` | **P1** | Engine / Rules | `B2-BUG-02` | Wave 1 | **FIXED & VERIFIED** | Harry Houdini `Set the Stage` (`STACK_FROM_HAND`) утечка уже сброшенной карты схемы в `pendingEffects[0].revealedCards` + риск дедлока |
| `TBUG-003` | **P1** | Backend API / Concurrency | `B2-BUG-01`, `UE-B3-05` | Wave 1 | **FIXED & VERIFIED** | `GqlThrottlerGuard` падает на общий IP-бакет на всех авторизованных мутациях (расширено до 30/30 `@Throttle`-хендлеров) |
| `TBUG-004` | **P1** | Backend API / Concurrency | `B2-BUG-03`, `B3-M03` | Wave 1 | **FIXED & VERIFIED** | Конкуренция за Redis-лок `game:{gameId}` в `COMBAT_RESOLVE` (`VS_AI` / dual-client) отдаёт необработанный `INTERNAL_SERVER_ERROR` |
| `TBUG-005` | **P1** | UE5 Assets / HUD / Loc | `UE-B3-01` | Wave 1 | **FIXED & VERIFIED** | Soho Win64 packaged: `M_Soho_LitLampPBR` uncooked ShaderMap + 7 материалов без флага Nanite (вкл. `M_ConceptPaste`) + translucent на Nanite-фонарях |
| `TBUG-006` | **P2** | UE5 Assets / HUD / Loc | `UE-B3-02` | Wave 2 | **FIXED & VERIFIED** | HUD боя удерживает устаревший `DeckSlug` предыдущего боя (`CombatStage.IsActive()` vs `UmCombatStaged()`), вызывая `CARD-ART fallback` |
| `TBUG-007` | **P2** | UE5 Assets / HUD / Loc | `UE-B3-03` | Wave 2 | **FIXED & VERIFIED** | Карты Trick Локи в руке соперника ищут арт по `HeroSlug` владельца руки (`sun-wukong:trick-*`) вместо `loki:trick-*` |
| `TBUG-008` | **P2** | UE5 Assets / HUD / Loc | `UE-B3-04` | Wave 2 | **FIXED & VERIFIED** | `PORTRAIT fallback` для runtime-имён составных/трансформируемых героев (`dr-jekyll`, `mr-hyde`, `wayward-sister-1`) |
| `TBUG-009` | **P2** | UE5 Assets / HUD / Loc | `UE-B3-05`, `B3-M13` | Wave 2 | **FIXED & VERIFIED** | Неограниченный шторм повторов `resolveCombat` в `RunS09Auto`, повторный toggle в `REVEALED_CARD_CHOICE` и обработка `TOO_MANY_REQUESTS` |
| `TBUG-010` | **P2** | Backend API / Concurrency | `B2-BUG-04`, `UE-B3-08` | Wave 2 | **FIXED & VERIFIED** | `catalogHeroes` отдаёт все 84 записи без `playableTier`, а `selectHero` принимает 14 героев без карт (ошибка только на `startGame`) |
| `TBUG-011` | **P2** | DB / Content / Tier-2 | `B1 §5.2` | Wave 2 | **FIXED & VERIFIED** | Некорректные размеры стартовых колод Tier-2 (`Black Widow=30`, `Buffy=30`, `Geralt=30`; `Elektra=20` подтверждена канонической) |
| `TBUG-012` | **P2** | DB / Content / Tier-2 | `B1 §5.3` | Wave 2 | **FIXED & VERIFIED** | Сломанный спавн мульти-бойцов и метаданные сайдкиков у 6 героев Tier-2 (`Raptors`, `Cloak Dagger`, `Yennefer & Triss`, `Buffy`, `Ms. Marvel`, `Krang`) |
| `TBUG-013` | **P2** | DB / Content / Tier-2 | `B1 §5.3` | Wave 2 | **FIXED & VERIFIED** | 23 соло-/спец-героя (в т.ч. 12 Tier-1 UE5!) содержат мусорный `sidekicks` JSON (3 чужих сайдкика + 20 `"Unknown"`) |
| `TBUG-014` | **P2** | DB / Content / Tier-2 | `B1 §5.3` | Wave 2 | **FIXED & VERIFIED** | 81 запись `sidekicks` JSON у 48 героев хранит `health`/`movement` как строки (`"6"`, `"2"`) вместо чисел |
| `TBUG-015` | **P3** | UE5 Assets / HUD / Loc | `UE-B3-06` | Wave 3 | **FIXED & VERIFIED** | Отсутствуют материалы лотка `MI_TableBase_T2b_{Baskervillemanor,Sherwoodforest,Soho}` (`LogStreaming: SkipPackage` в 20/20 авторских запусках) |
| `TBUG-016` | **P3** | UE5 Assets / HUD / Loc | `UE-B3-07` | Wave 3 | **FIXED & VERIFIED** | Смешанные EN/RU строки в `MS-STATUS` (трейс + legacy Slate + fallback) при `SETTINGS language=ru` |
| `TBUG-017` | **P3** | Backend API / Concurrency | `B2-BUG-05` | Wave 3 | **FIXED & VERIFIED** | Хвост латентности мутаций `>500 ms` (макс. `820 ms`, 68/75 299 вызовов в 2A) при конкурентной записи полного JSON `GameState` |
| `TBUG-018` | **P3** | DB / Content / Tier-2 | `B1 §5.4–5.5` | Wave 3 | **CLOSED (Option A)** | Незавершённый контур правил Tier-2: закрыт по Опции A (`Clean 36 Roster` gating через `playableTier` + полная гигиена БД Tier-2) |

---

## 2. Подробный мастер-реестр дефектов (`TBUG-001` .. `TBUG-018`)

### `TBUG-001` — Постоянный дедлок при поражении бойца, стоящего в обязательном `PendingEffect`, последующим подэффектом схемы или exhaustion

- **Severity:** `P1` | **Layer:** `Engine / Rules` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 1
- **Найдено в:** Bracket 1 (`B1-CL-01`) — **1 / 2 485** матчей (`Dracula` vs `Sherlock Holmes` на `Baskerville Manor · authored map`).
- **Точное воспроизведение:**
  - `seed=100419` (R4 M19, `first=u2`, `phase=ACTION_MANEUVER`, `turn=33`, `seq=154`, `cmds=153`, `replayOk=true`).
  - Последние 5 команд: `#150 u1:beginManeuver → #151 u1:maneuver → #152 u2:beginManeuver → #153 u2:maneuver → #154 u2:scheme` (`Administer Aid`, id `cmq7d7bbz011ewi749lrg1rjl`).
  - Предусловие: у Шерлока `drawPile.length === 0`, у Dr. Watson `health <= 2`, разыгрывается `Administer Aid` (`PLACE Dr. Watson` → `HEAL` → `DRAW_CARD 1`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* Партия навсегда зависает на `pendingEffects[0]` (`type: "PLACE"`, `optional: false`, `fighterIds: ["f-0-sk0"]`, Dr. Watson уже мёртв). `resolvePendingEffect` отклоняет ход («Боец не найден или повержен»), `declinePendingEffect` отклоняет («Этот выбор обязателен — его нельзя отклонить»), `buildSystemPendingFallback` возвращает `null`, все остальные команды отклоняются («Resolve the pending choice first»).
  - *Ожидаемое:* После того как подэффект `DRAW_CARD 1` (или after-scheme эффект) убивает Dr. Watson уроном от истощения колоды, невалидная голова очереди `PLACE` должна автоматически удаляться через `pruneHeadPendingsWithoutTargets` с записью в `skippedEffects`.
- **Верифицированная первопричина:**
  1. `backend/src/game-engine/effects/card-effect-executor.service.ts:307-324` (`applyOneEffectPruned`): строка **`:313`** содержит ранний выход `if ((state.metadata.pendingEffects?.length ?? 0) > 0) return outcome;`. Когда подэффект 0 (`PLACE Dr. Watson`) добавляет pending, Dr. Watson ещё жив. Когда подэффект 2 (`DRAW_CARD 1`) наносит 2 урона истощения и убивает Dr. Watson, `state.metadata.pendingEffects.length` уже `> 0`, поэтому `pruneHeadPendingsWithoutTargets` на `:314` **пропускается**.
  2. `backend/src/game-engine/effects/card-effect-executor.service.ts:181-206` (`executeOnPlayEffects`), `:209-253` (`executeChosenEffects`) и `:271-292` (`executeHandTimingEffects`) не вызывают `pruneHeadPendingsWithoutTargets` по завершении цикла подэффектов.
  3. `backend/src/game-engine/services/action-handlers/scheme-action.handler.ts:80-124` (`executePlayScheme`): после `executeOnPlayEffects` (`:81-87`) и `triggerHeroAfterScheme` (`:110`) также не вызывается `pruneHeadPendingsWithoutTargets`.
  4. `backend/src/game-engine/effects/pending-targets.ts:65-76,90-106` (`pruneHeadPendingsWithoutTargets`, `pendingHasValidTarget`) корректно определяет `pendingHasValidTarget === false` для поверженного Dr. Watson, но просто не вызывается.
- **Радиус поражения (Blast Radius):**
  - **Tier-1 UE5:** `Sherlock Holmes — Administer Aid` (`PLACE → HEAL → DRAW_CARD`); `Little Red — Never Leave the Path 🐺` (`PLACE → GAIN_ACTION → DAMAGE → DRAW_CARD → CHOOSE_ONE`).
  - **Tier-2 DB:** Любая схема с обязательным `PLACE`/`MOVE`/`TARGET_FIGHTER` у `Michelangelo` (after-scheme добор может вызвать exhaustion), а также любая будущая многошаговая карта, где последующий подэффект наносит урон/убивает цель предыдущего pending в `executeOnPlayEffects` / `executeChosenEffects` / `executeHandTimingEffects`.

---

### `TBUG-002` — Harry Houdini `Set the Stage` (`STACK_FROM_HAND`) утечка уже сброшенной карты схемы в `pendingEffects[0].revealedCards`

- **Severity:** `P1` | **Layer:** `Engine / Rules` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 1
- **Найдено в:** Bracket 2 (`B2-BUG-02`) — **24 живых инцидента**: `23` события в `18` матчах Bracket 2A + `1` зависание в первичном прогоне Bracket 2B #23 (`gameId=cmx49a8wr05gywizk3rzseu7g`, `seq=46`); `1 325` отказов `Карты для возврата в колоду недоступны` в `qa-server-3001.log`.
- **Точное воспроизведение:**
  - Примеры из Bracket 2A: M#31 R2 `Harry Houdini vs The Genie @ Soho` (`gameId=cmx49ng0u0kq0wizkrs7nk7y1`, `seq=76`, `effectId=cmq7d7azd00lmwi74cvv3ffzq-fullText-2-p0`, фантомная карта `cmq7d7azd00lmwi74cvv3ffzq::1`); M#99 R6 (`cmx49rdia0wawwizktsjx7de6`, `seq=2`); M#150 R9 (`cmx49uhfz157rwizkgxmqsvdp`, `seq=2` и `seq=4`).
  - Предусловие: Harry Houdini разыгрывает схему `Set the Stage` (`Draw 3 cards. Then, put a card in your hand on top of your deck.`). Затем игрок, UI или `buildSystemPendingFallback` выбирает `revealedCards[0]` (саму карту `Set the Stage`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* `pendingEffects[0].revealedCards` включает саму разыгранную карту `Set the Stage` (чаще всего под индексом `[0]`), хотя в итоговом снимке она уже перемещена в `discardPiles[userId]`. Попытка выбрать её отклоняется с `BAD_USER_INPUT [STATE_CHANGED]: "Карты для возврата в колоду недоступны"`. `buildSystemPendingFallback` и `AiDecisionService` выбирают `revealed[0]` и промахиваются; если же разыграть `Set the Stage` при пустой колоде и 0 других карт в руке, `revealed` имеет длину 1 (только сама `Set the Stage`), затем рука пустеет при сбросе — возникает **постоянный дедлок**.
  - *Ожидаемое:* Разыгранная схема должна исключаться из руки ДО создания выбора `STACK_FROM_HAND` (или фильтроваться в `openHandChoice`), а при пустой остаточной руке pending `STACK_FROM_HAND` не должен открываться (пропуск эффекта без зависания).
- **Верифицированная первопричина:**
  1. `backend/src/game-engine/services/action-handlers/scheme-action.handler.ts:80-108` (`executePlayScheme`): вызывает `cardEffectExecutor.executeOnPlayEffects(nextState, playedCard, userId)` на **`:81-87`**, и только ПОСЛЕ этого на **`:106`** удаляет `playedCard` из руки через `deckManagement.discardCard(...)`.
  2. `backend/src/game-engine/effects/handlers/card-deck.handler.ts:227-231` направляет `STACK_FROM_HAND` в `openHandChoice(state, effect, context)`.
  3. `backend/src/game-engine/effects/handlers/effect-handler.types.ts:290-324` (`openHandChoice`): на **`:305`** берёт `const revealed = next.handZones[ownerId]?.cards ?? [];` без фильтрации `card.id !== context.card.id`.
  4. `backend/src/game-engine/services/action-handlers/pending-card-choices.handler.ts:74-79` (`resolveRevealedCardChoice`): проверяет наличие выбранных карт в `ownerHand.cards` (откуда `Set the Stage` уже сброшена) и возвращает `STATE_CHANGED`.
  5. `backend/src/game-engine/services/action-handlers/pending-choice.handler.ts:481-486` (`buildSystemPendingFallback`): слепо берёт `revealed.slice(0, count)` без пересечения с текущей рукой `state.handZones[ownerId]`.
- **Радиус поражения (Blast Radius):**
  - **Tier-1 UE5:** `Harry Houdini — Set the Stage` (`compound-matcher.ts:118-120`, 2 копии в колоде) — ломает каждый розыгрыш карты в UI, AI и таймауте.
  - **Общий движок / будущие карты:** любой `SCHEME` с `STACK_FROM_HAND` (`hero-matchers.ts:35-37`, потенциально `Doctor Strange — No Really, I'm a Doctor`) или любой эффект схемы, инспектирующий собственную руку (`handZones[userId]`) во время `executeOnPlayEffects`.

---

### `TBUG-003` — `GqlThrottlerGuard` падает на общий IP-бакет на всех 18 мутациях лобби и геймплея

- **Severity:** `P1` | **Layer:** `Backend API / Concurrency` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 1
- **Найдено в:** Bracket 2 (`B2-BUG-01`) + независимо подтверждено живыми 429-штормами в Bracket 3 (`UE-B3-05`: M02 Joiner `482×`, M03 Host `354×`, M03 Joiner `346×`, M05 Joiner `3×`, первичный M06 Host `3×` на `http://127.0.0.1:3000/graphql`).
- **Точное воспроизведение:**
  - Запустить 2 клиентов (два игрока за одним корпоративным NAT/Wi-Fi или два локальных UE5-клиента на `127.0.0.1`) с разными JWT-аккаунтами и выполнить `>5 startGame/min` суммарно или `>20 attack/playDefense/resolveCombat/playScheme/min` суммарно на `:3000`.
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* Оба авторизованных пользователя попадают в один IP-бакет (`req.ip`) и получают `ThrottlerException: Too Many Requests` (`TOO_MANY_REQUESTS`), блокируя друг друга в активном матче. В Bracket 3 это вызвало обрыв 3 попыток `resolvePendingEffect` в M05/M06 и лавину 429 в M02/M03.
  - *Ожидаемое:* Как задокументировано в самом классе `GqlThrottlerGuard` (`gql-throttler.guard.ts:47-48`), для всех авторизованных GraphQL-операций трекер должен быть строго `per-user` (по JWT `user.id`), чтобы клиенты за одним NAT/localhost не блокировали друг друга, при сохранении защиты от alias-batching (`gql-throttler.guard.ts:90-107`).
- **Верифицированная первопричина:**
  1. `backend/src/games/guards/gql-throttler.guard.ts:81-88`: глобальный `APP_GUARD` (`GqlThrottlerGuard`) исполняется ДО метод-уровневых `@UseGuards(GqlAuthGuard)`. Он откладывает проверку до post-auth (`!gqlReq?.user?.id`) **ТОЛЬКО** если `GqlThrottlerGuard` явно перечислен в `@UseGuards(...)` метода/класса (`hasLocalThrottleGuard && allGuards.includes(GqlAuthGuard)`).
  2. `backend/src/games/game.resolver.ts:57`: только запрос `gameByCode` содержит `@UseGuards(GqlAuthGuard, GqlThrottlerGuard)`. Все **8 мутаций лобби** в `game.resolver.ts:150-257` (`createGame` 10/m, `joinGame` 15/m, `leaveGame` 10/m, `startGame` 5/m, `abortGame` 5/m, `toggleReady` 20/m, `selectHero` 10/m, `selectBoard` 10/m) имеют только `@UseGuards(GqlAuthGuard)`.
  3. `backend/src/games/resolvers/game-actions.resolver.ts:210-519`: все **10 геймплейных мутаций** (`beginManeuver` 30/m, `maneuver` 30/m, `discardToLimit` 30/m, `moveFighter` 30/m, `attack` 20/m, `playDefense` 20/m, `playScheme` 20/m, `resolvePendingEffect` 30/m, `declinePendingEffect` 30/m, `resolveCombat` 20/m, `endTurn` 30/m, `pass` 20/m, `toggleDoor` 30/m, `setStance` 30/m — всего 14 `@Mutation` в `GameActionsResolver`, из них 10 активных игровых + 2 deprecated + `toggleDoor`/`setStance`, итого 22 `@Mutation` суммарно в двух резолверах, ни одна не несёт `GqlThrottlerGuard`!).
- **Радиус поражения (Blast Radius):** 100% авторизованных мутаций лобби и матчей для любых пользователей за общим NAT/прокси/localhost, а также все автоматические E2E/турнирные прогоны.

---

### `TBUG-004` — Конкуренция за Redis-лок `game:{gameId}` в `COMBAT_RESOLVE` (`VS_AI` и dual-client PvP) отдаёт необработанный `INTERNAL_SERVER_ERROR`

- **Severity:** `P1` | **Layer:** `Backend API / Concurrency` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 1
- **Найдено в:** Bracket 2 калибровка (`B2-BUG-03`: **2×** в `VS_AI #2` `Medusa vs King Arthur @ Sarpedon`, `gameId=cmx4964zi00zmwizk5fadw5da`, `142 ms` каждая, `6` строк лога `Could not acquire lock`) + подтверждено в Bracket 3 (`M03 Joiner`, `Sherlock Holmes vs Dracula`, `room=cmx492o8400mmoh4m1g5tlojf`, `1× RESOLVE failed: Could not acquire lock`).
- **Точное воспроизведение:**
  - В `VS_AI`: человек играет `playDefense` (переводя бой в `COMBAT_RESOLVE`) и в течение ~100–200 ms вызывает `resolveCombat`, пока фоновый `AiTurnService.maybeRunAiTurns()` уже удерживает Redis-лок `game:{gameId}`.
  - В PvP: оба клиента одновременно отправляют `resolveCombat` (M03).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* Сервер возвращает GraphQL-ошибку с `extensions.code = "INTERNAL_SERVER_ERROR"` и сырым сообщением `"Could not acquire lock: game:<id>"` (в production-режиме скрывается за generic `"Internal server error"`, что ломает UX и алерты мониторинга 500-х ошибок).
  - *Ожидаемое:* Конкуренция за блокировку партии — штатная ситуация многопользовательской/AI-синхронизации. Должна возвращаться типизированная ошибка `ConflictException` (`extensions.code = "CONFLICT"` с понятным `ruleCode`, например `GAME_LOCKED` / `STATE_CHANGED`) после достаточного короткого backoff-ожидания, а в `VS_AI` `resolveCombat` не должен конфликтовать с мгновенным fire-and-forget шагом ИИ.
- **Верифицированная первопричина:**
  1. `backend/src/common/services/distributed-lock.service.ts:223-239` (`withLockOptions`): на **`:231`** при неудачном `acquireLock` бросается нетипизированный `throw new Error(\`Could not acquire lock: ${key}\`);`.
  2. `backend/src/games/resolvers/game-actions.resolver.ts:124-200` (`executeMutation`): вызов `this.distributedLockService.withLockOptions(...)` находится на **`:130`** — **СНАРУЖИ** блока `try/catch` (`:133-187`) и использует всего `{ ttl: 10000, retryCount: 1, retryDelay: 100 }` (`:189`). Исключение из `:231` минует `try/catch` и попадает прямо в `formatGraphqlError` (`backend/src/graphql/graphql.module.ts:161-215`), который классифицирует голый `Error` как `INTERNAL_SERVER_ERROR`.
  3. `backend/src/games/resolvers/game-actions.resolver.ts:195-197` и `backend/src/games/services/ai-turn.service.ts:239-267,270-319` (`runOneStep`): сразу после `playDefense` `executeMutation` запускает fire-and-forget `aiTurnService.maybeRunAiTurns(dto.gameId)`, который немедленно берёт тот же лок `game:{gameId}` (`ai-turn.service.ts:271-272`) для авто-разрешения `COMBAT_RESOLVE`, тогда как `CombatResolveGuard` (`backend/src/games/guards/game-turn.guard.ts:230-265`) параллельно допускает `resolveCombat` от человека.
- **Радиус поражения (Blast Radius):** Любая партия `VS_AI` при ручном нажатии «Разрешить бой» сразу после защиты, а также любая PvP-партия при одновременном `resolveCombat` от обоих игроков (и любые конкурентные мутации в одной игре).

---

### `TBUG-005` — Карта Soho в упакованном Win64-клиенте: нескомпилированный ShaderMap `M_Soho_LitLampPBR`, 7 материалов без флага Nanite (вкл. `M_ConceptPaste`) и полупрозрачное стекло на Nanite-фонарях

- **Severity:** `P1` | **Layer:** `UE5 Assets / HUD / Localization` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 1
- **Найдено в:** Bracket 3 (`UE-B3-01`) — **100% воспроизведение** на всех **3 / 3** матчах Soho (`M05`, `M10`, `M15` — **6 / 6** клиентских логов Host & Joiner): **18** `LogMaterial: Error` (`3`/клиент) и **13** уникальных предупреждений Nanite/материалов.
- **Точное воспроизведение:**
  - Запустить упакованный `unreal/Unmatched/Saved/StagedBuilds/Windows/Unmatched.exe` в любой матч на доске `Soho · authored map` (`cc92745cc858c94223a24c9be`), например M05 (`cmx49aqwm00ypoh4m73p83mzv`), M10 (`cmx49hx2t01o1oh4mzj08iayo`), M15 (`cmx49psq702h9oh4mgcsos1p3`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:*
    1. `LogMaterial: Error: Loading a material resource None with an invalid ShaderMap!` (×2/клиент) + `Tried to access an uncooked shader map ID in a cooked application` → `/Game/EnvKit/Soho/Materials/M_Soho_LitLampPBR` не компилируется для `PCD3D_SM6` и сбрасывается на `Default Material` (серая шашка).
    2. **7 материалов** отсутствуют с флагом `bUsedWithNanite` и в cooked-сборке принудительно заменяются на `Default Material`:
       - `/Game/EnvMaps/ConceptPaste/M_ConceptPaste`
       - `/Game/EnvMaps/ConceptPaste/MI_ConceptPaste_Anim`
       - `/Game/EnvKit/Soho/PolyHaven/modular_wooden_pier/modular_wooden_pier_1k/Materials/modular_wooden_pier_planks`
       - `/Game/EnvKit/Soho/PolyHaven/modular_wooden_pier/modular_wooden_pier_1k/Materials/modular_wooden_pier_poles`
       - `/Game/EnvKit/Soho/PolyHaven/modular_factory_facade/soho_facade_subset_1k/Materials/modular_factory_facade_windows`
       - `/Game/EnvKit/Soho/PolyHaven/street_lamp_01/street_lamp_01_1k/Materials/street_lamp_01`
       - `/Game/EnvKit/Soho/PolyHaven/street_lamp_02/street_lamp_02_1k/Materials/street_lamp_02`
    3. `LogStaticMesh: Warning: Invalid material [M_Soho_WarmLampGlass] (BLEND_Translucent) used on Nanite static meshes [SM_PH_StreetLamp01] and [SM_PH_StreetLamp02]` (Nanite поддерживает только `Opaque`/`Masked`).
    4. `The material instance will recompile every editor launch until resaved` (`36+6` предупреждений по 6 клиентам).
  - *Ожидаемое:* На карте Soho в упакованном Win64-клиенте `0` ошибок `LogMaterial`, `0` предупреждений `missing usage flag Nanite`, `0` недопустимых translucent-материалов на Nanite-мешах; концепт-задник, пирсы, окна и газовые фонари рендерятся своими материалами.
- **Верифицированная первопричина:**
  - Директории `/Game/EnvMaps` и `/Game/EnvKit` прописаны в `unreal/Unmatched/Config/DefaultGame.ini:206,210`, однако:
    1. Меши окружения Soho (`SM_Soho_ConceptSheet`, `SM_PH_StreetLamp01/02`, `modular_wooden_pier_*`, `wall_window_centered_large_01`) были импортированы/сохранены с включённым Nanite (в т.ч. вопреки контракту `tools/art/concept_paste/ue_import_concept_paste.py:17` «Nanite off» для `M_ConceptPaste`!), тогда как назначенные на них материалы PolyHaven и `M_ConceptPaste`/`MI_ConceptPaste_Anim` (`tools/art/concept_paste/ue_concept_material.py:7,82,88`) не пересохранены с флагом `bUsedWithNanite` (или меш концепт-листа ошибочно получил Nanite).
    2. `M_Soho_LitLampPBR.uasset` (`unreal/Unmatched/Content/EnvKit/Soho/Materials/M_Soho_LitLampPBR.uasset`) сохранён с повреждённым/устаревшим `ShaderMap`/непересохранённым графом до кукинга.
    3. `M_Soho_WarmLampGlass.uasset` использует `BLEND_Translucent` на Nanite-мешах `SM_PH_StreetLamp01.uasset` и `SM_PH_StreetLamp02.uasset` (`tools/art/map_surface/ue_soho_first_pass_import.py:200-205` перебиндил слот `bulb`, но оставил translucent-стекло на Nanite-мешах).
- **Радиус поражения (Blast Radius):** Вся карта `Soho · authored map` (`cc92745cc858c94223a24c9be`) в упакованных Win64 Development и Shipping сборках (задник `ConceptPaste`, уличные фонари, пирсы, окна фабрик).

---

### `TBUG-006` — HUD боя удерживает устаревший `DeckSlug` предыдущего боя, вызывая `CARD-ART fallback` на картах соперника

- **Severity:** `P2` | **Layer:** `UE5 Assets / HUD / Localization` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Найдено в:** Bracket 3 (`UE-B3-02`) — **9 матчей UE5** (`M04, M05, M06, M08, M10, M13, M16, M17, M18`), **11 уникальных cross-hero карт**, **20 лог-событий** в 16 клиентских логах.
- **Точное воспроизведение:**
  - Любая пара последовательных боёв в одном матче со сменой атакующего/защитника, пока хвостовая фаза стейджинга предыдущего боя ещё активна: напр. M16 (`dr-jill-trent:polyphase-coils`), M04 (`jekyll-hyde:the-other-side-of-the-mushroom`), M05 (`invisible-man:curious-familiar`, `the-wayward-sisters:surprise-attack`), M06 (`sun-wukong:tricked-you`), M08 (`yennenga:volley`), M10 (`achilles:confront-any-demon-or-god`), M13 (`bloody-mary:sleight-of-hand`, `harry-houdini:speak-three-times`), M17 (`ancient-leshen:whisked-away`), M18 (`golden-bat:wisdom-of-ages`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* `LogUmCard: Warning: CARD-ART fallback key=<opponent-slug>:<card-slug> reason=no-registry-entry`; раскрытая карта боя рендерится generic-заглушкой вместо скана.
  - *Ожидаемое:* Карта текущего боя всегда ищет скан под `DeckSlug` реального владельца этой карты, синхронно с тем, какое состояние (`bStaged` vs `In.bOpen`) выбрал `FUmCombatBlocks::Gather`.
- **Верифицированная первопричина:**
  - Рассинхронизация условия стейджинга между двумя файлами:
    - `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmHudCombat.cpp:100-119` (`RefreshUmCombat`): вычисляет `const bool bStaged = MatchPresentation->CombatStage.IsActive();` (`:100`), берёт `AttackerId`/`TargetId` и их `DeckSlug` (`:112`) из **старого** `CombatStage`, и одновременно на `:117-120` кладёт `In.AttackCard`/`In.DefenseCard` из **нового** `Combat`.
    - `unreal/Unmatched/Source/Unmatched/S08/UI/UmHudCombatBlocks.cpp:9-11,134,175-205` (`UmCombatStaged`, `FUmCombatBlocks::Gather`): проверяет `In.Stage && In.Stage->IsActive() && In.Stage->ShowsCards(In.NowMs)`. Когда `IsActive() == true`, но `ShowsCards(In.NowMs) == false` (хвост закрытия предыдущего боя), `Gather` идёт в ветку `else` (`:175`) и рендерит **новые** `In.AttackCard`/`In.DefenseCard` с **устаревшими** `In.Attacker.DeckSlug`/`In.Target.DeckSlug` (`:149,154-155`).
- **Радиус поражения (Blast Radius):** Все 36 героев UE5 при любой смене сторон в двух подряд боях.

---

### `TBUG-007` — Карты Trick Локи в руке соперника ищут скан по `HeroSlug` владельца руки вместо `loki`

- **Severity:** `P2` | **Layer:** `UE5 Assets / HUD / Localization` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Найдено в:** Bracket 3 (`UE-B3-03`) — Match 06 (`Sun Wukong vs Loki @ Marmoreal`, `room=cmx49x9nl03atoh4mwmviquic`), Host `.ue.log`: **4 события** по 3 уникальным картам Trick (`sun-wukong:trick-freyja-s-rescue` ×2, `sun-wukong:trick-svadilfari-s-lure` ×1, `sun-wukong:trick-sindri-s-bet` ×1).
- **Точное воспроизведение:**
  - Сыграть матч против `Loki` в UE5-клиенте и получить любую из 4 его карт Trick (`Trick: Freyja's Rescue`, `Trick: Sindri's Bet`, `Trick: Svadilfari's Lure`, `Trick: Baldr's Downfall`) в руку соперника.
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* `LogUmCard: Warning: CARD-ART fallback key=sun-wukong:trick-freyja-s-rescue reason=no-registry-entry`; карта Trick в руке соперника (а также при инспекции/pending) отображается без скана.
  - *Ожидаемое:* Все 4 карты Trick Локи всегда резолвятся к ключам `loki:trick-*` из `S08CardMedia.json` независимо от того, в чьей руке/сбросе они находятся.
- **Верифицированная первопричина:**
  - `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmHudHand.cpp:62-78` (`RefreshUmHand`) передаёт один общий `In.HeroSlug = R.HandHeroSlug` (слаг владельца руки) на всю руку; аналогично `S08FlowGameModeUmHudPending.cpp:260-262,368` и `S08FlowGameModeUmHudInspect.cpp:107-111` используют `S08UmHudInternal::DeckHeroSlug` владельца зоны.
  - `unreal/Unmatched/Source/Unmatched/S08/UI/UmCardWidget.cpp:555` и `UmCardMedia.cpp:176-188` (`FindCard`) формируют ключ строго как `HeroSlug + ":" + CardSlug`, не зная исходного героя карты (при том что в `unreal/Unmatched/Config/Cards/S08CardMedia.json` все 4 Trick зарегистрированы под префиксом `loki:trick-*`).
- **Радиус поражения (Blast Radius):** Все 35 матчей `Loki` против любого другого героя UE5 (рука, инспектор, сброс и pending-выборы соперника).

---

### `TBUG-008` — Промахи реестра портретов (`PORTRAIT fallback`) для runtime-имён `dr-jekyll`, `mr-hyde` и `wayward-sister-1`

- **Severity:** `P2` | **Layer:** `UE5 Assets / HUD / Localization` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Найдено в:** Bracket 3 (`UE-B3-04`) — Match 04 (`Jekyll & Hyde vs Alice`, Host & Joiner: `dr-jekyll` ×2, Joiner GameOver: `mr-hyde` `su=120` ×1) и Match 05 (`The Wayward Sisters vs Invisible Man`, Host & Joiner: `wayward-sister-1` ×2) — всего **5 предупреждений**.
- **Точное воспроизведение:**
  - Запустить матч UE5 с участием `Jekyll & Hyde` (M04 `cmx499aox00spoh4mawv8flm0`, довести до трансформации в `Mr. Hyde` и экрана итогов) или `The Wayward Sisters` (M05 `cmx49aqwm00ypoh4m73p83mzv`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* `LogTemp: Warning: PORTRAIT fallback id=dr-jekyll reason=no-registry-entry`, `id=wayward-sister-1 reason=no-registry-entry`, и на экране итогов `id=mr-hyde reason=no-registry-entry su=120` (рендерится монограмма вместо портрета).
  - *Ожидаемое:* Все экраны HUD и экран GameOver используют валидный портретный ключ (`jekyll-hyde` / `the-wayward-sisters`, либо отдельные зарегистрированные портреты/алиасы для `dr-jekyll`, `mr-hyde`, `wayward-sister-1`) с `0` `PORTRAIT fallback`.
- **Верифицированная первопричина:**
  1. Сервер спавнит бойцов с runtime-именами `Dr. Jekyll` (после трансформации `Mr. Hyde`) и `Wayward Sister 1` при `heroSlug = "jekyll-hyde"` / `"the-wayward-sisters"` (`backend/src/games/services/game-initialization.service.ts:223`). В `unreal/Unmatched/Config/Cards/S08CardMedia.json` зарегистрированы только `portrait:jekyll-hyde` и `portrait:the-wayward-sisters`.
  2. `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeTurnHud.cpp:232-233`: вызывает `Portrait->SetHeroName(PlayerHeroName(Panel->PlayerId))` ДО `Portrait->SetPortrait(FName(*Hero->HeroSlug))`. При первом вызове (`bPortraitKeyExplicit == false`) `US08TurnPortraitWidget::SetHeroName` (`S08TurnPortraitWidget.cpp:448-455`) немедленно вычисляет `UmPortrait::SlugOf("Dr. Jekyll")` → `dr-jekyll` (или `wayward-sister-1`) и логирует предупреждение на `:325` до перезаписи ключом `HeroSlug`.
  3. `unreal/Unmatched/Source/Unmatched/S08/UI/UmHudPanels.cpp:44-59` и `UmHudPlayerPanel.cpp:759`: нормализуют `bSisters` к `"The Wayward Sisters"`, но не нормализуют `Dr. Jekyll`/`Mr. Hyde` к `jekyll-hyde` и не вызывают `Portrait->SetPortrait(...)` с `HeroSlug`.
  4. `unreal/Unmatched/Source/Unmatched/S09/S09ResultScreen.cpp:48-70` + `S08FlowGameModeUmEnd.cpp:480-484`: аналогично нормализуют `the-wayward-sisters` (`:48-58`), но для `Jekyll & Hyde` берут `Side.HeroName = Chosen->GetStringField("name")` (`:65` → `"Mr. Hyde"`), из-за чего `O.HeroKey` на экране итогов становится `mr-hyde` и падает в `UmPortrait.cpp:138` (`su=120`).
- **Радиус поражения (Blast Radius):** Все матчи с участием `Jekyll & Hyde` (особенно на панели игрока и экране GameOver) и `The Wayward Sisters` (при стартовом тике TurnHud).

---

### `TBUG-009` — Неограниченный шторм повторов `resolveCombat` в `RunS09Auto`, повторный toggle в `REVEALED_CARD_CHOICE` и маппинг `TOO_MANY_REQUESTS` → `why.syncing`

- **Severity:** `P2` | **Layer:** `UE5 Assets / HUD / Localization` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Найдено в:** Bracket 3 (`UE-B3-05` + `M05`/`M06`/`M13` `pendingIssues`) — M02 Joiner: **482×** `RESOLVE failed: 429`; M03 Host: **354×** `429`; M03 Joiner: **346×** `429` + `1× lock`; M05 Joiner: **3×** `PEND resolve failed: 429` → исчерпание `S09PendingAutoBudget` и зависание `CHOOSE_SPACE`; первичный M06 Host: **3×** `429` → удержание `wukong-summon` на `seq=1`; M13 Joiner: **2×** `S09AUTO pending pick plan rejected by confirm (type=REVEALED_CARD_CHOICE): pick exactly 1 revealed cards (0 chosen)`.
- **Точное воспроизведение:**
  - Запуск двух UE5-клиентов на одном IP с `-S09Combat=attack+defend+resolve+scheme+abilityboost` (M02 `cmx491c3100g9oh4mq157qz6q`, M03 `cmx492o8400mmoh4m1g5tlojf`), либо повторный тик `RunS09Auto` на `REVEALED_CARD_CHOICE` после `STATE_CHANGED` (M13 `cmx49ms3x025ooh4mujs2xblr`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* При отказе `resolveCombat` (429 / lock / phase) `RunS09Auto` без задержки и лимита отправляет сотни мутаций в секунду, усугубляя троттлинг (`TBUG-003`). При `429` на `resolvePendingEffect` автодрайвер тратит все 3 попытки `S09PendingAutoBudget` за долю секунды и навсегда ставит pending на hold. При повторном тике `REVEALED_CARD_CHOICE` без сброса `PendingCardIds` `TogglePendingCard` снимает выделение (`0 chosen`). Дополнительно `TOO_MANY_REQUESTS` репортится как `why.syncing` (пользователь не понимает, что сработал rate limit).
  - *Ожидаемое:* `RunS09Auto` должен иметь ограниченный бюджет повторов и экспоненциальный/временной backoff для `ResolveCombatCommand()` и `429`-ответов (не сжигая `S09PendingAutoBudget` на `TOO_MANY_REQUESTS`), очищать `PendingCardIds` перед пересборкой `PendingCardPickPlan`, а `FS08RuleCodes::Classify` / `FlowController` — различать rate-limit и сетевую синхронизацию (с обновлением контракта `why.*` и тестов).
- **Верифицированная первопричина:**
  1. `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeAutoDrive.cpp:265-282`: ветка `HasPlan("resolve")` вызывает `ResolveCombatCommand()` на каждом тике без `S09ResolveAutoBudget` и без cooldown/backoff (в отличие от `S09PendingAutoBudget` на `:445-450`).
  2. `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeAutoDrive.cpp:398-429`: вызывает `CommandUi.TogglePendingCard(Id, Snap, Reason)` без предварительной проверки, выбран ли уже `Id` в `CommandUi.PendingCardIds` → при повторном входе на ту же голову снимает выбор и получает отказ в `S09ManeuverUi.cpp:2746-2759` (`0 chosen`).
  3. `unreal/Unmatched/Source/Unmatched/S08/S08Contracts.cpp:1151-1162` (`FS08RuleCodes::Classify`) и `S08FlowController.cpp:907-915` (`IsRateLimited`): намеренно маппят `429` / `TOO_MANY_REQUESTS` в `why.syncing` (закреплено в `S09MoveSelectionTests.cpp:1337,1735-1751`), из-за чего ни UI, ни автодрайвер не отличают троттлинг от обычной задержки синхронизации.
- **Радиус поражения (Blast Radius):** Все UE5-клиенты при попадании в rate limit (особенно в связке с `TBUG-003`) и все автопрогоны/E2E-тесты с `-S09Combat=...+resolve`.

---

### `TBUG-010` — `catalogHeroes` экспонирует все 84 записи без признака играбельности/UE5-тира, а `selectHero` принимает 14 героев без карт

- **Severity:** `P2` | **Layer:** `Backend API / Concurrency` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Найдено в:** Bracket 2 (`B2-BUG-04`, **14 / 14** Tier-3 проб) + Bracket 3 (`UE-B3-08`, Match 19 `Deadpool vs Geralt of Rivia @ Marmoreal`, `room=cmx49vvay0370oh4mo7jinx4t`: 0/3 V2-фигур, 3 missing portraits, 7/4 fallback-карт).
- **Точное воспроизведение:**
  - Вызвать `query { catalogHeroes(limit: 200) { total items { id name } } }` → возвращает `84` записи (вкл. 14 без карт и 34 без UE5-ассетов).
  - Вызвать `selectHero(gameId, heroId: "cmq7d5h7l0019wiosjq9osl7f")` (`Ant Queen`, 0 карт) → возвращает HTTP 200 (принято); затем `toggleReady` → принято; затем `startGame` → отказ `BAD_REQUEST: "У героя «Ant Queen» нет карт в БД — играть нечем"`.
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* Игроки могут выбрать в лобби неиграбельного злодея без карт, подтвердить готовность и получить ошибку только при нажатии «Начать партию». Одновременно UE5-клиент вынужден держать жёсткий хардкод `UmRmRoster[36]` (`S08FlowGameModeUmRoom.cpp:106-116`), потому что API каталога не отдаёт тир готовности.
  - *Ожидаемое:*
    1. `validateHeroId` / `selectHero` / `joinGame` должны **отклонять на этапе выбора** любого героя с `cards.length === 0` (`BAD_REQUEST` сразу, не доводя до `startGame`).
    2. `CatalogHeroDto` / `catalogHeroes` должен отдавать явные поля готовности (напр. `cardCount: Int!`, `playableTier: HeroPlayableTier!` — `UE5_READY` [36] / `BACKEND_EXPERIMENTAL` [34] / `UNPLAYABLE_STUB` [14]) и опциональный фильтр `onlyPlayable` / `tier`, чтобы и Web, и UE5 получали единый источник истины с бэкенда.
- **Верифицированная первопричина:**
  1. `backend/src/games/game.service.ts:303-312` (`validateHeroId`, вызывается из `game-lobby.helper.ts:295` и `game.resolver.ts:174`): проверяет только `prisma.hero.findUnique({ where: { id: heroId } })`, не проверяя `_count.cards > 0`.
  2. Проверка `hero.cards.length === 0` существует только в `backend/src/games/services/game-initialization.service.ts:152-154` (на этапе `startGame`).
  3. `backend/src/content/catalog.resolver.ts:201-246` (`catalogHeroes`): делает `prisma.hero.findMany` без фильтрации по наличию карт и без поля тира/счётчика карт.
  4. `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmRoom.cpp:106-116,603-608`: фильтрует 36 героев локальным массивом `UmRmRoster[]`.
- **Радиус поражения (Blast Radius):** 14 Tier-3 записей (`Ant Queen`..`Wingnut`) и 34 Tier-2 записи в лобби Web/UE5/API.

---

### `TBUG-011` — Некорректные размеры колод в PostgreSQL у 4 героев Tier-2 (`Black Widow`, `Buffy`, `Elektra`, `Geralt of Rivia`)

- **Severity:** `P2` | **Layer:** `DB / Content / Tier-2` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Примечание по закрытию (`Elektra` канон 20 карт & 30-карточные колоды `Black Widow`/`Buffy`/`Geralt`):**
  - **`Elektra` (20 карт, 10 записей × 2 копии):** подтверждено, что 20-карточная колода Электры является **канонической по официальным правилам *Unmatched: Hell's Kitchen*** (её способность *Resurrection* переиспользует колоду при воскрешении в форме *Elektra Resurrected*), поэтому колода намеренно сохранена на уровне **20** карт (аналогично каноническим 22 картам у `Daredevil`).
  - **`Black Widow` (31 → 30), `Buffy` (35 → 30), `Geralt of Rivia` (36 → 30):** в `backend/prisma/fix-tournament-db-anomalies.ts` карта миссии `Black Widow / The Moscow Protocol` размечена `subType = 'STARTING_MISSION'`, а в `GameInitializationService.filterStartingDeckCards` (`game-initialization.service.ts`) исключаются `The Moscow Protocol` (`Black Widow`), 5 карт неактивного сайдкика `Xander` при дефолте `Giles` (`Buffy`) и лишние карты снаряжения сверх 3 канонических пар Gear (`Sword of silver`, `Wolf Medallion`, `Tawny Owl` у `Geralt of Rivia`).
  - **Верификация (`#122`, `#132`):** инициализация всех **70/70** героев с колодами в live PostgreSQL и `db-roster-integrity.spec.ts` подтверждает точный канон `{ Daredevil: 22, Elektra: 20, 68 остальных: 30 }` (`0` нарушений).
- **Найдено в:** Bracket 1 статический аудит БД (§5.2 `deckSizeAnomalies`).
- **Точное воспроизведение:**
  - Проверить `SUM(count)` в таблице `Card` по `heroId` для 70 героев с картами (исключая канонические 22 карты у `Daredevil`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:*
    - **Elektra:** 10 строк, **20 копий** (`-10` к канону 30 → последний #70 результат в Bracket 1, `2.9%` Win%, быстрая смерть от истощения колоды за 19.9 ходов).
    - **Black Widow:** 15 строк, **31 копия** (`+1` — в основную колоду смешана карта миссии `The Moscow Protocol`).
    - **Buffy:** 13 строк, **35 копий** (`+5` — в одну колоду сложены карты обоих сайдкиков: `Giles` ×5 и `Xander` ×5 вместо выбора одного).
    - **Geralt of Rivia:** 15 строк, **36 копий** (`+6` — в одну колоду сложены все 6 карт снаряжения вместо выбора 3 при подготовке партии → завышенный #8 результат `81.2%` в Bracket 1).
  - *Ожидаемое:* Каноническая колода из 30 карт (у `Elektra` дозаполнить 10 недостающих копий; у `Black Widow`, `Buffy`, `Geralt of Rivia` отделить стартовые карты миссий/альтернативных сайдкиков/снаряжения от базовой колоды 30 карт либо внедрить метаданные `deckGroup`/`setupChoice`).
- **Верифицированная первопричина:** Некорректный исходный импорт/скрейпинг карт в `backend/prisma/seed-scraped.ts` / `scraped-hero-parser.ts` (и отсутствие валидатора размера колод в сиде).
- **Радиус поражения (Blast Radius):** 4 героя Tier-2 (`Elektra`, `Black Widow`, `Buffy`, `Geralt of Rivia`).

---

### `TBUG-012` — Сломанный спавн мульти-бойцов и ошибочные метаданные сайдкиков у 6 героев Tier-2 (`Raptors`, `Cloak Dagger`, `Yennefer & Triss`, `Buffy`, `Ms. Marvel`, `Krang`)

- **Severity:** `P2` | **Layer:** `DB / Content / Tier-2` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Найдено в:** Bracket 1 статический аудит БД (§5.3) + прямые перекосы винрейтов в Bracket 1 (`Yennefer & Triss` #1 — `91.3%`, `Cloak Dagger` #68 — `11.6%`, `Raptors` #58 — `20.3%`).
- **Точное воспроизведение:**
  - Инициализировать `GameInitializationService.initializeGameState` для любого из 6 перечисленных героев и проверить массив `state.fighters`.
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:*
    1. **Raptors (`cmq7d7b8i00xfwi749q2sb6g4`):** спавнится **1** боец (`Raptors`, 7 HP) вместо **3 Рапторов** → полностью ломает уже зарегистрированную способность `Pack Tactics` (`ability-config.ts:831`: `+1 к атаке за каждого ДРУГОГО Раптора рядом с целью`).
    2. **Cloak Dagger (`cmq7d7ar300axwi74d5rxr44n`):** спавнится **1** боец (`Cloak Dagger`, 8 HP) вместо двух героев `Cloak` (8 HP) + `Dagger` (8 HP).
    3. **Yennefer & Triss (`cmq7d7biu01abwi74xg9im51r`):** спавнятся **3** бойца одновременно (герой `Yennefer & Triss` 14 HP + сайдкики `Triss` 6 HP и `Yennefer` 6 HP = **26 HP** суммарно!) вместо выбора одной как Героя (14 HP) и второй как Сайдкика (6 HP).
    4. **Buffy (`cmq99ar2u0000wih86z4oobrg`):** спавнятся **оба** сайдкика (`Giles` 6 HP + `Xander` 6 HP) вместо выбора одного.
    5. **Ms. Marvel (`cmq7d4b7z000zwi20k1ubt1w4`):** в БД стоит `properties.hasSidekick = true` (`sidekickCount: 2`), хотя `sidekicks = null` (Ms. Marvel — соло-герой).
    6. **Krang (`cmq7d5h68000vwiosmwn6z9ap`):** мусорная запись `sidekicks: [{"name":"Unknown","health":0,"movement":0}]` содержит невалидные нулевые характеристики.
  - *Ожидаемое:* Точный канонический состав бойцов на старте (мульти-герои `Raptors`×3 и `Cloak`+`Dagger`; выбор/дефолтная пара 1 герой + 1 сайдкик для `Yennefer & Triss` и `Buffy`; `hasSidekick: false, sidekickCount: 0` для `Ms. Marvel`; `sidekicks: []` для `Krang`).
- **Верифицированная первопричина:**
  - `backend/src/games/services/game-initialization.service.ts:169-230` (`initializeGameState`) содержит ветки мульти-героев только для `the-wayward-sisters`, `sun-wukong`, `pandora`, `jekyll-hyde`, а данные `Hero.properties`/`Hero.sidekicks` в PostgreSQL для указанных 6 героев Tier-2 содержат ошибки скрейпинга.
- **Радиус поражения (Blast Radius):** 6 героев Tier-2 (`Raptors`, `Cloak Dagger`, `Yennefer & Triss`, `Buffy`, `Ms. Marvel`, `Krang`).

---

### `TBUG-013` — 23 соло-/спец-героя (в т.ч. 12 героев Tier-1 UE5) хранят в БД мусорный `sidekicks` JSON

- **Severity:** `P2` | **Layer:** `DB / Content / Tier-2` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Найдено в:** Bracket 1 статический аудит БД (§5.3: `STALE_SIDEKICK_WITH_HAS_SIDEKICK_FALSE: 23`, `UNKNOWN_OR_EMPTY_NAME: 20`).
- **Точное воспроизведение:**
  - Выполнить `catalogHeroes` или прочитать колонку `Hero.sidekicks` в PostgreSQL для `Bloody Mary`, `The Genie`, `Golden Bat` и 20 остальных соло-героев.
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* Несмотря на `properties.hasSidekick === false`, в колонке `Hero.sidekicks` лежат ложные записи:
    - **3 чужих именованных сайдкика (все 3 — Tier-1 UE5!):** `Bloody Mary → Patroclus`, `The Genie → Bess`, `Golden Bat → Daisy`.
    - **20 заглушек `"Unknown"`:** 9 в Tier-1 UE5 (`Bruce Lee`, `Chupacabra`, `Invisible Man`, `Jekyll & Hyde`, `Loki`, `Muhammad Ali`, `Nikola Tesla`, `The Wayward Sisters`, `Tomoe Gozen`) + 11 в Tier-2 (`Bullseye`, `Cloak Dagger`, `Deadpool`, `Ghost Rider`, `Krang`, `Moon Knight`, `Raptors`, `She Hulk`, `Spiderman`, `T. Rex`, `Winter Soldier`).
  - *Ожидаемое:* Для всех соло-героев и героев без сайдкиков колонка `Hero.sidekicks` должна быть `null` или `[]`.
- **Верифицированная первопричина:**
  - Скрейпер (`backend/prisma/scraped-hero-parser.ts:85,176`) заполнял `sidekicks` мусорными/сдвинутыми индексами. В движке это маскируется костылём `game-initialization.service.ts:786` (`if (... hasSidekick === false) return []`), но `CatalogResolver.catalogHeroes` (`backend/src/content/catalog.resolver.ts:240`) отдаёт сырой `hero.sidekicks` клиентам и админке напрямую!
- **Радиус поражения (Blast Radius):** 23 героя (12 Tier-1 UE5 + 11 Tier-2), админ-панель и любые клиенты, читающие `CatalogHeroDto.sidekicks`.

---

### `TBUG-014` — 81 запись `sidekicks` JSON у 48 героев хранит `health` и `movement` как строки вместо чисел

- **Severity:** `P2` | **Layer:** `DB / Content / Tier-2` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 2
- **Найдено в:** Bracket 1 статический аудит БД (§5.3: `STRING_HEALTH: 81`, `STRING_MOVEMENT: 81` across 48 heroes, включая героев Tier-1 UE5: `Achilles`, `Alice`, `Ancient Leshen`, `Angel`, `Annie Christmas`, `Beowulf`, `Bigfoot`, `Blackbeard`, `Bloody Mary`, `Dr. Jill Trent`, `Dracula`, `Golden Bat`, `Hamlet`, `Harry Houdini`, `King Arthur`, `Little Red`, `Medusa`, `Oda Nobunaga`, `Pandora`, `Robin Hood`, `Shakespeare`, `Sherlock Holmes`, `Sinbad`, `Sun Wukong`, `The Genie`, `Titania`, `Yennenga` и др.).
- **Точное воспроизведение:**
  - Проверить JSON-значения `sidekicks[*].health` и `sidekicks[*].movement` в таблице `Hero`: хранятся `"6"`, `"2"` (string) вместо `6`, `2` (integer).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* Схема JSON неконсистентна (часть записей — числа, 81 запись — строки).
  - *Ожидаемое:* Все числовые поля `health`, `movement`, `count` в `Hero.sidekicks` должны быть целочисленными (`number`), подтверждено схемной валидацией при сиде и редактировании в админке.
- **Верифицированная первопричина:** `backend/prisma/scraped-hero-parser.ts:176` (`parseSidekicks`) не приводил строковые поля к `Number(...)`. Runtime сейчас маскирует проблему в `backend/src/games/services/game-initialization.service.ts:794-795`.
- **Радиус поражения (Blast Radius):** 48 героев (Tier-1 + Tier-2), UE5 JSON-парсеры (`UmRoomParseJsonString`) и Admin CRUD.

---

### `TBUG-015` — Отсутствуют материалы лотка `MI_TableBase_T2b_{Baskervillemanor,Sherwoodforest,Soho}` для 3 авторских досок

- **Severity:** `P3` | **Layer:** `UE5 Assets / HUD / Localization` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 3
- **Найдено в:** Bracket 3 (`UE-B3-06`) — **100% воспроизведение** на всех 10 матчах авторских карт (`M03, M04, M05, M08, M09, M10, M13, M14, M15, M18` — **20 / 20** клиентских логов).
- **Точное воспроизведение:**
  - Запустить упакованный `Unmatched.exe` на любой из 3 авторских карт (`Baskerville Manor`, `Sherwood Forest`, `Soho`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* При каждой загрузке матча пишется `LogStreaming: Warning: LoadPackage: SkipPackage: /Game/PipelineCandidates/TableBase/T2b/MI_TableBase_T2b_<Map> - The package to load does not exist on disk or in the loader`. В дефолтном виде лоток скрыт под `lit3d`/`paste`, но при запуске с `-NoConceptPaste` произойдёт откат на общий `MI_TableBase_T2b`.
  - *Ожидаемое:* Либо создать и сварить 3 тематических MI в `/Game/PipelineCandidates/TableBase/T2b/`, либо проверять наличие per-map MI через профиль доски / реестр без слепого `LoadObject` несуществующего пакета в cooked-сборке.
- **Верифицированная первопричина:**
  - `unreal/Unmatched/Source/Unmatched/S08/S08Diorama.cpp:75-82,123-132`: `T2bMapMaterialPath(MapName)` всегда конструирует `/Game/PipelineCandidates/TableBase/T2b/MI_TableBase_T2b_<Map>`, а `TrayPackageMayExist()` возвращает `true` при `FPlatformProperties::RequiresCookedData()`, заставляя `LoadObject` пытаться открыть несуществующий пакет. На диске в `unreal/Unmatched/Content/PipelineCandidates/TableBase/T2b/` существуют только `MI_TableBase_T2b.uasset`, `MI_TableBase_T2b_Marmoreal.uasset` и `MI_TableBase_T2b_Sarpedon.uasset`.
- **Радиус поражения (Blast Radius):** Все 3 авторские доски (`Baskerville Manor`, `Sherwood Forest`, `Soho`).

---

### `TBUG-016` — Смешанные EN/RU строки в `MS-STATUS` при `SETTINGS language=ru`

- **Severity:** `P3` | **Layer:** `UE5 Assets / HUD / Localization` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 3
- **Найдено в:** Bracket 3 (`UE-B3-07`) — воспроизводится в живых матчах под `SETTINGS language=ru` (M01, M02, M06, M13 и др., `15` зафиксированных примеров в `mixedLocalizationSamples`).
- **Точное воспроизведение:**
  - Запустить матч в UE5-клиенте с дефолтным русским языком (`Culture=ru`, `DefaultGame.ini:311`) и проверить `MS-STATUS` в трассировке или с `-S08SlateHud=status`. Примеры:
    - `MS-STATUS seq=1 text="Choose a space for Клон 1; Enter confirms the maneuver"` (M06)
    - `MS-STATUS seq=21 text="Make your choice: Ловкость рук"` (M13)
    - `MS-STATUS seq=9 text="Make your choice: Второй выстрел · осталось 11 с"` (M01)
    - `MS-STATUS seq=22 text="Медуза — Opponent is choosing an action"` (M01)
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* Русские имена бойцов/карт и русские суффиксы таймера вставляются внутрь жёстко зашитых английских шаблонов.
  - *Ожидаемое:* Единообразная локализация через `ST_Ms`/`ST_Why` (`UmText`) во всех статусных путях (либо строгое разделение: UMG + Slate используют `UmHudStatus::LineText`, а диагностический `MS-STATUS` либо логирует канонический ключ `key=...`, либо локализованную строку целиком без EN/RU-микса).
- **Верифицированная первопричина:**
  1. `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeOpponent.cpp:433-454` (`AddTurnStatusLine`) вызывает `S09TurnStatus::Text(StatusIn)` (`S09/S09TurnStatus.cpp:59-64`), который форматирует ключи через английскую таблицу `S08WhyText::En(...)` (`S08/S08WhyText.cpp:12-138`), хотя входные аргументы (`In.OpponentName`, `In.SelectedFighterName`, `Source`) уже локализованы в русский (`UmWorldLayer::DisplayNameOf`).
  2. `unreal/Unmatched/Source/Unmatched/S09/S09TurnStatus.cpp:61` заранее запекает английский глагол `.Arg(TEXT("verb"), S08WhyText::En(VerbKey))`.
  3. UMG-виджет `UUmHudStatusLine` (`S08/UI/UmHudStatusLine.cpp:72-97`) переводит известные ключи через `UmText` и переопределяет `{verb}` на `:82-86`, но legacy Slate-строка (`S08FlowGameModeOpponent.cpp:445-453`), `MS-STATUS`-трейс (`:440`) и fallback-ветка при пропуске ключа (`UmHudStatusLine.cpp:92`) выдают гибридный EN/RU текст.
- **Радиус поражения (Blast Radius):** Логика статусной строки, `-S08SlateHud=status` и диагностические трейсы `MS-STATUS` при `language=ru`.

---

### `TBUG-017` — Пики латентности мутаций `>500 ms` (макс. `820 ms`) под конкурентной нагрузкой Postgres+Redis

- **Severity:** `P3` | **Layer:** `Backend API / Concurrency` | **Status:** **`FIXED & VERIFIED`** | **Wave:** Wave 3
- **Найдено в:** Bracket 2 (`B2-BUG-05`) — **68 / 75 299** вызовов (`0.09%`) `>500 ms` в Bracket 2A (`:3001`, 4 конкурентных воркера: `p50=95 ms`, `p95=161 ms`, `p99=208 ms`, `max=820 ms`) и **1 / 837** вызовов (`max=643 ms`, `p95=177 ms`) на немодифицированном Docker `:3000`.
- **Точное воспроизведение:**
  - 4 параллельных клиента, активно играющих PvP-матчи через GraphQL: пики наблюдались на `startGame` (`820 ms`, `820 ms`, `716 ms`), `playDefense` (`805 ms`), `resolvePendingEffect` (`791 ms`), `resolveCombat` (`765 ms`, `753 ms`, `690 ms`).
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:* Единичные спайки до `643–820 ms` при кластерной записи нескольких параллельных матчей.
  - *Ожидаемое:* Стабильный `p99 < 250 ms` и `max < 500 ms` на одиночных мутациях при 4–16 параллельных матчах.
- **Верифицированная первопричина:**
  1. `backend/src/games/game-state.service.ts:124-199` (`saveState`): на каждую мутацию сериализует и перезаписывает полный JSON-документ `GameState` в `tx.gameState.upsert` (`:154-171`) + делает `tx.game.updateMany`, `tx.gameState.findUnique`, `tx.gameAction.createMany` внутри одной Prisma-транзакции, а затем повторно проверяет `isCurrentSavedState` (`:206`).
  2. `backend/src/games/lobby/game-lifecycle.helper.ts:107-155` (`startGame`): удерживает row-lock `SELECT id FROM "Game" WHERE id = ... FOR UPDATE` (`:110`) на протяжении всей загрузки карт, создания снимка и `initializeGameState` (`:143`).
- **Радиус поражения (Blast Radius):** Производительность бэкенда при росте числа одновременных матчей.

---

### `TBUG-018` — Незавершённая реализация правил Tier-2 Extended Roster: 20 способностей героев + 268 нераспознанных/частичных карт

- **Severity:** `P3` | **Layer:** `DB / Content / Tier-2` | **Status:** **`CLOSED (Option A: Clean 36 Roster gating + Tier-2 DB hygiene)`** | **Wave:** Wave 3
- **Решение и верификация закрытия:** Закрыто по продуктовой **Опции A («Clean 36 Roster»)**:
  1. Все 34 героя Tier-2 закрыты за серверным тиром `playableTier = "BACKEND_ONLY"` (`backend/src/content/hero-tier.ts`, `catalog.resolver.ts`, `TBUG-010`), а UE5 Room Picker (`S08FlowGameModeUmRoom.cpp`) и production-ростер ограничены строго **36/36** героями `UE5_READY` (100% способностей, 100% парсера карт, 63/63 3D-фигуры, 937/937 сканов карт).
  2. Выполнена полная гигиена БД и спавнов Tier-2 (`TBUG-011`..`TBUG-014`: `0` строковых hp/mv, `0` stale-сайдкиков, исправлены стартовые колоды и спавны мульти-бойцов), подтверждённая `db-roster-integrity.spec.ts` (70/70 decked init), `catalog-and-select-hero.spec.ts` (`36/34/14`) и live Docker `:3000` проверками (`#122`, `#123`, `#132`).
- **Найдено в:** Bracket 1 статический аудит (§5.4 `abilityAudit` + §5.5 `cardParserAudit`).
- **Точное воспроизведение:**
  - Аудит `registerHeroAbilities` (`backend/src/game-engine/abilities/register-hero-abilities.ts:17`) + bespoke-модулей движка против всех 70 decked-героев БД и прогон `parseCardEffectTexts` (`backend/src/game-engine/effects/effect-text-parser.ts`) по всем 880 записям карт.
- **Наблюдаемое vs Ожидаемое поведение:**
  - *Наблюдаемое:*
    - **Tier-1 UE5 (36 героев):** **36 / 36 (100%)** способностей реализовано; парсер карт — **35 / 36 на 100%** (+ `Little Red` фактически 100% через `little-red-basket.ts`), `0` частичных и `0` `UNSUPPORTED` эффектов!
    - **Tier-2 Extended (34 героя):**
      - **20 / 34** способностей полностью `UNIMPLEMENTED` (текст в БД есть, обработчика в движке нет): `Black Panther`, `Black Widow`, `Buffy`, `Cloak Dagger`, `Doctor Strange`, `Donatello`, `Dr. Sattler`, `Elektra`, `Geralt of Rivia`, `Ghost Rider`, `Krang`, `Moon Knight`, `Robert Muldoon`, `She Hulk`, `Shredder`, `Spiderman`, `Spike`, `Squirrel Girl`, `Willow`, `Yennefer & Triss`.
      - **0 / 34** героев имеют 100% покрытие парсера карт: **197** текстовых карт имеют **0** исполняемых эффектов + **71** карта частично не поддержана (суммарно **387** `UNSUPPORTED` подэффектов; худшие: `Ghost Rider` `8.3%`, `Krang` `10.0%`, `Elektra` `11.1%`, `Donatello` `15.4%`, `Bullseye` `16.7%`, `Ciri`/`Eredin` `18.2%`, `Philippa`/`Shredder`/`Squirrel Girl` `23.1%`).
  - *Ожидаемое:* Продуктово зафиксировать границу: либо закрыть Tier-2 за флагом `playableTier = BACKEND_EXPERIMENTAL` (`TBUG-010`) до готовности арта/правил, либо реализовать оставшиеся наборы поэтапно (см. Wave 3 в `2026-12-01-tournament-bugfix-plan.md`).
- **Верифицированная первопричина:** Исторически движок и парсер доводились до 100% строго под 36 героев Tier-1 UE5, тогда как 34 героя Tier-2 были массово загружены в PostgreSQL скрейпером без реализации их уникальных механик (токены теней, малые бойцы-белки, миссии, снаряжение Ведьмака, формы Moon Knight и т.д.).
- **Радиус поражения (Blast Radius):** Все 34 героя Tier-2 (`0` влияния на 36 героев Tier-1 UE5).

---

## 3. Очищенные / Ложноположительные пробы (Cleared / False-Positive Probes)

Следующие 7 сигналов, сработавших на автоматических чекерах во время турнира, были **индивидуально проверены по точным JSON-путям и исходному коду** и подтверждены как **не являющиеся багами** (фиксируются здесь, чтобы инженеры не тратили время на их повторный разбор):

1. **Bracket 1 — 42 первичных regex-флага приватности (0 реальных утечек):**
   - `23` случая — `The Wayward Sisters` (`All-Seeing Familiar`): поле `pendingEffects[0].sistersDeckTop.cardId` показывает игроку Сестёр его *собственную* верхнюю карту колоды и полностью скрыто от соперника.
   - `19` случаев — пост-раскрытие в `metadata.combatInfo` (при активном `combatResolutionProgress`), сохраняющее instance ID уже раскрытых лицевой стороной карт боя/буста, вернувшихся в руку посреди `COMBAT_RESOLVE` (`Harry Houdini — Sleight of Hand` ×13, `Chupacabra — Natural toughness` ×4, `Hamlet — Outrageous Fortune / Blood Will Have Blood` ×1, `T. Rex — You're Just Making Her Angry` ×1). Это та же публичная семантика, что и для `metadata.lastCombat` в `backend/src/test/selfplay/selfplay.ts:459-470`. Все 42 матча повторно доиграны до `FINISHED` (`42/42`) с `replayGame PASS` (`42/42`).
2. **Bracket 2 — 2 первичных substring-флага приватности (легитимный просмотр руки соперника):**
   - Match #84 (`Tomoe Gozen vs Muhammad Ali @ Soho`, `seq=26`): карта защиты Tomoe Gozen легитимно открыла `REVEALED_CARD_CHOICE` для P1 с просмотром руки Ali (`Hard to be humble`), закрыто на `seq=27`.
   - Match #507 (`Sherlock Holmes vs Beowulf @ Sherwood Forest`, `seq=26`): карта Dr. Watson легитимно открыла `INSPECT_OPPONENT_HAND` для P1 с просмотром руки Beowulf (`The Equal of Grendel`), закрыто на `seq=27`.
3. **`Daredevil = 22` карты в БД (Bracket 1 §5.2):**
   - Не является дефектом БД — каноническая колода Сорвиголовы в настольной игре *Unmatched* действительно состоит из **22 карт** (компенсируется его механикой возврата карт из сброса).
4. **`Little Red — What's That In My Basket? 🌟` (Bracket 1 §5.5):**
   - Единственная текстовая карта Tier-1 UE5 с `0` сгенерированных парсером эффектов — это чисто напоминательный текст дикого символа корзинки (`wild`), полностью и нативно обрабатываемый в `backend/src/game-engine/engine/little-red-basket.ts`. Покрытие Tier-1 фактически **100%**.
5. **`SK_Kakodaemon_TabletopMetal` не заспавнен на доске в Bracket 3 Match 07 (Pandora):**
   - По правилам Pandora Какодемон стартует вне доски в резерве (`alive=0`, `game-initialization.service.ts:188,205-207`) и в ходе 56-секундного матча M07 просто не был призван. Его портрет загрузился чисто, а все 3D-ассеты и анимации включены в `S08HeroesV2.json` и `unreal/Unmatched/Config/DefaultGame.ini:255-256,275`.
6. **14 / 14 отказов `startGame` для Tier-3 героев без карт (Bracket 1 & Bracket 2C):**
   - Сам механизм защиты в `GameInitializationService.initializeGameState` (`game-initialization.service.ts:152-154`) отработал безупречно (`14/14` `BAD_REQUEST`, `0` HTTP 500, `0` битых игр). Дефект заключается исключительно в отсутствии более ранней валидации в `selectHero` и фильтра в `catalogHeroes` (`TBUG-010`).
7. **Bracket 3 Match 13 — 1× `PEND resolve failed: Выберите другую допустимую карту атаки` (`STATE_CHANGED`):**
   - Штатный отказ серверной проверки `pending-card-choices.handler.ts:169` (`REPLACE_OWN_ATTACK` на `Sleight of Hand` Гарри Гудини) при гонке с обновлением состояния; UE5-клиент корректно выполнил refetch и довёл матч до `seq=56` (отдельный баг повторного toggle в автодрайвере учтён в `TBUG-009`).
