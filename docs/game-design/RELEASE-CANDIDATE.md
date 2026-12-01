# Release candidate v2 — полный ростер (36 героев, 5 арен, Shipping Win64) (GD-054)

Состояние на 2026-12-01 (ветка `fix/admin-panel`). Инструкция сборки, запуска, проверки и отката релиз-кандидата v2 (`Development` и `Shipping` Win64).

## Что входит в RC v2

- **Ростер и витрины:** **36/36** играбельных героев с русской локализацией интерфейса, HUD, статусов, окон выбора, имён и способностей ([S08FighterNames.json](../../unreal/Unmatched/Config/Cards/S08FighterNames.json), 41 запись с резервом/помощниками), **63/63** 3D-фигуры TabletopMetal ([S08HeroesV2.json](../../unreal/Unmatched/Config/Heroes/S08HeroesV2.json)), **40** витрин экрана выбора (**31** 3D HiPoly `showcaseMeshPath` + **9** зацикленных видео-витрин `720×1080` в NonUFS `Content/Movies/Showcases/*.mp4`, покрывающих всех 36 героев и парные формы), **937/937** сканов карт/портретов/рубашек ([S08CardMedia.json](../../unreal/Unmatched/Config/Cards/S08CardMedia.json), включая **111/111** резервных).
- **Арены:** **5/5** играбельных досок с 3D-диорамой, освещением, Niagara FX и собственным аудио (`40/40` треков/эмбиентов):
  - **Мармореаль** (`marmoreal-original`, `c121b47f8d6eb28daccb76d05`);
  - **Сарпедон** (`sarpedon-original`, `c7fa64a26c29a0835f2383e63`);
  - **Баскервиль-холл** (`baskerville-manor-authored`, `c925f5c36344a7239262d4c44`);
  - **Шервудский лес** (`sherwood-forest-authored`, `c21e8cafc978d16d3f55accd4`);
  - **Сохо** (`soho-authored`, `cc92745cc858c94223a24c9be`).
- **Аудио:** **997/997** играбельных единиц в `in-game` (`0` в `in-bank`, `0` missing in UE, [03-sound-registry.csv](audio/03-sound-registry.csv)), 36/36 озвученных героев (`VO` + `STG-SELECT-*` + `VO-*-SELECT`), лимитер мастера (`-1.5 dBFS`, `+5 dB` make-up).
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

## Проверенные показатели RC v2 (`2026-12-01`)

Подробный отчёт и скриншоты: [evidence/2026-12-01-rc-v2-pvp-perf-shipping/README.md](evidence/2026-12-01-rc-v2-pvp-perf-shipping/README.md).

- **PvP 1×1 на двух `Unmatched.exe` (`Soho`, Король Артур vs Синдбад):** полное схождение состояния `seq=100` (`GAME_OVER`, победа Синдбада) на обоих клиентах, **10 завершённых боёв** (`65`/`62` `CUE combat`), синхронное срабатывание `CRD-VALUE-CHANGE` (×3), принудительный обрыв WS у гостя на `seq=16` и чистое восстановление за **`1097 мс`** (`missed=0`, `hud.toast.reconnected` + `UI-TOAST`).
- **Рестарт бэкенда посреди партии (`docker compose restart backend`, `Baskerville Manor`, Алиса):** потеря связи на `seq=3` → `CUE-017` → экспоненциальный backoff (`1/2/4/8 с`) → HTTP-бэкенд поднялся за **`10.5 с`**, клиент полностью восстановил WS и снимок за **`15689 мс` (`~15.7 с`)** (`CUE-018` + `hud.toast.reconnected` + `UI-TOAST`) → продолжение до финала (`seq=84`, **14 завершённых боёв**, `53` `CUE combat`).
- **1080p производительность (стенд: NVIDIA GeForce RTX 4090, Intel Core i9-13900F, 64 ГБ RAM, DX12/SM6 + Lumen, 6 фигур, `t.MaxFPS 0`, `r.VSync 0`; в `-Bench` частицы Niagara FX работают в детерминированном режиме `mode=frozen`):**
  - `Development` High на всех 5 аренах: **143.9–163.3 FPS**, `p95 = 7.28–8.29 мс` (бюджет `≤16.7 мс`), `0` хитчей `>50 мс`.
  - `Development` Low: `Soho` (idle K1) — **183.9 FPS**, `p95 = 6.53 мс`; `Marmoreal` с активными подсветками манёвра (`marmoreal-1-select-boost.json`, `baseTier=17`, `boostTier=7`, `hover=M14`) — **229.39 FPS**, `p95 = 5.54 мс`, `gpuMs p95 = 1.44 мс`, `0` хитчей; золотые кольца достижимости, зоны и жетоны полностью читаемы.
  - `Shipping` High (`Soho`, тяжелейшая арена): K1 **182.91 FPS** (`p95 = 6.41 мс`, `gpuMs p95 = 2.24 мс`), K2×1.6 **180.04 FPS** (`p95 = 6.62 мс`, `gpuMs p95 = 2.23 мс`), `0` хитчей `>50 мс`, предзагрузка текстур `34 + 213 мс`.
  - Выбор героев с 2 одновременными `720×1080` видео-витринами (`Sinbad.mp4` + `SherlockHolmes.mp4`): полная трасса `afterWarmup` **145.06 FPS** (`p50 = 6.40 мс`, `p95 = 10.19 мс`, `p99 = 11.97 мс`, `1` хитч `82.41 мс` на холодном открытии декодера в Окне 3: `102.26 FPS`, `p95 = 12.08 мс`, `p99 = 16.83 мс`, `gpuMs p95 = 3.44 мс`); установившийся режим (Окна 4–5): **150.9–158.7 FPS** (`p95 = 7.61–8.28 мс`, `0` хитчей).
