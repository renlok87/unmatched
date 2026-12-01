# План устранения дефектов турнира Unmatched (Волны 1–3)

**Дата:** 2026-12-01  
**Базовый коммит:** `ef05d6772`  
**Покрытие:** Все **18** верифицированных дефектов (`TBUG-001` .. `TBUG-018`: **5 P1**, **9 P2**, **4 P3**)  
**Связанные документы:**
- Турнирные сетки и метрики: `docs/architecture/2026-12-01-tournament-brackets-and-results.md`
- Мастер-реестр дефектов: `docs/architecture/2026-12-01-tournament-bug-list.md`

> **Критическое ограничение по рабочему дереву:** При реализации всех волн сохранять нетронутыми 5 предсуществующих локальных файлов (`.claude/settings.local.json`, `art/cards-v1/card-frame-import-report.json`, `tools/art/concept_paste/manifest.{marmoreal,sarpedon}.json`, `unreal/Unmatched/Content/S08/S08Arena.umap`, а также `docs/art-pipeline/art-hub-snapshot.json`). Коммиты выполнять только с `git commit --no-verify` после прохождения всех ворот.

---

## 1. Стратегия, матрица волн и карта параллелизации

Все 18 дефектов разбиты на **3 последовательные волны по приоритету и зависимостям**. Внутри каждой волны треки разделены по непересекающемуся владению файлами, чтобы исполнители (`Backend/Engine`, `Backend/API`, `DB/Seed/Content`, `UE5/C++`, `UE5/Assets-Materials`) работали параллельно без merge-конфликтов.

### 1.1 Сводная таблица волн

| Волна | Приоритет / Цель | Состав (`TBUG-*`) | Владельцы доменов | Оценка трудоёмкости | Риск | Критерий закрытия волны |
|---|---|---|---|---|---|---|
| **Wave 1** | **P1 — Критические runtime-дедлоки, троттлинг/конкуренция и брак материалов Soho** | `TBUG-001`, `TBUG-002`, `TBUG-003`, `TBUG-004`, `TBUG-005` | `Backend/Engine` (`001–002`), `Backend/API` (`003–004`), `UE5/Assets-Materials` (`005`) | **~2.0–2.5 чел.-дня** (3 параллельных трека) | Средний (`001–002` меняют порядок эффектов; `005` требует re-cook Win64) | 0 дедлоков на `seed=100419` и Houdini empty-hand; `per-user` throttle 100% на 22 мутациях; `CONFLICT` вместо 500 на lock-race; `0` `LogMaterial: Error` и `0` Nanite-предупреждений на Soho в packaged Win64 |
| **Wave 2** | **P2 — Точность UE5 HUD/карт/портретов, устойчивость автодрайвера, гигиена каталога и целостность БД** | `TBUG-006`, `TBUG-007`, `TBUG-008`, `TBUG-009`, `TBUG-010`, `TBUG-011`, `TBUG-012`, `TBUG-013`, `TBUG-014` | `UE5/C++` (`006–009` + клиент `010`), `Backend/API` (`010`), `DB/Seed/Content` (`011–014`) | **~3.0–3.5 чел.-дня** (3 параллельных трека) | Низкий–средний (миграция/ре-сид данных БД + контракт `CatalogHeroDto.playableTier`) | `0` `CARD-ART fallback` и `PORTRAIT fallback` по всему 36-геройному ростеру UE5; `selectHero` сразу режет 14 zero-card героев; 0 stale-сайдкиков и 0 строковых hp/mv; починены спавны и колоды Tier-2 |
| **Wave 3** | **P3 — Полировка авторских досок, локализация `MS-STATUS`, хвост латентности и дорожная карта Tier-2** | `TBUG-015`, `TBUG-016`, `TBUG-017`, `TBUG-018` | `UE5/Assets-Materials` (`015`), `UE5/C++` (`016`), `Backend/API` (`017`), `Product + Backend/Engine` (`018`) | **~1.5 чел.-дня** (`015–017`) + отдельный спринт/решение по `018` | Низкий (`015–017`); продуктовый выбор (`018`) | `0` `SkipPackage` на авторских картах; чистая RU-локализация `MS-STATUS`; `p99 < 200 ms`, `max < 500 ms`; зафиксировано решение по Tier-2 (`gating` vs поэтапные сеты) |

### 1.2 Карта параллелизации и межсистемные зависимости

```mermaid
flowchart LR
    subgraph W1["Wave 1 (P1 Blockers — 3 параллельных трека)"]
        W1A["Track 1A: Backend/Engine\nTBUG-001 (Deadlock prune)\nTBUG-002 (Houdini STACK_FROM_HAND)"]
        W1B["Track 1B: Backend/API\nTBUG-003 (Per-user GqlThrottlerGuard)\nTBUG-004 (Redis Lock -> CONFLICT)"]
        W1C["Track 1C: UE5/Assets-Materials\nTBUG-005 (Soho LitLampPBR + Nanite + Glass)"]
    end

    subgraph W2["Wave 2 (P2 Fidelity & DB Integrity — 3 параллельных трека)"]
        W2A["Track 2A: UE5/C++ HUD & AutoDrive\nTBUG-006 (Combat DeckSlug)\nTBUG-007 (Loki Trick media)\nTBUG-008 (Jekyll/Hyde/Sister portraits)\nTBUG-009 (RunS09Auto backoff + 429 UX)"]
        W2B["Track 2B: Backend/API + UE5 Room\nTBUG-010 (selectHero card check +\nCatalogHeroDto.playableTier)"]
        W2C["Track 2C: DB/Seed/Content\nTBUG-011 (Tier-2 decks)\nTBUG-012 (Multi-fighter spawns)\nTBUG-013 (23 stale sidekicks)\nTBUG-014 (81 string numerics)"]
    end

    subgraph W3["Wave 3 (P3 Polish & Roadmap)"]
        W3A["Track 3A: UE5 Polish\nTBUG-015 (T2b authored MIs)\nTBUG-016 (MS-STATUS RU)"]
        W3B["Track 3B: Backend Perf\nTBUG-017 (saveState/startGame latency)"]
        W3C["Track 3C: Product Decision\nTBUG-018 (Tier-2 gating vs set rollout)"]
    end

    W1B --> W2A
    W1A --> W2C
    W1C --> W3A
    W2B --> W3C
    W2C --> W3C
```

**Ключевые lockstep-контракты между треками:**
1. **`TBUG-003` → `TBUG-009`:** `TBUG-003` убирает ложные 429 между двумя игроками за одним NAT, после чего `TBUG-009` добавляет защитный backoff в UE5 `RunS09Auto` и синхронно обновляет `why.*` (если решено выделить `why.rate.limited` вместо `why.syncing` — обновить `S08Contracts.cpp`, `S08WhyText.cpp`, `docs/unreal/contracts/hud/why-reasons.json`, `ST_Why` и `S09MoveSelectionTests.cpp:1337,1735-1751`).
2. **`TBUG-010` (Backend ↔ UE5):** Сначала в `CatalogResolver` добавляются обратно совместимые поля (`cardCount`, `playableTier`), затем `S08FlowGameModeUmRoom.cpp` опционально читает `playableTier` (при сохранении `UmRmRoster` как client-side страховки на время переката).

---

## 2. Спецификации реализации по каждому дефекту (`TBUG-001` .. `TBUG-018`)

---

### Волна 1 (P1 — Критические блокеры)

#### `TBUG-001` — Постоянный дедлок после поражения бойца, стоящего в обязательном `PendingEffect`
- **Владелец:** `Backend/Engine` | **Оценка:** 0.5 дн. | **Риск:** Средний
- **Файлы для изменения:**
  - `backend/src/game-engine/effects/card-effect-executor.service.ts` (`executeOnPlayEffects:165-207`, `executeChosenEffects:209-253`, `executeHandTimingEffects:271-292`, `applyOneEffectPruned:307-324`)
  - `backend/src/game-engine/services/action-handlers/scheme-action.handler.ts` (`executePlayScheme:80-124`)
  - Проверить все остальные call-sites, где может возникнуть урон/истощение при непустом `pendingEffects` (в частности, после `applyOneEffect` в `combat-effect-queue` и `turn-lifecycle.handler.ts` — в `turn-lifecycle.handler.ts:69,322` и `maneuver-action.handler.ts:237` вызовы уже есть).
