# Пакеты четырёх анимаций Какодемона для проверки на досках

Четыре проверенные пробы H2 продублированы под игровыми именами `AM_Kakodaemon_Idle`, `AM_Kakodaemon_LungeAttack`, `AM_Kakodaemon_HitReact` и `AM_Kakodaemon_DeathSettle` в каталоге `/Game/PipelineCandidates/Kakodaemon/H2Anim/`. В двух отдельных процессах Unreal сравнение с исходными пробами дало точное совпадение всех 8 640 локальных и мировых трансформаций десяти костей на 432 позах с шагом в четверть кадра. Клипам соответствуют 60, 14, 12 и 21 интервал при 24 кадрах/с. [Пакеты и пути](preflight-verified.json) · [Первый запуск](unreal-import.json) · [Повторное открытие](unreal-readback.json).

На этом этапе выполнена подготовка пакетов, число запусков досок равно нулю. Предыдущий тест DeathSettle использован как источник соответствия меша и скелета. [Протокол предыдущего теста](../DeathSettle/h2-trial/board-check/board-swap-receipt.json).

## Проверка архива

Запустите `python scripts/verify_archive.py` из этой папки. Аргумент `--repo <полный-checkout>` дополнительно проверяет меш и скелет из проекта. [Хэши файлов, исходных протоколов и зависимостей](run.json).

Для повторной проверки в Unreal 5.9 подготовьте новый внешний каталог `kakodaemon-four-clips-board-preflight/ue`. Скопируйте туда `scripts/CreatureMotionPreview.uproject` и `scripts/prepare_board_paths_ue.py`. Заполните его `Content` мешем и скелетом из `frozenProjectInputs` в манифесте. Поместите четыре исходных `_FlowCueTrial.uasset` из соседних `h2-trial/preview-package` в `Content/PipelineCandidates/Kakodaemon/H2Anim`. Используйте указанные в манифесте хэши и исходные относительные пути. Канонические имена на этапе дублирования должны быть свободны.

Для повторного открытия именно архивных двоичных пакетов дополнительно скопируйте содержимое `runtime-packages` в тот же `H2Anim` и положите `unreal-import.json` рядом с проектом. Запустите сценарий в фазе `readback`. Для нового дублирования запустите сначала фазу `import`, затем `readback` в отдельном процессе. Сценарий проверяет изолированный путь проекта и точные хэши всех входов.

```powershell
$env:KAKODAEMON_BOARD_ADAPTER_PHASE = 'readback'
& $editorCmd $project '-run=pythonscript' "-script=$script" -NullRHI -NoSharedDDC -Unattended -NoCompile -NoLiveCoding -NoSound
```

Переменные в примере указывают на `UnrealEditor-Cmd.exe`, изолированный `.uproject` и его `prepare_board_paths_ue.py`. Если измерение повторяют на той же станции, задайте отдельный каталог `UE_LocalDataCachePath` внутри scratch.
