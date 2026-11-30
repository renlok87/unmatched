# Контрольный живой прогон 4 новых героев (Alice, Bigfoot, Ancient Leshen, Angel + Faith)

**Дата:** 2026-11-30  
**Ветка:** `fix/admin-panel` (после Этапа 1 — импорт 110 официальных 2D-карт EN/RU, рубашек и портретов CP-07 для 4 героев и 4 помощников, `S08CardMedia.json` = 937 записей)  
**Сервер:** локальный GraphQL + `graphql-transport-ws` (`http://127.0.0.1:3000/graphql`, 2 реальных клиента UE 5.9 в 1280×720)

## 1. Матч 1 — Alice (+ The Jabberwock) vs Bigfoot (+ The Jackalope) на Marmoreal

- **Фигуры (`ARTPREVIEW heroesV2 summary`):** `fighters=4 mapped=4 v2=4`, все 4 на `TabletopMetal` с полными клипами `clips=4/4` (`Alice`, `TheJabberwock`, `Bigfoot`, `TheJackalope`).
- **2D-медиа:** официальные RU-карты, синяя рубашка Alice, коричнево-золотая рубашка Bigfoot, 4 круглых портрета (`alice`, `alice:the-jabberwock`, `bigfoot`, `bigfoot:the-jackalope`) — без артефактов обрезки.
- **Аудио/VO:** проиграны уникальные матчап-реплики `ALICE-MATCHUP-BIGFOOT-01` («Великан в лесу? Я могу вырасти тебе под стать.») и `BIGFOOT-MATCHUP-ALICE-01`, карточные реплики (`BIGFOOT-CARD-CRASH-01`), тема `MUS-MAP-MARMOREAL` и эмбиент `AMB map=MARMOREAL`.
- **Механика и бой:** 34 скриншота, 94 события боя; проверена механика размера Alice (`+2` бейдж на карте атаки), `CHOOSE_ONE` выбор размера и нанесение урона по `The Jackalope` (`-4`).

| Скриншот | Что проверено |
|---|---|
| [match1-alice-marmoreal-hud.png](match1-alice-marmoreal-hud.png) | Alice POV: портреты 4 бойцов, RU-рука, рубашка Alice, субтитр `ALICE-MATCHUP-BIGFOOT-01`, фигуры на Marmoreal |
| [match1-bigfoot-marmoreal-combat.png](match1-bigfoot-marmoreal-combat.png) | Bigfoot POV (ход 19): рубашки Bigfoot и Alice в бою, урон `-4` по Jackalope, RU-рука Bigfoot |
| [match1-alice-marmoreal-result.png](match1-alice-marmoreal-result.png) | Alice POV (ход 17): раскрытие «Уловки» с бонусом `+2` (Большая) и полным рендером карты |

## 2. Матч 2 — Ancient Leshen (+ 2× Wolf) vs Angel (+ Faith) на Sarpedon

- **Фигуры (`ARTPREVIEW heroesV2 summary`):** `fighters=5 mapped=5 v2=5`, все 5 на `TabletopMetal` с `clips=4/4` (`AncientLeshen`, `Wolf` ×2, `Angel`, `Faith`).
- **2D-медиа:** официальные RU-карты, рубашка черепа Лешего, фиолетово-золотая рубашка Ангела, 5 круглых портретов (`ancient-leshen`, `ancient-leshen:wolf`, `angel`, `angel:faith`).
- **Аудио/VO:** проиграны матчап-реплики `ANCIENTLESHEN-MATCHUP-ANGEL-01` («Мёртвая плоть не найдёт благословения в моей роще.») и `ANGEL-MATCHUP-ANCIENTLESHEN-01` («Древнее лесное чудовище. Я укладывал тварей и похуже.»), тема `MUS-MAP-SARPEDON` и эмбиент `AMB map=SARPEDON` (`beds=5 spots=3`).
- **Бой:** 26 скриншотов, 119 событий боя; `Faith` (`8/8`) и оба `Wolf` (`1/1`) корректно отображаются и участвуют в бою на Sarpedon.

| Скриншот | Что проверено |
|---|---|
| [match2-leshen-sarpedon-hud.png](match2-leshen-sarpedon-hud.png) | Ancient Leshen POV: портреты, 2 волка + Леший, Angel + Faith на Sarpedon, субтитр `ANCIENTLESHEN-MATCHUP-ANGEL-01` |
| [match2-angel-sarpedon-hud.png](match2-angel-sarpedon-hud.png) | Angel POV: RU-рука (включая карты Faith «Подлый убийца»), субтитр `ANGEL-MATCHUP-ANCIENTLESHEN-01` |
| [match2-angel-sarpedon-combat.png](match2-angel-sarpedon-combat.png) | Angel POV (ход 17): бой Ангела против Древнего лешего с рубашками обоих героев |

## 3. Найденное и исправленное по результатам визуального ревью

- На HUD в RU-локали `Alice`/`The Jabberwock` и `Bigfoot`/`The Jackalope` отображались латиницей (отсутствовали строки в `unreal/Unmatched/Config/Cards/S08FighterNames.json`). Добавлены полные RU/EN записи и русские описания способностей для всех 4 героев (`alice`, `bigfoot`, `ancient-leshen`, `angel`), а также удалены дубли ключей `oda-nobunaga` / `tomoe-gozen`.