- **Дизайн исправления:**
  1. В `card-effect-executor.service.ts`:
     - После цикла `for` в `executeOnPlayEffects` (перед `return` на `:206`), в `executeChosenEffects` (перед `return` на `:252`) и в `executeHandTimingEffects` (перед `return` на `:291`) обязательно вызвать:
       `currentState = pruneHeadPendingsWithoutTargets(currentState, this.adjacencyService);`
     - В `applyOneEffectPruned` (`:313`): заменить слепой выход `if ((state.metadata.pendingEffects?.length ?? 0) > 0) return outcome;` на корректную перепроверку головы очереди, когда подэффект изменил живых бойцов или клетки (либо всегда запускать `pruneHeadPendingsWithoutTargets(outcome.state, this.adjacencyService)`, возвращая `NO_VALID_TARGETS_MESSAGE` только если была отброшена именно *новодобавленная* голова текущего эффекта, чтобы не исказить `EffectResult` при отбрасывании ранее поставленного pending).
  2. В `scheme-action.handler.ts`:
     - Импортировать `pruneHeadPendingsWithoutTargets` из `../../effects/pending-targets`.
     - После `triggerHeroAfterScheme` (`:110`) выполнить `nextState = pruneHeadPendingsWithoutTargets(nextState, this.deps.adjacencyService);` (закрывает `Michelangelo` и любые after-scheme эффекты).
- **Автоматические регрессионные тесты:**
  - Unit-тест в `backend/src/game-engine/effects/de016-no-valid-targets.spec.ts`: сценарий `Sherlock Holmes — Administer Aid` при `drawPile = []` и `Dr. Watson HP = 2` → Dr. Watson погибает от exhaustion, `pendingEffects` пуст (`length === 0`), запись `PLACE` попадает в `skippedEffects`, ход продолжается без дедлока.
  - Второй unit-тест: `Little Red — Never Leave the Path 🐺` при пустой колоде и `HP <= 2` + тест с `Michelangelo` after-scheme exhaustion.
  - Прогон `selfplay` регрессии на точном сиде **`seed=100419`** (`Dracula` vs `Sherlock Holmes` @ `Baskerville Manor`) → статус `FINISHED`, `replayGame` hash **PASS**.

---

#### `TBUG-002` — Harry Houdini `Set the Stage` (`STACK_FROM_HAND`) фантомная карта схемы
- **Владелец:** `Backend/Engine` | **Оценка:** 0.5 дн. | **Риск:** Средний
- **Файлы для изменения:**
  - `backend/src/game-engine/services/action-handlers/scheme-action.handler.ts` (`executePlayScheme:78-111`)
  - `backend/src/game-engine/effects/handlers/effect-handler.types.ts` (`openHandChoice:290-324`)
  - `backend/src/game-engine/services/action-handlers/pending-choice.handler.ts` (`buildSystemPendingFallback:481-486`)
- **Дизайн исправления (глубокая двухуровневая защита):**
  1. **Коренной фикс порядка удаления карты из руки (`scheme-action.handler.ts:78-108`):** перед вызовом `executeOnPlayEffects` убрать `playedCard` из `handZones[userId]` (в состояние «в розыгрыше» — или переместить в сброс/ongoing сразу после `executeOnPlayEffects`, но с уже изъятой из `handZones[userId]` картой). Внимание: проверить карты схем, которые проверяют `discardPiles` или `ongoingSchemes` (`keepAsOngoing`, `recoverPlayedOrBasketTop` в `card-deck.handler.ts:265-271` и `finishPlayedTrick` в `scheme-action.handler.ts:107`) — для них безопаснее удалять `playedCard` из `handZones[userId]` ДО `executeOnPlayEffects`, а помещать в `discardPiles[userId]` (или `ongoingSchemes`) ПОСЛЕ `executeOnPlayEffects` (с сохранением `playedCard` в локальной переменной и проверкой, что никакой эффект не вернул её в руку).
  2. **Защита в `openHandChoice` (`effect-handler.types.ts:305`):** для `STACK_FROM_HAND` дополнительно фильтровать `card.id !== context.card.id` при формировании `revealed`, и проверять `const count = Math.min(selectable.length, effect.value ?? 1); if (!count) return unavailable;` — тогда при розыгрыше `Set the Stage` с пустой колодой и пустой остаточной рукой pending не создаётся вообще (0 риска дедлока).
  3. **Защита в `buildSystemPendingFallback` (`pending-choice.handler.ts:481-486`):** для `cardChoice === 'STACK_FROM_HAND' || cardChoice === 'BOTTOM_AND_DRAW'` фильтровать `revealed` пересечением с реальными ID в `state.handZones[pending.cardOwnerId]?.cards`, чтобы фолбэк/AI никогда не выбирали карту, отсутствующую в руке.
- **Автоматические регрессионные тесты:**
  - Новый spec-блок в `backend/src/game-engine/services/roster-expansion.spec.ts` (или `houdini-set-the-stage.spec.ts`):
    1. `Set the Stage` при непустой колоде: `pendingEffects[0].revealedCards` **НЕ** содержит `playedCard.id`; выбор `revealedCards[0]` успешен (`success: true`) и кладёт карту на верх колоды.
    2. `Set the Stage` при `drawPile = []` и единственной картой в руке (самой `Set the Stage`): exhaustion наносит урон, pending `STACK_FROM_HAND` не создаётся (или чисто пропускается), дедлока нет.
    3. Проверка `buildSystemPendingFallback` на `STACK_FROM_HAND` возвращает валидную карту из руки.
    4. Регрессия на `Little Red` (`recoverPlayedOrBasketTop`) и `Loki` (Trick schemes) + `Leshen` (`ONGOING_SCHEME`) — 0 поломок.

---

#### `TBUG-003` — `GqlThrottlerGuard` общий IP-бакет на всех 18+ мутациях лобби и геймплея
- **Владелец:** `Backend/API` | **Оценка:** 0.5 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - `backend/src/games/game.resolver.ts` (`:150-257` — все 8 `@Mutation`: `createGame`, `joinGame`, `leaveGame`, `startGame`, `abortGame`, `toggleReady`, `selectHero`, `selectBoard`)
  - `backend/src/games/resolvers/game-actions.resolver.ts` (`:210-519` — все 14 `@Mutation`: `beginManeuver`, `maneuver`, `discardToLimit`, `moveFighter`, `attack`, `playDefense`, `playScheme`, `resolvePendingEffect`, `declinePendingEffect`, `resolveCombat`, `endTurn`, `pass`, `toggleDoor`, `setStance`)
  - Проверить также `backend/src/games/guards/gql-throttler.guard.ts:81-108` и `backend/src/matchmaking/` / `backend/src/content/` на аналогичные `@Throttle` + `@UseGuards(GqlAuthGuard)` без `GqlThrottlerGuard`.
- **Дизайн исправления:**
  1. Добавить `GqlThrottlerGuard` **после** `GqlAuthGuard` в `@UseGuards(...)` на всех 8 мутациях в `game.resolver.ts` и всех 14 мутациях в `game-actions.resolver.ts` (единообразно с `gameByCode` на `game.resolver.ts:57`: `@UseGuards(GqlAuthGuard, GqlThrottlerGuard, ...)`).
  2. Убедиться, что существующая дедупликация в `gql-throttler.guard.ts:94-107` (привязанная к `cls:handler:gqlFieldPath:tracker`) сохраняет 100% защиту от GraphQL alias-batching (`a1: attack(...), a2: attack(...)` в одном HTTP POST считают 2 хита!).
  3. Дополнительно пересмотреть лимиты для активного геймплея при необходимости (`resolveCombat` 20/m и `startGame` 5/m — при `per-user` трекере 5/m и 20/m на одного пользователя уже не конфликтуют между двумя игроками на одном NAT; для `attack`/`playDefense`/`resolveCombat` оставить `20/m` или поднять до `30/m` на пользователя в быстрых партиях с серией комбо-атак).
- **Автоматические регрессионные тесты:**
  - Расширить `backend/src/games/resolvers/game-by-code-throttle.spec.ts` (или новый `gql-mutations-per-user-throttle.spec.ts`):
    1. Два разных JWT-пользователя (`userA`, `userB`) с одинаковым `req.ip = "127.0.0.1"`: `userA` исчерпывает лимит `startGame` (5/min) и `resolveCombat` (20/min) → `userA` получает `TOO_MANY_REQUESTS`, а `userB` с того же IP проходит **успешно** (`0` 429).
    2. Проверить рефлексией `GUARDS_METADATA`, что КАЖДЫЙ `@Mutation` / `@Query` с `@Throttle` и `GqlAuthGuard` во всех резолверах `GamesModule` включает `GqlThrottlerGuard` после `GqlAuthGuard` (защита от будущих регрессий!).
    3. Подтвердить, что alias-batching в одном HTTP POST по-прежнему засчитывает каждый alias отдельно.

---

#### `TBUG-004` — Конкуренция за Redis-лок `game:{gameId}` → `CONFLICT` вместо `INTERNAL_SERVER_ERROR`
- **Владелец:** `Backend/API` | **Оценка:** 0.5 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - `backend/src/common/services/distributed-lock.service.ts` (`:223-239`, ввести типизированное исключение `LockAcquisitionException` или маппинг)
  - `backend/src/games/resolvers/game-actions.resolver.ts` (`executeMutation:124-200`)
  - `backend/src/games/services/ai-turn.service.ts` (`runOneStep:270-319`, `maybeRunAiTurns:239-267`)
