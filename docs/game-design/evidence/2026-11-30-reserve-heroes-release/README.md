# Выпуск 4 резервных героев (Alice, Bigfoot, Ancient Leshen, Angel + Faith) и 100% TabletopMetal

Дата: 2026-11-30. Ветка разработки: `codex/release-reserve-heroes` → интеграция в `fix/admin-panel`.

## 1. Итоги выпуска

| Направление | Было | Стало | Доказательства |
| --- | --- | --- | --- |
| Игровой ростер Win64 (`UmRmRoster`) | 32 героя | **36 героев** (+`Alice`, `Bigfoot`, `Ancient Leshen`, `Angel`) | `S08FlowGameModeUmRoom.cpp` |
| Фигуры в `S08HeroesV2.json` | 62 (59 `TabletopMetal`, 3 `H2LD`, 2 `idleOnly`) | **63/63 `TabletopMetal`**, **`0` `idleOnly`** (+`Faith`, конверсия `BruceLee`/`Angel`/`AncientLeshen`, клипы `Alice`/`Bigfoot`/`Faith`) | [ue-models-report.json](ue-models-report.json), [motion-Alice.json](motion-Alice.json), [motion-Bigfoot.json](motion-Bigfoot.json), [motion-Faith.json](motion-Faith.json) |
| Механики и эффекты карт 4 героев | 19 `UNSUPPORTED` эффектов, баг `heroOnly`, AI stall на `fogChoice` | **`0` `UNSUPPORTED`**, **`0` несовпадений баннеров**, **16/16** партий self-play | [self-play.json](self-play.json), `reserve-heroes-release.spec.ts` |
| Озвучка (`S08VoLinesData.inl`, `/Game/Audio/VO/`) | 32/32 героя, `1 361` строка | **36/36 героев**, **`1 529` строк** (+`168` ElevenLabs `eleven_v4`, Wav2Vec2 median `1.000`, min `0.8837`, 168/168 уникальных PCM) | [voice-script.tsv](voice-script.tsv), [voice-production.json](voice-production.json) |
| Персональные музыкальные стинги (`/Game/Audio/Stings/`) | 123 (32/32 героя) | **139 (36/36 героев)** (+`16` Google Flow Music: `SELECT`/`WIN`/`LOSE`/`SIDEKICK-DOWN` для всех 4 героев, `-18 LUFS-I`, `TP <= -3.0 dBTP`, SNR `+5 дБ`) | [stings-manifest.json](stings-manifest.json) |
| Реестр звука и Арт-хаб | 893 единицы, `1 713` SoundWave | **985 единиц**, **`1 897` SoundWave**, `missingInUe = 0`, `unregistered = 0` | `03-sound-registry.csv`, `04-vo-script.md`, `07-production-log.md` |

## 2. Серверная механика (`backend/`)

- `PARSER_VERSION = 21`: добавлены `matchOngoing` (`Strength of the pack`) и `matchReserveHeroes` для всех 19 ранее неподдерживаемых карт (`Alice`, `Bigfoot`, `Ancient Leshen`, `Angel`).
- Исправлены выявленные в аудите дефекты:
  1. `fighterNameMatches`: добавлены алиасы `leshen` / `the leshen` → `ancient leshen`.
  2. `CombatModifierEffect.heroOnly = true` для `alice` (BIG `+2` / SMALL `+1`) и `ancient-leshen` (`+3`), чтобы бонусы не утекали на помощников (`The Jabberwock`, `Wolf`).
  3. `ONGOING_SCHEME`: `Strength of the pack` остаётся активной без сброса до конца хода без волка в зоне Лешего, лечит Лешего в начале хода и сохраняется при сериализации (`og`).
  4. `VANISH_FIGHTER` + `vanishedReturnDraw` (`vrd`): обобщён возврат скрытого героя (`Vanish into murder`) и исправлен выбор клетки `fogChoice` в `AiDecisionService.decidePending`.
- Прогон `16/16` партий с живой БД на `Marmoreal` и `Sarpedon` ([self-play.json](self-play.json)): `16/16` завершены, `16/16` совпадений хэша повтора, `1 105` раундтрипов сериализации, `56` отклонённых нелегальных ходов, `0` ошибок.

## 3. 3D-фигуры и анимации (`TabletopMetal`, `63/63`)

- **Faith (помощник Angel, `ASSET-FAITH-001`)**: сгенерирована 11-частная H3.5-модель в Tripo Studio (`7898e416-d18e-4ea7-a9b3-cf13eca99a6d`, 75 кредитов), отлита в Blender 5.2 (`44 999` треугольников, высота `44.9965 UU`, подставка `32.448 UU`), оснащена 5-костным ригом (`Rig/SK_Faith_Skeleton`) и 4 боевыми клипами (`Idle`, `LungeAttack` с `S08ContactAnimNotify` на `7/24`, `HitReact`, `DeathSettle`, `supportDrift = 0.0`, `maxR = 10.24 UU`).
- **Alice & Bigfoot**: 5-костный риг, 4 боевых клипа с учётом `tier2`-замечаний (`non-audio-triage.json`), канонические скелеты `Rig/SK_*_Skeleton`, флаг `idleOnly` снят (`0` `idleOnly` во всём реестре).
- **BruceLee, Angel, AncientLeshen**: переведены с `H2LD` на `TabletopMetal` (сатиновое серебро + `T_*_H2LD_N` + окрашенный обод подставки `P1`/`P2`, сохранены канонические скелеты и 4 клипа; масштабы `1.60` / `1.60` / `1.56` в пределах 80% клетки `67.2 UU`).

## 4. Аудио: 168 реплик ElevenLabs `eleven_v4` + 16 стингов Google Flow Music

- Голоса (`tools/audio/elevenlabs_cast.json`, 4 ранее не использованных голоса):
  - `ALICE`: `Lily - Velvety Actress` (`pFZP5JQG7iQjIQuC4Bku`)
  - `BIGFOOT`: `Callum - Husky Trickster` (`N2lVS1w4EtoT3dr4eOWO`)
  - `ANCIENTLESHEN`: `Bill - Wise, Mature, Balanced` (`pqHfZKP75CvOlQylNhV4`)
  - `ANGEL`: `Adam - Dominant, Firm` (`pNInz6obpgDQGcFmaJgB`)
- 168 моно WAV (48 кГц, 16-bit PCM, `-19.5..-18.9 LUFS-I`, `TP <= -3.0 dBTP`, Wav2Vec2 min `0.8837` / median `1.000`, `168/168` уникальных PCM SHA-256; потрачено `5 969` кредитов).
- 16 стерео стингов (48 кГц, `-18.13..-17.97 LUFS-I`, `TP <= -3.46 dBTP`, `SNR +4.97..+5.13 дБ`, `16/16` уникальных SHA-256; Google Flow Music `Instrumental`, потрачено `20` кредитов).
- Все `184` SoundWave импортированы и проверены в UE5 (`AUDIO-IMPORT failed=0`, `AUDIO-VERIFY problems=0`, `Synced 168/168 importedSeconds`), подключены в `S08AudioBankData.inl`, `S08StageMagicAudioBankData.inl`, `S08VoLinesData.inl`, `S08AudioCues.cpp` (`HeroSelectVoiceDelayMs = 2260 мс`), `S08FlowGameModeAudio.cpp`.
