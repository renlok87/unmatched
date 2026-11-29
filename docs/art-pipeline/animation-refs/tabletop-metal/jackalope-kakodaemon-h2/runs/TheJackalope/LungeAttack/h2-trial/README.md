# Проба выпада Джекалопа на H2

Из варианта A взято начало подачи морды и груди на кадрах 24–36. На исправленном риге из 18 костей поставлен один акцент на кадре 7 и возврат в точную нейтраль на кадре 14. Клип содержит 15 ключей при 24 fps. Пасть остаётся закрытой, рога и уши движутся вместе с головой. Полный ролик Flow требует пересъёмки. [Разбор пары](../review.json) · [Протокол](run.json).

В Blender и после отдельного повторного открытия пакета Unreal проверены по 57 поз с шагом в четверть кадра. В акценте морда подаётся на 0,428 UU вперёд и на 0,646 UU вниз. Максимальное смещение подошвы в проверке Unreal — 0,00030 UU. Начальная и конечная позы совпадают. [Проверка Blender](blender-roundtrip.json) · [Проверка Unreal](unreal-readback.json) · [Проверка геометрии из Unreal](unreal-skinned-readback.json).

При масштабе ×1,60 радиус тела составил 26,82354 UU при лимите 33,60. Измерение исходной неподвижной подставки дало 33,60000046 UU. Строгий лимит без округления для фигуры вместе с подставкой не подтверждён. Проба проверена на обеих досках в отдельной копии игры. [Редактируемый Blender](AM_TheJackalope_LungeAttack_FlowCueTrial.blend) · [FBX анимации](AM_TheJackalope_LungeAttack_FlowCueTrial.fbx) · [Изолированный пакет Unreal](preview-package/AM_TheJackalope_LungeAttack_FlowCueTrial.uasset).

## Воспроизведение проверки

Скрипты берут исходники из полного checkout, заданного в UNMATCHED_REPO_ROOT, и сохраняют результаты в отдельный существующий каталог JACKALOPE_LUNGE_RUN_DIR с именем jackalope-lunge-flow-cue. Сначала запустите скрипт Blender, затем в новом процессе повторите запуск с аргументами -- --audit. [Скрипт Blender](scripts/author_jackalope_lunge.py).

Для проверки Unreal подготовьте изолированный ue-project/CreatureAdmissionPreflight.uproject с тремя каноническими пакетами Джекалопа и их исходным манифестом source-preview.json. Запустите командлет Python дважды, установив JACKALOPE_LUNGE_PHASE сначала в import, затем в readback. Проверка геометрии также читает экспорт канонической нейтрали с предпросмотровой моделью. Хэши диагностических экспортов приведены в отчёте. [Каноническая нейтраль](../../../../../../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-paw-weight-correction/canonical-preview/readback.json) · [Импорт и повторное чтение](scripts/jackalope_lunge_ue.py) · [Проверка геометрии](scripts/audit_jackalope_lunge_ue_skin.py).

Кадры в начале, в акценте и в конце сверены с трассой Unreal. [Marmoreal](../../board-check-idle-lunge/marmoreal-jackalope-lungeattack.jpg) · [Sarpedon](../../board-check-idle-lunge/sarpedon-jackalope-lungeattack.jpg) · [Протокол](../../board-check-idle-lunge/board-verification.json).
