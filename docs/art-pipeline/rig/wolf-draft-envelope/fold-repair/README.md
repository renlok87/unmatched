# Пересечения сетки чернового Волка

Проверили 19 вариантов весов на одном наборе из 40 004 треугольников в 14 контрольных позах. Считали пересечения треугольников без общих вершин. Пара учитывается в каждой позе, где она пересекается. Новые пары определяли относительно исходного FBX до правки весов.

| Вариант | Все пересечения | Новые пары | Максимум за позу |
| --- | ---: | ---: | ---: |
| Исходный черновик | 2 891 | 0 | 478 |
| Первая правка, 1,6 см и 12 итераций | 1 113 | 151 | 276 |
| Сглаживание на 5,3 см за 32 итерации | 371 | 69 | 87 |
| Сглаживание и локальная коррекция правого плеча | **354** | **54** | **73** |

Первая правка дала 151 новую пару, из которых 132 пришлись на правую переднюю лапу. Для последнего варианта использовали 75 вершин этой области и плавное смешивание весов в радиусе 1,2 см. После коррекции в той области осталось 19 новых пар. На шее осталось 27 новых пар. Наибольшая измеренная глубина пересечения новых пар снизилась с 0,109 до 0,025 UU. Правка остаётся черновиком для проверки движения. На рабочей сетке H2 остаётся проверить шею и плечо. [Сглаживание](weight-comparison.json) · [Варианты правого плеча](shoulder-comparison.json) · [Участки первой правки](reference-localization.json) · [Участки после коррекции](finalist-localization.json).

После повторного импорта сохранились точки крепления 18 костей на 60 кадрах, траектории 30 574 вершин лап и подставка. На 237 отсчётах нет предупреждений `skin_stretch`. Радиус составляет **33,599 UU** при пределе **33,6 UU**. Штатные проверки клипа и четырёх опор прошли. Контроль с фиксацией поднятой левой передней лапы дал ожидаемый отказ. [FBX](../../../../../art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-rig-probe/fold-repair/AM_Wolf_DraftMotionProbe_smoothed.fbx) · [Импорт](weight-repair-readback.json) · [Опоры](contacts-authored.json) · [Отрицательный контроль](contacts-overpinned.json) · [Клип](clip-validation.json) · [Коды выхода](exit-codes.json).

## Воспроизведение

Исходный FBX создаётся командой [экспорта чернового движения](../../tabletop-creature-contract-r3-review/animated-draft/README.md). Подставка берётся из [проверки опор](../stock-contact/README.md). Запускайте из корня репозитория. Python для расчёта весов использует NumPy и SciPy. Для повторной проверки используйте новую папку вывода.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$source = 'C:/tmp/tabletop-motion-fbx-probe/verified/AM_Wolf_DraftMotionProbe.fbx'
$base = 'C:/tmp/tabletop-wolf-stock-contact-audit/SM_Wolf_DraftMotionBase.fbx'
$reference = 'art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-rig-probe/AM_Wolf_DraftMotionProbe_smoothed.fbx'
$scripts = 'docs/art-pipeline/rig/wolf-draft-envelope/fold-repair'
$weights = 'docs/art-pipeline/rig/wolf-draft-envelope/weight-repair'
$out = 'C:/tmp/tabletop-wolf-fold-repair-repeat'
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$weights/scan.py" -- --source $source --out $out
python -B "$weights/optimize.py" --scan "$out/scan.npz" --out $out --soft-cut 1 --export-passing-trials
python -B "$scripts/generate.py" --repo . --source $source --scan "$out/scan.npz" --out $out
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$scripts/compare.py" -- --repo . --source $source --reference $reference --out $out
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$scripts/localize.py" -- --repo . --source $source --candidate $reference --choice "$out/r16-i12/choice.npz" --out "$out/reference-localization.json" --mesh-map "$out/mesh-map.npz"
python -B "$scripts/target_shoulder.py" --scan "$out/scan.npz" --out $out
python -B "$scripts/generate.py" --repo . --source $source --scan "$out/scan.npz" --out $out
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$scripts/compare.py" -- --repo . --source $source --reference $reference --out $out --only shoulder --report shoulder-comparison.json
$winning = "$out/r53-i32-shoulder12-a48"
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$scripts/localize.py" -- --repo . --source $source --candidate "$winning/AM_Wolf_DraftMotionProbe_smoothed.fbx" --choice "$winning/choice.npz" --out "$out/finalist-localization.json"
$verified = "$out/verified"
New-Item -ItemType Directory -Path $verified | Out-Null
Copy-Item -LiteralPath "$winning/choice.npz" -Destination $verified
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$weights/apply_and_verify.py" -- --repo . --source $source --out $verified
& "$weights/validate.ps1" -WorkDir $verified -Pedestal $base
```
