# Проверка ростера на Marmoreal

Два uncooked-клиента Unreal с Live Coding подключались к локальному бэкенду под тестовыми аккаунтами. Все комнаты создавались в обычном лобби 1×1. Герои выбирались в карточках лобби, колоды открывались перед стартом, оба игрока нажимали «Готов», а хост выбирал Marmoreal. Для ввода и кадров использовались `devexec.py run` и `devexec.py shot`. Серверный журнал читался из Postgres для сверки ходов, карт и результата.

На первом кадре виден вишнёвый сад. В трейсе `boardId=c121b47f8d6eb28daccb76d05`, `profile=marmoreal-original`, `backdrop=paste` и `T_Marmoreal_ConceptAnim` со статусом `ok`. [Кадр запуска](01-marmoreal-login.jpg) · [Трейс запуска](initial-marmoreal.trace.txt)

## Партии

В таблице HP указано на момент окончания партии. Трейсы обоих клиентов содержат переходы из лобби на доску, результаты и возврат в меню.

| Матч и код комнаты | Результат | Кадры |
| --- | --- | --- |
| Bruce Lee — King Arthur, `MA99VC` | Брюс 1/14, Артур 0/18, ход 9 | [Колода](02-bruce-arthur-deck.jpg) · [Готовность](03-bruce-arthur-ready.jpg) · [Доска](04-bruce-arthur-board.jpg) · [Победа](11-bruce-arthur-result-host.jpg) · [Поражение](12-bruce-arthur-result-guest.jpg) · [Лобби](13-bruce-arthur-menu.jpg) |
| Bruce Lee — Medusa, `4BGHSQ` | Брюс 0/14, Медуза 16/16, ход 6 | [Выбор героя](14-bruce-medusa-room.jpg) · [Колода](15-bruce-medusa-deck.jpg) · [Итог](17-bruce-medusa-result-host.jpg) · [Лобби](19-bruce-medusa-lobby-host.jpg) |
| Sherlock Holmes — King Arthur, `FDWRT8` | Холмс 0/16, Артур 17/18, ход 4 | [Ватсон в лобби](20-sherlock-arthur-room.jpg) · [Колода](21-sherlock-arthur-deck.jpg) · [Фигуры на доске](22-sherlock-arthur-in-game.jpg) · [Итог](23-sherlock-arthur-result-host.jpg) · [Лобби](25-sherlock-arthur-lobby-host.jpg) |
| Sherlock Holmes — Medusa, `5U2R4J` | Холмс 0/16, Медуза 2/16, ход 10 | [Колода](26-sherlock-medusa-deck.jpg) · [Итог Холмса](28-sherlock-medusa-result-host.jpg) · [Итог Медузы](29-sherlock-medusa-result-guest.jpg) · [Лобби](30-sherlock-medusa-lobby-host.jpg) |
| Sinbad — King Arthur, `YFKH6L` | Синдбад 1/15, Артур 0/18, ход 9 | [Носильщик в лобби](31-sinbad-arthur-room.jpg) · [Колода](32-sinbad-arthur-deck.jpg) · [Доска](33-sinbad-arthur-in-game.jpg) · [Итог](34-sinbad-arthur-result-host.jpg) · [Лобби](36-sinbad-arthur-lobby-host.jpg) |
| Sinbad — Medusa, `G6G4S8` | Синдбад 6/15, Медуза 0/16, ход 19 | [Лобби с выбором героя](37-sinbad-medusa-room.jpg) · [Итог Синдбада](38-sinbad-medusa-result-host.jpg) · [Итог Медузы](39-sinbad-medusa-result-guest.jpg) · [Возврат в лобби](40-sinbad-medusa-lobby-host.jpg) |
| Sherlock Holmes — King Arthur, `P7C4T7`, повторная проверка Feint | Холмс 0/16, Артур 6/18, ход 30 | [Итог Холмса](45-sherlock-rules-result-host.jpg) · [Итог Артура](46-sherlock-rules-result-guest.jpg) |

[Журнал ходов и сыгранных карт](matches.json) · [Трейс хоста](live-host.trace.txt) · [Трейс гостя](live-guest.trace.txt)

## Колоды и правила

Во всех четырёх колодах по 30 экземпляров, количество каждой карты положительное. В аудите есть копии, владельцы карт, эффекты из БД и эффекты после разбора на старте партии. Отметки о выборе в аудите определены по формулировкам текста. Розыгрыши, проверенные в клиенте, описаны ниже. [Аудит БД](deck-audit.json)

### Bruce Lee

- 17 разных карт, все с баннером Bruce Lee. В лобби и на доске один боец. Лобби теперь учитывает `hasSidekick=false`, поэтому фиктивный `Unknown` исчез.
- Способность **Be Like Water** на конце хода открывает новый выбор клетки на каждом ходе. В дуэли с Артуром подтвердили перемещение и одинаковую позицию на обоих клиентах. Нажатие на клетку Артура оставляло подтверждение выключенным. Отказ оставил Брюса на месте, а Артур получил ход. [Выбор у Брюса](05-bruce-arthur-move-host.jpg) · [Ожидание у Артура](06-bruce-arthur-move-guest.jpg) · [Занятая клетка](07-bruce-arthur-occupied.jpg) · [После отказа](08-bruce-arthur-decline-guest.jpg) · [Трейс Брюса](bruce-arthur-host.trace.txt) · [Трейс Артура](bruce-arthur-guest.trace.txt)
- В бою сыграны Wrist Lock, Intercepting Fist, High Straight Lead, Momentous Shift, Skirmish и Feint. Skirmish открыл выбор участника боя. Девять названий, 14 экземпляров, имеют по меньшей мере один `UNSUPPORTED`. В том числе отдельная карта **Be Like Water** вывела в журнал `MANUAL` при попытке вернуть карту из сброса. [Карта Be Like Water](09-bruce-arthur-be-like-water-card.jpg) · [Выбор Skirmish](10-bruce-arthur-skirmish.jpg)

