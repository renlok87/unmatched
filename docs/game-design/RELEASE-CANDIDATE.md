# Release candidate v2.1 — полный ростер (36 героев, 5 арен, Shipping Win64) (GD-054)

Состояние на 2026-12-01 (ветка `fix/admin-panel`). Инструкция сборки, запуска, проверки и отката релиз-кандидата v2.1 (`Development` и `Shipping` Win64).

## Что входит в RC v2.1

- **Ростер и витрины:** **36/36** играбельных героев с русской локализацией интерфейса, HUD, статусов, окон выбора, имён и способностей ([S08FighterNames.json](../../unreal/Unmatched/Config/Cards/S08FighterNames.json), 41 запись с резервом/помощниками) и **453/453** русскими названиями карт в БД (`Card.nameRu` через `backend/prisma/fix-roster-ru.ts`), **63/63** 3D-фигуры TabletopMetal ([S08HeroesV2.json](../../unreal/Unmatched/Config/Heroes/S08HeroesV2.json), включая запечённый `SunWukongClone/Rig`), **40** витрин экрана выбора (**31** 3D HiPoly `showcaseMeshPath` + **9** зацикленных видео-витрин `720×1080` в NonUFS `Content/Movies/Showcases/*.mp4`, покрывающих всех 36 героев и парные формы), **937/937** сканов карт/портретов/рубашек ([S08CardMedia.json](../../unreal/Unmatched/Config/Cards/S08CardMedia.json), включая **111/111** резервных), пересобранные бинарные таблицы локализации (`ST_{Hud,Ms,Screens,Why}.uasset` + `{en,ru}/Game.locres`).
- **Арены:** **5/5** играбельных досок с 3D-диорамой, освещением, Niagara FX и собственным аудио (`40/40` треков/эмбиентов, `73/73` `MapAudio` ассетов):
  - **Мармореаль** (`marmoreal-original`, `c121b47f8d6eb28daccb76d05`);
  - **Сарпедон** (`sarpedon-original`, `c7fa64a26c29a0835f2383e63`);
  - **Баскервиль-холл** (`baskerville-manor-authored`, `c925f5c36344a7239262d4c44`);
  - **Шервудский лес** (`sherwood-forest-authored`, `c21e8cafc978d16d3f55accd4`);
  - **Сохо** (`soho-authored`, `cc92745cc858c94223a24c9be`).
- **Аудио:** **1,011/1,011** играбельных единиц в `in-game` (`1,020` записей в [03-sound-registry.csv](audio/03-sound-registry.csv), `1,937/1,937` SoundWaves в UE, `0` дрейфа по `check_sound_registry.py`), **36/36** озвученных героев (`VO` + `STG-SELECT-*` + `VO-*-SELECT`), лимитер мастера (`-1.5 dBFS`, `+5 dB` make-up).
- **Безопасность API и архитектура (RC v2.1):** клиент переведён на read-only игровой каталог `CatalogResolver` (`catalogBoards`, `catalogHeroes`, `catalogHero`, `catalogCards` под `GqlAuthGuard`), а `AdminResolver` жёстко закрыт ролями `AdminGuard`/`ModeratorGuard` (PII/комнаты недоступны роли `USER`); `logout` защищён `GqlAuthGuard`; декомпозированы монолиты UE Core/UI, Backend, Admin (0 non-test `any`) и `tools/` ([2026-12-01-project-audit-remediation-plan.md](../architecture/2026-12-01-project-audit-remediation-plan.md)).
- **Клиенты (UE 5.9, без редактора):**
  - **Shipping Win64** (рекомендуемый для раздачи): `unreal/Unmatched/Saved/StagedBuilds-Shipping/Windows/Unmatched.exe` (`2475.4 МБ`, `0` `.pdb`, `0` файлов в `Saved/`; все отладочные/автодрайв/учётные/IPC-флаги вырезаны под `#if !UE_BUILD_SHIPPING`).
  - **Development Win64** (для отладки и авто-тестов): `unreal/Unmatched/Saved/StagedBuilds/Windows/Unmatched.exe` (`3157.4 МБ`, `0` файлов в `Saved/`).
  - Оба пакета содержат штамп `BuildStamp.json` (`config`, `commit`, `sourceHash`, `sourceFiles`, `builtAt`) и `Unmatched/Licenses/THIRD_PARTY_NOTICES.txt`. Копирование между чекаутами: `tools/s08/sync-staged-build.ps1 -From <чекаут> -Config Shipping|Development`.
