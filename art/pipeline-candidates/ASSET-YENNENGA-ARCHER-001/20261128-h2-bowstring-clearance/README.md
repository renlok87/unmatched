# Лучник Йенненги · Зазор тетивы на геометрии H2

В исходном GLB Tripo тетива отдельная, но в нейтральной позе пересекает предплечье. После локальной правки число пересекающихся пар треугольников снизилось с 42 до нуля. Консервативная нижняя граница зазора составляет 1,002 мм в масштабе метрового исходника. Максимальный сдвиг средней части тетивы составляет 2,525 мм. Оба конца тетивы, обе пары соединений лука и оба контакта стоп остались на прежних треугольниках.

Проверка структуры подтвердила, что изменились только координаты и нормали тетивы. Два независимых прогона дали побайтно одинаковые GLB и отчёт. После ретопологии и рига нужно повторно проверить просвет и контакты. Этот прогон оценивает исходную геометрию в нейтральной позе. [Замеры](reports/bowstring-proof.json) · [Проверка структуры](reports/structure-check.json) · [Исходный экспорт](../20261128-h2-tripo/README.md).

Локальный исправленный GLB лежит в `work/yennenga-archer-h2-bowstring-proof.glb`. SHA‑256 `73b127d095ef8f0e5da9b7eb51e4575d6d86ad673d76c762cfb25ff1c06cd738`.

Из корня репозитория воспроизведите правку в новом рабочем каталоге. Скрипт проверяет SHA‑256 исходного GLB до правки.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$asset = 'art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001'
$source = "$asset/20261128-h2-tripo/source/yennenga-archer-h2-tripo-4afc71d0.glb"
$script = "$asset/20261128-h2-bowstring-clearance/reproduce/clear_bowstring.py"
& $blender -b --factory-startup -t 4 --python-exit-code 2 --python $script -- $source --out 'C:/tmp/archer-clearance-repeat'
```
