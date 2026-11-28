# Kakodaemon · входы для листа 1c

Один черновик Tripo для [анфаса](front.txt), [левого профиля](left.txt) и [вида сзади](back.txt). Хэши, порядок приложений и выходные имена записаны в [манифесте](inputs.json). Выбранный профиль используется третьим приложением в заднем виде. Зафиксируйте его SHA-256 перед запуском. Файлы сохраняются в корне пакета для слотов FRONT, LEFT и BACK. Правый слот пуст.

На [левом орто](../../../../pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-tripo/orthos/ortho_left.png) морда направлена влево. Силуэт находится в пределах подставки по глубине, между краями проекции фигуры и подставки остаются 36 и 131 пиксель. Дальняя кисть видна на фоне, ближняя накладывается на изгиб опоры в проекции. Промпты сохраняют это перекрытие и выделяют пальцы и запястье рельефом. На [фронте](../../../../pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-tripo/orthos/ortho_front.png) локоть слева в кадре выступает за подставку на 30 пикселей, кисть справа на 50. Фактический стык опоры и габарит фигурки предстоит проверить на геометрии и обеих досках.

После выбора PNG выполните команду из корня репозитория.

```powershell
python -B -X utf8 tools/art/concept/check_concept_views.py --set art/imagegen/concept-kakodaemon-codex --key kakodaemon --views front,side,back --role creature --palette art/imagegen/concept-kakodaemon-codex/checks/design-front-g4/palette.json --side-ortho art/pipeline-candidates/ASSET-KAKODAEMON-001/20261128-draft-tripo/orthos/ortho_left.png --min-top-pct 4 --sheet
```

Для штатной приёмки листа проверьте, что design/kakodaemon-front.png содержит утверждённый G4 и совпадает с ним по SHA-256. Для передачи в Tripo нужны 0 FAIL, оценка от 8,0 и отсутствие вето.