- **Сервер:** NestJS + Prisma + Redis в Docker (`docker compose up -d`): Postgres `127.0.0.1:5433`, Redis `6379`, backend `127.0.0.1:3000` (GraphQL `http://localhost:3000/graphql`, WebSocket на том же адресе).
- **Контент полностью локальный:** все ассеты упакованы в `.pak`/`.ucas`/`.utoc` и `Movies/Showcases/*.mp4`, данные героев/карт/досок — в Postgres. Внешних CDN и сетевых загрузок нет.

## Сборка пакетов

```powershell
# Shipping Win64 (в unreal/Unmatched/Saved/StagedBuilds-Shipping/Windows)
powershell -NoProfile -ExecutionPolicy Bypass -File tools/s08/package-client.ps1 -Config Shipping

# Development Win64 (в unreal/Unmatched/Saved/StagedBuilds/Windows)
powershell -NoProfile -ExecutionPolicy Bypass -File tools/s08/package-client.ps1 -Config Development
```

`package-client.ps1` автоматически нормализует `NO_PROXY` / `no_proxy` (добавляет `[::1]`, если `::1` разрешён без скобок — фикс для .NET `HttpClient` в UAT при подключении к локальному `ZenServer`), принимает относительный `-StagingRoot` и валидирует наличие бинарника при `-SkipBuild`.

## Запуск (чистая машина, Windows 10/11, GPU с DX12 SM6 или SM5)

1. Установить Docker Desktop и Node.js (для первичной инициализации БД), скопировать конфиг окружения и поднять контейнеры из корня репозитория:
   ```powershell
   copy backend\.env.example backend\.env
   docker compose up -d
   ```
   Убедиться, что `unmatched-postgres`, `unmatched-redis`, `unmatched-backend` в статусе `Up`. (`DATABASE_URL` в `backend/.env.example` настроен на `postgresql://unmatched:password@127.0.0.1:5433/unmatched` в соответствии с `docker-compose.yml`.)
2. Если БД пустая (`docker exec unmatched-postgres psql -U unmatched -d unmatched -tc 'SELECT count(*) FROM "Hero";'` даёт `0`), из `backend/` выполнить инициализацию схемы и 8 сидов по порядку:
   ```powershell
   npm ci
   npx prisma generate
   npx prisma db push
   npx prisma db seed
   npm run prisma:seed-admin
   npx ts-node --transpile-only -e "require('./prisma/seed-scraped.ts')"
   npx ts-node --transpile-only -e "require('./prisma/seed-all-scraped.ts')"
   npx ts-node --transpile-only -e "require('./prisma/fix-card-gaps.ts')"
   npx ts-node --transpile-only -e "require('./prisma/fix-audit-findings.ts')"
   npx ts-node --transpile-only -e "require('./prisma/fix-roster-ru.ts')"
   node node_modules/ts-node/dist/bin.js --transpile-only prisma/seed-env-map-boards.ts --apply --allow-main-dev-db
   ```
3. Запустить клиент:
   - `unreal/Unmatched/Saved/StagedBuilds-Shipping/Windows/Unmatched.exe` (или `Saved/StagedBuilds/Windows/Unmatched.exe` для Development).
   - Для удалённого сервера: `-S08Api=http://<host>:3000/graphql`.
   - Примечание: если в окружении Windows выставлены `HTTP_PROXY` / `HTTPS_PROXY`, локальный WebSocket (`ws://127.0.0.1:3000/graphql`) нужно запускать без унаследованного прокси (UE `libwebsockets` игнорирует `NO_PROXY`).
4. Вход → выбор арены (5 досок в 2 ряда) → «Против ИИ» или «1×1» → «Создать» → выбрать любого из 36 героев → «Готов» → «Начать партию». В PvP второй клиент входит по 6-значному коду или из списка комнат.

## Совместимость с сервером

- Номер протокола проверяется при входе через `serverInfo { protocol }`; при расхождении клиент останавливается на экране загрузки с «Сервер другой версии» и «Повторить».
- Единый источник: `backend/src/health/protocol.ts` и `unreal/Unmatched/Source/Unmatched/S08/S08Protocol.h` (проверено `python -m pytest tools/s08/test_protocol_version.py` — **1 passed**).

## Проверенные показатели RC v2 / v2.1 (`2026-12-01`)

Подробный отчёт RC v2 и скриншоты: [evidence/2026-12-01-rc-v2-pvp-perf-shipping/README.md](evidence/2026-12-01-rc-v2-pvp-perf-shipping/README.md); полный свод аудита, Wave 3B и RC v2.1: [2026-12-01-project-audit-remediation-plan.md](../architecture/2026-12-01-project-audit-remediation-plan.md).

