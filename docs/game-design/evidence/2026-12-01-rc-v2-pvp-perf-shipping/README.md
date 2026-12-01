# Release Candidate v2: PvP 1×1, реконнект, 1080p профилирование, Shipping Win64 и аудит секретов (2026-12-01)

Стенд измерений: **NVIDIA GeForce RTX 4090** (драйвер `32.0.16.2140`), **Intel Core i9-13900F** (24 ядра / 32 потока), **64 ГБ RAM**, Windows 11, DX12 SM6 + Lumen, UE 5.9.

## 1. Протокол, живой PvP 1×1 и реконнект при рестарте бэкенда

- **Совместимость протокола:** `python -m pytest tools/s08/test_protocol_version.py` — **1 passed** (`SERVER_PROTOCOL == S08ClientProtocol`).
- **Живой PvP 1×1 на двух упакованных `Unmatched.exe`** (`Soho`, `Король Артур` vs `Синдбад`, одновременная игра с `-S09Flow -S09Combat=attack+defend+resolve+scheme` и принудительным обрывом WS у гостя `-S08DropWsAfter=22`):
  - Полное схождение состояния на обоих клиентах: **Host `max_applied=100` == Guest `max_applied=100`** (`GAME_OVER`, победитель Синдбад), `heroesV2 4/4`, `MUS-MAP-SOHO l1=ok l2=ok`, `AMB map=SOHO beds=2 spots=3`, **10 завершённых боёв** (`65` / `62` `CUE combat`), `3` синхронных срабатывания `SFX bank=CRD-VALUE-CHANGE sound=SW_CRD_VALUE_CHANGE_01`.
  - Гость пережил обрыв WS на `seq=16` (`HUD-CONN state=lost` → `WS reconnected - refetching gameState` → `RECONNECT state=restoring lost=1097 missed=0` → `CUE reconnect recovered_seq=16` → `TOAST hud=hud.toast.reconnected shown=1` + `SFX bank=UI-TOAST`) и без потерь продолжил до `seq=100`.
  - Скриншоты обоих клиентов: [pvp-soho-host-arthur.png](pvp-soho-host-arthur.png), [pvp-soho-guest-sinbad.png](pvp-soho-guest-sinbad.png).
- **Живой рестарт бэкенда посреди партии (`docker compose restart backend`)** (`Baskerville Manor`, `Алиса` vs ИИ):
  - Рестарт выполнен на `seq=3` (`AMB map=BASKERVILLEMANOR`, `CRD-SHUFFLE` сыгран).
  - Клиент зафиксировал `WS closed 1006` → `CUE-017` (`SW_UI_NET_LOST_01`) → backoff `1с / 2с / 4с / 8с` → HTTP-бэкенд поднялся за **`10.5 с`**, клиентское восстановление WS и снимка заняло **`lost=15689 мс` (`~15.7 с`)** (`WS reconnected`, `MUSIC state=reconnected`, `CUE-018` `SW_UI_NET_BACK_01`, `TOAST hud=hud.toast.reconnected` + `UI-TOAST`), партия дошла до финала (`seq=84`, **14 завершённых боёв**, `53` `CUE combat`).
  - Скриншот финала после восстановления: [reconnect-baskerville-alice.png](reconnect-baskerville-alice.png).

## 2. 1080p профилирование FPS / frametime (`GD-045`, `GD-051`)

Повторяемый прогон `1920×1080`, `t.MaxFPS 0`, `r.VSync 0`, `warmup=6s`, `settle=2s`, `measure=10s`, худший случай **6 фигур TabletopMetal** на каждой арене. В режиме `-Bench` системы частиц Niagara FX заморожены (`mode=frozen`, `deterministic=1`) для воспроизводимости кадров.

