# Проверка совместимости чернового контракта рига /3

Blender 5.2.2 LTS завершил прогон с кодом 0. Все 11 сценариев дали ожидаемый результат, все исходники найдены. В [сводке](summary.json) записаны профили, даты, пути и SHA-256. [Протокол чтения](readback.json) содержит экспортные замеры и полные отчёты валидатора.

| Сценарии | Результат |
| --- | --- |
| Исправленный Jackalope и Kakodaemon | Риги на 18 и 10 костей прошли `UM_FBX_v1` без предупреждений. После повторного импорта радиус каждой фигуры в покое составил 33,599 UU при лимите 33,6 UU. На вершину приходится до четырёх влияний, невзвешенных вершин нет. |
| Medusa, Arthur, Merlin, Harpy и The Genie | Отчёты валидатора совпали для текущего `/2` и локального `/3` за исключением пути и редакции контракта. |
| Контрольный клип Medusa v2 | Прошёл с обоими контрактами. |
| Два разрешённых старых клипа Medusa | Lunge и terminal DeathSettle прошли с ожидаемыми предупреждениями `skeleton_version` и `armature_object_name`. |
| Старый Lunge как новый v2 | Валидатор ожидаемо отклонил клип по имени арматуры, стороне оружия и направлению фигуры. |

Зафиксированы [базовый `/2`](baseline-rig-contract.json) и [локальный `/3`](overlay-rig-contract.json). Локальная версия добавляет черновое четвероногое семейство и запись Kakodaemon в существующее десятикостное семейство. Контрольный набор с исправленным Джекалопом не включает Волка. Результаты относятся к совместимости ригов и повторному импорту позы покоя. Допуск к производству, H2, игровые клипы этих фигур и проверки в Unreal остаются за пределами прогона.

## Повтор прогона

В рабочей копии должны быть локальные GLB и FBX с хэшами из сводки. Файлы лежат по путям из протоколов [Джекалопа](../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/README.md) и [Какодемона](../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-rig-probe/README.md). Нормализованные FBX создаются заново в рабочем каталоге проверки.

Из корня репозитория скопируйте [скрипт](run-check.py) во внешний каталог и запустите его оттуда. Он сверяет сохранённые входы, держит не более одного процесса Blender и пишет отчёты в каталог рядом со скриптом.

```powershell
$repo = (Get-Location).Path
$archive = Join-Path $repo 'docs/art-pipeline/rig/tabletop-creature-contract-r3-review'
$scratch = 'C:/tmp/rig-contract-r3-review-repeat'
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
New-Item -ItemType Directory -Path $scratch -Force | Out-Null
Copy-Item -LiteralPath "$archive/run-check.py" -Destination "$scratch/run-check.py"
python -B -X utf8 "$scratch/run-check.py" --repo $repo --blender $blender --pinned $archive
```
