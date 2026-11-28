# Веса чернового Волка

В исходном движении предупреждение `skin_stretch` затрагивало до 134 рёбер одновременно. На нескольких швах соседние вершины резко переключались между костями даже при одинаковом доминирующем влиянии. Например, на ребре `261396` вес около 0,22 переходил с задней верхней кости на переднюю нижнюю за 3 мм исходной сетки. [Веса и координаты исходных рёбер](scan.json).

Сгладили веса 4 361 из 202 579 вершин на расстоянии до 1,6 см вдоль сетки от проблемных рёбер. Порог для пятого влияния плавно сводит к нулю слабые веса на границе четырёх групп. После повторного импорта положение всех костей на 60 кадрах, траектории 30 574 вершин лап, подставка и геометрия в исходной позе сохранились. Ни одно ребро в 237 отсчётах не достигло порога предупреждения. Максимальный радиус остался **33,599 UU** при пределе **33,6 UU**. [FBX черновика](../../../../../art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-rig-probe/AM_Wolf_DraftMotionProbe_smoothed.fbx) · [Замеры после импорта](weight-repair-readback.json).

Штатные проверки клипа и четырёх опор прошли без предупреждений. Ложная фиксация поднятой левой лапы по-прежнему даёт ожидаемую ошибку. [Контакты](contacts-authored.json) · [Контроль ложной фиксации](contacts-overpinned.json) · [Проверка клипа](clip-validation.json).

В 14 контрольных позах проверили несмежные треугольники в области изменённых весов. Суммарное число пар по всем позам снизилось с 2 352 до 574. Среди оставшихся пар 151 новая относительно исходного черновика. Суммы учитывают одну пару повторно, если она пересекается в нескольких позах. Этот вариант сохранён как черновая проба. Пересечения предстоит устранить на рабочей сетке H2 до допуска. [Пары по позам](local-intersections.json).

Результаты следующей правки правого плеча и полный набор сравнений доступны в отдельном отчёте. [Пересечения чернового Волка](../fold-repair/README.md).

## Воспроизведение

Исходный FBX создаётся командой [экспорта чернового движения](../../tabletop-creature-contract-r3-review/animated-draft/README.md). Статическая подставка берётся из [проверки опор](../stock-contact/README.md). Для расчёта весов требуется Python с NumPy и SciPy. Команды выполняются из корня репозитория.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$source = 'C:/tmp/tabletop-motion-fbx-probe/verified/AM_Wolf_DraftMotionProbe.fbx'
$base = 'C:/tmp/tabletop-wolf-stock-contact-audit/SM_Wolf_DraftMotionBase.fbx'
$scripts = 'docs/art-pipeline/rig/wolf-draft-envelope/weight-repair'
$out = 'C:/tmp/tabletop-wolf-weight-repair-repeat'
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$scripts/scan.py" -- --source $source --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -B "$scripts/optimize.py" --scan "$out/scan.npz" --out $out --soft-cut 1
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$scripts/apply_and_verify.py" -- --repo . --source $source --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$scripts/check_local_intersections.py" -- --source $source --out $out
if ($LASTEXITCODE -ne 2 -or -not (Test-Path -LiteralPath "$out/local-intersections.json")) { throw 'Ожидалось предупреждение о новых пересечениях' }
& "$scripts/validate.ps1" -WorkDir $out -Pedestal $base
```
