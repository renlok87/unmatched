# Новые доски Baskerville Manor и Sherwood Forest

27 ноября 2026. UE 5.9 Preview 2, CL 60738873.

В утренней истории Tripo Studio видны задачи всех четырёх Map Kits. Отдельного указания собрать другую пару в этой подборке нет. Art Hub дал материалы и зоны для двух основных карт. Чистовые плиты окружения созданы для этих раскладок. В Art Hub были промпты и референсные поля. Иллюстрации, графы и ассеты старых карт использовались как технические образцы.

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

## Воспроизведение

1. `python -B tools/art/map_surface/author_mapkit_boards.py` строит оригинальные поля, их игровые маски, плиты окружения и миниатюры. Топологии генерируются из тех же координат и связей, которые нарисованы на полях.
2. В Blender 5.2 запусти `blender --background --factory-startup --python-exit-code 1 --python tools/art/map_surface/export_mapkit_surround_mesh.py`.
3. В редакторе этого checkout выполни `tools/art/map_surface/ue_import_authored_boards.py` через Python. Скрипт проверяет исходники полей, переиспользует штатные материалы и сверяет слоты и PBR всех восьми пропсов. При отсутствии пропса применяется штатный импорт Map Kit.
4. На изолированной БД S09 запусти `backend/prisma/seed-env-map-boards.ts --apply` через ts-node. Клиент выбирает профиль по Board ID. В стартовых сценариях фигуры расставляются серверным инициализатором.

Шаги 1–3 нужны один раз на checkout, где ещё нет новых UAsset. В Git хранятся исходники Map Kit, скрипты и конфигурация. Импортированные ассеты для новых досок находятся в Content рабочего worktree.

В обеих раскладках по умолчанию включена плоская вклейка Concept Paste. Камин, стол, деревья, папоротники, пень, бревно и костёр расположены в 3D. Их изображений на плите нет.

## Проверка обычного лобби и GraphQL на S09

| Доска | ID матча | Разрешённый шаг | Отклонённый прямой шаг | Ход |
|---|---|---|---|---|
| Баскервиль-холл | `cmwysw07j0056wiqceunwm01v` | B08 → B02 | B08 → B13 | 1 → 2, второй игрок |
| Шервудский лес | `cmwysvdgh004cwiqcfkpsqupw` | S05 → S06 | S05 → S11 | 1 → 2, второй игрок |

Комнаты созданы с экрана лобби Unreal. Подключение второго игрока и команды хода отправлены через штатный GraphQL. Unreal показал загрузку каждой доски, один шаг фигуры и переход хода к сопернику. Оба клиента API получили одинаковые ID клеток, координаты, зоны, старты и рёбра. Отклонённые команды сохранили номер состояния. Сборка backend и девять целевых Jest-наборов прошли (159 тестов).

Для обеих моделей с замечаниями импорта (стол и малый дуб) кадры служат проверкой внешнего вида. Предупреждения о вырожденных тангенсах исходных мешей сохранены в отчёте. На скатерти заметны треугольные перепады тона, у малого дуба видна огранка кроны. По кадрам причину этих перепадов отделить от геометрии и текстуры не удалось. Двусторонний материал папоротника подтверждён при открытии ассета.

Полный набор `Unmatched.S08` выполнен в редакторе worktree. Прошли 402 теста, из них 15 с предупреждениями. Оба игровых превью показали согласованные профили, загруженные материалы и все пропсы без захода границ мешей на игровое поле.
