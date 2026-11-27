# Новые доски Baskerville Manor и Sherwood Forest

27 ноября 2026. UE 5.9 Preview 2, CL 60738873.

В утренней истории Tripo Studio видны задачи всех четырёх Map Kits. Отдельного указания собрать другую пару в этой подборке нет. Из Art Hub взяты исходные арты, материалы и зоны размещения для двух основных карт. Для усадьбы из референса взяты холодный двор, тёплые комнаты и центральная лестница. Для леса взяты просвет в кронах, тропы, поваленный ствол и лагерь. Масштаб, обрамление поля, постановка пропсов и свет сверены по Мармореалю и Сарпедону. Иллюстрации отрендерены из мешей проекта в Blender. Сканы с исходными артами использованы для визуальной сверки.

| Доска | Ключ профиля | Новый Board ID | Существующий Board ID в админке | Клетки / рёбра |
|---|---|---|---|---|
| Баскервиль-холл | `baskerville-manor-authored` | `c925f5c36344a7239262d4c44` | `cmq7d5h3r0003wios7qxr84z5` | 26 / 34 |
| Шервудский лес | `sherwood-forest-authored` | `c21e8cafc978d16d3f55accd4` | `cmq7d5h5p000qwiosr53zch30` | 23 / 32 |

## Происхождение пропсов

Задачи сверены по заголовкам и времени в Tripo Studio. GLB — утренний локальный экспорт. В UE используются пакеты с FBX и PBR из подготовленного прогона. Хеши FBX и текстур, размеры и замечания к геометрии записаны в [build-report.json](../../../../../art/pipeline-candidates/ASSET-MAPKIT-P0/20261127-ue59/reports/build-report.json).

