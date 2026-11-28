# Какодемон · проверка неподвижной опоры

Штатный валидатор контактов проверил 85 кадров чернового FBX. Все 245 650 вершин нижнего витка и подставки остались на месте. В их числе 108 653 вершины выше границы подставки. Выборка совпала с нейтральной сеткой, использованной при экспорте клипа. Проверки смещения опоры и растяжения прошли без предупреждений. [Основной отчёт](contacts-authored.json) · [Подготовка и хэши](prep-readback.json).

Движение проверялось на цельном черновом меше. Поверхность подставки для сравнения извлечена из его треугольников ниже порога 0,07 м исходной модели. Индексы треугольников сохранились, максимальное смещение вершины после повторного импорта составило 0,000000048 м. Штатный валидатор определил верх поверхности на высоте 6,449 см. Проверка проникновения подтверждает, что глубина не выросла относительно первого кадра. Абсолютные зазоры и деформации на раздельных сетках потребуют проверки на этапе H2.

В контрольном прогоне правую кисть временно объявили опорой на кадре 11 FBX. Валидатор выдал единственную ошибку `support_slide_hand.R`. Смещение составило **10,042 UU** при пределе **0,470 UU**. Остальные проверки и измерения по кадрам совпали. [Контрольный отчёт](contacts-hand-overpinned.json) · [Сводка](summary.json).

## Воспроизведение

Нормализованный FBX создаётся по [инструкции экспорта](../README.md#экспорт-чернового-движения). В `--draft-root` укажите рабочую копию с исходным FBX рига из этой инструкции. Скрипт сверяет оба исходных файла по SHA-256.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$draftRoot = 'C:/Users/ren/WebstormProjects/unmached/unmached'
$source = 'C:/tmp/tabletop-kakodaemon-motion-repeat/SK_Kakodaemon_1bAnchoredGesture30fps.fbx'
$evidence = 'docs/art-pipeline/rig/kakodaemon-draft-envelope/stock-contact'
$validator = 'tools/tripo-pipeline/anim/clip_contact_check.py'
$out = 'C:/tmp/tabletop-kakodaemon-stock-contact-repeat'

& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$evidence/prepare-inputs.py" -- --repo . --draft-root $draftRoot --source $source --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Copy-Item -LiteralPath "$evidence/prepare-inputs.py" -Destination "$out/prepare-inputs.py"

& $blender --background --factory-startup --threads 4 --python $validator -- $source "--spec=$out/clip-contact-spec.json" --clip=DraftAnchoredGesture "--out=$out/contacts-authored.json"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $blender --background --factory-startup --threads 4 --python $validator -- $source "--spec=$out/clip-contact-spec-negative.json" --clip=DraftAnchoredGesture "--out=$out/contacts-hand-overpinned.json"
if ($LASTEXITCODE -ne 1) { throw 'Ожидалась ошибка ложной опоры' }

python -B -X utf8 "$evidence/check-reports.py" $out
```
