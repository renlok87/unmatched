# Парная миниатюра Розенкранца и Гильденстерна

G2 выбран для визуальной приёмки. В его анфасе общий силуэт укладывается в ширину подставки, оба персонажа и четыре подошвы видны. Кинжал и депеша читаются, но местами накладываются на одежду во фронтальной проекции. Проверка реального просвета и четырёх контактов относится к черновому мешу и ортопроекциям. [Анфас G2](checks/front-g2/rosencrantz-pair-front.png) · [Задание на приёмку](checks/front-g2/acceptor-prompt.md).

| Анфас | Вынос слева, px | Вынос справа, px | PASS / WARN / FAIL |
| --- | ---: | ---: | ---: |
| [G1](design/rosencrantz-pair-front.png) | 28 | 43 | 12 / 1 / 0 |
| [G2](checks/front-g2/rosencrantz-pair-front.png) | 0 | 0 | 13 / 0 / 0 |
| [G3](checks/front-g3/rosencrantz-pair-front.png) | 2 | 31 | 13 / 0 / 0 |

G3 лучше разделяет реквизит и одежду в проекции. Депеша выходит за габарит подставки. Фронтальный замер основан на маске штатного валидатора. При расчётном радиусе подставки 33,6 UU фронтальная проекция G2 укладывается в те же 33,6 UU. Объёмный габарит проверяется на 3D-меше. [Замеры и SHA-256](checks/front-span-comparison.json) · [История генераций](generation-records.json) · [Статус этапа](paired-design-review.json).

Из корня репозитория замеры воспроизводятся командой

```powershell
python -B -X utf8 art/imagegen/concept-rosencrantz-pair-codex/checks/measure-front-span.py --out C:/tmp/rosencrantz-front-span.json
```
