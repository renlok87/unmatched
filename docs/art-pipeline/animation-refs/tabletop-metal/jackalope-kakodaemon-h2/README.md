# Референсы движений Какодемона и Джекалопа

Стартовые кадры сделаны из H2-мешей после ремонта швов. Оба корпуса и обе подставки привязаны к SHA-256 в [плане](video-plan.json). Подставки используют цвета проверенных игровых расстановок. У Какодемона синий сегментированный ободок P2. У Джекалопа сплошной золотой ободок P1. Студийный свет Blender отличается от игрового, поэтому для проверки цвета на доске сохранены [кадры Unreal](../../../evidence/tabletop-metal-miniatures-2026-11-27/creature-production/seam-repair/README.md).

| Фигура | Стартовый кадр 16:9 | Контрольные ракурсы |
| --- | --- | --- |
| Какодемон | [Вход для Gemini](inputs/Kakodaemon/gemini-landscape.png) | [Три четверти](inputs/Kakodaemon/metal-still.png) · [Профиль](inputs/Kakodaemon/side.png) |
| Джекалоп | [Вход для Gemini](inputs/TheJackalope/gemini-landscape.png) | [Три четверти](inputs/TheJackalope/metal-still.png) · [Профиль](inputs/TheJackalope/side.png) |

Для каждой фигуры подготовлены варианты A/B покоя, атаки, реакции на попадание и поражения. Варианты одной пары используют один кадр и одинаковые настройки. Первым в очереди стоит `Kakodaemon-H2-Idle-A`. Промпты и хэши входов лежат в `runs/<Key>/<Clip>/<A или B>/run.json`. [Состояние очереди](gemini-progress.json).

Генерация запланирована в десктопном приложении Gemini. После фактической отправки команда `submitted` принимает `--client desktop`. Если исходный MP4 ещё недоступен, прогон остаётся в ожидании скачивания.

| Действие | Вариант A | Вариант B |
| --- | --- | --- |
| Какодемон, покой | Вдох через корпус и плечи | Поворот головы и запаздывающее движение плеча |
| Какодемон, атака | Короткий удар ближней рукой сверху | Короткий горизонтальный удар наотмашь |
| Какодемон, реакция | Откат головы и груди | Боковой импульс плеча с запаздыванием головы |
| Какодемон, поражение | Поклон корпуса с опусканием обеих рук | Асимметричное оседание плеч |
| Джекалоп, покой | Вдох и подъём морды | Настороженный наклон головы |
| Джекалоп, атака | Финт мордой на четырёх опорах | Удар одной передней лапой на трёх опорах |
| Джекалоп, реакция | Откат груди и морды | Проседание ближнего плеча с поворотом головы |
| Джекалоп, поражение | Сначала опускаются грудь и голова | Сначала опускается таз |

У Какодемона нижняя часть дыма остаётся неподвижной. У Джекалопа обе задние лапы остаются на месте. Передняя лапа, которая поднимается в варианте атаки B, возвращается в исходную точку. Видео задают характер движения. Игровые клипы должны подтвердить точные опоры, радиус 33,60 UU и возврат в нейтраль там, где он предусмотрен. Для атаки игровой акцент приходится на кадр 7 при 24 кадрах/с.

Для переноса выбранного движения Джекалопа в изолированный Unreal используйте FBX с исправленными весами лап из `ueHandoff.rigDonor`. На нём проверены восемь проб подъёма лапы с двухзвенной IK и нейтральная поза на Marmoreal и Sarpedon. Хэши кадров Gemini привязаны к FBX, с которого сняты кадры. [Проверка весов](../../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-paw-weight-correction/report.json) · [ArtView](../../../../../art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-paw-weight-correction/ue-artview.json).

Кадры воспроизводятся штатным Blender-рендером через [адаптер материала](render_team_inputs.py). Из корня проекта с исходными FBX и инструментами выполните один запуск для контрольных ракурсов и один запуск с `--landscape` для Gemini. Адаптер переносит параметры ободка из штатного шейдера Unreal и сохраняет исходную геометрию.

```powershell
$plan = 'docs/art-pipeline/animation-refs/tabletop-metal/jackalope-kakodaemon-h2/video-plan.json'
$adapter = Join-Path (Split-Path $plan) 'render_team_inputs.py'
$blender = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
& $blender -b --factory-startup --python-exit-code 1 --python $adapter -- --stock-renderer tools/art/render_tabletop_gemini_input.py --plan $plan --keys Kakodaemon TheJackalope
& $blender -b --factory-startup --python-exit-code 1 --python $adapter -- --stock-renderer tools/art/render_tabletop_gemini_input.py --plan $plan --keys Kakodaemon TheJackalope --landscape
python -X utf8 tools/art/tabletop_gemini_queue.py prepare-all --plan $plan
```