- **Автотесты и Арт-хаб:** UE5 Automation — **575/575 PASSED** (`EXIT CODE: 0`), `admin` Vitest — **172/172 PASSED**, `art-hub:snapshot` — **0 предупреждений**, `test_protocol_version.py` — **1 passed**.

## Секреты и безопасность

- Проверены **69** файлов обоих пакетов (`Development` и `Shipping`), включая **38** `.exe`/`.dll` бинарников, **10** `.pak`/`.utoc`/`.ucas` контейнеров и все несжатые конфиги/JSON/TXT/INI, а также **5** живых трасс: **0 секретов** (проверены регистронезависимо пароли, `DATABASE_URL`, `JWT_SECRET`, `postgresql://`, реальные Bearer/JWT-токены, API-ключи Google/OpenAI, GitHub PAT и тестовые email в пакетах).
- В `Shipping` сборке все отладочные/тестовые/учётные механизмы (`-DevExec=`, `-ArtLiveTuneDir=`, `-S08Auto`, `-S08Create`, `-S08DropWsAfter=`, `-S09Flow`, `-S09Combat=`, `-S09HudProbe=`, `-S10AbortProof`, `-S08MenuDrive=`, `-S08LobbyDrive=`, `-S08RoomDrive=`, `-S08EndDrive=`, `-S08PauseDrive=`, `-S09Markers`, `F10`, `-ArtView`, `-ArtTuner`, чтение `S08_EMAIL`/`S08_PASSWORD`/`S08_ROOM_CODE`/`S08_LOBBY_*`) полностью вырезаны под `#if !UE_BUILD_SHIPPING`: **20/20** символов отсутствуют в `Unmatched-Win64-Shipping.exe` (`clean: true`), подтверждено живым запуском `Shipping` со всеми флагами (`devexec_blocked: true`, `auto_login_and_drive_blocked: true`, `markers_blocked: true`, `backend_games_created: 0`), `.pdb` отсутствуют.
- Папки `Unmatched/Saved/` внутри обоих staged-каталогов очищены (`0` файлов) — в раздачу их не включать.

## Откат

- **Клиент целиком:** `git checkout <коммит из BuildStamp.json>` и повторная упаковка `tools/s08/package-client.ps1 -Config Shipping|Development`, либо откат к прошлой копии `StagedBuilds`.
- **Отдельные подсистемы HUD и арта (`Development` / диагностика):** флаги командной строки `-S08SlateHud`, `-S08FontLegacy`, `-S08GreyBoard`, `-S08HeroesLegacy`, `-NoConceptPaste`, `-S08MixLegacy`.
- **Сервер:** `git checkout <коммит>` в `backend/` → `docker exec unmatched-backend npm run build` → `docker compose restart backend`. Перед откатом схемы БД делать `pg_dump`.

## Остаточные ограничения

- **Режимы игры:** `1×1` и `Против ИИ` (режим `2×2` в разработке).
- **Тексты названий карт в БД (`Card.nameRu`):** переведены **27/880** карт (Король Артур — 16, Медуза — 11 через `fix-roster-ru.ts`); остальные `853` карты хранят английское название в `Card.nameRu` (может отображаться в текстовом заголовке боевого баннера, при этом сканы карт, HUD, статусы, окна выбора и имена всех 36 героев локализованы на русский).
- **Внешняя верификация:** наблюдаемый плейтест с новыми игроками (`GD-041` / `GD-050`) и чистая установка на отдельном пользовательском ПК без контекста (`GD-056`) ещё не проводились.
- **Профилирование и техдолг:** производительность замерена на RTX 4090 / i9-13900F (на слабых GPU целесообразен пресет `Low`, сохраняющий полную читаемость арены и подсветок); в трассе `Soho` зафиксировано некритичное предупреждение `tray-t2 mismatch` без визуальных дефектов; в будущем релизе очистка рабочих каталогов `PipelineCandidates/` и `ArtTests/` из cook-списка дополнительно уменьшит размер `Shipping`-пакета.
