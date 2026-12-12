# Джинн · The Genie · №18

**ASSET-THE-GENIE-001** · герой · `TheGenie` · `the-genie` · MAGIC

![Игровая геометрия в трёх обликах](board/renders/04_skins_strip.png)

## Игровая версия

Клиент загружает 17 мешей из `/Game/Experiments/TheGenieModular/Board`. Для каждого комплекта установлен предел **45 000 треугольников вместе с подставкой**. Счётчик учитывает все видимые части, лампу и серьги. Двухъярусная подставка занимает 1 536 треугольников в каждой строке.

| Облик | Студийная фигура | Игровая фигура | В игре с подставкой |
|---|---:|---:|---:|
| Lamp Sovereign | 730 064 | 42 187 | 43 723 |
| Moonlit Vizier | 738 232 | 42 802 | 44 338 |
| Ember Unbound | 681 668 | 41 004 | 42 540 |

[Аудит Blender](work/board_build.json) · [Проверка UE 5.9](work/board_unreal.json) · [Повороты](board/renders/01_turnaround_4views.png) · [Детали](board/renders/02_closeup_head_hands.png) · [Движения](board/renders/03_animations_strip.png) · [Эффекты](board/renders/05_combat_vfx_hittint_dissolve.png) · [Marmoreal 55°](board/renders/06_marmoreal_board_55deg.png)

Упрощение сохраняет веса исходных вершин и границы между участками кожи. На каждой группе прядей прорежены направляющие и поперечные сечения. Для узоров жилета и браслетов тонкие трубки заменены лентами, которые повторяют изгиб основы. В 251 позе проверены кисти, борода, пояс и края одежды. Ошибка привязки лампы и серёг не превышает 0,05 см. Оба [независимых ревьюера](work/board_review.json) сочли модель пригодной для доски. Крупный план выявляет грани на волосах, серьгах и ручке лампы, а также упрощённую чеканку. Баллы SHIP ниже относятся к студийному мастеру.

В [пакете Windows Development](work/game_cook.json) проверены 115 пакетов модели и 42 голосовых записи. Внутри IoStore сверены 202 блока по размеру и BLAKE3. В сборку вошли игровой набор, общий скелет, физика, материалы, текстуры и анимации. Плотные студийные меши и демонстрационный уровень остались в редакторе.

### Кадры из собранного клиента

[Marmoreal · Lamp Sovereign](board/client/classic.png) · [Sarpedon · Moonlit Vizier](board/client/moonlit.png) · [Marmoreal · Ember Unbound](board/client/ember.png)

[Прогон Windows Development](work/game_bench.json) использует пресет High, DX12 и две камеры, K1 и K2×2,5. Для первого и второго комплектов сняты семь поз, для третьего — Idle и Victory. Для сцены с одиночным Джинном скрипт убирает из тестовой расстановки Мерлина. Загружены пять из пяти фигур. Файлы тестовых расстановок читаются с диска. Управляющие данные персонажа, модели и анимации загружаются из игры. Проверка звука проводится отдельно, поскольку режим Bench запускается с `-NoSound`.

Для повторной проверки подготовьте клиент через `tools/s08/package-client.ps1` с отдельной папкой `-StagingRoot`. В переменной `$stage` укажите каталог `Windows` с `Unmatched.exe`. Запустите из папки Джинна.

```powershell
uv run --script scripts/check_cook.py $stage
python -B scripts/bench_board.py $stage "scratch/run-$(Get-Date -Format yyyyMMddHHmmss)"
```

### Озвучка

Для `THEGENIE` в [журнале ElevenLabs](../../../docs/game-design/evidence/2026-11-30-elevenlabs-vo/houdini-genie-wukong-production.json) уже есть 38 фраз с субтитрами и четыре голосовые реакции. Все записаны голосом Pharaoh. Для `ABILITY-01` использован eleven_multilingual_v2, для остальных — eleven_v4. [Чтение SoundWave](work/voice_readback.json) проверяет ссылки и длительность всех 42 монофайлов 48 кГц и уникальность декодированного PCM. [Замер громкости](work/voice_levels.json) дал от −19,3 до −19,0 LUFS, максимальный пик −3,0 dBTP. Исходные WAV и экспорт UE имеют отдельные контрольные суммы. Повторных генераций не было.

