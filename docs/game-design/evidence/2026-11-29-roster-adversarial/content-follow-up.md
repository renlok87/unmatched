# Доработка ресурсов выпущенного ростера

[Исходное ревью и перечень дефектов](README.md)

## Фигуры

Набор охватывает Синдбада, Носильщика, Шерлока Холмса, Патрокла, Охотника, Робина Гуда, Кровавую Мэри, Красную Шапочку, Разбойников и Виглафа. В реестре Разбойники используют ключ `LittleJohn`. 2026-11-30 дополнительно анимированы `Alice`, `Bigfoot` и новая фигура `Faith`, а `BruceLee`, `Angel` и `AncientLeshen` переведены в `TabletopMetal` — в `S08HeroesV2.json` теперь **63/63 `TabletopMetal`** и **`0` `idleOnly`**. [Выпуск резервных героев](../2026-11-30-reserve-heroes-release/README.md)

Синдбад использует существующий 17-костный риг с привязкой сабли к правой кисти. Для остальных фигур добавлены суставы на меши принятых металлических отливок. Используются существующие подставки и материалы. Опоры проверены на кадрах и полукадрах. У Красной Шапочки подготовка выпада начинается с поворота головы, после чего топор движется внутрь допустимого радиуса. [Замеры и результаты импорта](animation-proof.json)

Каждая фигура имеет Idle, LungeAttack, HitReact и DeathSettle. Контакт выпада приходится на кадр 7 при частоте 24 кадра/с. В Win64 найдены все 70 ресурсов, в том числе 40 клипов. Клиент поставил все десять фигур в каждую из четырёх поз на обеих досках с металлическими материалами. Прошли 39 тестов Unreal и повторный прогон 48 серверных партий с теми же итогами журналов. [Состав Win64](animation-package-proof.json) · [Трассы поз](animation-board-proof.json) · [Marmoreal](animation-marmoreal.jpg) · [Sarpedon](animation-sarpedon.jpg)

Коммит с анимациями `79a412f12` интегрирован в локальную `fix/admin-panel`. Редактор пересобран, проверенный клиент Win64 перенесён в основной checkout с тем же отпечатком исходников.

## Озвучка

Для каждого из 18 героев требуется 42 отдельных файла. Реплики записываются на английском и привязываются к EN/RU субтитрам. Набор покрывает выбор героя, начало партии и хода, атаку, защиту, схему, эффект способности и открытых карт, потерю здоровья, поражение, победу и реакции без слов. Звуки закрытого решения одинаковы для обоих игроков до его раскрытия.

| Персонаж | Характер голоса и игровой повод |
| --- | --- |
| Bruce Lee | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки `ability-bruce-lee-move-`, prefix-карт Jeet Kune Do и `HeroSelectVoiceDelayMs` (`2260 мс`). [bruce-ali-sherlock-sinbad-production.json](../2026-11-30-elevenlabs-vo/bruce-ali-sherlock-sinbad-production.json) |
| Sherlock Holmes | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки дедукции, карт Ватсона и `HeroSelectVoiceDelayMs` (`2260 мс`). [bruce-ali-sherlock-sinbad-production.json](../2026-11-30-elevenlabs-vo/bruce-ali-sherlock-sinbad-production.json) |
| Sinbad | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки манёвра, prefix-карт Voyage и `HeroSelectVoiceDelayMs` (`2260 мс`). [bruce-ali-sherlock-sinbad-production.json](../2026-11-30-elevenlabs-vo/bruce-ali-sherlock-sinbad-production.json) |
| Muhammad Ali | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки ауры Sting Like a Bee, карт и `HeroSelectVoiceDelayMs` (`2260 мс`). [bruce-ali-sherlock-sinbad-production.json](../2026-11-30-elevenlabs-vo/bruce-ali-sherlock-sinbad-production.json) |
| Achilles | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки ауры ярости после Патрокла, карт и `HeroSelectVoiceDelayMs` (`2260 мс`). [achilles-beowulf-red-robin-production.json](../2026-11-30-elevenlabs-vo/achilles-beowulf-red-robin-production.json) |
| Beowulf | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки счётчика `RAGE`, карт и `HeroSelectVoiceDelayMs` (`2260 мс`). [achilles-beowulf-red-robin-production.json](../2026-11-30-elevenlabs-vo/achilles-beowulf-red-robin-production.json) |
| Little Red | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки смены `BASKET`, prefix-карт и `HeroSelectVoiceDelayMs` (`2260 мс`). [achilles-beowulf-red-robin-production.json](../2026-11-30-elevenlabs-vo/achilles-beowulf-red-robin-production.json) |
| Robin Hood | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки `ability-robin-hood-move-`, карт отряда и `HeroSelectVoiceDelayMs` (`2260 мс`). [achilles-beowulf-red-robin-production.json](../2026-11-30-elevenlabs-vo/achilles-beowulf-red-robin-production.json) |
| Bloody Mary | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки третьего действия, карт зеркала и `HeroSelectVoiceDelayMs` (`2260 мс`). [jekyll-yennenga-mary-production.json](../2026-11-30-elevenlabs-vo/jekyll-yennenga-mary-production.json) |
| Jekyll & Hyde | Готово: 42 SoundWave (ElevenLabs `eleven_v4`, раздельные голоса `DRJEKYLL` 23 + `MRHYDE` 19), привязки смены формы, карт и `HeroSelectVoiceDelayMs` (`2000 мс`). [jekyll-yennenga-mary-production.json](../2026-11-30-elevenlabs-vo/jekyll-yennenga-mary-production.json) |
| Yennenga | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки возврата лучника, `yennenga-damage:`, карт и `HeroSelectVoiceDelayMs` (`2000 мс`). [jekyll-yennenga-mary-production.json](../2026-11-30-elevenlabs-vo/jekyll-yennenga-mary-production.json) |
| Sun Wukong | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки призыва клона, `Any`-карт с `SUNWUKONGCLONE` и `HeroSelectVoiceDelayMs` (`2000 мс`). [houdini-genie-wukong-production.json](../2026-11-30-elevenlabs-vo/houdini-genie-wukong-production.json) |
| Harry Houdini | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки побега по усилению, карт Бесс и `HeroSelectVoiceDelayMs` (`2000 мс`). [houdini-genie-wukong-production.json](../2026-11-30-elevenlabs-vo/houdini-genie-wukong-production.json) |
| The Genie | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки сделки `genie-wish:`, карт и `HeroSelectVoiceDelayMs` (`2000 мс`). [houdini-genie-wukong-production.json](../2026-11-30-elevenlabs-vo/houdini-genie-wukong-production.json) |
| Blackbeard | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки расходов дублонов и выкупа, `HeroSelectVoiceDelayMs` (`2260 мс`). [voice-production.json](../2026-11-29-blackbeard-pandora/voice-production.json) |
| Pandora | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки открытия без раскрытия закрытого предпросмотра, `HeroSelectVoiceDelayMs` (`2260 мс`). [voice-production.json](../2026-11-29-blackbeard-pandora/voice-production.json) |
| Nikola Tesla | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки катушек и карт, `HeroSelectVoiceDelayMs` (`2260 мс`). [tesla-goldenbat-production.json](../2026-11-30-elevenlabs-vo/tesla-goldenbat-production.json) |
| Golden Bat | Готово: 42 SoundWave (ElevenLabs `eleven_v4`), привязки ауры, карт и схем, `HeroSelectVoiceDelayMs` (`2260 мс`). [tesla-goldenbat-production.json](../2026-11-30-elevenlabs-vo/tesla-goldenbat-production.json) |