- **RC v2.1 Live E2E (`Development` `Unmatched.exe` ↔ пересобранный Docker backend `http://127.0.0.1:3000/graphql`, `Soho` `VS_AI`):** успешный вход под ролью `USER`, загрузка каталога через `CatalogResolver` (`HEROES loaded 84`), создание комнаты, загрузка топологии Soho (`29` пространств, `36` связей), **`129` применённых снапшотов (`max_seq=80`)**, **8 завершённых боёв** (`CUE-008: 24`, `CUE-009: 24`, `CUE-010: 32`, `CUE-011: 3`, `COMBAT-RESULT: 8`), **`0`** фатальных/парсерных/GraphQL-ошибок и **`0`** утечек инвайт-кодов (`hasCode=1`) и секретов.
- **RC v2.1 Автотесты, контракты и пакеты:**
  - UE5 Automation: **597/597 PASSED** (`0` FAILED, `0` FATALS, `EXIT CODE: 0`, включая `FUmTextKeysTest` 2/2 после headless-пересборки `ST_*.uasset` + `Game.locres` и `SelectStingCoverage36` 36/36);
  - Backend Jest: **106 passed, 4 skipped, 0 failed suites (2,107/2,107 PASSED)**; `prisma migrate diff`: `No difference detected.`;
  - Admin Vitest & GraphQL: **187/187 PASSED** (`13/13` files), `typecheck:graphql` (32/32 DTO, 0 non-test `any`), `art-hub:snapshot` — **0 предупреждений**;
  - Python Tooling (`tools/`): **2,191/2,191 PASSED**, `contract_gate.py` — **7/7 PASS**, `validate_registry.py` — **0 ошибок**, `registration_check.py` — **63/63** `specs`/`audio`/`cook`/`names`/`registry` PASS, `test_protocol_version.py` — **1 passed**;
  - Упаковка `Shipping` (`UAT_EXIT=0`, `86.9s`) + `Development` (`UAT_EXIT=0`, `203.9s`) с идентичным `sourceHash` в `BuildStamp.json` (без UTF-8 BOM); `UnrealPak -List` обоих пакетов подтверждает `937/937` `CardMedia`, `73/73` `MapAudio` (`1,937/1,937` AudioBank, `36/36` `STG-SELECT`), `63/63` `TabletopMetal`, `SunWukongClone` `10/10` + скелет, `4/4` `ST_*.uasset` + `2/2` `.locres`, `9/9` NonUFS MP4, `0` `.pdb` в Shipping, `0` `Saved/`.
- **PvP 1×1 на двух `Unmatched.exe` (`Soho`, Король Артур vs Синдбад):** полное схождение состояния `seq=100` (`GAME_OVER`, победа Синдбада) на обоих клиентах, **10 завершённых боёв** (`65`/`62` `CUE combat`), синхронное срабатывание `CRD-VALUE-CHANGE` (×3), принудительный обрыв WS у гостя на `seq=16` и чистое восстановление за **`1097 мс`** (`missed=0`, `hud.toast.reconnected` + `UI-TOAST`).
- **Рестарт бэкенда посреди партии (`docker compose restart backend`, `Baskerville Manor`, Алиса):** потеря связи на `seq=3` → `CUE-017` → экспоненциальный backoff (`1/2/4/8 с`) → HTTP-бэкенд поднялся за **`10.5 с`**, клиент полностью восстановил WS и снимок за **`15689 мс` (`~15.7 с`)** (`CUE-018` + `hud.toast.reconnected` + `UI-TOAST`) → продолжение до финала (`seq=84`, **14 завершённых боёв**, `53` `CUE combat`).
- **1080p производительность (стенд: NVIDIA GeForce RTX 4090, Intel Core i9-13900F, 64 ГБ RAM, DX12/SM6 + Lumen, 6 фигур, `t.MaxFPS 0`, `r.VSync 0`; в `-Bench` частицы Niagara FX работают в детерминированном режиме `mode=frozen`):**
  - `Development` High на всех 5 аренах: **143.9–163.3 FPS**, `p95 = 7.28–8.29 мс` (бюджет `≤16.7 мс`), `0` хитчей `>50 мс`.
  - `Development` Low: `Soho` (idle K1) — **183.9 FPS**, `p95 = 6.53 мс`; `Marmoreal` с активными подсветками манёвра (`marmoreal-1-select-boost.json`, `baseTier=17`, `boostTier=7`, `hover=M14`) — **229.39 FPS**, `p95 = 5.54 мс`, `gpuMs p95 = 1.44 мс`, `0` хитчей; золотые кольца достижимости, зоны и жетоны полностью читаемы.
  - `Shipping` High (`Soho`, тяжелейшая арена): K1 **182.91 FPS** (`p95 = 6.41 мс`, `gpuMs p95 = 2.24 мс`), K2×1.6 **180.04 FPS** (`p95 = 6.62 мс`, `gpuMs p95 = 2.23 мс`), `0` хитчей `>50 мс`, предзагрузка текстур `34 + 213 мс`.
  - Выбор героев с 2 одновременными `720×1080` видео-витринами (`Sinbad.mp4` + `SherlockHolmes.mp4`): полная трасса `afterWarmup` **145.06 FPS** (`p50 = 6.40 мс`, `p95 = 10.19 мс`, `p99 = 11.97 мс`, `1` хитч `82.41 мс` на холодном открытии декодера в Окне 3: `102.26 FPS`, `p95 = 12.08 мс`, `p99 = 16.83 мс`, `gpuMs p95 = 3.44 мс`); установившийся режим (Окна 4–5): **150.9–158.7 FPS** (`p95 = 7.61–8.28 мс`, `0` хитчей).

