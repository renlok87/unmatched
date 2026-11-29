# Проба реакции Джекалопа на попадание на H2

Из варианта A взят компактный откат груди и морды на кадрах 24–36. На исправленном риге из 18 костей поставлена одна реакция с акцентом на кадре 2 и возвратом к нейтрали на кадре 7. Кадры 7–10 удерживают нейтраль. Клип содержит 11 ключей при 24 fps. Пасть закрыта, уши и рога сохраняют форму. Полный ролик Flow требует пересъёмки. [Разбор пары](../review.json) · [Протокол](run.json).

В Blender и после отдельного повторного открытия пакета Unreal проверена 41 поза с шагом в четверть кадра. Измерения на кадре 2 показывают смещение морды на 0,554 UU назад и на 0,645 UU вверх. Начальная и конечная позы совпадают. [Проверка Blender](blender-roundtrip.json) · [Проверка Unreal](unreal-readback.json) · [Проверка геометрии из Unreal](unreal-skinned-readback.json).

При масштабе ×1,60 радиус тела составил 26,61146 UU при лимите 33,60. Измерение исходной неподвижной подставки дало 33,60000046 UU. Строгий неокруглённый лимит для модели вместе с подставкой не подтверждён. Проверка на досках ещё предстоит. [Blender](AM_TheJackalope_HitReact_FlowCueTrial.blend) · [FBX анимации](AM_TheJackalope_HitReact_FlowCueTrial.fbx) · [Изолированный пакет Unreal](preview-package/AM_TheJackalope_HitReact_FlowCueTrial.uasset).

## Воспроизведение проверки

Скрипты используют полный checkout UNMATCHED_REPO_ROOT для инструментов и запасной копии исходников. JACKALOPE_HITREACT_SOURCE_ROOT при необходимости указывает на worktree с разбором и донором. JACKALOPE_HITREACT_RUN_DIR задаёт отдельный существующий каталог jackalope-hitreact-flow-cue. В новом процессе Blender повторите запуск скрипта с аргументами -- --audit для независимого повторного чтения FBX. [Скрипт Blender](scripts/author_jackalope_hitreact.py).

Для Unreal подготовьте изолированный ue-project/CreatureMotionPreview.uproject и положите туда три замороженных пакета Джекалопа и их манифест source-preview.json. Запустите командлет Python дважды с JACKALOPE_HITREACT_PHASE в значениях import и readback. Для прямой проверки геометрии нужен отдельный экспорт канонической нейтрали с предпросмотровым мешем. Хэши диагностических экспортов приведены в отчётах. [Каноническая нейтраль](../../../../../../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-paw-weight-correction/canonical-preview/readback.json) · [Скрипт Unreal](scripts/jackalope_hitreact_ue.py) · [Проверка геометрии](scripts/audit_jackalope_hitreact_ue_skin.py).
