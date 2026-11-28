# Wolf · правка хвоста черновика 1b

В исходном левом ракурсе хвост выступал за заднюю кромку подставки на 184 пикселя. В новой геометрии зазор до кромки составляет 5,03 мм в координатах черновика. Повторный рендер показывает 5 пикселей зазора. Морда сохранена, её передний вынос составляет 163,31 мм в координатах черновика. [Исходный профиль](../20261128-draft-tripo/orthos/ortho_left.png) · [Новый профиль](orthos/ortho_left.png) · [Замеры](reports/repair-readback.json).

Правка перемещает вершины хвоста и его сопряжения с крупом по одной продольной оси. Высота и поперечные координаты сохранены по всему мешу. Четыре группы лап и вершины подставки сохранили координаты, а индексы всех 1 918 040 треугольников совпадают с исходником. Зазор между дистальной частью хвоста и задними лапами по ближайшим вершинам составляет 57,37 мм. Локальная проверка пересечений в Blender вернула ноль новых пересечений.

Вариант получен локально из исходного GLB задания Tripo eb78f70c. Расход кредитов на правку равен нулю. Утверждённый анфас 1a сохранён. Четыре ортопроекции предназначены для нового цикла 1c. [Снимки Blender](orthos/ortho-framing.json) · [Исходная задача Tripo](../20261128-draft-tripo/reports/tripo-run.json).

## Воспроизведение из корня проекта

```powershell
$asset = 'art/pipeline-candidates/ASSET-WOLF-001'
$original = "$asset/20261128-draft-tripo/source/wolf-draft-tripo-eb78f70c.glb"
$repro = "$asset/20261128-draft-tail-repair/reproduce"
$repaired = 'C:/tmp/wolf-draft-tail-repair-reproduced.glb'
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
& $blender --background --factory-startup --python-exit-code 2 --python "$repro/apply_edit.py" -- $original $repaired
& $blender --background --factory-startup --python-exit-code 2 --python "$repro/check-intersections.py" -- $original $repaired 'C:/tmp/wolf-draft-tail-crossings.json'
python -B -X utf8 tools/art/concept/draft_orthos.py --glb $repaired --out 'C:/tmp/wolf-draft-tail-repair-reproduced-orthos'
```
