# Merlin · веса левого рукава

В старом LungeAttack подтверждены девять рёбер ткани, которые одновременно растягивались больше чем в пять раз и удлинялись больше чем на 0,9 UU. Порог был превышен в шести отсчётах между 0,3125 и 0,4167 с. Веса 80 вершин вокруг левого рукава уточнены по 29 отсчётам выпада. В остальном сохранены геометрия, материалы, 17 авторских костей и 6 583 защищённые вершины у посоха, кисти и стоп. [Правка весов](weight-correction.json) · [Сравнение на 0,375 с](sleeve-comparison.jpg).

Повторный импорт FBX в Blender подтвердил 44 972 треугольника, до четырёх влияний с шагом 1/255 и исходную нейтральную позу. Из 238 отсчётов Idle, LungeAttack, HitReact и DeathSettle ни один после правки не превысил порог сильного растяжения. Максимальное изменение позы среди этих 80 вершин составило 0,158 UU в старом выпаде. [FBX](SK_Merlin_TabletopMetalSleeveWeights.fbx) · [Замеры Blender](report.json).

В отдельном проекте Unreal 5.9 тело и подставка прошли импорт и открытие после перезапуска. Обе квитанции совпали. Хэш и контрольные трансформы копии штатного скелета сохранились. Стопы и конец посоха в покое совпали с исходником в пределах 0,00006 UU. При запуске без рендера движок сообщил о двух переменных GPU-частиц. [Квитанция Unreal](ue-import-reopen.json).

Старый выпад использован как нагрузочная проба. Его радиус по-прежнему достигает 35,855 UU при пределе 33,6 UU, а конец посоха на возврате уходит на 0,61 UU под поверхность подставки. Для нового клипа нужны выбранный ролик Gemini, постановка опоры посоха и проверка движения на Marmoreal и Sarpedon. [Очередь Gemini](../../../../../docs/art-pipeline/animation-refs/tabletop-metal/merlin-cast-preview-r2/video-plan.json).

## Воспроизведение

Запуск из корня репозитория создаёт новый каталог с FBX и отчётом. Для сверки SHA-256 используйте Blender 5.2.2 и тот же файл весов.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
$patch = 'art/pipeline-candidates/ASSET-MERLIN-001/20261128-cast-skin-probe/sleeve-weights/weight-correction.json'
& $blender --background --factory-startup --python-exit-code 2 --python tools/art/tabletop_metal/merlin_sleeve_probe.py -- --weights $patch --out D:/CodexScratch/unmatched/merlin-sleeve-verify
```