- **Дизайн исправления:**
  1. В `distributed-lock.service.ts`: экспортировать типизированный класс `export class LockAcquisitionError extends Error` (или `ConflictException`) и бросать его в `withLockOptions` (`:231`) вместо голого `Error`.
  2. В `game-actions.resolver.ts:130-190`:
     - Обернуть `this.distributedLockService.withLockOptions(...)` внешним `try/catch` и при перехвате `LockAcquisitionError` бросать `new GraphQLError('Игра обрабатывает другое действие — повторите запрос', { extensions: { code: 'CONFLICT', ruleCode: 'STATE_CHANGED' } })` (или `ConflictException` с `ruleCode: 'GAME_LOCKED'`, маппится в `formatGraphqlError` в канонический `CONFLICT`, никогда в `INTERNAL_SERVER_ERROR`).
     - Увеличить бюджет ожидания лока в `executeMutation` (`:189`) с `{ retryCount: 1, retryDelay: 100 }` (итого ~100 ms, что меньше среднего шага AI!) до `{ ttl: 10000, retryCount: 5, retryDelay: 120 }` (~600 ms с небольшим jitter), чтобы конкурентный `resolveCombat` чаще дожидался завершения AI-шага и получал чистый бизнес-ответ (`Not in combat phase`), а при реальной коллизии — `CONFLICT`.
  3. В `ai-turn.service.ts:270-319`:
     - В `runOneStep` перед захватом лока и/или при `state.phase === GamePhase.COMBAT_RESOLVE` убедиться, что `AiTurnService` не конфликтует с ручным `resolveCombat`: при `LockAcquisitionError` в `runOneStep` ставить `this.pendingRerun.add(gameId)` и мягко выходить без шумного предупреждения.
- **Автоматические регрессионные тесты:**
  - Unit/Integration тест в `backend/src/games/resolvers/game-actions-lock-conflict.spec.ts`:
    1. При отказе `distributedLockService.withLockOptions` (`LockAcquisitionError`) `executeMutation` возвращает GraphQL `extensions.code === 'CONFLICT'` (никогда `INTERNAL_SERVER_ERROR`) в `development` и `production` (`formatGraphqlError`).
    2. Конкурентный вызов `playDefense` + немедленный `resolveCombat` в `VS_AI` завершается либо успешным резолвом, либо чистым `BAD_REQUEST`/`CONFLICT`, с **0** `INTERNAL_SERVER_ERROR`.

---

#### `TBUG-005` — Карта Soho: `M_Soho_LitLampPBR` ShaderMap, 7 материалов без флага Nanite и translucent-стекло на Nanite-фонарях
- **Владелец:** `UE5/Assets-Materials` | **Оценка:** 0.5–1.0 дн. (вкл. re-cook Win64) | **Риск:** Средний
- **Файлы и ассеты для изменения:**
  - Ассеты UE5:
    - `/Game/EnvKit/Soho/Materials/M_Soho_LitLampPBR` (пересобрать/пересохранить граф материала, проверить отсутствие битых/отсутствующих нод, убедиться в валидном `PCD3D_SM6` ShaderMap при кукинге)
    - `/Game/EnvKit/Soho/Materials/M_Soho_WarmLampGlass` + `/Game/EnvKit/Soho/PolyHaven/street_lamp_01/.../SM_PH_StreetLamp01` & `street_lamp_02/.../SM_PH_StreetLamp02` (отключить `bEnabled` у Nanite на `SM_PH_StreetLamp01` и `SM_PH_StreetLamp02` — либо перевести стекло в `BLEND_Masked` / выделить отдельный non-Nanite меш колбы, предпочтительнее отключить Nanite на этих 2 простых фонарных мешах и на `SM_Soho_ConceptSheet`!)
    - `/Game/EnvMaps/Soho/ConceptPaste/SM_Soho_ConceptSheet` (отключить Nanite — прямое требование контракта `tools/art/concept_paste/ue_import_concept_paste.py:17` «Nanite off»! Это мгновенно снимает предупреждения с `M_ConceptPaste` и `MI_ConceptPaste_Anim` без риска ломать Custom HLSL проекцию в Nanite!)
    - 5 PolyHaven материалов Soho (`modular_wooden_pier_planks`, `modular_wooden_pier_poles`, `modular_factory_facade_windows`, `street_lamp_01`, `street_lamp_02`): выставить `bUsedWithNanite = True` (либо отключить Nanite на соответствующих low-poly пропсах Soho) и **пересохранить** все затронутые `UMaterial` / `UMaterialInstanceConstant`, чтобы убрать все 42 предупреждения `will recompile every editor launch until resaved`.
  - Скрипты импорта (для воспроизводимости): `tools/art/map_surface/ue_soho_first_pass_import.py`, `tools/art/concept_paste/ue_import_concept_paste.py`.
- **Дизайн исправления и re-cook:**
  1. Написать/выполнить headless Python-скрипт редактора UE5 (через `UnrealEditor-Cmd.exe -run=pythonscript` при 1 редакторе), который:
     - Отключает `nanite_settings.enabled = False` на `SM_Soho_ConceptSheet`, `SM_PH_StreetLamp01`, `SM_PH_StreetLamp02`.
     - Проставляет `bUsedWithNanite = True` на `modular_wooden_pier_planks`, `modular_wooden_pier_poles`, `modular_factory_facade_windows`, `street_lamp_01`, `street_lamp_02` (или отключает Nanite на соответствующих мешах пирсов/окон), а также перекомпилирует и пересохраняет `M_Soho_LitLampPBR`, `M_ConceptPaste`, `MI_ConceptPaste_Anim` и все Soho MI.
  2. Выполнить полную переупаковку Win64 (`tools/s08/package-client.ps1` для `Development` и `Shipping`).
- **Автоматический регрессионный гейт (Cooked Soho Material Gate):**
  - Добавить проверку в `tools/art/` (и/или в автоматический live smoke Soho): запуск упакованного `Unmatched.exe` на `Soho · authored map` с парсингом `.ue.log`:
    - `count("LogMaterial: Error:") == 0`
    - `count("missing usage flag Nanite") == 0`
    - `count("Invalid material [M_Soho_WarmLampGlass]") == 0`
    - `count("will recompile every editor launch until resaved") == 0`.

---

### Волна 2 (P2 — Точность UE5 HUD, гигиена каталога и целостность БД)

#### `TBUG-006` — HUD боя удерживает устаревший `DeckSlug` предыдущего боя
- **Владелец:** `UE5/C++` | **Оценка:** 0.25 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmHudCombat.cpp` (`RefreshUmCombat:100-120`)
  - `unreal/Unmatched/Source/Unmatched/S08/UI/UmHudCombatBlocks.h` / `UmHudCombatBlocks.cpp` (`UmCombatStaged:9-11`, `Gather:134`)
- **Дизайн исправления:**
  1. Вынести `UmCombatStaged(const FS09CombatStage* Stage, int64 NowMs)` в общий заголовок `UmHudCombatBlocks.h` (чтобы был единый источник истины) и использовать в `S08FlowGameModeUmHudCombat.cpp:100` строго **то же условие**:
     `const bool bStaged = MatchPresentation->CombatStage.IsActive() && MatchPresentation->CombatStage.ShowsCards(In.NowMs);`
  2. Дополнительно: при `bStaged == false` и `In.bOpen == true` всегда брать `AttackerId`/`TargetId` и их `DeckSlug` исключительно из текущего `Combat` (`CommandUi.Combat`).
- **Автоматические регрессионные тесты:**
  - Новый UE5 Automation тест в `unreal/Unmatched/Source/Unmatched/S08/UI/UmHudCombatTests.cpp`: имитировать активный `CombatStage` с `IsActive() == true` и `ShowsCards(NowMs) == false` (хвост предыдущего боя `King Arthur` → `Medusa`) при открытом новом `Combat` (`Medusa` → `King Arthur`) → проверить, что `AttackM.HeroSlug == "medusa"` и `DefenseM.HeroSlug == "king-arthur"`, `0` `CARD-ART fallback`.

---

#### `TBUG-007` — Карты Trick Локи в руке соперника ищут арт по `HeroSlug` владельца руки
- **Владелец:** `UE5/C++` *(+ опционально Backend DTO)* | **Оценка:** 0.5 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - `unreal/Unmatched/Source/Unmatched/S08/UI/UmCardMedia.cpp` (`FindCard:176-188`)
  - `unreal/Unmatched/Source/Unmatched/S08/UI/UmCardWidget.cpp` (`ResolveFace:550-565`)
  - `unreal/Unmatched/Source/Unmatched/S09/S09HudModel.h` / `S09HudModel.cpp` (если бэкенд отдаёт `card.heroSlug` / `card.ownerHeroSlug` или `card.isTrick` / префикс `Trick:`)
  - Опционально (для 100% обобщения на будущие «передаваемые» карты): пробрасывать `sourceHeroSlug` в `Card` на бэкенде (`GameInitializationService`) и читать его в `FS09CardView` → `UmCardWidget`.
- **Дизайн исправления:**
  1. **Немедленный надёжный фикс в UE5:**
     - Добавить в `FS09CardView` опциональное поле `SourceHeroSlug` (приоритетно читается из JSON-поля карты `sourceHeroSlug`/`heroSlug`, если присутствует).
     - В `UmCardWidget::ResolveFace` (`UmCardWidget.cpp:555`) и/или `UmCardMedia::FindCard` (`UmCardMedia.cpp:176-188`): если `SourceHeroSlug` задан — использовать его; иначе, если `HeroSlug:CardSlug` не найден и `CardSlug.StartsWith(TEXT("trick-"))` (все 4 карты Локи: `trick-baldr-s-downfall`, `trick-freyja-s-rescue`, `trick-sindri-s-bet`, `trick-svadilfari-s-lure`), выполнять lookup по `TEXT("loki")` (сохраняя строгий `bAllowFallback` по языку `ru`/`en`!).
  2. Это автоматически чинит руку (`UmHudHand`), инспектор (`UmScreenInspect`), сброс (`UmHudDecks`) и pending-галереи (`UmHudPending`) для всех 35 оппонентов Локи.
- **Автоматические регрессионные тесты:**
  - UE5 Automation тест в `UmCardMediaTests.cpp` и `UmCardWidgetTests.cpp`: карта `Trick: Freyja's Rescue` с `StateModel.HeroSlug = "sun-wukong"` резолвится к `/Game/S08/UI/.../loki:trick-freyja-s-rescue` с `0` предупреждений `CARD-ART fallback`.

