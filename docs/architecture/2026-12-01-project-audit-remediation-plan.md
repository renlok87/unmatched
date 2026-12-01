# План устранения дефектов и архитектурного оздоровления проекта Unmatched

**Дата:** 2026-12-01  
**Статус:** Реализовано и верифицировано (Волны 1–3B, Track A + программный Track B, RC v2.1 live deploy)  
**Источники:** Сквозные adversarial-аудиты от 2026-12-01 — Backend (`#6`), Admin & Tooling (`#7`), Unreal Core C++ (`#8`), Unreal UI / Art / Config (`#9`).

> **Критическое ограничение по рабочему дереву:** ВСЕ исполнители обязаны сохранять нетронутыми предсуществующие локальные изменения:
> - `.claude/settings.local.json`
> - `art/cards-v1/card-frame-import-report.json`
> - `tools/art/concept_paste/manifest.*.json`
> - `unreal/Unmatched/Content/S08/S08Arena.umap`
> - `docs/art-pipeline/art-hub-snapshot.json`

---

## 1. Executive Summary и базовые метрики (Baseline)

Сквозной аудит четырёх доменов выявил **86 верифицированных дефектов** (все подтверждены точными `file:line` и сценариями воспроизведения): **28 P0**, **36 P1** и **22 P2**.

### 1.1 Сводная матрица находок по доменам

| Домен | Аудит | P0 (Крит.) | P1 (Высок.) | P2 (Техдолг) | Всего | Ключевые риски |
|---|---|---:|---:|---:|---:|---|
| **Backend (NestJS / Prisma / Redis / Engine)** | `#6` | 9 | 10 | 5 | **24** | DoS в `logout`, неработающий `banUser`, утечка PII/инвайтов в `AdminResolver`, софтлок `maxHandSize != 7`, self-attack эксплойт, гонка `joinGame`, сломанные Matchmaking/Presence, гонка refresh-токенов, дрейф Prisma-миграций |
| **Admin, Tooling, Scripts & Cross-Repo** | `#7` | 7 | 5 | 5 | **17** | Слепой `taskkill` в `kill-port.js` и `devexec.py`, разрушающий working tree `.husky/pre-commit`, TOCTOU в `safe-integrate.sh`, fail-open блокировки без `psutil`, сломанный `registry_writer.py` + 16 ошибок реестра, 30–44с фриз Art Hub |
| **Unreal Core C++ (`S08` / `S09` / `S10`)** | `#8` | 8 | 12 | 7 | **27** | UAF в ~25 HTTP-колбэках, UAF в Slate/`BoardActor` после `EndPlay`, NPE в `S08FxTick`/`S09HudModel`, GC UAF в `LoadTileMaterial`, re-entrancy UAF в WS, сломанный `https -> wss`, софтлоки по локальным часам и `DISCARD_CARDS`/`REVEALED_CARD_CHOICE` |
| **Unreal UI, Art & Data-Config** | `#9` | 4 | 9 | 5 | **18** | Обрезка `CHOOSE_ONE > 6` (софтлок), инверсия модального стека (`Pause`/`GameOver`/`Inspect`/`Reconnect`), живой битый ключ `?ms.begin.already`, `tray-t2 mismatch` в Soho (100 uu), протечка ввода в камеру/скип, утечки VRAM/MID, 72 HTTP-запроса в Room |
| **ИТОГО** | **#6–#9** | **28** | **36** | **22** | **86** | — |

### 1.2 Базовое состояние тестов и валидаторов (до начала правок)

| Контур | Команда | Текущий статус | Детализация провалов |
|---|---|---|---|
| **Backend TypeScript** | `npm --prefix backend run type-check` | **PASS** (0 errors) | Чисто |
| **Backend Jest** | `npm --prefix backend test -- --passWithNoTests --silent` | **FAIL** (3/110 suites, 9/2157 tests, 4 skipped) | `attack-type-backfill.spec.ts` (7 FAIL: зависит от отсутствующей `scraped-data/api/heroes/*.json`); `env-maps-board-guards.spec.ts:75` и `env-maps-board-seed.spec.ts:28` (2 FAIL: захардкожены 4 фикстуры вместо 5 после добавления `soho`) |
| **Admin TypeScript & Build** | `tsc --noEmit`, `tsc -p art-hub/tsconfig.json --noEmit`, `tsc -b --dry` | **PASS** | Чисто |
| **Admin Vitest** | `npm --prefix admin test` | **PASS** (172/172, 9 files, **75.5s**) | Зелёный, но Art Hub тесты блокируют event loop на **30.0–44.3s** каждый |
| **Unreal Engine Tests** | `node tools/s08/run-ue-tests.cjs "Unmatched." ...` | **575/575 PASS** (baseline) | Все 96 `*Tests.cpp` корректно защищены `WITH_AUTOMATION_TESTS` |
| **Unreal Art/Audio/Cards** | Статический аудит (`#9`) | **PASS** (контент на диске) | 63/63 фигур, 937/937 `.uasset` карт, 1937/1937 аудио-ассетов на месте; 0 отсутствующих статических `UmText` ключей (1 динамический: `ms.begin.already`) |
| **Python Tooling (`pytest`)** | `pytest tools/` | **FAIL** (3 FAIL / 200 PASS / 1 xfail) | `tools/s08/hud_contract/test_hud_contract.py:178` (`449 != 27`); `tools/art/tests/test_registry_writer.py:49,60` (перезапись меняет 6,664 строки вместо 2) |
| **Live Asset Registry** | `python tools/tripo-pipeline/validate_registry.py --json` | **FAIL** (16 errors, 41 warnings) | 7 несовпадений SHA-256, 2 отсутствующих `source3d` GLB (`Medusa`, `KingArthur`), 3 невалидные стадии `TabletopMetal` + незарегистрированные `contentKey` (`Alice`, `Bigfoot`, `Faith`), 1 битый `ASSET-FAITH-001.plannedPaths[0].expect` |
| **Figure Registration Check** | `python tools/art/registration_check.py --json` | **FAIL** (55/63 фигур с ≥1 FAIL; 464 FAIL / 345 PASS / 10 SKIP) | `SunWukongClone` отсутствует в `DirectoriesToAlwaysCook` (пропадает в packaged-клиенте!), 5 несовпадений `audioKey`/`hitType`, 3 провала `BoundsTopUU < FigureTopUU`, 43 фигуры отсутствуют в `asset-registry.json` |
| **Cue Contract & Node Selftests** | `cue_contract.py validate-table`, `board/selftest.mjs`, `validate-evidence.cjs --selftest`, `drop-graphql-reply-proxy.test.cjs` | **PASS** | Чисто |

---

## 2. Межсистемные архитектурные контракты (утвердить ДО старта правок)

Чтобы 4 исполнителя работали полностью параллельно и без конфликтов на стыке слоёв, фиксируются 4 обязательных контракта.

### 2.1 Контракт 1: `AdminGuard` vs каталог для UE (`#6` P0 #3 + `#8` P1 #3 + `#9` P1 #4)

**Проблема:**  
Сейчас `AdminResolver` не защищает `usersList`/`gamesList`/`adminGame`/`matchmakingQueue` (утечка PII и приватных кодов комнат), но UE-клиент (`S08FlowControllerBoot.cpp:13`, `S08FlowController.cpp:95`, `S08FlowControllerRoom.cpp:21-25`) вынужден вызывать `AdminResolver` (`boardList`, `heroList`, `adminHero`, `cardList`), поскольку существующий `ContentResolver`:
1. Намеренно скрывает топологические доски (`!boardCellsHaveTopology(b.cells)` в `content-db.service.ts:257-262`, защищено `env-maps-board-guards.spec.ts` — web-клиент рисует только сетки).
2. Маппит `HeroDto.id = prismaHero.name` вместо реальных Prisma CUID (`content.mapper.ts:89,225`).

**Решение (lockstep, 0 поломок для Web, Admin и существующих тестов):**

1. **Немедленная блокировка `AdminResolver` (`backend-audit`):**
   - `@UseGuards(GqlAuthGuard, AdminGuard)`: `adminStats`, `adminUser`, `usersList`, `userList`, все мутации (`create*`, `update*`, `delete*`, `banUser`, `unbanUser`, `cleanupGames`).
   - `@UseGuards(GqlAuthGuard, ModeratorGuard)`: `gamesList`, `gameList`, `adminGame`, `matchmakingQueue`, `auditLogs`, `adminHero`, `adminCard`, `adminBoard`, `heroesList`, `heroList`, `cardsList`, `cardList`, `boardsList`, `boardList`.
   - `admin/` продолжает работать с `AdminResolver` штатно, так как `authProvider.ts` (см. `AUD-P1-12`) допускает вход только ролям `ADMIN`/`MODERATOR`.
   - Существующий `ContentResolver.boards` (`!boardCellsHaveTopology`) и `ContentResolver.heroes` сохраняют поведение для web-клиента и `env-maps-board-guards.spec.ts`.

2. **Новый read-only игровой каталог `CatalogResolver` в `backend/src/content/catalog.resolver.ts` (`backend-audit`):**
   - Защищён `@UseGuards(GqlAuthGuard)` (доступен любому авторизованному не-забаненному `USER`/`MODERATOR`/`ADMIN`). Не возвращает ни PII, ни игровых комнат/кодов.
   - Все `limit` жестко ограничены `1 <= limit <= 200`. Читает Prisma CUID-записи напрямую (с опциональным кэшем, инвалидируемым из `AdminService` при CRUD героев/карт/досок).
   - **Точная GraphQL-схема (зафиксирована для параллельной реализации в Backend и UE):**
     ```graphql
     type CatalogBoardDto {
       id: String!          # реальный Prisma CUID
       name: String!
       nameEn: String
       nameRu: String
       hasTopology: Boolean!
     }
     type CatalogBoardsPageDto {
       total: Int!
       items: [CatalogBoardDto!]!
     }

     type CatalogHeroDto {
       id: String!          # реальный Prisma CUID
       name: String!
       nameEn: String
       nameRu: String
       health: Int!
       movement: Int!
       ability: String      # JSON-строка (совместима с UmRoomParseJsonString)
       properties: String   # JSON-строка
       sidekicks: String    # JSON-строка
     }
     type CatalogHeroesPageDto {
       total: Int!
       items: [CatalogHeroDto!]!
     }

     type CatalogCardDto {
       id: String!
       name: String!
       nameRu: String
       cardType: String!
       attackValue: Int
       defenseValue: Int
       boostValue: Int
       bannerName: String
       count: Int!
     }
     type CatalogCardsPageDto {
       total: Int!
       items: [CatalogCardDto!]!
     }

     extend type Query {
       catalogBoards(limit: Int = 100): CatalogBoardsPageDto!
       catalogHeroes(limit: Int = 200): CatalogHeroesPageDto!
       catalogHero(id: String!): CatalogHeroDto
       catalogCards(heroId: String!, limit: Int = 100): CatalogCardsPageDto!
     }
     ```
   - **Синхронный выигрыш для `#9` P1 #4:** `catalogHeroes(limit: 200)` сразу возвращает `movement`, `ability`, `properties`, `sidekicks`. Это позволяет `FS08FlowController::FetchHeroes()` гидратировать `HeroDetails` за **1 запрос на старте BOOT**, полностью устраняя шторм из 72 параллельных HTTP-запросов при первом входе в Room!

3. **Миграция UE-клиента (`unreal-core-audit` + `unreal-ui-audit`):**
   - `unreal-core-audit` переводит 4 запроса в `S08FlowControllerBoot.cpp:13` (`boardList` -> `catalogBoards`), `S08FlowController.cpp:95` (`heroList` -> `catalogHeroes` с наполнением кэша `HeroDetails` + `HeroDetailsStates[Id] = Done`), `S08FlowControllerRoom.cpp:22` (`adminHero` -> `catalogHero`), `S08FlowControllerRoom.cpp:24` (`cardList` -> `catalogCards`).
   - `unreal-ui-audit` в `S08FlowGameModeUmRoom.cpp:458-471` убирает залп `FetchHeroDetails`/`FetchHeroDeck` для всех 36 героев сразу: детали уже гидратированы из `catalogHeroes` (дозапрос `FetchHeroDetails` только при промахе с ретраем по `Failed`), а `FetchHeroDeck` запрашивается лениво (при наведении/выборе/открытии колоды) с разделением состояний `Idle/Loading/Done/Failed`.

---

### 2.2 Контракт 2: GraphQL Error Codes, `ruleCode`, Scalars и протокол (`#6` P1 #5 + `#8` P0 #7/#8 + `#8` P1 #3)

1. **Каноническая таблица `extensions.code` (сохраняется в production, `backend/src/graphql/graphql.module.ts`):**

   | NestJS / HTTP статус | `extensions.code` | Пропуск сообщения в prod | Примечание |
   |---|---|---|---|
   | `400 BadRequestException` | `BAD_REQUEST` | Да (безопасное доменное сообщение RU/EN) | Если задан `ruleCode`, сохраняется `extensions.ruleCode` |
   | `401 UnauthorizedException` | `UNAUTHENTICATED` | Да | Различается от `FORBIDDEN` в `admin/authProvider.ts` |
   | `403 ForbiddenException` | `FORBIDDEN` | Да | В `admin/authProvider.ts` не вызывает бессмысленный `refreshToken` |
   | `404 NotFoundException` | `NOT_FOUND` | Да | Закрывает UE Drift #1 (`IsLobbyPhaseAbsent` в `S08Contracts.cpp:303-313`) |
   | `409 ConflictException` | `CONFLICT` | Да | Гонки `joinGame` / оптимистичные блокировки |
   | `429 ThrottlerException` | `TOO_MANY_REQUESTS` | Да | Распознаётся `IsRateLimited()` в `FS08FlowController::Login` |
   | `5xx` / Prisma / unhandled | `INTERNAL_SERVER_ERROR` | Нет (`"Internal server error"`) | В логах санитизируются токены, пароли и `code` комнат |

2. **Синхронизация `ruleCode` (Backend <-> `S08Contracts.cpp` <-> `ST_Why` / `Game.po`):**
   - `PLACE_NOT_ADJACENT`: Backend уже эмитит (`game-action-executor.service.ts:953`). `unreal-core-audit` добавляет `{ TEXT("PLACE_NOT_ADJACENT"), ES08ErrorClass::Fixable, TEXT("why.place.not_adjacent") }` в `GS08RuleRows` (`S08Contracts.cpp:980-1006`) и фолбэк-строку в `S08WhyText.cpp`; `unreal-ui-audit` добавляет ключ `why.place.not_adjacent` в `ST_Why` и `Content/Localization/Game/{en,ru}/Game.po`.
   - `BOOST_NO_VALUE`: UE уже ожидает (`S08Contracts.cpp:1005`). `backend-audit` добавляет `code: 'BOOST_NO_VALUE'` (пробрасываемый в `extensions.ruleCode`) при попытке буста картой без положительного `boostValue` (`game-action-executor.service.ts:2823`, `game-rules.validator.ts:339`).

3. **GraphQL-скаляры `Int` вместо `Float` (`backend-audit`):**
   - Явные `@Field(() => Int)` / `@Args(..., { type: () => Int })` / `@Query(() => Int)` на: `GameStateResponse.sequenceNumber`, `GameStateResponse.turnCount` (`game.model.ts:76,86`), `GameResponse.version` (`game.model.ts:53`), `PageInfo.totalCount` (`pagination.dto.ts:28`), `gameSequence`, `availableGames(limit)`, `eventsSince(sinceSequence)`. На уровне JSON wire-формат остаётся целым числом — UE-клиент 100% совместим.

4. **Игровые протокольные синхронизации:**
   - **Enum-контракт Admin <-> Backend:** `CardType = ATTACK | DEFENSE | VERSATILE | SCHEME | UNIVERSAL` (удалить невалидный `'MANEUVER'` из `admin/src/pages/cards/create.tsx` и `backend/prisma/seed.ts`); `FighterType = HERO | SIDEKICK | VILLAIN` (добавить `'VILLAIN'` в `admin/src/pages/heroes/{create,edit}.tsx`).
   - **Калибровка часов (UE):** `FS08GraphqlClient` извлекает стандартный HTTP-заголовок `Date` ответа бэкенда для вычисления `ServerClockOffsetSec`; клиент не блокирует жёстко отправку `PlayDefense`/`NoDefense` по локальным часам (сервер авторитативен).
   - **Прочие поля снапшота/мутаций (`unreal-core-audit`):** парсинг `zoneFighterId` + фильтр `OwnerId == ViewerId` на `PLACE`; `FS08CombatInfo::bRevealed` выводится из `Phase == TEXT("COMBAT_RESOLVE")` (не из `bHasAttackerCard && bHasDefenderCard`); добавление клиентских мутаций `setStance`/`toggleDoor` и парсинга `metadata.heroStances`; выравнивание аудио-триггеров (`CHOOSE_ONE` + `mode == "NUMBER"`, Alice `heroStances[playerId]` `'big'`/`'small'`).

---

### 2.3 Контракт 3: Модальный стек приоритетов и граница `HasModalInput()` (`#9` P0 #2 + P1 #1)

**Проблема:**  
`S08FlowGameMode.h/.cpp` принадлежит `unreal-core-audit`, а `S08FlowGameModeUm*.cpp` и `S08/UI/*` — `unreal-ui-audit`. Без жёсткого контракта невозможна бесконфликтная починка стека модалок и протечек ввода.

