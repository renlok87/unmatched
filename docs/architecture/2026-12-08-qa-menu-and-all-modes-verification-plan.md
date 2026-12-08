# План: QA-меню с детерминированным пополнением руки и прогон матчей «Один против всех» + «Все против всех» с полной проверкой всех 453 карт и механик в UE5 UI

Дата: `2026-12-08`  
Ветка: `fix/admin-panel`  
Режим проверки: **только реальный UE5 5.9 UI** (два постоянных клиента с полным UMG HUD + реальный NestJS/Postgres/Redis бэкенд, без API-only подмен, согласно `AGENTS.md`).

---

## 1. Цель и критерии приёмки

Реализовать разработческое QA-меню с механизмом **детерминированного формирования и пополнения руки/колоды**, расписать проверочные руки и сценарии, и прогнать в реальном UE5 UI **три взаимосвязанных прогона**:

1. **Прогон 1 — Детерминированная проверка всех 453 уникальных карт и всех механик (`scripted-mechanics`)**:
   - Все **36 `UE5_READY` героев** (453 уникальные карты, 0 runtime `UNSUPPORTED`).
   - Все **62 типа эффектов (`EffectType`)**, **36 условий (`WhenKind`)**, **17 типов `CardChoice`**, **6 `ON_BOOST` карт Гарри Гудини**, **5 `LINE_COMPLETION` карт Шекспира**, способности героев и досочные механики (двери, тайные проходы, возвышенности, жетоны предметов).
   - Подтверждается не просто факт «карта сброшена/сыграна», а **фактическое срабатывание механики** по серверному `qaTrace` (`outcome = APPLIED | CHOICE`, `whenPassed = true`, реальные дельты HP / позиции / руки / колоды / стоек / счётчиков / отмены эффектов / pending-выборов) + отсутствие дефектов UMG HUD.
2. **Прогон 2 — Матчи «Один против всех» (`one-vs-all`, 1×35 = 35 матчей)**:
   - Фокусный герой (по умолчанию `achilles` либо любой выбранный в QA-меню / CLI) играет серию против **всех 35 остальных `UE5_READY` героев** на 8 реальных авторских досках с включённой QA-политикой `CYCLE_ALL_UNIQUE`, проверяя все карты и взаимодействия против каждого архетипа.
3. **Прогон 3 — Матчи «Все против всех» (`all-vs-all`, 36×36 = 630 матчей)**:
   - Полная круговая сетка Бергера всех 36 героев против всех (630 уникальных пар) на 8 реальных авторских досках с активной QA-политикой `CYCLE_ALL_UNIQUE` (гарантирующей прогон всех уникальных карт каждого героя до повторов) и активным аудитором механик + UMG HUD.

### Жёсткие критерии завершения (`/goal`)
- `453 / 453` уникальных карт сыграны **и** проверены по эффектам в реальном UE5 UI.
- `62 / 62` `EffectType` и `36 / 36` `WhenKind` (включая редкие `DECK_EMPTY`, `HAND_COUNT_AT_MOST`, `HEALTH_AT_MOST`, `RAGE_AT_LEAST`, `THIRD_ACTION`, `MATCHED_COMBAT_VALUES`, `PREDICTED_ATTACK_VALUE`, `IS_OWN_TURN` на `ON_BOOST`, `LINE_COMPLETION`, `OPPONENT_PLAYED_TRICK`, `WON_ATTACK_AGAINST_SIDEKICK`, `HAMLET_DAMAGED`) подтверждены в реальном UI.
- `35 / 35` матчей «Один против всех» завершены (`FINISHED`), `0` багов, `0` отказов сервера (`rej=0`), `0` зависаний/крашей.
- `630 / 630` матчей «Все против всех» завершены (`FINISHED`), `0` багов, `0` отказов сервера, `0` зависаний/крашей.
- Разработческое **QA-меню в UE5 (`UUmScreenQaMenu`)** собрано, работает интерактивно (Лобби кнопка `QA` + клавиша `F9`), визуально проверено по PNG-скриншотам (`read_file`).
- Все обнаруженные в ходе прогонов баги (механик карт, бэкенда, UMG HUD) исправлены, закрыты тестами (Jest + UE5 Automation) и повторно проверены в реальном UE5 UI.
- Production-код при выключенном `UNMATCHED_QA_MENU_ENABLED` (и в Shipping-сборках UE5) **не меняет поведение ни на байт**.

---

## 2. Архитектура по слоям

### 2.1. Backend: QA Match Lab & Deterministic Hand Refill Engine

