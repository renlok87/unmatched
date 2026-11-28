# Черновое движение Волка и Джекалопа после экспорта FBX

Исправленные движения Волка и Джекалопа экспортированы штатным `UM_FBX_v1` и повторно импортированы в Blender 5.2.2 LTS. В каждом файле 60 кадров при 30 FPS. Штатный валидатор `validate_clip.py` с черновым контрактом `/3` подтвердил неподвижный корень, исходную стойку на обоих концах клипа и соответствие 18-костной иерархии. Оба отчёта прошли без предупреждений. [Волк](wolf-validator.json) · [Джекалоп](jackalope-validator.json).

| Фигура | Максимальный радиус из 237 отсчётов | Наибольшее отклонение вершины в 12 позах | Наибольшее отклонение корня от начала координат |
| --- | ---: | ---: | ---: |
| Волк | 33,599001 UU | 0,000034 UU | 0,000001 UU |
| Джекалоп | 33,598997 UU | 0,000049 UU | 0,000002 UU |

Оба радиуса остались в пределах 33,6 UU при прежних масштабах. В 12 позах сравнили все вершины, включая подставку. Число вершин и треугольников, максимум в четыре костных влияния и полнота весов сохранились. [Замеры и SHA-256](motion-export-report.json).

В первом прогоне позы лап сместились, потому что Blender переносил общий конец при обработке каждой из двух костей. Перед повторным преобразованием отключили привязку общих концов и сохранили иерархию. После приведения осей перенесли анимацию через матрицы деформации и экспортировали её. Прогон проверяет совместимость чернового движения. Сборка H2 и проверка игровых клипов в Unreal ещё впереди.

## Повтор

Команды выполняются из копии с инструментами. Параметр `--inputs` указывает на основную локальную копию с исправленными черновыми FBX, пути и хэши которых записаны в отчёте.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$probe = 'docs/art-pipeline/rig/tabletop-creature-contract-r3-review'
$out = 'C:/tmp/tabletop-draft-motion-repeat'
& $blender --background --factory-startup --threads 4 --python-exit-code 2 --python "$probe/animated-draft/export-motion.py" -- --repo . --inputs 'C:/Users/ren/WebstormProjects/unmached/unmached' --out $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
foreach ($character in 'Wolf', 'TheJackalope') {
    & $blender --background --factory-startup --threads 4 --python tools/tripo-pipeline/anim/validate_clip.py -- "$out/AM_${character}_DraftMotionProbe.fbx" "--contract=$probe/overlay-rig-contract.json" --skeleton=UM_TABLETOP_QUADRUPED_18_DRAFT_v1 "--character=$character" --kind=clip --clip-role=oneshot --expect-fps=30 --expect-duration=1.966667 --root-policy=in_place "--out=$out/$character-validator.json"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
```
