# Пересъёмки пилотных движений Медузы и Артура

В слепом отборе шесть пар получили решение `retake`. В этой очереди сохранены двенадцать исходных промптов из полей `retakeBrief`. В плане указаны путь и SHA-256 каждого исходного решения. [План](video-plan.json) · [Журнал Gemini](gemini-progress.json).

| Фигура | Пары A/B | Стартовый кадр |
| --- | --- | --- |
| Медуза | Idle, LungeAttack, DeathSettle | [Кадр 16:9](../../../../../art/animation-refs/ASSET-MEDUSA-001/tabletop-metal/Medusa/input/gemini-landscape.png) |
| Артур | Idle, HitReact, DeathSettle | [Кадр 16:9](../../../../../art/animation-refs/ASSET-KING-ARTHUR-001/tabletop-metal/KingArthur/input/gemini-landscape.png) |

Первый вариант в очереди `Medusa-Idle-R2-A`. В обоих вариантах пары используются те же проверенные исходные кадры 1536 × 864 и одинаковые настройки. В исходных брифах записаны Neon, 10 секунд, 16:9 и формат Video. При отправке из десктопного Gemini запишите фактически показанный режим для каждого варианта.

Из полного рабочего дерева выполните команды:

```powershell
$plan = 'docs/art-pipeline/animation-refs/tabletop-metal/pilot-retakes/video-plan.json'
python -X utf8 tools/art/tabletop_gemini_queue.py prepare-all --plan $plan
python -X utf8 tools/art/tabletop_gemini_queue.py prepare Medusa-Idle-R2-A --plan $plan
```

Подготовленные записи находятся в `runs/<Key>/<Clip>-R2/<A или B>/run.json`. Повторная подготовка сохраняет точный текст из `retakeBrief`. После отправки вариант можно отметить через `submitted <ID> --client desktop --mode-label <режим> --plan $plan`. После получения оригинального MP4 команда `ingest <ID> --file <MP4> --plan $plan` сохраняет результат рядом с записью прогона.
