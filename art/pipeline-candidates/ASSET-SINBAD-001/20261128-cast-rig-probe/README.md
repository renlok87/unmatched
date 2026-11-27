# Деформационный риг Синдбада для металлической фигуры

Веса исходного H2LD перенесены на текущую металлическую отливку Синдбада. Сохранены координаты 22 537 вершин, порядок и ориентация 40 687 треугольников и одна секция материала TabletopCast. У рига 17 костей, правая кисть ведёт саблю через `weapon.R`. Для этого меша оставляйте локальную трансформацию `weapon.R` в исходной позе относительно `hand.R`. Сварка отливки связала несколько треугольников ладони и рукояти.

- У нейтрали и трёх проб движения радиус не превысил 33,6 UU. В покое остаётся менее 0,001 UU до границы. Поворот корпуса с отведённым наружу предплечьем достиг 33,711 UU. Для будущих клипов проверяйте огибающую сабли между ключами.
- В пробах смещение подошв составило менее 0,00001 UU. Отклонение сабли и рукояти от жёсткого хвата составило менее 0,00004 UU.
- В отдельном проекте Unreal 5.9 импорт и повторное открытие дали одинаковые 17 костей, 40 687 треугольников и опоры в пределах 0,00005 UU от координат отливки. [Замеры Unreal](../../../../docs/art-pipeline/animation-refs/tabletop-metal/pilot-rig-import/ue-rig-import.json).

[FBX рига](SK_Sinbad_TabletopMetalRigProbe.fbx) · [Замеры и углы проб](rig-probe.json) · [Нейтраль](neutral.png) · [Проба правой руки](sword_arm.png) · [Штатная подставка](../../../../docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/batch-03/exports/Sinbad/SM_Sinbad_TabletopMetal_Base.fbx).

Это технический кандидат для авторинга. Статус в игровом реестре — `idleOnly`. Для подключения нужны выбранные анимации, импорт в игровой проект и приёмка на Marmoreal и Sarpedon.

Воспроизведение в отдельном каталоге.

```powershell
& "$Blender" --factory-startup -b --python-exit-code 1 --python tools/art/tabletop_metal/build_sinbad_rig_probe.py -- --output "$ProbeDir" --render
$name = 'SK_Sinbad_TabletopMetalRigProbe.fbx'
$tracked = "art/pipeline-candidates/ASSET-SINBAD-001/20261128-cast-rig-probe/$name"
if ((Get-FileHash "$ProbeDir/$name").Hash -ne (Get-FileHash $tracked).Hash) { throw 'FBX differs from the tracked candidate' }
& tools/art/tabletop_metal/verify_pilot_rig_import.ps1 -Output "$UnrealProbeDir"
```