## Студийный мастер

[Три комплекта спереди и сзади](renders/04_skins_strip.png)

[Оборот](renders/01_turnaround_4views.png) · [Портрет, ладонь и лампа](renders/02_closeup_head_hands.png) · [Семь поз](renders/03_animations_strip.png) · [Магия, попадание и пепел](renders/05_combat_vfx_hittint_dissolve.png) · [Marmoreal 55°](renders/06_marmoreal_board_55deg.png)

## Как открыть

В [TheGenie.blend](export/TheGenie.blend) выберите в меню View Layer нужный комплект. На общем скелете `ARM_Hero_Master` в Dope Sheet → Action Editor доступны семь клипов. Анимация начинается на кадре 0. Открыв [ролик](export/TheGenie-motion.mp4), можно сравнить все три комплекта в движении. В Unreal Editor откройте `/Game/Experiments/TheGenieModular/L_TheGenieModularShowcase`. После изменения реестра перезапустите клиент, чтобы он прочитал `TheGenie.modular`.

Игровая сцена Blender доступна в [TheGenie_Board.blend](work/TheGenie_Board.blend). Обе сцены Blender, промежуточные FBX и MP4 остаются локальными. Git хранит пакеты UE, сценарии, контракты, рендеры и отчёты. Для генерации с нуля сначала восстановите исходные библиотеки.

## Силуэт и привязка

За основу взят [цветной фронтальный концепт](../../imagegen/concept-the-genie-codex/design/the-genie-front.png). [Вариант настольной миниатюры](../../imagegen/concept-the-genie-tabletop-metal-codex/sheet-the-genie.png) задаёт тюрбан и открытый жилет. В полном исходнике сохранено тело MetaHuman ростом 196 см. В игровом меше оно заканчивается под кушаком. Оттуда к носику лампы спускается цельный объёмный вихрь. Верх вихря движется с тазом. Носик удерживает корневая кость. Изгиб вихря и запаздывание лент задают кости `skirt_f_01` и `skirt_b_01`. Рельеф спиралей перенесён с направляющих на объединённую сетку и сохранён в канале Relief вместе с затенением. Лампа стоит на верхнем ярусе сланца на 21 см от основания. Высота композиции на доске 87,999 UU.

| View Layer | Сменные детали | Blender LOD0 | UE LOD0 |
|---|---|---:|---:|
| classic · Lamp Sovereign | Синяя кожа, чёрный хвост в золотой обойме, гривна, кольца на плечах и алый пояс с кистями | 730 064 | 730 064 |
| moonlit · Moonlit Vizier | Бирюзовая кожа, длинные волосы и раздвоенная борода, тюрбан с камнем, жилет с расклешёнными полами и серебряная отделка | 738 232 | 738 232 |
| ember · Ember Unbound | Огненная палитра, светлые пряди, золотой венец с семью лучами, открытая шея и короткая драпировка пояса | 681 668 | 681 668 |

[Бюджет MetaHuman](../../../docs/art-pipeline/metahuman-poly-budget.json) учитывает тело и все видимые модули с аксессуарами. Предел на комплект 750 000. Значения для UE измерены по импортированным мешам из реестра. Подставка учитывается отдельно, 1 536 из 2 500. Магический импульс и угли — временные эффекты.

## Воспроизведение

Нужны Windows, UE 5.9 с MetaHumanCharacter и собранным UnmatchedEditor, Blender 5.2 с Essentials, Python с Pillow, окружение `tools/art/modular-swarm` с NumPy и SciPy, PowerShell 7. Для аудио нужен ffmpeg, для видео также ffprobe. Этап 08 собирает закреплённую версию meshoptimizer с помощью Visual Studio C++ x64 и Windows SDK. [Журнал клипов Fab](work/animation_metrics.json) указывает имена архивов, файлов внутри ZIP и SHA-256. Поместите исходные архивы в Downloads или задайте каталог `THEGENIE_FAB`. Сканированные материалы из [библиотеки CC0](../../material-library/cc0-raw) перечислены в [палитрах](contract/lookdev_bible.json). Запуск из каталога модели.

```powershell
pwsh -NoProfile -File scripts/build.ps1 -CheckOnly -Motion
pwsh -NoProfile -File scripts/build.ps1 -Motion
```