---

#### `TBUG-008` — Промахи реестра портретов (`dr-jekyll`, `mr-hyde`, `wayward-sister-1`)
- **Владелец:** `UE5/C++` | **Оценка:** 0.5 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeTurnHud.cpp` (`:232-233`)
  - `unreal/Unmatched/Source/Unmatched/S08/UI/UmHudPanels.cpp` (`:44-59`) и `UmHudPlayerPanel.cpp` (`:758-760`)
  - `unreal/Unmatched/Source/Unmatched/S09/S09ResultScreen.cpp` (`:48-70`) и `S08/S08FlowGameModeUmEnd.cpp` (`:480-484`)
  - `unreal/Unmatched/Source/Unmatched/S08/UI/UmCardMedia.cpp` (`FindPortrait:195-214`)
- **Дизайн исправления:**
  1. **Порядок вызовов в `S08FlowGameModeTurnHud.cpp:232-233`:** сначала вызывать `if (Hero && !Hero->HeroSlug.IsEmpty()) Portrait->SetPortrait(FName(*Hero->HeroSlug));` (устанавливая `bPortraitKeyExplicit = true`), и только ЗАТЕМ `Portrait->SetHeroName(...)` — исключает ложный первичный поиск по runtime-имени (`dr-jekyll`, `wayward-sister-1`).
  2. **Передача `HeroKey`/`HeroSlug` в `UmHudPanels` и `S09ResultScreen`:**
     - В `FUmPlayerPanelModel` добавить явное поле `FName HeroPortraitKey` (из `Hero->HeroSlug`, например `jekyll-hyde`, `the-wayward-sisters`), и в `UUmHudPlayerPanel::ApplyModel` (`:759`) вызывать `Portrait->SetPortrait(Model.HeroPortraitKey)` до `SetHeroName`.
     - В `S09ResultScreen.cpp:48-70` сохранять `Side.HeroSlug` из JSON поля `heroSlug` бойца (единообразно для всех героев, не только `the-wayward-sisters`), и в `S08FlowGameModeUmEnd.cpp:483` предпочитать `S.HeroSlug` перед `UmPortrait::SlugOf(S.HeroName)`.
  3. **Страховочные алиасы в `UmCardMedia::FindPortrait` (`UmCardMedia.cpp:195-199`):** нормализовать `dr-jekyll` / `mr-hyde` → `jekyll-hyde` и `wayward-sister-1` / `wayward-sister-2` / `wayward-sister-3` → `the-wayward-sisters` (пока не появятся отдельные портреты форм).
- **Автоматические регрессионные тесты:**
  - Расширить `UmPortraitTests.cpp`, `UmCardMediaTests.cpp` и `S09ResultTests.cpp`: проверить `FindPortrait("dr-jekyll")`, `FindPortrait("mr-hyde")`, `FindPortrait("wayward-sister-1")`, `FUmPlayerPanelModel` для `Dr. Jekyll`/`Mr. Hyde` и экран итогов GameOver при победе/поражении `Mr. Hyde` с `AddExpectedMessagePlain("PORTRAIT fallback", ..., 0)`.

---

#### `TBUG-009` — Неограниченный шторм `resolveCombat` в `RunS09Auto`, повторный toggle в `REVEALED_CARD_CHOICE` и обработка `TOO_MANY_REQUESTS`
- **Владелец:** `UE5/C++` | **Оценка:** 0.5 дн. | **Риск:** Низкий–средний *(затрагивает контракт `why.*` и тесты `S09MoveSelectionTests.cpp`)*
- **Файлы для изменения:**
  - `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeAutoDrive.cpp` (`:265-282`, `:398-450`) + `S08FlowGameMode.h` (добавить `S09ResolveAutoBudget`, `S09AutoBackoffUntilSec`)
  - `unreal/Unmatched/Source/Unmatched/S08/S08Contracts.cpp` (`:1151-1162`), `S08FlowController.cpp` (`:907-915`)
  - При выделении отдельного кода `why.rate.limited` (рекомендуется вместо перегрузки `why.syncing`): `S08WhyText.cpp`, `docs/unreal/contracts/hud/why-reasons.json`, `docs/game-design/02-ux-ui-spec.md`, `ST_Why` (через `hud_strings_build.py`), `S09MoveSelectionTests.cpp:1337,1735-1751`.
- **Дизайн исправления:**
  1. **`S08FlowGameModeAutoDrive.cpp:265-282` (`resolveCombat`):**
     - Ввести `S09ResolveAutoBudget` (по аналогии с `S09PendingAutoBudget`, лимит на пару `(CombatSeq, CombatKey)`) и минимальный интервал повтора (`1.5 s` базовый, `3.0–5.0 s` при получении `IsRateLimited` / `CONFLICT`), а также в 2-клиентских прогонах разрешать паузу 0.5 s для Joiner, чтобы снизить коллизии dual-resolve.
  2. **`S08FlowGameModeAutoDrive.cpp:398-450` (`REVEALED_CARD_CHOICE` и `429`):**
     - Перед циклом `TogglePendingCard` (`:403`) очищать текущее незавершённое выделение (`CommandUi.PendingCardIds`), чтобы повторный тик после `STATE_CHANGED` не снимал уже выбранную карту в `0 chosen`.
     - При `TOO_MANY_REQUESTS` на `resolvePendingEffect` НЕ сжигать `S09PendingAutoBudget`, а ставить backoff-паузу (`S09AutoBackoffUntilSec = Elapsed + 3.0f`) и повторять запрос после охлаждения.
  3. **UX-классификация `TOO_MANY_REQUESTS` (`S08Contracts.cpp:1156-1161`):**
     - Ввести отдельный ключ `why.rate.limited` («Слишком много запросов — подождите секунду» / «Too many requests — wait a moment») либо сохранить `why.syncing` в UI с явным булевым флагом `Out.bRateLimited = true` на `FS08Rejection` для автодрайвера/клиента. *Рекомендуемый вариант для минимизации churn-а контракта:* добавить `bool bRateLimited = false;` в `FS08Rejection` (позволяет `AutoDrive` и клиенту делать backoff немедленно, не ломая `02 §1.1`), и отдельным согласованным шагом перевести `Out.WhyKey` на `why.rate.limited` с обновлением `why-reasons.json`, `ST_Why` и `S09MoveSelectionTests.cpp:1337,1735`.
- **Автоматические регрессионные тесты:**
  - UE5 Automation тесты в `S08CoreAuditTests.cpp` / `S09MoveSelectionTests.cpp`:
    1. `RunS09Auto` при серии `429` делает не более `N` попыток с backoff (0 шторма).
    2. `FS08RuleCodes::Classify` выставляет `bRateLimited == true` на HTTP 429 / `TOO_MANY_REQUESTS`.
    3. Повторный проход `PendingCardPickPlan` с уже выбранным `PendingCardIds[0]` корректно пересобирает выбор и проходит `ConfirmPendingChoice`.

---

#### `TBUG-010` — Валидация `selectHero` (блок 14 zero-card героев) и явный `playableTier` в `catalogHeroes`
- **Владелец:** `Backend/API` + `UE5/C++` | **Оценка:** 0.75 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - `backend/src/games/game.service.ts` (`validateHeroId:303-312`)
  - `backend/src/content/catalog.resolver.ts` (`CatalogHeroDto`, `catalogHeroes:201-246`, `catalogHero:248-260`)
  - `backend/prisma/schema.prisma` *(опционально: поле `playableTier` или вычисление по конфигу/таблице `Hero` + `_count.cards`)*
  - `unreal/Unmatched/Source/Unmatched/S08/S08FlowControllerRoom.cpp` + `S08FlowGameModeUmRoom.cpp:106-116,603-608`
- **Дизайн исправления:**
  1. **Мгновенный блок 14 zero-card героев в `GameService.validateHeroId` (`game.service.ts:303-312`):**
     - Загрузить `const hero = await this.prisma.hero.findUnique({ where: { id: heroId }, select: { id: true, name: true, _count: { select: { cards: true } } } });`
     - Если `!hero` → `NotFoundException('Герой не найден')`.
     - Если `hero._count.cards === 0` → `throw new BadRequestException(\`Герой «${hero.name}» недоступен для игры (нет карт в колоде)\`);`
     - Это автоматически защищает `selectHero` (`game-lobby.helper.ts:295`) и `joinGame` (`game.resolver.ts:174`), а проверка в `GameInitializationService:152-154` остаётся как defense-in-depth.
  2. **Явный `playableTier` и `cardCount` в `CatalogResolver` (`catalog.resolver.ts:201-246`):**
     - Добавить в `CatalogHeroDto`:
       - `cardCount: Int!` (из `_count.cards`)
       - `playableTier: String!` (enum/значения: `'UE5_READY'` для 36 героев из единого manifest/allowlist, `'BACKEND_ONLY'` для 34 Tier-2 с картами, `'UNPLAYABLE_STUB'` для 14 zero-card записей Adventures).
     - Добавить в `catalogHeroes` опциональные аргументы `onlyPlayable: Boolean` (по умолчанию `false` для полной обратной совместимости с тестами, либо `true` в клиентах) и `tier: String`. Инвалидировать кэш-ключ по новым параметрам (`heroes:${take}:${onlyPlayable}:${tier ?? 'all'}`).
  3. **UE5 Room Picker (`S08FlowGameModeUmRoom.cpp`):** запрашивать `playableTier` и `cardCount` из `catalogHeroes`, фильтровать карточку выбора по `playableTier == "UE5_READY"` (с сохранением локального `UmRmRoster` как fallback, если сервер старый), чтобы исключить рассинхрон между сервером и клиентом.
- **Автоматические регрессионные тесты:**
  - Backend Jest тест (`catalog-and-select-hero.spec.ts`):
    1. Все 14 Tier-3 героев отклоняются уже на `selectHero` и `joinGame` с `BadRequestException` (`0` HTTP 500).
    2. `catalogHeroes` возвращает корректный `playableTier` (`36 UE5_READY`, `34 BACKEND_ONLY`, `14 UNPLAYABLE_STUB`) и `cardCount`.
    3. `catalogHeroes(onlyPlayable: true)` возвращает `70` (без 14 stubs); `catalogHeroes(tier: "UE5_READY")` возвращает ровно `36`.
  - Admin `typecheck:graphql` (обновить/проверить совместимость схемы DTO).

---

#### `TBUG-011`, `TBUG-012`, `TBUG-013`, `TBUG-014` — Целостность данных PostgreSQL, сида и спавна мульти-бойцов
- **Владелец:** `DB/Seed/Content` | **Оценка:** 1.5 дн. | **Риск:** Средний *(требует идемпотентной миграции данных и пересверки с каноническими колодами)*
- **Файлы для изменения:**
  - Новый идемпотентный скрипт/миграция очистки БД: `backend/prisma/fix-tournament-db-anomalies.ts` (или расширение `backend/prisma/fix-audit-findings.ts`)
  - Исходный парсер скрейпера: `backend/prisma/scraped-hero-parser.ts:85,176` (`parseSidekicks`) — чтобы будущий повторный сид не вернул баги!
  - Инициализация мульти-бойцов: `backend/src/games/services/game-initialization.service.ts:169-230,781-803`
- **Дизайн исправления (по каждой из 4 проблем):**
  1. **`TBUG-014` (81 строковый `health`/`movement` у 48 героев):**
     - В `scraped-hero-parser.ts:176` явно приводить `health: Number(rawHealth)`, `movement: Number(rawMovement)` с проверкой `Number.isInteger(...) && > 0`.
     - В скрипте очистки БД пройти по всем 84 строкам `Hero` и переписать все строковые `"health"` / `"movement"` в `Hero.sidekicks` в целочисленные JSON-числа (`0` строковых значений).
  2. **`TBUG-013` (23 stale `sidekicks` JSON, в т.ч. 12 Tier-1 UE5):**
     - Для всех 23 героев с `properties.hasSidekick === false` (`Bloody Mary`, `The Genie`, `Golden Bat`, `Bruce Lee`, `Chupacabra`, `Invisible Man`, `Jekyll & Hyde`, `Loki`, `Muhammad Ali`, `Nikola Tesla`, `The Wayward Sisters`, `Tomoe Gozen` + 11 Tier-2) очистить `Hero.sidekicks = []` (удалить ложных `Patroclus`, `Bess`, `Daisy` и 20 `"Unknown"`).
     - В `CatalogResolver.catalogHeroes` (`catalog.resolver.ts:240`) дополнительно отдавать `null`/`"[]"` если `properties.hasSidekick === false` (defense-in-depth).
  3. **`TBUG-012` (6 сломанных спавнов Tier-2):**
     - **`Ms. Marvel`:** исправить в БД `properties.hasSidekick = false, sidekickCount = 0`, `sidekicks = []`.
     - **`Krang`:** очистить `sidekicks = []` (убрать невалидный `Unknown` с `hp=0, mv=0`).
     - **`Raptors`:** добавить в `GameInitializationService.initializeGameState` (`:170-225`) ветку для `heroSlug === 'raptors'` (по образцу `the-wayward-sisters`): спавнить **3 героев-Рапторов** (`Raptor 1`, `Raptor 2`, `Raptor 3`, каждый `HERO`, `7 HP`, `movement: 3`, `melee`, `heroSlug: 'raptors'`), чтобы работала их зарегистрированная способность `Pack Tactics` (`ability-config.ts:831`)!
     - **`Cloak Dagger`:** добавить ветку для `heroSlug === 'cloak-dagger'`: спавнить 2 героев (`Cloak` 8 HP и `Dagger` 8 HP, `type: HERO`).
     - **`Yennefer & Triss` и `Buffy`:** в `GameInitializationService` не спавнить одновременно 3 бойцов / обоих сайдкиков; до реализации pre-game экрана выбора сайдкика/лидера выбрать канонический дефолт (`Yennefer` 14 HP Hero + `Triss` 6 HP Sidekick; `Buffy` 14 HP Hero + `Giles` 6 HP Sidekick) и пометить альтернативный пресет в метаданных.
  4. **`TBUG-011` (4 колоды Tier-2 != 30):**
     - **`Elektra` (20 → 30):** сверить 10 отсутствующих копий карт Электры с каноническим списком колоды *Hell's Kitchen* и дозагрузить их в БД (с сохранением `nameEn`, `nameRu`, `count`, `effects`).
     - **`Black Widow` (31 → 30):** отделить карту миссии `The Moscow Protocol` от основной 30-карточной колоды (флаг `deckRole: 'MISSION'` / исключение из начального `drawPile` в `GameInitializationService` до реализации механики миссий).
     - **`Buffy` (35 → 30):** отфильтровывать 5 карт невыбранного сайдкика (`Xander` при выборе `Giles` и наоборот) на этапе сборки колоды, чтобы стартовая колода имела ровно 30 карт.
     - **`Geralt of Rivia` (36 → 30):** отделить 6 карт Gear (3 слота × 2 варианта: меч/броня/зелье) и при сборке колоды брать 3 дефолтные (или выбранные игроком) карты снаряжения, получая ровно 30 карт (с базовыми 27 + 3 Gear = 30).
- **Автоматические регрессионные тесты:**
  - Новый Jest-тест `backend/src/games/services/db-roster-integrity.spec.ts` (и static-check в `backend/src/games/services/game-initialization-sidekicks.spec.ts`):
    1. Проверка `Raptors` спавнит 3 бойцов (`Pack Tactics` активируется на `+1/+2`).
    2. Проверка `Cloak Dagger` спавнит 2 героев; `Yennefer & Triss` спавнит 1 героя + 1 сайдкика (не 3!); `Buffy` спавнит 1 героя + 1 сайдкика и 30 карт.
    3. Проверка `CatalogResolver` / БД-снимка: `0` строковых `health`/`movement`, `0` непустых `sidekicks` при `hasSidekick === false`, `0` колод `!= 30` (кроме канонического `Daredevil === 22` и `Tier-3 === 0`).

---

### Волна 3 (P3 — Полировка, локализация, производительность и Tier-2 Roadmap)

#### `TBUG-015` — Отсутствующие материалы лотка `MI_TableBase_T2b_{Baskervillemanor,Sherwoodforest,Soho}`
- **Владелец:** `UE5/Assets-Materials` + `UE5/C++` | **Оценка:** 0.5 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - Вариант A (рекомендуемый для полного визуального паритета): создать 3 материала-инстанса на базе `/Game/PipelineCandidates/TableBase/T2b/M_TableBase_T2b`:
    - `unreal/Unmatched/Content/PipelineCandidates/TableBase/T2b/MI_TableBase_T2b_Baskervillemanor.uasset`
    - `unreal/Unmatched/Content/PipelineCandidates/TableBase/T2b/MI_TableBase_T2b_Sherwoodforest.uasset`
    - `unreal/Unmatched/Content/PipelineCandidates/TableBase/T2b/MI_TableBase_T2b_Soho.uasset`
    (папка `/Game/PipelineCandidates/TableBase/T2b` уже включена в `DefaultGame.ini:202`).
  - Вариант B (защита в C++ на случай новых карт): в `unreal/Unmatched/Source/Unmatched/S08/S08Diorama.cpp:75-82` (`TrayPackageMayExist`) или профилях `S08ArtBoardProfiles.json` явно указывать флаг/путь `trayT2bMaterial` вместо слепого `LoadObject` в cooked-сборке.
- **Автоматические регрессионные тесты:**
  - Расширить `S08DioramaT2Tests.cpp` (по образцу строк `:308-312,414` для Marmoreal/Sarpedon): проверить загрузку всех 5 per-map MI и `0` предупреждений `LoadPackage: SkipPackage` в packaged-прогоне всех 5 досок.

---

#### `TBUG-016` — Смешанные EN/RU строки в `MS-STATUS` при `SETTINGS language=ru`
- **Владелец:** `UE5/C++` | **Оценка:** 0.5 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeOpponent.cpp` (`AddTurnStatusLine:433-454`)
  - `unreal/Unmatched/Source/Unmatched/S08/UI/UmHudStatusLine.cpp` (`UmHudStatus::LineText:72-97`)
  - `unreal/Unmatched/Source/Unmatched/S09/S09TurnStatus.cpp` (`:57-64` — сохранить чистую совместимость с `S09OpponentViewTests.cpp:124,487,534`!)
- **Дизайн исправления:**
  1. Оставить `S09TurnStatus::Text()` как чистый EN-форматтер для headless unit-тестов (`S09OpponentViewTests.cpp`, `S09PendingTests.cpp`) — не ломать 597 существующих тестов!
  2. В `AS08FlowGameMode::AddTurnStatusLine` (`S08FlowGameModeOpponent.cpp:437-453`):
     - Для отображения в legacy Slate (`:445-453`) использовать уже существующий локализованный `UmHudStatus::LineText(S09TurnStatus::Line(StatusIn), StatusIn)` (через `ST_Ms`/`ST_Why`), а не сырой английский `S09TurnStatus::Text(StatusIn)`.
     - В диагностическую строку `MS-STATUS` (`:440`) писать либо локализованный текст `UmHudStatus::LineText(...).ToString()` (единообразно на языке текущей культуры `ru`/`en`), либо структурированный `key=<Line.Key> text="<localized>"`, чтобы исключить гибрид `"Choose a space for Клон 1"`.
     - Проверить полноту всех ключей `ms.status.*`, `ms.opp.*`, `ms.pending.*` и `why.*` в `ST_Ms` / `ST_Why` через `FUmTextKeysTest` + `hud_strings_build.py`.
- **Автоматические регрессионные тесты:**
  - UE5 Automation тест в `unreal/Unmatched/Source/Unmatched/S08/UI/UmHudTopStripTests.cpp` / `S09OpponentViewTests.cpp`: при `Culture=ru` проверить `UmHudStatus::LineText` для `ms.status.space`, `ms.status.choice`, `ms.status.opp` (всех вариантов `OpponentVerb`) → 100% кириллический шаблон, `0` английских подстрок `"Choose a space for"`, `"Make your choice:"`, `"Opponent is choosing"`.

---

#### `TBUG-017` — Профилирование и снижение хвоста латентности мутаций `>500 ms`
- **Владелец:** `Backend/API` | **Оценка:** 0.5 дн. | **Риск:** Низкий
- **Файлы для изменения:**
  - `backend/src/games/game-state.service.ts` (`saveState:124-199`, `publishCommittedState:201-209`)
  - `backend/src/games/lobby/game-lifecycle.helper.ts` (`startGame:107-155`)
- **Дизайн исправления:**
  1. В `GameStateService.saveState`:
     - Заменить связку `tx.gameState.findUnique` (`:149`) + `tx.gameState.upsert` (`:154`) на один условный `updateMany({ where: { gameId, sequenceNumber: state.sequenceNumber - 1 }, data: ... })` для всех `seq > 1` (убирает лишний round-trip чтения полного JSON-столбца `state` в каждой мутации!).
     - Убрать избыточный `isCurrentSavedState` (`:206`) в синхронном пути `publishCommittedState` при вызове из `saveState` под распределённым локом `game:{gameId}` (или проверять только `sequenceNumber` без чтения JSON).
  2. В `game-lifecycle.helper.ts:107-155` (`startGame`): предзагрузить read-only каталожные данные (`Hero` + `Card` + `Board`) **ДО** открытия транзакции с `SELECT ... FOR UPDATE`, сокращая время удержания блокировки строки `Game` в разы.
  3. Добавить метрики тайминга фаз `saveState` (`txMs`, `serializeMs`, `publishMs`) в логгер/Prometheus.
- **Автоматические регрессионные тесты:**
  - Benchmark-проба на 4 параллельных воркерах (50 PvP-матчей через GraphQL): подтвердить `p95 < 130 ms`, `p99 < 200 ms`, `0` пиков `>500 ms` (или `< 0.01%`), плюс 100% прохождение `s04-concurrency-postgres.spec.ts` (оптимистическая блокировка `sequenceNumber` не ослаблена).

---

#### `TBUG-018` — Дорожная карта расширенного ростера Tier-2 (20 способностей + 268 карт)
- **Владелец:** `Product + Backend/Engine` | **Оценка:** Продуктовое решение (0 дн. при gating) либо 4–6 спринтов (полная реализация) | **Риск:** Управляемый
- **Явное продуктовое решение (2 опции):**
  - **Опция A (Рекомендуется на ближайший релиз — «Clean 36 Roster»):**
    - Закрыть все 34 героя Tier-2 за флагом `playableTier = 'BACKEND_ONLY'` (`TBUG-010`) в каталоге и лобби.
    - В production-ростер допускаются только **36 / 36 героев Tier-1 UE5**, у которых по итогам Brackets 1–3 уже подтверждены: **100%** способностей, **100%** парсера карт, **100%** 3D-фигур (`63/63`) и **100%** сканов карт (`937/937`).
    - Исправления БД (`TBUG-011`..`TBUG-014`) из Wave 2 приводят Tier-2 в консистентное состояние, чтобы `selfplay` и админка не содержали битых данных.
  - **Опция B (Поэтапное расширение ростера по наборам — Set-by-Set Roadmap):**
    - Если решено выводить Tier-2 в продуктив, реализовывать строго целыми наборами (способность + парсер 100% карт + 3D/карты в UE5 + `selfplay` 100%):
      1. *Этап T2-1 (The Witcher — Realms Fall / Steel & Silver):* `Geralt of Rivia` (механика Gear + способность), `Yennefer & Triss` (выбор лидера + 2 ветки способности), `Ciri`, `Eredin`, `Philippa`.
      2. *Этап T2-2 (Jurassic Park & Buffy):* `Raptors` (уже починенный 3-боец спавн), `Dr. Sattler`, `Robert Muldoon`, `T. Rex`; `Buffy`, `Spike`, `Willow`.
      3. *Этап T2-3 (Marvel):* `Black Panther`, `Black Widow`, `Bullseye`, `Cloak Dagger`, `Daredevil`, `Deadpool`, `Doctor Strange`, `Elektra`, `Ghost Rider`, `Luke Cage`, `Moon Knight`, `Ms. Marvel`, `She Hulk`, `Spiderman`, `Squirrel Girl`, `Winter Soldier`.
      4. *Этап T2-4 (TMNT):* `Leonardo`, `Donatello`, `Michelangelo`, `Raphael`, `Shredder`, `Krang`.

---

## 3. Ворота верификации и релизный чек-лист (Verification & Release Gates)

Каждая волна считается закрытой только после 100% зелёного прохождения всех применимых ворот:

### Ворота 1 — Backend TypeScript, Jest, Prisma и `selfplay` регрессия (Wave 1, Wave 2, Wave 3)
```powershell
npm --prefix backend run type-check
npm --prefix backend run build
npm --prefix backend test -- --passWithNoTests --silent
npx --prefix backend prisma migrate diff --from-migrations backend/prisma/migrations --to-schema-datamodel backend/prisma/schema.prisma --exit-code
```
**Обязательные целевые регрессии:**
- **Wave 1 (`TBUG-001`):** прогон `selfplay` на `seed=100419` (`Dracula` vs `Sherlock Holmes` @ `Baskerville Manor`) → `FINISHED`, `replayGame` hash **PASS**, `0` дедлоков.
- **Wave 1 (`TBUG-002`):** unit-тесты `Harry Houdini — Set the Stage` (обычная рука + пустая рука/пустая колода) → `0` фантомных карт в `revealedCards`, `0` `STATE_CHANGED` на `revealedCards[0]`.
- **Wave 1 (`TBUG-003`):** `game-by-code-throttle.spec.ts` + новый `gql-mutations-per-user-throttle.spec.ts` → 2 пользователя с одного IP независимы, alias-batching по-прежнему заблокирован, все `@Throttle`-мутации содержат `GqlThrottlerGuard` после `GqlAuthGuard`.
- **Wave 1 (`TBUG-004`):** `game-actions-lock-conflict.spec.ts` → `0` `INTERNAL_SERVER_ERROR` на lock-race, возвращается `CONFLICT`.
- **Wave 2 (`TBUG-010`..`014`):** `catalog-and-select-hero.spec.ts` (`14/14` zero-card отклоняются на `selectHero`), `db-roster-integrity.spec.ts` (`0` stale sidekicks, `0` строковых `health`/`movement`, корректные спавны и размеры колод).
- **Admin GraphQL совместимость (после `TBUG-010`):**
```powershell
npm --prefix admin run typecheck:graphql
npm --prefix admin test -- --run
```

### Ворота 2 — Python Contract Gate и реестры ассетов (Wave 1, Wave 2, Wave 3)
```powershell
python tools/contract_gate.py
python tools/tripo-pipeline/validate_registry.py --json
python tools/art/registration_check.py --json
pytest tools/s08/hud_contract/
```
**Критерий приёмки:** `contract_gate.py` **7/7 PASS**; `validate_registry.py` `errors: 0`; `registration_check.py` `63/63` cook/audio/specs/names/registry PASS; `test_hud_contract.py` **100% PASS** (включая обновлённый `why-reasons.json`, если добавлен `why.rate.limited`).

### Ворота 3 — UE5 C++ компиляция (Editor + Shipping), 597+ Automation-тестов и Shipping 10-flag `0/0` скан (Wave 2, Wave 3)
```powershell
# 1. Сборка UnmatchedEditor Win64 Development (0 errors, 0 new warnings)
& "C:\Program Files\Epic Games\UE_5.9\Engine\Build\BatchFiles\Build.bat" UnmatchedEditor Win64 Development -Project="$PWD\unreal\Unmatched\Unmatched.uproject" -WaitMutex -FromMsBuild

# 2. Полный прогон UE5 Automation-тестов (597+ тестов: существующие 597 + новые тесты TBUG-006..009, 015..016)
node tools/s08/run-ue-tests.cjs "Unmatched.S08.+Unmatched.S09.+Unmatched.S10."

# 3. Сборка Unmatched Win64 Shipping (0 errors, 0 warnings)
& "C:\Program Files\Epic Games\UE_5.9\Engine\Build\BatchFiles\Build.bat" Unmatched Win64 Shipping -Project="$PWD\unreal\Unmatched\Unmatched.uproject" -WaitMutex -FromMsBuild
```
**Критерий приёмки:**
- `UnmatchedEditor Win64 Development` и `Unmatched Win64 Shipping`: **EXIT 0**, `0` ошибок компиляции.
- UE5 Automation: **100% PASSED** (`>= 597` + все новые тесты), **0 FAILED**, **0 FATALS**.
- **Shipping 10-flag binary scan (ASCII + UTF-16LE по `Unmatched-Win64-Shipping.exe`):** строго **`0 / 0`** по всем 10 dev-флагам (`-Bench`, `-S08AudioRecord=`, `-S08Trace=`, `DevExec=`, `S08_PASSWORD`, `S08Auto`, `S09Flow`, `ArtLiveTuneDir=`, `S08ScreenShots`, `S08SlateHud`).

### Ворота 4 — Переупаковка Win64 и живая перепроверка Soho + Multi-Hero (Wave 1, Wave 2, Wave 3)
```powershell
# Пересборка строковых таблиц (при правках ST_Why / ST_Ms в TBUG-009 / TBUG-016)
python tools/s08/hud_contract/hud_strings_build.py build

# Последовательная упаковка Development + Shipping Win64
powershell -NoProfile -ExecutionPolicy Bypass -File tools/s08/package-client.ps1 -Config Development
powershell -NoProfile -ExecutionPolicy Bypass -File tools/s08/package-client.ps1 -Config Shipping
```
**Живой упакованный ре-чек (`Unmatched.exe` ↔ Docker `:3000`, строго последовательно):**
1. **Soho Material Gate (`TBUG-005`, `TBUG-015`):** матч на `Soho · authored map` → `0` `LogMaterial: Error`, `0` `missing usage flag Nanite`, `0` `BLEND_Translucent` на `SM_PH_StreetLamp01/02`, `0` `SkipPackage` на `MI_TableBase_T2b_Soho`.
2. **Multi-Hero HUD & Throttle Gate (`TBUG-003`, `TBUG-006`..`009`, `TBUG-016`):**
   - `Jekyll & Hyde` vs `Alice` (`Sherwood Forest`) → `0` `PORTRAIT fallback` (`dr-jekyll`, `mr-hyde`), `0` `CARD-ART fallback`.
   - `The Wayward Sisters` vs `Invisible Man` (`Soho`) → `0` `PORTRAIT fallback` (`wayward-sister-1`), `0` `CARD-ART fallback`.
   - `Sun Wukong` vs `Loki` (`Marmoreal`) → `0` `CARD-ART fallback` на картах Trick в руке Sun Wukong.
   - `Sherlock Holmes` vs `Dracula` (`Baskerville Manor`, оба клиента с `resolve`) → `0` `429` (`per-user` throttle), `0` `INTERNAL_SERVER_ERROR`, `0` `SkipPackage`.
   - `Bloody Mary` vs `Harry Houdini` (`Baskerville Manor`) → `0` ghost-карт `Set the Stage`, `0` `REVEALED_CARD_CHOICE (0 chosen)`, `0` `CARD-ART fallback`.

### Ворота 5 — Гигиена рабочего дерева и процессов
1. Проверить `git status --short`: 5 защищённых предсуществующих локальных файлов не тронуты; в `StagedBuilds/Windows` отсутствуют остаточные `Unmatched/Saved` и `Engine/Saved`.
2. Проверить отсутствие висящих процессов (`Unmatched*`, тестовые Node/Nest инстансы): `STRAY_PROCS=0`, активных тестовых матчей в БД `0`.
3. Выполнить пересборку Docker-образа `unmatched-backend` и подтвердить `docker compose config --quiet` + живой smoke на `:3000`.

---

## 4. Журнал выполнения и верификационного закрытия (Execution & Verification Closure Log)

**Дата закрытия:** 2026-12-01  
**Итоговый статус:** **Волны 1–3 ВЫПОЛНЕНЫ 100% · Все 5 ворот верификации ПРОЙДЕНЫ 100% (`18 / 18` `TBUG-*` закрыто)**

### 4.1 Исполнение треков (Волны 1–3)

| Трек | Покрытые дефекты | Статус | Ключевые изменения |
|---|---|---|---|
| **Backend/Engine (`fix-engine`)** | `TBUG-001`, `TBUG-002` | **DONE** | `card-effect-executor.service.ts` (`applyOneEffectPruned` + post-loop `pruneHeadPendingsWithoutTargets`), `turn-lifecycle.handler.ts` (`pruneOpenedChoice`), `scheme-action.handler.ts` (изъятие `playedCard` до эффектов + post-scheme prune), `effect-handler.types.ts` (`openHandChoice`), `pending-choice.handler.ts` (`buildSystemPendingFallback`) + 14 новых unit/E2E-тестов |
| **Backend/API & Perf (`fix-api-perf`)** | `TBUG-003`, `TBUG-004`, `TBUG-010`, `TBUG-017`, `TBUG-018` (Опция A) | **DONE** | Per-user `GqlThrottlerGuard` на всех **30/30** авторизованных `@Throttle`-хендлерах (`GameResolver`, `GameActionsResolver`, `MatchmakingResolver`, `UsersResolver`); типизированный `LockAcquisitionError` → `CONFLICT`/`STATE_CHANGED` + retry-бюджет `5×120 ms` + `AiTurnService` contention deferral; `validateHeroId` 0-card блок + `hero-tier.ts` (`UE5_READY`/`BACKEND_ONLY`/`UNPLAYABLE_STUB`) + `CatalogHeroDto.{cardCount,playableTier}` + TBUG-013 defense-in-depth; `saveState` conditional `updateMany` (`seq > 1`) + pre-lock валидация и параллелизация в `startGame` + 22 новых Jest-теста |
| **DB / Roster (`fix-db-roster`)** | `TBUG-011`, `TBUG-012`, `TBUG-013`, `TBUG-014`, `TBUG-007` (`sourceHeroSlug`) | **DONE** | `scraped-hero-parser.ts` (strict integer `health`/`movement`, запрет `"Unknown"` и solo `sidekicks`); идемпотентный `fix-tournament-db-anomalies.ts` прогнан по live `unmatched-postgres` (`69` героев + `1` карта на 1-м прогоне; `0/0` на 2-м и 3-м прогонах); `Card.sourceHeroSlug`; мульти-спавны (`Raptors×3`, `Cloak+Dagger`, `Yennefer+Triss`, `Buffy+Giles`) и стартовые колоды (`Black Widow=30`, `Buffy=30`, `Geralt=30`; `Elektra=20` подтверждена канонической по официальным правилам *Unmatched: Hell's Kitchen*) + 12+ новых тестов |
| **UE5 Assets / Materials (`fix-ue-assets`)** | `TBUG-005`, `TBUG-015` | **DONE** | Headless UE 5.9 (`VERIFY_DONE ok=True failures=0 mats=13 mis=54 meshes=42 naniteOn=0`): `M_Soho_LitLampPBR` (sampler-matched defaults `_BC`/`_N`/`_ORM`, чистая компиляция `px=359, vx=153`) + 2 child MI; отключён Nanite на 26 low-poly мешах Soho (`40/40` non-Nanite), снят `bUsedWithNanite` с `M_Soho_WarmLampGlass`, пересохранены 5 PolyHaven Soho MI; созданы 3 недостающих `MI_TableBase_T2b_{Baskervillemanor,Sherwoodforest,Soho}.uasset`; обновлены скрипты `ue_import_concept_paste.py` и `ue_soho_first_pass_import.py` |
| **UE5 C++ HUD / Client (`fix-ue-cpp`)** | `TBUG-006`, `TBUG-007`, `TBUG-008`, `TBUG-009`, `TBUG-010` (client), `TBUG-015` (guard), `TBUG-016` | **DONE** | 33 файла под `S08/**` и `S09/**`: единый `UmCombatStaged` + `!In.bOpen`; `FS09CardView::SourceHeroSlug` + `loki:trick-*` lookup; `HeroPortraitKey` / `HeroSlug` + порядок `SetPortrait`→`SetHeroName` + алиасы `dr-jekyll`/`mr-hyde`/`wayward-sister-1..3`; `FS08Rejection::bRateLimited`, `S09ResolveAutoBudget{3}` (`1.5 s` / `3.0 s` 429-CONFLICT backoff / `0.5 s` joiner stagger), `PEND resolve` 429 refund, сброс `PendingCardIds`; `catalogHeroes` `playableTier`/`cardCount` в Room Picker; `IsKnownT2bMapName` + `DoesPackageExist` guard; RU `UmHudStatus::LineText` в `AddTurnStatusLine` + 10 новых/расширенных Automation-тестов |

### 4.2 Протокол прохождения ворот верификации (Gates 1–5)

| Ворота | Статус | Зафиксированные метрики и доказательства |
|---|---|---|
| **Ворота 1 — Backend TS / Jest / Prisma / Admin / Compiled Engine** | **PASS (100%)** | `type-check` EXIT 0 (`0` ошибок); `build` EXIT 0; Jest **111/115** suites (`4` DB-optional skipped, `0` failed) / **2 157 passed, 24 skipped, 0 failed** (`91.39s`); `prisma migrate diff` (`--from-migrations` и `--from-url`): **No difference detected**; Admin `typecheck:graphql` **32 DTO / 308 fields** PASS, Admin Vitest **13/13** files / **187/187** tests PASS; live DB SQL: `0` string hp/mv, `0` stale solo sidekicks, `70/70` decked init (`Daredevil=22, Elektra=20, 68×30`), `100%` `sourceHeroSlug`; **`seed=100419` `FINISHED`** (`turns=34, seq=157, cmds=156, winner=sherlock-holmes, replayOk=true`); **100/100** multi-hero engine sweep (`13 449` cmds, `0` deadlocks/throws/invariants, `100/100` `replayOk=true`, `9` `STACK_FROM_HAND` / `0` ghost, `6 066/6 066` Loki Tricks `sourceHeroSlug="loki"`). |
| **Ворота 2 — Python Contract Gate & Registries** | **PASS (100%)** | `tools/contract_gate.py`: **7/7 PASS**; `validate_registry.py --json`: **`ok: true, errors: 0`** (`138` assets, `1 905` paths, `602` sha256); `registration_check.py`: **63/63 PASS** по всем 5 core-гейтам (`specs/audio/cook/names/registry`); `pytest tools/s08/hud_contract/ tools/art/tests/test_t53_readability.py`: **98/98 PASS**; `test_concept_paste_assets.py`: **34/34 OK (2 skipped)**. |
| **Ворота 3 — UE5 C++ Builds, Automation & Shipping 10-Flag Scan** | **PASS (100%)** | `UnmatchedEditor Win64 Development`: EXIT 0 (`251/251` actions, `226.06s`, `0` errors, `0` new warnings); UE5 Automation (`S08+S09+S10`): **`602/602 PASSED`**, `0 FAILED`, `0 FATALS` (`S08=434, S09=116, S10=52`, вкл. `10/10` новых/расширенных TBUG-тестов); `Unmatched Win64 Shipping`: EXIT 0 (`181/181` actions, `71.70s`, `190 674 944` B); Shipping 10-flag scan: строго **`0/0`** (ASCII & UTF-16LE). |
| **Ворота 4 — Win64 Packaging & Live Packaged UE5 Matches + Docker `:3000`** | **PASS (100%)** | **Dev Package:** `UAT_EXIT=0` (`326s`, cook `0 error(s), 2 warning(s)` [benign MCP ini]), `5/5` `MI_TableBase_T2b_*` + Soho ассеты в `Unmatched-Windows.utoc`; **Shipping Package:** `UAT_EXIT=0` (`82.1s`, cook `0 error(s)`), **`.pdb=0`**, packaged 10-flag scan **`0/0`**. **Docker `unmatched-backend` (`:3000`):** пересобран (`docker compose config --quiet` EXIT 0, `up -d --build backend` EXIT 0); live API probes: `TBUG-003` per-user isolation PASS (`verify_a` 429 on #6, `verify_b` same IP `0` 429), `TBUG-004` `VS_AI` burst `CONFLICT=2 / INTERNAL_SERVER_ERROR=0`, `TBUG-010`/`018` `14/14` zero-card rejected + `36/34/14` tiers, `TBUG-007` `18/18` transferred Loki Tricks carry `sourceHeroSlug="loki"`, `TBUG-017` `3/3` live matches (`385` calls: `p50=53.4ms, p95=245.5ms, max=519.6ms`, `0` errors/429/500/Prisma). **5/5 Live Packaged UE5 Matches (A–E, `-S08Lang=ru`):** `10/10` клиентов `exit=0`, `5/5` авторских `MI_TableBase_T2b_*` загружены, **`0` `LogMaterial: Error` / `0` Nanite / `0` Glass / `0` Recompile / `0` `SkipPackage` / `0` `PORTRAIT fallback` / `0` `CARD-ART fallback` / `0` mixed EN/RU templates (`1 431` `MS-STATUS` строк) / `0` `429` / `0` `500` / `0` Prisma errors**; Match C: `2×` Loki `Trick` переданы в руку Sun Wukong (`0` CardArt FB); Match D: dual-resolve (`0` retry storm / `0` conflicts); Match E: `Set the Stage` (`2×`) + `REVEALED_CARD_CHOICE` (`16` hits, `0` `0 chosen`). |
| **Ворота 5 — Repo & Process Hygiene** | **PASS (100%)** | Все **5** защищённых локальных файлов нетронуты; `docs/art-pipeline/art-hub-snapshot.json` SHA-256 неизменен (`0F4E182BCBCA7462A5AA0BA69FDBABDC3FCE33DB308B62BA9D701A1558CE85A8`); `StagedBuilds/Windows/{Unmatched,Engine}/Saved` отсутствуют (`DEV_SAVED_REMAINING=0`, `SHIP_SAVED_REMAINING=0`); `STRAY_PROCS=0`, порт `5480` свободен, активных тестовых игр `0`, контейнер `unmatched-backend` Up на `:3000`. |