| Компонент | Файл | Назначение |
|---|---|---|
| Контракты QA-конфига и трассы механик | `backend/src/game-engine/models/qa-config.model.ts` + `game-state.model.ts` | Типы `QaMatchConfig`, `QaPlayerHandConfig`, `QaRefillPolicy`, `QaStatePreset`, `QaMechanicEvent`. Хранятся в `Game.boardState.__qaConfig` (на этапе LOBBY) и `GameState.metadata.qaConfig` / `metadata.qaTrace` (в партии). Без миграций Prisma! |
| Детерминированный старт колоды и пресетов | `backend/src/games/services/game-initialization.service.ts` | При наличии `qaConfig`: раскладывает стартовую руку и `drawPile` строго по `policy` (`CYCLE_ALL_UNIQUE` / `ORDERED_DECK` / `SCRIPTED_REFILL_QUEUE`), применяет опциональные стартовые пресеты (`health`, `drawPileSize`, `rage`, `stance`, `adjacentStart`, `fogCells`, `handSize`). При отсутствии `qaConfig` — 100% прежняя логика. |
| Детерминированное пополнение руки | `backend/src/game-engine/services/deck-management.service.ts` | В `drawCards(state, userId, count)`: если активен `state.metadata.qaConfig.players[userId]`, выбирает следующую целевую карту (`catalogId`) из `drawPile` (или при `recycleFromDiscard=true` безопасно рециркулирует копию из сброса/шаблона колоды), сдвигает `cursor`. При `allowExhaustion=true` (для теста `DECK_EMPTY`) честно позволяет колоде опустеть. |
| Авто-пополнение (опционально) + трасса механик | `backend/src/game-engine/services/qa-mechanic-trace.ts` + `game-action-executor.service.ts` + `turn-lifecycle.handler.ts` + `combat-action.handler.ts` + `scheme-action.handler.ts` + `pending-choice.handler.ts` | 1) Если у игрока задан `autoRefillToSize`, после розыгрыша/завершения хода добирает следующую карту из `refillQueue` до целевого размера руки.<br>2) Только при `state.metadata.qaConfig`: пишет в `metadata.qaTrace` (кольцевой буфер последних 64 событий, сериализуемый в `SerializedGameState.m.qt`, вырезаемый в обычных матчах) структурированную запись каждого сработавшего эффекта (`catalogId`, `cardName`, `action`, `effects: [{effectId, type, timing, whenKind, outcome, value, targets}]`, дельты HP/руки/позиций/стоек/счётчиков). |
| QA GraphQL API (строго под флагом) | `backend/src/games/qa/qa-match.service.ts`, `backend/src/games/qa/qa-match.resolver.ts`, `backend/src/games/qa/qa-enabled.guard.ts` | Доступно **только** при `UNMATCHED_QA_MENU_ENABLED=1` (включается в `tools/s09/qa_backend_3001.cjs` и локальном dev-режиме; в prod возвращает `ForbiddenException`):<br>• `qaCapabilities` — статус и доступные политики;<br>• `qaConfigureMatch(gameId, configJson)` — прикрепить/обновить конфиг пополнения руки в LOBBY или на лету в матче;<br>• `qaSetHand(gameId, targetUserId, cardIds)` — мгновенно выдать заданную руку игроку в активном матче;<br>• `qaApplyPreset(gameId, presetJson)` — выставить HP/позиции/размер колоды/ярость/туман/стойку в активном матче;<br>• `qaInspectState(gameId)` — вернуть полную серверную QA-телеметрию (`qaTrace`, полные колоды/руки, флаги, счётчики) для точных ассертов механик. |

### 2.2. Unreal Engine 5.9: Разработческое QA-меню (`#if !UE_BUILD_SHIPPING`)

| Компонент | Файл | Назначение |
|---|---|---|
| UMG-экран QA-меню | `unreal/Unmatched/Source/Unmatched/S08/UI/UmScreenQaMenu.h/.cpp` | Полноценный разработческий оверлей `UUmScreenQaMenu` в стиле Unmatched (тёмное стекло + пергаментные акценты, адаптивная вёрстка 1080p/720p):<br>• Выбор режима: `1×1 QA`, `1 против всех (1×35)`, `Все против всех (36×36)`;<br>• Выбор доски из всех реальных авторских карт;<br>• Выбор героя Хоста и героя Оппонента из живого каталога 36 `UE5_READY` героев;<br>• Выбор политики пополнения руки (`Normal`, `Cycle All Unique`, `Ordered Deck`, `Scripted Queue`) + переключатели (`Recycle Discard`, `Loop Queue`, `Auto-Refill`, `Adjacent Start`);<br>• **Конструктор очереди руки (Host / Joiner)**: загружает реальные карты выбранного героя через `catalogCards(heroId)`, позволяет кликом добавлять/удалять/переставлять карты в стартовой руке и очереди добора, плюс быстрые пресеты (`Все уникальные`, `Атака+Защита`, `Схемы`, `Очистить`);<br>• Действия: **«Создать QA-матч»** (создаёт комнату + отправляет `qaConfigureMatch`), **«Применить руку»** (в активном матче через `qaSetHand`), **«Экспорт сценария JSON»** (сохраняет готовый конфиг для CLI-оркестратора). |
| Интеграция с GameMode, Lobby и горячей клавишей | `S08FlowGameModeUmQa.cpp`, `S08FlowGameModeUmLobby.cpp`, `UmScreenLobby.h/.cpp`, `S08FlowController.*` | • В `#if !UE_BUILD_SHIPPING` добавляет кнопку `QA` в шапку Лобби и горячую клавишу `F9` (Лобби/Комната/Партия);<br>• Флаги `-S09QaMenuOpen` / `-S09QaMenuShot=<path>` для автоматической визуальной проверки меню;<br>• Методы контроллера `QaConfigureMatch`, `QaSetHand`, `FetchHeroCards`. |
| Расширение UE5-драйвера ботов | `S08FlowGameModeTourney.cpp` | • Читает из `next-*.json` расширенные поля `qaConfig`, `scenarioKind`, `expectedActions` (например: применить пресет перед действием, сыграть конкретный `boostCardId` для Houdini `ON_BOOST`, выбрать конкретную стойку/число для Sherlock `PREDICTED_ATTACK_VALUE`, атаковать сайдкика для `WON_ATTACK_AGAINST_SIDEKICK`, и т.д.);<br>• Собирает `qaTrace` и локальные UMG-инварианты в `done-*.json`. |

