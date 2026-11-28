# Какодемон · габарит чернового рига в движении

Две поправки плеч сохранили исходный масштаб **94,0303 UU/м** и удержали максимальный радиус Какодемона на **33,599 UU** при пределе **33,6 UU**. В правом жесте к плечу добавили 6° вокруг оси X исходного рига. В наклоне к левому плечу добавили 6° вокруг оси Y. [Поправки поз](pose-corrections.json) · [Повторные измерения](report-corrected.json).

На исправленном движении проверили все 944 665 вершин и 2 833 989 рёбер в 165 замерах, включая общие крайние позы. Правое и левое запястья по отдельности сместились на 77,94 и 20,76 мм по контрольным точкам поверхности. Пассивное запястье в обоих жестах сохранило положение. Все 245 650 закреплённых вершин остались на месте. Рёбра уложились в исходные пороги растяжения.

В отдельной проверке пересечений сравнили предплечья и кисти с корпусом и друг с другом на 45 отсчётах исходных поз и 45 отсчётах исправленных. Пересечений выбранных треугольников нет. В участок входят только треугольники, у которых все три вершины имеют не менее 95% суммарного веса костей этого участка. Результат относится к отсчётам и выбранным участкам. Переходы у плеч и локтей, остальные самопересечения, рабочие клипы и доски Unreal ещё предстоит проверить. [Протокол пересечений](surface-clearance.json).

## Экспорт чернового движения

Исправленные позы собраны в черновой клип длиной 2,8 секунды при 30 FPS. Последовательно идут жест правой рукой, жест левой рукой, наклон, низкая поза и возврат в покой. Клип экспортирован и повторно импортирован в Blender с обычным пресетом `UM_FBX_v1`. Валидатор чернового `/3` подтвердил 10-костную иерархию, неподвижный корень и исходную стойку по краям клипа. Проверка прошла без предупреждений. [Отчёт валидатора](motion-fbx-validator.json).

На 169 отсчётах проверили все 944 665 вершин. Радиус не превысил **33,598996 UU** при прежнем масштабе. Положение 245 650 вершин нижнего витка и подставки сохранилось. Смещения правого и левого запястий по поверхности составили 7,3290 и 1,9525 UU, пассивная рука в обоих жестах оставалась на месте. Совпали индексы 1 889 326 треугольников. Проверка относится к черновому мешу. [Замеры, входы и SHA-256](motion-fbx-readback.json).

[Штатная проверка нижней опоры и контроль ложной фиксации](stock-contact/README.md).

Повтор запускается из основной копии с исходным FBX. Выходной FBX и два отчёта записываются в `$out`.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$probe = 'docs/art-pipeline/rig/kakodaemon-draft-envelope'
$out = 'C:/tmp/tabletop-kakodaemon-motion-repeat'
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$probe/export-draft-motion.py" -- --repo . --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (-not (Get-Content "$out/motion-readback.json" -Raw | ConvertFrom-Json).measurements_pass) { exit 1 }
& $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/validate_clip.py -- "$out/SK_Kakodaemon_1bAnchoredGesture30fps.fbx" --skeleton=UM_ANCHORED_SPIRIT_10_v1 --character=Kakodaemon --expect-fps=30 --expect-duration=2.8 --clip-role=oneshot --root-policy=in_place '--contract=docs/art-pipeline/rig/tabletop-creature-contract-r3-review/overlay-rig-contract.json' "--out=$out/validate-clip.json"
```

После повторного импорта отдельно проверили переходы весов у двух плеч и двух локтей. В выборку вошли треугольники, у которых хотя бы одна вершина имеет 10% веса или больше по обе стороны суставного перехода. С ними сравнили окружающую сетку. За **169 отсчётов** с шагом в полкадра BVH не нашёл пересечений несмежных треугольников ни в одном из четырёх участков. Проверка охватывает эти участки чернового клипа. [Выборка и замеры](joint-clearance.json).

Повтор использует FBX, созданный командой выше.

```powershell
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$probe/check_joint_clearance.py" -- --source "$out/SK_Kakodaemon_1bAnchoredGesture30fps.fbx" --out "$out/joint-clearance.json"
```

На черновике 1b отдельно проверили упрощённую сетку фигуры и самостоятельную подставку. [FBX в игровом бюджете](budget-probe/README.md).

## Исходные позы

В первой пробе тот же FBX просчитали в 85 замерах. Между пятью парами контрольных поз повороты костей интерполировали с шагом 1/16. Радиус измеряли от оси подставки. Сохранённые радиусы крайних поз воспроизвелись с отклонением менее 0,000002 м. [Использованный FBX и позы](../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-rig-probe/README.md) · [Исходные измерения](report.json).

| Движение | Максимальный радиус при масштабе из нейтральной позы, UU |
| --- | ---: |
| Покой → жест правой рукой | 35,485 |
| Покой → жест левой рукой | 33,599 |
| Покой → наклон | 36,219 |
| Наклон → низкая стойка | 36,219 |
| Низкая стойка → покой | 33,599 |

Все 245 650 закреплённых вершин сохранили координаты. При возврате к покою максимальное смещение равно 0 м. Самая низкая подвижная вершина осталась на высоте 0,285013 м, выше оценённой плоскости подставки 0,07 м.

Для исходных поз вписывание в радиус 33,6 UU одним масштабированием потребовало бы 87,2295 UU/м. В исправленном движении сохранили исходный масштаб за счёт правок плеч.

Для повтора нужен исходный `SK_Kakodaemon_AnchoredSpiritDraftProbe.fbx` из `art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-rig-probe/local/` с SHA-256 из отчёта. FBX хранится в основной локальной копии. При запуске из чистого worktree укажите корень основной копии в первом позиционном аргументе `sweep.py` или в `--repo` для `check_clearance.py`.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$probe = 'docs/art-pipeline/rig/kakodaemon-draft-envelope'
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$probe/sweep.py" -- . C:/tmp/tabletop-kakodaemon-readback
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$probe/sweep.py" -- . C:/tmp/tabletop-kakodaemon-readback-corrected --corrections "$probe/pose-corrections.json"
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$probe/check_clearance.py" -- --repo . --out C:/tmp/tabletop-kakodaemon-clearance-recheck
```
