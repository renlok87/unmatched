# The Jackalope · входы для листа 1c

Хэши черновика и принятого анфаса G3, порядок приложений и выходные имена записаны в [манифесте](inputs.json). Сначала сгенерированы [анфас G1](front.txt) и [левый профиль G1](left.txt). Для [левого профиля G2](left-g2.txt) повторно поданы те же два исходника с уточнением посадки задней лапы и положения хвоста. Выбранный G2 и его SHA-256 зафиксированы перед генерацией [вида сзади G1](back.txt) и использованы для него третьим приложением. Выбранные PNG лежат в корне пакета для слотов FRONT, LEFT и BACK. Правый слот пуст.

На [левом орто](../../../../pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-tripo/orthos/ortho_left.png) камера смотрит с +X. Морда направлена влево и выступает перед подставкой на 42 пикселя. Хвост выступает за заднюю кромку на 55 пикселей. Ближнее бедро в проекции касается верхней кромки, а [на анфасе](../../../../pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-tripo/orthos/ortho_front.png) нижний контур груди и живота частично закрывает просвет между передними лапами. Промпты оставляют лапы на исходных местах, проясняют просветы и оставляют компактный хвост в пределах подставки. Реальные точки контакта и габарит предстоит измерить на геометрии.

Лист проверен этой командой из корня репозитория.

```powershell
python -B -X utf8 tools/art/concept/check_concept_views.py --set art/imagegen/concept-the-jackalope-codex --key the-jackalope --views front,side,back --role creature --palette art/imagegen/concept-the-jackalope-codex/palette.json --side-ortho art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-tripo/orthos/ortho_left.png --sheet
```

Утверждённый фронт G3 указан в [verification.json](../../verification.json) вместе с хэшем и итогом приёмки 1a. Автоматическая проверка листа 1c дала 34 PASS, 0 WARN и 0 FAIL. Лист ждёт независимой приёмки. Для передачи в Tripo нужны оценка от 8,0 и отсутствие вето.
