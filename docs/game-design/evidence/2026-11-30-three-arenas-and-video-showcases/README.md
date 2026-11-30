# Релиз 3 новых арен (Baskerville Manor, Sherwood Forest, Soho) и видео-витрин 9 героев (2026-11-30)

## 1. Три новые арены (Фаза 3)

- **Backend + БД (`unmatched` @ `localhost:5433`):**
  - `soho.topology.json` переведён в `status: "authored"`; `SOHO_BOARD_ID = 'cc92745cc858c94223a24c9be'` добавлен в `AUTHORED_BOARD_IDS` (`backend/src/games/default-board.ts`).
  - `seed-env-map-boards.ts --apply` засеял и верифицировал все **5 арен** (`marmoreal`, `sarpedon`, `baskerville-manor`, `sherwood-forest`, `soho`, `ok: true`).
  - Backend Jest (`default-board.spec.ts` + `game.select-board.spec.ts`): **26/26 PASSED**.
- **UE5 Lobby и аудио:**
  - `UmScreenLobby.cpp`: снят флаг-гейт `Soho`, сетка выбора карт при 4–5 доступных аренах перестроена в 2 ряда (3+2) без переносов внутри слов.
  - **Музыка (`6` стерео лупов 48 кГц / 16 бит, Google Flow Music, `5` кредитов):**
    - `MUS-MAP-BASKERVILLEMANOR-{L1,L2}` (сессия `3777e191-a469-419f-8fe0-54b433cdcfa6`, вывод `262036ad-c02b-43a5-8c48-77afd829dd95`, `70.5s`, `-23.0 LUFS-I`, `TP -8.6 dBTP`, стык `0.85 dB`).
    - `MUS-MAP-SHERWOODFOREST-{L1,L2}` (сессия `5bff1781-cd0a-4385-bac1-d847d2e8b8a9`, вывод `df39172f-9671-48fa-be70-bec1ed3cc8a1`, `73.2s`, `-23.0 LUFS-I`, `TP -9.8 dBTP`, стык `1.14 dB`).
    - `MUS-MAP-SOHO-{L1,L2}` (сессия `d097a323-8b48-40da-bb43-3293270672e2`, вывод `871ae25f-554d-4eb3-b18c-3281940a0da7`, `66.9s`, `-23.0 LUFS-I`, `TP -7.4 dBTP`, стык `0.90 dB`).
  - **Эмбиент (`34` стерео SoundWave 48 кГц / 16 бит, чистый DSP-синтез `tools/audio/amb_build.py`):** 6 постелей (`-38..-42 LUFS-I`) и 28 панорамированных спотов (`m_max = -30.0`).
  - Импорт и проверка: `ue_verify_audio.py` -> `total=40, loops=12, problems=0`.
  - Синхронизация Арт-хаба: `03-sound-registry.csv` -> `1 006` записей, `1 937` SoundWave в UE, `missingInUe = 0`, `unregistered = 0`.

### Живые контрольные прогоны арен

| Арена | Board ID | Прогон | Аудио-трейс | Скриншоты |
|---|---|---|---|---|
| **Baskerville Manor** | `c925f5c36344a7239262d4c44` | Живой матч 2 клиентов (`Sherlock Holmes` vs `Jekyll & Hyde`, `35` PNG, `fighters=3/3 v2`) | `MUS-MAP-BASKERVILLEMANOR l1=ok l2=ok`, `AMB map=BASKERVILLEMANOR beds=2 spots=3` | [baskerville-manor-live-hud.png](baskerville-manor-live-hud.png), [baskerville-manor-live-combat.png](baskerville-manor-live-combat.png) |
| **Sherwood Forest** | `c21e8cafc978d16d3f55accd4` | Живой матч 2 клиентов (`Robin Hood` vs `Bigfoot`, `25` PNG, `fighters=7/7 v2`) | `MUS-MAP-SHERWOODFOREST l1=ok l2=ok`, `AMB map=SHERWOODFOREST beds=2 spots=3` | [sherwood-forest-live-robin-hood.png](sherwood-forest-live-robin-hood.png), [sherwood-forest-live-bigfoot.png](sherwood-forest-live-bigfoot.png) |
| **Soho** | `cc92745cc858c94223a24c9be` | Живой матч 2 клиентов (`Jekyll & Hyde` vs `Sherlock Holmes`, `28` PNG, `fighters=3/3 v2`) + `-Bench` (`143.14 FPS`, `0` hitches, `profile=soho-night`) | `MUS-MAP-SOHO l1=ok l2=ok`, `AMB map=SOHO beds=2 spots=3` | [soho-live-hud.png](soho-live-hud.png), [lobby-five-arenas-2row.png](lobby-five-arenas-2row.png) |

## 2. Видео-витрины 9 героев без `showcaseMeshPath` (Фаза 4)

- **Генерация видео (Google Flow, проект `42177db7-2d63-45c1-b203-99e8ae1c7782`):**
  - `Veo 3.1 - Fast` (7 героев): `Angel`, `AncientLeshen`, `SherlockHolmes`, `Bigfoot`, `DrJekyll`, `Alice`, `MrHyde`.
  - `Omni 1.2 Flash` (2 героя): `Yennenga`, `Sinbad` (`Voyager_standing_on_stone_pedestal_ddd35018.mp4`).
  - Цветные референсы для `Alice` и `MrHyde` подготовлены через `image-generator` и приведены к 9:16 студийному фону (`1080x1920`).
- **Транскодирование (`unreal/Unmatched/Content/Movies/Showcases/<Key>.mp4`):**
  - 9 бесшовных зацикленных MP4 (`720x1080` 2:3, `30 fps`, H.264 Main L4.0 `yuv420p`, без звука `-an`, `-movflags +faststart`, кроссфейд `0.65s`, `~3.3s`, суммарно `9.84 МБ`).
  - Контакт-лист всех 9 видео: [showcase-9-videos-contact-sheet.png](showcase-9-videos-contact-sheet.png).
- **Интеграция в UE5:**
  - Включён плагин `WmfMedia`, подключён модуль `MediaAssets`, добавлен `+DirectoriesToAlwaysStageAsNonUFS=(Path="Movies")` в `DefaultGame.ini` и `RuntimeDependencies` в `Unmatched.Build.cs`.
  - `S08HeroesV2.json` / `S08HeroesV2.cpp`: поле `showcaseVideoPath` для всех 9 героев с валидацией относительного пути.
  - `AUmHeroShowcase`: воспроизведение через `UMediaPlayer` + `UMediaTexture` (`NewStyleOutput=true`, `SRGB=true`), бесшовное переключение с 3D-фигуры только после декодирования кадра (`GetWidth() > 16 && GetHeight() > 16`), автоматическая пауза/возобновление при `SetActive`, откат по `-S08ShowcaseV2`.
  - Живые скриншоты экрана выбора героев:
    - Два видео одновременно (`Bigfoot.mp4` + `Alice.mp4`): [room-select-video-bigfoot-vs-alice.png](room-select-video-bigfoot-vs-alice.png).
    - Смешанный режим (`King Arthur` 3D + `Sinbad.mp4` видео): [room-select-mixed-arthur-vs-sinbad.png](room-select-mixed-arthur-vs-sinbad.png).
