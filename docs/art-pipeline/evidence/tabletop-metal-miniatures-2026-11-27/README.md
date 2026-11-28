# Серебряные настольные миниатюры

Рабочий реестр охватывает 70 героев с положительным `Card.count`. В нём 121 строка фигур и 154 экземпляра по подтверждённым связям и решениям о повторном использовании скульпта. У форм Jekyll и Hyde указано по одной фигурке для каждой формы. Число 154 описывает состав серии.

В Unreal на обеих досках проверены 53 позиции из 32 составов героев. В это число входит один общий серебряный меш двух лучников Йенненги. Он назначен игровому бойцу `Archers` и карточке Art Hub. Оба экземпляра прошли ArtView и Win64 Bench после объединения с актуальным ростером. Подставка занимает 79,24% диаметра клетки. [Кадры и журнал лучников](yennenga-archers/README.md).

Актуальный снимок Art Hub подтвердил 50 основных назначений и три игровые формы. 53 назначения приходятся на 52 карточки: Sun Wukong и его клоны используют одну карточку и сохраняют отдельные игровые масштабы. Для каждого назначения подтверждены меш, подставка, четыре материала P1/P2, путь упаковки, доступный K2 в админ-панели и архивный K2 с совпадающим масштабом на каждой доске. Максимальный измеренный радиус в позе на доске составляет 33,599988 UU при пределе 33,60 UU. Сверка использует снимок админ-панели и 106 ранее снятых кадров. [Назначения, масштабы, кадры и трассы](game-primary/current-readback.json).

Для 63 позиций нужен подтверждённый исходник. Лист 1c Loki дважды получил 8,1, основной меш Tripo экспортирован и прошёл технические проверки Blender и FBX. Анфас The Jabberwock G4 прошёл 1a с итогом 8,1. Для его черновика требуется отдельная схема с подвижными передними лапами и крыльями. Новые фронты Wolf G3, Kakodaemon G4 и The Jackalope G3 прошли визуальную приёмку 1a с итогом 8,1 каждый. Для этих трёх скульптов из Tripo выгружены и проверены GLB и по четыре ортопроекции этапа 1b. [Очередь черновиков](creature-pilot-tripo-queue.json). Парный фронт Rosencrantz & Guildenstern ждёт визуальной приёмки. [Брифы и фронты помощников](missing-sidekick-briefs.md) · [Четыре вида Loki](../../../../art/pipeline-candidates/ASSET-LOKI-001/20261128-draft-tripo/reports/ortho-inspection.jpg) · [Входы листа Loki](../../../../art/imagegen/concept-loki-norse-cast-codex/prompts/draft-1c/inputs.json) · [Приёмка The Jabberwock](../../../../art/pipeline-candidates/ASSET-THE-JABBERWOCK-001/evidence/acceptance-concept/20261128-tabletop-front-r2/final.json) · [Приёмка The Jackalope](../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/evidence/acceptance-concept/20261128-tabletop-front-r2/final.json) · [Приёмка Wolf](../../../../art/pipeline-candidates/ASSET-WOLF-001/evidence/acceptance-concept/20261128-tabletop-front-r1/final.json) · [Приёмка Kakodaemon](../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/evidence/acceptance-concept/20261128-tabletop-front-r2/final.json).

