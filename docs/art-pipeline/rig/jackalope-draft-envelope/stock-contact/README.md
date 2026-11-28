# Проверка четырёх опор Джекалопа штатным валидатором

В `clip_contact_check.py` опоры теперь можно задать в `clips.<клип>.contact.supports`. Ключ — имя кости. Для каждой опоры указываются интервалы кадров от нуля включительно. Вес и расстояние от нижней вершины костной группы определяют набор вершин в исходной сетке. Валидатор измеряет смещение каждой выбранной вершины относительно первого кадра. Предел по умолчанию составляет 0,5% высоты фигуры.

Вход — нормализованный 60-кадровый FBX из [прогона `UM_FBX_v1`](../../tabletop-creature-contract-r3-review/animated-draft/README.md). Из него выделяется статическая подставка с теми же координатами. В основном прогоне интервалы передних лап взяты из ключей анимации. Обе задние лапы проверяются на всех 60 кадрах. Контрольный прогон использует тот же FBX и добавляет проверку левой передней лапы около пика её подъёма, на кадре 40 при отсчёте от нуля. [Подставка, интервалы и размеры областей](prep-readback.json).

На авторских интервалах все четыре опоры прошли. Максимальное смещение составило **0,000034 UU**. При добавлении контрольного кадра смещение левой передней опоры достигло **2,846 UU** при пороге **0,430 UU**, и валидатор выдал `support_slide_fore_paw.L`. [Авторские интервалы](contacts-authored.json) · [Контрольный прогон](contacts-overpinned.json).

Оба прогона также выявили один общий дефект `skin_stretch`. Видимое ребро у левого бедра превысило одновременно пороги относительного и абсолютного растяжения на четырёх отсчётах с индексами 13–16. Эта находка относится к черновому мешу. Проверка опор лучников Йенненги без новой настройки повторила исходный JSON-отчёт без изменений. [Исходный отчёт лучников](../../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-tabletop-idle/reports/contact-Idle.json).

## Правка весов чернового меша

У ребра `337003` резко менялось распределение влияния между `fore_lower.L` и `hind_lower.L`. Сгладили переход на 40 вершинах подбрюшья. Максимальная длина ребра в движении снизилась с **2,158 до 0,526 см**. Траектории всех 44 037 вершин с весами на костях лап совпали с исходными. Сетка в исходной позе, ключи костей и подставка сохранились. Радиус в 60 отсчётах составил **33,598997 UU**. [Замеры и SHA-256 исправленного FBX](weight-repair-readback.json).

Исправленный FBX прошёл полный контактный прогон и проверку 18-костного клипа. Контрольный прогон вернул только ошибку ложной фиксации левой передней лапы. В контактном отчёте осталось предупреждение о растяжении до 80 рёбер на кадр. На этапе H2 потребуется измерить деформации рабочего меша. [Контакты после правки](contacts-repaired.json) · [Валидатор клипа](validation-repaired.json) · [Контроль ложной фиксации](contacts-repaired-overpinned.json).

Повторная правка весов устранила оставшееся предупреждение. [FBX и проверка в 237 отсчётах](../weight-repair/README.md).

## Воспроизведение

Сначала создайте `AM_TheJackalope_DraftMotionProbe.fbx` по инструкции [экспорта чернового движения](../../tabletop-creature-contract-r3-review/animated-draft/README.md). Укажите его путь в `$source`. Команды ниже запускаются из корня репозитория.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$source = 'C:/tmp/tabletop-draft-motion-repeat/AM_TheJackalope_DraftMotionProbe.fbx'
$scratch = 'C:/tmp/tabletop-stock-support-repeat'
$probe = 'docs/art-pipeline/rig/jackalope-draft-envelope/stock-contact'
$validator = 'tools/tripo-pipeline/anim/clip_contact_check.py'
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$probe/prepare-inputs.py" -- --repo . --source $source --out $scratch
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $blender --background --factory-startup --threads 4 --python $validator -- $source "--spec=$scratch/clip-contact-spec.json" --clip=DraftMotionProbe "--out=$scratch/contacts-authored.json"
if ($LASTEXITCODE -ne 1) { throw 'Ожидался код 1 от проверки чернового меша' }
$authored = Get-Content "$scratch/contacts-authored.json" -Raw | ConvertFrom-Json
if ($authored.fails.Count -ne 1 -or $authored.fails[0] -ne 'skin_stretch') { throw 'Ожидался дефект растяжения' }
& $blender --background --factory-startup --threads 4 --python $validator -- $source "--spec=$scratch/clip-contact-spec-negative.json" --clip=DraftMotionProbe "--out=$scratch/contacts-overpinned.json"
if ($LASTEXITCODE -ne 1) { throw 'Ожидался код 1 от контрольного прогона' }
$negative = Get-Content "$scratch/contacts-overpinned.json" -Raw | ConvertFrom-Json
if ($negative.fails.Count -ne 2 -or $negative.fails -notcontains 'skin_stretch' -or $negative.fails -notcontains 'support_slide_fore_paw.L') {
    throw 'Ожидались дефект растяжения и ошибка левой передней опоры'
}
```

Чтобы повторить правку весов, выполните команду с тем же `$source`. Скрипт повторно импортирует FBX и проверяет 60 поз до и после правки.

```powershell
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$probe/repair-draft-weights.py" -- --source $source --out $scratch
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$fixed = "$scratch/AM_TheJackalope_DraftMotionProbe_ventral-skin-r1_aligned.fbx"
$spec = Get-Content "$scratch/clip-contact-spec.json" -Raw | ConvertFrom-Json
$spec.target.sk_fbx = $fixed
$spec.target.sha256 = (Get-FileHash -LiteralPath $fixed).Hash.ToLowerInvariant()
[System.IO.File]::WriteAllText("$scratch/clip-contact-repaired.json", ($spec | ConvertTo-Json -Depth 16))
& $blender --background --factory-startup --threads 4 --python $validator -- $fixed "--spec=$scratch/clip-contact-repaired.json" --clip=DraftMotionProbe "--out=$scratch/contacts-repaired.json"
```
