# Переходы весов на подбрюшье чернового Джекалопа

У предыдущей правки оставалось предупреждение `skin_stretch`. Оно затрагивало 97 рёбер, до 80 за кадр. Сгладили веса 1 775 вершин в радиусе 2,6 см от этих рёбер вдоль сетки. Сетка в исходной позе, 18 костей на 60 кадрах, траектории 44 037 вершин лап и подставка сохранились. После повторного импорта предупреждений о растяжении в 237 отсчётах нет. Максимальный радиус **33,599 UU** укладывается в предел **33,6 UU**. [FBX](../../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/weight-repair/AM_TheJackalope_DraftMotionProbe_refined.fbx) · [Поиск рёбер](scan.json) · [Параметры правки](choice.json) · [Замеры](weight-repair-readback.json).

Жёсткая фиксация поднятой левой передней лапы дала ожидаемый отказ. Авторские интервалы четырёх опор и штатная проверка клипа прошли без предупреждений. [Опоры](contacts-authored.json) · [Отрицательный контроль](contacts-overpinned.json) · [Проверка клипа](clip-validation.json) · [Коды выхода](exit-codes.json).

В 18 контрольных позах число пересечений рядом с изменёнными весами снизилось с **1 991 до 1 147**. Среди оставшихся пересечений **472** новые относительно предыдущих весов. Суммы учитывают пары в каждой позе, где они пересекаются. Вариант остаётся черновой пробой для рабочей сетки H2. [Пары по позам](local-intersections.json).

Отдельная проба у правого бедра уменьшила число пересечений и уточнила участки с наибольшей глубиной. [FBX и сравнение 57 вариантов](../fold-study/README.md).

## Воспроизведение

Подготовьте FBX первой правки и подставку по [проверке четырёх опор](../stock-contact/README.md). Приведённые команды используют NumPy и SciPy, запускаются из корня репозитория и пишут в новую папку.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$prior = 'C:/tmp/tabletop-stock-support-repeat'
$source = "$prior/AM_TheJackalope_DraftMotionProbe_ventral-skin-r1_aligned.fbx"
$shared = 'docs/art-pipeline/rig/wolf-draft-envelope/weight-repair'
$repair = 'docs/art-pipeline/rig/jackalope-draft-envelope/weight-repair'
$out = 'C:/tmp/tabletop-jackalope-weight-repair-repeat'
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$shared/scan.py" -- --source $source --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -B "$shared/optimize.py" --scan "$out/scan.npz" --out $out --soft-cut 0.8 --radii-cm 2.6 --iterations 16 --lock-paw-influences
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$shared/apply_and_verify.py" -- --repo . --source $source --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$repair/compare.py" -- --source $source --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pwsh -NoProfile -File "$repair/validate.ps1" -WorkDir $out -PreviousContactInputs $prior
```
