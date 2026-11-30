# Персональные музыкальные стинги 9 героев ростера (2026-11-30)

Закрытие музыкального хвоста из [content-follow-up.md](../2026-11-29-roster-adversarial/content-follow-up.md) для последних 9 выпущенных героев без персональных стингов: **Bruce Lee**, **Sherlock Holmes**, **Sinbad**, **Muhammad Ali**, **Achilles**, **Beowulf**, **Little Red**, **Robin Hood**, **Bloody Mary**.

## Источник и генерация

- Сервис: **Google Flow Music** (`https://www.flowmusic.app/`, режим `Instrumental`, 9 отдельных инструментальных сессий по описаниям из `content-follow-up.md`).
- Баланс Flow Music: `30 545 → 30 505` кредитов (`40` кредитов за 9 отдельных треков WAV).
- Полный манифест с `songUrl`, `outputId`, `sha256`, таймкодами нарезок, метриками и `importedSeconds`: [manifest.json](../../../../art/audio-candidates/roster-stings-2026-11-30/manifest.json).
- Скрипт нарезки и мастеринга: [roster_stings.py](../../../../tools/audio/roster_stings.py).

## Состав и стандарты мастеринга (33 SoundWave)

- `9 × 3 = 27` основных стингов: `SELECT` (`2.16 с`), `WIN` (`2.85 с`), `LOSE` (`2.45 с`).
- `6 × 1 = 6` стингов гибели помощника (`SIDEKICK-DOWN`, `1.65 с`) для героев с помощниками: **Sherlock Holmes** (Dr. Watson), **Sinbad** (The Porter), **Achilles** (Patroclus), **Beowulf** (Wiglaf), **Little Red** (Huntsman), **Robin Hood** (Outlaws).
- Формат: `48 000 Гц`, стерео, `16-bit PCM WAV`, `looping = false`.
- Громкость: `-18.13…-17.98 LUFS-I` (цель `-18.0 LUFS-I`), True Peak `-9.70…-3.46 dBTP` (`<= -3.0 dBTP`).
- Разборчивость речи поверх стинга: при приглушении музыки на `-6 дБ` (`FS08MusicDirector::DuckGain`) запас разборчивости VO (`-19.0 LUFS-I`) составляет `+4.98…+5.13 дБ`; на экране выбора героя реплика стартует через `HeroSelectVoiceDelayMs = 2260 мс` (`+100 мс` после окончания стинга `2.16 с`).
- Уникальность: `33/33` уникальных PCM SHA-256.

## Импорт, код и тесты UE5

- Импорт (`ue_import_audio.py`) и проверка (`ue_verify_audio.py`): `33/33` SoundWave в `/Game/Audio/Stings/SW_STG_*`, `loops = 0`, `problems = 0`, отклонение длительности `< 0.02 с`.
- Регистрация банков: [S08StageMagicAudioBankData.inl](../../../../unreal/Unmatched/Source/Unmatched/S08/S08StageMagicAudioBankData.inl) (`+33` банка).
- Задержка реплики выбора героя: [S08AudioCues.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08AudioCues.cpp) (`2260 мс` для всех 9 героев; итого `32/32` выпущенных героя имеют персональные стинги выбора и исхода).
- Автотесты UE (`Unmatched.S08.Audio+Unmatched.S08.HeroesV2+Unmatched.S09+Unmatched.S10`): **`141 passed, 0 failed`** ([S08AudioTests.cpp](../../../../unreal/Unmatched/Source/Unmatched/S08/S08AudioTests.cpp)).
