# Проверка игровых назначений

Сверка 70 героев с положительным `Card.count` использует имена и ключи, которые возвращает инициализатор текущего бэкенда. В базе остались строки помощников Bess у The Genie, Patroclus у Bloody Mary и Daisy у Golden Bat. Инициализатор отсекает все три по `hasSidekick=false`. Из 50 основных назначений 49 разрешаются по текущим игровым именам в проверенном Win64-пакете. Оставшееся назначение относится к трём сёстрам Дракулы. [Результаты сверки](readback.json).

На обеих досках отдельный Win64-клиент загрузил все 49 совпадающих основных назначений и три дополнительные формы. Каждая фигура прошла проверку с материалами P1 и P2. [Шесть групповых кадров, фикстуры и журнал по каждой фигуре](coverage/README.md).

## Джекилл, Хайд и The Wayward Sisters

Обе доски загрузили `DrJekyll`, `MrHyde`, `WaywardSister`, `WaywardSister2` и `WaywardSister3`. Фикстуры задают каждого бойца явно и используют игровые идентификаторы владельцев `jekyll-hyde` и `the-wayward-sisters`. Кадры сняты в Win64 через `-Bench` с обычной проверкой владельца, при игровом масштабе 1,6 и эталонных настройках DX12/SM6 High в 1920 × 1080. Копии в архиве сохранены в 1440 × 810. Проверка охватывает выбор мешей, подставок и материалов. В обычном начальном составе используются `DrJekyll` и `WaywardSister`. Переходы между формами в этом прогоне не проверялись.

| Доска | Общий план | Крупный план | Фикстура |
| --- | --- | --- | --- |
| Marmoreal | [K1](marmoreal-K1.jpg) | [K2 — Хайд](marmoreal-K2.jpg) | [JSON](S08BenchMarmoreal-TabletopFormsGameplayOwners.json) |
| Sarpedon | [K1](sarpedon-K1.jpg) | [K2 — третья сестра](sarpedon-K2.jpg) | [JSON](S08BenchSarpedon-TabletopFormsGameplayOwners.json) |

## Сёстры Дракулы

Текущий бэкенд создаёт `The Sisters 1`, `The Sisters 2` и `The Sisters 3`. Win64-пакет со штампом `ad2c41cd5` ожидает имя `The Sisters` для назначения `SisterWife`. На обеих досках пакет загрузил серебряные модели Дракулы и Invisible Man, а у всех трёх сестёр показал заглушки. Журнал клиента из параллельной рабочей сессии подтвердил серебряный меш у всех трёх сестёр на Marmoreal. Отдельно собранный тестовый Win64 загрузил серебряные модели и номера 1–3 на обеих досках с исходными ресурсами пакета. [Сравнение K1 и K2 и журнал по каждой сестре](dracula-win64-probe/README.md).

| Доска | Общий план | Крупный план | Фикстура |
| --- | --- | --- | --- |
| Marmoreal | [K1](marmoreal-dracula-packaged-K1.jpg) | [K2](marmoreal-dracula-packaged-K2.jpg) | [JSON](S08BenchMarmoreal-TabletopDraculaNumberedSisters.json) |
| Sarpedon | [K1](sarpedon-dracula-packaged-K1.jpg) | [K2](sarpedon-dracula-packaged-K2.jpg) | [JSON](S08BenchSarpedon-TabletopDraculaNumberedSisters.json) |
