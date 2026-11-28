# Волк · проверка четырёх опор штатным валидатором

Нормализованный черновой FBX проверен в Blender 5.2.2 LTS. Все четыре опоры прошли проверку на заданных интервалах. Наихудшее смещение составило **0,0000449422 UU** при пороге **0,3212 UU**. Проверки проникновения в подставку и выхода ниже плоскости прошли. Верх подставки по штатному замеру находится на высоте **3,029 см**. [Основной отчёт](contacts-authored.json) · [Сводка](summary.json).

Подставку выгрузили отдельным статическим мешем в исходных мировых координатах. При обратном импорте сохранились 11 577 вершин и индексы всех 23 126 треугольников. Максимальное смещение вершины составило 0,000000041 м. На каждой подошве использованы вершины с весом на соответствующей кости не ниже 0,999 в полосе 0,516 мм от самой нижней выбранной вершины. [Хэши и замеры подготовки](prep-readback.json).

| Опора | Кадры FBX от 1 включительно | Кадры в отчёте от 0 включительно | Вершины |
| --- | --- | --- | ---: |
| Левая передняя | 1–32, 50–60 | 0–31, 49–59 | 476 |
| Правая передняя | 1–41, 59–60 | 0–40, 58–59 | 514 |
| Левая задняя | 1–60 | 0–59 | 403 |
| Правая задняя | 1–60 | 0–59 | 432 |

Интервалы взяты из опубликованного чернового движения. Импульсы подъёма передних лап равны нулю на обеих границах. В контрольном прогоне фиксация левой передней лапы на кадре 41 FBX вызвала единственную ошибку `support_slide_fore_paw.L`. Смещение достигло **2,17376 UU** при пороге **0,3212 UU**. Все остальные измерения совпали. [Контрольный отчёт](contacts-overpinned.json).

В основном прогоне остался один WARN `skin_stretch`. На кадре 42 FBX порог предупреждения превысили 134 ребра, в том числе 79 с доминирующим весом `fore_upper.L` на обоих концах. Наибольшее удлинение составило 1,882% высоты фигуры. Ни одно ребро не пересекло порог FAIL, видимых разрывов по проверке нет. [Сводка растяжения](summary.json).

В отдельном черновом FBX сглаживание весов убрало `skin_stretch` на всём клипе. Геометрическая проверка показала меньше пересечений в зоне правки и обнаружила новые пары. [Вариант весов и замеры](../weight-repair/README.md).

## Воспроизведение

Команды ниже выполняются из рабочей копии со штатным валидатором. Укажите нормализованный FBX с SHA-256 из сводки. [Экспорт чернового движения](../../tabletop-creature-contract-r3-review/animated-draft/README.md).

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$source = 'C:/tmp/tabletop-motion-fbx-probe/verified/AM_Wolf_DraftMotionProbe.fbx'
$evidence = 'docs/art-pipeline/rig/wolf-draft-envelope/stock-contact'
$repeat = 'C:/tmp/tabletop-wolf-stock-contact-repeat'
$validator = 'tools/tripo-pipeline/anim/clip_contact_check.py'
New-Item -ItemType Directory -Path $repeat -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath "$evidence/prepare-inputs.py", "$evidence/summary.py" -Destination $repeat

& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$repeat/prepare-inputs.py" -- --repo . --source $source --out $repeat
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& $blender --background --factory-startup --threads 4 --python $validator -- $source "--spec=$repeat/clip-contact-spec.json" --clip=DraftMotionProbe "--out=$repeat/contacts-authored.json"
$authored = $LASTEXITCODE
if ($authored -ne 0) { exit 2 }

& $blender --background --factory-startup --threads 4 --python $validator -- $source "--spec=$repeat/clip-contact-spec-negative.json" --clip=DraftMotionProbe "--out=$repeat/contacts-overpinned.json"
$overpinned = $LASTEXITCODE
if ($overpinned -ne 1) { exit 2 }

@{authored=$authored; overpinned=$overpinned} | ConvertTo-Json | Set-Content -LiteralPath "$repeat/exit-codes.json" -Encoding utf8NoBOM
python -B -X utf8 "$repeat/summary.py"
```