| Ключ Map Kit | Экспорт в Downloads | Задача Tripo Studio |
|---|---|---|
| `dining-table` | `P0-Baskerville-Dining-Table-PBR.glb` | [wooden dining table](https://studio.tripo3d.ai/workspace/generate/97b68014-608f-4ec9-b2de-75f2a2ed5a44) |
| `library-fireplace` | `P0-library-fireplace-pbr-ready.glb` | [marble fireplace](https://studio.tripo3d.ai/workspace/generate/b4cc9a95-e2e9-4dcc-9141-7ff28dd14c43) |
| `major-oak` | `P0-major-oak-raw.glb` | [ancient tree](https://studio.tripo3d.ai/workspace/generate/cf7cd614-94e5-4184-91c2-82723935f074) |
| `oak-tree` | `P0-oak-tree-raw.glb` | [oak tree](https://studio.tripo3d.ai/workspace/generate/bda11557-d0ea-4ab4-9a6a-382f3dbea8fb) |
| `fern-cluster` | `P0-fern-cluster-raw.glb` | [fern plant](https://studio.tripo3d.ai/workspace/generate/0a898e0c-5d75-4c3c-8f8c-0f25e4c60638) |
| `outlaw-campfire` | `P0-outlaw-campfire-pbr.glb` | [cooking cauldron](https://studio.tripo3d.ai/workspace/generate/be79197e-e315-4ce1-a794-30c8a4920d21) |
| `hollow-stump` | `P0-hollow-stump-pbr.glb` | [tree stump](https://studio.tripo3d.ai/workspace/generate/6e0086ce-deee-467b-a6b4-7189bb1f6666) |
| `fallen-log` | `P0-fallen-log-pbr.glb` | [mossy log](https://studio.tripo3d.ai/workspace/generate/2f4b6da7-8e84-4e4a-8781-509edda634b4) |

В 3D-сценах и иллюстрациях используются 29 уникальных пропсов. К восьми экспортам выше добавлены библиотечная и столовая мебель, фортепиано, фонтан, ворота и садовые фонари из прогона `ASSET-MAPKIT-BASKERVILLE-MANOR-001/20261021-smartmesh`, а также лагерный инвентарь, телега, пни и камни из `ASSET-MAPKIT-SHERWOOD-FOREST-001/20261021-smartmesh`. Точный список мешей и раскладки находятся в `tools/art/map_surface/mapkit_scene_data.py`. Отчёт повторного открытия ассетов и слотов окружения сохраняется в `unreal/Unmatched/Saved/EnvMaps/mapkit-lit-scene-import.json`.

## Воспроизведение

1. Подготовь исходники трёх прогонов из `mapkit_scene_data.py` и локальные наборы CC0 в `art/material-library/cc0-raw`. Выполни `python -B tools/art/map_surface/paint_forest_ground.py` для смешивания фактур мха, земли и гравия.
2. Выполни `blender --background --factory-startup --python-exit-code 1 --python tools/art/map_surface/build_mapkit_scenes.py`. Blender экспортирует основание, архитектуру и рельеф в FBX и рендерит обе ортографические иллюстрации из расставленных мешей Map Kit.
3. Выполни `python -B tools/art/map_surface/author_mapkit_boards.py`. Скрипт наносит клетки и рёбра на иллюстрации из тех же координат, что использует игровой граф. Он также генерирует игровые маски и миниатюры лобби.
4. В редакторе этого checkout выполни по очереди `tools/art/map_surface/ue_import_mapkit_scenes.py` и `tools/art/map_surface/ue_import_authored_boards.py` через Python. Импорт проверяет наличие пропсов и материалов. При отсутствии меша штатный импортер проверяет хеши экспорта перед импортом.
5. На изолированной БД S09 выполни `backend/prisma/seed-env-map-boards.ts --apply` через ts-node. Клиент выбирает профиль по Board ID. В стартовых сценариях фигуры расставляются серверным инициализатором.

Шаги 1–4 воспроизводят окружение на checkout, где ещё нет новых UAsset. В Git хранятся Map Kits, исходные данные раскладок, скрипты и конфигурация. Импортированные ассеты находятся в Content рабочего worktree. Экспорты и исходники материалов используются из локальной библиотеки.

В обеих раскладках по умолчанию включён `lit3d` с вариантом `scene`. Вокруг поля стоят объёмные пропсы, связанные полом усадьбы или рельефом леса. Декор внутри рамки отрендерен на иллюстрации, чтобы мебель, деревья и бревно не закрывали фигуры и игровые связи. Раскладка клеток, зон, стартов и рёбер совпадает с первым игровым прогоном.

## Проверка обычного лобби и GraphQL на S09 перед доработкой окружения

| Доска | ID матча | Разрешённый шаг | Отклонённый прямой шаг | Ход |
|---|---|---|---|---|
| Баскервиль-холл | `cmwysw07j0056wiqceunwm01v` | B08 → B02 | B08 → B13 | 1 → 2, второй игрок |
| Шервудский лес | `cmwysvdgh004cwiqcfkpsqupw` | S05 → S06 | S05 → S11 | 1 → 2, второй игрок |

Комнаты созданы с экрана лобби Unreal. Подключение второго игрока и команды хода отправлены через штатный GraphQL. Unreal показал загрузку каждой доски, один шаг фигуры и переход хода к сопернику. Оба клиента API получили одинаковые ID клеток, координаты, зоны, старты и рёбра. Отклонённые команды сохранили номер состояния. Сборка backend и девять целевых Jest-наборов прошли (159 тестов).

Для обеих моделей с замечаниями импорта (стол и малый дуб) кадры служат проверкой внешнего вида. Предупреждения о вырожденных тангенсах исходных мешей сохранены в отчёте. У малого дуба видна огранка кроны. Двусторонний материал папоротника подтверждён при открытии ассета.

## Проверка новой сцены

Полный набор `Unmatched.S08` в редакторе worktree прошёл без падений (402 теста, 15 с предупреждениями). Валидаторы бенч-сценариев и Live Tune прошли. Сравнение JSON с первым игровым коммитом показало изменение только хеша иллюстрации в `source`. В трассе `overMap=1` относится к единому основанию сцены, которое простирается под полем. У отдельных пропсов `overMap=0`.

Кадры редактора `K1`, `K2x1.6` и `K2x2.5`, журнал импорта и отчёт тестов находятся в `C:/tmp/mapkit-art-verified`. Итоговый пакет Win64 Development использует тот же визуальный профиль, что и проверенные сцены редактора.
