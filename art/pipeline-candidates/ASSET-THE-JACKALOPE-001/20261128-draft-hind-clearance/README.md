# Джекалоп · раздельные задние опоры на черновике 1b

На черновой отливке из Tripo убран сплошной контакт крупа с подставкой. На высотах 0,0892, 0,095, 0,100 и 0,107 м поверхность даёт четыре раздельных замкнутых контура. Площади двух задних подошв при этих сечениях совпали с исходником. Сечения диска остались одиночными и замкнутыми. По центру просвет составляет 34,04–40,02 мм в координатах черновика, в широкой задней зоне — 32,72–37,82 мм. Продольный перепад под крупом составляет 5,98 мм. [43 проверки геометрии](reports/geometry.json) · [Исходный вид сзади](../20261128-draft-tripo/orthos/ortho_back.png) · [Исправленный вид сзади](orthos/ortho_back.png) · [Исправленный профиль](orthos/ortho_left.png).

Сохранены глобальные габариты, все 1 408 149 треугольников выше 0,130 м и все 189 071 треугольник ниже 0,082 м. У подставки закреплены обе задние подошвы. В исходной передней части устранено касание двух граней. У одного треугольника исправлена ориентация, две совпадавшие вершины смещены по высоте на 5 мкм. Проверка после точной сварки координат подтвердила один замкнутый компонент без открытых рёбер, рёбер с более чем двумя гранями и несовпадающей ориентации соседних граней. [Все четыре ракурса и хэш исходника](orthos/ortho-framing.json) · [GLB, FBX и контрольные суммы](manifest-sha256.json).

На исправленном GLB повторена 18-костная проба в Blender. Все девять проверок прошли на 60 кадрах до и после импорта FBX. Замерены 1 908 вершин подошв. Максимальное расхождение центров опор при повторном импорте составило 0,000022 UU. [Протокол рига](rig/rig-probe.json) · [Покой](rig/01-neutral.png) · [Диагональный перенос веса](rig/16-balance.png) · [Подъём передней левой лапы](rig/41-fore-left.png).

Исходный GLB Tripo 6e646a20 сохранён. Локальная правка относится к стадии 1b. На этом черновике хвост по-прежнему выступает за кромку подставки. Производственный меш, клипы и прогоны на досках остаются отдельными этапами.

## Повтор правки

Команды запускаются из корня проекта. Черновой GLB и FBX сохраняются локально. В повторном прогоне Blender используется версия 5.2.2 LTS.

```powershell
$asset = 'art/pipeline-candidates/ASSET-THE-JACKALOPE-001'
$source = "$asset/20261128-draft-tripo/source/the-jackalope-draft-tripo-6e646a20.glb"
$proof = "$asset/20261128-draft-hind-clearance"
$out = 'C:/tmp/verify-jackalope-hind-clearance'
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'

New-Item -ItemType Directory -Path $out -Force | Out-Null
& $blender --background --factory-startup --threads 7 --python-exit-code 2 --python "$proof/reproduce/carve_clearance.py" -- $source "$out/carved.glb" "$out/boolean.json"
python -B -X utf8 "$proof/reproduce/restore_front.py" $source "$out/carved.glb" "$out/restored.glb"
python -B -X utf8 "$proof/reproduce/fix_native_tangency.py" "$out/restored.glb" "$out/revised.glb"
python -B -X utf8 "$proof/reproduce/validate_clearance.py" --source $source --revised "$out/revised.glb" --compact
python -B -X utf8 tools/art/concept/draft_orthos.py --glb "$out/revised.glb" --out "$out/orthos"
& $blender --background --factory-startup --threads 7 --python-exit-code 2 --python "$proof/reproduce/check_pilot_rig.py" -- --repo . --out "$out/rig"
```