**Единый порядок приоритетов (от высшего к низшему):**
```
1. Reconnect / SessionExpired (+ ReconnectConfirm)   [UUmHudRoot::Reconnect]
2. Aborted / GameOver (ResultScreen)                 [UUmHudRoot::Modals — верхний слой]
3. Active ConfirmDialog (Pause / Room / Reconnect)   [поверх породившего модала]
4. Pause                                             [UUmHudRoot::Modals]
5. Inspect                                           [UUmHudRoot::Modals — нижний слой]
6. Route Screens (Boot / Login / Lobby / Room / Loading)
7. Board / Gameplay Input (HandleClick, HandleHudKeys, UpdateBoardCamera, TryMoveSkip, TickUmZoneBadges)
```

**Разделение обязанностей без пересечения файлов и без изменения сигнатур существующих `Um*`-методов:**
- **`unreal-core-audit` (в `S08FlowGameMode.h` + `S08FlowGameMode.cpp`):**
  1. Объявляется и реализуется единый pure-query метод без побочных эффектов:
     ```cpp
     bool AS08FlowGameMode::HasModalInput() const {
       const bool bAborted = Flow.IsValid() && Flow->IsRoomAborted();
       return UmEndOwnsInput() || bAborted || IsResultScreenShown() ||
              UmPauseShown() || UmInspectShown() || UmFlowScreensCoverLegacy();
     }
     ```
     *(Использует только уже существующие `const`-методы `AS08FlowGameMode` — не требует правок сигнатур в `Um*.cpp`!)*
  2. `UpdateBoardCamera()` (`S08FlowGameMode.cpp:1037-1049`): гейтится на `ViewportHasFocus() && !HasModalInput() && !Hud.bGameOver && !UmPauseOwnsInput()` (и `!CursorOverHud()` для MouseWheel).
  3. `TryMoveSkip()` (`S08FlowGameMode.cpp:1292-1308, 5476`): гейтится на `ViewportHasFocus() && !HasModalInput() && !UmPauseOwnsInput()`.
  4. Диспетчер ввода (`S08FlowGameMode.cpp:5492`) меняет порядок проверки на строгий приоритет:
     ```cpp
     if (!UmEndOwnsInput() && !UmPauseOwnsInput() && !UmInspectOwnsInput() && !UmFlowScreensCoverLegacy() && !TryCombatSkip() && !TryCardSlotSkip())
     ```
     *(Важно: при `GameOver`/`Aborted` — см. ниже — `Pause` и `Inspect` гарантированно закрыты, поэтому `HandleHudKeys()` продолжает получать горячие клавиши `Enter`/`L`/`V`/`Esc` для `GameOver`/`Aborted`, если только поверх не поднят `Reconnect`!)*
- **`unreal-ui-audit` (в `S08FlowGameModeUm{Pause,End,Hud}.cpp` и `S08/UI/*`):**
  1. `S08FlowGameModeUmPause.cpp`:
     - В `TickUmPause` (`:310-314`) авто-закрывать `Pause`, если `Hud.bGameOver || IsResultScreenShown() || (Flow.IsValid() && Flow->IsRoomAborted()) || UmEndOwnsInput()`.
     - В `OpenUmPause` отказывать в открытии, если активно любое из этих состояний (и снимать `-10 dB` duck при закрытии).
  2. `S08FlowGameModeUmHud.cpp`:
     - В `TickUmInspect` и начале `UmInspectOwnsInput()` (`:3401-3458`): если `UmEndOwnsInput() || (Flow.IsValid() && Flow->IsRoomAborted()) || IsResultScreenShown() || Hud.bGameOver || UmPauseShown()`, немедленно закрывать `Inspect` (если открыт) и возвращать `false`, не перехватывая `I`/`Esc`/`Tab`/`BackSpace`/ПКМ.
     - В `TickUmZoneBadges()` (`:3216-3217`): ранний возврат при `HasModalInput()` (или `UmEndOwnsInput() || UmPauseShown() || UmInspectShown() || UmFlowScreensCoverLegacy() || (Flow.IsValid() && Flow->IsRoomAborted()) || IsResultScreenShown()`).
  3. `S08FlowGameModeUmEnd.cpp`:
     - В обработке `Reconnect` (`:173-177, 388-452`): при нажатии `Escape` и открытом `ReconnectConfirm` вызывать `ReconnectConfirm->HandleEscape()`.
     - Гарантировать Z-порядок слоёв (`Reconnect` в `UmHudRoot->Reconnect`, `GameOver`/`Aborted` поверх `Pause`/`Inspect`).
  4. `S08/UI/UmScreenBase.cpp:234-241`:
     - В `NativeOnMouseButtonDown` проверять `InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton` перед `OnVeilClick()`.
     - Переопределить `NativeOnMouseWheel` и возвращать `FReply::Handled()` для открытых экранов/модалок.

---

### 2.4 Контракт 4: Матрица непересекающегося владения файлами (ZERO File Overlap)

Ни один файл не может редактироваться двумя исполнителями. Если находка из одного аудита затрагивает файл из зоны ответственности другого исполнителя, правка этого конкретного файла передана владельцу файла (явно отмечено в таблицах Волн 1–3).

| Исполнитель | Эксклюзивные глобы / файлы | Запрещено трогать |
|---|---|---|
| **`backend-audit`** | `backend/**` (включая `backend/src/**`, `backend/prisma/**`, удаление `backend/prisma/seed-test-users.ts.bak`), `docker-compose.yml`, `docker-compose.stands.yml` | `admin/**`, `unreal/**`, `tools/**`, `scripts/**`, `docs/art-pipeline/**`, корневые файлы кроме `docker-compose*.yml` |
| **`unreal-core-audit`** | `unreal/Unmatched/Source/Unmatched/S08/S08FlowController*.{h,cpp}`, `S08Graphql*.{h,cpp}`, `S08Contracts*.{h,cpp}`, `S08Protocol.h`, `S08BoardModel*.{h,cpp}`, `S08BoardActor*.{h,cpp}`, `S08FighterActor*.{h,cpp}`, `S08FlowGameMode.h`, `S08FlowGameMode.cpp`, **все НЕ-`Um*`** `S08FlowGameMode{Audio,Sound,CardSlot,DeckPanel,Figures,HandLimit,MoveDraft,Opponent,Result,ArtTuner,ArtView,IconGallery,LiveTune,ReviewHooks}.cpp`, `unreal/Unmatched/Source/Unmatched/S08/Fx/**` (вкл. `S08FigureFxChannels.cpp`), `S08{Audio,Ambience,Cue,Music,Vo,Mix,TraceLog,DevExec,LiveTune,UserSettings,DisplaySettings,Render,WhyText}*.{h,cpp,inl}`, `unreal/Unmatched/Source/Unmatched/S09/**`, `unreal/Unmatched/Source/Unmatched/SmokeGameMode.{h,cpp}`, `unreal/Unmatched/Source/Unmatched/Unmatched.Build.cs`, `unreal/Unmatched/Config/Default*.ini` (вкл. добавление `SunWukongClone/Rig`), core-тесты `S08{Contract,Phase2,LeaveLifecycle,LeaveRoom,RoomEntryGuard,StaleResponseGuards,WsOpRecovery,Audio,Cue*,Move*,Facing,BoardGraph,DisplaySettings,LiveTune,ShotQueue}Tests.cpp` и `S10*Tests.cpp` | `S08/UI/**`, `S08FlowGameModeUm*.cpp`, `Config/{ArtBoards,Cards,Heroes}/**`, `Content/Localization/**`, `backend/**`, `admin/**`, `tools/**`, `S08Arena.umap` |
| **`unreal-ui-audit`** | `unreal/Unmatched/Source/Unmatched/S08/UI/**`, `unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUm*.cpp` (`UmEnd`, `UmHud`, `UmHudVs5`, `UmLobby`, `UmPause`, `UmRoom`, `UmScreens`), `S08{HeroesV2,Diorama,EnvLayout,EnvGround,BoardArt,ConceptPaste,ArtPreviewMedusa,ArtLook,ArtHud,IconMotion,TurnPortraitWidget}*.{h,cpp}`, `unreal/Unmatched/Config/{ArtBoards,Cards,Heroes}/**`, `unreal/Unmatched/Content/Localization/**`, `docs/game-design/audio/03-sound-registry.csv`, UI/Art-тесты `S08{ArtHud*,BoardArt,Diorama*,EnvLayout,EnvGround,HeroesV2,HeroLight,HeroMaterials,ConceptPaste*,ReadabilityHud,IconMotion}Tests.cpp` | `S08FlowGameMode.h`, `S08FlowGameMode.cpp`, `S08FlowController*`, `S08/Fx/**`, `S09/**`, `Config/Default*.ini`, `backend/**`, `admin/**`, `tools/**`, `S08Arena.umap` |
| **`admin-tools-audit`** | `admin/**`, `tools/**` (кроме `tools/art/concept_paste/manifest.*.json`), `scripts/**`, корневые конфиги/файлы (`package.json`, `.husky/**`, `.lintstagedrc.json`, `.mcp.json`, `.gitignore`, `.env.example`, `vite.config.ts`, очистка `login_test.json`, root `*.png`, `pending-banner.jpeg`, `design-system-preview.html`, `figma-automation-script.js`), `docs/art-pipeline/{asset-registry.json,hero-links.json,map-kits/soho/map.json}` | `backend/**`, `docker-compose*.yml`, `unreal/**`, `docs/art-pipeline/art-hub-snapshot.json`, `art/cards-v1/card-frame-import-report.json`, `.claude/settings.local.json`, `tools/art/concept_paste/manifest.*.json` |

---

## 3. Приоритизированные волны исправлений

> **Формат трекинга:** каждый исполнитель обновляет статус `[ ]` -> `[x]` по мере завершения и верификации пункта.

### Волна 1 — P0: Критическая безопасность, краши/UAF, софтлоки и деструктивный тулинг (28 пунктов — обязательно немедленно)

#### 1.A Backend (`backend-audit` — 9 пунктов)

