# Проба весов у правого бедра Джекалопа

В предыдущей правке 410 из 472 новых пересечений затрагивали правую заднюю лапу и соседний участок подбрюшья. Сравнили 57 вариантов на одном наборе из 5 166 треугольников в 18 позах. Пару считали в каждой позе, где она пересекалась. Новые пары определяли относительно версии с первой локальной правкой на 40 вершинах. [Локализация](reference-localization.json) · [Сравнение весов](trials.json).

| Вариант | Все пары | Новые пары | Максимум пар за позу |
| --- | ---: | ---: | ---: |
| Первая локальная правка | 2 528 | 0 | 282 |
| Текущая проба весов | 1 684 | 472 | 212 |
| Проба правого бедра | **753** | **429** | **83** |

Вокруг 161 вершины на правом бедре и подбрюшье смешали веса с влиянием верхней кости правой задней лапы и таза в пропорции 75 к 25. Доля смешивания достигает 85% и плавно сходит к нулю на расстоянии 2,3 см вдоль сетки. Максимальное измеренное пересечение новых пар по плоскостям треугольников выросло с **0,116 до 0,168 UU**. Вариант сохранён для проверки будущей рабочей сетки H2. [Пары по позам](local-intersections.json) · [Локализация последней пробы](final-localization.json).

При повторном импорте радиус остался **33,599 UU** при пределе **33,6 UU**. Сохранились геометрия в исходной позе, положение костей и траектории 44 037 вершин лап на 60 кадрах. За 237 отсчётов предупреждений о растяжении нет. Контакты всех четырёх опор и проверка клипа прошли. Контроль с фиксацией поднятой левой передней лапы вернул ожидаемый отказ. [FBX](../../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/fold-study/AM_TheJackalope_DraftMotionProbe_refined.fbx) · [Замеры после импорта](weight-repair-readback.json) · [Опоры](contacts-authored.json) · [Контроль](contacts-overpinned.json) · [Клип](clip-validation.json).

## Повтор проверки

Подготовьте входной FBX, статическую подставку и интервалы контакта из [первой правки весов](../stock-contact/README.md). Сохранённый набор весов содержит проверенную область сравнения. Команды из корня репозитория воссоздают FBX и повторяют проверки в новой папке. [Веса и область сравнения](choice.npz).

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$prior = 'C:/tmp/tabletop-stock-support-repeat'
$source = "$prior/AM_TheJackalope_DraftMotionProbe_ventral-skin-r1_aligned.fbx"
$shared = 'docs/art-pipeline/rig/wolf-draft-envelope/weight-repair'
$checks = 'docs/art-pipeline/rig/jackalope-draft-envelope/weight-repair'
$archive = 'docs/art-pipeline/rig/jackalope-draft-envelope/fold-study'
$out = 'C:/tmp/tabletop-jackalope-fold-study-repeat'
New-Item -ItemType Directory -Path $out -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath "$archive/choice.npz" -Destination $out -ErrorAction Stop
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$shared/apply_and_verify.py" -- --repo . --source $source --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$checks/compare.py" -- --source $source --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
pwsh -NoProfile -File "$checks/validate.ps1" -WorkDir $out -PreviousContactInputs $prior
```