- [Единый реестр](registry.json) содержит точные значения `Hero.name`, назначения A01–A14, `ASSET_ID`, статусы карточек Art Hub, количества, маршруты, исходники и результаты на двух досках. The Jabberwock, The Jackalope и Kakodaemon видны в ArtHub в разделе Look Dev у Alice, Bigfoot и Pandora. В снимке ArtHub зафиксирован первоначальный статус «ожидает визуальной приёмки». Текущие результаты приёмки записаны в реестре серии. [Проверка карточек и превью в ArtHub](art-hub-lookdev/readback.json). `null` в статусе означает очередь, а в поле доски — отсутствие прогона в рамках серии.
- [Карточки связей Art Hub](../../hero-links.json) сопоставляют ключи ассетов с игровыми именами. Статусы `proposed` и `lookdev_only` описывают положение карточки в проекте.
- Исторические задачи Tripo и приёмки сохранены в отдельных полях реестра. Поле `tripo_job_id` относится к запуску для серебряной серии.
- Раздел `reconciliation` фиксирует 25 записей для сверки. В него входят заглушки `Unknown`, три именных записи помощников у чужих героев, устаревший счётчик Ms. Marvel без записей помощников и парный концепт Rosencrantz & Guildenstern. Инициализация партии пропускает именные записи даже при `hasSidekick=false`, поэтому ошибочные данные Bess, Patroclus и Daisy в БД могут породить лишних бойцов. Реестр серии относит их к Harry Houdini, Achilles и Dr. Jill Trent соответственно. [Инициализация помощников](../../../../backend/src/games/services/game-initialization.service.ts#L724) · [Исходный счётчик Ms. Marvel](../../../../backend/prisma/seed.ts#L49).
- У 63 строк стоит отметка об отсутствии подтверждения прав на найденный исходник или на использование образа в серии. Для них статус «нужен исходник» отражает условие задания. Записи о прежнем локальном прототипе оставлены в реестре. Повторная сверка подтвердила готовые H2LD для Bruce Lee, Angel и Ancient Leshen. В семи строках Buffy и Jurassic Park есть проектные 2D-концепты с описанным происхождением. Оснований для использования этих источников в серии в проекте не найдено.
- Для The Jabberwock, The Jackalope и Kakodaemon сохранены брифы стадии 1a, оригиналы Gemini, промпты и контрольные листы. Действующие версии Wolf, Kakodaemon, The Jackalope и The Jabberwock получены с помощью встроенного Codex ImageGen. Все четыре прошли по 13 автоматических проверок. Два игровых экземпляра Kakodaemon используют один дизайн. [Брифы помощников](missing-sidekick-briefs.md).
- Контрольный подсчёт выполнен read-only-запросом `Hero JOIN Card ON Card.heroId = Hero.id AND Card.count > 0` в рабочей PostgreSQL. Реестр сохраняет фактическое количество карт, включая отклонения от 30.

## Три ракурса пилотных существ

Листы Wolf, The Jackalope и Kakodaemon собраны из анфаса, левого профиля и вида сзади. Для каждого вида зафиксированы исходная ортопроекция и история генерации. В запрос вида сзади включён выбранный левый профиль.

| Фигура | Автоматические проверки | Визуальная приёмка | Материалы |
| --- | --- | --- | --- |
| Wolf | 34 PASS, 0 WARN, 0 FAIL | Нужны правки, 7,5 из 10 | [Лист](../../../../art/imagegen/concept-wolf-codex/sheet-wolf.png) · [Проверка](../../../../art/imagegen/concept-wolf-codex/checks-report.json) · [Итог](../../../../art/pipeline-candidates/ASSET-WOLF-001/evidence/acceptance-concept/20261128-sheet-r1/final.json) |
| The Jackalope | 34 PASS, 0 WARN, 0 FAIL | Принят, 8,1 из 10 | [Лист](../../../../art/imagegen/concept-the-jackalope-codex/sheet-the-jackalope.png) · [Проверка](../../../../art/imagegen/concept-the-jackalope-codex/checks-report.json) · [Итог](../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/evidence/acceptance-concept/20261128-sheet-r1/final.json) |
| Kakodaemon | 34 PASS, 3 WARN, 0 FAIL | Принят, 8,1 из 10 | [Лист](../../../../art/imagegen/concept-kakodaemon-codex/sheet-kakodaemon.png) · [Проверка](../../../../art/imagegen/concept-kakodaemon-codex/checks-report.json) · [Итог](../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/evidence/acceptance-concept/20261128-sheet-r1/final.json) |

В левом профиле Wolf хвост выступает за кромку подставки на 6 пикселей, в предыдущем варианте вынос составлял 61 пиксель. У The Jackalope хвост в пределах подставки, вынос морды предстоит измерить на меше. У Kakodaemon три предупреждения касаются верхнего поля от 3,729 до 3,936% при ориентире 4%. Все фигуры целиком входят в кадр.

Визуальные оценки даны двумя независимыми сессиями Codex по одному комплекту файлов. Для The Jackalope и Kakodaemon проверены слоты Front, Left и Back и совпадения с 128 записями источников Tripo. Обе заявки подготовлены без отправки. [The Jackalope](../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-h2-tripo/generation-request/generation-requests/dd80b77a67a5ba3e.json) · [Kakodaemon](../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-h2-tripo/generation-request/generation-requests/ac32bd53572a292a.json).

В черновике Wolf хвост локально подогнут к задним лапам. На левой ортопроекции вынос на 184 пикселя сменился просветом в 5 пикселей до кромки. Координаты групп всех четырёх лап и подставки сохранены. В области правки проверено отсутствие новых пересечений. Повторный лист r2 прошёл 35 проверок с 1 WARN и 1 FAIL. Масштаб трёх фигур совпал, но ImageGen выдал анфас 1055 × 1491 при 1086 × 1448 у профиля и вида сзади. Вариант G4 совпал по размеру кадра. Расхождение по высоте и линии подставки превысило допуски. Четыре попытки анфаса исчерпаны. Визуальные оценки для r2 не выставлялись. [Лист r2](../../../../art/imagegen/concept-wolf-codex-r2/sheet-wolf.png) · [Проверки](../../../../art/imagegen/concept-wolf-codex-r2/checks-report.json). [Ортопроекция](../../../../art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-tail-repair/orthos/ortho_left.png) · [Замеры](../../../../art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-tail-repair/reports/repair-readback.json).

## Пробы ригов на черновых мешах

После повторного импорта FBX Джекалоп прошёл девять проверок за 60 кадров. Максимальный дрейф размеченных опор составил 0,000023 UU. Сечение исходного меша показывает один общий задний контур под обеими лапами. Для раздельной деформации его предстоит разъединить. [Проба Джекалопа](../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-rig-probe/README.md).

Какодемон прошёл семь проверок после импорта FBX. Подставка и нижний виток сохраняют положение при раздельных жестах. Смещения активных запястий составили 73,92 и 25,02 мм в координатах черновика. [Проба Какодемона](../../../../art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-rig-probe/README.md).

Исправленный черновик Волка прошёл девять проверок за 60 кадров после повторного импорта FBX. Сечения подтвердили четыре раздельные опоры. В пяти контрольных позах хвост держит зазор от кромки подставки от 0,39 UU. [Проба Волка](../../../../art/pipeline-candidates/ASSET-WOLF-001/20261128-draft-rig-probe/README.md).

У Джекалопа исправлен контакт крупа с подставкой на локальной копии черновика. На четырёх высотах подтверждены четыре отдельных контура, площади обеих задних подошв сохранены. Исправленный GLB прошёл 43 проверки геометрии. Повтор пилотного рига на 60 кадрах прошёл девять проверок до и после импорта FBX. Стадия 1b и исходная задача Tripo сохранены в очереди. [Ракурсы и протокол](../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-hind-clearance/README.md).

Предел радиуса для обеих досок составляет 33,6 UU. В нейтральных черновых позах масштаб ограничивают выступающие части фигур. Замеры вершин сохранены для Волка, Джекалопа и Какодемона. Игровой масштаб зависит от финальных мешей и поз. [Габариты черновиков](creature-draft-footprints.json).

## Пилот A01

Achilles и Medusa идут по маршруту адаптации исходной геометрии в Unreal. Merlin идёт по маршруту ImageGen → Tripo Studio. Для фронта Merlin использованы проектный дизайн и эталон мастерства, а также отдельный промпт для сатинового серебра и упрощённого рельефа.

- [Фронт Merlin](../../../../art/imagegen/concept-merlin-codex/design/merlin-front.png)
- [Промпт ImageGen](../../../../art/imagegen/concept-merlin-codex/prompts/merlin-design-front-g1.txt)
- [Автоматические проверки фронта](../../../../art/imagegen/concept-merlin-codex/design/checks-report.json) — 13 PASS, 0 WARN, 0 FAIL
- [Приёмка фронта](../../../../art/pipeline-candidates/ASSET-MERLIN-001/evidence/acceptance-concept/20261127-front-r1/final.json) — 8,1 из 10
- [Лист Merlin](../../../../art/imagegen/concept-merlin-codex/sheet-merlin.png), [проверка левого профиля](../../../../art/imagegen/concept-merlin-codex/checks/side-orientation/checks-report.json) и [приёмка листа](../../../../art/pipeline-candidates/ASSET-MERLIN-001/evidence/acceptance-concept/20261127-sheet-r1/final.json) — 8,1 из 10, 0 FAIL
- [Групповые фикстуры Marmoreal и Sarpedon](pilot/fixtures/validation.json)
- [Повторное открытие серебряных мешей и материалов через Unreal MCP](pilot/ue-adaptation-verify.json). Пакеты UE находятся в отдельной рабочей копии. Для предпросмотра используется временное значение `TabletopMetal` в реестре фигур этой копии.

Приёмку фронта и листа провели два независимых Codex-ревью. В паре использованы разные сессии. Баллы, вето, порог и проверка SHA-256 сохранены. Код приёмки запускает этот профиль явной опцией `--acceptor codex`.

Черновик Merlin `1fc1b403-858b-41af-a0cc-64d16cbbcf74` стоил 30 кредитов. GLB c 1 963 662 треугольниками выгружен и проверен. [Source-spec](../../../../art/pipeline-candidates/ASSET-MERLIN-001/source-specs/tripo-1fc1b403-draft.json) и [ортопроекции](../../../../art/pipeline-candidates/ASSET-MERLIN-001/20261127-draft-tripo/orthos/ortho-framing.json).

Основная генерация `223281bc-bf53-48fd-9e40-b7e1d440ca4e` завершена. Studio получила Front, Left и Back и списала 60 кредитов. Экспорт H3.1 содержит 10 частей и 1 981 956 треугольников. В журнале AN-168 записано 90 кредитов за обе операции. [Source-spec основной генерации](../../../../art/pipeline-candidates/ASSET-MERLIN-001/source-specs/tripo-223281bc-cast.json), [настройки и проверка GLB](../../../../art/pipeline-candidates/ASSET-MERLIN-001/20261127-h2-tripo/reports/tripo-run.json).

Для Merlin собрана жёсткая литая фигурка на каноническом скелете с подставкой Ø32,448 × 5 UU. После удаления подставки Tripo и упрощения тела осталось 48 000 треугольников. В Unreal после повторного открытия обе стопы и посох касаются новой подставки с отклонением меньше 0,001 UU. Этот вариант предназначен для ArtView. [Отчёт Blender и FBX](../../../../art/pipeline-candidates/ASSET-MERLIN-001/20261127-cast-preview/export/blender-build.json), [повторная проверка Unreal](pilot/merlin-cast-ue-verify.json).

## Проверка на досках

На обеих досках использованы High и 1920 × 1080. Один клиент на доску снял K1 и все K2×2,5 с переключением Tab. В K1 цвет и контур ободка показывают команду, а поверхность клетки видна вокруг подставки. Детали фигур проверены по K2. Синяя метка команды сохраняет штатный шестиугольник вокруг круглой серебряной подставки. Пакет Win64 Development для этой проверки не собирался.

| Партия | Фигуры | Marmoreal | Sarpedon |
| --- | --- | --- | --- |
| Пилот | Achilles, Medusa, Merlin | [K1](pilot/marmoreal/K1.png) | [K1](pilot/sarpedon/K1.png) |
| 02 | King Arthur, Dr. Watson, Beowulf, Harpy | [K1](batch-02/marmoreal/K1.png) | [K1](batch-02/sarpedon/K1.png) |
| 03 | Sinbad, The Porter, Sherlock Holmes, Patroclus | [K1](batch-03/marmoreal/K1.png) | [K1](batch-03/sarpedon/K1.png) |
| 04 | Alice, Huntsman, The Genie, Merlin | [K1](batch-04/marmoreal/K1.png) | [K1](batch-04/sarpedon/K1.png) |
| 05 | Bigfoot, Robin Hood, Chupacabra, Bloody Mary | [K1](batch-05/marmoreal/K1.png) | [K1](batch-05/sarpedon/K1.png) |
| 06 | Little Red, Huntsman, Sun Wukong, Yennenga | [K1](batch-06/marmoreal/K1.png) | [K1](batch-06/sarpedon/K1.png) |
| 07 | Oda Nobunaga, Honor Guard ×2, Tomoe Gozen, Blackbeard | [K1](batch-07/marmoreal/K1.png) | [K1](batch-07/sarpedon/K1.png) |
| 08 | Harry Houdini, Bess, Blackbeard, Seadog ×2 | [K1](batch-08/marmoreal/K1.png) | [K1](batch-08/sarpedon/K1.png) |
| 09 | Dracula, The Sisters ×3, Invisible Man, Dr. Jekyll | [K1](batch-09/marmoreal/K1.png) | [K1](batch-09/sarpedon/K1.png) |
| 10 | Beowulf, Wiglaf, Outlaws ×2, Hamlet, Mr. Hyde | [K1](batch-10/marmoreal/K1.png) | [K1](batch-10/sarpedon/K1.png) |
| 11 | Shakespeare, три Wayward Sisters, Pandora | [K1](batch-11/marmoreal/K1.png) | [K1](batch-11/sarpedon/K1.png) |
| 12 | Annie Christmas, Dr. Jill Trent, Nikola Tesla, Robin Hood, Outlaws ×2 | [K1](batch-12/marmoreal/K1.png) | [K1](batch-12/sarpedon/K1.png) |
| 13 | Sun Wukong, Clones ×3, Robin Hood | [K1](batch-13/marmoreal/K1.png) | [K1](batch-13/sarpedon/K1.png) |
| 14 | Titania, Oberon, Shakespeare, Actor, Charlie, Daisy | [K1](batch-14/marmoreal/K1.png) | [K1](batch-14/sarpedon/K1.png) |
| 15 | Muhammad Ali, Shakespeare, Actor, Charlie, Daisy | [K1](batch-15/marmoreal/K1.png) | [K1](batch-15/sarpedon/K1.png) |
| 16 | Loki, Shakespeare, Actor, Charlie | [K1](batch-16/marmoreal/K1.png) | [K1](batch-16/sarpedon/K1.png) |

В партии 15 серебряная отливка Muhammad Ali сделана из подтверждённого игрового меша. На обеих досках при масштабе ×1,60 радиус подставки — 33,28 UU, 79,2% радиуса клетки. На всех 214 полукадровых замерах четырёх клипов максимальный радиус тела — 22,01 UU в масштабе игры. В Unreal повторно открыты шесть пакетов, сохранены канонический скелет и один Contact на кадре 7. [Marmoreal K2](batch-15/marmoreal/K2-MuhammadAli.png) · [Sarpedon K2](batch-15/sarpedon/K2-MuhammadAli.png) · [Повторное чтение UE](batch-15/ue-adaptation-verify.json) · [Габариты](batch-15/scale-proof.json).

В первых восьми партиях у 28 уникальных фигур проверены материал, силуэт, опора и клетка. Harpy использует один проверенный меш для трёх игровых экземпляров. Новые фигурки партий 03–08 используют нейтральный Idle для ArtView. Клинок Sinbad отчётливее в K2, а тонкие детали теряются на общем плане. [Повторное открытие партии 02](batch-02/ue-adaptation-verify.json), [повторное открытие партии 03](batch-03/ue-source-cast-verify.json).

В журнале ArtView 53 запуска клиента. В 32 прогонах сняты 16 партий на обеих досках, по одному запуску на доску. В первом пилотном запуске Marmoreal использовался старый бинарник H2LD. Кадры серебряных фигур на этой доске сняты после пересборки редактора, в составе основных прогонов. [Исходный кадр](pilot/baseline/marmoreal-K1-original.png), [журнал и полный набор K1 и K2](artview-runs.json).

| Дополнительные запуски ArtView | Число | Причина |
| --- | ---: | --- |
| Партия 08, проба и перепроверка на обеих досках | 4 | Проверить увеличенный масштаб и заменить перекрываемое штатное кольцо физическим ободком. [Прогоны партии 08](scale-80/batch08-scale-runs.json). |
| Партия 02 на обеих досках | 2 | Перепроверить Harpy после складывания крыльев и увеличения фигуры. [Повторные прогоны](scale-80/harpy/batch02-recapture.json). |
| Пилот и партии 03–07 на обеих досках | 12 | Подтвердить новый масштаб и ободки на уже проверенных составах. [Повторная съёмка](scale-80/series-recapture.json). |
| Партия 08 на обеих досках после интеграции | 2 | Повторить знакомые фикстуры на новой базе рабочей копии. [Проверка после интеграции](scale-80/latest-base-smoke/recapture.json). |

Попытка запуска партии 03 остановилась перед стартом клиента из-за занятого GPU. Она записана отдельно в журнале ArtView.

Для первых двух партий в рабочей копии временно использовалась стадия `TabletopMetal` в семи строках `S08HeroesV2.json`. Для партий 03, 04 и 05 добавлялись тестовые регистрации. В партии 04 также включена серебряная стадия Merlin для сравнения. После каждого прогона восстановлен исходный файл с контрольной суммой из журнала запусков. Материал и меши сохранены отдельными пакетами `TabletopMetal`. [Партия 03](batch-03/preview-registry-additions.json), [партия 04](batch-04/preview-registry-additions.json), [партия 05](batch-05/preview-registry-additions.json).

Партия 04 прошла повторное чтение через Unreal MCP и две групповые съёмки. На K1 различимы четыре основания с командной меткой. На K2 читаются клинок и юбка Alice, плащ и древко Huntsman, вытянутая рука The Genie и дым над лампой. У Huntsman торец топора образует третью точку опоры. У The Genie проверены три точки основания лампы. Alice, Huntsman и The Genie используют нейтральный Idle для ArtView. Состав команд в фикстуре выбран для сравнения. В реестре Huntsman закреплён за Little Red, Merlin за King Arthur. [Повторное чтение](batch-04/ue-source-cast-verify.json), [фикстуры](batch-04/fixtures/validation.json).

Партия 05 прошла повторное чтение через Unreal MCP и снята за два запуска. На K1 видны все четыре ободка и клетки. На K2 различаются широкая стойка Bigfoot, лук Robin Hood, шипы и хвост Chupacabra, овальное зеркало и шлейф Bloody Mary. Хвост выступает за радиус подставки до 3,16 UU. Целостность тетивы Robin Hood проверена на выгруженной геометрии Blender по 37 сечениям. Вблизи на зеркале Bloody Mary видны отдельные швы сегментации. [Повторное чтение](batch-05/ue-source-cast-verify.json), [фикстуры](batch-05/fixtures/validation.json), [геометрия Blender](batch-05/blender-visual-readback.json).

В партии 06 Little Red и Huntsman стоят на одной стороне с игровыми ролями героя и помощника. На K2 различимы топор и корзина Little Red, посох Sun Wukong, копьё и щит Yennenga. Торцы посоха и копья добавляют по третьей точке опоры. Две части древка Yennenga соединены с кистью внутри хвата. Разрыв исходной геометрии между ними равен 0,798 UU и в проверенных ракурсах не виден. Обе доски сняты за два запуска. [Повторное чтение](batch-06/ue-source-cast-verify.json), [геометрия Blender](batch-06/blender-visual-readback.json), [фикстуры](batch-06/fixtures/validation.json).

На обеих досках партия 07 показала два экземпляра Honor Guard с одним мешем Ashigaru. Для каждого записаны своя клетка и отдельный K2. Оба бойца находятся в команде Oda Nobunaga и используют основание помощника. После упрощения меша между креплением знамени и спиной оставался зазор 0,075 UU. Нижнюю часть крепления локально сдвинули на 0,240 UU. Повторная проверка нашла 42 пересечения треугольников в креплении и ни одного со шляпой. Катана отделена от плаща Oda Nobunaga. Правая подошва Tomoe Gozen находится на 0,036 UU выше плоскости подставки, фигура также опирается на левую стопу и нагинату. У Blackbeard в отдельном приближении читаются три рукоятки. Обе доски сняты за два запуска. [Повторное чтение](batch-07/ue-source-cast-verify.json), [фикстуры](batch-07/fixtures/validation.json), [отчёт Blender](batch-07/blender-visual-readback.json), [крупный план Blackbeard](batch-07/exports/Blackbeard/pistol-grip-detail.png).

В партии 08 оба Seadog в команде Blackbeard используют один меш PirateCrewman. Для каждого записан отдельный K2. Bess проверена в роли помощника Harry Houdini. Крупная проверка экспорта показывает три отдельных ключа Bess и просвет кольца 5,51 UU². У Harry сохраняются нагрудный замок и цепь на предплечье, у Seadog обе части топора соединены с кистью. Контрольные точки стоп изменились при повторном открытии FBX менее чем на 0,00008 UU. Обе доски сняты за два запуска. [Повторное чтение](batch-08/ue-source-cast-verify.json), [фикстуры](batch-08/fixtures/validation.json), [отчёт Blender](batch-08/blender-visual-readback.json).

## Увеличенный масштаб на доске

В ArtView обе доски используют клетку диаметром 84 UU. У Гарри исходная подставка Ø41,6 UU занимала примерно половину диаметра. Для партии 08 увеличены тело и подставка в 1,60 раза при прежней камере и освещении. Подставки Гарри и Blackbeard занимают 79,2% диаметра клетки, подставки помощников — 61,8%. Золотой сплошной и синий секционный ободки теперь нанесены на саму подставку. На обеих досках сняты K1 и пять K2 с одинаковыми позициями фигур. [Marmoreal до и после](scale-80/marmoreal-before-after.jpg), [Sarpedon до и после](scale-80/sarpedon-before-after.jpg), [журнал четырёх запусков](scale-80/batch08-scale-runs.json).

Предел в 80% относится к горизонтальному габариту с учётом подставки, оружия и выступов скульптуры. Измеряется наибольшее горизонтальное расстояние от центра до вершины меша. Это сохраняет запас при развороте фигуры. Oda Nobunaga, Chupacabra, Sinbad и Little Red получили собственные пределы из-за катаны, хвоста, сабли и топора. [Измерения в Unreal](scale-80/measurements.json), [расчёт масштаба](scale-80/scale-proof.json), [параметры ободков партии 08](scale-80/batch08-pedestals-verify.json).

Harpy получила более собранные крылья. Высота фигуры выросла с 42 до 63 UU. На 191 проверенном кадре исходных анимаций и позы покоя максимальный радиус достиг 32,83 UU при пределе 33,6 UU. После импорта сохранены привязка к исходному скелету и четыре клипа. Партия 02 переснята на обеих досках. [Harpy до и после](scale-80/harpy/marmoreal-before-after.png), [отчёт об анимациях](scale-80/harpy/harpy-fold-build-report.json), [проверка Unreal](scale-80/harpy/harpy-ue-verify.json), [журнал повторных запусков](scale-80/harpy/batch02-recapture.json).

Исходный замер в Blender охватил 28 клипов семи фигур, включая Harpy, и 1489 выборок с полукадрами и позами покоя. Использованы FBX, совпадающие с исходниками текущих Unreal-пакетов. При фиксированном центре клетки девять клипов превысили 33,6 UU. У King Arthur, Medusa, Achilles и Beowulf это LungeAttack и DeathSettle, у Beowulf также Idle. Максимум — 59,56 UU у King Arthur в LungeAttack на 0,271 с. У Merlin радиус корпуса постоянен, потому что отливка привязана к `root`. Замер относится к деформированным вершинам и подставке вокруг центра клетки. Перемещение и наклон на уровне игрового актора измеряются отдельно. [Исходники, хэши и замеры](scale-80/animation-envelope.json). Семь проверенных поправок вошли в игровой реестр клипов. Оседание Achilles проходит тот же предел с исправленным клипом в отдельной копии. [Состояние клипов](../../animation-refs/tabletop-metal/README.md).

Партия 09 впервые снята в увеличенном масштабе. Dracula, Invisible Man, Dr. Jekyll и три экземпляра The Sisters проверены на обеих досках. У The Sisters одна модель с тремя опорными точками подола, у каждого экземпляра свой K2. В двух запусках сняты 14 кадров. [Кадры партии](batch-09/review.jpg), [повторное чтение](batch-09/ue-source-cast-verify.json), [журнал запусков](batch-09/capture-summary.json).

В партии 10 проверены Mr. Hyde, Hamlet, Wiglaf и Little John. В фикстурах Little John используется для двух экземпляров `Outlaws`, оба получили отдельные K2 на каждой доске. В базе четыре экземпляра с одним визуальным представителем. Длина рапиры Hamlet ограничила масштаб до 1,5443×, чтобы сохранить габарит в 80% клетки. [Кадры партии](batch-10/review.jpg), [контакты и оружие](batch-10/blender-visual-readback.json), [проверка габаритов](batch-10/scale-proof.json).

В партии 11 проверены Shakespeare, Pandora и три разные Wayward Sisters. У двух сестёр посохи опираются на подставки. Дым Pandora и третьей сестры образует непрерывную геометрию с сосудом. У всех пяти подставки занимают 79,2% диаметра клетки. [Кадры партии](batch-11/review.jpg), [проверка геометрии](batch-11/blender-visual-readback.json).

В партии 12 проверены Annie Christmas, Dr. Jill Trent и Nikola Tesla. У Annie шест опирается на подставку, у Tesla сохранены раздельные ветви катушки, у Jill закреплены прибор и планшет. Два дополнительных экземпляра Outlaws с Robin Hood сняты в отдельных клетках. Вместе с партией 10 зафиксированы все четыре экземпляра с одним мешем Little John. [Кадры партии](batch-12/review.jpg), [проверка геометрии](batch-12/blender-visual-readback.json), [отдельные K2](batch-12/capture-summary.json).

В партии 13 три Clones использовали один меш с той же геометрией, скелетом и Idle, что у Sun Wukong. Масштаб помощников задан отдельно для узнаваемой разницы с героем. У каждого клона своя клетка и отдельный K2 на обеих досках. [Кадры партии](batch-13/review.jpg), [сверка меша и скелета](batch-13/ue-clone-verify.json), [фикстуры и K2](batch-13/capture-summary.json).

В партии 14 Titania, Oberon, Actor, Charlie и Daisy прошли повторное чтение в Unreal и обе доски. Titania увеличена в 1,559 раза. Крылья доводят её горизонтальный радиус до 33,5996 UU. Четыре помощника увеличены примерно в 1,60 раза. Три игровых экземпляра Actor используют один меш, на досках снят один экземпляр. [Кадры партии](batch-14/review.jpg), [проверка Blender](batch-14/blender-visual-readback.json), [проверка Unreal](batch-14/ue-source-cast-verify.json), [пять задач Tripo](helper-stage0/h2-production-jobs.json).

Все 28 мешей первых восьми партий пересняты с итоговым масштабом на обеих досках. Журнал сохраняет ещё два запуска 1,55×, на которых выяснилось, что увеличенная подставка закрывает прежний ободок. Каждый окончательный запуск проверял диаметр клетки, эталон настроек рендера, меш, команду, наблюдаемый масштаб и порядок K2. [Повторная съёмка](scale-80/series-recapture.json), [сравнение фигур с индивидуальными ограничениями](scale-80/capped-by-footprint.jpg), [рассчитанные строки ArtView](scale-80/scaled-preview-rows.json).

После сборки на базе `595da2541` партия 08 повторно прошла обе доски с теми же позициями, камерой и масштабом 1,60×. В каждом запуске сняты K1 и пять K2. [Повторный прогон](scale-80/latest-base-smoke/recapture.json), [Marmoreal](scale-80/latest-base-smoke/marmoreal/K1.png), [Sarpedon](scale-80/latest-base-smoke/sarpedon/K1.png).

Для следующей партии `measure_preview_footprints_ue.py` читает вершины сценических мешей через MCP. `apply_preview_scale.py` на их основе сохраняет отдельный реестр ArtView и таблицу расчётов. `paint_pedestal_rims_ue.py` наносит ободок и в режиме `verify` повторно считывает сохранённые параметры обеих команд. Камера и размеры клеток в этих прогонах совпадают со старыми фикстурами.

Для повторной съёмки партии 08 запустите из рабочей копии серии с собранным UnmatchedEditor. Команда создаст K1 и K2 на обеих досках в новом каталоге. Реестр ArtView применяется на время прогона и восстанавливается после выхода клиента.

```powershell
$sha = (Get-FileHash unreal/Unmatched/Config/Heroes/S08HeroesV2.json).Hash
python tools/art/tabletop_metal/recapture_tabletop_scale.py --worktree . --published --baseline-sha $sha --batch batch-08 --output C:/tmp/tabletop-metal-batch08-replay
```

Параметр `--batch` выбирает любую прошедшую приёмку партию из таблицы, `--map` оставляет одну доску, а `--dry-run` показывает план съёмки без запуска Unreal.

## Основная модель в игре

В игровом реестре `unreal/Unmatched/Config/Heroes/S08HeroesV2.json` 53 записи стадии `TabletopMetal`. Реестр хранит проверенный масштаб, владельца, ссылку на карточку ArtHub и кадр K2. В админке эти поля видны в разделе **Арт-хаб → Look-dev и концепты → Модель в игре**. [Снимок ArtHub первой партии](game-primary/art-hub.png).

У `Jekyll & Hyde` в матче используется Dr. Jekyll, у `The Wayward Sisters` первая сестра. Mr. Hyde и две другие сестры показаны в ArtHub как варианты фигур. Текущие правила матча создают по одному бойцу для этих двух записей. Имена помощников проверяются вместе с владельцем, поэтому, например, Daisy у Dr. Jill Trent не затрагивает одноимённого помощника Golden Bat.

Восемь анимированных фигур используют свои четыре клипа. У 44 скульптур есть нейтральный Idle и общие игровые реакции на попадание и исчезновение. Основные цвета команды и измеренные габариты сохраняются. [Прочитанные параметры материалов UE](game-primary/ue-materials-verify.json).

При первой проверке штатных моделей в пакете Win64 Development выполнены два отдельных запуска с `-Bench`, по одному на Marmoreal и Sarpedon. В двух тестовых матчах штатный реестр загрузил все восемь фигур с их материалами и проверенным масштабом. В пакете найдены реестр, меши, материалы и клипы всех 50 фигур. Прошли 28 тестов Unreal и 155 тестов ArtHub. Все четыре кадра соответствуют эталону High. [Проверка пакета](game-primary/packaged-readback.json), [Marmoreal K1](game-primary/marmoreal/K1.png), [Marmoreal K2](game-primary/marmoreal/K2.png), [Sarpedon K1](game-primary/sarpedon/K1.png), [Sarpedon K2](game-primary/sarpedon/K2.png).

## Новые фигуры в работе

### Loki

В партии 16 Локи прошёл две съёмки ArtView. В каждом запуске сняты один общий K1 и четыре K2. Повторное чтение в Unreal подтвердило 44 306 треугольников, штатный скелет, обе опоры стоп и материалы двух команд. Нейтральная секундная поза служит для проверки фигурки. Она прошла проверку контактов и сохраняет положение костей на трёх контрольных кадрах в Unreal. Производственные клипы остаются отдельным этапом. [Marmoreal K2](batch-16/marmoreal/K2-Loki.png) · [Sarpedon K2](batch-16/sarpedon/K2-Loki.png) · [Чтение пакетов](batch-16/ue-verify.json) · [Журнал](batch-16/capture-summary.json).

Отдельный пакет Win64 Development загрузил Локи на обеих досках в двух запусках Bench. В первом пакете отсутствовали ресурсы Локи, поэтому после добавления трёх каталогов в настройки их приготовили повторно. Клиент из первого пакета не запускался. ArtHub рабочей копии подтвердил назначение и кадр K2. Кадры и отчёт относятся к первой проверенной сборке Loki. [Отчёт пакета](batch-16/packaged/readback.json) · [Marmoreal K2](batch-16/packaged/marmoreal/K2-Loki.png) · [Sarpedon K2](batch-16/packaged/sarpedon/K2-Loki.png) · [Назначение ArtHub](batch-16/art-hub-readback.json) · [Редакторский тест](batch-16/editor-automation.json).

Повторная проверка пакета Win64 после объединения актуальных данных серии прошла на Marmoreal и Sarpedon. Два запуска Bench загрузили серебряный меш, штатный скелет, подставку с материалом P1 и масштаб ×1,60. Все четыре кадра 1920×1080 соответствуют эталону High. В пакете подтверждены игровой реестр и десять ресурсов Loki. Редакторский модуль собран отдельно. Тест Unreal загрузил меши, материалы, штатные скелеты и клипы без ошибок. [Редакторский тест](batch-16/editor-automation.json). [Отчёт повторной проверки](batch-16/packaged-current-roster/readback.json) · [Marmoreal K2](batch-16/packaged-current-roster/marmoreal/K2-Loki.png) · [Sarpedon K2](batch-16/packaged-current-roster/sarpedon/K2-Loki.png).

У Loki проверены обе версии H2, рабочая в Blender и повторно импортированная из FBX. В каждой прошли 14 из 14 проб деформации. При подъёме левой руки максимальный просвет составил 8 пикселей при пределе 8, открытых контуров нет. В фигуре 44 306 треугольников, в подставке 2 260. На боковой стенке подставки в студийном превью с атласом H2 видны линии. В Unreal процедурная подставка с общим материалом устранила эти линии. На обеих досках она занимает 79,2% диаметра клетки при масштабе ×1,60. [Сравнение с концептом](../../../../art/pipeline-candidates/ASSET-LOKI-001/20261128-h2-bake-r2/preview/compare-front.jpg) · [Проверка швов](../../../../art/pipeline-candidates/ASSET-LOKI-001/20261128-h2-bake-r2/reports/seams-report.json) · [Варианты доработки](../../../../art/pipeline-candidates/ASSET-LOKI-001/20261128-h2-seam-repair/sleeve-trials.json).

### Черновики для пилотных ригов

В Tripo Studio H3.1 по одному анфасу получены черновики Wolf, The Jackalope и Kakodaemon. За каждую задачу списано 30 кредитов. Баланс изменился с 19 350 до 19 260. Проверены контейнеры GLB, хэши входов, регистрации исходников и по четыре ортопроекции. Для всех трёх выбран настоящий левый профиль для слота LEFT. [Очередь с UUID, хэшами входов и ссылками](creature-pilot-tripo-queue.json).

| Фигура | Треугольники в черновике | Проверка перед следующим этапом |
| --- | ---: | --- |
| Wolf | 1 918 040 | В профиль морда и хвост вынесены за край подставки. Сохранить четыре опоры и убрать вынос хвоста. |
| The Jackalope | 1 913 910 | На профильной проекции бедро доходит до подставки. Сохранить четыре опоры, отделить круп и убрать вынос хвоста. |
| Kakodaemon | 1 889 326 | Опорная дуга непрерывна. На фронте кисть и локоть выступают за подставку. На следующем меше проверить просвет между кистью и дугой и полный габарит. |

Разметка ракурсов, входы и промпты 1c сохранены для [Wolf](../../../../art/imagegen/concept-wolf-codex/prompts/draft-1c/inputs.json), [The Jackalope](../../../../art/imagegen/concept-the-jackalope-codex/prompts/draft-1c/inputs.json) и [Kakodaemon](../../../../art/imagegen/concept-kakodaemon-codex/prompts/draft-1c/inputs.json). Замеры профилей пока относятся к черновикам. Проверка габарита на обеих досках следует после сборки игровых мешей.

У Little Red, Huntsman, The Genie и Alice фронты прошли по 13 автоматических проверок. Две независимые проверки Codex подтвердили 8,1 у первых трёх фигур и 8,8 у Alice. Tripo списала по 30 кредитов за черновики. Сохранены GLB, хэши, четыре ортопроекции на фигуру и параметры задания. В реестре эти операции указаны как этап 1b. [Журнал кредитов](../../../game-design/visual/credits-ledger.json).

У Alice правая ортопроекция показывает рукоять и клинок. На левой их закрывают рука и юбка. Для Alice выбран правый профиль, для остальных трёх — левый.

Все четыре листа 1c прошли `check_concept_views.py` с нулём FAIL. У Huntsman есть одно предупреждение о связности фронтальной маски, которое передано на визуальную оценку. Сторона каждого профиля дополнительно сверена с ортопроекцией своего черновика. Результаты приёмки и дальнейшие задачи Tripo записываются по каждой фигуре в реестре.

В основную генерацию прошли Alice (8,8), Huntsman (8,1) и The Genie (8,1). Итог Little Red r1 составил 7,5 из-за перекрытия руки с корзиной и дальнего хвата топора. Исправленный фронт r2 получил 8,1. На строгом левом ракурсе нового черновика рука с корзиной отделена по высоте от дальнего хвата топора. [Итог листа r1](../../../../art/pipeline-candidates/ASSET-LITTLE-RED-001/evidence/acceptance-concept/20261127-sheet-r1/final.json), [фронт r2](../../../../art/pipeline-candidates/ASSET-LITTLE-RED-001/evidence/acceptance-concept/20261127-tabletop-front-r2/final.json).

| Фигура | Задача Tripo 2 | Кредиты | Геометрия |
| --- | --- | --- | --- |
| Alice | [ea4da65a](../../../../art/pipeline-candidates/ASSET-ALICE-001/20261127-h2-tripo/reports/tripo-run.json) | 60 | 11 частей, 1 988 712 треугольников |
| Huntsman | [196bc466](../../../../art/pipeline-candidates/ASSET-HUNTSMAN-001/20261127-h2-tripo/reports/tripo-run.json) | 60 | 14 частей, 1 996 072 треугольника |
| The Genie | [c6feec77](../../../../art/pipeline-candidates/ASSET-THE-GENIE-001/20261127-h2-tripo/reports/tripo-run.json) | 30 | Один меш, 1 927 096 треугольников |

Studio дважды вернула по 60 кредитов за сбой генерации The Genie с сегментацией. Те же три ракурса дали GLB с параметром Parts off. В Blender отделена подставка Studio по измеренной границе, сохранены лампа и непрерывная опора через дым. У трёх новых фигур после подготовки в Blender по 45 000 треугольников. [Экспорты Blender и отчёты](batch-04/exports/), [журнал кредитов](../../../game-design/visual/credits-ledger.json).

Листы Bigfoot, Robin Hood, Chupacabra и Bloody Mary прошли 33 автоматические проверки с нулём FAIL и получили по 9,4 у независимого приёмщика. Для каждого подтверждён строгий левый профиль. Studio получила Front, Left и Back с настройками H3.1, Balanced, Parts on и Private. За четыре основных задания списано 240 кредитов. В Blender у всех четырёх фигур установлена подставка Ø41,6 × 6 UU. [Экспорты и отчёты партии](batch-05/exports/), [журнал кредитов](../../../game-design/visual/credits-ledger.json).

| Фигура | Задача Tripo 2 | Геометрия |
| --- | --- | --- |
| Bigfoot | [eda22aca](../../../../art/pipeline-candidates/ASSET-BIGFOOT-001/20261127-h2-tripo/reports/tripo-run.json) | 15 частей, 1 894 590 треугольников |
| Robin Hood | [9b24d073](../../../../art/pipeline-candidates/ASSET-ROBIN-HOOD-001/20261127-h2-tripo/reports/tripo-run.json) | 16 частей, 1 934 314 треугольников |
| Chupacabra | [055c4b72](../../../../art/pipeline-candidates/ASSET-CHUPACABRA-001/20261127-h2-tripo/reports/tripo-run.json) | 17 частей, 1 972 982 треугольника |
| Bloody Mary | [0f4d6979](../../../../art/pipeline-candidates/ASSET-BLOODY-MARY-001/20261127-h2-tripo/reports/tripo-run.json) | 16 частей, 1 886 567 треугольников |

У Sun Wukong и Yennenga две независимые проверки подтвердили фронты с 8,1. Их листы 1c и исправленный лист Little Red получили по 9,4 и ноль FAIL. Studio получила правый профиль Yennenga и левые профили Sun Wukong и Little Red. Каждая основная задача списала 60 кредитов. [Задача Sun Wukong](../../../../art/pipeline-candidates/ASSET-SUN-WUKONG-001/20261127-h2-tripo/reports/tripo-run.json), [задача Yennenga](../../../../art/pipeline-candidates/ASSET-YENNENGA-001/20261127-h2-tripo/reports/tripo-run.json), [задача Little Red](../../../../art/pipeline-candidates/ASSET-LITTLE-RED-001/20261127-h2-tripo/reports/tripo-run.json).

У Oda Nobunaga, Tomoe Gozen, Blackbeard и Ashigaru листы 1c получили по 9,4 и прошли 33 автоматические проверки. Для Oda Nobunaga и Blackbeard использован строгий правый профиль, для Tomoe Gozen и Ashigaru — левый. Четыре основные задачи в Studio списали 240 кредитов. [Задача Oda Nobunaga](../../../../art/pipeline-candidates/ASSET-ODA-NOBUNAGA-001/20261127-h2-tripo/reports/tripo-run.json), [задача Tomoe Gozen](../../../../art/pipeline-candidates/ASSET-TOMOE-GOZEN-001/20261127-h2-tripo/reports/tripo-run.json), [задача Blackbeard](../../../../art/pipeline-candidates/ASSET-BLACKBEARD-001/20261127-h2-tripo/reports/tripo-run.json), [задача Ashigaru](../../../../art/pipeline-candidates/ASSET-ASHIGARU-001/20261127-h2-tripo/reports/tripo-run.json).

Для Harry, Bess и Seadog приняты левые профили. Листы получили 8,8, 9,4 и 8,8 соответственно. Три задачи в Studio списали 180 кредитов. [Задача Harry](../../../../art/pipeline-candidates/ASSET-HARRY-HOUDINI-001/20261127-h2-tripo/reports/tripo-run.json), [задача Bess](../../../../art/pipeline-candidates/ASSET-BESS-HOUDINI-001/20261127-h2-tripo/reports/tripo-run.json), [задача Seadog](../../../../art/pipeline-candidates/ASSET-PIRATE-CREWMAN-001/20261127-h2-tripo/reports/tripo-run.json).

Для Yennenga Archer сохранены черновой GLB, его ортопроекции, левый профиль и задний вид 1c. Автопроверка профиля и заднего вида дала 25 PASS, 0 WARN и 0 FAIL. ImageGen отклонил оба запроса для фронта на этапе проверки входных данных. Эти два вида относятся к раннему черновику. [Два ранних вида](../../../../art/imagegen/concept-yennenga-archer-codex/checks/side-back/sheet-yennenga-archer.png) · [Проверки](../../../../art/imagegen/concept-yennenga-archer-codex/checks/side-back/checks-report.json) · [Первая попытка](../../../../art/imagegen/concept-yennenga-archer-codex/checks/front-g1/moderation-receipt.json) · [Повтор](../../../../art/imagegen/concept-yennenga-archer-codex/checks/front-g2/moderation-receipt.json).

Сечения чернового GLB Yennenga Archer подтвердили сращение тетивы с левым предплечьем. Оба плеча лука и контакт обеих стоп с исходной подставкой сохранены. На основном экспорте повторить проверку в зоне кисти. Если перемычка повторится, отделить тетиву и проверить зазор на игровых позах. [Измерения черновика](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261127-draft-tripo/reports/archer-draft-geometry.json) · [Сечения](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261127-draft-tripo/reports/bowstring-forearm-sections.png).

На той же геометрии проверили прямую тетиву после поворота свободных плеч лука на 21° вокруг хвата. Хват, стопы и подставка сохраняют исходные координаты. У предплечья расчётный зазор составляет не менее 5,046 мм в координатах метрового черновика. У верхнего крепления остаётся около 0,05 мм, поэтому на производственном меше этот участок требует повторного замера. Проверена схема правки, включая обе точки крепления. В производственной геометрии ещё предстоит восстановить поверхность предплечья в месте сращения и соединить новую тетиву с плечами лука. [Схема](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261127-draft-tripo/reports/bowstring-fit-proof.png) · [Замеры](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261127-draft-tripo/reports/string-repair-proof.json).

Правка собрана в черновом `.blend` и проверена после повторного импорта GLB. Новая тетива проходит с зазором не менее 5,05 мм у предплечья и 1,65 мм по свободному пролёту в масштабе метрового черновика. Оба конца погружены в крепления. Тетива хранится отдельным компонентом. Из исправленного меша сняты четыре ортопроекции для согласования листа 1c. [Прототип и воспроизведение](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-draft-bowstring-repair/README.md) · [Сравнение](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-draft-bowstring-repair/reports/orthos-before-after.jpg).

Новый лист 1c лучника Йенненги собран в ImageGen из исправленного черновика. Автопроверка дала 36 PASS, одно предупреждение по верхнему полю заднего вида и ноль FAIL. Два независимых приёмщика поставили 8,1. Tripo Studio получила Front, Left и Back в приватной задаче H3.1 с разбиением Balanced и списала 60 кредитов. Выгруженный GLB содержит 14 частей. Blender подтвердил опору обеих стоп. В исправленном GLB пересечение тетивы с предплечьем устранено, зазор в нейтральной позе составляет не менее 1,002 мм в масштабе исходника. Пробная ретопология с исправленной посадкой подошв дала 38 739 треугольников и сохранила девять проверяемых контактов и просветов. 8K/PBR-дубль получен и проверен за дополнительные 35 кредитов. Риг и обе доски проверены. [Два лучника на досках](yennenga-archers/README.md). [Пробная ретопология](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-h2-bowstring-clearance/stage-3/stage-3-preparation.md). [Правка тетивы](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-h2-bowstring-clearance/README.md). [Замеры готового экспорта](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-h2-tripo/README.md). [Лист 1c](../../../../art/imagegen/concept-yennenga-archer-codex-r2/sheet-yennenga-archer.png) · [Итог приёмки](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/evidence/acceptance-concept/20261128-sheet-r1/final.json) · [Задача Tripo](../../../../art/pipeline-candidates/ASSET-YENNENGA-ARCHER-001/20261128-h2-tripo/reports/tripo-run.json).

Для Rosencrantz использован ранее принятый фронт с оценкой 9,4. Tripo Studio H3.1 списала 30 кредитов. Черновой GLB проверен и зарегистрирован, сохранены четыре ортопроекции. Он изображает одного придворного. Для игрового слота выбран фронт G2 с обоими придворными на общей подставке. Автоматическая проверка дала 13 PASS, 0 WARN и 0 FAIL. Парный фронт ждёт независимой визуальной приёмки. [Отчёт Tripo](../../../../art/pipeline-candidates/ASSET-ROSENCRANTZ-001/20261127-draft-tripo/reports/tripo-run.json) · [Ортопроекции](../../../../art/pipeline-candidates/ASSET-ROSENCRANTZ-001/20261127-draft-tripo/orthos/ortho-framing.json) · [Парный фронт G2](../../../../art/imagegen/concept-rosencrantz-pair-codex/checks/front-g2/rosencrantz-pair-front.png) · [Пакет приёмки G2](../../../../art/imagegen/concept-rosencrantz-pair-codex/checks/front-g2/acceptor-prompt.md) · [Статус](../../../../art/imagegen/concept-rosencrantz-pair-codex/paired-design-review.json).

Для Бармаглота G4 и парного фронта G2 подготовлены локальные пакеты черновика H3.1. Файлы на 1086 × 1448 совпали по SHA-256 с материалами приёмки. Среди 130 зарегистрированных исходников и 200 прежних пакетов таких входов не найдено. Бармаглот ждёт решения по `rig-contract/3`. Парная фигурка ждёт визуальной приёмки G2. Перед отправкой каждого пакета сверяется живая история Tripo Studio. [Пакеты, хэши и проверка дублей](draft-preflight/readback.json).

При повторной сборке Blender исходные GLB нужно восстановить по задаче Studio и сверить SHA-256 из source-spec. Повторный импорт Unreal использует сохранённые FBX и отчёты из каталогов партий.

Для Muhammad Ali свежая сборка Win64 Development подтвердила серебряный меш, синий ободок, масштаб ×1,60 и четыре клипа на обеих досках. Два запуска Bench использовали готовые фикстуры Али. [Отчёт сборки и чтения](batch-15/packaged/readback.json) · [Marmoreal K2](batch-15/packaged/marmoreal/K2-MuhammadAli.png) · [Sarpedon K2](batch-15/packaged/sarpedon/K2-MuhammadAli.png) · [Назначение ArtHub](batch-15/art-hub-readback.json).