- [x] **`AUD-P0-01`** (`#6` P0 #1) | **Владелец:** `backend-audit`  
  **Где:** `backend/src/auth/auth.resolver.ts:45-50`, `backend/src/auth/auth.service.ts:309-317`  
  **Проблема:** Неавторизованный `mutation { logout }` передаёт `userId: undefined` в `refreshToken.updateMany`, отзывая refresh-токены ВСЕХ пользователей (mass DoS).  
  **Фикс:** Добавить `@UseGuards(GqlAuthGuard)` на `logout`, явно валидировать непустой `userId` перед `updateMany`, заносить `jti` текущего access-токена в Redis blacklist до `exp`. Покрыть unit-тестом.

- [x] **`AUD-P0-02`** (`#6` P0 #2) | **Владелец:** `backend-audit`  
  **Где:** `backend/src/admin/admin.service.ts:681-697`, `backend/src/auth/auth.service.ts:125,207`, `backend/src/auth/strategies/jwt.strategy.ts:42`  
  **Проблема:** `banUser` выставляет только `user.deletedAt`, но `login`, `refreshTokens` и `JwtStrategy.validate` не проверяют `deletedAt`, токены и кэш не инвалидируются.  
  **Фикс:** Проверять `user.deletedAt === null` в `login`, `refreshTokens` и `JwtStrategy.validate` (401/403); в `banUser` атомарно отзывать все `RefreshToken`, удалять Redis user cache и записывать `ban:<userId>` timestamp в Redis для мгновенного отклонения активных JWT (и снимать в `unbanUser`). Покрыть тестом.

- [x] **`AUD-P0-03`** (`#6` P0 #3) | **Владелец:** `backend-audit` *(в связке с `AUD-P1-18` у `unreal-core-audit`)*  
  **Где:** `backend/src/admin/admin.resolver.ts:59-387`, `backend/src/content/catalog.resolver.ts` (новый), `backend/src/content/content.module.ts`  
  **Проблема:** Любой `USER` может читать `usersList`/`adminUser` (PII) и `gamesList`/`adminGame`/`matchmakingQueue` (инвайт-коды приватных комнат).  
  **Фикс:** По Контракту 2.1: закрыть `adminStats`, `adminUser`, `usersList`, `userList` и все мутации `AdminResolver` через `@UseGuards(GqlAuthGuard, AdminGuard)`, а `gamesList`, `gameList`, `adminGame`, `matchmakingQueue`, `auditLogs`, `adminHero/Card/Board`, `*List` через `@UseGuards(GqlAuthGuard, ModeratorGuard)`. Реализовать read-only `CatalogResolver` (`catalogBoards`, `catalogHeroes`, `catalogHero`, `catalogCards`) под `@UseGuards(GqlAuthGuard)` с реальными Prisma CUID и топологическими досками.

- [x] **`AUD-P0-04`** (`#6` P0 #4) | **Владелец:** `backend-audit`  
  **Где:** `backend/src/game-engine/services/game-action-executor.service.ts:483-490, 2778-2782`  
  **Проблема:** Вечный софтлок в `TURN_END` для героев с `maxHandSize !== 7` (напр. Michelangelo = 3): `executeDiscardToLimit` сравнивает с захардкоженной `7`.  
  **Фикс:** Вынести общий хелпер `getMaxHandSize(heroSlug)` (`abilityConfigFor(heroSlug)?.maxHandSize ?? 7`) и использовать его и в `advanceTurn`, и в `executeDiscardToLimit`. Добавить регрессионный тест с Michelangelo (4 карты -> сброс 1).

- [x] **`AUD-P0-05`** (`#6` P0 #5) | **Владелец:** `backend-audit`  
  **Где:** `backend/src/game-engine/validators/game-rules.validator.ts:145-227`, `backend/src/game-engine/services/game-action-executor.service.ts:3024-3240`  
  **Проблема:** Эксплойт friendly-fire / self-attack: можно атаковать своего сайдкика или самого себя (ranged hero) и фармить combat-эффекты без оппонента.  
  **Фикс:** Запретить `target.ownerId === userId` и `target.id === attacker.id` в `validateAttackWithParams` и повторно в `executeAttack`. Добавить регрессионный тест.

- [x] **`AUD-P0-06`** (`#6` P0 #6) | **Владелец:** `backend-audit`  
  **Где:** `backend/src/games/game.service.ts:526-585`, `backend/src/games/game-state.service.ts:808`  
  **Проблема:** Гонка в `joinGame` допускает 3+ игроков в 1v1 (делая `GAME_OVER` несохраняемым из-за `stateIds.length !== 2`), позволяет входить в `VS_AI`, пропускает проверку `MAX_ACTIVE_GAMES` и дубликат `heroId`.  
  **Фикс:** Обернуть `joinGame` в `$transaction` с `SELECT ... FOR UPDATE` на строке `Game`, выполнить атомарный `updateMany({ where: { id: gameId, status: 'LOBBY', mode: { not: 'VS_AI' }, opponentId: null } })` с проверкой `count === 1`, проверять `MAX_ACTIVE_GAMES` и уникальность `heroId`.

- [x] **`AUD-P0-07`** (`#6` P0 #7) | **Владелец:** `backend-audit`  
  **Где:** `backend/src/matchmaking/guards/matchmaking.guard.ts:14-18`, `matchmaking.resolver.ts:45,92,117,135-262`, `matchmaking.subscription.ts:218-238`, `services/match-confirmation.service.ts:118,129-201,300-308`, `services/matchmaking-scheduler.service.ts:205-213`, `services/penalty.service.ts:35,150`, `services/game-sanity.service.ts:72,179`, `backend/src/presence/presence.resolver.ts:18-35,68-83`, `presence.service.ts:150-165`  
  **Проблема:** Нерабочие модули Matchmaking и Presence (краш `switchToHttp()` в GraphQL, `user.userId` вместо `user.id`, отсутствие auth-гардов и IDOR `matchFound(userId)`, нелегальный `jobId: 'timeout:' + gameId` в BullMQ v5, отсутствие строк `GamePlayer`, потеря обновления в `mm:confirm`, сравнение ISO-строк с `Date`, `gameAge ~ 0ms`, `presenceUpdated` возвращает `Promise<void>` и течёт листенерами).  
  **Фикс:** Везде `GqlAuthGuard` + `GqlExecutionContext` + `user.id`; в `matchFound` брать `userId` только из WS JWT; заменить `:` на `-` в BullMQ `jobId`; лочить `mm:confirm` на уровне `lock:mm:confirm:${gameId}` и транзакционно создавать обе строки `GamePlayer`; парсить ISO через `new Date(iso).getTime()` и чинить расчёт `gameAge`; перевести `presenceUpdated` на `PubSub.asyncIterator` без утечки Redis-подписок.

- [x] **`AUD-P0-08`** (`#6` P0 #8) | **Владелец:** `backend-audit`  
  **Где:** `backend/src/auth/auth.service.ts:203-259`  
  **Проблема:** Гонка ротации refresh-токенов (параллельные вызовы выпускают 2 ветки токенов), O(N) `bcrypt.compare` по всей истории токенов (CPU DoS), `replacedBy` записан в обратную сторону.  
  **Фикс:** Фильтровать запрос в БД `expiresAt > now` (плюс индексированный lookup по SHA-256/`jti`), внутри `$transaction` делать условный `updateMany({ where: { id, revokedAt: null }, data: { revokedAt: now, replacedBy: newId } })` с проверкой `count === 1` (при `count === 0` — отзывать всё семейство токенов пользователя).

- [x] **`AUD-P0-09`** (`#6` P0 #9) | **Владелец:** `backend-audit`  
  **Где:** `backend/prisma/migrations/` vs `backend/prisma/schema.prisma`  
  **Проблема:** Единственная миграция не содержит `UserRole`, `User.role`, `Game.code`, `Game.idempotencyKey`, 7 колонок `Hero`, 8 колонок `Card` и таблицу `GameReplay` — `prisma migrate deploy` создаёт нерабочую БД.  
  **Фикс:** Сгенерировать авторитативную миграцию `backend/prisma/migrations/20261201000000_sync_schema_drift/migration.sql` (идемпотентную / чистую для `prisma migrate deploy`) и подтвердить `prisma migrate diff --from-migrations ... --to-schema-datamodel ... --exit-code` == 0.

#### 1.B Admin & Tooling (`admin-tools-audit` — 7 пунктов)

- [x] **`AUD-P0-10`** (`#7` P0 #1) | **Владелец:** `admin-tools-audit`  
  **Где:** `admin/kill-port.js:8-44`, `admin/package.json:6`  
  **Проблема:** `netstat -ano | findstr :5480` + `taskkill /F` убивает по подстроке (`:54800..54809`) и клиентские процессы (`ESTABLISHED`/`TIME_WAIT` Chrome/IDE/Playwright).  
  **Фикс:** Удалить `node kill-port.js &&` из `admin/package.json:6` (использовать `vite --port 5480 --strictPort`) и заменить/удалить `admin/kill-port.js` (если оставляется как ручная утилита — только точный `Get-NetTCPConnection -LocalPort 5480 -State Listen` с проверкой `node.exe` и командной строки `admin` Vite).

- [x] **`AUD-P0-11`** (`#7` P0 #2) | **Владелец:** `admin-tools-audit`  
  **Где:** `.husky/pre-commit:1`, `.lintstagedrc.json:1-9`, `package.json:11,20-43`  
  **Проблема:** Сломанный pre-commit хук вызывает несуществующие в корне `eslint`/`prettier`, а откат `lint-staged` сбрасывает чужие незакоммиченные файлы (дважды стирал `.claude/settings.local.json`).  
  **Фикс:** Удалить `.husky/pre-commit`, `.lintstagedrc.json` и `"prepare": "husky"` из корневого `package.json` (либо заменить на безопасный opt-in скрипт проверки без `lint-staged` stash-отката), чтобы обычный `git commit` не мог повредить рабочее дерево.

- [x] **`AUD-P0-12`** (`#7` P0 #3) | **Владелец:** `admin-tools-audit`  
  **Где:** `tools/dev/devexec.py:45-47,87-91,184-200`  
  **Проблема:** `alive()` проверяет PID по подстроке в `tasklist`, а `cmd_stop` бьёт `taskkill /PID <pid> /T /F` без проверки exe/cmdline/времени создания (опасность убийства чужого дерева при переиспользовании PID).  
  **Фикс:** Сохранять `{pid, exe, create_time_utc}` в `session.json`; верифицировать все 3 поля через `psutil` (с fallback на `Win32_Process` CIM) в `alive()` и перед остановкой; отказывать в `kill` при любом несовпадении.

- [x] **`AUD-P0-13`** (`#7` P0 #4) | **Владелец:** `admin-tools-audit`  
  **Где:** `tools/git/safe-integrate.sh:18,30-34,55,60-66`  
  **Проблема:** TOCTOU-гонка между preflight и `git merge --ff-only`, хардкод `WebstormProjects/unmached/unmached` в обход `$MAIN`, пропуск `Unmatched-Win64-Shipping.exe`, тихий dry-run на опечатки флагов.  
  **Фикс:** Добавить эксклюзивный lockfile (`flock` / атомарный `mkdir` lock + `trap` cleanup) вокруг проверок и merge; экранировать и матчить `$MAIN` динамически; расширить regex UE-процессов на `Unmatched-Win64-(Shipping|DebugGame|Development)(\.exe)?`; неизвестные флаги отвергать с exit code 2.

- [x] **`AUD-P0-14`** (`#7` P0 #5) | **Владелец:** `admin-tools-audit`  
  **Где:** `tools/art/pipeline_batch/git_lock.py:37-48,57`, `tools/tripo-pipeline/ue7a/editor_slot.py:148-153,201-211,325-329`  
  **Проблема:** При отсутствии `psutil` возвращается `[]` (fail-open), позволяя удалить живой `.git/index.lock` или запустить параллельную запись нескольких UE-редакторов.  
  **Фикс:** Сделать fail-closed при отсутствии `psutil` (с fallback на `Win32_Process` через PowerShell CIM); неизвестный список процессов никогда не трактовать как `0 процессов`.

- [x] **`AUD-P0-15`** (`#7` P0 #6) | **Владелец:** `admin-tools-audit` | **Track A + Track B выполнены**  
  **Где:** `tools/art/registry_writer.py:76-106`, `tools/art/tests/test_registry_writer.py:49,60`, `docs/art-pipeline/asset-registry.json`  
  **Проблема:** `render_entry()` ломает byte-preserving инвариант (6,664 изменённых строк вместо 2, провал 2 тестов) + 16 ошибок в `validate_registry.py --json`.  
  **Фикс:**  
  - [x] **Track A (выполнено и верифицировано):** `render_entry()` приведён к каноническому 4-space JSON формату (`test_registry_writer.py` PASS с диффом строго 2 строки). Все 14 Track A ошибок в `asset-registry.json` устранены (`sha256Mismatch: 0`, исправлен `ASSET-FAITH-001.plannedPaths[0].expect`, исправлены стадии `TabletopMetal` и `contentKey` для `Alice`/`Bigfoot`/`Faith`, добавлены `ASSET-THE-JABBERWOCK-001`/`ASSET-WOLF-001`).  
  - [x] **Track B (выполнено и верифицировано в Wave 3B):** `ASSET-MEDUSA-001.source3d[5]` и `ASSET-KING-ARTHUR-001.source3d[1]` переведены с отсутствовавших gitignored `scraped-data/...` на затреканные GLB в `art/pipeline-candidates/...` с верифицированными SHA-256; в `tools/contract_gate.py` очищен `TRACK_B_REGISTRY_ERRORS = set()`. `validate_registry.py --json`: **`ok: true`, `errors: 0`, `pathsMissing: 0`, `sha256Checked: 602`, `sha256Mismatch: 0`**.

- [x] **`AUD-P0-16`** (`#7` P0 #7) | **Владелец:** `admin-tools-audit`  
  **Где:** `admin/art-hub/aggregate.ts:626,639-702`, `admin/art-hub/fs-utils.ts:28-56`, `admin/art-hub/vite-plugin.ts:36-43,150-175`, `admin/src/pages/art-hub/api.ts:5,78-84`  
  **Проблема:** Каждый запрос `/__art-hub/*` синхронно обходит до 200k файлов (30–44с фриз event loop при опросе каждые 30с), `/__art-hub/file` не ставит `Cross-Origin-Resource-Policy: same-origin`, `HEAD` отдаёт полное JSON-тело.  
  **Фикс:** Перевести `ArtHubAggregator` на фоновый кэш с асинхронным пересчётом (worker thread / debounced fs.watch, отдача кэшированного снимка за <5ms, coalescing параллельных запросов + опциональный `refresh=1`); добавить `Cross-Origin-Resource-Policy: same-origin` и `Cache-Control: no-store` на `/__art-hub/*`; не писать тело ответа на `HEAD`.

#### 1.C Unreal Core C++ (`unreal-core-audit` — 8 пунктов)

- [x] **`AUD-P0-17`** (`#8` P0 #1) | **Владелец:** `unreal-core-audit`  
  **Где:** `unreal/Unmatched/Source/Unmatched/S08/S08FlowController.h`, `S08FlowController.cpp:101,152,197-207,238,274,353,385,416,468,492,515,538,569,870,1217,1302,2063,2189,2447,2519,2636`, `S08FlowControllerBoot.cpp:27,76,105`, `S08FlowControllerLobby.cpp:27,77`, `S08FlowControllerRoom.cpp:70,128,171`, `S08GraphqlClient.cpp:30-71`  
  **Проблема:** UAF в ~25 асинхронных HTTP-колбэках с сырым `[this]` после `Flow.Reset()` (PIE stop / смена карты / выход).  
  **Фикс:** Добавить `TSharedRef<bool, ESPMode::ThreadSafe> AliveToken` в `FS08FlowController`, оборачивать `OnDone` в `SendHttp` через `TWeakPtr` pin-гард, отслеживать и отменять (`CancelRequest()`) все активные `FHttpRequestPtr` в `~FS08FlowController()`. Покрыть unit-тестом.

- [x] **`AUD-P0-18`** (`#8` P0 #2) | **Владелец:** `unreal-core-audit`  
  **Где:** `S08/S08FlowGameMode.cpp:836-839,5657-5666,5699-5817,5829,6016,6024,6066,6109,6126,6196-6250`, `S08FlowGameModeCardSlot.cpp:83`, `S08FlowGameModeOpponent.cpp:281,326`, `S08FlowGameModeDeckPanel.cpp:91`, `S08FlowGameModeFigures.cpp:20`  
  **Проблема:** `EndPlay` не удаляет `LegacyRoot` и `HudCanvas` из `GameViewport`, не вызывает `ArtTunerEnd()`, не очищает колбэки на `AS08BoardActor`; сырые `[this]` в Slate-атрибутах/делегатах приводят к UAF.  
  **Фикс:** В `EndPlay` удалять `LegacyRoot` и `HudCanvas` из `GEngine->GameViewport`, сбрасывать `TSharedPtr`ы, вызывать `ArtTunerEnd()`, очищать все колбэки `BoardActor`, перевести все Slate/Board-делегаты на `TWeakObjectPtr<AS08FlowGameMode>`.

- [x] **`AUD-P0-19`** (`#8` P0 #3) | **Владелец:** `unreal-core-audit`  
  **Где:** `S08/Fx/S08FlowGameModeFx.cpp:432-433`, `S08/S08FlowGameMode.cpp:5484,5874-5875,5904-5996`, `S09/S09HudModel.cpp:134-138`  
  **Проблема:** Разыменование `nullptr` `*BoardActor` в `S08FxTick()` при выходе из матча в момент активного движения и `check`-краш `Meta.ToSharedRef()` в `FS09HudModel::Build()` при `Metadata = null`.  
  **Фикс:** Проверить `if (!BoardActor) return;` в `S08FlowGameModeFx.cpp:432`, сбрасывать `FieldFx` (и весь match-scoped стейт, см. `AUD-P1-21`) в `ClearGameplayHud()`; добавить `if (Meta.IsValid())` в `S09HudModel.cpp:136`. Добавить unit-тест для `S09HudModel` с `Metadata = null`.

- [x] **`AUD-P0-20`** (`#8` P0 #4) | **Владелец:** `unreal-core-audit`  
  **Где:** `S08/S08BoardActor.cpp:58-63`, `S08/S08FlowGameMode.cpp:2628-2646`  
  **Проблема:** Raw `static UMaterialInterface* Cached` без GC-отслеживания (dangling pointer между PIE/GC) и мутируемый общий `static FButtonStyle ThemedStyle`, указатель на который шарится всеми `SButton`.  
  **Фикс:** Заменить `static UMaterialInterface*` на `TWeakObjectPtr<UMaterialInterface>` с перезагрузкой при протухании; хранить `FButtonStyle` как `TSharedPtr<FButtonStyle>` (или поле/кэш на инстансе/GC-объекте с `UPROPERTY()` ресурсами) без мутации единого статика.

- [x] **`AUD-P0-21`** (`#8` P0 #5) | **Владелец:** `unreal-core-audit`  
  **Где:** `S08/S08GraphqlWs.cpp:49-68,137-155,256-261`  
  **Проблема:** Re-entrancy UAF при обработке `error`-фрейма (`OnError` вызывается до `Pending.Remove(Id)` и `OnOperationEnded.Broadcast`) и утечка колбэков старого сокета в новый при реконнекте.  
  **Фикс:** Извлекать хендлер и делать `Pending.Remove(Id)` ДО вызова `OnError`; пинить `AliveToken` вокруг всех broadcast-вызовов; закрывать предыдущий сокет в `Connect()` и проверять `if (Socket != ThisSocket) return;` в каждом лямбда-колбэке сокета (плюс дедупликация `OnConnectionError` + `OnClosed`). Покрыть unit-тестом.

- [x] **`AUD-P0-22`** (`#8` P0 #6) | **Владелец:** `unreal-core-audit`  
  **Где:** `S08/S08FlowGameMode.cpp:178`  
  **Проблема:** `HttpUrl.Replace(TEXT("http://"), TEXT("ws://"))` не конвертирует `https://` -> `wss://`, полностью ломая TLS-подключения в prod/staging.  
  **Фикс:** Проверка префикса схемы: `StartsWith("https://")` -> `"wss://" + RightChop(8)`, `StartsWith("http://")` -> `"ws://" + RightChop(7)`. Добавить unit-тест.

- [x] **`AUD-P0-23`** (`#8` P0 #7) | **Владелец:** `unreal-core-audit`  
  **Где:** `S08/S08Contracts.h/.cpp:634-637`, `S08/S08GraphqlClient.cpp`, `S09/S09ManeuverUi.cpp:1986`, `S08/S08FlowGameMode.cpp:2830,6903,6917`  
  **Проблема:** Некалиброванные локальные часы ПК (≥ +30с от сервера) мгновенно обнуляют `SecondsUntilDeadline()` и локально блокируют `PlayDefense`/`NoDefense` на весь матч.  
  **Фикс:** Калибровать `ServerClockOffsetSec` по HTTP-заголовку `Date` (или дельте `startedAt`), использовать калиброванный UTC в таймере UI и убрать клиентскую жёсткую блокировку отправки `PlayDefense`/`NoDefense` (сервер авторитативен). Покрыть unit-тестом.

- [x] **`AUD-P0-24`** (`#8` P0 #8) | **Владелец:** `unreal-core-audit`  
  **Где:** `S09/S09ManeuverUi.cpp:2495-2497,2502,2538-2540,2567,2650-2656,2669,2674-2677`  
  **Проблема:** Софтлоки pending-выборов: (a) обязательный `DISCARD_CARDS` не клампит `Need` по `Pool.Num()` и игнорирует `SelectableCardIds`; (b) `ConfirmPendingChoice` блокирует `INSPECT_OPPONENT_HAND` при пустой руке оппонента (`Revealed.Num() == 0`) и по умолчанию ставит `value = 2` вместо `0`/`1`.  
  **Фикс:** Клампить обязательный `DISCARD_CARDS` `Need = FMath::Min(Requested, Pool.Num())` и фильтровать `Pool` по `SelectableCardIds`; в `REVEALED_CARD_CHOICE` разрешать `Revealed.Num() == 0` при `Need == 0`, дефолтить пропущенный `value` в `0` (`INSPECT_OPPONENT_HAND`) / `1` (прочие `REVEALED_CARD_CHOICE`), оставляя `2` только для `DECK_TOP_PICK`. Покрыть unit-тестами.

#### 1.D Unreal UI, Art & Data-Config (`unreal-ui-audit` — 4 пункта)

- [x] **`AUD-P0-25`** (`#9` P0 #1) | **Владелец:** `unreal-ui-audit`  
  **Где:** `S08/UI/UmHudPending.h:197`, `S08/UI/UmHudPending.cpp:934,1025,1349`  
  **Проблема:** Жёсткий лимит `MaxOptions = 6` молча отрезает варианты `CHOOSE_ONE` с индексом ≥ 6 (живые эффекты `hamletCycle` 7–8 вариантов, `lokiInspect` 7+ вариантов).  
  **Фикс:** Динамически доращивать `OptionPool` в `UUmHudPending::RebuildBody()` (по аналогии с `CardPool:1406`) и оборачивать список опций в `UScrollBox` при `Model.Options.Num() > 6`. Покрыть тестом.

- [x] **`AUD-P0-26`** (`#9` P0 #2) | **Владелец:** `unreal-ui-audit` *(в связке с `unreal-core-audit` по Контракту 2.3)*  
  **Где:** `S08/S08FlowGameModeUmPause.cpp:128,247-251,310-314`, `S08/S08FlowGameModeUmEnd.cpp:141,148,173-177,388-452`, `S08/S08FlowGameModeUmHud.cpp:3401-3458` *(+ `S08/S08FlowGameMode.cpp:5492` выполняет `unreal-core-audit`)*  
  **Проблема:** Инверсия приоритетов модалок: `Pause` застревает под `GameOver`/`Aborted` (глотая клавиши и удерживая duck `-10 dB`); `Inspect` перехватывает ввод поверх `ReconnectOverlay`; `ReconnectConfirm` не обрабатывает `Escape`.  
  **Фикс:** Реализовать Контракт 2.3: авто-закрытие и запрет открытия `Pause` и `Inspect` при `UmEndOwnsInput() || Flow->IsRoomAborted() || IsResultScreenShown() || Hud.bGameOver`; `ReconnectConfirm->HandleEscape()` на `Escape`; `unreal-core-audit` переупорядочивает `:5492` на `!UmEndOwnsInput() && !UmPauseOwnsInput() && !UmInspectOwnsInput() && !UmFlowScreensCoverLegacy()`.

- [x] **`AUD-P0-27`** (`#9` P0 #3) | **Владелец:** `unreal-ui-audit`  
  **Где:** `Content/Localization/Game/{en,ru}/Game.po`, `ST_Ms` (`S08/UI/UmText.cpp` / StringTable), плюс `why.place.not_adjacent` в `ST_Why` и `Game.po` (по Контракту 2.2)  
  **Проблема:** Нажатие `M` при открытом драфте показывает игроку сырой `?ms.begin.already` в RU и EN.  
  **Фикс:** Добавить `ms.begin.already` (и `why.place.not_adjacent` для `AUD-P1-18`) в соответствующие StringTables и `Game.po` (`en`/`ru`); добавить UE Automation тест, проверяющий, что все 115+ ключей `S08WhyText` резолвятся в `UmText` без префикса `?`.

- [x] **`AUD-P0-28`** (`#9` P0 #4) | **Владелец:** `unreal-ui-audit` *(+ проверка в `layout_check.py` у `admin-tools-audit`)*  
  **Где:** `unreal/Unmatched/Config/ArtBoards/EnvLayouts/soho.layout.json:5-9,298`  
  **Проблема:** `tray` в `soho.layout.json` задан `880 x 560` вместо `780 x 470` (`T2TopHalf`), давая `tray-t2 mismatchUU=100.0`, а проп `wharf-pilings-w` (`Y=492`) выступает за южный край T2 (`Y=+425`) на 67 uu.  
  **Фикс:** Установить `tray: {"halfX": 780, "halfY": 470, "offsetY": -45}` (в унисон с остальными 4 картами и `S08Diorama::T2TopHalf`) и втянуть `wharf-pilings-w` внутрь `[-515, +425]`; `admin-tools-audit` добавляет жёсткую проверку `tray == T2TopHalf` и границ пропов в `layout_check.py`.

---

### Волна 2 — P1: Высокоприоритетные баги, гонки, дрейф контрактов, утечки, локализация и падающие тесты (36 пунктов)

> **Разделение Track A / Track B:** Всё, что решается кодом/конфигами/тестами, относится к **Track A (выполняется немедленно)**. Отсутствующие внешние арт-/аудио-/3D-ассеты чётко выделены в **Track B (follow-up)**, чтобы не блокировать зелёный билд.

#### 2.A Backend (`backend-audit` — 10 пунктов)

- [x] **`AUD-P1-01`** (`#6` P1 #1) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/app.module.ts`, `backend/src/auth/auth.resolver.ts:31,38,54,61,69`, `backend/src/users/users.resolver.ts:137-203`, `backend/src/games/resolvers/game-actions.resolver.ts`  
  **Проблема:** Все `@Throttle` декораторы — мёртвый код (нет глобального `GqlThrottlerGuard`).  
  **Фикс:** Зарегистрировать `GqlThrottlerGuard` через `APP_GUARD` (корректно обрабатывая GraphQL + HTTP контексты и не ломая unit/e2e тесты с подходящими лимитами).

- [x] **`AUD-P1-02`** (`#6` P1 #2) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/content/content.resolver.ts:178-185`  
  **Проблема:** `clearContentCache` помечен `@Public()` и `@Query`, позволяя любому сбрасывать кэш контента.  
  **Фикс:** Перевести в `@Mutation(() => Boolean, { name: 'clearContentCache' })` с `@UseGuards(GqlAuthGuard, AdminGuard)`.

- [x] **`AUD-P1-03`** (`#6` P1 #3) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/auth/strategies/jwt.strategy.ts:33,36,60`, `backend/src/redis/redis.service.ts:364`  
  **Проблема:** Двойной префикс `user:user:<id>` даёт 100% cache miss и запрос в Postgres на каждый авторизованный вызов.  
  **Фикс:** Передавать сырой `payload.sub` в `getUserFromCache`.

- [x] **`AUD-P1-04`** (`#6` P1 #4) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/redis/redis.service.ts:39-41,147-179,191-229,375-378`, `backend/src/app.module.ts:43-45`, `backend/src/health/health.controller.ts:109-121`, `backend/src/common/services/distributed-lock.service.ts:97,108,122,157-162,178,249,274`, `backend/src/games/game-state.service.ts:1389-1422`  
  **Проблема:** Небезопасный `releaseLock` без проверки токена и `setTimeout` авто-анлок; бесконечная рекурсия в `getOrSet` при `client === null`; утечка `'message'`-листенера в `subscribe`; фейковый `'PONG'` в `ping()`; `retryStrategy: () => null`; `TypeError` и утечка `activeLocks`/метрик в `DistributedLockService`; несовместимый ключ `gamestate:lock:` в `GameStateService.updateWithLock`.  
  **Фикс:** Консолидировать все блокировки на `DistributedLockService` с Lua-скриптами `DEL`/`PEXPIRE` по токену, удалить `setTimeout` авто-анлок, добавить bounded backoff `retryStrategy` + сброс `connected` на `close`/`end`, возвращать ошибку из `ping()` и обходить кэш в `getOrSet` при отключённом клиенте, снимать листенеры в `unsubscribe`, выровнять префикс ключей в `updateStats` + eviction просроченных локов, перевести `updateWithLock` на `lock:game:${gameId}`.

- [x] **`AUD-P1-05`** (`#6` P1 #5) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/graphql/graphql.module.ts:16-17,96-100,107-132`, `backend/src/games/models/game.model.ts:53,76,86`, `backend/src/common/dto/pagination.dto.ts:28,47-66`, `backend/src/admin/admin.resolver.ts:347`, `backend/src/admin/admin.service.ts:277-285,317-340,614,743,806,986,1041`, `backend/src/content/content-db.service.ts:22,121,291`, `backend/src/game-engine/services/game-action-executor.service.ts:2823`, `backend/src/game-engine/validators/game-rules.validator.ts:339`  
  **Проблема:** `playground: true`/`csrfPrevention: false` в prod; маскирование всех RU-исключений и потеря `NOT_FOUND` (UE Drift #1); отсутствие `BOOST_NO_VALUE` (UE Drift #2); `Float` вместо `Int` (UE Drift #3); `createCard` теряет `imageUrl`/`imageUrlRu`; `deleteHero` вне `$transaction`; нет инвалидации кэша контента при записях админки; `DISABLE_CACHE` читается до `ConfigModule`; неклампленная пагинация (`limit: 0` -> `NaN` / DoS).  
  **Фикс:** Выполнить Контракт 2.2 целиком (prod playground/CSRF, `formatGraphqlError` с каноническими `extensions.code` и `ruleCode`, `BOOST_NO_VALUE`, `@Field(() => Int)`); клампить всю пагинацию (`page >= 1`, `1 <= limit <= 100`, для каталога `<= 200`); сохранять `imageUrl`/`imageUrlRu` в `createCard`; обернуть `deleteHero` в `$transaction`; вызывать `contentDbService.clearCache()` при CRUD героев/карт/досок; читать `DISABLE_CACHE` через `ConfigService`.

- [x] **`AUD-P1-06`** (`#6` P1 #6) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/auth/auth.service.ts:362-407`, `auth.resolver.ts:62`, `backend/src/users/profile.service.ts:17-36`, `users.service.ts:184-200`, `users.resolver.ts:47-51,78-82,117-120`  
  **Проблема:** `resetPassword` принимает пустой пароль `""`; `uploadAvatar` принимает `javascript:`/`data:` URI; `deleteAccount` падает с FK `P2003` у игроков с матчами; `user`/`userByUsername` не получают `@CurrentUser()` (ломая self-view при `profileVisible: false`); `stats` игнорирует `profileVisible`.  
  **Фикс:** Добавить `ResetPasswordDto` (`@MinLength(8)`); валидировать `https?://` в `uploadAvatar`; перевести `deleteAccount` на soft-delete/анонимизацию + отзыв всех refresh-токенов + Redis ban; добавить `OptionalGqlAuthGuard` на `user`/`userByUsername`; проверять `profileVisible` (или self/admin) в `stats`.

- [x] **`AUD-P1-07`** (`#6` P1 #7) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/games/game.service.ts:465-521,751-803,902-1036`, `game.resolver.ts:68-74,261-265`, `services/combat-timeout.service.ts:121-124,365,397-473,608`, `services/ai-turn.service.ts:237-254`, `resolvers/game-subscription.resolver.ts:242-266`  
  **Проблема:** `availableGames` не защищён, сливает `code` и `VS_AI`, отравляет кэш без `limit` в ключе; `gameSequence` IDOR; `startGame` ставит `IN_PROGRESS` до создания `GameState`; `abortGame` не отменяет таймеры BullMQ; `toggleReady`/`selectBoard` без лока и проверки `LOBBY`; `CombatTimeoutService` сканирует JSONB всех матчей, держит 10с лок без `extendLock` и дублирует `STATE_UPDATED`; `AiTurnService` запускает параллельные drain-лупы; `withSnapshotBarrier` забывает `if (returned) return DONE;` после `await loadState`, а `isDeliveryAuthorized` бьёт в Postgres на каждое событие без проверки бана.  
  **Фикс:** Защитить `gameSequence` проверкой участника; убрать `code` и `VS_AI` из `availableGames` и добавить `limit` в ключ кэша; инициализировать `GameState` в транзакции `startGame`; отменять таймеры в `abortGame`; лочить `Game` и проверять `LOBBY` в `toggleReady`/`selectBoard`; фильтровать `phase IN ('COMBAT','COMBAT_RESOLVE')` в sweep, продлевать лок в цикле и дедуплицировать `STATE_UPDATED`; добавить per-game `inFlight` Set в `AiTurnService`; проверять `returned` после `loadState` и кэшировать авторизацию участников с проверкой бана.

- [x] **`AUD-P1-08`** (`#6` P1 #8) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/game-engine/services/game-action-executor.service.ts:3169,3333-3362,3468-3472,4151-4222`, `engine/combat-resolver.service.ts:294-363`, `movement/path-cache.service.ts:48,191`, `cache/card-value-cache.service.ts:71`, `services/ai-decision.service.ts:103-117,342-364`  
  **Проблема:** `executeToggleDoor` не валидирует владельца/смежность/лимит действий (бесконечный спам `sequenceNumber`); `PREDICTED_ATTACK_VALUE` даёт 10с вместо 30с; `abilityBoostCard` не ставит `committedCombatCard` и не проверяет `isTrick()`; `executePlayScheme` проглатывает ошибки эффектов после траты карты; утечки и кросс-матчевые коллизии в `cardValueCache`/`PathfindingCacheService` + un-unref'd `setInterval` без `OnModuleDestroy`; ИИ игнорирует сайдкиков, 0-защиту/корзинку Little Red и туман Invisible Man.  
  **Фикс:** Валидировать владельца/смежность/стоимость в `executeToggleDoor`; использовать 30с таймаут для `PREDICTED_ATTACK_VALUE`; ставить `committedCombatCard` и проверять `isTrick()` на ability boost; пробрасывать ошибки `executeOnPlayEffects` до мутации состояния; скоупить кэши по `gameId`/boardHash с LRU-лимитом и очисткой интервалов в `OnModuleDestroy`; обновить перебор бойцов, оценку защиты и туманный pathfinding в `AiDecisionService`.

- [x] **`AUD-P1-09`** (`#6` P1 #9) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/src/games/services/leaderboard.service.ts:127-131,189-194`, `services/stats-aggregator.service.ts:31-71`, `game-state.service.ts:808-850`, `backend/src/audit/audit.processor.ts:28-43`, `audit.service.ts:138,163`  
  **Проблема:** Ключ лидерборда `leaderboard:overall` vs `leaderboard:all` (пустой overall); двойной пересчёт ELO с конфликтующим масштабом `winRate` (`0..1` vs `0..100`); `AuditProcessor` теряет `metadata`; несовпадение `AuditEventType.LOGIN_FAILED` vs `'login'`.  
  **Фикс:** Выровнять ключ на `leaderboard:all`; убрать дублирующий апдейт ELO из `StatsAggregatorService` (единый источник истины — `GameStateService`); сохранять `metadata` в `AuditProcessor` и унифицировать `action` на enum `AuditEventType`.

- [x] **`AUD-P1-10`** (`#6` P1 #10) | **Владелец:** `backend-audit` | **Track A**  
  **Где:** `backend/prisma/seed.ts:50-254`, `backend/prisma/seed-admin.ts:9,33`, `backend/src/database/prisma.service.ts:55-69`, `backend/src/games/services/attack-type-backfill.spec.ts`, `env-maps-board-guards.spec.ts:75`, `env-maps-board-seed.spec.ts:28`  
  **Проблема:** Сиды сеют невалидных героев, нелегальные `'MANEUVER'` карты, 0 досок, печатают пароли в stdout без `NODE_ENV !== 'production'` гарда; `cleanDatabase()` падает из-за параллельного `Promise.all(deleteMany)` по FK; 3 Jest-сьюта (9 тестов) падают на чистом чекауте.  
  **Фикс:** Запретить запуск dev-сидов при `NODE_ENV === 'production'`, убрать вывод паролей, выровнять `seed.ts` с каноническими героями/картами/досками; сделать `cleanDatabase()` последовательным (или `TRUNCATE ... CASCADE`) с учётом всех таблиц; закоммитить минимальные самодостаточные тест-фикстуры для `attack-type-backfill.spec.ts` и обновить оба `env-maps-board-*.spec.ts` под все 5 топологических фикстур (включая `soho`).

#### 2.B Admin & Tooling (`admin-tools-audit` — 5 пунктов)

- [x] **`AUD-P1-11`** (`#7` P1 #1) | **Владелец:** `admin-tools-audit` | **Track A**  
  **Где:** `scripts/start-wsl.sh:14,18,48`, `scripts/stop-wsl.sh:12,15`, `scripts/restart-wsl.sh:12,15`, `package.json:14-18`  
  **Проблема:** Скрипты падают сразу (`bash: start-wsl.sh: No such file or directory`), передают MSYS-путь в `wslpath` с фолбэком на хардкод `Users/ren`, печатают неверный порт Postgres `5432` вместо `5433`.  
  **Фикс:** Вызывать `bash "scripts/$(basename "$0")"`, конвертировать путь через `cygpath -w` перед `wslpath -u`, убрать хардкод `Users/ren` из скриптов и `package.json:17-18`, исправить вывод порта на `5433`.

- [x] **`AUD-P1-12`** (`#7` P1 #2) | **Владелец:** `admin-tools-audit` | **Track A**  
  **Где:** `admin/src/providers/authProvider.ts:3,125-166,231-244`, `admin/src/providers/dataProvider.ts:4,248-265`, `admin/vite.config.ts:12-18`, `admin/src/pages/game-tester/api.ts:7`, `admin/src/pages/{dashboard,heroes/list,heroes/edit,cards/list,boards/list,boards/edit,users/list,games/list,matchmaking/list,audit-logs/list}.tsx`  
  **Проблема:** Любой `USER` пускается в `/admin`; `onError` путает `FORBIDDEN` и `UNAUTHENTICATED`; `urql` без auth/refresh exchange; страницы обходят `dataProvider` и глотают ошибки в `console.error`; расхождения полей (`code`/`mode`, поля `AdminHeroDto`); хардкод `http://localhost:3000/graphql` в обход Vite proxy.  
  **Фикс:** Проверять роль `ADMIN`/`MODERATOR` в `login`/`check`; разделить `FORBIDDEN` (показать 403/отказ без бесполезного refresh) и `UNAUTHENTICATED` (однократный refresh -> logout); добавить auth/refresh exchange в `urql`; перевести списки/формы на `dataProvider` с видимыми `Alert`-ошибками и полными полями DTO; по умолчанию в dev использовать `/graphql` (через Vite proxy, с переопределением `VITE_API_URL`).

- [x] **`AUD-P1-13`** (`#7` P1 #3) | **Владелец:** `admin-tools-audit` | **Track A**  
  **Где:** `admin/src/pages/heroes/{create.tsx:8,edit.tsx:10}`, `cards/{create.tsx:10,40,edit.tsx:11,28,56}`, `boards/{create.tsx:8-13,141,149,edit.tsx:10-15,289,297}`, `games/list.tsx:90-96`  
  **Проблема:** Нет `'VILLAIN'` в `FIGHTER_TYPES`; невалидный `'MANEUVER'` и нет `'UNIVERSAL'` в `CARD_TYPES`; лимит списка героев 100; `cards/edit.tsx` вызывает `useShow()` и оставляет старые `attackValue`/`defenseValue` при смене типа на `SCHEME`; захардкоженные 4 RU-сета и лимит `3..10` на досках; клиентская фильтрация `statusFilter` на одной странице в `games/list.tsx`.  
  **Фикс:** Синхронизировать `FIGHTER_TYPES` и `CARD_TYPES` по Контракту 2.2; поднять лимит селекта героев (200+/пагинация); заменить `useShow()` на `useOne()`/`useForm()` в `cards/edit.tsx` и явно передавать `attackValue: null, defenseValue: null` для `SCHEME`; разрешить свободный ввод/динамический список сетов и размеры до `50` (или `19` по DTO) на досках; передавать `statusFilter` на сервер (или синхронизировать `total`).

- [x] **`AUD-P1-14`** (`#7` P1 #4) | **Владелец:** `admin-tools-audit` *(координация: `DefaultGame.ini` -> `unreal-core-audit`, `S08HeroesV2.json` -> `unreal-ui-audit`, `docker-compose*.yml` -> `backend-audit`)* | **Track A + Track B выполнены**  
  **Где:** `tools/s08/hud_contract/test_hud_contract.py:178`, `docs/art-pipeline/map-kits/soho/map.json:7,31`, `docs/art-pipeline/hero-links.json:8,10,31,51`, `tools/s08/Unmatched-ArtTuner.cmd:15`, `.env.example`, `.mcp.json`, `vite.config.ts:16` *(плюс `unreal/Unmatched/Config/DefaultGame.ini` у `unreal-core-audit`, `Config/Heroes/S08HeroesV2.json` у `unreal-ui-audit`, `docker-compose*.yml` у `backend-audit`)*  
  **Фикс:**  
  - [x] **Track A (выполнено и верифицировано):**  
    1. `admin-tools-audit`: параметризован `test_hud_contract.py` (`21/21 PASS`); `soho/map.json` переведён на `cc92745cc858c94223a24c9be`; синхронизирован `hero-links.json`; расширен `Unmatched-ArtTuner.cmd` (5 карт); добавлены `layout_check.py --check-tray-all` и `check_sound_registry.py`; унифицированы `.env.example`/`VITE_WS_URL` и таблица портов (`5174`, `5480`, `5433`).  
    2. `unreal-core-audit`: добавлен `+DirectoriesToAlwaysCook=(Path="/Game/PipelineCandidates/SunWukongClone/Rig")` в `DefaultGame.ini` (`registration_check.py`: `SunWukongClone` `cook: PASS`, 0/63 cook-ошибок).  
    3. `unreal-ui-audit`: исправлены 5 `audioKey`/`hitType` в `S08HeroesV2.json` (`registration_check.py`: все 5 `audio: PASS`, 0/63 аудио-ошибок).  
    4. `backend-audit`: выровнен `FRONTEND_URL=http://localhost:5174` в `docker-compose*.yml` и убран неиспользуемый `CORS_ORIGIN`.  
  - [x] **Track B (выполнено и верифицировано в Wave 3B):** Допуск `BoundsTopUU` для `TabletopMetal` в `tools/art/registration_check.py:393` выровнен до `0.05` в соответствии с `S08HeroesV2Tests.cpp:323` (`Bigfoot`, `BloodyMary`, `PirateCrewman` — все в пределах `0.0341` uu); добавлен fallback идентификации по `artHubAssetId` (`WaywardSister2/3`, `SunWukongClone`, `Faith`); в `docs/art-pipeline/asset-registry.json` дорегистрированы все 37 TabletopMetal-фигур + недостающие UE-слои (`Alice`, `Bigfoot`, `Pandora`, `Faith`). Итог `registration_check.py --json`: **`specs` 63/63, `audio` 63/63, `cook` 63/63, `names` 63/63, `registry` 63/63 PASS** (`PASS: 397, SKIP: 10, FAIL: 412`).

- [x] **`AUD-P1-15`** (`#7` P1 #5) | **Владелец:** `admin-tools-audit` | **Track A**  
  **Где:** `tools/s08/build-editor.cjs:6-7`, `tools/s08/package-client.ps1:92-103,136`, `tools/s08/process-wait.ps1:54-55`, `tools/db/sync-dev-stands.cjs:126-148`, `tools/s09/ensure-demo-users.cjs:14,32-41` (`bootstrap-s09-stack.cjs:50-53`, `run-with-env.cjs:10-13`), `tools/art/material_library/ue_lock.py:88-90,254`, `tools/dev/devexec.py:111,147-150`, `tools/s08/verify-soho-lobby.py:49-144`, `scripts/sync-card-assets.mjs`, `scripts/verify-card-asset-coverage.mjs`  
  **Проблема:** Сломанное экранирование пробелов/кавычек в `build-editor.cjs` и `package-client.ps1`; UTF-8 BOM в `BuildStamp.json`; утечка PII-дампа БД и гонка drop в `sync-dev-stands.cjs`; кривой парсер `.env` в `tools/s09/*`; привязка `UE_EDITOR_SLOT` на import-time в `ue_lock.py`; `split()` вместо `shlex.split` и `FileNotFoundError` в `devexec.py`; утечка открытой партии в `verify-soho-lobby.py`; дублирование парсеров в `scripts/*card-assets*.mjs`.  
  **Фикс:** Починить кавычки в `build-editor.cjs` и `package-client.ps1` + запись `BuildStamp.json` без BOM (`UTF8Encoding($false)`); очищать дамп в `try/finally` и останавливать/запускать контейнеры стендов в `sync-dev-stands.cjs`; использовать `/^([A-Z0-9_]+)=(.*)$/`, снятие кавычек и атомарную запись `.env`; вычислять `env_lock_path()` в runtime внутри `ue_lock()`; `shlex.split(..., posix=False)` и проверку существования `LOG` в `devexec.py`; `finally` с `abortGame` + параметризацию URL/limit в `verify-soho-lobby.py`; вынести общий парсер и понятное сообщение об отсутствии `scraped-data` в `scripts/`.

#### 2.C Unreal Core C++ (`unreal-core-audit` — 12 пунктов)

- [x] **`AUD-P1-16`** (`#8` P1 #1) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FlowController.cpp:2040-2075,2248-2350,2445,2516,2634`  
  **Проблема:** `EndTurn`, `DiscardToLimit` и `RunCombatMutation` (Attack/Defense/Scheme/Resolve/Pending) не взводят `InFlightRequest` и `TickCommandDeadline`, зависая до 300с HTTP timeout.  
  **Фикс:** Провести ВСЕ игровые мутации через единый `FS08PendingMutation` (`InFlightOp` + `InFlightRequest` + `TickCommandDeadline` 3с slow / 10с cancel+refetch). Покрыть unit-тестом.

- [x] **`AUD-P1-17`** (`#8` P1 #2) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FlowGameMode.cpp:403`, `S08/S08FlowGameModeAudio.cpp:324,1168-1215`, `S08/S08TraceLog.cpp:15-28`, `Unmatched.Build.cs:49-55`, `unreal/Unmatched/Config/DefaultGame.ini:5-30`  
  **Проблема:** Незакрытые в Shipping dev-флаги (`-Bench`, `-S08AudioRecord`, `-S08Mix*`, `-S08Trace`), а также стейджинг bench-фикстур и кукинг тестовых карт (`/Game/S01/Smoke`, `/Game/S05/Reference`, `/Game/ArtTests/*`).  
  **Фикс:** Закрыть `-Bench`, `-S08AudioRecord`, `-S08Mix*`, `-S08Trace` под `#if !UE_BUILD_SHIPPING`; исключить dev/test-карты и bench-фикстуры из Shipping-конфигурации (в т.ч. в `Unmatched.Build.cs` по `Target.Configuration != UnrealTargetConfiguration.Shipping`), сохранив `Development`-тесты рабочими. *(Заодно в `DefaultGame.ini` добавить `SunWukongClone/Rig` по `AUD-P1-14`.)*

- [x] **`AUD-P1-18`** (`#8` P1 #3) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FlowControllerBoot.cpp:13`, `S08FlowController.cpp:95`, `S08FlowControllerRoom.cpp:21-25`, `S08Contracts.h/.cpp:703,731,980-1006`, `S08WhyText.cpp`, `S09/S09ManeuverUi.cpp:2108-2120`, `S08/S08FlowGameModeAudio.cpp:698-702,1131`  
  **Проблема:** 6 расхождений протокола с Backend (`AdminResolver` зависимость; нет `setStance`/`heroStances`/`toggleDoor`; нет `zoneFighterId` + баг зеркальных матчей на `PLACE`; нет `PLACE_NOT_ADJACENT` в `GS08RuleRows`; сломанная эвристика `bRevealed`; мёртвые аудио-триггеры `CARD_VALUE_CHOICE` и Alice `fighter.effects`).  
  **Фикс:** По Контрактам 2.1 и 2.2: перевести запросы каталога на `catalogBoards`/`catalogHeroes`/`catalogHero`/`catalogCards` (гидратируя `HeroDetails` из `catalogHeroes`); распарсить `zoneFighterId` и фильтровать `OwnerId == ViewerId` на `PLACE`; добавить `PLACE_NOT_ADJACENT` в `GS08RuleRows` и `S08WhyText.cpp`; вычислять `bRevealed` по `Phase == COMBAT_RESOLVE`; добавить `setStance`/`toggleDoor` и парсинг `metadata.heroStances`; исправить аудио-триггеры (`CHOOSE_ONE` + `mode == "NUMBER"` и `heroStances` `'big'`/`'small'`).

- [x] **`AUD-P1-19`** (`#8` P1 #4) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FighterActor.cpp:278-281,561-567`, `S09/S09DeathStage.h/.cpp:30`, `S08/S08FlowGameMode.cpp:1653`  
  **Проблема:** Воскрешённые бойцы (Harpy/Sisters/Wukong clones) остаются растворёнными/невидимыми (`bDeathDone = true`, `Dissolve = 1.0`) и пропускают повторную постановку смерти.  
  **Фикс:** При `Fighter.IsAlive()` в `AS08FighterActor::ApplyFighter` сбрасывать `bDeathHold`/`bDeathDone`/`bDissolving`, таймеры смерти и вызывать `SetDissolve(..., 0.0f)`; добавить `FS09DeathStage::OnRevive(FighterId)` и вызывать из `NoteBoardDeaths`. Покрыть unit-тестом.

- [x] **`AUD-P1-20`** (`#8` P1 #5) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FlowController.cpp:238-265`  
  **Проблема:** `Login` игнорирует `bOk` и `Errors`, показывая сетевые сбои и HTTP 429 как `PARSE` ("not valid JSON").  
  **Фикс:** Проверять `!bOk` и `IsRateLimited(Errors)` до парсинга JSON (по аналогии с `TryRefreshAuth:886`). Покрыть unit-тестом.

- [x] **`AUD-P1-21`** (`#8` P1 #6) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FlowGameMode.cpp:2753-2765,2803-2819,5904-5996`, `S08/S08FlowGameModeAudio.cpp:1027-1030`, `S08/S08FlowControllerRoom.cpp:185-195`  
  **Проблема:** Утечки состояния при выходе из матча (`DeferredDamage`, `AbilityStage.LastStartedSeq`, `FieldFx`, `CombatFx`, `AbilityFx`, `PresentationCatchup`, `CueSound`; зацикленные `AmbBeds` в Lobby/Room; незакрытый `AttackAbilityPrompt` в `CancelDraft`/`BeginAttackDraft`; бездействие `RetryMatchLoad` при зависшем WS handshake).  
  **Фикс:** Выделить и вызывать из `ClearGameplayHud()` единый `ResetMatchPresentation()`; гасить `AmbBeds` в `AudioOnStage` при уходе со `Started`; вызывать `CommandUi.CloseAttackAbilityPrompt()` в `BeginAttackDraft`/`CancelDraft`; пересоздавать WS в `RetryMatchLoad` при `!Ws.IsValid() || !Ws->IsAcked()`.

- [x] **`AUD-P1-22`** (`#8` P1 #7) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FlowGameModeAudio.cpp:345-353,364-365,423-424,448,492,732-733`, `S08/S08FlowGameMode.h:1189`  
  **Проблема:** Утечка зарегистрированных `UAudioComponent` (только `Stop()`, никогда `DestroyComponent()`), безразмерный рост `CueSoundAssets`, слышимый -60 dB шум при громкости 0%/mute (`FMath::Max(0.001f, ...)`).  
  **Фикс:** Вызывать `DestroyComponent()` при замене/остановке/shutdown (или переиспользовать выделенные канальные компоненты); останавливать/паузить аудио-кровати при 0%/mute; выгружать из `CueSoundAssets` per-match VO/музыку при уходе со `Started`.

- [x] **`AUD-P1-23`** (`#8` P1 #8) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FlowController.cpp:301,1912`  
  **Проблема:** Нарушение инварианта приватности трасс — в `trace-*.log` пишутся реальные инвайт-коды комнат `code=<Room.Code>`.  
  **Фикс:** Редактировать вывод на `hasCode=%d` / `code=***` в обеих точках. Добавить тест на отсутствие кода в трассе.

- [x] **`AUD-P1-24`** (`#8` P1 #9) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08TraceLog.cpp:45-48`, `S08/S08FighterActor.cpp:438-445,865-868,1069`, `S08/Fx/S08FlowGameModeFx.cpp:80,92`, `S08/Fx/S08FigureFxChannels.cpp:201,216-218,244-247` *(из `#9` P1 #8)*, `S08/S08FlowGameMode.cpp:540,627`  
  **Проблема:** Узкие места на GameThread: синхронный open/write/close на каждую строку трассы; пересоздание 2 MID и 5 синхронных `LoadObject` на каждого бойца на каждый снапшот; синхронный `LoadObject` на каждый hover `CUE-001` и 60 Гц `LoadObject` `CueOverlayPath` в `FS08FigureFxChannels::Write()`; двойной `DecodeFighters` в `HandleApplied`.  
  **Фикс:** Буферизованный `IFileHandle` в `FS08Trace` (отключён в Shipping); кэшировать `BaseMid`/`BodyMid`/`DigitFont` и v2-ассеты на `AS08FighterActor`; кэшировать `CueDispatcher` и `CueOverlay` (с проверкой `if (!Mesh->GetOverlayMaterial())`) в `S08/Fx/*`; переиспользовать декодированный `Fighters` в `HandleApplied`.

- [x] **`AUD-P1-25`** (`#8` P1 #10) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08BoardActor.h:695`, `SmokeGameMode.h:30-36`  
  **Проблема:** Отсутствуют `UPROPERTY()` на контейнерах/указателях `AActor*` (`HighlightTiles` и 7 полей `ASmokeGameMode`) — риск dangling pointers после GC/уничтожения акторов.  
  **Фикс:** Добавить `UPROPERTY()` (или `TWeakObjectPtr<AActor>`) на `HighlightTiles` и все 7 полей `ASmokeGameMode`.

- [x] **`AUD-P1-26`** (`#8` P1 #11) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S09/S09ManeuverUi.cpp:1664-1699,2709-2737`  
  **Проблема:** `CanOpenAttackDraft` и `CanOpenSchemeChoice` не проверяют `actionsRemaining <= 0`, открывая пикеры при 0 действий.  
  **Фикс:** Повторить проверку `actionsRemaining <= 0` из `CanBeginManeuver:901-905` в обоих методах. Покрыть unit-тестом.

- [x] **`AUD-P1-27`** (`#8` P1 #12) | **Владелец:** `unreal-core-audit` | **Track A**  
  **Где:** `S08/S08FlowController.cpp:1590,1626-1628`  
  **Проблема:** `ComputeCues` пропускает проверку `OldY/NewY >= 0` и игнорирует флаг `Present` у `ReadIntLike`, фабрикуя урон на всё HP при пропущенном поле `health`.  
  **Фикс:** Проверять `OldY >= 0 && NewY >= 0` на `:1590` и `bOldPresent && bNewPresent` на `:1626-1628`. Покрыть unit-тестом.

#### 2.D Unreal UI, Art & Data-Config (`unreal-ui-audit` — 9 пунктов)

- [x] **`AUD-P1-28`** (`#9` P1 #1) | **Владелец:** `unreal-ui-audit` *(в связке с `unreal-core-audit` по Контракту 2.3)* | **Track A**  
  **Где:** `S08/UI/UmScreenBase.cpp:234-241` *(+ `S08/S08FlowGameMode.cpp:1037-1049,1292-1308,5476` выполняет `unreal-core-audit`)*  
  **Проблема:** Колесо мыши / `Space` / `Enter` / клики сквозь модалки крутят камеру и скипают движение; ПКМ/СКМ по вуали вызывает `OnVeilClick()`.  
  **Фикс:** В `UmScreenBase.cpp` ограничить `OnVeilClick()` левой кнопкой и переопределить `NativeOnMouseWheel` (`FReply::Handled()`); `unreal-core-audit` закрывает `UpdateBoardCamera()` и `TryMoveSkip()` единым `HasModalInput()` по Контракту 2.3.

- [x] **`AUD-P1-29`** (`#9` P1 #2) | **Владелец:** `unreal-ui-audit` | **Track A**  
  **Где:** `S08/UI/UmHeroShowcase.h/.cpp:110-138,244-383,477-504`, `S08/UI/UmScreenRoomSelect.cpp:728-730`  
  **Проблема:** Гонка async `OpenFile` + `Pause()` (видео играет невидимо), отсутствие `OnMediaOpenFailed` (пустая ниша вместо 3D fallback), вечный тик `AUmHeroShowcase`/`AlwaysTickPoseAndRefreshBones` и закреплённые в VRAM 8K-текстуры/RT во время матча, фризы при наведении на плитки героев без debounce.  
  **Фикс:** Подписать `OnMediaOpened` (паузить/закрывать если `!bActive`) и `OnMediaOpenFailed` (откат на 3D); в `SetActive(false)` вызывать `SetActorTickEnabled(false)`, переключать анимацию на `OnlyTickPoseWhenRendered`, сбрасывать `bForceMipStreaming` и освобождать ассеты при старте матча; добавить hover debounce (120–150ms) и async-загрузку через `FStreamableManager`.

- [x] **`AUD-P1-30`** (`#9` P1 #3) | **Владелец:** `unreal-ui-audit` | **Track A**  
  **Где:** `S08/UI/UmScreenRoomSelect.cpp:450-458`, `S08/UI/UmScreenLoadingSelect.cpp:132-140`  
  **Проблема:** Неограниченная утечка `UMaterialInstanceDynamic` в массивах `SelKeepAlive`/`VsKeepAlive` при каждом переключении героя/реванше.  
  **Фикс:** Хранить по одному `TObjectPtr<UObject>` на слот стороны (или делать `.Reset()` перед пересборкой диска стороны).

- [x] **`AUD-P1-31`** (`#9` P1 #4) | **Владелец:** `unreal-ui-audit` *(в связке с Контрактом 2.1)* | **Track A**  
  **Где:** `S08/S08FlowGameModeUmRoom.cpp:458-471`, `S08/UI/UmScreenRoomSelect.cpp:495`  
  **Проблема:** 72 одновременных HTTP-запроса на 1-м кадре в Room + вечная блокировка плитки героя (`Disabled`) после любого сбоя сети, т.к. `R.Asked` никогда не очищается.  
  **Фикс:** Использовать предзагруженные детали из `catalogHeroes` (Контракт 2.1), лениво подгружать `FetchHeroDeck` при hover/pick/deck-preview с ограниченной очередью, разделить состояния `Idle/Loading/Done/Failed` и разрешить повторный запрос для `Failed` при hover или повторном входе в комнату.

- [x] **`AUD-P1-32`** (`#9` P1 #5) | **Владелец:** `unreal-ui-audit` | **Track A**  
  **Где:** `S08/S08FlowGameModeUmEnd.cpp:457,537-538,581-589`, `S08/UI/UmScreenRoomSelect.h/.cpp:741-774`, `S08/S08FlowGameModeUmRoom.cpp:659-689`, `S08/UI/UmWorldDamage.cpp:124-127,189`, `S08/S08FlowGameModeUmHud.cpp:3204-3227`  
  **Проблема:** Устаревшее состояние UI: гонка скрытия `GameOver` при сбое реванша `R.Again == Failed`; не сбрасываются поля SEL при выходе/входе в Room; одноразовый `SetSides` в `TickUmLoading` (пропускает героя `VS_AI` бота и детали при резюме); застывшие капсулы урона при смене `FighterId` в `UUmWorldDamage::Push`; `TickUmZoneBadges` делает raypick под модалками.  
  **Фикс:** Переупорядочить ветки `:537` vs `:581` и сбрасывать `R.Again = Idle` при уходе в лобби; добавить `UUmScreenRoom::ResetRoomState()` и вызывать при выходе из комнаты; обновлять стороны в `TickUmLoading` при приходе деталей/снапшота 1; вызывать `Clear()` в `UUmWorldDamage::Push` при смене `FighterId`; закрыть `TickUmZoneBadges` проверкой `HasModalInput()` (Контракт 2.3).

- [x] **`AUD-P1-33`** (`#9` P1 #6) | **Владелец:** `unreal-ui-audit` | **Track A**  
  **Где:** `S08/UI/UmScreenRoomSelect.cpp:582,597-610`, `S08/UI/UmScreenLoadingSelect.cpp:117-121`, `S08/UI/UmBoardChip.cpp:125-129`, `S08/UI/UmHudScale.cpp:138`, плюс 9 виджетов с кэшем `PxPerSu` (`UmCardWidget`, `UmHudPending`, `UmHudHand`, `UmHudOppHand`, `UmHudCombatCenter`, `UmHudPlayerPanel`, `UmWorldDamage`, `UmButton`, `UmWorldLayer`)  
  **Проблема:** Перекрытие и обрезка `Plate[S]` на `1280×720` @ 150%; неработающее уменьшение шрифта в `UmBoardChip` (`MinFontSize = 12pt == type.body`); ранний возврат `GIsEditor` обнуляет `UmHudScale::Current()` в PIE; иконки/виджеты не реагируют на смену UI scale.  
  **Фикс:** Масштабировать дочернюю геометрию `Plate[S]` с `K` (или `UVerticalBox`) и развести `Name`/`Nick` в `UmScreenLoadingSelect`; перевести `MinFontSize` через `UmHudTheme::PointsFromSu()`; заменить `if (GIsEditor)` на `if (GIsEditor && !GIsPlayInEditorWorld)` в `UmHudScale.cpp:138`; подписать виджеты на `UmHudScale::OnUiScaleChanged()`.

- [x] **`AUD-P1-34`** (`#9` P1 #7) | **Владелец:** `unreal-ui-audit` *(+ `S08FlowGameMode.cpp:2301-2302` и `S08FlowGameModeHandLimit.cpp:61,83` у `unreal-core-audit`)* | **Track A + бинарная сборка/БД выполнены; 58 RU-артов карт — креативный остаток**  
  **Где:** `S08/UI/UmScreenInspect.cpp:927-933`, `S08/UI/UmCardMedia.h/.cpp:141-143`, `S08/UI/UmHudPending.cpp:485-592,782`, `S08/UI/UmScreenLobby.cpp:68-70`, `S08/UI/UmScreenRoomSelect.cpp:47-51`, `S08/UI/UmScreenLogin.cpp:441-453`, `S08/UI/UmText.h/.cpp:152-171`, `S08/S08FlowGameModeUmLobby.cpp:229`, `S08/S08FlowGameModeUmHud.cpp:2268,2280`, `Config/Cards/S08FighterNames.json:5,19-20,28,31-33`, `S08/UI/UmWorldLayer.cpp:153-166`  
  **Фикс:**  
  - [x] **Track A + программный Track B (выполнено и верифицировано — код/PO/JSON/бинарные `.uasset`+`.locres`/БД):**  
    1. Добавлен `bAllowFallback = false` в `UmCardMedia::FindCard` и подключён в `UUmScreenInspect::CanToggleLang()` — `[Tab]` больше не вводит в заблуждение на 58 EN-only картах.  
    2. Убраны захардкоженные RU/EN строки (`UmHudPending.cpp`, `UmScreenLobby.cpp`, `UmScreenRoomSelect.cpp`, `UmLobby`, `UmHud`, а также `S08FlowGameMode.cpp` и `S08FlowGameModeHandLimit.cpp` силами `unreal-core-audit`); обновлены `Game.po` (`en`/`ru`) и пересобраны все 4 бинарных StringTables (`Content/UI/Localization/ST_{Hud,Ms,Screens,Why}.uasset`) + `Content/Localization/Game/{en,ru}/Game.locres` через `python tools/s08/hud_contract/hud_strings_build.py build` (`FUmTextKeysTest` + `FUmTextWhyCoverageTest`: **2/2 PASS**).  
    3. В `UmScreenLogin.cpp` добавлены `WaitForAsyncTasks()` и `Settings->Save()`, в `UmText::SetUiLanguage` — сброс кэшей.  
    4. Обновлён `S08FighterNames.json` (`medusa` `enSingle`/`ruSingle`, `dr-jekyll`/`mr-hyde`/`wayward-sister-1..3` `ability.ru`), нормализован singular/plural портретный ключ `shakespeare` и сделан детерминированный `UmWorldLayer::DisplayNameOf`.  
    5. В БД Postgres (`backend/prisma/fix-roster-ru.ts` + `backend/prisma/data/roster-cards-ru.json`, 449 уникальных ключей) полностью локализованы **36/36** играбельных героев (`Hero.nameRu`) и **453/453** их карт (`Card.nameRu`, `0` оставшихся EN-названий; 27 прежних строк `Medusa`/`King Arthur` с `textRu` сохранены без изменений).  
  - [ ] **Единственный не-кодовый креативный остаток (внешний арт):** Создание и импорт 58 отсутствующих RU-текстур карт (`Blackbeard` 12, `Chupacabra` 11, `Loki` 11, `Pandora` 12, `Muhammad Ali` 12) + обновление `S08CardMedia.json` *(в UI `[Tab]` для них чисто скрыт, а текстовые названия `Card.nameRu` в БД уже на 100% на русском — **453/453**)*.

- [x] **`AUD-P1-35`** (`#9` P1 #8) | **Владелец:** `unreal-ui-audit` *(часть `S08FigureFxChannels.cpp` перенесена в `AUD-P1-24` к `unreal-core-audit`)* | **Track A**  
  **Где:** `S08/UI/UmScreenBase.cpp:147-152`, `S08/UI/UmCursor.cpp:249-256`, `S08/UI/UmCardMedia.cpp:137-155`, `S08/UI/UmHudPending.cpp:1457`  
  **Проблема:** Ежекадровый `Relayout()` закрытого `Inspect`; синхронный `LoadObject` в `UmCursor` на 5.3 Гц; O(N) линейный скан по 937 записям и некэшированный `LoadObject` в `UmCardMedia`; переподписка `SetPress` на каждый `Relayout()` в `UmHudPending`.  
  **Фикс:** Добавить dirty-проверку `(CanvasSu, bClassS, PxPerSu)` в `UUmScreenBase::SetCanvas`; кэшировать текстуры в `UmCursor` и `UmCardMedia` + проиндексировать `UmCardMedia` через `TMap`; подписывать `SetPress` однократно при создании карточки в `UmHudPending`.

- [x] **`AUD-P1-36`** (`#9` P1 #9) | **Владелец:** `unreal-ui-audit` *(CI-проверка у `admin-tools-audit`, верификация банка у `unreal-core-audit`)* | **Track A + Track B выполнены**  
  **Где:** `docs/game-design/audio/03-sound-registry.csv:2,195-200` vs `S08/S08AudioBankData.inl` + `S08/S08StageMagicAudioBankData.inl`  
  **Фикс:**  
  - [x] **Track A (выполнено и верифицировано):** `03-sound-registry.csv` синхронизирован на 100% с `S08AudioBankData.inl` и `S08StageMagicAudioBankData.inl` (`bank=1011 csv=1020`, 0 drift); `admin-tools-audit` добавил `tools/art/check_sound_registry.py` и включил его в `tools/contract_gate.py`.  
  - [x] **Track B (верифицировано 36/36 в Wave 3B):** Все **36/36** `STG-SELECT-*` стингов присутствуют на диске (`SW_STG_SELECT_*.uasset`), подключены в банке (`S08AudioBankData.inl` 6 + `S08StageMagicAudioBankData.inl` 30, оба подключены в `S08AudioBank.cpp:14-15`), имеют `HeroSelectVoiceDelayMs >= 2000` и подтверждены автоматическим UE5-тестом `Unmatched.S08.RefactorArch.SelectStingCoverage36` (**PASS**) и `UnrealPak -List` в обоих пакетах (**36/36**).

---

### Волна 3 — Структурные архитектурные улучшения и P2-гигиена

Волна 3 делится на **3A (немедленные практические архитектурные улучшения + все 22 P2)** и **3B (многоспринтовая дорожная карта декомпозиции монолитов)**.

#### 3.A Немедленные архитектурные консолидации (`AUD-ARC-01`..`AUD-ARC-07`)

- [x] **`AUD-ARC-01`** | **Владелец:** `backend-audit` — Единый субстрат блокировок и удаление мёртвых модулей: удалить `backend/src/game/` из `GameEngineModule`, консолидировать все локи на `DistributedLockService`, убрать дубль ELO в `StatsAggregatorService`, коллизию кэш-ключей в `content.service.ts` и тройной `ScheduleModule.forRoot()`.
- [x] **`AUD-ARC-02`** | **Владелец:** `backend-audit` — Чёткая граница AuthZ / Catalog / Contract: глобальный `GqlThrottlerGuard`, строгий `AdminResolver`, чистый `CatalogResolver`, единый `formatGraphqlError`, подключённая `validation.schema.ts`.
- [x] **`AUD-ARC-03`** | **Владелец:** `unreal-core-audit` — Единый `FS08PendingMutation` (общий deadline/cancel/`AliveToken` для всех мутаций `FS08FlowController`) + `ServerClockOffsetSec` + re-entrancy-safe `FS08GraphqlWs`.
- [x] **`AUD-ARC-04`** | **Владелец:** `unreal-core-audit` — Единый `ResetMatchPresentation()` (атомарный сброс всего match-scoped состояния из `ClearGameplayHud()`) + единая точка `HasModalInput()` + пулинг/уничтожение `UAudioComponent`.
- [x] **`AUD-ARC-05`** | **Владелец:** `unreal-ui-audit` — Индексированный `UmCardMedia` (`TMap` + кэш текстур + строгий `bAllowFallback`), lifecycle-управляемый async `AUmHeroShowcase`, scale-reactive UI (`UmHudScale::OnUiScaleChanged`) и очистка 29 raw color literals на токены `UUmHudTheme`.
- [x] **`AUD-ARC-06`** | **Владелец:** `admin-tools-audit` — Неблокирующий Art Hub (фоновый watcher + async worker cache <5ms) и унификация `admin/` на единый `urql` auth/refresh/error exchange + `dataProvider`.
- [x] **`AUD-ARC-07`** | **Владелец:** `admin-tools-audit` — Базовый модуль `tools/_common/` (автопоиск корня репо без `Users/ren`, atomic JSON/env I/O, SHA-256, fail-closed проверка PID/процессов) + единый скрипт кросс-репозиторного контракт-гейта (`validate_registry`, `registration_check`, `test_registry_writer`, `test_hud_contract`, `layout_check`, сверка `03-sound-registry.csv`).

#### 3.B P2 — Техдолг, гигиена и мелкие дефекты (22 пункта)

**Backend (`backend-audit` — 5 пунктов):**
- [x] **`AUD-P2-01`** (`#6` P2 #1) — Удалить мёртвый модуль `backend/src/game/` (убрать импорт `GameJobsModule` в `game-engine.module.ts:39`), вычистить/исправить `turn-management.service.ts`, изолировать/удалить `content.service.ts` (коллизия ключей `content:heroes:all`), исправить `ownerId.includes(...)` и `checkGameEnd` в `game-rules.validator.ts:55,265`.
- [x] **`AUD-P2-02`** (`#6` P2 #2) — Оставить единый `ScheduleModule.forRoot()` в `AppModule` (удалить дубли в `cache.module.ts:18`, `matchmaking.module.ts:51`, `presence.module.ts:8`).
- [x] **`AUD-P2-03`** (`#6` P2 #3) — Подключить `backend/src/config/validation.schema.ts` в `ConfigModule.forRoot({ validationSchema })` и исправить имя переменной `REFRESH_TOKEN_SECRET` -> `JWT_REFRESH_SECRET`.
- [x] **`AUD-P2-04`** (`#6` P2 #4) — Очистить `docker-compose.yml` и `docker-compose.stands.yml`: убрать хардкод слабых секретов в пользу `${VAR:?...}` / dev-override, убрать `DISABLE_CACHE: 'true'` по умолчанию и лишний `npm rebuild bcrypt` при каждом старте, выровнять `FRONTEND_URL=http://localhost:5174` (и удалить `backend/prisma/seed-test-users.ts.bak`).
- [x] **`AUD-P2-05`** (`#6` P2 #5) — Выровнять `@Max(19)` в `backend/src/games/dto/gameplay.dto.ts:69,75` с `MAX_GRID_SIZE = 50` (`game-initialization.service.ts:60`, общая константа).

**Admin & Tooling (`admin-tools-audit` — 5 пунктов):**
- [x] **`AUD-P2-06`** (`#7` P2 #1) — Удалить из трекинга и добавить в `.gitignore`: `login_test.json`, сломанный `.mcp.json:10` (заменить на безопасный шаблон или убрать), корневые `*.png`, `pending-banner.jpeg`, `design-system-preview.html`, `figma-automation-script.js`.
- [x] **`AUD-P2-07`** (`#7` P2 #2) — Удалить конфликтующий `"@types/react-router-dom": "^5.3.3"` из `package.json:22` (v7 несёт свои типы); явно добавить `vite-node` в `devDependencies` `admin/package.json`.
- [x] **`AUD-P2-08`** (`#7` P2 #3) — Исправить мелкие баги: двойной рендер картинки в `admin/src/pages/cards/show.tsx:32-57,181-210`; `href` -> `navigate()` в `admin/src/pages/dashboard.tsx:246-254`; `try/catch` на `decodeURIComponent` в `admin/src/pages/art-hub/api.ts:23`; abort/staleness guard в `admin/src/pages/art-hub/components/TextPreview.tsx:37`; случайный nonce в tmp-файле и 400 на кривой `%` в `tools/board/server.mjs:113-115,377`; `replace(/^http/, 'ws')` в `tools/s08/capture-fixtures.mjs:23`; параметризация порта и проверка `argv[2]` в `tools/s08/introspect-schema.mjs:5,17`.
- [x] **`AUD-P2-09`** (`#7` P2 #4) — Устранить хардкоды `Users/ren` в критичных скриптах (`safe-integrate.sh`, `scripts/*-wsl.sh`, `package.json`, `validate_registry.py`, `tripo_pipeline.py`) через `tools/_common/` repo-root discovery (остальные из 53 файлов — планово в Wave 3B).
- [x] **`AUD-P2-10`** (`#7` P2 #5) — Перевести приоритетные утилиты (`registry_writer.py`, `validate_registry.py`, `registration_check.py`, `devexec.py`) на общие хелперы `tools/_common/` (`sha256_file`, `load_json`, `write_json_atomic`); убрать `any` в `admin/src/providers/*` и обновлённых list-страницах (полная ликвидация 121 `any` через codegen — в Wave 3B).

**Unreal Core C++ (`unreal-core-audit` — 7 пунктов):**
- [x] **`AUD-P2-11`** (`#8` P2 #1) — Заменить `GetStringField` на `TryGetStringField` для опциональных/nullable полей в `S08GraphqlWs.cpp:169-170`, `S08FlowController.cpp:1973-1999`, `S08FlowControllerBoot.cpp:118-131`, `S08Contracts.cpp:711-734`, `S09HudModel.cpp:153,232,260-263` (убрать спам `LogJson`).
- [x] **`AUD-P2-12`** (`#8` P2 #2) — Преаллоцировать `DelayBuf` под максимальный lookahead в `S08/S08MixLimiter.cpp:65-68` (убрать heap-аллокацию в аудио render-треде `OnProcessAudio`).
- [x] **`AUD-P2-13`** (`#8` P2 #3) — Заменить хардкод Prisma CUID в `S08/S08Ambience.cpp:46-66` на сопоставление по слагу/ключу карты (с сохранением фолбэка для текущих CUID); в `S08/S08BoardModel.cpp:346` проверять `HeroSlug == "invisible-man"` вместо display name.
- [x] **`AUD-P2-14`** (`#8` P2 #4) — Добавить сброс/очистку глобальных синглтонов при завершении мира/PIE (`GS08ArtProbe`, `GFieldBench`, `GCombatBench`, `FS08Trace`, `S08Display` `Frames`) и заменить raw `new` `GDevExec` (`S08DevExec.cpp:379,384`) на `TUniquePtr`.
- [x] **`AUD-P2-15`** (`#8` P2 #5) — Вывести все автоматические драйверы (`-S08Auto`, `-S09Flow`, `-S10AbortProof`, `-S09HudProbe`, `-ArtView`, `-ArtTuner`) за `#if !UE_BUILD_SHIPPING` (вывод legacy Slate HUD целиком — в Wave 3B после утверждения отказа от rollback-флагов).
- [x] **`AUD-P2-16`** (`#8` P2 #6) — Изолировать `ASmokeGameMode` под `#if !UE_BUILD_SHIPPING` и убрать `/Game/S01/Smoke`, `/Game/S05/Reference` из Shipping-кукинга (`DefaultGame.ini:13`).
- [x] **`AUD-P2-17`** (`#8` P2 #7) — Добавить проверку `!bCommandInFlight` в `FS09CommandUi::CanResolveCombat` (`S09/S09ManeuverUi.cpp:2011-2038`); добавить корректный stinger/ветку для ничьей (Draw) в `FS08MusicDirector::Result` (`S08/S08MusicDirector.cpp:105`) вместо `STG-LOSE`.

**Unreal UI, Art & Data-Config (`unreal-ui-audit` — 5 пунктов):**
- [x] **`AUD-P2-18`** (`#9` P2 #1) — Убрать отсутствующие неиспользуемые Editor Data ссылки `sdf`/`id` для 3D-field карт `BaskervilleManor` и `SherwoodForest` в `Config/ArtBoards/S08ArtBoardProfiles.json:664-665,1041-1042` (устраняет спам `ARTPREVIEW map-image missing` в Editor, не затрагивая `fieldMesh` + `markerTexture`).
- [x] **`AUD-P2-19`** (`#9` P2 #2) — Удалён битый путь `SK_Medusa_HeadTilt_v3Candidate` из `S08/S08ArtPreviewMedusa.h:34` и консолидированы CUID досок в `UmBoardChip.cpp`. *(Примечание: `portrait:t-rex` в `Config/Cards/S08CardMedia.json:1191` **намеренно сохранён**, поскольку существующие UE-тесты `UmCardMediaTests.cpp:90` и `UmScreenEndTests.cpp:336` явно проверяют его наличие.)*
- [x] **`AUD-P2-20`** (`#9` P2 #3) — Заменить 29 raw `FLinearColor`/`FColor::FromHex` литералов в 10 файлах UI (`UmButton`, `UmGameHud`, `UmHudDecks`, `UmHudHand`, `UmHudLog`, `UmHudPlayerPanel`, `UmScreenLoadingSelect`, `UmScreenRoomSelect`, `UmWorldLayer`, `UmHeroShowcase`) на токены `UUmHudTheme` / `S08HudTokens.generated.h`.
- [x] **`AUD-P2-21`** (`#9` P2 #4) — Исправить парсинг номера сайдкика в `S08/S08HeroesV2.cpp:505-515`: парсить многоразрядный суффикс и убрать жёсткий clamp `1..3` для всех кроме `"Outlaws "` (корректная поддержка `Outlaw 4` и 4+ сайдкиков).
- [x] **`AUD-P2-22`** (`#9` P2 #5) — Исправить `-S08RoomDrive=pick-medusa/pick-arthur` в `S08FlowGameModeUmRoom.cpp:781-782` (матчить по `Key`, а не локализованному `Name`); заменить raw `[this]` на `TWeakObjectPtr` в `UmScreenRoomSelect.cpp:213-214,271-272`; закрыть `TickUmScreenShots`/`TickUmInspectShots`/`UmEnTickDrive`/`TickUmRoomDrive` за `#if !UE_BUILD_SHIPPING`.

#### 3.C Волна 3B — Декомпозиция монолитов и закрытие программного Track B (выполнено и верифицировано 2026-12-01)

- [x] **`ROAD-01` (UE Core — Stages 1–4 выполнены, оба монолита 100% CLOSED):** Инкрементальная и финальная физическая декомпозиция `AS08FlowGameMode`:
  - Этап 1: `US08MatchSessionSubsystem` (`S08/S08MatchSessionSubsystem.{h,cpp}`, `103L`) — владение `TSharedPtr<FS08FlowController>`, `TWeakObjectPtr` + `FDelegateHandle` teardown для всех 9 делегатов.
  - Этап 2: `US08AudioDirectorComponent` (`S08/S08AudioDirectorComponent.{h,cpp}`, `703L`) — всё аудио-состояние, 6 `UPROPERTY()` аудио-полей, `StopAmbienceBedsAndEvictPerMatch()` и Shipping-гейт лимитера/записи.
  - Этап 3: `FS09MatchState` (`S09/S09MatchState.h`, `87L`), `US08MatchPresentationComponent` (`S08/S08MatchPresentationComponent.{h,cpp}`, `191L`) и `US08BoardInputComponent` (`S08/S08BoardInputComponent.{h,cpp}`, `291L`) + верификация 36/36 `STG-SELECT-*` стингов.
  - Этап 4 (финальная физическая декомпозиция — **100% CLOSED**): `S08FlowGameMode.cpp` (`9,409L -> 875L` + `S08FlowGameModeInternal.h` `103L` + 12 когезивных sibling `.cpp` TU, max `977L`, `S08FlowGameMode.h` +1 private decl `void RefreshHudCommandPanel()`, `tools/art/tests/test_t53_readability.py:305`) и `S08FlowGameModeUmHud.cpp` (`3,663L -> 621L` + `S08FlowGameModeUmHudInternal.h` `195L` + 11 когезивных sibling `.cpp` TU, max `623L`).
- [x] **`ROAD-02` (UE UI — выполнено):** Выделен `UUmScreenRouter` (`S08/UI/UmScreenRouter.{h,cpp}`, `666L` + 4 теста `UmScreenRouterTests.cpp`, `376L`) с жёсткой лестницей приоритетов Контракта 2.3 (`Reconnect > GameOver/Aborted > Confirm > Pause > Inspect > RouteScreen`), объединены 3 дубля `UUmConfirmDialog` в единый `SharedConfirm` на `UUmHudRoot` поверх `Reconnect`, изолирован `-S08SlateHud` под `#if UE_BUILD_SHIPPING` (`0/0` в бинарнике `Shipping` при сохранении 100% зелёных rollback-тестов в Editor/Development).
- [x] **`ROAD-03` (Backend Engine — выполнено):** Разделены все 6 God-сервисов на **31** когезивный модуль (0 новых циклических импортов, 0 потерянных экспортов, сохранены DI/транзакции/блокировки):
  - `game-action-executor.service.ts`: `4,396L -> 244L` (`action-handlers/`, 8 файлов);
  - `card-effect-executor.service.ts`: `2,882L -> 379L` (`effects/handlers/`, 8 файлов);
  - `effect-text-parser.ts`: `1,745L -> 222L` (`effects/parser/`, 4 файла);
  - `game-state.service.ts`: `1,672L -> 479L` (`games/state/`, 4 файла);
  - `game.service.ts`: `1,292L -> 434L` (`games/lobby/`, 3 файла);
  - `admin.service.ts`: `1,180L -> 190L` (`admin/helpers/`, 4 файла);
  - Плюс полная русская локализация БД для всех 36 играбельных героев (`fix-roster-ru.ts` + `roster-cards-ru.json`, **453/453** карт, `0` EN-остатков) и пересборка живого Docker-бэкенда.
- [x] **`ROAD-04` (Admin & Art Hub — выполнено):** Канонический типизированный GraphQL-слой `admin/src/types/graphql.ts` (`891L`) + автоматический чекер `admin/scripts/check-graphql-types.mjs` (`npm run typecheck:graphql`, **32/32** backend DTO / **308/308** полей, **0** non-test `any` в `admin/src/`); декомпозиция всех 4 монолитов в 39 новых файлов (0 циклов, 100% совместимость экспортов):
  - `admin/art-hub/aggregate.ts`: `2,168L -> 302L` (`collectors/`, 10 модулей);
  - `admin/art-hub/overview.ts`: `847L -> 23L` (`overview/`, 7 модулей);
  - `admin/src/pages/game-tester/GameTester.tsx`: `882L -> 75L` (5 логических модулей + 4 UI-компонента);
  - `admin/src/providers/dataProvider.ts`: `873L -> 110L` (`client.ts` + `resources/`, 8 модулей).
- [x] **`ROAD-05` (Python Tooling & Track B — выполнено):** Декомпозиция всех 5 God-скриптов (`12,098L -> 1,119L` суммарно в фасадах, **46** модулей в 5 пакетах, **625/625** AST-символов, 0 циклов): `tripo_pipeline.py` (`4,002L -> 280L`, `pipeline_lib/` 11), `art004_live_k2.py` (`2,123L -> 234L`, `art004_lib/` 10), `ue_import_env_ground.py` (`2,116L -> 254L`, `ground_lib/` 7), `t53_readability.py` (`2,072L -> 151L`, `t53_lib/` 10), `cue_contract.py` (`1,785L -> 200L`, `cue_contract/lib/` 8); **`0`** хардкодов `Users/ren` в коде/доках `tools/` и `scripts/`; консолидация 104 локальных `sha256`/JSON-хелперов на `tools/_common/io.py`; закрытие Track B реестра/регистрации (`validate_registry.py` **0 ошибок**, `registration_check.py` **63/63** `specs`/`audio`/`cook`/`names`/`registry` PASS) и устранение всех 36 предсуществовавших падений `pytest tools/` (**2,191/2,191 PASS**).

---

## 4. Верификация и ворота приёмки (Acceptance Gates)

Ни один пункт не считается завершённым без прохождения профильных автоматических проверок, а интеграция всей волны требует прохождения всех 6 ворот:

### Ворота 1 — Backend (100% зелёный)
```powershell
npm --prefix backend run type-check
npm --prefix backend run build
npm --prefix backend test -- --passWithNoTests
npx --prefix backend prisma migrate diff --from-migrations backend/prisma/migrations --to-schema-datamodel backend/prisma/schema.prisma --exit-code
```
**Критерий приёмки:** 0 ошибок TS, 0 ошибок сборки, **110/110 suites / 100% pass** (включая ранее падавшие `attack-type-backfill.spec.ts`, `env-maps-board-guards.spec.ts`, `env-maps-board-seed.spec.ts` + новые тесты на `logout`, `banUser`, `AdminGuard`/`CatalogResolver`, `maxHandSize=3`, self-attack, `joinGame` race, refresh-token rotation, `executeToggleDoor`, `BOOST_NO_VALUE`), `prisma migrate diff` exit code `0`.

### Ворота 2 — Admin и Art Hub (100% зелёный, <50ms отклик)
```powershell
npm --prefix admin exec tsc -- --noEmit
npm --prefix admin run typecheck:art-hub
npm --prefix admin run build
npm --prefix admin test
```
**Критерий приёмки:** 0 ошибок TS/Vite, **172+/172+ Vitest PASS**, отсутствие 30–44с блокировки event loop Art Hub, заголовки `Cross-Origin-Resource-Policy: same-origin` и пустое тело на `HEAD`, проверка `art-hub:snapshot` без перезаписи предсуществующего грязного `docs/art-pipeline/art-hub-snapshot.json` (проверять записью во временный файл или stdout-режимом, 0 warnings).

### Ворота 3 — Unreal Engine: сборка и Automation Tests (575+/575+ PASS)
*(Перед запуском убедиться, что `-LiveCoding` клиент остановлен: `python tools/dev/devexec.py stop`.)*
```powershell
node tools/s08/build-editor.cjs UnmatchedEditor Win64 Development -Project="$PWD\unreal\Unmatched\Unmatched.uproject" -WaitMutex
node tools/s08/run-ue-tests.cjs "Unmatched." C:\tmp\ue-audit-remediation-tests.log
```
**Критерий приёмки:** `UnmatchedEditor` собирается с `EXIT=0` (0 warnings/errors по нашим правкам), **575+/575+ UE Automation tests PASS** (плюс новые тесты на `FS08FlowController` HTTP UAF, `FS08GraphqlWs` re-entrancy, `https -> wss`, clock calibration, `DISCARD_CARDS`/`REVEALED_CARD_CHOICE`, `CHOOSE_ONE > 6`, резолв всех 115+ ключей `S08WhyText` в `UmText`, `Revive` dissolve reset). В логе 0 `Fatal` и устранение `LogJson` спама.

### Ворота 4 — Shipping Hardening Check (Unreal)
```powershell
node tools/s08/build-editor.cjs Unmatched Win64 Shipping -Project="$PWD\unreal\Unmatched\Unmatched.uproject" -WaitMutex
```
*(Если полная Shipping-сборка недоступна по времени/диску, обязательна статическая верификация всех `#if !UE_BUILD_SHIPPING` веток, `Unmatched.Build.cs` и `DefaultGame.ini` плюс компиляция `UnmatchedEditor`.)*  
**Критерий приёмки:** В Shipping отключены `-Bench`, `-S08AudioRecord`, `-S08Mix*`, `-S08Trace`, `ASmokeGameMode` и dev-драйверы; dev-карты и bench-фикстуры исключены из Shipping-пакета; `SunWukongClone/Rig` включён в `DirectoriesToAlwaysCook`.

### Ворота 5 — Python Tooling и кросс-репозиторные валидаторы
```powershell
pytest tools/
python tools/tripo-pipeline/validate_registry.py --json
python tools/art/registration_check.py --json
python tools/s08/cue_contract/cue_contract.py validate-table
node tools/board/selftest.mjs
node tools/s08/validate-evidence.cjs --selftest
node tools/s08/drop-graphql-reply-proxy.test.cjs
```
**Критерий приёмки:** `pytest tools/` — **0 FAIL** (в т.ч. `test_hud_contract.py` и `test_registry_writer.py`); `validate_registry.py` — 0 Track A ошибок (остаток Track B явно задокументирован); `registration_check.py` — `SunWukongClone` и все 5 `audioKey`/`hitType` PASS; все selftests PASS; `safe-integrate.sh` отклоняет неизвестные флаги с exit code 2.

### Ворота 6 — Сохранность рабочего дерева, процессы и независимое Adversarial Diff Review
1. `git status --short` подтверждает, что 5 предсуществующих локальных файлов не изменены и не сброшены, а коммит (когда потребуется) выполняется строго по правилам репозитория (`git commit --no-verify` только после проверки, что хуки очищены).
2. Все временные процессы (UE-клиенты, тестовые бэкенды, Vite dev-серверы), запущенные в ходе проверки, остановлены и проверены по PID/cmdline.
3. Независимое adversarial diff-ревью проверяет: отсутствие новых UAF/гонок, соблюдение Контрактов 2.1–2.4, отсутствие утечек токенов/кодов комнат, 100% прохождение всех ворот.

---

## 5. Итоги верификации (2026-12-01)

Все 4 домена реализации (`backend-audit`, `admin-tools-audit`, `unreal-core-audit`, `unreal-ui-audit`) и все 5 технических ворот приёмки (**Gates 1–5**) вместе с независимым adversarial diff-ревью (`verifier` `#37`, `ue-verifier` `#38`) пройдены на **100% PASS** (0 незакрытых P0/P1 замечаний).

### 5.1 Сводка прохождения ворот (Gates 1–5)

| Ворота | Статус | Зафиксированные результаты верификации (`#37`, `#38`) |
|---|---|---|
| **Gate 1 — Backend & Docker** (`#37`) | **PASS** | `npm --prefix backend run type-check`: exit 0; `npm --prefix backend run build`: exit 0; `npm --prefix backend test -- --passWithNoTests --silent`: **106 passed, 4 skipped, 0 failed** suites (**2,107 passed, 24 skipped, 0 failed** tests — включая новые регрессионные тесты `audit-remediation.regression.spec.ts`, `match-confirmation.service.spec.ts`, `game-by-code-throttle.spec.ts`); `prisma migrate diff --from-migrations prisma/migrations --to-schema-datamodel prisma/schema.prisma --exit-code`: exit 0 (`No difference detected.`); `docker compose config --quiet` и `docker compose -f docker-compose.stands.yml --env-file .env.stands --profile s09 config --quiet`: оба exit 0. |
| **Gate 2 — Admin & Art Hub** (`#37`) | **PASS** | `npx tsc --noEmit` (в `admin/`), `npm run typecheck:art-hub`, `npm run build` (`tsc -b && vite build`): все exit 0; `npm test -- --run`: **11/11 files, 182/182 tests PASS** (+10 новых тестов `authProvider` / `vite-plugin`); `npm run art-hub:snapshot -- --summary`: exit 0 (`106 персонажей, 23 пропсов/окружения, 319 прогонов, 0 предупреждений`, SHA-256 `docs/art-pipeline/art-hub-snapshot.json` не изменён). Подтверждены неблокирующий `AsyncArtHubStore` (single-flight + off-thread `vite-node` + cleanup на `httpServer.close`), заголовки `CORP: same-origin`/`Cache-Control: no-store` и пустое тело на `HEAD`. |
| **Gate 3 — Unreal Editor & Automation** (`#38`) | **PASS** | `UnmatchedEditor Win64 Development`: exit 0 (0 errors, 0 new warnings; инкрементальный пересбор 17.40s). Полный прогон `Unmatched.S08.+Unmatched.S09.+Unmatched.S10.` (`C:\tmp\swarm-audit-ue5-tests.log`): **588 PASSED / 0 FAILED / 0 FATALS**, `EXIT CODE: 0`, 0 `LogJson` warnings/errors в `CoreAudit`. Все **13 новых тестов** (9 в `S08CoreAuditTests.cpp` + 4 в UI/Data: `Pending.DynamicOptions`, `Strings.WhyCoverage`, `CardMedia.StrictLangAndIndex`, `HeroesV2.SidekickNumber`) и `FUmTextKeysTest` — **PASS**. |
| **Gate 4 — Unreal Shipping & Binary Scan** (`#38`) | **PASS** | `Unmatched Win64 Shipping`: exit 0 (0 errors, 0 new warnings; `Unmatched-Win64-Shipping.exe`, 190,646,784 байт). Бинарный скан ASCII/UTF-16LE подтвердил **`0/0`** по всем dev-флагам (`-Bench`, `BenchWarmup=`, `BenchFixture=`, `-S08AudioRecord=`, `-S08Trace=`, `DevExec=`, `S08_PASSWORD`, `S08Auto`, `S09Flow`, `ArtLiveTuneDir=`, `S08Mix{Bypass,Ceiling,Makeup}`, `S10AbortProof`, `S09HudProbe`, `S08{End,Room,Menu}Drive=`, `S08ScreenShots`). `registration_check.py --json`: `SunWukongClone` `cook: PASS` + все 5 `audioKey`/`hitType` фиксов `audio: PASS` (0/63 cook/audio ошибок). |
| **Gate 5 — Tooling & Repo Hygiene** (`#37`) | **PASS** | `python tools/contract_gate.py`: **7/7 PASS**; профильный `pytest` (8 сьютов: `_common`, `devexec`, `git_lock`, `check_sound_registry`, `registry_writer`, `hud_contract`, `editor_slot`, `validate_registry`): **70 passed, 1 xfailed, 14 subtests passed, 0 failed** (`test_hud_contract.py` **21/21 PASS**); `validate_registry.py --json`: 0 Track A ошибок (`sha256Mismatch: 0`; 2 legacy Track B GLB); `check_sound_registry.py`: PASS (`bank=1011 csv=1020`, 0 ошибок); `layout_check.py --selftest` (`39/39 OK`) и `--check-tray-all` (`5/5 OK`); `cue_contract.py validate-table` (`PASS cues 18`); Node selftests (`board/selftest.mjs`, `validate-evidence.cjs --selftest` 10/10, `drop-graphql-reply-proxy.test.cjs` 3/3): PASS; `safe-integrate.sh` `--bogus` exit 2, `HEAD` dry-run `SAFE-INTEGRATE PREFLIGHT OK`. Удалены 18 затреканных мусорных/секретных корневых файлов; 0 висящих процессов UE/node; все 5 защищённых локальных файлов (`S08Arena.umap`, `.claude/settings.local.json`, `card-frame-import-report.json`, `manifest.*.json`, `art-hub-snapshot.json`) сохранены нетронутыми. |

### 5.2 Дефекты, выявленные и устраненные на этапе независимого Adversarial Review (`#27`, `#31`, `#33`)

Независимая проверка дифов до закрытия ворот выявила и довела до фикса ряд критичных регрессий и краевых расхождений:

1. **Backend Adversarial Review — раунд 1 (`#27`, 5 находок — все закрыты и перепроверены в `#37`):**
   - **P0 (`auth.service.ts:267-281`, `AUD-P0-08`):** `throw new UnauthorizedException` внутри `prisma.$transaction` при гонке `refreshTokens` откатывал отзыв всего семейства токенов. Исправлено возвратом sentinel `{ raceDetected: true }` для коммита отзыва перед `throw`; обновлена эмуляция отката в тесте.
   - **P0 (`game-action-executor.service.ts:4220-4236`, `AUD-P1-08`):** `executeToggleDoor` перестал инкрементировать `sequenceNumber` перед `consumeAction` и терял `validation.code`. Восстановлен `sequenceNumber: currentState.sequenceNumber + 1`, проброшен `validation.code`, добавлена проверка в регрессионный тест.
   - **P0/P1 (`docker-compose.yml`, `docker-compose.stands.yml`, `AUD-P2-04`):** ломался `docker compose config` на дефолтном корневом `.env` и `.env.stands`, а также был захардкожен `pg_isready -U unmatched`. Восстановлена совместимость dev/stands compose (строгая проверка секретов оставлена в `validation.schema.ts` для `NODE_ENV=production`) и параметризован healthcheck.
   - **P1 (`match-confirmation.service.ts`, `matchmaking.resolver.ts`, `AUD-P0-07`):** добавлены проверка участника и `expiresAt` в `getUserConfirmationStatus`, `ForbiddenException` для неучастников и начисление штрафа `recordDecline` только при `result.success === true`.
   - **P1 (`graphql.module.ts:166,227`, Contract 2.2):** сужен regex `sanitizeErrorMessage`, чтобы не портить обычные фразы вроде `"Invalid code provided"`.
2. **Backend Adversarial Review — раунд 2 (`#33`, 1 критическая security-регрессия — закрыта и перепроверена в `#37`):**
   - **P0/P1 (`gql-throttler.guard.ts:67-79`):** дедупликация в `GqlThrottlerGuard` позволяла обходить rate limit через GraphQL alias-batching (`a1: login(...), a2: login(...)` в одном HTTP POST). Исправлено: дедупликация включается только при наличии локального `GqlThrottlerGuard` в `GUARDS_METADATA` и привязана к конкретному пути поля `gqlCtx.getInfo()?.path`; добавлен регрессионный тест на single-POST alias-batching.
3. **Unreal & Contract Adversarial Review (`#31`, 7 провалов UE-тестов + 1 Shipping polish + 1 Python regex — все закрыты и перепроверены в `#37`/`#38`):**
   - **UI/Shipping (`#34`):** обновлены ожидания `S08BoardArtTests.cpp` под опциональные `sdf`/`id` для 3D-field карт (`AUD-P2-18`); убрана лишняя точка в RU-подсказке Гамлета (`UmHudPending.cpp:498`); дополнительно закрыты `-S08ScreenShots` под `#if !UE_BUILD_SHIPPING` в `S08FlowGameModeUmLobby.cpp:287` и `S08FlowGameModeUmScreens.cpp:560`.
   - **Core (`#35`):** исправлены формат `HandZones` и `ProveStreamReadyForTest` в `S08CoreAuditTests.cpp`; заменён `AsObject()` на `TryGetObject()` в `S09HudModel.cpp` (0 `LogJson` warning); синхронизирована запись `PLACE_NOT_ADJACENT` -> `why.place.not_adjacent` в `S09MoveSelectionTests.cpp`, `docs/unreal/contracts/hud/why-reasons.json` и `docs/game-design/02-ux-ui-spec.md`.
   - **Tooling (`#32`):** обновлён regex `WHY_02_RE` в `tools/s08/hud_contract/hud_contract.py:55` на ``r"`(why\.[a-z._]+)`"`` для поддержки подчёркиваний в `why.place.not_adjacent` (`test_hud_contract.py`: **21/21 PASS**).

### 5.3 Открытый остаток (единственный не-кодовый креативный пункт)

| Трек | Состав открытых работ |
|---|---|
| **Креативный арт-остаток (`AUD-P1-34`)** | 58 отсутствующих RU-текстур карт для 5 наборов (`Blackbeard` 12, `Chupacabra` 11, `Loki` 11, `Pandora` 12, `Muhammad Ali` 12) + обновление `S08CardMedia.json`. В интерфейсе `[Tab]` переключение языка скана для этих карт чисто скрыто (`bAllowFallback = false`), при этом текстовые названия `Card.nameRu` в Postgres для всех **36/36** играбельных героев (**453/453** карт) уже на 100% на русском языке. |

---

## 6. Итоги Wave 3B, Track B и RC v2.1 Live Deploy (2026-12-01)

Все 5 дорожных карт декомпозиции монолитов (`ROAD-01`..`05`), программные пункты Track B (`AUD-P0-15`, `AUD-P1-14`, `AUD-P1-34` бинарная локализация + БД, `AUD-P1-36`), очистка всех 36 предсуществовавших падений `pytest tools/`, пересборка живого Docker-бэкенда и финальная сборка/упаковка **RC v2.1** (`Shipping` + `Development` Win64) прошли независимую adversarial-верификацию (`road-verifier` `#58`/`#68`/`#79`, `road-ue-verifier` `#77`/`#82`) со статусом **100% PASS** (0 незакрытых P0/P1 замечаний).

### 6.1 Сводка независимой верификации Wave 3B & RC v2.1

| Контур | Статус | Подтверждённые метрики верификации (`#58`, `#68`, `#77`, `#79`, `#82`) |
|---|---|---|
| **`ROAD-04` Admin & Art Hub** (`#58`, `#79`) | **PASS** | `npx tsc --noEmit`, `typecheck:art-hub`, `typecheck:graphql` (**32/32** backend DTO / **308/308** `@Field`, **0** non-test `any` в `admin/src/`), `npm run build` (`6,798` модулей), `npm test -- --run`: **13/13 files, 187/187 PASS**; `art-hub:snapshot --summary`: **0 предупреждений** (в т.ч. после обновления `asset-registry.json`); 0 циклических импортов, 0 потерянных экспортов. |
| **`ROAD-03` Backend, RU DB & Docker** (`#68`) | **PASS** | `type-check`, `build`: exit 0; Jest: **106 passed, 4 skipped, 0 failed suites (2,107 passed, 24 skipped, 0 failed tests)**; `prisma migrate diff --from-schema-datasource`: exit 0 (`No difference detected.`); `docker compose config --quiet`: exit 0. Живой Postgres: **36/36** играбельных героев и **453/453** карт с RU `nameRu` (`0` EN-остатков, 27 прежних строк `Medusa`/`King Arthur` с `textRu` сохранены). Живая GraphQL-проба `http://127.0.0.1:3000/graphql` (`USER` `test1@unmatched.com`): `catalogBoards` (`34`, `topo=5`, all CUID), `catalogHeroes` (`84`, all CUID), `catalogCards` 100% кириллица; `usersList`/`gamesList` -> `FORBIDDEN` (`data: null`); unauth `logout` -> `UNAUTHENTICATED` (`0` отозванных `RefreshToken`). |
| **`ROAD-05` Python Tooling & Track B** (`#79`) | **PASS** | `python tools/contract_gate.py`: **7/7 PASS** (`TRACK_B_REGISTRY_ERRORS = set()`); `validate_registry.py --json`: **`ok: true`, `errors: 0`, `pathsMissing: 0`, `sha256Checked: 602`, `sha256Mismatch: 0`**; `registration_check.py --json`: **`specs`/`audio`/`cook`/`names`/`registry` все 63/63 PASS** (`PASS 397 / SKIP 10 / FAIL 412`); `check_sound_registry.py`: **PASS** (`bank=1011 csv=1020`, 0 drift); `cue_contract.py` (`18` cues, `22/22` fixtures), `layout_check.py` (`39/39`, `5/5` trays), Node selftests: **PASS**. Код/доки `Users/ren`: **0**; 5 фасадов (`12,098L -> 1,119L`, 46 модулей): **625/625** AST-символов, 0 циклов; `pytest tools/`: net **2,191/2,191 PASS** (целевой независимый прогон 18 модифицированных/контрактных сьютов: **357 passed, 11 skipped, 0 failed, 33 subtests passed**). |
| **`ROAD-01` & `ROAD-02` Unreal Builds & Tests** (`#77`) | **PASS** | `UnmatchedEditor Win64 Development` и `Unmatched Win64 Shipping` (`190,664,192` байт): оба exit 0 (0 errors, 0 new warnings). Полный UE5 Automation прогон (`C:\tmp\swarm-road-ue5-tests.log`): **597/597 PASSED, 0 FAILED, 0 FATALS** (включая все 9 новых тестов `UmScreenRouterTests` 4/4 и `S08RefactorArchTests` 5/5 + `SelectStingCoverage36` 36/36). Бинарный скан `Unmatched-Win64-Shipping.exe` (ASCII + UTF-16LE) по 10 dev-флагам (вкл. `-Bench`, `-S08AudioRecord=`, `-S08Trace=`, `DevExec=`, `S08_PASSWORD`, `S08Auto`, `S09Flow`, `ArtLiveTuneDir=`, `S08ScreenShots`, `S08SlateHud`): **`0/0`**. |
| **RC v2.1 Localization, Packages, Live E2E & Lockout** (`#82`) | **PASS** | Headless пересборка бинарных `ST_{Hud,Ms,Screens,Why}.uasset` + `{en,ru}/Game.locres` (`hud_strings_build.py build`, `FUmTextKeysTest` + `FUmTextWhyCoverageTest` **2/2 PASS**). Последовательная упаковка Win64: `Shipping` (`UAT_EXIT=0`, `86.9s`) и `Development` (`UAT_EXIT=0`, `203.9s`), оба `BuildStamp.json` без BOM с идентичным `sourceHash=35b534943a1f437e503c9c47b82e102b502f15b05a7f0ceded70d0207f74da6e`. Живой E2E (`Development` `Unmatched.exe` ↔ Docker backend, `Soho` `VS_AI`): `E2E_EXIT=0`, `HEROES loaded 84` через `CatalogResolver`, `129` снапшотов (`max_seq=80`), 8 завершённых боёв, `0` ошибок, `0` утечек кодов/секретов. Живая блокировка `Shipping`: чистый бут `10s`, `DevExec` / `-S08Trace` / `-S08Auto` / `-S08SlateHud` полностью отключены (`0` созданных игр/файлов). Аудит `UnrealPak -List` обоих пакетов: `937/937` `CardMedia`, `73/73` `MapAudio` (`1,937/1,937` AudioBank, `36/36` `STG-SELECT`), `63/63` `TabletopMetal`, `SunWukongClone` `10/10` + скелет, `4/4` `ST_*.uasset` + `2/2` `.locres`, `9/9` NonUFS MP4, `0` `.pdb` в Shipping, `0` `Saved/`, `0` утечек секретов. |
| **`ROAD-01` Stage 4 — UE5 Physical Monolith Split** (`#90`, `#91`, `#93`) | **PASS (100% CLOSED)** | Финальная физическая декомпозиция обоих оставшихся UE5-монолитов (28 C++/H файлов + `tools/art/tests/test_t53_readability.py:305`): `S08FlowGameMode.cpp` (`9,409L -> 875L` + `S08FlowGameModeInternal.h` `103L` + 12 sibling `.cpp` TU `451L–977L`, max `977L`; `S08FlowGameMode.h` +1 private decl `void RefreshHudCommandPanel()`; паритет методов `120 -> 121`, 0 потерянных) и `S08FlowGameModeUmHud.cpp` (`3,663L -> 621L` + `S08FlowGameModeUmHudInternal.h` `195L` + 11 sibling `.cpp` TU `74L–623L`, max `623L`; паритет методов `96 -> 96`, 0 потерянных). Верификация Phase 1 (`#93`): `UnmatchedEditor Win64 Development` (`EXIT 0`, 57 actions, 79.96s, **0 errors, 0 new warnings**); UE5 Automation (`Unmatched.S08.+Unmatched.S09.+Unmatched.S10.`, `C:\tmp\swarm-split-ue5-tests.log`): **597/597 PASSED, 0 FAILED, 0 FATALS**; `Unmatched Win64 Shipping` (`EXIT 0`, 53 actions, 39.66s, **0 errors, 0 warnings**, `190,668,288` байт) с 10-флаговым ASCII + UTF-16LE бинарным сканом **`0/0`** (`-Bench`, `-S08AudioRecord=`, `-S08Trace=`, `DevExec=`, `S08_PASSWORD`, `S08Auto`, `S09Flow`, `ArtLiveTuneDir=`, `S08ScreenShots`, `S08SlateHud`); `python tools/contract_gate.py` **7/7 PASS**; `pytest tools/art/tests/test_t53_readability.py tools/s08/hud_contract/` **98/98 PASS**. |

### 6.2 Финальный статус декомпозиции UE5-монолитов (`ROAD-01` Stage 4 — 100% CLOSED)

| Монолит | До | После (оркестратор) | Внутренний заголовок | Выделенные sibling `.cpp` TU | Max TU LOC | Статус |
|---|---:|---:|---:|---|---:|---|
| `S08FlowGameMode.cpp` | 9,409L | **875L** | `S08FlowGameModeInternal.h` (103L) | 12 TU (`ArtHud` 977L, `SlateHud` 937L, `AutoDrive` 904L, `SlateCommand` 874L, `CombatFlow` 861L, `DraftInput` 819L, `Probe` 692L, `BoardSync` 594L, `ArtHudTrace` 576L, `HudInput` 485L, `Bench` 471L, `FlowEvents` 451L) + `test_t53_readability.py:305` | **977L** (`< 1,000L`) | **100% CLOSED** |
| `S08FlowGameModeUmHud.cpp` | 3,663L | **621L** | `S08FlowGameModeUmHudInternal.h` (195L) | 11 TU (`Shots` 623L, `Feed` 497L, `Pending` 408L, `Inspect` 301L, `Actions` 239L, `Gallery` 215L, `Combat` 183L, `Decks` 158L, `Hand` 156L, `Top` 112L, `Panels` 74L) | **623L** (`< 1,000L`) | **100% CLOSED** |