| Сценарий (`1920×1080`) | Сборка / Пресет | K1 FPS | K1 `frameMs` p50 / **p95** / p99 | K1 `gpuMs` p95 | K2×1.6 `frameMs` **p95** | Хитчи `>50 мс` | Предзагрузка текстур |
|---|---|---:|---:|---:|---:|---:|---:|
| **Marmoreal** (6 фигур) | Dev / High | **163.3** | 6.06 / **7.28** / 8.21 мс | 2.28 мс | **7.61 мс** | **0** | 50 + 279 мс |
| **Sarpedon** (6 фигур) | Dev / High | **149.1** | 6.67 / **8.00** / 8.75 мс | 2.79 мс | **7.75 мс** | **0** | 247 мс |
| **Baskerville Manor** (6 фигур) | Dev / High | **154.0** | 6.45 / **7.66** / 8.28 мс | 2.66 мс | **7.69 мс** | **0** | 278 мс |
| **Sherwood Forest** (6 фигур) | Dev / High | **147.3** | 6.75 / **7.99** / 8.62 мс | 2.98 мс | **7.75 мс** | **0** | 239 мс |
| **Soho** (6 фигур, 46 пропов + 6 FX) | Dev / High | **143.9** | 6.87 / **8.29** / 9.17 мс | 3.19 мс | **8.26 мс** | **0** | 273 + 36 мс |
| **Soho** (6 фигур, idle) | Dev / **Low** | **183.9** | 5.41 / **6.53** / 7.19 мс | 2.09 мс | — | **0** | 218 + 25 мс |
| **Marmoreal** (6 фигур + активные подсветки манёвра `select+boost`, `baseTier=17`, `boostTier=7`, `hover=M14`) | Dev / **Low** | **229.39** | 4.41 / **5.54** / 5.97 мс | 1.44 мс | — | **0** | 226 + 23 мс |
| **Soho** (6 фигур, 46 пропов + 6 FX) | **Shipping / High** | **182.91** | 5.45 / **6.41** / 6.90 мс | 2.24 мс | **6.62 мс** (180.04 FPS) | **0** | 34 + 213 мс |
| **Room Select (2× `720×1080` MP4, `Sinbad` + `SherlockHolmes`)** — `afterWarmup` целиком | Dev / High | **145.06** | 6.40 / **10.19** / 11.97 мс | 3.44 мс *(Окно 3)* | — | **1** *(82.41 мс, Окно 3: 102.26 FPS, p95 12.08, p99 16.83 мс)* | — |
| **Room Select (2× `720×1080` MP4)** — установившийся режим (Окна 4–5) | Dev / High | **150.9–158.7** | 6.21 / **7.61–8.28** / 9.72 мс | 2.27 мс | — | **0** | — |

- Все 5 арен (`High` и `Low`) и экран выбора с 2 одновременными видео-витринами держат **`p95 ≤ 10.19 мс`** по полному окну (и `p95 ≤ 8.28 мс` в установившемся режиме) при бюджете **`16.7 мс` (60 FPS)**.
- Читаемость на `Low` (включая активные подсветки достижимых клеток манёвра) и рендер `Shipping` подтверждены визуально: [perf-1080p-marmoreal-low-highlights.png](perf-1080p-marmoreal-low-highlights.png), [perf-1080p-soho-low.png](perf-1080p-soho-low.png), [perf-1080p-soho-shipping-high.png](perf-1080p-soho-shipping-high.png).

## 3. `Shipping Win64`, харденинг, скрипты упаковки и аудит секретов

- **Харденинг `Shipping` (`#if !UE_BUILD_SHIPPING`):**
  - [S08DevExec.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08DevExec.cpp): `-DevExec=` файловый IPC вырезан.
  - [S08LiveTune.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08LiveTune.cpp): `-ArtLiveTuneDir=` файловый IPC вырезан.
  - [S08ArtLook.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08ArtLook.cpp), [S08FlowGameModeReviewHooks.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeReviewHooks.cpp): `-S09Markers`, `F10` оверлей и review-хуки отключены.
  - [S08FlowGameMode.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameMode.cpp), [S08FlowGameModeUmScreens.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmScreens.cpp), [S08FlowGameModeUmLobby.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmLobby.cpp), [S08FlowGameModeUmRoom.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmRoom.cpp), [S08FlowGameModeUmEnd.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmEnd.cpp), [S08FlowGameModeUmPause.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08FlowGameModeUmPause.cpp): вырезаны `-S08Auto`, `-S08Create`, `-S08DropWsAfter=`, `-S09Flow`, `-S09Combat=`, `-S09HudProbe=`, `-S10AbortProof`, `-S08*Drive=`, `-ArtView`, `-ArtTuner`, чтение `S08_EMAIL`/`S08_PASSWORD`/`S08_ROOM_CODE`/`S08_LOBBY_*`, и упоминание `(F10 panel)` в тосте `SESSION_EXPIRED`.
  - [UmScreenRoomTests.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/UI/UmScreenRoomTests.cpp), [S08MoveHighlightTests.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08MoveHighlightTests.cpp), [S09OpponentViewTests.cpp](../../../../unreal/Unmatched/Source/Unmatched/S09/S09OpponentViewTests.cpp), [S09TurnStripTests.cpp](../../../../unreal/Unmatched/Source/Unmatched/S09/S09TurnStripTests.cpp): все автотесты закрыты под `#if WITH_AUTOMATION_TESTS`.