### 2.3. Оркестратор и Верификатор механик (`tools/s09/`)

| Компонент | Файл | Назначение |
|---|---|---|
| Генератор сценариев рук и механик | `tools/s09/build_qa_hand_matrix.py` | Генерирует по живому каталогу карт (453 уникальных) полный план рук: 18 парных матчей «Все 453 карты в 3 волны» + 24 целевых edge-case сценария для всех редких `WhenKinds`, `ON_BOOST`, `LINE_COMPLETION`, `CardChoice`. |
| Обновлённый оркестратор | `tools/s09/run_ui_tournament_36x36.py` | Поддерживает режимы:<br>• `--mode scripted-mechanics` — прогон детерминированных рук с `qaConfigureMatch` + `qaApplyPreset` + `qaInspectState` и строгой верификацией каждого `EffectType` / `WhenKind` / карты;<br>• `--mode one-vs-all --focal-hero <slug>` — 1 герой против всех 35 соперников с `CYCLE_ALL_UNIQUE`;<br>• `--mode all-vs-all` — все 36 против всех (630 матчей) с `CYCLE_ALL_UNIQUE`.<br>Выводит детальный отчёт `mechanic-audit.json` и `mechanic-audit.md`: какие карты/эффекты/условия подтверждены (`VERIFIED`), какие не сработали (`MISSED`), какие дали сбой (`FAILED`). |

---

## 3. Порядок выполнения (этапы)

1. **Этап 1 (завершён данным документом):** Утверждённый архитектурный план.
2. **Этап 2:** Спецификация механизма пополнения руки и полная роспись проверочных рук для всех 36 героев (453 карты) и всех 24 edge-case сценариев (`docs/architecture/2026-12-08-qa-hand-refill-mechanism-and-hands.md` + `tools/s09/qa_hand_scenarios.json`).
3. **Этап 3:** Реализация Backend QA Refill Engine + `QaMatchResolver` + `QaMechanicTrace` + Jest-тесты (`backend/src/games/qa/qa-hand-refill.spec.ts`), сборка `backend/dist`.
4. **Этап 4:** Реализация UE5 QA-меню (`UUmScreenQaMenu` + `S08FlowGameModeUmQa.cpp` + расширение `S08FlowGameModeTourney.cpp`), сборка `UnmatchedEditor`, UE5 Automation тест (`Unmatched.S08.QaMenu`), снятие и визуальный аудит PNG скриншотов QA-меню.
5. **Этап 5:** Прогон 1 — `scripted-mechanics` (все 453 карты + все 62 `EffectType` + все 36 `WhenKind` + 6 `ON_BOOST` + 17 `CardChoice`) в реальном UE5 UI; разбор и фикс каждого найденного дефекта механики или UI до 100% зелёного результата.
6. **Этап 6:** Прогон 2 — `one-vs-all` (1×35 = 35 матчей) в реальном UE5 UI с `CYCLE_ALL_UNIQUE`; разбор и фикс при любых отклонениях.
7. **Этап 7:** Прогон 3 — `all-vs-all` (36×36 = 630 матчей) в реальном UE5 UI с `CYCLE_ALL_UNIQUE` и живым аудитом механик + UMG HUD; разбор и фикс любых выявленных проблем до `0` багов / `0` отказов / `0` крашей.
8. **Этап 8:** Финальный ребилд Docker `:3000` (при изменениях prod-кода), прогон всех Jest и UE5 Automation тестов, визуальный аудит скриншотов (`read_file`), очистка процессов/тестовых матчей, актуализация `AGENTS.md` (фиксация QA-меню и новых режимов оркестратора) и чистый коммит в `fix/admin-panel`.