Сценарии, банки (`38` групп, `84` строки EN/RU), маршруты событий, исправленные Nanite-материалы и все `84` SoundWave Blackbeard и Pandora (ElevenLabs `eleven_v4`, `48 kHz mono`, `-19.4..-18.9 LUFS-I`, `TP <= -3.0 dBTP`, Wav2Vec2 `min 0.9091 / median 1.00`, `84/84` уникальных PCM) импортированы и интегрированы в `fix/admin-panel`, включая `HeroSelectVoiceDelayMs` (`2260 мс` под стинги `2,16 с`).

## Музыка

Для каждой строки нужна инструментальная сессия Google Flow Music. Три короткие вариации одного мотива идут на выбор героя, победу и поражение. В готовой сборке проверяются путь ресурса, три разных события и разборчивость диктора поверх стинга.

| Персонаж | Sound description |
| --- | --- |
| Bruce Lee | Dry woodblock pulse and pizzicato strings, a quick two-note contour with stops and sudden accents. Three sparse chamber stings, opening call, resolved victory, quiet suspended defeat. Instrumental with no vocal sounds. |
| Sherlock Holmes | A bass clarinet question and its pizzicato violin answer, restrained London chamber palette. Three short variations on the same four notes, elegant reveal, decisive solution, unresolved clue. Instrumental. |
| Sinbad | Light frame drum, oud and plucked strings with a rising four-note voyage figure. Three short cadences on that figure, departure, safe arrival and an open-ended return. Instrumental. |
| Muhammad Ali | Dry upright bass and brushed snare with a compact brass response, nimble measured footwork. Three clean stings, entrance, a bright resolution and a soft interrupted cadence. Instrumental. |
| Achilles | A three-note low horn call with dry hand drums and bowed bass. Three restrained cadences on the call, resolve, triumph and a grave suspended ending. Instrumental. |
| Beowulf | Bowed low strings, wooden drum and a narrow open fifth, a short descending motif. Three distinct cadences, summons, victory and a bare fading close. Instrumental. |
| Little Red | A clear high flute turn answered by low pizzicato, wood and dark forest air. Three compact variations, curiosity, a bright lift and an unresolved minor ending. Instrumental. |
| Robin Hood | Nimble recorder and plucked lute over a soft frame drum, an arched four-note woodland signal. Three brief stings, call, confident answer and a quiet falling echo. Instrumental. |
| Bloody Mary | Bowed glass and low strings, slow footsteps and a distinctive three-note contour. Three clean short cadences, appearing, resolved dark chord and silence after an unfinished phrase. Instrumental. |

Озвучка всех 18 недостающих героев (`18 × 42 = 756` моно-файлов 48 кГц 16-bit PCM с EN/RU субтитрами, 19 уникальных голосов ElevenLabs `eleven_v4` с раздельными голосами `DRJEKYLL`/`MRHYDE`, `-19 LUFS-I`, `TP <= -3.0 dBTP`, верификация Wav2Vec2 и 100% уникальные PCM SHA-256) и все 9 персональных музыкальных стинг-наборов Google Flow Music (`27` `SELECT`/`WIN`/`LOSE` + `6` `SIDEKICK-DOWN` = `33` стерео-файла 48 кГц, `-18 LUFS-I`, `TP <= -3.0 dBTP`, запас разборчивости VO `+5 дБ`, [отчёт](../2026-11-30-roster-stings/README.md)) завершены, импортированы в UE5 (`1361` зарегистрированная строка VO, `123` стинга в `/Game/Audio/Stings/`, 32/32 выпущенных героев полностью озвучены и оснащены персональными стингами), синхронизированы в Арт-хабе (`893` единицы в `03-sound-registry.csv`, `1713` SoundWave, `0` незарегистрированных) и интегрированы в `fix/admin-panel`.
