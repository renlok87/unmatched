# The Jackalope · входы для листа 1c

Хэши черновика и принятого анфаса G3, порядок приложений и выходные имена записаны в [манифесте](inputs.json). Порядок работы — [анфас](front.txt), [левый профиль](left.txt), [вид сзади](back.txt). Перед задним видом зафиксируйте выбранный профиль и его SHA-256 в манифесте. Он служит третьим приложением. Три результата сохраняются в корне пакета, слоты FRONT, LEFT и BACK. Правый слот пуст.

На [левом орто](../../../../pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-tripo/orthos/ortho_left.png) камера смотрит с +X. Морда направлена влево и выступает перед подставкой на 42 пикселя. Хвост выступает за заднюю кромку на 55 пикселей. Ближнее бедро в проекции касается верхней кромки, а [на анфасе](../../../../pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-tripo/orthos/ortho_front.png) нижний контур груди и живота частично закрывает просвет между передними лапами. Промпты оставляют лапы на исходных местах, проясняют просветы и оставляют компактный хвост в пределах подставки. Реальные точки контакта и габарит предстоит измерить на геометрии.

После выбора PNG выполните команду из корня репозитория.

```powershell
python -B -X utf8 tools/art/concept/check_concept_views.py --set art/imagegen/concept-the-jackalope-codex --key the-jackalope --views front,side,back --role creature --palette art/imagegen/concept-the-jackalope-codex/checks/design-front-g3/palette.json --side-ortho art/pipeline-candidates/ASSET-THE-JACKALOPE-001/20261128-draft-tripo/orthos/ortho_left.png --min-top-pct 4 --sheet
```

Для штатной приёмки листа если ожидаемый путь design/the-jackalope-front.png указывает на старый фронт, подготовьте там байтовую копию утверждённого G3 и проверьте её SHA-256. Для передачи в Tripo нужны 0 FAIL, оценка от 8,0 и отсутствие вето.
