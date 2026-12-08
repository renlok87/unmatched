# Сводный аудит покрытия карт и механик (Real-UI UE5)

## Сводка по прогонам

| Прогон | Режим | Завершено | FINISHED | STALLED | TIMEOUT | CRASH | Баги | Отказы |
|---|---|---|---|---|---|---|---|---|
| `run-1d-scripted-mechanics` | `scripted-mechanics` | 50 | 50 | 0 | 0 | 0 | 3 | 0 |
| `run-1d-delta` | `scripted-mechanics` | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| `run-2-one-vs-all` | `one-vs-all` | 35 | 35 | 0 | 0 | 0 | 1 | 0 |
| `run-3-all-vs-all` | `all-vs-all` | 630 | 630 | 0 | 0 | 0 | 0 | 7 |

## Итоги покрытия

- **Уникальные карты сыграны в реальном UI:** `453 / 453` (`100.0%`)
- **Карты с подтверждённым срабатыванием эффекта (или vanilla):** `446 / 453` (`98.5%`)
- **EffectTypes подтверждены (`APPLIED`/`CHOICE`):** `62 / 62`
- **WhenKinds подтверждены (`whenPassed=true`):** `36 / 36`
- **Сбои эффектов (`FAILED`/`MANUAL`):** `4`
- **Всего UI/HUD багов:** `4` (`{'MECHANIC_EFFECT_FAILED': 4}`)
- **Всего клиентских отказов (`rej`):** `7`

### Спецмеханики (подтверждённые события)

- `cancelledCombats`: **1592**
- `cauldronMatches`: **32**
- `fogMatches`: **38**
- `glamourMatches`: **38**
- `hpDeltaEvents`: **10884**
- `moveDeltaEvents`: **15480**
- `ongoingSchemeMatches`: **3**
- `shakespeareLineCompletions`: **51**
- `stanceChanges`: **635**

### Сбои эффектов (4)

- match `12` `oda-nobunaga vs pandora`: `GUIDED BY THE FATES` `BOOST` -> `FAILED` (Колода пуста — BOOST невозможен)
- match `12` `oda-nobunaga vs pandora`: `GUIDED BY THE FATES` `BOOST` -> `FAILED` (Колода пуста — BOOST невозможен)
- match `12` `oda-nobunaga vs pandora`: `GUIDED BY THE FATES` `BOOST` -> `FAILED` (Колода пуста — BOOST невозможен)
- match `9` `achilles vs chupacabra`: `Ambush` `BOOST` -> `FAILED` (У оппонента нет карт)