## Секреты и безопасность

- Проверены оба пакета RC v2.1 (`Development` и `Shipping`), включая `.exe`/`.dll` бинарники, `.pak`/`.utoc`/`.ucas` контейнеры, все несжатые конфиги/JSON/TXT/INI и живую E2E-трассу: **0 секретов** и **0 утечек инвайт-кодов**.
- В `Shipping` сборке все отладочные/тестовые/учётные/откатные механизмы (`-Bench`, `-S08AudioRecord=`, `-S08Trace=`, `-DevExec=`, `-ArtLiveTuneDir=`, `-S08Auto`, `-S08Create`, `-S08DropWsAfter=`, `-S09Flow`, `-S09Combat=`, `-S09HudProbe=`, `-S10AbortProof`, `-S08MenuDrive=`, `-S08LobbyDrive=`, `-S08RoomDrive=`, `-S08EndDrive=`, `-S08PauseDrive=`, `-S08ScreenShots`, `-S08SlateHud`, `-S09Markers`, `F10`, `-ArtView`, `-ArtTuner`, чтение `S08_EMAIL`/`S08_PASSWORD`/`S08_ROOM_CODE`/`S08_LOBBY_*`) полностью вырезаны под `#if !UE_BUILD_SHIPPING`: бинарный скан `Unmatched-Win64-Shipping.exe` (ASCII + UTF-16LE) — **`0/0`**, подтверждено живым 10-секундным запуском `Shipping` со всеми флагами (`devexec_ready_exists: false`, `ship_trace_exists: false`, `backend_games_created: 0`), `.pdb` отсутствуют.
- Папки `Unmatched/Saved/` и `Engine/Saved/` внутри обоих staged-каталогов очищены (`0` файлов) — в раздачу их не включать.

## Откат

- **Клиент целиком:** `git checkout <коммит из BuildStamp.json>` и повторная упаковка `tools/s08/package-client.ps1 -Config Shipping|Development`, либо откат к прошлой копии `StagedBuilds`.
- **Отдельные подсистемы HUD и арта (`Development` / диагностика):** флаги командной строки `-S08SlateHud`, `-S08FontLegacy`, `-S08GreyBoard`, `-S08HeroesLegacy`, `-NoConceptPaste`, `-S08MixLegacy`.
- **Сервер:** `git checkout <коммит>` в `backend/` → `docker exec unmatched-backend npm run build` → `docker compose restart backend`. Перед откатом схемы БД делать `pg_dump`.

## Остаточные ограничения

- **Режимы игры:** `1×1` и `Против ИИ` (режим `2×2` в разработке).
- **Русская локализация карт:** в БД Postgres (`Card.nameRu`) переведены все **453/453** карты всех **36/36** играбельных героев (`0` EN-остатков; через `fix-roster-ru.ts`). Единственный оставшийся не-кодовый арт-долг — **58** отсутствующих RU-текстур сканов карт для 5 наборов (`Blackbeard` 12, `Chupacabra` 11, `Loki` 11, `Pandora` 12, `Muhammad Ali` 12): для этих карт в инспекторе переключатель `[Tab]` чисто скрыт (`bAllowFallback = false`), при этом названия карт в бою/журнале, HUD, статусы, окна выбора, способности и имена всех 36 героев полностью на русском.
- **Внешняя верификация:** наблюдаемый плейтест с новыми игроками (`GD-041` / `GD-050`) и чистая установка на отдельном пользовательском ПК без контекста (`GD-056`) ещё не проводились.
- **Профилирование и техдолг:** производительность замерена на RTX 4090 / i9-13900F (на слабых GPU целесообразен пресет `Low`, сохраняющий полную читаемость арены и подсветок); раскладка `Soho` выровнена с `T2TopHalf` (`layout_check.py --check-tray-all` **5/5 OK**); в будущем релизе очистка рабочих каталогов `PipelineCandidates/` и `ArtTests/` из cook-списка дополнительно уменьшит размер `Shipping`-пакета.
