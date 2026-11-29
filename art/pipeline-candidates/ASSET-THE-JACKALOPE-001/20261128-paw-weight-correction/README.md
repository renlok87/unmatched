# Джекалоп · правка весов вокруг лап

Переходы на финальном FBX выявили две причины дефекта. При повороте вокруг локальной Z подвижная лапа опускалась под подставку. На задних лапах растягивались короткие рёбра между вершинами с весами `hind_paw` и `root`. Вес корня пришёл из черновой сетки, где низ корпуса соединялся с подставкой. [Замеры исходной модели](../../../../docs/art-pipeline/evidence/tabletop-metal-miniatures-2026-11-27/creature-production/seam-repair/transition-envelope.json)

Веса 1 210 вершин сглажены в локальных окрестностях проблемных рёбер. Сохранены лимит в четыре влияния на вершину, веса 524 исходных опорных вершин, 18 костей, геометрия, UV0 и назначения материалов. Повторный экспорт дал тот же SHA-256. [Меш с правкой весов](export/SK_TheJackalope_PawWeights.fbx) · [Повторное чтение FBX](report.json)

В восьми пробах по 65 отсчётов двухзвенная IK ограничивает опускание подвижной лапы по Z, сохраняя X/Y, ориентацию лапы и длины звеньев. Дополнительное проникновение относительно нейтральной позы ушло. Три удерживаемые опоры остались на месте. Максимальная поправка высоты цели — 1,825 UU. После правки нет рёбер за порогом сильного растяжения. На пробу осталось от 1 до 15 предупреждений. Проверены одиночные повороты лап на ±6° и сброс в исходную позу. Игровые клипы проходят отдельную проверку после отбора видео Gemini.

В изолированном Unreal ArtView проверена нейтральная поза с текущим Idle. На Marmoreal виден синий ободок P2, на Sarpedon — золотой P1. При масштабе ×1,60 подставка занимает 80% диаметра клетки. Импорт подтвердил те же 18 костей, 43 906 треугольников и прежние назначения материалов. Съёмка выполнена из редактора при DX12/SM6 High, 1920 × 1080. [Кадры на обеих досках](artview-both-boards.jpg) · [Параметры и хэши запуска](ue-artview.json)

Проверенный пакет `SK_TheJackalope_TabletopMetal.uasset` сохранён по штатному пути меша предпросмотра. Его SHA-256 совпадает с пакетом из обеих съёмок. Скелет, Idle, подставка и четыре материала совпадают с проверенными зависимостями. Для игрового назначения ещё нужны канонический скелет и клипы после отбора видео Flow.

## Воспроизведение

Команды выполняются из корня репозитория. Выходная папка должна быть новой.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$tool = 'tools/art/tabletop_metal/measure_jackalope_paw_lift.py'
$out = 'D:/CodexScratch/unmatched/jackalope-paw-verification'
New-Item -ItemType Directory -Path $out
& $blender --background --factory-startup --python-exit-code 2 --python $tool -- --repo . --out "$out/baseline.json"
& $blender --background --factory-startup --python-exit-code 2 --python $tool -- --repo . --out "$out/export.json" --fault-evidence "$out/baseline.json" --export "$out/SK_TheJackalope_PawWeights.fbx"
& $blender --background --factory-startup --python-exit-code 2 --python $tool -- --repo . --out "$out/readback.json" --candidate "$out/SK_TheJackalope_PawWeights.fbx"
```
