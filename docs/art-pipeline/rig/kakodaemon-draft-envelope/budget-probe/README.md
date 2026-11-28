# Какодемон · черновая сетка в игровом бюджете

Цельный черновик 1b содержал **1 889 326 треугольников**. Отделили дым от подставки на высоте 6,55 UU, закрыли сечение и выдали три FBX. У фигуры **44 968 треугольников**, у отдельной подставки **508** при лимитах 45 000 и 2 500. Оба меша после повторного импорта замкнуты, каждый состоит из одной связной части. [Фигура](../../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-budget-probe/SK_Kakodaemon_BudgetProbe.fbx) · [Подставка](../../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-budget-probe/SM_Kakodaemon_BudgetProbe_Base.fbx) · [Черновой клип](../../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-budget-probe/AM_Kakodaemon_BudgetProbe.fbx) · [Сборка и SHA-256](build-readback.json).

После упрощения одна вершина выходила за радиус 33,6 UU на 0,0041 UU. Её сдвинули к оси на 0,013 UU. У восьми вершин перехода между дымом и левой рукой восстановили положение и веса по исходной сетке. Затем развернули общую диагональ двух треугольников с сохранением всех вершин и весов. [Локализация](defect-vertices.json) · [Проба диагоналей](edge-trials.json) · [Сравнение правок](reduction-trials.json).

В **169 отсчётах** с шагом в полкадра радиус вокруг корня не превысил **33,591 UU**. Во взвешенных переходах обоих плеч и локтей пересечений несмежных треугольников нет. Смещение 2 464 закреплённых вершин менее 0,000025 UU, отклонение точек костей от исходного движения менее 0,0001 UU. Предупреждений о растяжении нет. Штатные проверки скелета, клипа и опоры прошли без предупреждений. Ложная фиксация правой кисти дала ожидаемый отказ. [Проверка 169 отсчётов](budget-verify.json) · [Опора](contacts-authored.json) · [Контроль ложной фиксации](contacts-overpinned.json) · [Скелет](mesh-validation.json) · [Клип](clip-validation.json).

На 24 ортографических сравнениях в четырёх позах минимальное совпадение силуэтов составило **99,79%** по площади объединения масок. В расчёт входит тело выше среза подставки. Черновая сетка проверена в Blender. Основная геометрия Tripo, производственный допуск рига, материалы и проверка на двух досках предстоят отдельно. [Силуэты](silhouette-readback.json).

## Воспроизведение

Подготовьте [нормализованный черновой FBX](../README.md#экспорт-чернового-движения) и запустите команды из корня репозитория. Пустой рабочий каталог на D: хранит промежуточные файлы.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$archive = 'docs/art-pipeline/rig/kakodaemon-draft-envelope/budget-probe'
$source = 'C:/tmp/tabletop-kakodaemon-motion-repeat/SK_Kakodaemon_1bAnchoredGesture30fps.fbx'
$out = 'D:/CodexScratch/unmatched/kakodaemon-budget-probe-repeat'
New-Item -ItemType Directory -Path "$out/temp" -ErrorAction Stop | Out-Null
$env:TEMP = "$out/temp"
$env:TMP = "$out/temp"
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$archive/build.py" -- --repo . --source $source --out "$out/first"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Copy-Item -LiteralPath "$archive/defect-vertices.json" -Destination "$out/first" -ErrorAction Stop
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$archive/patch.py" -- --repo . --source $source --initial "$out/first" --out "$out/patches" --method both
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$archive/diagonal.py" -- --repo . --initial "$out/patches/both" --out "$out/final"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$archive/verify.py" -- --repo . --source $source --out "$out/final"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (-not (Get-Content -LiteralPath "$out/final/budget-verify.json" -Raw | ConvertFrom-Json).passed) { exit 1 }
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$archive/silhouette.py" -- --source $source --out "$out/final"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pwsh -NoProfile -File "$archive/validate.ps1" -WorkDir "$out/final"
exit $LASTEXITCODE
```
