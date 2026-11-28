# Yennenga Archer · Правка тетивы, черновик 1b

Старая тетива срослась с левым предплечьем. Из исходного GLB `30ac6aaf` удалены 10 517 треугольников в зоне тетивы, четыре получившихся отверстия закрыты локальными заплатками. Свободные плечи лука повёрнуты на 21° вокруг хвата. Координаты сохранённых вершин хвата, стоп и подставки совпадают с черновиком. Новая тетива прямая, её концы полностью погружены в крепления.

После повторного импорта GLB непрерывный зазор между поверхностью тетивы и мешем составляет как минимум 5,05 мм у предплечья и 1,65 мм по свободному пролёту в координатах метрового черновика. Проверка геометрии отдельно подтвердила замкнутость обоих компонентов и отсутствие пересечений у четырёх заплаток. Тетива остаётся отдельным редактируемым объектом. Сборка предназначена для ортопроекций. Производственному мешу предстоят ретопология, проверка креплений на игровых позах и проверка на обеих досках. [Отчёт](reports/repair-readback.json) · [Сравнение видов](reports/orthos-before-after.jpg).

Обновлённые [анфас](orthos/ortho_front.png), [левый бок](orthos/ortho_left.png), [спина](orthos/ortho_back.png) и [правый бок](orthos/ortho_right.png) сняты из одного исправленного черновика. На исправленных ортопроекциях ImageGen собрал три вида 1c. Левый профиль совпал по направлению с левым орто. Две независимые проверки дали по 8,1 из 10. [Входы и SHA-256 черновика](reports/draft-lineage.json) · [Параметры камер](orthos/ortho-framing.json) · [Лист 1c](../../../imagegen/concept-yennenga-archer-codex-r2/sheet-yennenga-archer.png) · [Приёмка](../evidence/acceptance-concept/20261128-sheet-r1/final.json).

Файлы Blender и GLB лежат в локальном `work/`. Из исходного GLB и [плана правки](reproduce/edit-plan.npz) Blender 5.2.2 повторно собрал побайтно совпавший GLB. Скрипт проверяет SHA-256 исходника и требует пустой каталог результата.

```powershell
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' -b --factory-startup --python-exit-code 1 `
  --python 'art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-draft-bowstring-repair/reproduce/apply_edit.py' -- `
  'art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261127-draft-tripo/source/yennenga-archer-draft-tripo-30ac6aaf.glb' `
  'art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-draft-bowstring-repair/work/rebuilt'
```