- **Скрипты и окружение:**
  - [package-client.ps1](../../../../tools/s08/package-client.ps1): `-Config Development|Shipping`, `-StagingRoot` (с нормализацией относительных путей), `-nodebuginfo` для Shipping, проверка бинарника при `-SkipBuild -Config Shipping`, очистка токенов и авто-добавление `[::1]` в `NO_PROXY` / `no_proxy`.
  - [sync-staged-build.ps1](../../../../tools/s08/sync-staged-build.ps1): добавлен `-Config Development|Shipping` с проверкой совпадения `config` и `sourceHash` в `BuildStamp.json`.
  - [backend/.env.example](../../../../backend/.env.example): `DATABASE_URL` приведён в соответствие с `docker-compose.yml` (`127.0.0.1:5433`, пользователь `unmatched`).
- **Сборка и проверка обоих пакетов (`sourceHash=cf714aa8...`, `files=518`):**
  - `Shipping Win64`: `UAT_EXIT=0` (`131.8 с`), `2475.4 МБ`, `0` `.pdb`, `0` файлов в `Saved/`, `THIRD_PARTY_NOTICES.txt` на месте, `10327` `.utoc` + `5306` `.pak` = **`15633`** записей (`937/937` карт/портретов, `111/111` резервных, `40/40` аудио арен, `63/63` TabletopMetal, `9/9` NonUFS видео), `audit_pass: true`.
  - `Development Win64`: `UAT_EXIT=0` (`121.1 с`), `3157.4 МБ`, `0` файлов в `Saved/`, `THIRD_PARTY_NOTICES.txt` на месте, `10327` `.utoc` + `5313` `.pak` = **`15640`** записей (`937/937`, `111/111`, `40/40`, `63/63`, `9/9`), `audit_pass: true`.
  - Проверка бинарника `Unmatched-Win64-Shipping.exe` (`182.1 МБ`, ASCII + UTF-16LE): **20/20** отладочных/драйв/учётных символов отсутствуют (`clean: true`).
  - Живой тест блокировки в `Shipping` (запуск со всеми флагами `-DevExec=`, `-S08Auto`, `-S08Create`, `-S08MenuDrive=exit`, `-S09Flow`, `-S09Markers` и `S08_EMAIL`/`S08_PASSWORD`): чистый старт до UMG Boot/Login (`alive_at_12s_clean_boot: true`, `SFX bank=UI-BOOT-LOGO`), `devexec_blocked: true`, `auto_login_and_drive_blocked: true`, `markers_blocked: true`, `backend_games_created: 0`.
- **Аудит секретов (`OVERALL_AUDIT_PASS=1`):** просканированы **69** файлов по обоим пакетам (включая **38** `.exe`/`.dll` и **10** `.pak`/`.utoc`/`.ucas`) + **5** живых трасс -> **`0` секретов** (проверены пароли в ASCII и UTF-16LE, `DATABASE_URL`, `JWT_SECRET`, `postgresql://`, Bearer/JWT-токены, API-ключи Google/OpenAI, GitHub PAT и тестовые email в пакетах).
- **Регрессионные наборы:** UE5 Automation — **575/575 PASSED** (`0 FAILED`, `EXIT CODE: 0`), `admin` Vitest — **9/9 файлов, 172/172 PASSED**, `art-hub:snapshot` — **0 предупреждений**, `pytest tools/s08/test_protocol_version.py` — **1 passed**.
