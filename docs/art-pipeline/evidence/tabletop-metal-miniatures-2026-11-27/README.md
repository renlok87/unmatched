# Серебряные настольные миниатюры

Рабочий реестр охватывает 70 героев с положительным `Card.count`. В нём 121 строка фигур и 154 экземпляра по подтверждённым связям и решениям о повторном использовании скульпта. У форм Jekyll и Hyde указано по одной фигурке для каждой формы. Число 154 описывает состав серии.

- [Единый реестр](registry.json) содержит точные значения `Hero.name`, назначения A01–A14, идентификаторы Art Hub, количества, маршруты, исходники и результаты на двух досках. `null` в статусе означает очередь, а в поле доски — отсутствие прогона в рамках серии.
- [Карточки связей Art Hub](../../hero-links.json) сопоставляют ключи ассетов с игровыми именами. Статусы `proposed` и `lookdev_only` описывают положение карточки в проекте.
- Исторические задачи Tripo и приёмки сохранены в отдельных полях реестра. Поле `tripo_job_id` относится к запуску для серебряной серии.
- Раздел `reconciliation` фиксирует 25 записей для сверки. В него входят заглушки `Unknown`, устаревшие имена помощников, два безымянных слота Ms. Marvel и исходник Rosencrantz, покрывающий одного участника пары Hamlet.
- У 66 строк стоит отметка об отсутствии подтверждения прав на найденный исходник или на использование образа в серии. Для них статус «нужен исходник» отражает условие задания. Записи о прежнем локальном прототипе оставлены в реестре.
- Контрольный подсчёт выполнен read-only-запросом `Hero JOIN Card ON Card.heroId = Hero.id AND Card.count > 0` в рабочей PostgreSQL. Реестр сохраняет фактическое количество карт, включая отклонения от 30.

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

Основная генерация `223281bc-bf53-48fd-9e40-b7e1d440ca4e` отправлена за 60 кредитов. Studio получила Front, Left и Back. Связь с обеими операциями записана в журнале AN-168.

Первый запуск Marmoreal использовал базовые меши H2LD. Скопированный бинарник был собран до миграции реестра героев в JSON, поэтому понадобились новая сборка рабочей копии и повторный запуск. [Исходный кадр K1](pilot/baseline/marmoreal-K1-original.png), [трассировка путей](pilot/baseline/marmoreal-trace.txt).

## Следующая партия

Подготовлены четыре фигуры для одного общего кадра на каждой карте. Состав — King Arthur, Dr. Watson, Beowulf и одна Harpy. Позиции, владельцы и штатные исходные меши проверены статически. [Фикстуры](batch-02/fixtures/validation.json).
