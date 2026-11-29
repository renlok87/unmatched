# Габарит подставки Джекалопа

В Unreal 5.9 открыт тот же пакет StaticMesh, который использовался для проверки на Marmoreal и Sarpedon. Измерены 384 вершины RenderData LOD0, включая повторы на швах UV. Радиус без масштаба равен 21,000001173861847 UU. Исходный LOD0 даёт тот же радиус. [Снимок замера](render-lod0-footprint.json) · [Хэш подставки из прогона](../board-check-hit-death/board-swap-receipt.json).

При прежнем бюджете 73,6 UU и высоте 46 UU радиус после округления масштаба до float32 равен 33,600002378858 UU. Для следующего частного прогона выбран бюджет 73,59 UU, дающий 33,595436185976 UU, или 79,98913% от диаметра клетки 84 UU. Запас составляет 0,00456 UU. При прежнем масштабе максимальный замер движущегося тела по четырём клипам равен 26,824 UU. [Кандидат реестра и исходные замеры](run.json).

### Как повторить

В scratch под wolf-flow-refs/jackalope-render-lod0 положите [проект](JackalopeFootprint.uproject) и [скрипт](measure_jackalope_render_lod0.py). Поместите оригинальную подставку из тестового клиента по пути sourcePackage из снимка замера. Скрипт сверит её SHA-256. В переменной окружения UE_LocalDataCachePath укажите каталог внутри scratch.

    UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script=<script> -NullRHI -NoSharedDDC -Unattended -NoCompile -NoLiveCoding -NoSound

После замера бюджет 73,59 проверен на Marmoreal и Sarpedon. Оба клиента загрузили тот же комплект меша, скелета и четырёх клипов. Сняты нейтральные K1 и K2, а SHA реестра сверены при работающих клиентах. [Контрольный прогон](../board-check-scale-7359/README.md).
