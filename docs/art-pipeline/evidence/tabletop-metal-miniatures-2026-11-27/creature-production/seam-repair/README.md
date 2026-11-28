# Повторная проверка Какодемона и Джекалопа после ремонта швов

У обеих H2-моделей локально замкнули швы в корпусе. В Unreal повторно импортировали корпус на исходный скелет. У подставок, нейтральных клипов, скелетов и всех четырёх материалов на фигуру совпали SHA-256. [Чтение ассетов в Unreal](ue-import-readback.json) · [Сверка 14 пакетов](package-diff-check.json).

| Фигура | Неманифолдные рёбра при повторном импорте FBX | Треугольники в Unreal | Проверки |
| --- | ---: | ---: | --- |
| Какодемон | 127 → 0 | 43 964 | Риг из 10 костей и 243 опорные вершины. [Топология](kakodaemon-topology.json) · [Девять поз и шесть ракурсов](kakodaemon-silhouette.json) · [FBX](../../../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-h2-seam-repair/export/SK_Kakodaemon_TabletopMetal.fbx) |
| Джекалоп | 87 → 0 | 43 906 | Риг из 18 костей, четыре опоры. Сдвиг удерживаемых лап в пробных позах меньше 0,00003 UU. [Топология](jackalope-topology.json) · [Опоры в движении](jackalope-poses.json) · [FBX](../../../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-h2-seam-repair/export/SK_TheJackalope_TabletopMetal.fbx) |

Два отдельных запуска ArtView сняли те же пять фигур на Marmoreal и Sarpedon. На кадрах видны серебряные корпуса, золотой ободок Джекалопа и синие ободки двух Какодемонов. Подставки занимают 80% диаметра клетки в масштабе ×1,60. Съёмка выполнена при DX12/SM6 High в 1920 × 1080. [Сравнение K2](comparison.jpg) · [Журнал запусков](run.json).

| Доска | Общий кадр | Джекалоп | Какодемон |
| --- | --- | --- | --- |
| Marmoreal | [K1](marmoreal/K1.png) | [K2](marmoreal/K2-TheJackalope-f-0-sk0.png) | [Первый K2](marmoreal/K2-Kakodaemon-f-1-sk0.png) · [Второй K2](marmoreal/K2-Kakodaemon-f-1-sk1.png) |
| Sarpedon | [K1](sarpedon/K1.png) | [K2](sarpedon/K2-TheJackalope-f-0-sk0.png) | [Первый K2](sarpedon/K2-Kakodaemon-f-1-sk0.png) · [Второй K2](sarpedon/K2-Kakodaemon-f-1-sk1.png) |

Повтор понадобился для проверки корпусов после ремонта. Кадры подтверждают нейтральную позу и посадку. Для игрового назначения остаются анимации атаки, реакции и поражения с проверкой на обеих досках.