Чтобы начать с готовых FBX, укажите `-From 4`. Если мастер уже собран и проверен, `-From 8` пересоберёт игровые меши и проверит звук. Этапы 08–12 выполняются перед синхронизацией реестра. Без `-Motion` сборка пропускает видео. Этап 00 работает в собственном временном проекте `%TEMP%\TempTheGenieMH`. Для одновременной работы с другими сеансами Unreal этапы 04, 05, 07 и запись видео используют `-Multiprocess`. Этап 06 меняет только поле `modular` Джинна в S08HeroesV2.json. Повторная сборка не выдаёт новый вердикт приёмки. Проверка `--approved` сверяет десять исходных изображений с просмотренной версией.

```powershell
python -B scripts/06_sync_s08_heroes_v2.py --check
python -B scripts/test_board.py
python -B scripts/board_check.py --local --release
python -B scripts/macro_qa.py
python -B scripts/check_evidence.py --local --preview --approved
..\..\..\admin\node_modules\.bin\vite-node.cmd scripts/check_art_hub.ts --local
```

## Проверки от 12 декабря 2026 года

[Blender](work/blend_qa_audit.json) и [холодное чтение в UE](work/ue5_qa_audit.json) дали **PASS, 0 P0**.

- [Экспорт MetaHuman](contract/metahuman_export/metahuman_export_report.json) из UE 5.9. Body_LOD0 и Head_LOD1, [шов шеи](work/weld.json) замкнут на 92 из 92 вершин у обеих сеток. Запекание Normal и AO в 2048² на цельном теле, детали кожи Lookdev_UHM в 4096² и профиль Burley `SSP_TheGenie_Skin`.
- [Две причёски, борода, брови и ресницы](work/hair.json) из Blender Essentials с атласом 2048². Для [кушака](work/cloth.json) использованы Cloth и Collision. В Idle на кадре 15 минимальный зазор 12,872 мм. При проверке 251 позы не найдено пересечений кистей с головой, раздвоенной бороды с торсом и кистями, кушака с торсом. В тех же позах по отдельности проверены жилет, длинные и короткие ленты. Для каждого из трёх модулей — 0 пересечений с вихрем. На стыке носика лампы и вихря подтверждён контакт сеток.
- [Проверка переносимости](work/portable_qa_audit.json) после переоткрытия Blender подтвердила 35 упакованных изображений. Выгружены 14 скелетных мешей, 5 статических и 7 клипов FBX. В UE все 19 мешей закреплены на LOD0, 45 текстур с `never_stream`, две точки крепления с ошибкой 0 см. Шейдеры используют CPD 12 для попадания, 13 и 14 для растворения.
- Сверены 17 319 положений костей в UE и Blender. Максимальное отклонение 0,011911 см. Idle длится 60 кадров, 2,5 с. Ключ максимального выноса ладони и единственный `US08ContactAnimNotify` совпадают на кадре 7 при 24 кадрах/с. [Проверка видео](work/motion_preview_audit.json) включает 244 кадра и семь глав.
- [Marmoreal](work/marmoreal_board_audit.json) снята рядом с Королём Артуром и Медузой под углом 55°. В этой копии проекта уровень находится в `/Game/S08/S08Arena`. Карта открывалась без сохранения, её SHA-256 не изменился. Успешно прошли тесты Unreal `Unmatched.S08.HeroesV2.Registry` и `Unmatched.S08.Modular.Registry`.

[Слепая приёмка, раунд 14](work/blind_review.json) — **SHIP**. По разрешению пользователя два GPT-ревьюера в свежих контекстах видели четыре концепта и шесть листов UE. Оценка xhigh **8,86**, high **8,87**. Оба дали 0 P0. На крупном плане видны параллельные пряди у края бороды. Светлые волосы рядом с короной местами зернятся. В защите кулак частично перекрывает лицо. Ревьюеры оценивали отдельные позы. Движение проверялось отдельно по костям и кадрам ролика.

[Анатомический бриф](BLENDER_CHARACTER_BRIEF.md) · [Контракт](contract/character_breakdown.json) · [Текстуры](work/materials.json) · [Next Level](../../../docs/art-pipeline/modular-next-level.json)