### Sherlock Holmes и Dr. Watson

- 13 названий. 17 экземпляров HOLMES, 6 DR. WATSON и 7 ANY. Ватсон вышел отдельной фигурой с 8 HP, двигался по собственной траектории и атаковал из общей зоны. В матче с Артуром Холмс атаковал Deduce Strategy. В матче с Медузой Ватсон сыграл Service Revolver против Feint, дважды Fixed Point in a Changing Age, а также ANY-карты Study Methods и Feint.
- После исправления ссылка `Holmes` в именованном эффекте находит фигуру `Sherlock Holmes`. В повторной дуэли `P7C4T7` Feint оставил эффект The Game is Afoot доступным. HUD показал четыре допустимые клетки (`seq=13–14`). Затем Ватсон разыграл Fixed Point in a Changing Age против Feint. Сервер сохранил два эффекта лечения смежных союзников, и Холмс восстановил 1 HP (`seq=69`). На карте ANY защитный Feint Артура отменил эффект атакующей Feint Ватсона (`seq=109`, `attackerCardCancelled=true`). [Выбор Холмса](48-sherlock-rules-holmes-move.jpg) · [Лечение у Ватсона](47-sherlock-rules-watson-heal.jpg) · [Кадр Артура](55-sherlock-rules-watson-guest.jpg) · [Отмена ANY](56-sherlock-rules-any-cancelled.jpg)
- У девяти названий, 21 экземпляра, остаётся `UNSUPPORTED` после исправления Fixed Point. Среди открытых сценариев есть просмотр руки для Confirm Suspicion и Study Methods, прогноз значения для Elementary и изменение значения соперника для Deduce Strategy.

### Sinbad и The Porter

- 16 названий. 13 экземпляров Sinbad, 3 The Porter и 14 ANY. На Marmoreal загрузились обе фигуры. В матче с Артуром Носильщик отдельно двигался, атаковал By Fortune and Fate и добрал две карты. Он также сыграл Leap Away с выбором бойца, Exploit и завершил матч атакой Momentous Shift.
- Исправление манёвра добавляет по клетке каждому бойцу игрока за каждую VOYAGE, которая уже лежит в его сбросе. HUD использует серверную дальность открытого манёвра. Тесты прогоняют путь Носильщика на 2, 3 и 4 клетки при нуле, одной и двух VOYAGE.
- В дуэли с Медузой Синдбад прошёл две клетки с пустым сбросом VOYAGE. Носильщик прошёл три клетки с одной VOYAGE в сбросе (`seq=15`) и пять клеток с тремя (`seq=67`). Эти маршруты приняты без BOOST. Первая атака VOYAGE дала 2, а Voyage to the Island That Was a Whale подняла 2 до 5 с тремя VOYAGE в сбросе и полечила Синдбада на 2 (`seq=69`). [Три клетки](41-sinbad-maneuver-1-voyages.jpg) · [Пять клеток](49-sinbad-maneuver-3-voyages.jpg) · [Атака с бонусом](50-sinbad-voyage-bonus.jpg) · [Кадр Медузы](51-sinbad-voyage-bonus-guest.jpg)
- При загрузке новых партий бонус значения атаки распознаётся для пяти из семи VOYAGE. Автотест Voyage Home подтверждает возврат остальных VOYAGE в руку и сохранение сыгранной карты в сбросе. Для Creature With Eyes Like Coals of Fire и Valley of the Giant Snakes повторный разбор пока сохраняет старые эффекты `UNSUPPORTED`, поскольку дополнительный случайный сброс и просмотр руки движком ещё не обработаны.

### Muhammad Ali

- 13 названий и 30 карт с баннером Muhammad Ali. У 11 названий, 26 экземпляров, есть `UNSUPPORTED`, в том числе выбор возвращаемой карты в Ali Shuffle.
- Бэкенд содержит стартовую стойку FLOAT с дальностью 2, бонус атаки +2 в STING и переключение после выигранной атаки. Существующие тесты покрывают бонус и переключение. В реестре `unreal/Unmatched/Config/Heroes/S08HeroesV2.json` нет строки Ali и в Unreal `Content/PipelineCandidates` нет его папки. Комплект для игрового матча отсутствует, поэтому Ali против Bruce Lee не запускался.

## Интерфейс и сборка

Bruce Lee, Sherlock Holmes и Sinbad добавлены к King Arthur и Medusa. Шесть плиток вместе со «Случайным» помещаются в одну строку. У новых героев вместо портретов пока заглушки. В окне выбранного героя и на доске видны зарегистрированные 3D-фигуры. [1920×1080](43-roster-six-tiles-1920.jpg) · [2560×1080](53-roster-six-tiles-2560.jpg) · [3840×1080](54-roster-six-tiles-3840.jpg) · [1440×1080](44-roster-six-tiles-1440.jpg) · [1280×720](52-roster-six-tiles-1280.jpg)

Бэкенд собрался, 516 тестов из 12 наборов прошли. Инкрементальная сборка `UnmatchedEditor` и три теста `Unmatched.S08.Hud.Screens.Room` прошли. После перезапуска клиент показал те же пять героев и плитку «Случайный» на Marmoreal. Тестовые клиенты остановлены. [Ростер после перезапуска](57-rebuilt-client-room.jpg) · [Трейс перезапуска](rebuilt-client.trace.txt)
