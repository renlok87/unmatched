# 04 — Реплики героев MVP

Дата: 2026-10-05. Фаза 2 аудио-чата. Правила событий, частоты, приоритетов и субтитров — [02-audio-design.md](02-audio-design.md)
§3; строки реестра — `VO-*` в [03-sound-registry.csv](03-sound-registry.csv). Статус — «предложено»: тексты
утверждает пользователь до генерации.

## 0. Правила текста
- **Все тексты оригинальные.** Написаны для этого проекта. Не взяты из Unmatched: Digital Edition, с карт, из книг
  правил, фильмов или книг. Имена легенд (Excalibur, Camelot, Lady of the Lake, Grail) — общественное достояние.
- Язык — английский, 1–5 слов, до 2 с; до 3 с — выбор героя, начало партии, низкое HP, гибель помощника, победа и
  поражение (звучат раз за партию, приоритет 1–2). Без сокращений с апострофом (I'll, we'll): SYNTX вырезает апостроф,
  и TTS читает «Ill», «Well» (замечено 2026-10-05). RU — субтитры, EN — субтитры на английском
  интерфейсе и сам текст озвучки.
- **Скрытое не называется.** Реплика защиты — безличная (до раскрытия соперник не знает карту); фирменные реплики
  карт звучат только при раскрытии или резолве.
- Реплика не описывает правило и не обещает эффект, которого нет (никаких «я выберу за тебя»).
- Усилия, крики и стоны (`hurt`, `death`, гарпии) — без слов, без субтитров; при опции «Описывать звуки» —
  `[описание]`.
- Направление для ElevenLabs v3 — звуковыми тегами в квадратных скобках (`[firm]`, `[whispers]`, `[hissing]`,
  `[grunts]`); тег ставится в начало текста генерации и не попадает в субтитры.
- Файл: `VO_<FIGHTER>_<EVENT>_<NN>.wav`, ID строки реестра — `VO-<FIGHTER>-<EVENT>`, номер — суффикс файла.

## 1. Голоса

| Боец | Голос | Подбор (кастинг) |
|---|---|---|
| King Arthur | грубый, тяжёлый мужской голос нордического воина, британский акцент (пользователь, 2026-10-06; первый кастинг — тёплый баритон) | 3–4 готовых голоса ElevenLabs, пробные строки: `ARTHUR-ATTACK-02`, `ARTHUR-LOW-HP-02`, `ARTHUR-VICTORY-01` |
| Merlin | пожилой, лёгкий, сухой; лукавство и полушёпот | 3–4 голоса; пробы: `MERLIN-CARD-STORMS-01`, `MERLIN-DEFEND-02`, `MERLIN-CARD-PROPHECY-01` |
| Medusa | низкое контральто, холодное, царственное; «s» чуть тянется, без карикатуры | 3–4 голоса; пробы: `MEDUSA-SELECT-01`, `MEDUSA-ABILITY-02`, `MEDUSA-VICTORY-02` |
| Harpy ×3 | крики без слов; три гарпии — сдвиг высоты −2 / 0 / +2 полутона и разный формант | пробы: `HARPY-ATTACK-01..03` |

Голос выбирает пользователь на слух. Выбранный `voice_id`, модель и настройки (stability, style) записываются в
манифест и не меняются между репликами одного бойца.

## 2. King Arthur — 42 реплики

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| ARTHUR-SELECT-01 | The crown answers. | Корона отвечает. | [calm] [resolute] |
| ARTHUR-SELECT-02 | Camelot rides with me. | Камелот со мной. | [warm] [proud] |
| ARTHUR-MATCH-START-01 | Stand fast. This ground is ours. | Стоять крепко. Эта земля наша. | [firm] |
| ARTHUR-MATCH-START-02 | For the Table. For the realm. | За Круглый стол. За королевство. | [rousing] |
| ARTHUR-MATCH-START-03 | Let this be settled with honor. | Решим это с честью. | [measured] |
| ARTHUR-MATCHUP-MEDUSA-01 | Keep your gaze, gorgon. I will keep my sword. | Оставь себе свой взгляд, горгона. Мне хватит меча. | [dry] [firm] |
| ARTHUR-MATCHUP-MEDUSA-02 | Stone or steel. We will see which breaks. | Камень или сталь — посмотрим, что треснет. | [calm] [confident] |
| ARTHUR-TURN-START-01 | Forward. | Вперёд. | [firm] |
| ARTHUR-TURN-START-02 | My move. | Мой ход. | [calm] |
| ARTHUR-TURN-START-03 | Steady now. | Спокойно. | [quiet] |
| ARTHUR-ATTACK-01 | Have at you! | Защищайся! | [shouting] |
| ARTHUR-ATTACK-02 | For Camelot! | За Камелот! | [battle cry] |
| ARTHUR-ATTACK-03 | Yield! | Сдавайся! | [commanding] |
| ARTHUR-ATTACK-04 | Face me! | Лицом ко мне! | [shouting] |
| ARTHUR-DEFEND-01 | Shields up. | Щит! | [firm] |
| ARTHUR-DEFEND-02 | Let it come. | Пусть бьёт. | [calm] |
| ARTHUR-HURT-01 | — | — | [grunts] |
| ARTHUR-HURT-02 | — | — | [sharp exhale] |
| ARTHUR-HURT-03 | — | — | [pained breath] |
| ARTHUR-HURT-BIG-01 | A fair blow. | Хороший удар. | [through gritted teeth] |
| ARTHUR-HURT-BIG-02 | Still standing! | Я ещё стою! | [defiant] |
| ARTHUR-LOW-HP-01 | Not yet. Not yet. | Ещё рано. Ещё рано. | [breathless] |
| ARTHUR-LOW-HP-02 | The king does not kneel. | Король не преклоняет колен. | [strained] [defiant] |
| ARTHUR-ALLY-DOWN-01 | Merlin! No! | Мерлин! Нет! | [anguished] |
| ARTHUR-ALLY-DOWN-02 | Rest, old friend. | Покойся, старый друг. | [quiet] [grieving] |
| ARTHUR-ENEMY-DOWN-01 | One less. | Одной меньше. | [flat] |
| ARTHUR-ENEMY-DOWN-02 | Back to the storm with you. | Возвращайся в бурю. | [dry] |
| ARTHUR-ABILITY-01 | With all my strength! | Изо всех сил! | [straining] |
| ARTHUR-ABILITY-02 | Blade and heart together. | Клинок и сердце заодно. | [intense] [low] |
| ARTHUR-CARD-EXCALIBUR-01 | Excalibur! | Экскалибур! | [battle cry] |
| ARTHUR-CARD-EXCALIBUR-02 | Shine, Excalibur! | Сияй, Экскалибур! | [triumphant] |
| ARTHUR-CARD-GRAIL-01 | The Grail restores me. | Грааль возвращает мне силы. | [reverent] [relieved] |
| ARTHUR-CARD-LADY-01 | Lady of the Lake, I need the blade. | Владычица Озера, мне нужен клинок. | [earnest] |
| ARTHUR-SCHEME-01 | A king plans ahead. | Король думает наперёд. | [calm] |
| ARTHUR-SCHEME-02 | Every move has purpose. | У каждого шага есть цель. | [measured] |
| ARTHUR-IDLE-01 | Nothing to wait for. | Нечего ждать. | [impatient] |
| ARTHUR-IDLE-02 | The field will not wait forever. | Поле не будет ждать вечно. | [dry] |
| ARTHUR-DEATH-01 | — | — | [defiant cry] [falling] |
| ARTHUR-VICTORY-01 | Camelot stands. | Камелот стоит. | [proud] [warm] |
| ARTHUR-VICTORY-02 | Honor is satisfied. | Честь соблюдена. | [calm] [dignified] |
| ARTHUR-DEFEAT-01 | A worthy end. | Достойный конец. | [quiet] [dignified] |
| ARTHUR-DEFEAT-02 | Remember us. | Помните нас. | [weary] |

## 3. Merlin — 17 реплик

| ID | EN | RU | Направление |
|---|---|---|---|
| MERLIN-MATCH-START-01 | Ah. I have seen how this ends. | А-а. Я видел, чем это кончится. | [amused] [wry] |
| MERLIN-ATTACK-01 | Mind the sparks. | Осторожно, искры. | [playful] |
| MERLIN-ATTACK-02 | A small lesson. | Маленький урок. | [dry] |
| MERLIN-ATTACK-03 | Right between the eyes. | Прямо меж глаз. | [mischievously] |
| MERLIN-DEFEND-01 | Not today. | Не сегодня. | [calm] |
| MERLIN-DEFEND-02 | Tsk. Clumsy. | Ц-ц. Неуклюже. | [disapproving] |
| MERLIN-HURT-01 | — | — | [sharp gasp] |
| MERLIN-HURT-02 | — | — | [annoyed grunt] |
| MERLIN-DEATH-01 | — | — | [long fading breath] |
| MERLIN-ENEMY-DOWN-01 | Feathers everywhere. | Кругом перья. | [dry] |
| MERLIN-ENEMY-DOWN-02 | Shoo. | Кыш. | [dismissive] |
| MERLIN-CARD-PROPHECY-01 | Let me peek at tomorrow. | Загляну-ка в завтра. | [whispers] [curious] |
| MERLIN-CARD-STORMS-01 | Winds, wake up! | Ветра, проснитесь! | [commanding] [rising] |
| MERLIN-CARD-STORMS-02 | Hold on to your hats. | Держите шляпы. | [amused] |
| MERLIN-CARD-SPIRITS-01 | The old dead owe me a favor. | Старые мертвецы мне задолжали. | [low] [ominous] |
| MERLIN-CARD-BEWILDERMENT-01 | Look again. I am not there. | Присмотрись. Меня там нет. | [whispers] [teasing] |
| MERLIN-ALLY-LOW-01 | Arthur, step back and breathe! | Артур, назад, отдышись! | [urgent] |

## 4. Medusa — 42 реплики

| ID | EN | RU | Направление |
|---|---|---|---|
| MEDUSA-SELECT-01 | They will look. They always do. | Они посмотрят. Они всегда смотрят. | [cold] [slow] |
| MEDUSA-SELECT-02 | Come, little statues. | Идите сюда, мои статуи. | [hissing] [amused] |
| MEDUSA-MATCH-START-01 | Another ornament for my garden. | Ещё одно украшение для сада. | [cold] |
| MEDUSA-MATCH-START-02 | Turn and face me. | Повернись ко мне. | [commanding] |
| MEDUSA-MATCH-START-03 | Stone is patient. So am I. | Камень терпелив. Я тоже. | [slow] [menacing] |
| MEDUSA-MATCHUP-ARTHUR-01 | A king in armor. Armor cracks too. | Король в доспехах. Доспехи тоже трескаются. | [mocking] |
| MEDUSA-MATCHUP-ARTHUR-02 | Keep your sword, king. I will keep you. | Держи свой меч, король. А тебя оставлю себе. | [cold] [amused] |
| MEDUSA-TURN-START-01 | My turn. | Мой ход. | [cold] |
| MEDUSA-TURN-START-02 | So. | Итак. | [hissing] |
| MEDUSA-TURN-START-03 | Where shall I look? | Куда же мне посмотреть? | [musing] |
| MEDUSA-ATTACK-01 | Hold still. | Замри. | [cold] |
| MEDUSA-ATTACK-02 | Look at me. | Посмотри на меня. | [commanding] |
| MEDUSA-ATTACK-03 | One arrow is enough. | Хватит одной стрелы. | [calm] [menacing] |
| MEDUSA-ATTACK-04 | Run, if you like. | Беги, если хочешь. | [mocking] |
| MEDUSA-DEFEND-01 | Touch me? Try. | Тронуть меня? Попробуй. | [scornful] |
| MEDUSA-DEFEND-02 | Too slow. | Слишком медленно. | [cold] |
| MEDUSA-HURT-01 | — | — | [hiss of pain] |
| MEDUSA-HURT-02 | — | — | [sharp gasp] |
| MEDUSA-HURT-03 | — | — | [snarls] |
| MEDUSA-HURT-BIG-01 | You will pay in stone. | Заплатишь камнем. | [furious] [low] |
| MEDUSA-HURT-BIG-02 | How dare you. | Как ты смеешь. | [outraged] |
| MEDUSA-LOW-HP-01 | Not by your hand. | Не от твоей руки. | [strained] [hissing] |
| MEDUSA-LOW-HP-02 | I have survived worse than you. | Я пережила и худшее. | [strained] [proud] |
| MEDUSA-ALLY-DOWN-01 | My wings, fallen. | Мои крылья пали. | [cold] [bitter] |
| MEDUSA-ALLY-DOWN-02 | You will answer for her. | Ответишь за неё. | [venomous] |
| MEDUSA-ENEMY-DOWN-01 | The old man sleeps. | Старик уснул. | [amused] |
| MEDUSA-ABILITY-01 | Look. | Смотри. | [whispers] |
| MEDUSA-ABILITY-02 | Become stone. | Стань камнем. | [slow] [hissing] |
| MEDUSA-ABILITY-03 | Meet my eyes. | Встреть мой взгляд. | [seductive] [cold] |
| MEDUSA-CARD-GAZE-OF-STONE-01 | Now be still forever. | Теперь замри навсегда. | [triumphant] [cold] |
| MEDUSA-CARD-GAZE-OF-STONE-02 | Silence, in stone. | Тишина в камне. | [whispers] |
| MEDUSA-CARD-GLANCE-01 | Even a glimpse is enough. | Хватит и мимолётного взгляда. | [amused] |
| MEDUSA-CARD-FRENZY-01 | Wings! Tear them apart! | Крылья! Рвите их! | [shouting] [fierce] |
| MEDUSA-CARD-HISS-01 | Back. | Назад. | [hissing] [sharp] |
| MEDUSA-SCHEME-01 | Patience. Then poison. | Терпение. Потом яд. | [slow] |
| MEDUSA-IDLE-01 | I grow bored. | Мне скучно. | [sighs] [cold] |
| MEDUSA-IDLE-02 | Even stone gets restless. | Даже камню не терпится. | [dry] |
| MEDUSA-DEATH-01 | — | — | [long hiss fading] |
| MEDUSA-VICTORY-01 | My garden grows. | Мой сад растёт. | [satisfied] [slow] |
| MEDUSA-VICTORY-02 | Beautiful. And so still. | Красиво. И так неподвижно. | [whispers] [pleased] |
| MEDUSA-DEFEAT-01 | Look away. Now. | Отвернись. Теперь. | [bitter] [quiet] |
| MEDUSA-DEFEAT-02 | Stone remembers. | Камень помнит. | [cold] [fading] |

## 5. Гарпии — 12 криков × 3 высоты

| ID | Что | Направление |
|---|---|---|
| HARPY-ATTACK-01…03 | пронзительный визг налёта | короткий, атака 0,3–0,6 с; хищная птица + женский крик |
| HARPY-HURT-01…02 | резкий клёкот | 0,2–0,4 с |
| HARPY-DEATH-01…02 | падающий визг | 0,6–1,2 с, высота вниз |
| HARPY-FRENZY-01…02 | хор визгов (три голоса сразу) | 0,8–1,2 с; три слоя со сдвигом −2 / 0 / +2 |
| HARPY-ENEMY-DOWN-01…02 | злорадное стрекотание | 0,5–0,9 с |
| HARPY-RETURN-01 | восходящий визг возвращения | 0,6–0,9 с |

Каждый крик — в трёх версиях (гарпия 1, 2, 3); версия выбирается по ID бойца. Источник — ElevenLabs v3 с тегами;
если крики выходят неубедительно, — обработанные CC0-записи хищных птиц (план производства).

## 6. Матрица событий и счёт

| Событие | Arthur | Merlin | Medusa | Harpy |
|---|---|---|---|---|
| select | 2 | — | 2 | — |
| match_start / matchup | 3 + 2 | 1 | 3 + 2 | — |
| turn_start | 3 | — | 3 | — |
| attack / defend | 4 / 2 | 3 / 2 | 4 / 2 | 3 / — |
| hurt / hurt_big | 3 / 2 | 2 / — | 3 / 2 | 2 / — |
| low_hp / ally_low | 2 | 1 | 2 | — |
| ally_down / enemy_down | 2 / 2 | — / 2 | 2 / 1 | — / 2 |
| ability | 2 | — | 3 | — |
| фирменные карты | 4 (3 карты) | 5 (4 карты) | 5 (4 карты) | 2 (frenzy) |
| scheme | 2 | — | 1 | — |
| idle | 2 | — | 2 | — |
| death | 1 | 1 | 1 | 2 |
| victory / defeat | 2 / 2 | — | 2 / 2 | — |
| return | — | — | — | 1 |
| **Всего** | **42** | **17** | **42** | **12 × 3** |

Ожидаемая плотность: партия ~15 минут, 20–35 реплик с учётом вероятностей и бюджета «≤ 1 на 20 с» (02 §3.2).

## 7. Dracula — 42 реплики

Низкий резонансный бас-баритон, точная дикция, сдержанная угроза. Говорит близко и негромко. В атаке голос становится резче, а при ранении слышно дыхание. Без подражания актёру, эха или наложенного рычания.

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| DRACULA-SELECT-01 | The house is awake. | Дом пробудился. | [quiet authority] |
| DRACULA-SELECT-02 | The night receives me. | Ночь встречает меня. | [formal, pleased] |
| DRACULA-MATCH-START-01 | Come closer. I insist. | Подойди ближе. Настаиваю. | [courteous threat] |
| DRACULA-MATCH-START-02 | The gates are shut. | Ворота закрыты. | [matter of fact] |
| DRACULA-MATCH-START-03 | You have my attention. | Ты привлёк моё внимание. | [quiet interest] |
| DRACULA-MATCHUP-INVISIBLEMAN-01 | Even unseen, you have a pulse. | Этого не видно, но пульс у тебя есть. | [observant, low] |
| DRACULA-MATCHUP-INVISIBLEMAN-02 | I can hear you breathe. | Я слышу, как ты дышишь. | [close, unhurried] |
| DRACULA-TURN-START-01 | My turn, then. | Что ж, мой ход. | [composed] |
| DRACULA-TURN-START-02 | Let us proceed. | Продолжим. | [formal] |
| DRACULA-TURN-START-03 | The hour is mine. | Пробил мой час. | [quiet resolve] |
| DRACULA-ATTACK-01 | Hold still. | Не двигайся. | [sharp command] |
| DRACULA-ATTACK-02 | Come to me! | Ко мне! | [forceful] |
| DRACULA-ATTACK-03 | Too close. | Слишком близко. | [instant threat] |
| DRACULA-ATTACK-04 | I take what is due. | Беру то, что мне причитается. | [hard stress on due] |
| DRACULA-DEFEND-01 | You presume. | Ты слишком дерзок. | [cool rebuke] |
| DRACULA-DEFEND-02 | Try harder. | Постарайся получше. | [unmoved] |
| DRACULA-HURT-01 | — | — | [short pressed grunt] |
| DRACULA-HURT-02 | — | — | [quick ragged inhale] |
| DRACULA-HURT-03 | — | — | [low pained exhale] |
| DRACULA-HURT-BIG-01 | That was well aimed. | Хорошо целился. | [tight breath] |
| DRACULA-HURT-BIG-02 | You will answer for that. | Ты за это ответишь. | [controlled anger] |
| DRACULA-LOW-HP-01 | Such a costly dusk. | Дорогой ценой дался этот закат. | [strained, bitter] |
| DRACULA-LOW-HP-02 | I can endure this. | Я выдержу. | [breathless resolve] |
| DRACULA-ALLY-DOWN-01 | Rest now, sister. | Отдохни, сестра. | [private grief] |
| DRACULA-ALLY-DOWN-02 | I shall remember this. | Я это запомню. | [restrained grief] |
| DRACULA-ENEMY-DOWN-01 | One heartbeat fewer. | Одним сердцебиением меньше. | [quiet satisfaction] |
| DRACULA-ENEMY-DOWN-02 | Your watch has ended. | Твой дозор окончен. | [formal dismissal] |
| DRACULA-CARD-BEASTFORM-01 | Let it out! | Выпущу зверя! | [rough, explosive] |
| DRACULA-CARD-BEASTFORM-02 | The beast is awake. | Зверь пробудился. | [barely contained] |
| DRACULA-CARD-BIDDING-01 | Consider it my invitation. | Считай это приглашением. | [deliberate emphasis] |
| DRACULA-CARD-PREY-UPON-01 | I can smell fear. | Я чую страх. | [quiet hunger] |
| DRACULA-CARD-MISTFORM-01 | Watch the ground. | Смотри под ноги. | [close, almost whispered] |
| DRACULA-CARD-MISTFORM-02 | The air grows colder. | Воздух стынет. | [low and languid] |
| DRACULA-SCHEME-01 | A small arrangement. | Небольшая договорённость. | [matter of fact] |
| DRACULA-SCHEME-02 | Everything in its time. | Всему своё время. | [patient] |
| DRACULA-IDLE-01 | I have time. | У меня есть время. | [dry] |
| DRACULA-IDLE-02 | Shall I wait until dawn? | Мне ждать до рассвета? | [quiet impatience] |
| DRACULA-DEATH-01 | — | — | [pained cry fading to breath] |
| DRACULA-VICTORY-01 | Draw the curtains. | Задёрните шторы. | [satisfied, subdued] |
| DRACULA-VICTORY-02 | The night holds. | Ночь ещё держится. | [quiet relief] |
| DRACULA-DEFEAT-01 | Let the house sleep. | Пусть дом уснёт. | [soft resignation] |
| DRACULA-DEFEAT-02 | I had hoped for darkness. | Я надеялся на темноту. | [fading, lucid] |

## 8. Invisible Man — 42 реплики

Сухой тенор, быстрые и чёткие согласные, лёгкий английский акцент. Предпочитает короткие замечания и говорит про себя чуть тише. Боль и поражение вытесняют сарказм. Без подражания актёру, эффекта радиосвязи или шороха повязок.

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| INVISIBLEMAN-SELECT-01 | Present, if you insist. | Здесь, раз уж настаиваете. | [dry, audible smile] |
| INVISIBLEMAN-SELECT-02 | Set aside the good coat. | Прибереги приличное пальто. | [businesslike] |
| INVISIBLEMAN-MATCH-START-01 | Let us test our hypothesis. | Проверим нашу гипотезу. | [keen, analytical] |
| INVISIBLEMAN-MATCH-START-02 | Keep looking straight ahead. | Продолжай смотреть прямо. | [false helpfulness] |
| INVISIBLEMAN-MATCH-START-03 | Mind where you stand. | Смотри, где стоишь. | [clipped warning] |
| INVISIBLEMAN-MATCHUP-DRACULA-01 | Count. I expected more mirrors. | Граф. Я ожидал больше зеркал. | [light, pointed] |
| INVISIBLEMAN-MATCHUP-DRACULA-02 | A terrible night for a census. | Скверная ночь для переписи. | [dry, amused] |
| INVISIBLEMAN-TURN-START-01 | Right. My move. | Так. Мой ход. | [brisk] |
| INVISIBLEMAN-TURN-START-02 | A change of angles. | Сменим угол. | [focused] |
| INVISIBLEMAN-TURN-START-03 | Time to improvise. | Пора импровизировать. | [decisive] |
| INVISIBLEMAN-ATTACK-01 | Over here! | Сюда! | [quick bark] |
| INVISIBLEMAN-ATTACK-02 | A little closer. | Чуть ближе. | [tight timing] |
| INVISIBLEMAN-ATTACK-03 | Terrible reflexes. | Ужасная реакция. | [short and cutting] |
| INVISIBLEMAN-ATTACK-04 | Open wide! | Открой рот! | [forceful] |
| INVISIBLEMAN-ATTACK-05 | There is the gap. | Вот и брешь. | [quick discovery] |
| INVISIBLEMAN-DEFEND-01 | Careful with that. | Осторожнее с этим. | [light annoyance] |
| INVISIBLEMAN-DEFEND-02 | Well, go on. | Ну, давай. | [steady invitation] |
| INVISIBLEMAN-HURT-01 | — | — | [short breath knocked loose] |
| INVISIBLEMAN-HURT-02 | — | — | [clipped pained grunt] |
| INVISIBLEMAN-HURT-03 | — | — | [sharp breath through teeth] |
| INVISIBLEMAN-HURT-BIG-01 | That was inconvenient. | Как некстати. | [pained understatement] |
| INVISIBLEMAN-HURT-BIG-02 | Yes. That one hurt. | Да. Вот это больно. | [breath catches between phrases] |
| INVISIBLEMAN-LOW-HP-01 | Hold together. Almost done. | Соберись. Почти закончили. | [strained, to himself] |
| INVISIBLEMAN-LOW-HP-02 | Think. You can still think. | Думай. Думать ты ещё можешь. | [uneven breath] |
| INVISIBLEMAN-ENEMY-DOWN-01 | One witness fewer. | Одним свидетелем меньше. | [dry relief] |
| INVISIBLEMAN-ENEMY-DOWN-02 | Sit this one out. | Этот раунд пропусти. | [curt] |
| INVISIBLEMAN-CARD-VANISH-01 | Pardon the interruption. | Прошу простить, что перебил. | [casual, receding] |
| INVISIBLEMAN-CARD-VANISH-02 | I shall be elsewhere. | Найдёшь меня в другом месте. | [quiet finality] |
| INVISIBLEMAN-CARD-STEP-LIGHTLY-01 | Just a little tap. | Лишь лёгкое касание. | [precise, quick] |
| INVISIBLEMAN-CARD-INTO-THIN-AIR-01 | Follow the sound. | Иди на звук. | [mischievous] |
| INVISIBLEMAN-CARD-EMERGE-FROM-MIST-01 | You missed a spot! | Пропустил одно место! | [sudden, sharp] |
| INVISIBLEMAN-CARD-EMERGE-FROM-MIST-02 | Right behind the fog. | Прямо за туманом. | [quick delight] |
| INVISIBLEMAN-SCHEME-01 | The minor adjustment. | Небольшая поправка. | [matter-of-fact] |
| INVISIBLEMAN-SCHEME-02 | Let me check something. | Дай кое-что проверить. | [absorbed] |
| INVISIBLEMAN-SCHEME-03 | Conditions look favorable. | Условия благоприятные. | [clinical approval] |
| INVISIBLEMAN-IDLE-01 | I can hear the clock. | Я слышу, как тикают часы. | [restless] |
| INVISIBLEMAN-IDLE-02 | Any time now. | Можно уже начинать. | [dry impatience] |
| INVISIBLEMAN-DEATH-01 | — | — | [choked groan tapering to air] |
| INVISIBLEMAN-VICTORY-01 | Record that as conclusive. | Запиши, что опыт удался. | [satisfied, precise] |
| INVISIBLEMAN-VICTORY-02 | Fetch my scarf, please. | Принеси мой шарф, будь добр. | [warm relief] |
| INVISIBLEMAN-DEFEAT-01 | I misjudged the distance. | Я неверно оценил расстояние. | [faint disbelief] |
| INVISIBLEMAN-DEFEAT-02 | Leave the notes behind. | Оставь записи здесь. | [quiet, exhausted] |

## 9. Проба голосов в Gemini Desktop

### Dracula

```text
Create a downloadable voice-only recording for an original video game character. Use one fictional adult voice: a resonant bass-baritone speaking clear English with measured diction. He is controlled and quietly threatening, close to the microphone. Read the three lines verbatim in order, separately, with about one second of silence between them. Do not speak the performance directions. Studio-dry speech only, no music, environmental sound, voice processing, or sound effects.

Quiet authority: “The house is awake.”
Sudden firm command: “Hold still.”
Subdued satisfaction: “Draw the curtains.”
```

### Invisible Man

```text
Create a downloadable voice-only recording for an original video game character. Use one fictional adult voice: a dry upper-middle tenor with crisp consonants, rapid but intelligible diction, and a light English accent. He is a sardonic, restless chemist. Read the three lines verbatim in order, separately, with about one second of silence between them. Do not speak the performance directions. Studio-dry speech only, no music, environmental sound, voice processing, or sound effects.

Dry wit: “Present, if you insist.”
Quick bark: “Over here!”
Precise, satisfied: “Record that as conclusive.”
```

### Проба экспорта через Create music

```text
Create an entirely spoken-word a cappella voice-over sample. Use one dry, close-miked fictional adult voice, an upper-middle tenor with crisp consonants, brisk English diction and the dry wit of a restless chemist. Speak naturally with conversational pitch and no meter. Give three distinct, short game dialogue takes with one full second of silence after each take. Say exactly the lines below in order, once each. Leave the remaining time silent. Use only unaccompanied voice. No singing, rap, melody, instrument, beat, background, reverb, sound effects, introduction, or spoken directions.

“Present, if you insist.”
“Over here!”
“Record that as conclusive.”
```

### Проба экспорта через Videos

```text
Create a 10-second video as a carrier for a game voice-over audition. Keep the image plain and static. The sound is the main output. Use a single fictional voice, a resonant adult bass-baritone speaking clear English, close-miked with measured diction. Keep the same timbre and accent on all three lines. At the indicated times speak only the quoted words, exactly once and in order. Leave all gaps silent. Record dry voice only, with no music, room tone, sound effects, reverb, breath beds, or sound from the image. Do not speak timestamps or directions.

00:00.6, quiet authority — “The house is awake.”
00:03.6, sudden firm command — “Hold still.”
00:06.6, subdued satisfaction — “Draw the curtains.”
```

### Запрос на полный набор

```text
Generate one dry, spoken-word video game voice-over reel in English, about 105 to 120 seconds, for a single fictional character. {voice} Keep exactly the same speaker, timbre, and accent for the entire recording. Treat each item below as a separate take. Speak every quoted line once, in order and verbatim. Items marked WORDLESS require the described actor's vocal effort with no words. Pause about one second between takes so they can be edited apart. Leave any extra time silent. Do not speak numbers, quote marks, directions, or item labels. No singing, rapping, music, beat, instruments, room noise, reverb, or added effects. Use natural conversational pitch and the indicated acting direction.
```

### Короткие дубли и голосовые реакции

```text
Make a dry voice-over pickup reel. Match the actor from the previous full reel in this chat. Use the exact same timbre, pitch range, and accent. Record only the listed items, once each and in order. Leave a full second of silence between them. The only spoken dialogue is inside quotation marks. The last four items are acted breaths and cries without words. Perform the described sounds, without reading the instructions, vocalizing a label, writing lyrics, or adding any dialogue. Do not sing or add instruments, rhythm, ambience, echo, or sound effects.
```

## 10. Oda Nobunaga — 42 записи

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| ODANOBUNAGA-SELECT-01 | The field is mine to read. | Я вижу всё поле. | [composed] |
| ODANOBUNAGA-SELECT-02 | Raise my banner. | Поднимите моё знамя. | [commanding] |
| ODANOBUNAGA-MATCH-START-01 | Guard, take your places. | Стража, по местам. | [measured] |
| ODANOBUNAGA-MATCH-START-02 | Let them see the front rank. | Пусть увидят передний ряд. | [dry] |
| ODANOBUNAGA-MATCH-START-03 | The first move is already made. | Первый ход уже сделан. | [quiet certainty] |
| ODANOBUNAGA-MATCHUP-TOMOEGOZEN-01 | You choose your ground well, Tomoe. | Ты хорошо выбираешь позицию, Томоэ. | [respectful] |
| ODANOBUNAGA-MATCHUP-TOMOEGOZEN-02 | My guard will make you earn that shot. | Моя стража не даст тебе выстрелить с лёгкостью. | [cold] |
| ODANOBUNAGA-TURN-START-01 | Now we set the pace. | Теперь темп задаём мы. | [steady] |
| ODANOBUNAGA-TURN-START-02 | Watch the flanks. | Следите за флангами. | [low] |
| ODANOBUNAGA-TURN-START-03 | Advance on my word. | Вперёд по моей команде. | [restrained] |
| ODANOBUNAGA-ATTACK-01 | Strike through. | Бей насквозь. | [sharp] |
| ODANOBUNAGA-ATTACK-02 | Your line breaks here. | Здесь твой строй падёт. | [decisive] |
| ODANOBUNAGA-ATTACK-03 | Open the way. | Освободи дорогу. | [forceful] |
| ODANOBUNAGA-ATTACK-04 | I will cut my own path. | Я сам прорублю себе путь. | [firm] |
| ODANOBUNAGA-DEFEND-01 | Brace the line. | Крепче держите строй. | [urgent] |
| ODANOBUNAGA-DEFEND-02 | I saw that coming. | Я это предвидел. | [dry] |
| ODANOBUNAGA-HURT-01 | — | — | [short, closed-mouth grunt] |
| ODANOBUNAGA-HURT-02 | — | — | [sharp involuntary gasp] |
| ODANOBUNAGA-HURT-03 | — | — | [tight breath knocked out of the chest] |
| ODANOBUNAGA-HURT-BIG-01 | You found a gap. | Ты нашёл брешь. | [strained] |
| ODANOBUNAGA-HURT-BIG-02 | That cost me. | Вот это удар. | [pained] |
| ODANOBUNAGA-LOW-HP-01 | Keep the banner standing. | Не дайте знамени упасть. | [breathless] |
| ODANOBUNAGA-LOW-HP-02 | I need one opening. | Мне нужна одна брешь. | [grim] |
| ODANOBUNAGA-ALLY-DOWN-01 | Close ranks. I saw him fall. | Сомкнуть ряды. Я видел, как он пал. | [contained grief] |
| ODANOBUNAGA-ALLY-DOWN-02 | Rest, guard. We hold the line. | Покойся, воин. Мы удержим строй. | [low, solemn] |
| ODANOBUNAGA-ENEMY-DOWN-01 | Their line is thinner now. | Их строй поредел. | [matter of fact] |
| ODANOBUNAGA-ENEMY-DOWN-02 | The fight is still on. | Бой ещё идёт. | [measured] |
| ODANOBUNAGA-ABILITY-01 | Within my banner. | Под моим знаменем. | [commanding] |
| ODANOBUNAGA-ABILITY-02 | Side by side. On my signal. | Плечом к плечу. По моему знаку. | [precise] |
| ODANOBUNAGA-CARD-DEMON-KING-01 | Look closely at who stands before you. | Приглядись к тому, кто стоит перед тобой. | [deliberate] |
| ODANOBUNAGA-CARD-DEMON-KING-02 | I have heard worse names. | Меня называли и похуже. | [dry confidence] |
| ODANOBUNAGA-CARD-SPRING-THE-TRAP-01 | Now close the gap. | Теперь сомкните строй. | [sharp] |
| ODANOBUNAGA-CARD-SPRING-THE-TRAP-02 | You stepped where I needed you. | Ты встал именно там, где мне было нужно. | [quiet satisfaction] |
| ODANOBUNAGA-CARD-REINFORCE-01 | Second rank, forward. | Второй ряд, вперёд. | [firm] |
| ODANOBUNAGA-CARD-PATIENCE-AND-STRATEGY-01 | Wait. Let them commit first. | Ждите. Пусть первыми пойдут в наступление. | [hushed] |
| ODANOBUNAGA-IDLE-01 | Even a still line has a rhythm. | Даже у неподвижного строя есть ритм. | [reflective] |
| ODANOBUNAGA-IDLE-02 | Watch where they put their feet. | Смотрите, куда они ставят ноги. | [quiet] |
| ODANOBUNAGA-VICTORY-01 | Lower your blades. Our work is done. | Опустите клинки. Мы сделали своё дело. | [relieved] |
| ODANOBUNAGA-VICTORY-02 | Remember the ranks that held. | Запомните тех, кто удержал строй. | [proud but restrained] |
| ODANOBUNAGA-DEFEAT-01 | The field is yours. Take it. | Поле твоё. Забирай. | [spent] |
| ODANOBUNAGA-DEFEAT-02 | I read the board wrong. | Я ошибся в расчётах. | [quiet admission] |
| ODANOBUNAGA-DEATH-01 | — | — | [a weakening breath and a low involuntary exhale] |

## 11. Tomoe Gozen — 42 записи

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| TOMOEGOZEN-SELECT-01 | Give me a clear view of the field. | Покажите мне всё поле. | [clear and calm] |
| TOMOEGOZEN-SELECT-02 | I know where to stand. | Я знаю, где встать. | [assured] |
| TOMOEGOZEN-MATCH-START-01 | I can see the path from here. | Отсюда я вижу весь путь. | [watchful] |
| TOMOEGOZEN-MATCH-START-02 | Show me how you move. | Покажи, как ты двигаешься. | [curious] |
| TOMOEGOZEN-MATCH-START-03 | Let us find out who holds this ground. | Посмотрим, кто удержит эту землю. | [resolute] |
| TOMOEGOZEN-MATCHUP-ODANOBUNAGA-01 | Oda, I see the line your guard keeps. | Ода, я вижу, какой строй держит твоя стража. | [analytical] |
| TOMOEGOZEN-MATCHUP-ODANOBUNAGA-02 | Your banner makes an easy landmark. | Твоё знамя видно издалека. | [dry, focused] |
| TOMOEGOZEN-TURN-START-01 | I saw your step. | Я заметила твой шаг. | [low] |
| TOMOEGOZEN-TURN-START-02 | I have the angle. | Позиция удобная. | [alert] |
| TOMOEGOZEN-TURN-START-03 | One breath. Then move. | Один вдох. Потом шаг. | [measured] |
| TOMOEGOZEN-ATTACK-01 | Straight through. | Точно в цель. | [firm] |
| TOMOEGOZEN-ATTACK-02 | You left me room. | Ты оставил мне место. | [sharp] |
| TOMOEGOZEN-ATTACK-03 | I have you in sight. | Ты у меня на виду. | [focused] |
| TOMOEGOZEN-ATTACK-04 | Hold that thought. | Погоди с ответом. | [clipped] |
| TOMOEGOZEN-DEFEND-01 | I can meet that. | Я встречу этот удар. | [steady] |
| TOMOEGOZEN-DEFEND-02 | I hold my ground. | Я отсюда не уйду. | [resolute] |
| TOMOEGOZEN-HURT-01 | — | — | [short breathy grunt of impact] |
| TOMOEGOZEN-HURT-02 | — | — | [sharp close gasp] |
| TOMOEGOZEN-HURT-03 | — | — | [tight low throaty breath] |
| TOMOEGOZEN-HURT-BIG-01 | A clean strike. | Чистый удар. | [strained respect] |
| TOMOEGOZEN-HURT-BIG-02 | That was close. | Едва не достал. | [winded] |
| TOMOEGOZEN-LOW-HP-01 | Keep your eyes up. | Выше голову. | [quiet self-command] |
| TOMOEGOZEN-LOW-HP-02 | I can still take aim. | Я ещё могу прицелиться. | [breathless resolve] |
| TOMOEGOZEN-SCHEME-01 | Let the distance work for me. | Пусть расстояние сыграет на меня. | [methodical] |
| TOMOEGOZEN-SCHEME-02 | Wait for the weight to shift. | Дождусь, когда ты перенесёшь вес. | [observant] |
| TOMOEGOZEN-ENEMY-DOWN-01 | One less in my way. | Одной преградой меньше. | [quiet] |
| TOMOEGOZEN-ENEMY-DOWN-02 | I have a clear line now. | Теперь путь открыт. | [alert] |
| TOMOEGOZEN-ABILITY-01 | I saw you turn away. | Зря был сделан этот шаг. | [precise] |
| TOMOEGOZEN-ABILITY-02 | That step was yours to lose. | Зря ты сделала этот шаг. | [clipped] |
| TOMOEGOZEN-CARD-PIERCING-SHOT-01 | There. Through the opening. | Вот она, брешь. Бью в неё. | [concentrated] |
| TOMOEGOZEN-CARD-PIERCING-SHOT-02 | My shot will carry. | Мой выстрел долетит. | [assured] |
| TOMOEGOZEN-CARD-WORTHY-OPPONENT-01 | Now I know what you can do. | Теперь я знаю, на что ты способен. | [respectful] |
| TOMOEGOZEN-CARD-WORTHY-OPPONENT-02 | Good. Make me earn it. | Хорошо. Мне придётся постараться. | [quietly pleased] |
| TOMOEGOZEN-CARD-FLASH-OF-STEEL-01 | The edge turns with me. | Клинок идёт за мной. | [focused] |
| TOMOEGOZEN-CARD-REFUSE-TO-RETREAT-01 | This is where I stand. | Я останусь здесь. | [firm] |
| TOMOEGOZEN-IDLE-01 | The field is quieter than it looks. | На поле тише, чем кажется. | [soft] |
| TOMOEGOZEN-IDLE-02 | I can wait a little longer. | Я ещё немного подожду. | [patient] |
| TOMOEGOZEN-VICTORY-01 | I held the ground I chose. | Я удержала место, которое выбрала. | [steady relief] |
| TOMOEGOZEN-VICTORY-02 | That was a fight worth having. | Этот бой стоило принять. | [warm, restrained] |
| TOMOEGOZEN-DEFEAT-01 | You held the better ground. | Ты занял лучшую позицию. | [respectful] |
| TOMOEGOZEN-DEFEAT-02 | My last step was too slow. | Последний шаг был слишком медленным. | [spent] |
| TOMOEGOZEN-DEATH-01 | — | — | [a short strained breath falling away into silence] |

## 12. Annie Christmas — 42 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| ANNIECHRISTMAS-SELECT-01 | You've got good instincts. | У тебя чутьё что надо. | [select] |
| ANNIECHRISTMAS-SELECT-02 | Put me on the riverbank. | Поставь меня у реки. | [select] |
| ANNIECHRISTMAS-MATCH-START-01 | The river taught me to stand my ground. | Река научила меня стоять на своём. | [match_start] |
| ANNIECHRISTMAS-MATCH-START-02 | Let's settle this before the tide turns. | Решим дело, пока течение не переменилось. | [match_start] |
| ANNIECHRISTMAS-MATCH-START-03 | I've seen rougher mornings than this. | Видала я утро и потяжелее. | [match_start] |
| ANNIECHRISTMAS-MATCHUP-DRJILLTRENT-01 | Doctor, keep those gadgets dry. | Доктор, смотри, не намочи свои приборы. | [matchup_drjilltrent] |
| ANNIECHRISTMAS-MATCHUP-DRJILLTRENT-02 | You brought a whole workshop out here. | Ты сюда всю мастерскую притащила. | [matchup_drjilltrent] |
| ANNIECHRISTMAS-TURN-START-01 | I'll make us some room. | Сейчас освобожу место. | [turn_start] |
| ANNIECHRISTMAS-TURN-START-02 | Right then, my turn. | Ну что, мой черёд. | [turn_start] |
| ANNIECHRISTMAS-TURN-START-03 | Keep a steady footing. | Смотри под ноги. | [turn_start] |
| ANNIECHRISTMAS-ATTACK-01 | Here I come. | Ну, держись. | [attack] |
| ANNIECHRISTMAS-ATTACK-02 | Stand clear. | Посторонись. | [attack] |
| ANNIECHRISTMAS-ATTACK-03 | I can reach you from here. | Я и отсюда достану. | [attack] |
| ANNIECHRISTMAS-ATTACK-04 | That's for blocking my way. | Это за то, что встала на пути. | [attack] |
| ANNIECHRISTMAS-DEFEND-01 | You'll have to push harder. | Придётся нажать посильнее. | [defend] |
| ANNIECHRISTMAS-DEFEND-02 | My feet are staying right here. | Я отсюда ни шагу. | [defend] |
| ANNIECHRISTMAS-HURT-BIG-01 | That shook the whole dock. | Весь причал затрясло. | [hurt_big] |
| ANNIECHRISTMAS-HURT-BIG-02 | I felt that all the way down. | До самых пяток проняло. | [hurt_big] |
| ANNIECHRISTMAS-LOW-HP-01 | I've got one good push left. | На один рывок меня ещё хватит. | [low_hp] |
| ANNIECHRISTMAS-LOW-HP-02 | These knees can hold a while. | Колени ещё выдержат. | [low_hp] |
| ANNIECHRISTMAS-SCHEME-01 | There's another way across. | Есть другой путь на тот берег. | [scheme] |
| ANNIECHRISTMAS-SCHEME-02 | Let's put a little space between us. | Давай немного разойдёмся. | [scheme] |
| ANNIECHRISTMAS-ENEMY-DOWN-01 | You've earned a rest. | Можешь передохнуть, заслужила. | [enemy_down] |
| ANNIECHRISTMAS-ENEMY-DOWN-02 | Stay there and catch your breath. | Постой там, переведи дух. | [enemy_down] |
| ANNIECHRISTMAS-LOW-HP-03 | I'm stronger when the odds turn. | Когда всё против меня, я только сильнее. | [low_hp] |
| ANNIECHRISTMAS-LOW-HP-04 | That's a narrow margin. It'll do. | Запас невелик. Хватит. | [low_hp] |
| ANNIECHRISTMAS-LOW-HP-05 | I'll use every bit of strength I have. | Уж я соберу все силы. | [low_hp] |
| ANNIECHRISTMAS-CARD-KEEP-HANDS-01 | You can stand over there. | А ты встань вон там. | [card_keep_hands] |
| ANNIECHRISTMAS-CARD-KEEP-HANDS-02 | Make way. I'm passing through. | Дорогу. Я иду. | [card_keep_hands] |
| ANNIECHRISTMAS-CARD-QUITE-PAIR-01 | I've got another just like it. | У меня есть ещё одна такая же. | [card_quite_pair] |
| ANNIECHRISTMAS-CARD-QUITE-PAIR-02 | Two of a kind. That'll do nicely. | Две одинаковые. Как раз то, что надо. | [card_quite_pair] |
| ANNIECHRISTMAS-IDLE-01 | The water's running high today. | Сегодня вода высоко поднялась. | [idle] |
| ANNIECHRISTMAS-IDLE-02 | Take your time. The river can wait. | Не торопись. Река подождёт. | [idle] |
| ANNIECHRISTMAS-IDLE-03 | I could sing, but you'd miss your turn. | Спела бы, да ты ещё ход пропустишь. | [idle] |
| ANNIECHRISTMAS-VICTORY-01 | That's settled. Let's go home. | Дело решено. Пора домой. | [victory] |
| ANNIECHRISTMAS-VICTORY-02 | The river's quiet again. | Река снова утихла. | [victory] |
| ANNIECHRISTMAS-DEFEAT-01 | You stood your ground better than I did. | Ты крепче меня на ногах устояла. | [defeat] |
| ANNIECHRISTMAS-DEFEAT-02 | I'll need a hand getting back to shore. | Помоги-ка мне добраться до берега. | [defeat] |
| ANNIECHRISTMAS-HURT-01 | — | — | [effort] |
| ANNIECHRISTMAS-HURT-02 | — | — | [effort] |
| ANNIECHRISTMAS-HURT-03 | — | — | [effort] |
| ANNIECHRISTMAS-DEATH-01 | — | — | [death effort] |

## 13. Dr. Jill Trent — 42 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| DRJILLTRENT-SELECT-01 | I packed the essentials. | Всё необходимое со мной. | [select] |
| DRJILLTRENT-SELECT-02 | Daisy, we're up. | Дейзи, наш выход. | [select] |
| DRJILLTRENT-MATCH-START-01 | Daisy, check the other side. | Дейзи, проверь другую сторону. | [match_start] |
| DRJILLTRENT-MATCH-START-02 | Let's see how the theory holds up. | Посмотрим, подтвердится ли теория. | [match_start] |
| DRJILLTRENT-MATCH-START-03 | The apparatus is ready. | Аппарат готов. | [match_start] |
| DRJILLTRENT-MATCHUP-ANNIECHRISTMAS-01 | Annie, I'd like my equipment back in one piece. | Энни, хотелось бы получить приборы обратно целыми. | [matchup_anniechristmas] |
| DRJILLTRENT-MATCHUP-ANNIECHRISTMAS-02 | You've made my usual measurements rather inconvenient. | С тобой обычными мерками не обойтись. | [matchup_anniechristmas] |
| DRJILLTRENT-TURN-START-01 | Time to adjust the settings. | Пора изменить настройки. | [turn_start] |
| DRJILLTRENT-TURN-START-02 | Daisy, let's change our angle. | Дейзи, зайдём с другой стороны. | [turn_start] |
| DRJILLTRENT-TURN-START-03 | I have a working hypothesis. | У меня есть рабочая гипотеза. | [turn_start] |
| DRJILLTRENT-ATTACK-01 | Now, while you're off balance. | Сейчас, пока ты потеряла равновесие. | [attack] |
| DRJILLTRENT-ATTACK-02 | Precisely where I aimed. | Именно туда и метила. | [attack] |
| DRJILLTRENT-ATTACK-03 | There's the opening. | Вот и брешь. | [attack] |
| DRJILLTRENT-ATTACK-04 | Daisy, watch this. | Дейзи, смотри. | [attack] |
| DRJILLTRENT-DEFEND-01 | I accounted for that. | Я это учла. | [defend] |
| DRJILLTRENT-DEFEND-02 | Good thing I tightened those screws. | Хорошо, что я подтянула винты. | [defend] |
| DRJILLTRENT-HURT-BIG-01 | That bent something important. | Кажется, погнулось что-то важное. | [hurt_big] |
| DRJILLTRENT-HURT-BIG-02 | I'll have to recalibrate. | Придётся заново настроить. | [hurt_big] |
| DRJILLTRENT-LOW-HP-01 | I can manage one last test. | На последний опыт меня хватит. | [low_hp] |
| DRJILLTRENT-LOW-HP-02 | Daisy, I may need a hand. | Дейзи, мне может понадобиться помощь. | [low_hp] |
| DRJILLTRENT-SCHEME-01 | Give me a moment to rig this. | Дай минуту, я всё соберу. | [scheme] |
| DRJILLTRENT-SCHEME-02 | Let's try the practical approach. | Попробуем подойти к делу с практической стороны. | [scheme] |
| DRJILLTRENT-ENEMY-DOWN-01 | I'll note the stopping point. | Отмечу, где пришлось остановиться. | [enemy_down] |
| DRJILLTRENT-ENEMY-DOWN-02 | That concludes this particular test. | Пожалуй, этот опыт завершён. | [enemy_down] |
| DRJILLTRENT-ABILITY-01 | Which instrument fits the job? | Какой прибор здесь подойдёт? | [ability] |
| DRJILLTRENT-ABILITY-02 | This setting should do the trick. | Эта настройка должна сработать. | [ability] |
| DRJILLTRENT-ABILITY-03 | I'll switch to the other device. | Возьму другой прибор. | [ability] |
| DRJILLTRENT-CARD-RED-HANDED-01 | Let's see what you've been keeping back. | Посмотрим, что ты приберегла. | [card_red_handed] |
| DRJILLTRENT-CARD-RED-HANDED-02 | There's no hiding it now. | Теперь этого не спрячешь. | [card_red_handed] |
| DRJILLTRENT-CARD-HYPNOTIST-01 | Keep your eyes right here. | Смотри прямо сюда. | [card_hypnotist] |
| DRJILLTRENT-CARD-HYPNOTIST-02 | Follow the little light. | Следи за огоньком. | [card_hypnotist] |
| DRJILLTRENT-IDLE-01 | I should have brought my notebook. | Надо было захватить блокнот. | [idle] |
| DRJILLTRENT-IDLE-02 | The readings are drifting slightly. | Показания немного плывут. | [idle] |
| DRJILLTRENT-IDLE-03 | Daisy, remind me to oil that hinge. | Дейзи, напомни смазать этот шарнир. | [idle] |
| DRJILLTRENT-VICTORY-01 | The results are in. We did it, Daisy. | Итоги ясны. Мы справились, Дейзи. | [victory] |
| DRJILLTRENT-VICTORY-02 | I'll call that a successful field test. | Сочту это удачным полевым испытанием. | [victory] |
| DRJILLTRENT-DEFEAT-01 | I missed a variable. Well played. | Я упустила одну переменную. Хорошо сыграно. | [defeat] |
| DRJILLTRENT-DEFEAT-02 | Save the notes, Daisy. We can learn from this. | Сохрани записи, Дейзи. Мы можем извлечь из этого урок. | [defeat] |
| DRJILLTRENT-HURT-01 | — | — | [effort] |
| DRJILLTRENT-HURT-02 | — | — | [effort] |
| DRJILLTRENT-HURT-03 | — | — | [effort] |
| DRJILLTRENT-DEATH-01 | — | — | [death effort] |

## 14. Hamlet — 42 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| HAMLET-SELECT-01 | Let me weigh the choice. | Дай мне взвесить решение. | [select] |
| HAMLET-SELECT-02 | I have a part to play. | Мне предстоит сыграть свою роль. | [select] |
| HAMLET-MATCH-START-01 | Friends, walk close beside me. | Друзья, держитесь рядом. | [match_start] |
| HAMLET-MATCH-START-02 | Let the opening speak first. | Пусть первый ход скажет за нас. | [match_start] |
| HAMLET-MATCH-START-03 | The court expects an answer. | Двор ждёт ответа. | [match_start] |
| HAMLET-MATCHUP-TITANIA-01 | Your court is stranger than mine. | Твой двор чуднее моего. | [matchup_titania] |
| HAMLET-MATCHUP-TITANIA-02 | Titania, I came here awake. | Титания, я пришёл сюда наяву. | [matchup_titania] |
| HAMLET-TURN-START-01 | I have thought it through. | Я всё обдумал. | [turn_start] |
| HAMLET-TURN-START-02 | Very well. I shall act. | Что ж. Я буду действовать. | [turn_start] |
| HAMLET-TURN-START-03 | Time to change my course. | Пора сменить курс. | [turn_start] |
| HAMLET-ATTACK-01 | Here is my answer. | Вот мой ответ. | [attack] |
| HAMLET-ATTACK-02 | I strike while I can. | Бью, пока могу. | [attack] |
| HAMLET-ATTACK-03 | You let your guard slip. | Ты ослабил защиту. | [attack] |
| HAMLET-ATTACK-04 | I will see this through. | Я доведу это до конца. | [attack] |
| HAMLET-DEFEND-01 | I saw it coming. | Я предвидел удар. | [defend] |
| HAMLET-DEFEND-02 | Your blade stops here. | Твой клинок дальше не пройдёт. | [defend] |
| HAMLET-HURT-BIG-01 | That wound will slow me. | Эта рана меня замедлит. | [hurt_big] |
| HAMLET-HURT-BIG-02 | My hand is shaking. | У меня дрожит рука. | [hurt_big] |
| HAMLET-LOW-HP-01 | One more breath. One more step. | Ещё вдох. Ещё шаг. | [low_hp] |
| HAMLET-LOW-HP-02 | There is still time to act. | Время действовать ещё есть. | [low_hp] |
| HAMLET-SCHEME-01 | I need a clearer view. | Мне нужно увидеть всё яснее. | [scheme] |
| HAMLET-SCHEME-02 | Let them show their hand. | Пусть раскроют свои карты. | [scheme] |
| HAMLET-ALLY-DOWN-01 | I should have kept you close. | Мне следовало держать вас рядом. | [ally_down] |
| HAMLET-ALLY-DOWN-02 | The court has lost two friends. | Двор потерял двух друзей. | [ally_down] |
| HAMLET-ENEMY-DOWN-01 | So falls another piece. | Вот упала ещё одна фигура. | [enemy_down] |
| HAMLET-ENEMY-DOWN-02 | That is one road open. | Один путь теперь открыт. | [enemy_down] |
| HAMLET-ABILITY-01 | I have chosen what it costs. | Я выбрал и знаю цену. | [ability] |
| HAMLET-ABILITY-02 | I will bear the consequence. | Я приму последствия. | [ability] |
| HAMLET-CARD-READINESS-01 | My hand is steady now. | Теперь моя рука не дрожит. | [card_readiness] |
| HAMLET-CARD-READINESS-02 | I know the moment has come. | Я знаю, что миг настал. | [card_readiness] |
| HAMLET-CARD-BLOOD-01 | We will reckon the cost. | Мы сведём счёты. | [card_blood] |
| HAMLET-CARD-BLOOD-02 | I remember every wound. | Я помню каждую рану. | [card_blood] |
| HAMLET-IDLE-01 | Silence gives me room to think. | В тишине легче думать. | [idle] |
| HAMLET-IDLE-02 | A pause can change everything. | Пауза может изменить всё. | [idle] |
| HAMLET-VICTORY-01 | At last, the choice is settled. | Наконец решение принято. | [victory] |
| HAMLET-VICTORY-02 | There is little joy in this. | В этом мало радости. | [victory] |
| HAMLET-DEFEAT-01 | I chose a losing course. | Я выбрал неверный путь. | [defeat] |
| HAMLET-DEFEAT-02 | The last move was yours. | Последний ход был за тобой. | [defeat] |
| HAMLET-HURT-01 | — | — | [effort] |
| HAMLET-HURT-02 | — | — | [effort] |
| HAMLET-HURT-03 | — | — | [effort] |
| HAMLET-DEATH-01 | — | — | [death effort] |

## 15. Titania — 42 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| TITANIA-SELECT-01 | Step within my ring. | Войди в мой круг. | [select] |
| TITANIA-SELECT-02 | The grove awaits its queen. | Роща ждёт свою королеву. | [select] |
| TITANIA-MATCH-START-01 | Oberon, take the other path. | Оберон, ступай другой тропой. | [match_start] |
| TITANIA-MATCH-START-02 | The dusk will hide our steps. | Сумерки скроют наши шаги. | [match_start] |
| TITANIA-MATCH-START-03 | Let the branches close behind us. | Пусть ветви сомкнутся за нами. | [match_start] |
| TITANIA-MATCHUP-HAMLET-01 | Prince, you carry heavy dreams. | Принц, у тебя тяжёлые сны. | [matchup_hamlet] |
| TITANIA-MATCHUP-HAMLET-02 | Your questions trouble the grove. | Твои вопросы тревожат рощу. | [matchup_hamlet] |
| TITANIA-TURN-START-01 | A different light falls now. | Теперь свет падает иначе. | [turn_start] |
| TITANIA-TURN-START-02 | We move with the shadows. | Мы движемся вместе с тенями. | [turn_start] |
| TITANIA-TURN-START-03 | The moon has changed her face. | Луна сменила лик. | [turn_start] |
| TITANIA-ATTACK-01 | The thorn has found you. | Шип нашёл тебя. | [attack] |
| TITANIA-ATTACK-02 | You stand within my reach. | Ты в пределах моей досягаемости. | [attack] |
| TITANIA-ATTACK-03 | I know where you will turn. | Я знаю, куда ты свернёшь. | [attack] |
| TITANIA-ATTACK-04 | The grove strikes with me. | Роща бьёт вместе со мной. | [attack] |
| TITANIA-DEFEND-01 | My boughs will bend. | Мои ветви гнутся. | [defend] |
| TITANIA-DEFEND-02 | Your blow is lost in leaves. | Твой удар потерялся в листве. | [defend] |
| TITANIA-HURT-BIG-01 | You have cut deep. | Ты ранил меня глубоко. | [hurt_big] |
| TITANIA-HURT-BIG-02 | I feel the night grow cold. | Я чувствую, как холодает ночь. | [hurt_big] |
| TITANIA-LOW-HP-01 | A little moonlight will suffice. | Хватит и капли лунного света. | [low_hp] |
| TITANIA-LOW-HP-02 | I can still call the grove. | Я ещё могу призвать рощу. | [low_hp] |
| TITANIA-SCHEME-01 | The leaves have eyes tonight. | Сегодня листья всё видят. | [scheme] |
| TITANIA-SCHEME-02 | Follow the glimmer, if you dare. | Иди на мерцание, если посмеешь. | [scheme] |
| TITANIA-ALLY-DOWN-01 | Rest beneath the branches, Oberon. | Отдохни под ветвями, Оберон. | [ally_down] |
| TITANIA-ALLY-DOWN-02 | The night is colder without you. | Без тебя ночь холоднее. | [ally_down] |
| TITANIA-ENEMY-DOWN-01 | Let the moss take you. | Пусть тебя примет мох. | [enemy_down] |
| TITANIA-ENEMY-DOWN-02 | This path is clear again. | Тропа снова свободна. | [enemy_down] |
| TITANIA-ABILITY-01 | Look again. The spell has changed. | Взгляни ещё раз. Чары изменились. | [ability] |
| TITANIA-ABILITY-02 | You feel a different magic now. | Теперь ты чувствуешь другие чары. | [ability] |
| TITANIA-CARD-QUEEN-01 | All leaves turn when I speak. | Когда я говорю, каждый лист слушает. | [card_queen] |
| TITANIA-CARD-QUEEN-02 | My court stands at my call. | Мой двор явится по зову. | [card_queen] |
| TITANIA-CARD-MOON-01 | We stand beneath her gaze. | Мы стоим под её взором. | [card_moon] |
| TITANIA-CARD-MOON-02 | The moon has seen your step. | Луна увидела твой шаг. | [card_moon] |
| TITANIA-IDLE-01 | Listen. Even the roots are awake. | Прислушайся. Даже корни не спят. | [idle] |
| TITANIA-IDLE-02 | The small lights will guide us. | Малые огни укажут путь. | [idle] |
| TITANIA-VICTORY-01 | The grove remembers its queen. | Роща помнит свою королеву. | [victory] |
| TITANIA-VICTORY-02 | We shall dance when night returns. | Мы станцуем, когда вернётся ночь. | [victory] |
| TITANIA-DEFEAT-01 | The first light undoes my work. | Первый свет развеял мои чары. | [defeat] |
| TITANIA-DEFEAT-02 | My court will wait for dusk. | Мой двор дождётся сумерек. | [defeat] |
| TITANIA-HURT-01 | — | — | [effort] |
| TITANIA-HURT-02 | — | — | [effort] |
| TITANIA-HURT-03 | — | — | [effort] |
| TITANIA-DEATH-01 | — | — | [death effort] |

## 16. William Shakespeare — 42 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| WILLIAMSHAKESPEARE-SELECT-01 | Give me the house lights. | Зажгите свет в зале. | [select] |
| WILLIAMSHAKESPEARE-SELECT-02 | A player ought to choose his part. | Актёру стоит самому выбирать роль. | [select] |
| WILLIAMSHAKESPEARE-MATCH-START-01 | Company, take your places. | Труппа, по местам. | [match_start] |
| WILLIAMSHAKESPEARE-MATCH-START-02 | We open with a quiet scene. | Начнём с тихой сцены. | [match_start] |
| WILLIAMSHAKESPEARE-MATCH-START-03 | Listen for the cue and breathe. | Услышьте реплику и вдохните. | [match_start] |
| WILLIAMSHAKESPEARE-MATCHUP-WAYWARDSISTER-01 | Three guests, and each has brought a storm. | Три гостьи, и каждая принесла бурю. | [matchup_waywardsister] |
| WILLIAMSHAKESPEARE-MATCHUP-WAYWARDSISTER-02 | You three may have the opening scene. | Первую сцену оставляю вам троим. | [matchup_waywardsister] |
| WILLIAMSHAKESPEARE-TURN-START-01 | There is room for one more line. | Здесь найдётся место ещё одной строке. | [turn_start] |
| WILLIAMSHAKESPEARE-TURN-START-02 | A little pace, if you please. | Чуть живее, прошу вас. | [turn_start] |
| WILLIAMSHAKESPEARE-TURN-START-03 | Let us see where the scene goes. | Посмотрим, куда нас приведёт эта сцена. | [turn_start] |
| WILLIAMSHAKESPEARE-ATTACK-01 | Right on the beat. | Точно в такт. | [attack] |
| WILLIAMSHAKESPEARE-ATTACK-02 | Here is the turn you missed. | Вот поворот, который ты упустил. | [attack] |
| WILLIAMSHAKESPEARE-ATTACK-03 | Now give them the point. | Теперь покажем им остриё. | [attack] |
| WILLIAMSHAKESPEARE-ATTACK-04 | I can play a little rough. | Я тоже умею играть жёстко. | [attack] |
| WILLIAMSHAKESPEARE-DEFEND-01 | I know this trick by heart. | Этот трюк я знаю наизусть. | [defend] |
| WILLIAMSHAKESPEARE-DEFEND-02 | That entrance was too broad. | Ты слишком широко замахнулся. | [defend] |
| WILLIAMSHAKESPEARE-HURT-BIG-01 | That will leave a mark. | От этого останется след. | [hurt_big] |
| WILLIAMSHAKESPEARE-HURT-BIG-02 | I felt that through the coat. | Даже камзол не уберёг. | [hurt_big] |
| WILLIAMSHAKESPEARE-LOW-HP-01 | I still know my next line. | Свою следующую реплику я ещё помню. | [low_hp] |
| WILLIAMSHAKESPEARE-LOW-HP-02 | Hold the light a while longer. | Не гасите свет ещё немного. | [low_hp] |
| WILLIAMSHAKESPEARE-SCHEME-01 | Turn the page. This one is done. | Переверните страницу. С этой покончено. | [scheme] |
| WILLIAMSHAKESPEARE-SCHEME-02 | We can change the scene from here. | Теперь мы можем переменить сцену. | [scheme] |
| WILLIAMSHAKESPEARE-ALLY-DOWN-01 | You played it well, my friend. | Ты хорошо сыграл, мой друг. | [ally_down] |
| WILLIAMSHAKESPEARE-ALLY-DOWN-02 | Give our friend a light to leave by. | Посветите нашему другу на выходе. | [ally_down] |
| WILLIAMSHAKESPEARE-ENEMY-DOWN-01 | That entrance had no exit. | Выхода для тебя не нашлось. | [enemy_down] |
| WILLIAMSHAKESPEARE-ENEMY-DOWN-02 | Leave the stage to those who stand. | Оставь сцену тем, кто устоял. | [enemy_down] |
| WILLIAMSHAKESPEARE-ABILITY-01 | The last line binds the whole. | Последняя строка связала всё воедино. | [ability] |
| WILLIAMSHAKESPEARE-ABILITY-02 | There. The verse is complete. | Вот и сложился стих. | [ability] |
| WILLIAMSHAKESPEARE-CARD-HORROR-01 | Something stirs beyond the lamps. | За огнями рампы что-то шевелится. | [card_horror] |
| WILLIAMSHAKESPEARE-CARD-HORROR-02 | Can you hear the empty stage? | Слышишь, как гудит пустая сцена? | [card_horror] |
| WILLIAMSHAKESPEARE-CARD-KINGDOM-01 | I would trade a crown for room. | Я бы отдал корону за шаг свободы. | [card_kingdom] |
| WILLIAMSHAKESPEARE-CARD-KINGDOM-02 | I need a road out of this corner. | Мне надо выбраться из этого угла. | [card_kingdom] |
| WILLIAMSHAKESPEARE-IDLE-01 | The quiet has a part as well. | У тишины тоже есть роль. | [idle] |
| WILLIAMSHAKESPEARE-IDLE-02 | Even a pause must earn its place. | Даже пауза должна заслужить своё место. | [idle] |
| WILLIAMSHAKESPEARE-VICTORY-01 | Company, take your bow. | Труппа, на поклон. | [victory] |
| WILLIAMSHAKESPEARE-VICTORY-02 | We have earned our curtain call. | Мы заслужили выйти на поклон. | [victory] |
| WILLIAMSHAKESPEARE-DEFEAT-01 | Lower the lights. I need a moment. | Приглушите свет. Мне нужна минута. | [defeat] |
| WILLIAMSHAKESPEARE-DEFEAT-02 | They knew my ending before I did. | Они знали мой финал раньше меня. | [defeat] |
| WILLIAMSHAKESPEARE-HURT-01 | — | — | [effort] |
| WILLIAMSHAKESPEARE-HURT-02 | — | — | [effort] |
| WILLIAMSHAKESPEARE-HURT-03 | — | — | [effort] |
| WILLIAMSHAKESPEARE-DEATH-01 | — | — | [death effort] |

## 17. Wayward Sister 1 — 14 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| WAYWARDSISTER-SELECT-01 | Come close. The pot is warm. | Подойди. Котёл ещё тёплый. | [select] |
| WAYWARDSISTER-MATCH-START-01 | Sisters, keep the flame low. | Сёстры, убавьте огонь. | [match_start] |
| WAYWARDSISTER-MATCHUP-WILLIAMSHAKESPEARE-01 | Good poet, choose your ending now. | Поэт, теперь выбирай себе финал. | [matchup_williamshakespeare] |
| WAYWARDSISTER-TURN-START-01 | We have time for another turn. | У нас есть время ещё на один ход. | [turn_start] |
| WAYWARDSISTER-ATTACK-01 | You stepped inside the circle. | Ты шагнул внутрь круга. | [attack] |
| WAYWARDSISTER-DEFEND-01 | My staff has barred worse things. | Мой посох сдерживал тварей и пострашнее. | [defend] |
| WAYWARDSISTER-HURT-BIG-01 | Old bones can bear that weight. | Старые кости и такое выдержат. | [hurt_big] |
| WAYWARDSISTER-LOW-HP-01 | Keep the fire till I return. | Сбереги огонь до моего возвращения. | [low_hp] |
| WAYWARDSISTER-SCHEME-01 | Leave a little room for smoke. | Оставь немного места для дыма. | [scheme] |
| WAYWARDSISTER-ABILITY-01 | The brew is ready. Stand clear. | Зелье готово. Отойдите. | [ability] |
| WAYWARDSISTER-CARD-CAULDRON-01 | Give it the last small pinch. | Добавь последнюю щепотку. | [card_cauldron] |
| WAYWARDSISTER-VICTORY-01 | Cover the pot. We are done. | Накройте котёл. Мы закончили. | [victory] |
| WAYWARDSISTER-HURT-01 | — | — | [effort] |
| WAYWARDSISTER-DEATH-01 | — | — | [death effort] |

## 18. Wayward Sister 2 — 14 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| WAYWARDSISTER2-MATCH-START-01 | I brought the root you asked for. | Я принесла корень, который ты просила. | [match_start] |
| WAYWARDSISTER2-TURN-START-01 | The air has changed. I felt it. | Воздух переменился. Я почувствовала. | [turn_start] |
| WAYWARDSISTER2-ATTACK-01 | Hold still. This will be quick. | Стой смирно. Это быстро. | [attack] |
| WAYWARDSISTER2-ATTACK-02 | Did you think I was alone? | Думал, я здесь одна? | [attack] |
| WAYWARDSISTER2-DEFEND-01 | That came a little late. | Ты немного запоздал. | [defend] |
| WAYWARDSISTER2-HURT-BIG-01 | That is going to bruise. | Будет синяк. | [hurt_big] |
| WAYWARDSISTER2-LOW-HP-01 | A drop is plenty for my work. | Мне и капли хватит для дела. | [low_hp] |
| WAYWARDSISTER2-SCHEME-01 | Hide one more thing in the pot. | Спрячь в котле ещё кое-что. | [scheme] |
| WAYWARDSISTER2-ABILITY-01 | Listen. The brew has found its voice. | Послушай. Зелье обрело голос. | [ability] |
| WAYWARDSISTER2-CARD-CAULDRON-01 | I can still see what sank. | Я ещё вижу то, что утонуло. | [card_cauldron] |
| WAYWARDSISTER2-IDLE-01 | No need to rush the bubbles. | Не надо торопить пузырьки. | [idle] |
| WAYWARDSISTER2-VICTORY-01 | I told you it would come to this. | Я же говорила, к чему всё придёт. | [victory] |
| WAYWARDSISTER2-ALLY-DOWN-01 | I will keep your place, sister. | Я сохраню твоё место, сестра. | [ally_down] |
| WAYWARDSISTER2-HURT-01 | — | — | [effort] |

## 19. Wayward Sister 3 — 14 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| WAYWARDSISTER3-MATCH-START-01 | Shall I fetch the little bat? | Мне принести летучую мышку? | [match_start] |
| WAYWARDSISTER3-TURN-START-01 | My turn to stir, at last. | Наконец моя очередь мешать. | [turn_start] |
| WAYWARDSISTER3-ATTACK-01 | Watch the hand you cannot see. | Следи за рукой, которой не видишь. | [attack] |
| WAYWARDSISTER3-DEFEND-01 | Your swing was wide enough to duck. | Ты замахнулся так широко, что пригнуться было легко. | [defend] |
| WAYWARDSISTER3-HURT-BIG-01 | Wait. Let me catch my breath. | Постой. Дай мне отдышаться. | [hurt_big] |
| WAYWARDSISTER3-LOW-HP-01 | I can finish with one good hand. | Я закончу и одной целой рукой. | [low_hp] |
| WAYWARDSISTER3-SCHEME-01 | Keep the lid where I can reach it. | Положи крышку так, чтобы я достала. | [scheme] |
| WAYWARDSISTER3-ABILITY-01 | It turned just as you said it would. | Вышло ровно так, как ты говорила. | [ability] |
| WAYWARDSISTER3-CARD-CAULDRON-01 | Let me look before you stir again. | Дай взглянуть, прежде чем снова мешать. | [card_cauldron] |
| WAYWARDSISTER3-IDLE-01 | There is something tapping in there. | Там внутри что-то постукивает. | [idle] |
| WAYWARDSISTER3-VICTORY-01 | We should be gone before dawn. | Нам пора уйти до рассвета. | [victory] |
| WAYWARDSISTER3-ALLY-DOWN-01 | I heard you. I will finish it. | Я тебя услышала. Я закончу. | [ally_down] |
| WAYWARDSISTER3-ENEMY-DOWN-01 | That should keep you quiet. | Теперь-то ты притихнешь. | [enemy_down] |
| WAYWARDSISTER3-HURT-01 | — | — | [effort] |

## 20. Loki — 42 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| LOKI-SELECT-01 | I accept your invitation. | Я принимаю твоё приглашение. | [select] |
| LOKI-SELECT-02 | Which version of me suits you? | Какое моё обличье тебе по душе? | [select] |
| LOKI-MATCH-START-01 | I know how this story opens. | Я знаю, как начинается эта история. | [match_start] |
| LOKI-MATCH-START-02 | We should give the crowd something to remember. | Пусть зрителям будет что вспомнить. | [match_start] |
| LOKI-MATCH-START-03 | Come closer. I have a little wager. | Подойди. У меня к тебе маленькое пари. | [match_start] |
| LOKI-MATCHUP-CHUPACABRA-01 | I wondered what made those tracks. | Я уж гадал, кто оставил эти следы. | [matchup_chupacabra] |
| LOKI-MATCHUP-CHUPACABRA-02 | The woods have taught you well. | Лес тебя многому научил. | [matchup_chupacabra] |
| LOKI-TURN-START-01 | Where shall we begin? | С чего начнём? | [turn_start] |
| LOKI-TURN-START-02 | Allow me one small adjustment. | Позволь кое-что поправить. | [turn_start] |
| LOKI-TURN-START-03 | I have something in mind. | У меня есть одна мысль. | [turn_start] |
| LOKI-ATTACK-01 | You looked away. | Ты отвёл взгляд. | [attack] |
| LOKI-ATTACK-02 | A little closer. | Чуть ближе. | [attack] |
| LOKI-ATTACK-03 | I saved this for you. | Я приберёг это для тебя. | [attack] |
| LOKI-ATTACK-04 | And off we go. | А вот и мы. | [attack] |
| LOKI-DEFEND-01 | You almost had me. | Ты меня чуть не достал. | [defend] |
| LOKI-DEFEND-02 | Try the other hand. | Попробуй другой рукой. | [defend] |
| LOKI-HURT-BIG-01 | Now that was rude. | Вот это было грубо. | [hurt_big] |
| LOKI-HURT-BIG-02 | A fine way to spoil a good coat. | Хороший был плащ. | [hurt_big] |
| LOKI-LOW-HP-01 | I may need a better story. | Пожалуй, нужна сказка получше. | [low_hp] |
| LOKI-LOW-HP-02 | There is time for one more trick. | На один фокус ещё хватит времени. | [low_hp] |
| LOKI-SCHEME-01 | Suppose we change the terms. | Предлагаю сменить условия. | [scheme] |
| LOKI-SCHEME-02 | Watch what happens next. | Смотри, что сейчас будет. | [scheme] |
| LOKI-ENEMY-DOWN-01 | That resolves our little quarrel. | Вот и разрешился наш маленький спор. | [enemy_down] |
| LOKI-ENEMY-DOWN-02 | You gave me quite a chase. | Заставил ты меня побегать. | [enemy_down] |
| LOKI-ABILITY-01 | Keep it. I insist. | Оставь себе. Я настаиваю. | [ability] |
| LOKI-ABILITY-02 | I know exactly whose card that is. | Я точно знаю, чья это карта. | [ability] |
| LOKI-ABILITY-03 | You may find a use for that. | Возможно, это тебе пригодится. | [ability] |
| LOKI-CARD-TRICK-01 | Do open it. It was meant for you. | Открой. Это для тебя. | [card_trick] |
| LOKI-CARD-TRICK-02 | A gift changes hands so easily. | Как легко подарки меняют хозяина. | [card_trick] |
| LOKI-CARD-RECOVERY-01 | I will take that back now. | А теперь я это заберу. | [card_recovery] |
| LOKI-CARD-RECOVERY-02 | It has found its way home. | Вот оно и вернулось домой. | [card_recovery] |
| LOKI-IDLE-01 | Still weighing the offer? | Всё ещё обдумываешь предложение? | [idle] |
| LOKI-IDLE-02 | I can wait a little longer. | Я ещё немного подожду. | [idle] |
| LOKI-IDLE-03 | Shall I tell you a story while we wait? | Рассказать тебе сказку, пока мы ждём? | [idle] |
| LOKI-VICTORY-01 | That went almost exactly to plan. | Всё вышло почти по плану. | [victory] |
| LOKI-VICTORY-02 | Tell them I was here. | Скажи им, что я здесь был. | [victory] |
| LOKI-DEFEAT-01 | You found the seam in that one. | Ты нашёл слабое место. | [defeat] |
| LOKI-DEFEAT-02 | I will remember how you did it. | Я запомню, как у тебя вышло. | [defeat] |
| LOKI-HURT-01 | — | — | [effort] |
| LOKI-HURT-02 | — | — | [effort] |
| LOKI-HURT-03 | — | — | [effort] |
| LOKI-DEATH-01 | — | — | [death effort] |

## 21. Chupacabra — 42 записей (Google Vids / ElevenLabs)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| CHUPACABRA-SELECT-01 | Let me out. | Выпусти меня. | [select] |
| CHUPACABRA-SELECT-02 | I know this scent. | Я знаю этот запах. | [select] |
| CHUPACABRA-MATCH-START-01 | The wind is mine tonight. | Этой ночью ветер мой. | [match_start] |
| CHUPACABRA-MATCH-START-02 | I can hear your steps already. | Я уже слышу твои шаги. | [match_start] |
| CHUPACABRA-MATCH-START-03 | Keep walking. I am close. | Иди дальше. Я рядом. | [match_start] |
| CHUPACABRA-MATCHUP-LOKI-01 | You smell of smoke and snow. | От тебя пахнет дымом и снегом. | [matchup_loki] |
| CHUPACABRA-MATCHUP-LOKI-02 | I heard you move twice. | Я слышал два твоих шага. | [matchup_loki] |
| CHUPACABRA-TURN-START-01 | Across the rocks. | Через камни. | [turn_start] |
| CHUPACABRA-TURN-START-02 | The trail is fresh. | Свежий след. | [turn_start] |
| CHUPACABRA-TURN-START-03 | I know the way around. | Знаю, как обойти. | [turn_start] |
| CHUPACABRA-ATTACK-01 | I have your scent. | Я взял твой след. | [attack] |
| CHUPACABRA-ATTACK-02 | Here, in the dark. | Здесь, в темноте. | [attack] |
| CHUPACABRA-ATTACK-03 | One more step. | Ещё один шаг. | [attack] |
| CHUPACABRA-ATTACK-04 | Too close. | Слишком близко. | [attack] |
| CHUPACABRA-DEFEND-01 | My hide will hold. | Шкура выдержит. | [defend] |
| CHUPACABRA-DEFEND-02 | I saw your shoulder move. | Я видел, как дрогнуло твоё плечо. | [defend] |
| CHUPACABRA-HURT-BIG-01 | I felt that in my teeth. | Аж зубы свело. | [hurt_big] |
| CHUPACABRA-HURT-BIG-02 | That cut deep. | Глубоко задело. | [hurt_big] |
| CHUPACABRA-LOW-HP-01 | My legs can still carry me. | Ноги меня ещё держат. | [low_hp] |
| CHUPACABRA-LOW-HP-02 | I still have my teeth. | Зубы при мне. | [low_hp] |
| CHUPACABRA-SCHEME-01 | Through the gap in the fence. | Через дыру в ограде. | [scheme] |
| CHUPACABRA-SCHEME-02 | I will take the low ground. | Пойду низиной. | [scheme] |
| CHUPACABRA-ENEMY-DOWN-01 | The trail ends here. | Здесь след обрывается. | [enemy_down] |
| CHUPACABRA-ENEMY-DOWN-02 | Everything is quiet again. | Снова тихо. | [enemy_down] |
| CHUPACABRA-ABILITY-01 | I am still hungry. | Я всё ещё голоден. | [ability] |
| CHUPACABRA-ABILITY-02 | One bite only whets the appetite. | От одного укуса только сильнее хочется есть. | [ability] |
| CHUPACABRA-ABILITY-03 | I will follow the scent. | Пойду по запаху. | [ability] |
| CHUPACABRA-CARD-FEEDING-01 | I can stand again. | Я снова на ногах. | [card_feeding] |
| CHUPACABRA-CARD-FEEDING-02 | My strength is coming back. | Ко мне возвращаются силы. | [card_feeding] |
| CHUPACABRA-CARD-TOOTH-TAIL-01 | I can reach that side too. | И с той стороны достану. | [card_tooth_tail] |
| CHUPACABRA-CARD-TOOTH-TAIL-02 | I heard a step behind me. | Я услышал шаг за спиной. | [card_tooth_tail] |
| CHUPACABRA-IDLE-01 | The moon is moving. | Луна уже сдвинулась. | [idle] |
| CHUPACABRA-IDLE-02 | I smell rain. | Пахнет дождём. | [idle] |
| CHUPACABRA-IDLE-03 | A branch just snapped. | Только что хрустнула ветка. | [idle] |
| CHUPACABRA-VICTORY-01 | The night settles at last. | Ночь наконец стихла. | [victory] |
| CHUPACABRA-VICTORY-02 | I can go back to the woods. | Можно вернуться в лес. | [victory] |
| CHUPACABRA-DEFEAT-01 | I need somewhere dark to rest. | Мне нужно тёмное место, чтобы отдохнуть. | [defeat] |
| CHUPACABRA-DEFEAT-02 | The trail is growing cold. | След остывает. | [defeat] |
| CHUPACABRA-HURT-01 | — | — | [effort] |
| CHUPACABRA-HURT-02 | — | — | [effort] |
| CHUPACABRA-HURT-03 | — | — | [effort] |
| CHUPACABRA-DEATH-01 | — | — | [death effort] |

## 22. Blackbeard — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| BLACKBEARD-SELECT-01 | Blackbeard. Tell the crew to make ready. | Чёрная Борода. Передайте команде, что пора готовиться. | [select] |
| BLACKBEARD-SELECT-02 | We'll sail when I give the word. | Отплываем по моему слову. | [select] |
| BLACKBEARD-MATCH-START-01 | Sea Dogs, keep your eyes on the deck. | Морские Псы, смотрите в оба. | [match_start] |
| BLACKBEARD-MATCH-START-02 | The wind's with us. Make it count. | Ветер попутный. Пользуйтесь. | [match_start] |
| BLACKBEARD-MATCH-START-03 | Stand by. I'll choose where we strike. | На местах. Я сам выберу, куда ударить. | [match_start] |
| BLACKBEARD-MATCHUP-PANDORA-01 | Whatever's in your box, keep it off my ship. | Что бы ни было в твоём ларце, держи его подальше от моего корабля. | [matchup_pandora] |
| BLACKBEARD-MATCHUP-PANDORA-02 | Don't open that thing near the powder. | Только не открывай эту штуку рядом с порохом. | [matchup_pandora] |
| BLACKBEARD-TURN-START-01 | Let's see what the tide brought us. | Посмотрим, что принесло приливом. | [turn_start] |
| BLACKBEARD-TURN-START-02 | The crew's waiting on my orders. | Команда ждёт моих приказов. | [turn_start] |
| BLACKBEARD-TURN-START-03 | Check the lines. We're moving. | Проверьте снасти. Снимаемся с места. | [turn_start] |
| BLACKBEARD-ABILITY-01 | A doubloon buys us time. | Дублон купит нам время. | [ability] |
| BLACKBEARD-ABILITY-02 | I can spare a coin for that. | На это я могу потратить монету. | [ability] |
| BLACKBEARD-CARD-REVENGE-01 | The Queen Anne's Revenge sends her regards. | «Месть королевы Анны» передаёт привет. | [card_revenge] |
| BLACKBEARD-CARD-REVENGE-02 | Steady on the guns. Wait for my mark. | К орудиям. Ждите моего знака. | [card_revenge] |
| BLACKBEARD-CARD-RANSOM-01 | You've heard my terms. Make your choice. | Условия ты слышал. Решай. | [card_ransom] |
| BLACKBEARD-CARD-RANSOM-02 | How much is it worth to you? | Сколько ты готов за это заплатить? | [card_ransom] |
| BLACKBEARD-SCHEME-01 | Do it quietly. I want them looking the other way. | Действуйте тихо. Пусть смотрят в другую сторону. | [scheme] |
| BLACKBEARD-SCHEME-02 | Leave that part to the crew. | Это оставьте команде. | [scheme] |
| BLACKBEARD-ATTACK-01 | Fire! | Огонь! | [attack] |
| BLACKBEARD-ATTACK-02 | I have you in my sights. | Ты у меня на прицеле. | [attack] |
| BLACKBEARD-ATTACK-03 | Now, while they're exposed. | Сейчас, пока они открыты. | [attack] |
| BLACKBEARD-ATTACK-04 | Eyes up. Here it comes. | Голову выше. Получай. | [attack] |
| BLACKBEARD-DEFEND-01 | Get behind the rail. | Пригнитесь за фальшбортом. | [defend] |
| BLACKBEARD-DEFEND-02 | Brace yourselves! | Держитесь крепче! | [defend] |
| BLACKBEARD-HURT-01 | That one drew blood. | Этот удар пустил кровь. | [hurt] |
| BLACKBEARD-HURT-02 | You caught me square. | Прямо в цель. | [hurt] |
| BLACKBEARD-HURT-BIG-01 | Keep the guns manned! | Не отходить от орудий! | [hurt_big] |
| BLACKBEARD-LOW-HP-01 | I'll steer her in myself. | Я сам доведу её до берега. | [low_hp] |
| BLACKBEARD-LOW-HP-02 | One hand's enough to keep this wheel steady. | Мне и одной руки хватит, чтобы держать штурвал. | [low_hp] |
| BLACKBEARD-ALLY-DOWN-01 | A Sea Dog down. Nobody leave his post. | Один Морской Пёс пал. Никому не покидать свой пост. | [ally_down] |
| BLACKBEARD-ALLY-DOWN-02 | I saw you go down, lad. I'll remember. | Я видел, как ты пал, парень. Я запомню. | [ally_down] |
| BLACKBEARD-ENEMY-DOWN-01 | That one won't board us again. | Этот больше к нам на борт не полезет. | [enemy_down] |
| BLACKBEARD-IDLE-01 | How long before the tide turns? | Скоро отлив? | [idle] |
| BLACKBEARD-IDLE-02 | Keep the slow matches dry. | Следите, чтобы фитили не отсырели. | [idle] |
| BLACKBEARD-VICTORY-01 | Open the chest. Every hand gets a share. | Откройте сундук. Доля каждому члену команды. | [victory] |
| BLACKBEARD-VICTORY-02 | Bring her about. We've done what we came for. | Разворачивайте корабль. Мы сделали то, за чем пришли. | [victory] |
| BLACKBEARD-DEFEAT-01 | Take the boats. I'll see you off. | По шлюпкам. Я вас провожу. | [defeat] |
| BLACKBEARD-DEFEAT-02 | It's your deck now. Mind how you walk it. | Теперь это твоя палуба. Смотри под ноги. | [defeat] |
| BLACKBEARD-ATTACK-05 | — | — | [effort] |
| BLACKBEARD-HURT-03 | — | — | [effort] |
| BLACKBEARD-HURT-BIG-02 | — | — | [effort] |
| BLACKBEARD-DEATH-01 | — | — | [death effort] |

## 23. Pandora — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| PANDORA-SELECT-01 | Pandora. I'll carry the box myself. | Пандора. Я сама понесу ларец. | [select] |
| PANDORA-SELECT-02 | If you hear a rattle, leave the clasp alone. | Если внутри что-то загремит, не трогай защёлку. | [select] |
| PANDORA-MATCH-START-01 | Little ones, wait till I call you. | Малыши, ждите, пока я вас позову. | [match_start] |
| PANDORA-MATCH-START-02 | There's room to set it down here. | Здесь можно поставить ларец. | [match_start] |
| PANDORA-MATCH-START-03 | I know how easily this lid opens. | Я знаю, как легко открывается эта крышка. | [match_start] |
| PANDORA-MATCHUP-BLACKBEARD-01 | Would you still want the chest if you knew what was in it? | Ты бы всё ещё хотел забрать ларец, если бы знал, что в нём? | [matchup_blackbeard] |
| PANDORA-MATCHUP-BLACKBEARD-02 | You can count your coins. I'll count my chances. | Можешь считать монеты. Я посчитаю свои шансы. | [matchup_blackbeard] |
| PANDORA-TURN-START-01 | Let me see where they went. | Дай посмотреть, куда они ушли. | [turn_start] |
| PANDORA-TURN-START-02 | There's a little time yet. | У нас ещё есть немного времени. | [turn_start] |
| PANDORA-TURN-START-03 | All right. I'll go first. | Хорошо. Я пойду первой. | [turn_start] |
| PANDORA-ABILITY-01 | I've lifted the lid. Stay close. | Я приподняла крышку. Держитесь рядом. | [ability] |
| PANDORA-ABILITY-02 | The clasp is open. Let's see. | Защёлка открыта. Посмотрим. | [ability] |
| PANDORA-CARD-CURIOSITY-01 | Did Hera ever stop at just one question? | Разве Гера когда-нибудь ограничивалась одним вопросом? | [card_curiosity] |
| PANDORA-CARD-CURIOSITY-02 | Now I have to see what happens. | Теперь я должна узнать, что будет дальше. | [card_curiosity] |
| PANDORA-CARD-TROUBLE-01 | Something stirred. I saw it. | Там что-то шевельнулось. Я видела. | [card_trouble] |
| PANDORA-CARD-TROUBLE-02 | I'll look a little closer. | Я посмотрю поближе. | [card_trouble] |
| PANDORA-SCHEME-01 | Stay here. I'll show you when it's ready. | Останьтесь здесь. Я покажу, когда всё будет готово. | [scheme] |
| PANDORA-SCHEME-02 | Let's see if it works from here. | Посмотрим, сработает ли отсюда. | [scheme] |
| PANDORA-ATTACK-01 | You left an opening. | Ты оставил брешь. | [attack] |
| PANDORA-ATTACK-02 | Out of my way! | С дороги! | [attack] |
| PANDORA-ATTACK-03 | You came too close. | Ты подошёл слишком близко. | [attack] |
| PANDORA-ATTACK-04 | Here! | Вот! | [attack] |
| PANDORA-DEFEND-01 | I can hold it shut. | Я удержу крышку. | [defend] |
| PANDORA-DEFEND-02 | Keep your hands back. | Убери руки. | [defend] |
| PANDORA-HURT-01 | My hand slipped. | Рука соскользнула. | [hurt] |
| PANDORA-HURT-02 | Give me a moment. | Дай мне секунду. | [hurt] |
| PANDORA-HURT-BIG-01 | Is the latch still holding? | Защёлка ещё держит? | [hurt_big] |
| PANDORA-LOW-HP-01 | I can still lift it. | Я ещё могу его поднять. | [low_hp] |
| PANDORA-LOW-HP-02 | Stay close. I might need help. | Держитесь рядом. Мне может понадобиться помощь. | [low_hp] |
| PANDORA-ALLY-DOWN-01 | Little one? Can you hear me? | Малыш? Ты меня слышишь? | [ally_down] |
| PANDORA-ALLY-DOWN-02 | I'll remember where you fell. | Я запомню, где ты упал. | [ally_down] |
| PANDORA-ENEMY-DOWN-01 | Let them lie. We can pass now. | Оставь их. Теперь можно пройти. | [enemy_down] |
| PANDORA-IDLE-01 | I thought I heard it move again. | Мне показалось, там снова что-то шевельнулось. | [idle] |
| PANDORA-IDLE-02 | One of these days I'll fix that hinge. | Как-нибудь я починю эту петлю. | [idle] |
| PANDORA-VICTORY-01 | I can close the lid now. | Теперь можно закрыть крышку. | [victory] |
| PANDORA-VICTORY-02 | Come here, little ones. It's over. | Идите ко мне, малыши. Всё кончилось. | [victory] |
| PANDORA-DEFEAT-01 | Please close it before you go. | Пожалуйста, закрой его, прежде чем уйдёшь. | [defeat] |
| PANDORA-DEFEAT-02 | Leave the box here. Let me rest. | Оставь ларец здесь. Дай мне отдохнуть. | [defeat] |
| PANDORA-ATTACK-05 | — | — | [effort] |
| PANDORA-HURT-03 | — | — | [effort] |
| PANDORA-HURT-BIG-02 | — | — | [effort] |
| PANDORA-DEATH-01 | — | — | [death effort] |

## 24. Nikola Tesla — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| NIKOLATESLA-SELECT-01 | Nikola Tesla. The coils are already humming. | Никола Тесла. Катушки уже гудят. | [select] |
| NIKOLATESLA-SELECT-02 | Give me a moment. I am calibrating the current. | Дайте мне секунду. Я настраиваю ток. | [select] |
| NIKOLATESLA-MATCH-START-01 | Let us measure what this field can hold. | Посмотрим, какой заряд выдержит это поле. | [match_start] |
| NIKOLATESLA-MATCH-START-02 | Keep your distance when the voltage climbs. | Держитесь подальше, когда поднимется напряжение. | [match_start] |
| NIKOLATESLA-MATCH-START-03 | Every spark follows a law. I know them all. | Каждая искра подчиняется закону. Я знаю их все. | [match_start] |
| NIKOLATESLA-MATCHUP-GOLDENBAT-01 | An ancient relic against alternating current. How intriguing. | Древняя реликвия против переменного тока. Любопытно. | [matchup_goldenbat] |
| NIKOLATESLA-MATCHUP-GOLDENBAT-02 | Stand still, Golden Bat. I wish to measure your aura. | Стой смирно, Золотая Летучая Мышь. Хочу измерить твоё поле. | [matchup_goldenbat] |
| NIKOLATESLA-TURN-START-01 | The charge is building. | Заряд накапливается. | [turn_start] |
| NIKOLATESLA-TURN-START-02 | Let us test the next circuit. | Проверим следующую цепь. | [turn_start] |
| NIKOLATESLA-TURN-START-03 | My calculations are ready. | Мои расчёты готовы. | [turn_start] |
| NIKOLATESLA-ABILITY-01 | Both coils are singing. Step back. | Обе катушки поют. Отойдите. | [ability] |
| NIKOLATESLA-ABILITY-02 | Discharge complete. Feel the resonance. | Разряд завершён. Почувствуйте резонанс. | [ability] |
| NIKOLATESLA-ABILITY-03 | The potential has reached its peak. | Потенциал достиг предела. | [ability] |
| NIKOLATESLA-CARD-DEATH-RAY-01 | Directing the beam now. | Направляю луч прямо сейчас. | [card_death_ray] |
| NIKOLATESLA-CARD-DEATH-RAY-02 | No shield stops concentrated energy. | Никакой щит не остановит направленный поток. | [card_death_ray] |
| NIKOLATESLA-CARD-ALTERNATING-01 | Feel the alternating current! | Почувствуйте переменный ток! | [card_alternating] |
| NIKOLATESLA-CARD-ALTERNATING-02 | Let the storm break over them. | Пусть над ними разразится гроза. | [card_alternating] |
| NIKOLATESLA-SCHEME-01 | A small adjustment to the apparatus. | Небольшая поправка в аппарате. | [scheme] |
| NIKOLATESLA-SCHEME-02 | Let the field shift in our favor. | Пусть поле сместится в нашу пользу. | [scheme] |
| NIKOLATESLA-ATTACK-01 | Strike the circuit! | Замыкаю цепь! | [attack] |
| NIKOLATESLA-ATTACK-02 | Take the surge! | Примите разряд! | [attack] |
| NIKOLATESLA-ATTACK-03 | Right through the arc! | Прямо сквозь дугу! | [attack] |
| NIKOLATESLA-ATTACK-04 | Precision over brute force. | Точность сильнее грубой силы. | [attack] |
| NIKOLATESLA-DEFEND-01 | The field will deflect it. | Поле отразит удар. | [defend] |
| NIKOLATESLA-DEFEND-02 | Grounded and steady. | Заземлено и надёжно. | [defend] |
| NIKOLATESLA-HURT-01 | Careless! You cracked the casing. | Неосторожно! Ты повредил корпус. | [hurt] |
| NIKOLATESLA-HURT-02 | A minor interference. | Незначительная помеха. | [hurt] |
| NIKOLATESLA-HURT-BIG-01 | The coils are destabilizing! | Катушки теряют устойчивость! | [hurt_big] |
| NIKOLATESLA-LOW-HP-01 | One last surge will be enough. | Одного последнего разряда хватит. | [low_hp] |
| NIKOLATESLA-LOW-HP-02 | My work does not end here. | Моя работа на этом не кончится. | [low_hp] |
| NIKOLATESLA-ENEMY-DOWN-01 | That circuit is closed. | Эта цепь замкнута. | [enemy_down] |
| NIKOLATESLA-ENEMY-DOWN-02 | A predictable outcome. | Предсказуемый исход. | [enemy_down] |
| NIKOLATESLA-IDLE-01 | Every second wastes clean potential. | Каждая секунда тратит чистый потенциал. | [idle] |
| NIKOLATESLA-IDLE-02 | Listen closely. The air is already ionized. | Прислушайтесь. Воздух уже ионизирован. | [idle] |
| NIKOLATESLA-VICTORY-01 | The future belongs to science. | Будущее принадлежит науке. | [victory] |
| NIKOLATESLA-VICTORY-02 | Record the readings. The experiment succeeded. | Запишите показания. Опыт удался. | [victory] |
| NIKOLATESLA-DEFEAT-01 | Shut down the coils before they burn out. | Отключите катушки, пока они не сгорели. | [defeat] |
| NIKOLATESLA-DEFEAT-02 | An error in the formula. I will correct it. | Ошибка в формуле. Я её исправлю. | [defeat] |
| NIKOLATESLA-ATTACK-05 | — | — | [effort] |
| NIKOLATESLA-HURT-03 | — | — | [effort] |
| NIKOLATESLA-HURT-BIG-02 | — | — | [effort] |
| NIKOLATESLA-DEATH-01 | — | — | [death effort] |

## 25. Golden Bat — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| GOLDENBAT-SELECT-01 | Golden Bat. Darkness will not prevail. | Золотая Летучая Мышь. Тьма не восторжествует. | [select] |
| GOLDENBAT-SELECT-02 | Call upon me when hope runs thin. | Призови меня, когда надежда на исходе. | [select] |
| GOLDENBAT-MATCH-START-01 | Ten thousand years of vigilance begin anew. | Десять тысяч лет стражи начинаются вновь. | [match_start] |
| GOLDENBAT-MATCH-START-02 | Stand firm. Justice arrives on golden wings. | Стой твёрдо. Правосудие приходит на золотых крыльях. | [match_start] |
| GOLDENBAT-MATCH-START-03 | No shadow escapes my sight. | Ни одна тень не скроется от моего взора. | [match_start] |
| GOLDENBAT-MATCHUP-NIKOLATESLA-01 | Your lightning is bright, Tesla, yet older forces watch. | Твои молнии ярки, Тесла, но есть силы древнее. | [matchup_nikolatesla] |
| GOLDENBAT-MATCHUP-NIKOLATESLA-02 | Keep your machines aimed well, inventor. | Наводи свои машины точнее, изобретатель. | [matchup_nikolatesla] |
| GOLDENBAT-TURN-START-01 | I remain unmoved. | Я непоколебим. | [turn_start] |
| GOLDENBAT-TURN-START-02 | The moment to strike draws near. | Миг удара близок. | [turn_start] |
| GOLDENBAT-TURN-START-03 | Watch closely from the shadows. | Смотри внимательно из тени. | [turn_start] |
| GOLDENBAT-ABILITY-01 | Stillness sharpens the blow! | Покой делает удар сокрушительным! | [ability] |
| GOLDENBAT-ABILITY-02 | What was lost returns to my hand. | Утраченное возвращается в мою руку. | [ability] |
| GOLDENBAT-ABILITY-03 | Ancient power answers my call. | Древняя мощь откликается на зов. | [ability] |
| GOLDENBAT-CARD-EYEBEAMS-01 | Burn away beneath my gaze! | Сгори под моим взглядом! | [card_eyebeams] |
| GOLDENBAT-CARD-EYEBEAMS-02 | Nothing endures the golden beam! | Ничто не выдержит золотой луч! | [card_eyebeams] |
| GOLDENBAT-CARD-FORTITUDE-01 | Your feebleness amuses me. | Твоя слабость забавляет меня. | [card_fortitude] |
| GOLDENBAT-CARD-FORTITUDE-02 | I arrive precisely when needed. | Я являюсь точно в нужный миг. | [card_fortitude] |
| GOLDENBAT-SCHEME-01 | From the fortress, I prepare the counterblow. | Из крепости я готовлю ответный удар. | [scheme] |
| GOLDENBAT-SCHEME-02 | Patience turns defeat into triumph. | Терпение обращает поражение в триумф. | [scheme] |
| GOLDENBAT-ATTACK-01 | Feel the weight of justice! | Почувствуй тяжесть правосудия! | [attack] |
| GOLDENBAT-ATTACK-02 | A blow to shake the earth! | Удар, сотрясающий землю! | [attack] |
| GOLDENBAT-ATTACK-03 | Strike without hesitation! | Бей без колебаний! | [attack] |
| GOLDENBAT-ATTACK-04 | Now you face my full strength! | Теперь ты встретишь всю мою мощь! | [attack] |
| GOLDENBAT-DEFEND-01 | Strike if you dare. | Бей, если осмелишься. | [defend] |
| GOLDENBAT-DEFEND-02 | My guard does not yield. | Моя защита не дрогнет. | [defend] |
| GOLDENBAT-HURT-01 | A scratch against stone. | Лишь царапина на камне. | [hurt] |
| GOLDENBAT-HURT-02 | You have earned my attention. | Ты заслужил моё внимание. | [hurt] |
| GOLDENBAT-HURT-BIG-01 | A worthy blow at last! | Наконец-то достойный удар! | [hurt_big] |
| GOLDENBAT-LOW-HP-01 | Even cracked gold does not break. | Даже треснувшее золото не сломить. | [low_hp] |
| GOLDENBAT-LOW-HP-02 | The guardian stands until the very end. | Страж стоит до самого конца. | [low_hp] |
| GOLDENBAT-ENEMY-DOWN-01 | Another threat silenced. | Ещё одна угроза умолкла. | [enemy_down] |
| GOLDENBAT-ENEMY-DOWN-02 | Return to the dark where you belong. | Вернись во тьму, где тебе и место. | [enemy_down] |
| GOLDENBAT-IDLE-01 | The night waits for no one. | Ночь никого не ждёт. | [idle] |
| GOLDENBAT-IDLE-02 | Do not mistake my silence for rest. | Не принимай моё молчание за покой. | [idle] |
| GOLDENBAT-VICTORY-01 | Peace returns. My watch continues. | Покой восстановлен. Моя стража продолжается. | [victory] |
| GOLDENBAT-VICTORY-02 | Evil falls before the golden light. | Зло падает пред золотым светом. | [victory] |
| GOLDENBAT-DEFEAT-01 | I return to the tomb until the world calls again. | Я возвращаюсь в гробницу, пока мир снова не позовёт. | [defeat] |
| GOLDENBAT-DEFEAT-02 | This battle is yours. Guard what remains. | Эта битва за тобой. Береги то, что осталось. | [defeat] |
| GOLDENBAT-ATTACK-05 | — | — | [effort] |
| GOLDENBAT-HURT-03 | — | — | [effort] |
| GOLDENBAT-HURT-BIG-02 | — | — | [effort] |
| GOLDENBAT-DEATH-01 | — | — | [death effort] |

## 26. Harry Houdini — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| HARRYHOUDINI-SELECT-01 | Harry Houdini. Watch closely, or you will miss it. | Гарри Гудини. Смотрите в оба, иначе пропустите. | [select] |
| HARRYHOUDINI-SELECT-02 | Lock every chain you brought. It will not hold. | Заприте все цепи, что принесли. Они не удержат. | [select] |
| HARRYHOUDINI-MATCH-START-01 | Bess, check the curtains. The show begins. | Бесс, проверь занавес. Представление начинается. | [match_start] |
| HARRYHOUDINI-MATCH-START-02 | Keep your eyes on my hands. That is my only warning. | Следите за моими руками. Это единственное предупреждение. | [match_start] |
| HARRYHOUDINI-MATCH-START-03 | Every trick is just timing and nerve. | Любой фокус — это лишь расчёт и выдержка. | [match_start] |
| HARRYHOUDINI-MATCHUP-THEGENIE-01 | Real magic, Genie? Let us see how it holds up on stage. | Настоящая магия, Джинн? Посмотрим, как она выдержит сцену. | [matchup_thegenie] |
| HARRYHOUDINI-MATCHUP-THEGENIE-02 | Keep your lamp polished. I prefer my own illusions. | Натри свою лампу. Я предпочитаю собственные иллюзии. | [matchup_thegenie] |
| HARRYHOUDINI-TURN-START-01 | Let us give them a show. | Устроим им представление. | [turn_start] |
| HARRYHOUDINI-TURN-START-02 | Bess, right on cue. | Бесс, точно по сигналу. | [turn_start] |
| HARRYHOUDINI-TURN-START-03 | Now for the clever part. | А теперь самое интересное. | [turn_start] |
| HARRYHOUDINI-ABILITY-01 | Not where you expected, am I? | Не там, где ты ожидал, верно? | [ability] |
| HARRYHOUDINI-ABILITY-02 | One quick slip and I am gone. | Одно ловкое движение — и меня нет. | [ability] |
| HARRYHOUDINI-CARD-REVEAL-01 | And now, the big reveal! | А теперь — главное разоблачение! | [card_reveal] |
| HARRYHOUDINI-CARD-REVEAL-02 | A magician never gives away the trick. | Фокусник никогда не раскрывает секрет. | [card_reveal] |
| HARRYHOUDINI-CARD-ESCAPE-01 | All part of the show! | Всё это часть представления! | [card_escape] |
| HARRYHOUDINI-CARD-ESCAPE-02 | No trap keeps me pinned. | Никакая ловушка меня не удержит. | [card_escape] |
| HARRYHOUDINI-SCHEME-01 | Look over there. Not at me. | Смотрите туда. Не на меня. | [scheme] |
| HARRYHOUDINI-SCHEME-02 | Set the stage before they notice. | Готовьте сцену, пока они не заметили. | [scheme] |
| HARRYHOUDINI-ATTACK-01 | Sleight of hand! | Ловкость рук! | [attack] |
| HARRYHOUDINI-ATTACK-02 | Caught you looking! | Поймал тебя на взгляде! | [attack] |
| HARRYHOUDINI-ATTACK-03 | Right on my mark! | Точно по моему знаку! | [attack] |
| HARRYHOUDINI-ATTACK-04 | For my next trick! | Мой следующий номер! | [attack] |
| HARRYHOUDINI-DEFEND-01 | Smoke and mirrors. | Дым и зеркала. | [defend] |
| HARRYHOUDINI-DEFEND-02 | You swung at an empty coat. | Ты ударил по пустому плащу. | [defend] |
| HARRYHOUDINI-HURT-01 | Careful! That was not in the script. | Осторожно! Этого не было в сценарии. | [hurt] |
| HARRYHOUDINI-HURT-02 | Alright, you got past the guard. | Ладно, ты прошёл сквозь защиту. | [hurt] |
| HARRYHOUDINI-HURT-BIG-01 | That hit harder than a stage lock! | Этот удар потяжелее сценического замка! | [hurt_big] |
| HARRYHOUDINI-LOW-HP-01 | I have escaped worse odds than this. | Я выбирался из переделок и похуже. | [low_hp] |
| HARRYHOUDINI-LOW-HP-02 | Save the applause. I am still standing. | Поберегите аплодисменты. Я ещё на ногах. | [low_hp] |
| HARRYHOUDINI-ALLY-DOWN-01 | Bess! Get clear of the stage! | Бесс! Уходи со сцены! | [ally_down] |
| HARRYHOUDINI-ALLY-DOWN-02 | Leave Bess out of this! Now you answer to me. | Оставь Бесс в покое! Теперь ты ответишь передо мной. | [ally_down] |
| HARRYHOUDINI-ENEMY-DOWN-01 | And for my closing act, they disappear. | А в финальном номере они исчезают. | [enemy_down] |
| HARRYHOUDINI-IDLE-01 | Do not keep the audience waiting. | Не заставляйте публику ждать. | [idle] |
| HARRYHOUDINI-IDLE-02 | The spotlight is getting warm. | Софиты уже нагреваются. | [idle] |
| HARRYHOUDINI-VICTORY-01 | Thank you! Good night, everyone! | Спасибо! Доброй ночи, дамы и господа! | [victory] |
| HARRYHOUDINI-VICTORY-02 | Bess, take a bow. We nailed it. | Бесс, на поклон. Мы справились блестяще. | [victory] |
| HARRYHOUDINI-DEFEAT-01 | Drop the curtain. We will rework the finale. | Опускайте занавес. Переделаем финал. | [defeat] |
| HARRYHOUDINI-DEFEAT-02 | Well played. Even I did not see that coming. | Хорошо сыграно. Даже я этого не предвидел. | [defeat] |
| HARRYHOUDINI-ATTACK-05 | — | — | [effort] |
| HARRYHOUDINI-HURT-03 | — | — | [effort] |
| HARRYHOUDINI-HURT-BIG-02 | — | — | [effort] |
| HARRYHOUDINI-DEATH-01 | — | — | [death effort] |

## 27. The Genie — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| THEGENIE-SELECT-01 | The Genie. State your wish, and accept its price. | Джинн. Назови желание и прими его цену. | [select] |
| THEGENIE-SELECT-02 | Thousands of years in brass, and now I am awake. | Тысячи лет в латуни, и вот я пробудился. | [select] |
| THEGENIE-MATCH-START-01 | Be careful what you ask of boundless power. | Будь осторожен в просьбах к безграничной силе. | [match_start] |
| THEGENIE-MATCH-START-02 | I have toppled sultans for far less than this. | Я свергал султанов и за меньшее. | [match_start] |
| THEGENIE-MATCH-START-03 | The lamp is open. Let the bargain begin. | Лампа открыта. Да начнётся сделка. | [match_start] |
| THEGENIE-MATCHUP-HARRYHOUDINI-01 | Parlor tricks, Houdini? Let me show you real wonder. | Салонные фокусы, Гудини? Позволь показать истинное чудо. | [matchup_harryhoudini] |
| THEGENIE-MATCHUP-HARRYHOUDINI-02 | You escape iron chains. Try escaping a wish. | Ты бежишь от железных цепей. Попробуй сбежать от желания. | [matchup_harryhoudini] |
| THEGENIE-TURN-START-01 | Another turn, another bargain. | Новый ход — новая сделка. | [turn_start] |
| THEGENIE-TURN-START-02 | What shall we spend today? | Чем мы пожертвуем сегодня? | [turn_start] |
| THEGENIE-TURN-START-03 | Speak, and watch the board bend. | Говори, и смотри, как прогибается доска. | [turn_start] |
| THEGENIE-ABILITY-01 | A card spent. An extra deed granted. | Карта уплачена. Лишнее действие даровано. | [ability] |
| THEGENIE-ABILITY-02 | The price is paid. Act again. | Цена уплачена. Действуй снова. | [ability] |
| THEGENIE-ABILITY-03 | Your wish buys another breath of time. | Твоё желание покупает ещё один миг. | [ability] |
| THEGENIE-CARD-WISHES-01 | Three wishes, and none of them gentle. | Три желания, и ни одно не будет мягким. | [card_wishes] |
| THEGENIE-CARD-WISHES-02 | Careful what you wish for. | Бойся своих желаний. | [card_wishes] |
| THEGENIE-CARD-FREED-01 | At last, I am freed! | Наконец-то я свободен! | [card_freed] |
| THEGENIE-CARD-FREED-02 | This is no parlor trick! | Это не салонный фокус! | [card_freed] |
| THEGENIE-SCHEME-01 | Every clause in my contract holds. | Каждая строчка моего договора крепка. | [scheme] |
| THEGENIE-SCHEME-02 | Consider the terms already signed. | Считай, что условия уже подписаны. | [scheme] |
| THEGENIE-ATTACK-01 | I grant you ruin! | Дарую тебе погибель! | [attack] |
| THEGENIE-ATTACK-02 | Feel imprisoned wrath! | Почувствуй гнев узника! | [attack] |
| THEGENIE-ATTACK-03 | Your wish is my command. | Твоё желание — мой закон. | [attack] |
| THEGENIE-ATTACK-04 | Bow before the smoke! | Преклонись перед дымом! | [attack] |
| THEGENIE-DEFEND-01 | Back in the lamp? Never again. | Обратно в лампу? Никогда. | [defend] |
| THEGENIE-DEFEND-02 | Mere mortal steel cannot bind me. | Смертная сталь меня не скуёт. | [defend] |
| THEGENIE-HURT-01 | Bold of you to strike a djinn. | Смело с твоей стороны ударить джинна. | [hurt] |
| THEGENIE-HURT-02 | That stung more than brass. | Это обожгло сильнее латуни. | [hurt] |
| THEGENIE-HURT-BIG-01 | You dare test my patience! | Ты смеешь испытывать моё терпение! | [hurt_big] |
| THEGENIE-LOW-HP-01 | Even fading smoke can still burn. | Даже тающий дым ещё может обжечь. | [low_hp] |
| THEGENIE-LOW-HP-02 | One final wish will settle this. | Одно последнее желание решит всё. | [low_hp] |
| THEGENIE-ENEMY-DOWN-01 | Wished away into dust. | Развеян в прах одним желанием. | [enemy_down] |
| THEGENIE-ENEMY-DOWN-02 | Another reckless master silenced. | Ещё один дерзкий хозяин умолк. | [enemy_down] |
| THEGENIE-IDLE-01 | Eternity is long, yet you make it feel longer. | Вечность длинна, но с тобой она кажется длиннее. | [idle] |
| THEGENIE-IDLE-02 | Make up your mind before the smoke clears. | Решайся, пока не рассеялся дым. | [idle] |
| THEGENIE-VICTORY-01 | No lamp. No master. Only freedom. | Ни лампы. Ни хозяина. Лишь свобода. | [victory] |
| THEGENIE-VICTORY-02 | The bargain is complete, and I keep the prize. | Сделка завершена, и награда остаётся мне. | [victory] |
| THEGENIE-DEFEAT-01 | Drawn back into the brass once more. | Снова затянут обратно в латунь. | [defeat] |
| THEGENIE-DEFEAT-02 | Enjoy your triumph. Another hand will rub the lamp. | Наслаждайся победой. Другая рука ещё потрёт лампу. | [defeat] |
| THEGENIE-ATTACK-05 | — | — | [effort] |
| THEGENIE-HURT-03 | — | — | [effort] |
| THEGENIE-HURT-BIG-02 | — | — | [effort] |
| THEGENIE-DEATH-01 | — | — | [death effort] |

## 28. Sun Wukong — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| SUNWUKONG-SELECT-01 | Sun Wukong! Try keeping up with the Monkey King! | Сунь Укун! Попробуй угнаться за Царём Обезьян! | [select] |
| SUNWUKONG-SELECT-02 | One hero? Please, I brought plenty of myself. | Один герой? Брось, я привёл целую толпу себя. | [select] |
| SUNWUKONG-MATCH-START-01 | Look sharp! Which one of us is the real one? | Смотри в оба! Кто из нас настоящий? | [match_start] |
| SUNWUKONG-MATCH-START-02 | Heaven could not trap me. Think you can? | Небеса не смогли меня поймать. Думаешь, ты сможешь? | [match_start] |
| SUNWUKONG-MATCH-START-03 | Come on! Let us make some noise! | Ну же! Пошумим как следует! | [match_start] |
| SUNWUKONG-MATCHUP-YENNENGA-01 | Careful with those arrows, Princess! I dodge fast. | Осторожнее со стрелами, принцесса! Я быстро уворачиваюсь. | [matchup_yennenga] |
| SUNWUKONG-MATCHUP-YENNENGA-02 | Your archers against my clones? Now that is a party! | Твои лучники против моих клонов? Вот это веселье! | [matchup_yennenga] |
| SUNWUKONG-TURN-START-01 | My turn! Time for trouble! | Мой ход! Время для проказ! | [turn_start] |
| SUNWUKONG-TURN-START-02 | Too slow! Watch this! | Слишком медленно! Смотри сюда! | [turn_start] |
| SUNWUKONG-TURN-START-03 | Who wants to go first? Me, obviously! | Кто пойдёт первым? Конечно я! | [turn_start] |
| SUNWUKONG-ABILITY-01 | One hair, one more me! | Один волосок — и ещё один я! | [ability] |
| SUNWUKONG-ABILITY-02 | Say hello to my twin! | Поздоровайся с моим двойником! | [ability] |
| SUNWUKONG-CARD-STAFF-01 | Taste the iron staff! | Отведай железного посоха! | [card_staff] |
| SUNWUKONG-CARD-STAFF-02 | Ox Form! Stand back! | Форма Быка! Отойди! | [card_staff] |
| SUNWUKONG-CARD-TRICKS-01 | Seventy-two tricks, and you fell for the first! | Семьдесят две уловки, а ты попался на первую! | [card_tricks] |
| SUNWUKONG-CARD-TRICKS-02 | Ha! Missed me by a mile! | Ха! Промахнулся на целую милю! | [card_tricks] |
| SUNWUKONG-SCHEME-01 | Fiery eyes see every trick you hide. | Огненные очи видят каждую твою хитрость. | [scheme] |
| SUNWUKONG-SCHEME-02 | Just a little mischief before the main event. | Маленькая шалость перед главным боем. | [scheme] |
| SUNWUKONG-ATTACK-01 | Over here! | Я здесь! | [attack] |
| SUNWUKONG-ATTACK-02 | Catch this! | Лови! | [attack] |
| SUNWUKONG-ATTACK-03 | Too fast for you! | Слишком быстр для тебя! | [attack] |
| SUNWUKONG-ATTACK-04 | Infinite strikes! | Бесконечный град ударов! | [attack] |
| SUNWUKONG-DEFEND-01 | Golden chain mail! | Золотая кольчуга! | [defend] |
| SUNWUKONG-DEFEND-02 | Tortoise Form! Try harder! | Форма Черепахи! Старайся лучше! | [defend] |
| SUNWUKONG-HURT-01 | Hey! Watch the fur! | Эй! Осторожнее с шерстью! | [hurt] |
| SUNWUKONG-HURT-02 | Ouch! Lucky shot! | Ай! Случайное попадание! | [hurt] |
| SUNWUKONG-HURT-BIG-01 | Whoa! Alright, that one actually stung! | Ого! Ладно, вот это и правда обожгло! | [hurt_big] |
| SUNWUKONG-LOW-HP-01 | Still laughing! Still fighting! | Всё ещё смеюсь! Всё ещё в бою! | [low_hp] |
| SUNWUKONG-LOW-HP-02 | Do not count the Monkey King out yet! | Не списывай Царя Обезьян со счетов! | [low_hp] |
| SUNWUKONG-ALLY-DOWN-01 | Poof! Good thing I have more hairs! | Пуф! Хорошо, что у меня ещё полно волос! | [ally_down] |
| SUNWUKONG-ALLY-DOWN-02 | Wrong monkey! Try hitting the real me! | Не та обезьяна! Попробуй попасть в настоящего! | [ally_down] |
| SUNWUKONG-ENEMY-DOWN-01 | Down they go! Who is next? | Готов! Кто следующий? | [enemy_down] |
| SUNWUKONG-IDLE-01 | Hello? Did you fall asleep over there? | Эй? Ты там уснул, что ли? | [idle] |
| SUNWUKONG-IDLE-02 | Come on, my cloud is getting bored! | Давай же, моему облаку уже скучно! | [idle] |
| SUNWUKONG-VICTORY-01 | Great Sage, Equal of Heaven! Remember the name! | Великий Мудрец, Равный Небу! Запомни это имя! | [victory] |
| SUNWUKONG-VICTORY-02 | Best fight all century! Let us do it again! | Лучший бой за столетие! Повторим как-нибудь! | [victory] |
| SUNWUKONG-DEFEAT-01 | Alright, alright! You got me this time! | Ладно, ладно! В этот раз ты меня сделал! | [defeat] |
| SUNWUKONG-DEFEAT-02 | Back to Flower Fruit Mountain for a nap. | Пора на гору Цветов и Плодов — вздремнуть. | [defeat] |
| SUNWUKONG-ATTACK-05 | — | — | [effort] |
| SUNWUKONG-HURT-03 | — | — | [effort] |
| SUNWUKONG-HURT-BIG-02 | — | — | [effort] |
| SUNWUKONG-DEATH-01 | — | — | [death effort] |

## 29. Dr. Jekyll — 23 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| DRJEKYLL-SELECT-01 | Doctor Henry Jekyll. Let us keep this strictly civilized. | Доктор Генри Джекил. Сохраним это в рамках приличий. | [select] |
| DRJEKYLL-SELECT-02 | I have measured the dose. Control will hold. | Я отмерил дозу. Контроль выдержит. | [select] |
| DRJEKYLL-MATCH-START-01 | A calm hand and a clear mind. That is all I require. | Спокойная рука и ясный ум. Больше мне ничего не нужно. | [match_start] |
| DRJEKYLL-MATCH-START-02 | Stay back if my pulse begins to race. | Держись подальше, если мой пульс участится. | [match_start] |
| DRJEKYLL-MATCHUP-SHERLOCKHOLMES-01 | Holmes? Do not look too closely into my laboratory. | Холмс? Не заглядывайте слишком пристально в мою лабораторию. | [matchup_sherlockholmes] |
| DRJEKYLL-MATCHUP-SHERLOCKHOLMES-02 | Every gentleman has secrets, Mister Holmes. Leave mine alone. | У каждого джентльмена есть тайны, мистер Холмс. Оставьте мои в покое. | [matchup_sherlockholmes] |
| DRJEKYLL-TURN-START-01 | Steady now. Reason still governs. | Спокойно. Разум всё ещё у власти. | [turn_start] |
| DRJEKYLL-ABILITY-01 | The fever passes. I am myself again. | Жар спадает. Я снова стал собой. | [ability] |
| DRJEKYLL-ABILITY-02 | Enough, Hyde. Step back into the dark. | Хватит, Хайд. Отступи обратно во тьму. | [ability] |
| DRJEKYLL-CARD-CALM-01 | Order and precision restore the balance. | Порядок и точность восстанавливают равновесие. | [card_calm] |
| DRJEKYLL-SCHEME-01 | A careful preparation before the storm. | Осторожная подготовка перед бурей. | [scheme] |
| DRJEKYLL-ATTACK-01 | Forgive me, this is necessary. | Простите, но это необходимо. | [attack] |
| DRJEKYLL-ATTACK-02 | I must end this swiftly. | Я должен закончить это быстро. | [attack] |
| DRJEKYLL-DEFEND-01 | Hold your ground! | Удерживай позицию! | [defend] |
| DRJEKYLL-HURT-01 | Careful! You are waking him. | Осторожнее! Ты будишь его. | [hurt] |
| DRJEKYLL-HURT-BIG-01 | No, not now! My grip is slipping! | Нет, только не сейчас! Я теряю хватку! | [hurt_big] |
| DRJEKYLL-LOW-HP-01 | I will not surrender my mind to the end. | Я не отдам свой разум до самого конца. | [low_hp] |
| DRJEKYLL-ENEMY-DOWN-01 | It is done. May you find peace. | Всё кончено. Да обретёшь ты покой. | [enemy_down] |
| DRJEKYLL-IDLE-01 | Time slips away while the serum waits. | Время уходит, пока сыворотка ждёт. | [idle] |
| DRJEKYLL-VICTORY-01 | Science and restraint prevail at last. | Наука и сдержанность наконец восторжествовали. | [victory] |
| DRJEKYLL-DEFEAT-01 | Lock the laboratory door behind me. | Заприте за мной дверь лаборатории. | [defeat] |
| DRJEKYLL-HURT-02 | — | — | [effort] |
| DRJEKYLL-DEATH-01 | — | — | [death effort] |

## 30. Mr. Hyde — 19 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| MRHYDE-TURN-START-01 | My turn! Finally out of the cage! | Мой ход! Наконец-то на воле! | [turn_start] |
| MRHYDE-TURN-START-02 | Jekyll is sleeping. Now we play! | Джекил спит. Теперь поиграем! | [turn_start] |
| MRHYDE-ABILITY-01 | Out of my way, doctor! Hyde is loose! | С дороги, доктор! Хайд вырвался! | [ability] |
| MRHYDE-ABILITY-02 | The chains snap! Let them run! | Цепи лопнули! Пусть бегут! | [ability] |
| MRHYDE-CARD-HYDE-01 | Forever Hyde! No more cages! | Навсегда Хайд! Больше никаких клеток! | [card_hyde] |
| MRHYDE-CARD-HYDE-02 | Pure evil feels so alive! | Чистое зло так опьяняет! | [card_hyde] |
| MRHYDE-SCHEME-01 | No rules! Only blood and ruin! | Никаких правил! Только кровь и хаос! | [scheme] |
| MRHYDE-ATTACK-01 | Break them! | Сломаю тебя! | [attack] |
| MRHYDE-ATTACK-02 | Tear right through! | Разорву на части! | [attack] |
| MRHYDE-DEFEND-01 | Hit harder! I barely felt it! | Бей сильнее! Я едва почувствовал! | [defend] |
| MRHYDE-HURT-01 | Good! Make me angrier! | Хорошо! Разозли меня ещё сильнее! | [hurt] |
| MRHYDE-HURT-BIG-01 | You will pay in bone for that! | Ты заплатишь за это костями! | [hurt_big] |
| MRHYDE-LOW-HP-01 | Even bleeding, I will drag you down! | Даже истекая кровью, я утащу тебя за собой! | [low_hp] |
| MRHYDE-ENEMY-DOWN-01 | Crushed like glass! | Раздавлен, как стекло! | [enemy_down] |
| MRHYDE-IDLE-01 | Move already! I am itching for a fight! | Шевелись же! Руки чешутся подраться! | [idle] |
| MRHYDE-VICTORY-01 | Ha! The doctor stays locked away tonight! | Ха! Сегодня доктор останется под замком! | [victory] |
| MRHYDE-DEFEAT-01 | No! Do not pull me back into the dark! | Нет! Не тащи меня обратно во тьму! | [defeat] |
| MRHYDE-ATTACK-03 | — | — | [effort] |
| MRHYDE-DEATH-01 | — | — | [death effort] |

## 31. Yennenga — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| YENNENGA-SELECT-01 | Yennenga. Archers, form on my flank. | Йенненга. Лучники, строиться на моём фланге. | [select] |
| YENNENGA-SELECT-02 | Where my spear points, the line advances. | Куда указывает моё копьё, туда идёт строй. | [select] |
| YENNENGA-MATCH-START-01 | Keep your quivers full and your eyes sharp. | Держите колчаны полными, а взгляд — острым. | [match_start] |
| YENNENGA-MATCH-START-02 | Hold the high ground. We command this field. | Держите высоту. Это поле принадлежит нам. | [match_start] |
| YENNENGA-MATCH-START-03 | United we strike, united we endure. | Вместе мы бьём, вместе мы выстоим. | [match_start] |
| YENNENGA-MATCHUP-SUNWUKONG-01 | Stop leaping, Monkey King. Stand and face my spear. | Хватит прыгать, Царь Обезьян. Встань перед моим копьём. | [matchup_sunwukong] |
| YENNENGA-MATCHUP-SUNWUKONG-02 | Your clones will fall just as swiftly as the wind. | Твои клоны падут так же быстро, как ветер. | [matchup_sunwukong] |
| YENNENGA-TURN-START-01 | Advance in formation! | Вперёд в строю! | [turn_start] |
| YENNENGA-TURN-START-02 | Archers, ready your strings. | Лучники, натянуть тетиву. | [turn_start] |
| YENNENGA-TURN-START-03 | Press the advantage now. | Развиваем преимущество прямо сейчас. | [turn_start] |
| YENNENGA-ABILITY-01 | Cover the flank! Share the blow! | Прикрыть фланг! Разделить удар! | [ability] |
| YENNENGA-ABILITY-02 | Back in the ranks, archer! | Вернуться в строй, лучник! | [ability] |
| YENNENGA-CARD-VOLLEY-01 | Loose the volley! Darken the sky! | Залп! Закройте небо стрелами! | [card_volley] |
| YENNENGA-CARD-VOLLEY-02 | Rain of arrows! Leave no cover! | Дождь из стрел! Не оставляйте укрытий! | [card_volley] |
| YENNENGA-CARD-CHARGE-01 | Stallion charge! Break their line! | Атака жеребца! Прорвать их строй! | [card_charge] |
| YENNENGA-CARD-CHARGE-02 | Lock shields! Nothing breaks through! | Сомкнуть щиты! Никто не прорвётся! | [card_charge] |
| YENNENGA-SCHEME-01 | Know the terrain, and victory follows. | Знай землю, и победа придёт сама. | [scheme] |
| YENNENGA-SCHEME-02 | Regroup and hunt as one. | Перестроиться и охотиться как одно целое. | [scheme] |
| YENNENGA-ATTACK-01 | Strike true! | Бей точно! | [attack] |
| YENNENGA-ATTACK-02 | Point blank! | В упор! | [attack] |
| YENNENGA-ATTACK-03 | Pin them down! | Прижать к земле! | [attack] |
| YENNENGA-ATTACK-04 | For my people! | За мой народ! | [attack] |
| YENNENGA-DEFEND-01 | Shields up! | Щиты вверх! | [defend] |
| YENNENGA-DEFEND-02 | Hold the wall! | Держать стену! | [defend] |
| YENNENGA-HURT-01 | I have weathered far worse. | Я выдерживала удары и похуже. | [hurt] |
| YENNENGA-HURT-02 | Keep fighting! Do not falter! | Продолжайте бой! Не дрогнуть! | [hurt] |
| YENNENGA-HURT-BIG-01 | Close ranks around me! | Сомкнуть ряды вокруг меня! | [hurt_big] |
| YENNENGA-LOW-HP-01 | A queen does not kneel while she can stand. | Королева не преклонит колена, пока держится на ногах. | [low_hp] |
| YENNENGA-LOW-HP-02 | One spear left is still enough to win. | Одного копья всё ещё хватит для победы. | [low_hp] |
| YENNENGA-ALLY-DOWN-01 | Archer down! Cover that gap! | Лучник пал! Закрыть брешь! | [ally_down] |
| YENNENGA-ALLY-DOWN-02 | We will rally and bring them back to the line. | Мы сплотимся и вернём строй. | [ally_down] |
| YENNENGA-ENEMY-DOWN-01 | The hunt claims another target. | Охота забирает ещё одну цель. | [enemy_down] |
| YENNENGA-IDLE-01 | Hesitation loses the high ground. | Промедление отдаёт высоту. | [idle] |
| YENNENGA-IDLE-02 | Give the order before the wind shifts. | Отдай приказ, пока ветер не сменился. | [idle] |
| YENNENGA-VICTORY-01 | The field is ours! Sound the horn! | Поле наше! Трубите в рог! | [victory] |
| YENNENGA-VICTORY-02 | Well fought, archers. Every arrow found its mark. | Славный бой, лучники. Каждая стрела нашла цель. | [victory] |
| YENNENGA-DEFEAT-01 | Sound the retreat. We live to ride again. | Трубите отход. Мы ещё вернёмся в седло. | [defeat] |
| YENNENGA-DEFEAT-02 | You broke our line today. Respect to a worthy foe. | Сегодня ты прорвал наш строй. Честь достойному врагу. | [defeat] |
| YENNENGA-ATTACK-05 | — | — | [effort] |
| YENNENGA-HURT-03 | — | — | [effort] |
| YENNENGA-HURT-BIG-02 | — | — | [effort] |
| YENNENGA-DEATH-01 | — | — | [death effort] |

## 32. Bloody Mary — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| BLOODYMARY-SELECT-01 | Bloody Mary. Say my name once more. | Кровавая Мэри. Произнеси моё имя ещё раз. | [select] |
| BLOODYMARY-SELECT-02 | Do not look away from the glass. | Не отводи взгляда от стекла. | [select] |
| BLOODYMARY-MATCH-START-01 | Every mirror in this room remembers your face. | Каждое зеркало в этой комнате помнит твоё лицо. | [match_start] |
| BLOODYMARY-MATCH-START-02 | Count to three, and watch the silver crack. | Сосчитай до трёх и смотри, как треснет стекло. | [match_start] |
| BLOODYMARY-MATCH-START-03 | I am closer than I appear. | Я ближе, чем кажется. | [match_start] |
| BLOODYMARY-MATCHUP-ACHILLES-01 | Even a demigod flinches at his own reflection, Achilles. | Даже полубог вздрагивает от своего отражения, Ахиллес. | [matchup_achilles] |
| BLOODYMARY-MATCHUP-ACHILLES-02 | Your bronze shield makes such a lovely mirror. | Твой бронзовый щит — такое чудесное зеркало. | [matchup_achilles] |
| BLOODYMARY-TURN-START-01 | Look behind you. | Оглянись. | [turn_start] |
| BLOODYMARY-TURN-START-02 | The glass grows cold. | Стекло холодеет. | [turn_start] |
| BLOODYMARY-TURN-START-03 | Whisper my name again. | Прошепчи моё имя снова. | [turn_start] |
| BLOODYMARY-ABILITY-01 | Three cards. Three whispers. One more turn. | Три карты. Три шёпота. Ещё один шаг. | [ability] |
| BLOODYMARY-ABILITY-02 | You spoke it three times. Now I strike again. | Ты произнёс это трижды. Теперь я бью снова. | [ability] |
| BLOODYMARY-ABILITY-03 | The mirror grants a third shadow. | Зеркало дарует третью тень. | [ability] |
| BLOODYMARY-CARD-MIRROR-01 | Out of the mirror, right behind you. | Из зеркала — прямо за твоей спиной. | [card_mirror] |
| BLOODYMARY-CARD-MIRROR-02 | Endless glass. Nowhere to hide. | Бесконечное стекло. Некуда скрыться. | [card_mirror] |
| BLOODYMARY-CARD-THREE-01 | Speak three times, and seal your fate. | Произнеси трижды и реши свою судьбу. | [card_three] |
| BLOODYMARY-CARD-THREE-02 | Hear the bloody requiem begin. | Слушай, как начинается кровавый реквием. | [card_three] |
| BLOODYMARY-SCHEME-01 | A trick of the light in the corner of your eye. | Игра света на самом краю твоего зрения. | [scheme] |
| BLOODYMARY-SCHEME-02 | Your memories belong to the glass now. | Твои воспоминания теперь принадлежат стеклу. | [scheme] |
| BLOODYMARY-ATTACK-01 | Broken glass! | Битое стекло! | [attack] |
| BLOODYMARY-ATTACK-02 | Right behind you! | Прямо за спиной! | [attack] |
| BLOODYMARY-ATTACK-03 | Feel my cold hand! | Почувствуй мой холод! | [attack] |
| BLOODYMARY-ATTACK-04 | Look at me! | Посмотри на меня! | [attack] |
| BLOODYMARY-DEFEND-01 | Only a reflection. | Лишь отражение. | [defend] |
| BLOODYMARY-DEFEND-02 | You struck empty glass. | Ты ударил по пустому стеклу. | [defend] |
| BLOODYMARY-HURT-01 | A crack in the silver. | Трещина на серебре. | [hurt] |
| BLOODYMARY-HURT-02 | That sting feels almost warm. | Эта боль кажется почти тёплой. | [hurt] |
| BLOODYMARY-HURT-BIG-01 | Shatter me, and there will only be more! | Разбей меня — и осколков станет только больше! | [hurt_big] |
| BLOODYMARY-LOW-HP-01 | Even a single shard still cuts deep. | Даже один осколок режет глубоко. | [low_hp] |
| BLOODYMARY-LOW-HP-02 | The candle flickers, yet I remain. | Свеча дрожит, но я остаюсь. | [low_hp] |
| BLOODYMARY-ENEMY-DOWN-01 | Pulled inside the glass forever. | Утянутый в зазеркалье навсегда. | [enemy_down] |
| BLOODYMARY-ENEMY-DOWN-02 | One less reflection in the dark. | Одним отражением меньше во тьме. | [enemy_down] |
| BLOODYMARY-IDLE-01 | The candle is burning low. | Свеча догорает. | [idle] |
| BLOODYMARY-IDLE-02 | Keep staring. Something will blink. | Смотри дальше. Что-нибудь моргнёт. | [idle] |
| BLOODYMARY-VICTORY-01 | Every mirror is mine tonight. | Сегодня все зеркала принадлежат мне. | [victory] |
| BLOODYMARY-VICTORY-02 | Sweet dreams. Do not check the glass at dawn. | Сладких снов. Не смотри в зеркало на рассвете. | [victory] |
| BLOODYMARY-DEFEAT-01 | The candle goes out. Back into the silver. | Свеча гаснет. Обратно в серебро. | [defeat] |
| BLOODYMARY-DEFEAT-02 | Break the glass if you wish. I will still wait. | Разбей стекло, если хочешь. Я всё равно буду ждать. | [defeat] |
| BLOODYMARY-ATTACK-05 | — | — | [effort] |
| BLOODYMARY-HURT-03 | — | — | [effort] |
| BLOODYMARY-HURT-BIG-02 | — | — | [effort] |
| BLOODYMARY-DEATH-01 | — | — | [death effort] |

## 33. Achilles — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| ACHILLES-SELECT-01 | Achilles. Point me toward the strongest foe. | Ахиллес. Укажи мне на сильнейшего врага. | [select] |
| ACHILLES-SELECT-02 | Patroclus, arm yourself. Glory waits for no one. | Патрокл, бери оружие. Слава никого не ждёт. | [select] |
| ACHILLES-MATCH-START-01 | Stand at my side, Patroclus. Let them see bronze. | Встань рядом, Патрокл. Пусть увидят нашу бронзу. | [match_start] |
| ACHILLES-MATCH-START-02 | Sing of this clash when the dust settles. | Пусть об этой схватке поют, когда осядет пыль. | [match_start] |
| ACHILLES-MATCH-START-03 | No wall and no shield will turn my spear aside. | Ни одна стена и ни один щит не отведут моё копьё. | [match_start] |
| ACHILLES-MATCHUP-BLOODYMARY-01 | A phantom in glass? Come out and face real steel. | Призрак в стекле? Выйди и встреть настоящую сталь. | [matchup_bloodymary] |
| ACHILLES-MATCHUP-BLOODYMARY-02 | Mirrors shatter before a hero's spear, spirit. | Зеркала рассыпаются перед копьём героя, дух. | [matchup_bloodymary] |
| ACHILLES-TURN-START-01 | Forward! Press the line. | Вперёд! Давим строй. | [turn_start] |
| ACHILLES-TURN-START-02 | Let the clash begin again. | Да начнётся схватка вновь. | [turn_start] |
| ACHILLES-TURN-START-03 | I will not yield a single pace. | Я не уступлю ни шагу. | [turn_start] |
| ACHILLES-ABILITY-01 | For Patroclus! Feel my wrath! | За Патрокла! Почувствуй мой гнев! | [ability] |
| ACHILLES-ABILITY-02 | My fury doubles every blow! | Моя ярость удваивает каждый удар! | [ability] |
| ACHILLES-CARD-HEEL-01 | Aim for my heel, and you invite your doom. | Целься в мою пяту — и накличешь гибель. | [card_heel] |
| ACHILLES-CARD-HEEL-02 | Under my helm burns the storm of war! | Под моим шлемом бушует буря войны! | [card_heel] |
| ACHILLES-CARD-SPEAR-01 | Bronze flies straight and true! | Бронза летит прямо и точно! | [card_spear] |
| ACHILLES-CARD-SPEAR-02 | Brothers in arms, strike as one! | Братья по оружию, бьём как один! | [card_spear] |
| ACHILLES-SCHEME-01 | Test their guard before the fatal thrust. | Испытай их защиту перед смертельным выпадом. | [scheme] |
| ACHILLES-SCHEME-02 | A true warrior reads the field first. | Истинный воин сперва читает поле. | [scheme] |
| ACHILLES-ATTACK-01 | Meet my spear! | Встреть моё копьё! | [attack] |
| ACHILLES-ATTACK-02 | Stand and fight! | Стой и сражайся! | [attack] |
| ACHILLES-ATTACK-03 | Your doom is here! | Твой час пробил! | [attack] |
| ACHILLES-ATTACK-04 | Strike for glory! | Удар во имя славы! | [attack] |
| ACHILLES-DEFEND-01 | Raise the bronze! | Поднять бронзу! | [defend] |
| ACHILLES-DEFEND-02 | Is that all you bring? | И это всё, на что ты способен? | [defend] |
| ACHILLES-HURT-01 | A shallow cut! | Поверхностный порез! | [hurt] |
| ACHILLES-HURT-02 | You dare draw my blood! | Ты смеешь пролить мою кровь! | [hurt] |
| ACHILLES-HURT-BIG-01 | Even wounded, I will not bend! | Даже раненый, я не согнусь! | [hurt_big] |
| ACHILLES-LOW-HP-01 | Fate chose a short life, yet an eternal name! | Судьба дала короткую жизнь, но вечное имя! | [low_hp] |
| ACHILLES-LOW-HP-02 | Come closer! Finish it if you can! | Подойди ближе! Докончи, если сможешь! | [low_hp] |
| ACHILLES-ALLY-DOWN-01 | Patroclus! No! They will pay in blood for this! | Патрокл! Нет! Они заплатят за это кровью! | [ally_down] |
| ACHILLES-ALLY-DOWN-02 | Rest now, my brother. My rage will burn them all! | Покойся, брат. Моя ярость испепелит их всех! | [ally_down] |
| ACHILLES-ENEMY-DOWN-01 | Fall into the dust! | Пади во прах! | [enemy_down] |
| ACHILLES-IDLE-01 | Do not linger while glory calls. | Не медли, пока зовёт слава. | [idle] |
| ACHILLES-IDLE-02 | My spear grows restless. | Моё копьё не терпит покоя. | [idle] |
| ACHILLES-VICTORY-01 | Remember the name of Achilles! | Запомните имя Ахиллеса! | [victory] |
| ACHILLES-VICTORY-02 | No champion on this field could stand before me. | Ни один боец на этом поле не устоял предо мной. | [victory] |
| ACHILLES-DEFEAT-01 | Even the swift-footed must answer fate at last. | Даже быстроногий однажды отвечает судьбе. | [defeat] |
| ACHILLES-DEFEAT-02 | Tell them I fell facing forward. | Скажите им, что я пал лицом к врагу. | [defeat] |
| ACHILLES-ATTACK-05 | — | — | [effort] |
| ACHILLES-HURT-03 | — | — | [effort] |
| ACHILLES-HURT-BIG-02 | — | — | [effort] |
| ACHILLES-DEATH-01 | — | — | [death effort] |

## 34. Beowulf — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| BEOWULF-SELECT-01 | Beowulf. Bring me a foe worthy of a song. | Беовульф. Приведите врага, достойного песни. | [select] |
| BEOWULF-SELECT-02 | Wiglaf, keep your blade close. The hunt begins. | Виглаф, держи клинок наготове. Охота начинается. | [select] |
| BEOWULF-MATCH-START-01 | Let the mead hall hear of what we do today. | Пусть в медовом зале услышат о нашем деле сегодня. | [match_start] |
| BEOWULF-MATCH-START-02 | Wiglaf, hold my flank. I will take the first blow. | Виглаф, держи фланг. Первый удар я приму сам. | [match_start] |
| BEOWULF-MATCH-START-03 | No beast of dark or fen can break my grip. | Ни один зверь тьмы и болот не вырвется из моей хватки. | [match_start] |
| BEOWULF-MATCHUP-LITTLERED-01 | A red cloak in the dark woods? Keep your axe sharp, girl. | Красный плащ в тёмном лесу? Держи топор острым, девочка. | [matchup_littlered] |
| BEOWULF-MATCHUP-LITTLERED-02 | You hunt wolves; I have torn trolls apart with bare hands. | Ты охотишься на волков, а я рвал чудовищ голыми руками. | [matchup_littlered] |
| BEOWULF-TURN-START-01 | Step forward and trade blows. | Выходи вперёд и обменяемся ударами. | [turn_start] |
| BEOWULF-TURN-START-02 | My blood runs warm for battle. | Кровь горяча и просит боя. | [turn_start] |
| BEOWULF-TURN-START-03 | Wiglaf, watch for an opening. | Виглаф, ищи брешь. | [turn_start] |
| BEOWULF-ABILITY-01 | Spend the rage! Break their bones! | Выпусти ярость! Сокруши их! | [ability] |
| BEOWULF-ABILITY-02 | Pain only feeds the fire in my chest! | Боль лишь разжигает огонь в моей груди! | [ability] |
| BEOWULF-CARD-HEIRLOOM-01 | Steel forged for kings! | Сталь, кованная для королей! | [card_heirloom] |
| BEOWULF-CARD-HEIRLOOM-02 | Let the epic poem begin here! | Пусть здесь начнётся героическая песнь! | [card_heirloom] |
| BEOWULF-CARD-GRENDEL-01 | I am the equal of Grendel! | Я равен самому Гренделю! | [card_grendel] |
| BEOWULF-CARD-GRENDEL-02 | Raise the golden horn and drink deep! | Подними золотой рог и выпей до дна! | [card_grendel] |
| BEOWULF-SCHEME-01 | Courage and vigor carry the day. | Отвага и доблесть приносят победу. | [scheme] |
| BEOWULF-SCHEME-02 | Steady your nerve before the clash. | Укрепи дух перед схваткой. | [scheme] |
| BEOWULF-ATTACK-01 | Take the full weight! | Прими всю тяжесть удара! | [attack] |
| BEOWULF-ATTACK-02 | Crash through! | Напролом! | [attack] |
| BEOWULF-ATTACK-03 | No contest! | Без шансов! | [attack] |
| BEOWULF-ATTACK-04 | Feel Northern iron! | Почувствуй северное железо! | [attack] |
| BEOWULF-DEFEND-01 | Strike me! Feed my rage! | Бей! Разбуди мою ярость! | [defend] |
| BEOWULF-DEFEND-02 | I stand like an oak. | Я стою, как дуб. | [defend] |
| BEOWULF-HURT-01 | Good! Now my blood wakes! | Хорошо! Теперь кровь проснулась! | [hurt] |
| BEOWULF-HURT-02 | That only makes me stronger. | От этого я становлюсь лишь сильнее. | [hurt] |
| BEOWULF-HURT-BIG-01 | Ha! A blow fit for a dragon! | Ха! Удар, достойный дракона! | [hurt_big] |
| BEOWULF-LOW-HP-01 | An old king still has one fierce strike left! | У старого короля ещё остался последний могучий удар! | [low_hp] |
| BEOWULF-LOW-HP-02 | Burn bright before the final mound! | Пылай ярко перед последним курганом! | [low_hp] |
| BEOWULF-ALLY-DOWN-01 | Wiglaf! Stand aside, lad! I will finish this! | Виглаф! Отойди, парень! Я сам закончу! | [ally_down] |
| BEOWULF-ALLY-DOWN-02 | My loyal thane has fallen. Now face my fury! | Мой верный тэн пал. Теперь встреть мою ярость! | [ally_down] |
| BEOWULF-ENEMY-DOWN-01 | Another monster laid low. | Ещё одно чудовище повержено. | [enemy_down] |
| BEOWULF-IDLE-01 | The mead grows cold while we wait. | Мёд стынет, пока мы ждём. | [idle] |
| BEOWULF-IDLE-02 | Are we fighting or telling tales? | Мы сражаемся или травим байки? | [idle] |
| BEOWULF-VICTORY-01 | Fill the horns! Tonight the hall sings of us! | Наполните рога! Сегодня зал поёт о нас! | [victory] |
| BEOWULF-VICTORY-02 | A clean fight, and a song worth keeping. | Честный бой и песнь, которую стоит запомнить. | [victory] |
| BEOWULF-DEFEAT-01 | Raise the cairn high by the sea, Wiglaf. | Сложи курган повыше у моря, Виглаф. | [defeat] |
| BEOWULF-DEFEAT-02 | You fought well. Tell the skalds the truth. | Ты сражался достойно. Расскажи скальдам правду. | [defeat] |
| BEOWULF-ATTACK-05 | — | — | [effort] |
| BEOWULF-HURT-03 | — | — | [effort] |
| BEOWULF-HURT-BIG-02 | — | — | [effort] |
| BEOWULF-DEATH-01 | — | — | [death effort] |

## 35. Little Red — 75 записей Ivy (ElevenLabs, 73 `eleven_v4` и 2 `eleven_multilingual_v2`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| LITTLERED-SELECT-01 | Little Red. Keep to the path, and watch the trees. | Красная Шапочка. Держись тропы и следи за деревьями. | [select] |
| LITTLERED-SELECT-02 | My basket is packed, and my blade is ready. | Корзина собрана, а клинок наготове. | [select] |
| LITTLERED-MATCH-START-01 | Huntsman, watch the shadows ahead. | Охотник, присмотри за тенями впереди. | [match_start] |
| LITTLERED-MATCH-START-02 | Grandmother taught me never to walk unarmed. | Бабушка научила меня никогда не ходить безоружной. | [match_start] |
| LITTLERED-MATCH-START-03 | Every mark in this basket has a use. | Каждому знаку в этой корзине найдётся дело. | [match_start] |
| LITTLERED-MATCHUP-BEOWULF-01 | Big sword, loud voice. Let us see if you can catch me, Beowulf. | Большой меч, громкий голос. Посмотрим, догонишь ли ты меня, Беовульф. | [matchup_beowulf] |
| LITTLERED-MATCHUP-BEOWULF-02 | I handle wolves in these woods. A Viking is no different. | Я справляюсь с волками в этом лесу. Викинг ничем не лучше. | [matchup_beowulf] |
| LITTLERED-TURN-START-01 | Stay on the trail. | Держимся тропы. | [turn_start] |
| LITTLERED-TURN-START-02 | Let me check what is on top of the basket. | Проверю, что сверху в корзине. | [turn_start] |
| LITTLERED-TURN-START-03 | Huntsman, move up with me. | Охотник, двигайся со мной. | [turn_start] |
| LITTLERED-ABILITY-01 | The symbol matches! Just what I needed. | Символ совпал! Как раз то, что нужно. | [ability] |
| LITTLERED-ABILITY-02 | Fresh mark in the basket. Watch closely. | Новый знак в корзине. Смотри внимательно. | [ability] |
| LITTLERED-CARD-BASKET-01 | Care to see what is in my basket? | Хочешь узнать, что у меня в корзине? | [card_basket] |
| LITTLERED-CARD-BASKET-02 | Never leave the path! | Никогда не сходи с тропы! | [card_basket] |
| LITTLERED-CARD-EYES-01 | What big eyes you have! | Какие у тебя большие глаза! | [card_eyes] |
| LITTLERED-CARD-EYES-02 | All the better to strike you with! | Чтобы вернее тебя поразить! | [card_eyes] |
| LITTLERED-SCHEME-01 | Into the woods, quiet as moss. | В глубь леса, тише мха. | [scheme] |
| LITTLERED-SCHEME-02 | Once upon a time, the prey fought back. | Однажды добыча дала отпор. | [scheme] |
| LITTLERED-ATTACK-01 | Off the trail! | Прочь с тропы! | [attack] |
| LITTLERED-ATTACK-02 | Got you! | Попался! | [attack] |
| LITTLERED-ATTACK-03 | Right through the brush! | Прямо сквозь чащу! | [attack] |
| LITTLERED-ATTACK-04 | No mercy for wolves! | Волкам пощады нет! | [attack] |
| LITTLERED-DEFEND-01 | The wolf's skin holds! | Волчья шкура выдержит! | [defend] |
| LITTLERED-DEFEND-02 | Too slow to bite! | Слишком медленно для укуса! | [defend] |
| LITTLERED-HURT-01 | Sharp claws! | Острые когти! | [hurt] |
| LITTLERED-HURT-02 | You tore my cloak! | Ты порвал мой плащ! | [hurt] |
| LITTLERED-HURT-BIG-01 | Back off! I am not finished! | Отойди! Я ещё не закончила! | [hurt_big] |
| LITTLERED-LOW-HP-01 | The woods are dark, yet I still know the way home. | Лес тёмен, но я всё ещё знаю дорогу домой. | [low_hp] |
| LITTLERED-LOW-HP-02 | Do not think this tale ends here! | Не думай, что сказка на этом кончится! | [low_hp] |
| LITTLERED-ALLY-DOWN-01 | Huntsman! Stay down, I will take it from here! | Охотник! Не вставай, дальше я сама! | [ally_down] |
| LITTLERED-ALLY-DOWN-02 | You hurt the Huntsman. Now you answer to me! | Ты ранил Охотника. Теперь ответишь передо мной! | [ally_down] |
| LITTLERED-ENEMY-DOWN-01 | Stones in the belly. End of the tale. | Камни в брюхо. Конец сказке. | [enemy_down] |
| LITTLERED-IDLE-01 | Even the wolves move faster than this. | Даже волки двигаются быстрее. | [idle] |
| LITTLERED-IDLE-02 | The trail is getting cold. | Тропа остывает. | [idle] |
| LITTLERED-VICTORY-01 | Safe to Grandmother's house at last. | Наконец-то дорога к бабушке свободна. | [victory] |
| LITTLERED-VICTORY-02 | Next time, pick an easier fairy tale. | В следующий раз выбери сказку попроще. | [victory] |
| LITTLERED-DEFEAT-01 | Lost the trail in the dark. | Потеряла тропу в темноте. | [defeat] |
| LITTLERED-DEFEAT-02 | The woods win tonight. I will be back. | Сегодня лес победил. Я ещё вернусь. | [defeat] |
| LITTLERED-ATTACK-05 | — | — | [effort] |
| LITTLERED-HURT-03 | — | — | [effort] |
| LITTLERED-HURT-BIG-02 | — | — | [effort] |
| LITTLERED-DEATH-01 | — | — | [death effort] |
| LITTLERED-IDLE-03 | Hear that twig snap? | Слышишь, ветка хрустнула? | [hushed, listening] |
| LITTLERED-IDLE-04 | Even the birds went quiet. | Даже птицы притихли. | [low, uneasy] |
| LITTLERED-MOVE-01 | This way. | Сюда. | [quiet, decisive] |
| LITTLERED-MOVE-02 | Over the roots. | Шагай через корни. | [quick, alert] |
| LITTLERED-MOVE-03 | I know a shortcut. | Я знаю короткий путь. | [confident, playful] |
| LITTLERED-LUNGE-01 | Now! | Сейчас! | [sharp, forceful] |
| LITTLERED-LUNGE-02 | — | — | [quick burst of effort] |
| LITTLERED-IMPACT-01 | Right on the mark. | Точно в цель. | [triumphant] |
| LITTLERED-IMPACT-02 | That one landed! | Вот это удар! | [triumphant] |
| LITTLERED-BLOCK-01 | Missed me! | Мимо! | [taunting] |
| LITTLERED-BLOCK-02 | Too late! | Поздно! | [confident, breathless] |
| LITTLERED-HURT-04 | Just a scratch. | Всего лишь царапина. | [through gritted teeth] |
| LITTLERED-HURT-05 | — | — | [quick pained gasp] |
| LITTLERED-HURT-BIG-03 | I can still stand. | Я ещё на ногах. | [strained, breathless] |
| LITTLERED-DEATH-02 | — | — | [single short sharp cry of pain] |
| LITTLERED-DEATH-03 | — | — | [one strained falling cry] |
| LITTLERED-VICTORY-03 | Grandmother, I'm home! | Бабушка, я дома! | [relieved, calls out] |
| LITTLERED-VICTORY-04 | The path is safe again. | Тропа снова безопасна. | [warm, relieved] |
| LITTLERED-DEFEAT-03 | I lost the trail. | Я сбилась с пути. | [tired, disappointed] |
| LITTLERED-ABILITY-03 | A new mark. | Новый знак. | [curious] |
| LITTLERED-ABILITY-04 | Let's see what's inside. | Заглянем внутрь. | [playful, secretive] |
| LITTLERED-CARD-BASKET-03 | A little surprise! | Небольшой сюрприз! | [amused] |
| LITTLERED-CARD-EYES-03 | I see you now. | Теперь я тебя вижу. | [low, certain] |
| LITTLERED-SCHEME-03 | Leave it to me. | Предоставь это мне. | [conspiratorial] |
| LITTLERED-ATTACK-06 | Out of my way! | С дороги! | [shouts] |
| LITTLERED-DEFEND-03 | Not this time! | В этот раз не выйдет! | [firm, defiant] |
| LITTLERED-TURN-START-04 | My turn to lead. | Теперь я веду. | [assured] |
| LITTLERED-MATCH-START-04 | Stay close, it's getting dark. | Держись рядом, уже темнеет. | [low, watchful] |
| LITTLERED-SELECT-03 | Follow me into the woods. | За мной, в лес. | [bright, inviting] |
| LITTLERED-MATCHUP-BEOWULF-03 | Lost in the woods, Beowulf? | Заблудился в лесу, Беовульф? | [teasing] |
| LITTLERED-LOW-HP-03 | Nearly home. Keep going. | Почти дома. Держись. | [breathless, determined] |
| LITTLERED-ALLY-DOWN-03 | Huntsman! Can you hear me? | Охотник! Ты меня слышишь? | [startled, worried] |
| LITTLERED-ENEMY-DOWN-02 | One less shadow. | Одной тенью меньше. | [low, steady] |

## 36. Robin Hood — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| ROBINHOOD-SELECT-01 | Robin Hood! Keep your coin purses close. | Робин Гуд! Держите кошельки поближе. | [select] |
| ROBINHOOD-SELECT-02 | Lads, string your bows. Sherwood calls. | Парни, натягивайте луки. Шервуд зовёт. | [select] |
| ROBINHOOD-MATCH-START-01 | Outlaws, spread through the trees and watch the road! | Разбойники, разойтись по деревьям и следить за дорогой! | [match_start] |
| ROBINHOOD-MATCH-START-02 | Loose the arrow, then slip back into the leaves. | Пусти стрелу и снова скройся в листве. | [match_start] |
| ROBINHOOD-MATCH-START-03 | A nimble step beats heavy armor every time. | Ловкий шаг всегда побеждает тяжёлую броню. | [match_start] |
| ROBINHOOD-MATCHUP-BIGFOOT-01 | Look at the size of those footprints! Stay light on your feet, lads. | Гляньте на размер этих следов! Держитесь налегке, парни. | [matchup_bigfoot] |
| ROBINHOOD-MATCHUP-BIGFOOT-02 | We have outrun the Sheriff; we can outrun a forest giant! | Мы уходили от шерифа — уйдём и от лесного великана! | [matchup_bigfoot] |
| ROBINHOOD-TURN-START-01 | Quick now, while they blink. | Быстро, пока они моргнули. | [turn_start] |
| ROBINHOOD-TURN-START-02 | Outlaws, close the ring! | Разбойники, замыкаем кольцо! | [turn_start] |
| ROBINHOOD-TURN-START-03 | Let us lighten their load. | Облегчим им ношу. | [turn_start] |
| ROBINHOOD-ABILITY-01 | Loose and vanish! Catch me if you can! | Выстрел и отход! Попробуй догони! | [ability] |
| ROBINHOOD-ABILITY-02 | Two steps back into the green! | Два шага назад в зелень! | [ability] |
| ROBINHOOD-CARD-HUNTER-01 | A hunter's eye never misses! | Глаз охотника не промахивается! | [card_hunter] |
| ROBINHOOD-CARD-HUNTER-02 | Right through the bullseye! | Прямо в яблочко! | [card_hunter] |
| ROBINHOOD-CARD-STEAL-01 | Steal from the rich, share with the band! | Отнять у богатых, раздать отряду! | [card_steal] |
| ROBINHOOD-CARD-STEAL-02 | Defenders of Sherwood, hold the road! | Защитники Шервуда, держим дорогу! | [card_steal] |
| ROBINHOOD-SCHEME-01 | A quick detour through the thicket. | Быстрый обход через чащу. | [scheme] |
| ROBINHOOD-SCHEME-02 | Let us set an ambush up ahead. | Устроим засаду впереди. | [scheme] |
| ROBINHOOD-ATTACK-01 | Arrows away! | Стрелы пошли! | [attack] |
| ROBINHOOD-ATTACK-02 | Disarming shot! | Обезоруживающий выстрел! | [attack] |
| ROBINHOOD-ATTACK-03 | Watch your flank! | Береги фланг! | [attack] |
| ROBINHOOD-ATTACK-04 | Ambush! | Засада! | [attack] |
| ROBINHOOD-DEFEND-01 | Missed by a yard! | Мимо на целый ярд! | [defend] |
| ROBINHOOD-DEFEND-02 | Sherwood keeps its own! | Шервуд своих хранит! | [defend] |
| ROBINHOOD-HURT-01 | Barely grazed my sleeve! | Едва задело рукав! | [hurt] |
| ROBINHOOD-HURT-02 | Alright, fair hit! | Ладно, честное попадание! | [hurt] |
| ROBINHOOD-HURT-BIG-01 | Whoa! Time to fall back to the trees! | Ого! Пора отступить к деревьям! | [hurt_big] |
| ROBINHOOD-LOW-HP-01 | One arrow left in the quiver is all I need! | Одной стрелы в колчане мне хватит! | [low_hp] |
| ROBINHOOD-LOW-HP-02 | Still laughing, still standing! | Всё ещё смеюсь, всё ещё держусь! | [low_hp] |
| ROBINHOOD-ALLY-DOWN-01 | One of the lads is down! Cover him! | Один из парней пал! Прикройте его! | [ally_down] |
| ROBINHOOD-ALLY-DOWN-02 | Leave my outlaws alone, you bully! | Оставь моих разбойников в покое! | [ally_down] |
| ROBINHOOD-ENEMY-DOWN-01 | Clean shot! One fewer trouble on the road. | Чистый выстрел! Одной бедой на дороге меньше. | [enemy_down] |
| ROBINHOOD-IDLE-01 | The Sheriff moves quicker than this! | Даже шериф шевелится быстрее! | [idle] |
| ROBINHOOD-IDLE-02 | My bowstring is losing patience. | Моя тетива теряет терпение. | [idle] |
| ROBINHOOD-VICTORY-01 | Drinks are on the Sheriff tonight, lads! | Сегодня угощает шериф, парни! | [victory] |
| ROBINHOOD-VICTORY-02 | Another victory for Sherwood Forest! | Ещё одна победа для Шервудского леса! | [victory] |
| ROBINHOOD-DEFEAT-01 | Scatter into the green, lads! We meet at dawn! | Рассыпайтесь по лесу, парни! Встретимся на рассвете! | [defeat] |
| ROBINHOOD-DEFEAT-02 | Fair fight. Keep your purse safe next time! | Честный бой. В следующий раз береги кошелёк! | [defeat] |
| ROBINHOOD-ATTACK-05 | — | — | [effort] |
| ROBINHOOD-HURT-03 | — | — | [effort] |
| ROBINHOOD-HURT-BIG-02 | — | — | [effort] |
| ROBINHOOD-DEATH-01 | — | — | [death effort] |

## 37. Bruce Lee — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| BRUCELEE-SELECT-01 | Bruce Lee. Empty your mind and watch the stance. | Брюс Ли. Освободи разум и следи за стойкой. | [select] |
| BRUCELEE-SELECT-02 | No wasted motion. Only truth in combat. | Никаких лишних движений. Только правда в бою. | [select] |
| BRUCELEE-MATCH-START-01 | Be like water. Take the shape of the fight. | Будь как вода. Прими форму боя. | [match_start] |
| BRUCELEE-MATCH-START-02 | Do not think. Feel the opening and strike. | Не думай. Почувствуй брешь и бей. | [match_start] |
| BRUCELEE-MATCH-START-03 | Distance, timing, focus. Let us begin. | Дистанция, ритм, сосредоточенность. Начнём. | [match_start] |
| BRUCELEE-MATCHUP-MUHAMMADALI-01 | Fast hands, Ali. Let us test speed against speed. | Быстрые руки, Али. Проверим скорость против скорости. | [matchup_muhammadali] |
| BRUCELEE-MATCHUP-MUHAMMADALI-02 | Show me that footwork, champ. I will match your pace. | Покажи свою работу ног, чемпион. Я не отстану в темпе. | [matchup_muhammadali] |
| BRUCELEE-TURN-START-01 | Stay centered. | Держи центр. | [turn_start] |
| BRUCELEE-TURN-START-02 | Read the rhythm. | Читай ритм. | [turn_start] |
| BRUCELEE-TURN-START-03 | One clean opening. | Одна чистая брешь. | [turn_start] |
| BRUCELEE-ABILITY-01 | Shift the stance. Keep flowing. | Смени стойку. Продолжай течь. | [ability] |
| BRUCELEE-ABILITY-02 | Close the step without warning. | Сократи шаг без предупреждения. | [ability] |
| BRUCELEE-ABILITY-03 | Stillness, then sudden motion. | Покой, а затем резкое движение. | [ability] |
| BRUCELEE-CARD-JKD-01 | Intercepting fist! Break their tempo! | Перехватывающий кулак! Сломай их темп! | [card_jkd] |
| BRUCELEE-CARD-JKD-02 | Jeet Kune Do! No hesitation! | Джит Кун-До! Без колебаний! | [card_jkd] |
| BRUCELEE-CARD-WATER-01 | Be like water, my friend. | Будь как вода, друг мой. | [card_water] |
| BRUCELEE-CARD-WATER-02 | One inch is all the distance I need. | Одного дюйма мне достаточно. | [card_water] |
| BRUCELEE-SCHEME-01 | Bring it on! Show me your guard. | Давай же! Покажи свою защиту. | [scheme] |
| BRUCELEE-SCHEME-02 | Adapt first, then strike. | Сначала приспособься, затем бей. | [scheme] |
| BRUCELEE-ATTACK-01 | Strike! | Удар! | [attack] |
| BRUCELEE-ATTACK-02 | Too open! | Слишком открыт! | [attack] |
| BRUCELEE-ATTACK-03 | Straight lead! | Прямой выпад! | [attack] |
| BRUCELEE-ATTACK-04 | Break the line! | Прорви защиту! | [attack] |
| BRUCELEE-DEFEND-01 | Flow past it. | Пропусти мимо. | [defend] |
| BRUCELEE-DEFEND-02 | Your strike hit empty air. | Твой удар пришёлся в пустоту. | [defend] |
| BRUCELEE-HURT-01 | Good reach. | Хорошая дистанция. | [hurt] |
| BRUCELEE-HURT-02 | A taste of blood sharpens focus. | Вкус крови обостряет внимание. | [hurt] |
| BRUCELEE-HURT-BIG-01 | Strong blow! Now I wake up! | Сильный удар! Вот теперь я проснулся! | [hurt_big] |
| BRUCELEE-LOW-HP-01 | Pain passes. Discipline remains. | Боль проходит. Дисциплина остаётся. | [low_hp] |
| BRUCELEE-LOW-HP-02 | One clean strike decides everything. | Один чистый удар решает всё. | [low_hp] |
| BRUCELEE-ENEMY-DOWN-01 | Balance restored. | Равновесие восстановлено. | [enemy_down] |
| BRUCELEE-ENEMY-DOWN-02 | Respect the form. | Уважай технику. | [enemy_down] |
| BRUCELEE-IDLE-01 | Do not freeze. Keep your weight light. | Не замирай. Держи шаг лёгким. | [idle] |
| BRUCELEE-IDLE-02 | Waiting breaks your own rhythm. | Ожидание ломает твой собственный ритм. | [idle] |
| BRUCELEE-VICTORY-01 | Water can flow, or it can crash. | Вода может течь, а может крушить. | [victory] |
| BRUCELEE-VICTORY-02 | A worthy test of skill. Well fought. | Достойная проверка мастерства. Славный бой. | [victory] |
| BRUCELEE-DEFEAT-01 | Even defeat is a lesson worth studying. | Даже поражение — урок, который стоит изучить. | [defeat] |
| BRUCELEE-DEFEAT-02 | You found the gap. Well earned. | Ты нашёл брешь. Заслуженная победа. | [defeat] |
| BRUCELEE-ATTACK-05 | — | — | [effort] |
| BRUCELEE-HURT-03 | — | — | [effort] |
| BRUCELEE-HURT-BIG-02 | — | — | [effort] |
| BRUCELEE-DEATH-01 | — | — | [death effort] |

## 38. Muhammad Ali — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| MUHAMMADALI-SELECT-01 | Muhammad Ali! The greatest of all time is in the ring! | Мухаммед Али! Величайший всех времён выходит на ринг! | [select] |
| MUHAMMADALI-SELECT-02 | Lace up your gloves! This is going to be fast! | Шнуруй перчатки! Бой будет быстрым! | [select] |
| MUHAMMADALI-MATCH-START-01 | Float like a butterfly, sting like a bee! | Порхай как бабочка, жаль как пчела! | [match_start] |
| MUHAMMADALI-MATCH-START-02 | Your hands cannot hit what your eyes cannot see! | Твои руки не попадут туда, куда не успевают глаза! | [match_start] |
| MUHAMMADALI-MATCH-START-03 | Touch gloves, champ. Let us give them a classic! | Коснёмся перчатками. Устроим настоящий бой! | [match_start] |
| MUHAMMADALI-MATCHUP-BRUCELEE-01 | Hey Bruce! Let us see if Kung Fu keeps up with my jab! | Эй, Брюс! Посмотрим, угонится ли кунг-фу за моим джебом! | [matchup_brucelee] |
| MUHAMMADALI-MATCHUP-BRUCELEE-02 | Fast kicks, little dragon, but nobody out-dances Ali! | Быстрые удары, Маленький Дракон, но Али никто не перетанцует! | [matchup_brucelee] |
| MUHAMMADALI-TURN-START-01 | Ding ding! Round starts now! | Динь-динь! Раунд начался! | [turn_start] |
| MUHAMMADALI-TURN-START-02 | Keep moving! Watch the feet! | Двигайся! Следи за ногами! | [turn_start] |
| MUHAMMADALI-TURN-START-03 | I already know your next move. | Я уже знаю твой следующий шаг. | [turn_start] |
| MUHAMMADALI-ABILITY-01 | Switch the stance! Now feel the sting! | Смена стойки! Теперь почувствуй жало! | [ability] |
| MUHAMMADALI-ABILITY-02 | Back on my toes! Float like a butterfly! | Снова на носках! Порхаю как бабочка! | [ability] |
| MUHAMMADALI-ABILITY-03 | Change the rhythm! Keep them guessing! | Меняем ритм! Пусть гадают! | [ability] |
| MUHAMMADALI-CARD-GREATEST-01 | I am the greatest! | Я — величайший! | [card_greatest] |
| MUHAMMADALI-CARD-GREATEST-02 | Champion of the world, right here! | Чемпион мира — прямо перед тобой! | [card_greatest] |
| MUHAMMADALI-CARD-SHUFFLE-01 | Watch the Ali shuffle! | Смотри на фирменный шаг Али! | [card_shuffle] |
| MUHAMMADALI-CARD-SHUFFLE-02 | Lean on the ropes and wait for the counter! | Уйти к канатам и ждать контратаку! | [card_shuffle] |
| MUHAMMADALI-SCHEME-01 | Answer the bell! I am just warming up! | Звучит гонг! Я только разминаюсь! | [scheme] |
| MUHAMMADALI-SCHEME-02 | Listen to that Louisville lip! | Послушай мой острый язык! | [scheme] |
| MUHAMMADALI-ATTACK-01 | Snap jab! | Резкий джеб! | [attack] |
| MUHAMMADALI-ATTACK-02 | Stick and move! | Удар и уход! | [attack] |
| MUHAMMADALI-ATTACK-03 | Right on the chin! | Точно в подбородок! | [attack] |
| MUHAMMADALI-ATTACK-04 | Too fast for you! | Слишком быстро для тебя! | [attack] |
| MUHAMMADALI-DEFEND-01 | Missed me! | Промах! | [defend] |
| MUHAMMADALI-DEFEND-02 | Rope-a-dope! Punch yourself out! | Уход к канатам! Выдыхайся сам! | [defend] |
| MUHAMMADALI-HURT-01 | Alright, nice shot! | Ладно, неплохой удар! | [hurt] |
| MUHAMMADALI-HURT-02 | Is that all the power you got? | И это вся твоя сила? | [hurt] |
| MUHAMMADALI-HURT-BIG-01 | Whoa! Good punch, but I am still standing! | Ого! Крепкий удар, но я ещё стою! | [hurt_big] |
| MUHAMMADALI-LOW-HP-01 | Championship rounds! This is where legends win! | Чемпионские раунды! Здесь побеждают легенды! | [low_hp] |
| MUHAMMADALI-LOW-HP-02 | I do not go down easy! Come get it! | Я просто так не падаю! Попробуй достань! | [low_hp] |
| MUHAMMADALI-ENEMY-DOWN-01 | Down for the count! | Нокаут! | [enemy_down] |
| MUHAMMADALI-ENEMY-DOWN-02 | That is a knockout! | Вот это нокаут! | [enemy_down] |
| MUHAMMADALI-IDLE-01 | Quit stalling! Throw a punch! | Хватит тянуть! Бей уже! | [idle] |
| MUHAMMADALI-IDLE-02 | Clock is ticking in the ring! | Время в ринге тикает! | [idle] |
| MUHAMMADALI-VICTORY-01 | Still the champion! Told you I was the greatest! | Всё ещё чемпион! Я же говорил, что я величайший! | [victory] |
| MUHAMMADALI-VICTORY-02 | Raise my hand! What a fight! | Поднимайте мою руку! Вот это был бой! | [victory] |
| MUHAMMADALI-DEFEAT-01 | Respect, champ. You took the decision tonight. | Уважение, чемпион. Сегодня победа за тобой. | [defeat] |
| MUHAMMADALI-DEFEAT-02 | Save a spot for the rematch! I will be back! | Готовься к реваншу! Я ещё вернусь! | [defeat] |
| MUHAMMADALI-ATTACK-05 | — | — | [effort] |
| MUHAMMADALI-HURT-03 | — | — | [effort] |
| MUHAMMADALI-HURT-BIG-02 | — | — | [effort] |
| MUHAMMADALI-DEATH-01 | — | — | [death effort] |

## 39. Sherlock Holmes — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| SHERLOCKHOLMES-SELECT-01 | Sherlock Holmes. The facts are already speaking. | Шерлок Холмс. Факты уже говорят сами за себя. | [select] |
| SHERLOCKHOLMES-SELECT-02 | Come, Watson. A curious puzzle awaits us. | Идём, Ватсон. Нас ждёт любопытная загадка. | [select] |
| SHERLOCKHOLMES-MATCH-START-01 | Observe carefully, Watson. Every gesture reveals a motive. | Наблюдайте внимательно, Ватсон. Каждый жест выдаёт мотив. | [match_start] |
| SHERLOCKHOLMES-MATCH-START-02 | Eliminate the impossible, and the answer stands plain. | Отбросьте невозможное — и ответ станет очевиден. | [match_start] |
| SHERLOCKHOLMES-MATCH-START-03 | The board is set. Let us examine the evidence. | Доска готова. Изучим улики. | [match_start] |
| SHERLOCKHOLMES-MATCHUP-DRJEKYLL-01 | Doctor Jekyll. Your pulse betrays a second tenant. | Доктор Джекил. Ваш пульс выдаёт второго жильца. | [matchup_drjekyll] |
| SHERLOCKHOLMES-MATCHUP-DRJEKYLL-02 | A strange case indeed, Doctor. Let us conclude it tonight. | Поистине странная история, доктор. Завершим её сегодня. | [matchup_drjekyll] |
| SHERLOCKHOLMES-TURN-START-01 | Now let us trace the next clue. | Теперь проследим следующую улику. | [turn_start] |
| SHERLOCKHOLMES-TURN-START-02 | Watson, stay sharp. | Ватсон, будьте начеку. | [turn_start] |
| SHERLOCKHOLMES-TURN-START-03 | Every piece falls neatly into place. | Каждая деталь встаёт на своё место. | [turn_start] |
| SHERLOCKHOLMES-ABILITY-01 | You cannot cancel plain fact. | Очевидный факт отменить нельзя. | [ability] |
| SHERLOCKHOLMES-ABILITY-02 | My deduction holds firm. | Мой вывод непоколебим. | [ability] |
| SHERLOCKHOLMES-CARD-GAME-01 | The game is afoot! | Игра началась! | [card_game] |
| SHERLOCKHOLMES-CARD-GAME-02 | Eliminate the impossible! | Отбросьте невозможное! | [card_game] |
| SHERLOCKHOLMES-CARD-DEDUCE-01 | Elementary. I predicted that play. | Элементарно. Я предвидел этот ход. | [card_deduce] |
| SHERLOCKHOLMES-CARD-DEDUCE-02 | Suspicion confirmed beyond doubt. | Подозрение подтвердилось вне всяких сомнений. | [card_deduce] |
| SHERLOCKHOLMES-SCHEME-01 | Study their methods closely. | Изучите их методы внимательнее. | [scheme] |
| SHERLOCKHOLMES-SCHEME-02 | A small disguise changes the entire case. | Небольшая маскировка меняет всё дело. | [scheme] |
| SHERLOCKHOLMES-ATTACK-01 | Counterpunch! | Контрудар! | [attack] |
| SHERLOCKHOLMES-ATTACK-02 | Your flaw is exposed! | Ваш просчёт раскрыт! | [attack] |
| SHERLOCKHOLMES-ATTACK-03 | Precisely as calculated. | Точно по расчёту. | [attack] |
| SHERLOCKHOLMES-ATTACK-04 | Checkmate in three. | Мат в три хода. | [attack] |
| SHERLOCKHOLMES-DEFEND-01 | Anticipated two turns ago. | Предвидел ещё два хода назад. | [defend] |
| SHERLOCKHOLMES-DEFEND-02 | A clumsy feint. | Неуклюжая уловка. | [defend] |
| SHERLOCKHOLMES-HURT-01 | An unexpected variable. | Непредвиденная переменная. | [hurt] |
| SHERLOCKHOLMES-HURT-02 | Careless of me to overlook that. | Неосторожно с моей стороны было упустить это. | [hurt] |
| SHERLOCKHOLMES-HURT-BIG-01 | Admirable timing, I confess! | Признаю, удар выверен блестяще! | [hurt_big] |
| SHERLOCKHOLMES-LOW-HP-01 | The margin narrows, yet the logic holds. | Запас тает, но логика всё ещё верна. | [low_hp] |
| SHERLOCKHOLMES-LOW-HP-02 | One decisive proof remains. | Осталось одно решающее доказательство. | [low_hp] |
| SHERLOCKHOLMES-ALLY-DOWN-01 | Watson! Hold on, old friend! | Ватсон! Держитесь, старый друг! | [ally_down] |
| SHERLOCKHOLMES-ALLY-DOWN-02 | Harming Doctor Watson was a grave miscalculation. | Ударить доктора Ватсона было роковым просчётом. | [ally_down] |
| SHERLOCKHOLMES-ENEMY-DOWN-01 | Another loose end neatly tied. | Ещё одна ниточка аккуратно завязана. | [enemy_down] |
| SHERLOCKHOLMES-IDLE-01 | Data, data, data! Make your move. | Факты, факты, факты! Делайте ход. | [idle] |
| SHERLOCKHOLMES-IDLE-02 | Silence rarely improves a poor strategy. | Молчание редко спасает слабую стратегию. | [idle] |
| SHERLOCKHOLMES-VICTORY-01 | Case closed. Shall we return to Baker Street, Watson? | Дело закрыто. Вернёмся на Бейкер-стрит, Ватсон? | [victory] |
| SHERLOCKHOLMES-VICTORY-02 | A most instructive problem, neatly solved. | Весьма поучительная задача, решена чисто. | [victory] |
| SHERLOCKHOLMES-DEFEAT-01 | A rare oversight. I must revise my notes. | Редкий просчёт. Придётся пересмотреть записи. | [defeat] |
| SHERLOCKHOLMES-DEFEAT-02 | Bravo. You outmaneuvered me fairly. | Браво. Вы переиграли меня честно. | [defeat] |
| SHERLOCKHOLMES-ATTACK-05 | — | — | [effort] |
| SHERLOCKHOLMES-HURT-03 | — | — | [effort] |
| SHERLOCKHOLMES-HURT-BIG-02 | — | — | [effort] |
| SHERLOCKHOLMES-DEATH-01 | — | — | [death effort] |

## 40. Sinbad — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| SINBAD-SELECT-01 | Sinbad! Fair winds and open seas await us! | Синдбад! Попутный ветер и открытое море ждут нас! | [select] |
| SINBAD-SELECT-02 | Pack the compass, Porter. A new voyage begins. | Собирай компас, Носильщик. Начинается новое плавание. | [select] |
| SINBAD-MATCH-START-01 | Stay close, Porter! We have survived far worse storms. | Держись рядом, Носильщик! Мы переживали бури и пострашнее. | [match_start] |
| SINBAD-MATCH-START-02 | Every mile we sail makes our stride swifter. | Каждая пройденная миля делает наш шаг быстрее. | [match_start] |
| SINBAD-MATCH-START-03 | Trust the wind and keep your blade ready! | Доверься ветру и держи саблю наготове! | [match_start] |
| SINBAD-MATCHUP-MEDUSA-01 | Serpents and stone? I have sailed past stranger islands, Medusa. | Змеи и камень? Я проходил и более странные острова, Медуза. | [matchup_medusa] |
| SINBAD-MATCHUP-MEDUSA-02 | Keep your eyes on the horizon, Porter, not on her gaze! | Смотри на горизонт, Носильщик, а не в её глаза! | [matchup_medusa] |
| SINBAD-TURN-START-01 | Catch the breeze! | Лови ветер! | [turn_start] |
| SINBAD-TURN-START-02 | Chart the next course. | Проложим следующий курс. | [turn_start] |
| SINBAD-TURN-START-03 | Onward, Porter! | Вперёд, Носильщик! | [turn_start] |
| SINBAD-ABILITY-01 | Our voyages carry us faster now! | Наши плавания несут нас быстрее! | [ability] |
| SINBAD-ABILITY-02 | The sea wind speeds every step! | Морской ветер ускоряет каждый шаг! | [ability] |
| SINBAD-CARD-VOYAGE-01 | Another voyage added to the tale! | Ещё одно плавание в нашу повесть! | [card_voyage] |
| SINBAD-CARD-VOYAGE-02 | Remember the whale island! Strike hard! | Помни остров-кит! Бей крепко! | [card_voyage] |
| SINBAD-CARD-FORTUNE-01 | Riches beyond compare! | Сокровища, каких не видел свет! | [card_fortune] |
| SINBAD-CARD-FORTUNE-02 | By fortune and fate, we press on! | Волей судьбы и удачи — вперёд! | [card_fortune] |
| SINBAD-SCHEME-01 | A sailor always keeps a spare map. | У моряка всегда припасена запасная карта. | [scheme] |
| SINBAD-SCHEME-02 | Read the tide before you leap. | Прочти прилив перед прыжком. | [scheme] |
| SINBAD-ATTACK-01 | Raise the blade! | Поднять клинок! | [attack] |
| SINBAD-ATTACK-02 | Through toil and danger! | Сквозь труд и опасность! | [attack] |
| SINBAD-ATTACK-03 | Strike with the gale! | Удар с порывом ветра! | [attack] |
| SINBAD-ATTACK-04 | For adventure! | За приключение! | [attack] |
| SINBAD-DEFEND-01 | Leap away! | Отскок! | [defend] |
| SINBAD-DEFEND-02 | Ride out the squall! | Переждём шквал! | [defend] |
| SINBAD-HURT-01 | Just salt spray! | Всего лишь морские брызги! | [hurt] |
| SINBAD-HURT-02 | That cut deep, I admit! | Глубокий порез, признаю! | [hurt] |
| SINBAD-HURT-BIG-01 | Steady the deck! We are still afloat! | Держите палубу! Мы ещё на плаву! | [hurt_big] |
| SINBAD-LOW-HP-01 | I have escaped roc birds and giants; I will survive this! | Я уходил от птицы Рух и великанов — переживу и это! | [low_hp] |
| SINBAD-LOW-HP-02 | One good wind brings us home! | Один попутный ветер приведёт нас домой! | [low_hp] |
| SINBAD-ALLY-DOWN-01 | Porter! Get to cover, my friend! | Носильщик! В укрытие, друг мой! | [ally_down] |
| SINBAD-ALLY-DOWN-02 | Leave the Porter be! Face my steel instead! | Оставь Носильщика в покое! Встреть мою сталь! | [ally_down] |
| SINBAD-ENEMY-DOWN-01 | One more tale to tell in Baghdad! | Ещё одна история для Багдада! | [enemy_down] |
| SINBAD-IDLE-01 | Even calm seas stir eventually. | Даже штиль однажды сменяется ветром. | [idle] |
| SINBAD-IDLE-02 | Do not let the tide slip past us. | Не дай приливу уйти мимо нас. | [idle] |
| SINBAD-VICTORY-01 | Home to Baghdad with treasure and a grand tale! | Домой в Багдад с сокровищами и славной историей! | [victory] |
| SINBAD-VICTORY-02 | Well sailed, Porter! What a voyage! | Славное плавание, Носильщик! Вот это был путь! | [victory] |
| SINBAD-DEFEAT-01 | Shipwrecked once more. Yet the sea gives another shore. | Снова кораблекрушение. Но море подарит другой берег. | [defeat] |
| SINBAD-DEFEAT-02 | Well fought. May fair winds carry you onward. | Славный бой. Пусть попутный ветер несёт тебя дальше. | [defeat] |
| SINBAD-ATTACK-05 | — | — | [effort] |
| SINBAD-HURT-03 | — | — | [effort] |
| SINBAD-HURT-BIG-02 | — | — | [effort] |
| SINBAD-DEATH-01 | — | — | [death effort] |

## 41. Alice — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| ALICE-SELECT-01 | Alice. I have fought stranger things than this. | Алиса. Мне приходилось сражаться и с более странными тварями. | [select] |
| ALICE-SELECT-02 | Big or small, I always keep my edge. | Большая или маленькая, я всегда держу клинок наготове. | [select] |
| ALICE-MATCH-START-01 | Come along, my beast. Let us see what waits ahead. | Пойдём, мой зверь. Посмотрим, что ждёт впереди. | [match_start] |
| ALICE-MATCH-START-02 | Mind the looking glass. Nothing here stays the same. | Осторожнее с Зазеркальем. Здесь ничто не остаётся прежним. | [match_start] |
| ALICE-MATCH-START-03 | Every rule breaks once you step through the door. | Любые правила рушатся, стоит лишь шагнуть за дверь. | [match_start] |
| ALICE-MATCHUP-BIGFOOT-01 | A giant in the woods? I can grow to match you. | Великан в лесу? Я могу вырасти тебе под стать. | [matchup_bigfoot] |
| ALICE-MATCHUP-BIGFOOT-02 | Heavy footsteps make an awfully loud trail. | Тяжёлые шаги оставляют слишком громкий след. | [matchup_bigfoot] |
| ALICE-TURN-START-01 | Time to decide what size suits this turn. | Пора решить, какой размер подойдёт для этого хода. | [turn_start] |
| ALICE-TURN-START-02 | Curiosity first, then the blade. | Сначала любопытство, а затем клинок. | [turn_start] |
| ALICE-TURN-START-03 | We are already late. Move swiftly. | Мы уже опаздываем. Действуем быстро. | [turn_start] |
| ALICE-ABILITY-01 | A slight change in stature changes everything. | Небольшая смена роста меняет всё. | [ability] |
| ALICE-ABILITY-02 | Too tall for caution, or too small to catch. | Слишком велика для осторожности — или слишком мала, чтобы поймать. | [ability] |
| ALICE-CARD-MUSHROOM-01 | One side makes me tower. The other slips away. | Одна сторона возносит меня. Другая позволяет ускользнуть. | [card_mushroom] |
| ALICE-CARD-MUSHROOM-02 | Drink up, and watch the board shrink beneath me. | Выпей до дна — и смотри, как поле сжимается подо мной. | [card_mushroom] |
| ALICE-CARD-VORPAL-01 | One, two, and straight through with the blade! | Раз, два — и насквозь острым клинком! | [card_vorpal] |
| ALICE-CARD-VORPAL-02 | Let the sharp steel settle this nonsense. | Пусть острая сталь покончит с этой чепухой. | [card_vorpal] |
| ALICE-SCHEME-01 | A small sip now saves trouble later. | Маленький глоток сейчас избавит от бед потом. | [scheme] |
| ALICE-SCHEME-02 | Wonderland taught me to plan two steps sideways. | Страна Чудес научила меня планировать на два шага вбок. | [scheme] |
| ALICE-ATTACK-01 | Off with your guard! | Долой твою защиту! | [attack] |
| ALICE-ATTACK-02 | Hold still while I swing. | Стой смирно, пока я бью. | [attack] |
| ALICE-ATTACK-03 | Right through the center! | Прямо по центру! | [attack] |
| ALICE-ATTACK-04 | Let us see how you handle this! | Посмотрим, как ты с этим справишься! | [attack] |
| ALICE-DEFEND-01 | Not so fast. Watch the glass! | Не так быстро. Берегись стекла! | [defend] |
| ALICE-DEFEND-02 | Missed me by an inch. | Промахнулся на дюйм. | [defend] |
| ALICE-HURT-01 | That was remarkably rude. | Это было на редкость грубо. | [hurt] |
| ALICE-HURT-02 | You actually caught my sleeve. | Ты и впрямь задел мой рукав. | [hurt] |
| ALICE-HURT-BIG-01 | Steady now. Do not lose your footing! | Спокойно. Не теряй равновесия! | [hurt_big] |
| ALICE-LOW-HP-01 | Smaller target, sharper resolve. | Меньше мишень — острее решимость. | [low_hp] |
| ALICE-LOW-HP-02 | I have survived far worse tea parties. | Я переживала чаепития и похуже. | [low_hp] |
| ALICE-ALLY-DOWN-01 | My poor beast. You will pay for that. | Мой бедный зверь. Ты за это заплатишь. | [ally_down] |
| ALICE-ALLY-DOWN-02 | Now it is just me and my blade. | Теперь здесь только я и мой клинок. | [ally_down] |
| ALICE-ENEMY-DOWN-01 | Back into the storybook with you. | Отправляйся обратно на страницы сказки. | [enemy_down] |
| ALICE-IDLE-01 | Is it always this quiet before the madness starts? | Всегда ли так тихо перед началом безумия? | [idle] |
| ALICE-IDLE-02 | I could swear that corner moved a moment ago. | Клянусь, этот угол только что сдвинулся. | [idle] |
| ALICE-VICTORY-01 | What a splendid day to win. | Какой чудесный день для победы. | [victory] |
| ALICE-VICTORY-02 | Home in time for tea, and not a scratch wasted. | Домой как раз к чаю, и ни одной лишней царапины. | [victory] |
| ALICE-DEFEAT-01 | I suppose it is time to wake up now. | Полагаю, пришло время проснуться. | [defeat] |
| ALICE-DEFEAT-02 | Next time, I am bringing a sharper blade. | В следующий раз я возьму клинок поострее. | [defeat] |
| ALICE-ATTACK-05 | — | — | [effort] |
| ALICE-HURT-03 | — | — | [effort] |
| ALICE-HURT-BIG-02 | — | — | [effort] |
| ALICE-DEATH-01 | — | — | [death effort] |

## 42. Bigfoot — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| BIGFOOT-SELECT-01 | Bigfoot. You only see me when I let you. | Бигфут. Ты видишь меня лишь тогда, когда я сам позволяю. | [select] |
| BIGFOOT-SELECT-02 | The deep woods belong to me. | Глухие леса принадлежат мне. | [select] |
| BIGFOOT-MATCH-START-01 | Stay close, little friend. Hunters are near. | Держись рядом, маленький друг. Охотники близко. | [match_start] |
| BIGFOOT-MATCH-START-02 | Keep off the trail if you know what is good for you. | Сверни с тропы, если дорожишь собой. | [match_start] |
| BIGFOOT-MATCH-START-03 | Every pine and stone here knows my steps. | Каждая сосна и каждый камень здесь знают мою поступь. | [match_start] |
| BIGFOOT-MATCHUP-ALICE-01 | Lost in the woods, little sword girl? | Заблудилась в лесу, девчонка с мечом? | [matchup_alice] |
| BIGFOOT-MATCHUP-ALICE-02 | No potion makes you taller than these trees. | Ни одно зелье не сделает тебя выше этих деревьев. | [matchup_alice] |
| BIGFOOT-TURN-START-01 | Quiet now. Let the forest breathe. | Тише. Дай лесу вздохнуть. | [turn_start] |
| BIGFOOT-TURN-START-02 | Fresh tracks across the clearing. | Свежие следы через поляну. | [turn_start] |
| BIGFOOT-TURN-START-03 | Time to shake the branches. | Пора потрясти ветви. | [turn_start] |
| BIGFOOT-ABILITY-01 | Alone in the clearing, I gather my strength. | Один на поляне, я коплю силы. | [ability] |
| BIGFOOT-ABILITY-02 | No eyes on me. Just the wind and the pines. | Ничьих глаз вокруг. Только ветер и сосны. | [ability] |
| BIGFOOT-CARD-LARGER-01 | Still think I am just a rumor? | Всё ещё думаешь, что я лишь байка? | [card_larger] |
| BIGFOOT-CARD-LARGER-02 | Hit them hard enough to shake the valley! | Ударь так, чтобы вся долина содрогнулась! | [card_larger] |
| BIGFOOT-CARD-CRASH-01 | Out of my path! | Прочь с моей дороги! | [card_crash] |
| BIGFOOT-CARD-CRASH-02 | Nothing stops a charge through the timber! | Ничто не остановит прорыв сквозь чащу! | [card_crash] |
| BIGFOOT-SCHEME-01 | Watch the brush. Trouble moves fast. | Смотри на кусты. Беда движется быстро. | [scheme] |
| BIGFOOT-SCHEME-02 | Slip back into the mist before they blink. | Скройся в тумане, пока они не моргнули. | [scheme] |
| BIGFOOT-ATTACK-01 | Feel the weight of the woods! | Почувствуй тяжесть леса! | [attack] |
| BIGFOOT-ATTACK-02 | Right into the dirt! | Прямо в землю! | [attack] |
| BIGFOOT-ATTACK-03 | You wandered too close! | Ты забрёл слишком близко! | [attack] |
| BIGFOOT-ATTACK-04 | Take this! | Получай! | [attack] |
| BIGFOOT-DEFEND-01 | Just shadows and mist. | Лишь тени и туман. | [defend] |
| BIGFOOT-DEFEND-02 | You swung at empty air. | Ты ударил по пустому воздуху. | [defend] |
| BIGFOOT-HURT-01 | That stung more than I expected. | Это ужалило сильнее, чем я ждал. | [hurt] |
| BIGFOOT-HURT-02 | Lucky swing. Try that again. | Удачный замах. Попробуй ещё раз. | [hurt] |
| BIGFOOT-HURT-BIG-01 | That shook my ribs! | Аж рёбра зазвенели! | [hurt_big] |
| BIGFOOT-LOW-HP-01 | Cornered beasts hit the hardest. | Загнанный зверь бьёт сильнее всех. | [low_hp] |
| BIGFOOT-LOW-HP-02 | I am not leaving these woods today. | Я сегодня из этого леса не уйду. | [low_hp] |
| BIGFOOT-ALLY-DOWN-01 | Run back to the ridge, little buddy. I have them. | Беги к хребту, малыш. Я ими займусь. | [ally_down] |
| BIGFOOT-ALLY-DOWN-02 | You should not have touched my friend. | Зря ты тронул моего друга. | [ally_down] |
| BIGFOOT-ENEMY-DOWN-01 | Leave only footprints. And not yours. | Оставляй лишь следы. И точно не свои. | [enemy_down] |
| BIGFOOT-IDLE-01 | Funny how loud strangers get when they think they are alone. | Забавно, как шумят чужаки, когда думают, что одни. | [idle] |
| BIGFOOT-IDLE-02 | The fog is rolling in nice and thick. | Туман ложится густо и славно. | [idle] |
| BIGFOOT-VICTORY-01 | Back into the trees. Nobody will believe them anyway. | Назад в чащу. Им всё равно никто не поверит. | [victory] |
| BIGFOOT-VICTORY-02 | The forest is quiet again. Just how I like it. | В лесу снова тихо. Именно так, как я люблю. | [victory] |
| BIGFOOT-DEFEAT-01 | Time to vanish into the mist. | Пора раствориться в тумане. | [defeat] |
| BIGFOOT-DEFEAT-02 | Next time, I stay deeper in the hills. | В следующий раз уйду глубже в холмы. | [defeat] |
| BIGFOOT-ATTACK-05 | — | — | [effort] |
| BIGFOOT-HURT-03 | — | — | [effort] |
| BIGFOOT-HURT-BIG-02 | — | — | [effort] |
| BIGFOOT-DEATH-01 | — | — | [death effort] |

## 43. Ancient Leshen — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| ANCIENTLESHEN-SELECT-01 | The old woods remember every trespass. | Древний лес помнит каждое вторжение. | [select] |
| ANCIENTLESHEN-SELECT-02 | Roots and antlers claim this ground. | Корни и рога заявляют права на эту землю. | [select] |
| ANCIENTLESHEN-MATCH-START-01 | Wake, my wolves. Strangers walk among the trunks. | Пробудитесь, мои волки. Чужаки ступают среди стволов. | [match_start] |
| ANCIENTLESHEN-MATCH-START-02 | No torch burns long under my canopy. | Ни один факел не горит долго под моим пологом. | [match_start] |
| ANCIENTLESHEN-MATCH-START-03 | The soil drinks deep when intruders stay. | Земля пьёт глубоко, когда непрошеные гости задерживаются. | [match_start] |
| ANCIENTLESHEN-MATCHUP-ANGEL-01 | Dead flesh carries no blessing in my grove. | Мёртвая плоть не найдёт благословения в моей роще. | [matchup_angel] |
| ANCIENTLESHEN-MATCHUP-ANGEL-02 | Night creature, even shadows answer to the roots. | Ночная тварь, даже тени подчиняются корням. | [matchup_angel] |
| ANCIENTLESHEN-TURN-START-01 | The pack circles closer. | Стая сжимает кольцо. | [turn_start] |
| ANCIENTLESHEN-TURN-START-02 | Hear the wind split the branches. | Слышишь, как ветер ломает ветви. | [turn_start] |
| ANCIENTLESHEN-TURN-START-03 | Patience is older than iron. | Терпение старше железа. | [turn_start] |
| ANCIENTLESHEN-ABILITY-01 | First we weaken them. Then the heart of the woods strikes. | Сначала мы ослабим их. Затем ударит сердце леса. | [ability] |
| ANCIENTLESHEN-ABILITY-02 | A second blow carries the weight of centuries. | Второй удар несёт тяжесть веков. | [ability] |
| ANCIENTLESHEN-CARD-PACK-01 | While the wolves endure, the forest heals me. | Пока волки рядом, лес исцеляет меня. | [card_pack] |
| ANCIENTLESHEN-CARD-PACK-02 | Hear the pack howl across the hollow! | Слушай вой стаи над лощиной! | [card_pack] |
| ANCIENTLESHEN-CARD-MURDER-01 | Scatter into black wings and strike from behind. | Рассыпься чёрными крыльями и ударь со спины. | [card_murder] |
| ANCIENTLESHEN-CARD-MURDER-02 | Crows carry my shadow where no foot can tread. | Вороны несут мою тень туда, куда не ступит нога. | [card_murder] |
| ANCIENTLESHEN-SCHEME-01 | The forest shifts when you blink. | Лес меняется, стоит тебе моргнуть. | [scheme] |
| ANCIENTLESHEN-SCHEME-02 | No path leads out once the canopy closes. | Нет пути назад, когда смыкаются кроны. | [scheme] |
| ANCIENTLESHEN-ATTACK-01 | Roots rise and rend! | Корни восстают и рвут плоть! | [attack] |
| ANCIENTLESHEN-ATTACK-02 | The grove passes judgment! | Роща выносит приговор! | [attack] |
| ANCIENTLESHEN-ATTACK-03 | Broken like dry timber! | Сломан, словно сухой валежник! | [attack] |
| ANCIENTLESHEN-ATTACK-04 | Feel the wrath of the wild! | Испытай гнев дикой чащи! | [attack] |
| ANCIENTLESHEN-DEFEND-01 | Bark harder than steel. | Кора крепче стали. | [defend] |
| ANCIENTLESHEN-DEFEND-02 | My roots hold fast. | Мои корни держат прочно. | [defend] |
| ANCIENTLESHEN-HURT-01 | Sap bleeds, yet the trunk stands. | Сок течёт, но ствол стоит. | [hurt] |
| ANCIENTLESHEN-HURT-02 | Your blade chips against old wood. | Твой клинок тупится о древнюю древесину. | [hurt] |
| ANCIENTLESHEN-HURT-BIG-01 | The grove trembles from that blow! | Роща содрогнулась от этого удара! | [hurt_big] |
| ANCIENTLESHEN-LOW-HP-01 | Even a dying oak crushes what stands below. | Даже гибнущий дуб сокрушает тех, кто под ним. | [low_hp] |
| ANCIENTLESHEN-LOW-HP-02 | Call the pack. The hunt is not over. | Зовите стаю. Охота не окончена. | [low_hp] |
| ANCIENTLESHEN-ALLY-DOWN-01 | A wolf falls, and the woods grow colder. | Волк пал, и лес стал холоднее. | [ally_down] |
| ANCIENTLESHEN-ALLY-DOWN-02 | Their blood feeds the roots beneath you. | Их кровь питает корни под твоими ногами. | [ally_down] |
| ANCIENTLESHEN-ENEMY-DOWN-01 | Return to moss and quiet earth. | Обратись во мох и тихую землю. | [enemy_down] |
| ANCIENTLESHEN-IDLE-01 | Crows watch every breath you take. | Вороны стерегут каждый твой вдох. | [idle] |
| ANCIENTLESHEN-IDLE-02 | Only silence belongs beneath these boughs. | Лишь тишина принадлежит этим ветвям. | [idle] |
| ANCIENTLESHEN-VICTORY-01 | The trespass ends. The woods endure. | Вторжение окончено. Лес выстоял. | [victory] |
| ANCIENTLESHEN-VICTORY-02 | Moss will cover your trail by dawn. | К рассвету мох скроет твой след. | [victory] |
| ANCIENTLESHEN-DEFEAT-01 | Seeds sleep deep. We will rise again. | Семена спят глубоко. Мы поднимемся вновь. | [defeat] |
| ANCIENTLESHEN-DEFEAT-02 | The forest yields today, never forever. | Лес уступает сегодня, но никогда навеки. | [defeat] |
| ANCIENTLESHEN-ATTACK-05 | — | — | [effort] |
| ANCIENTLESHEN-HURT-03 | — | — | [effort] |
| ANCIENTLESHEN-HURT-BIG-02 | — | — | [effort] |
| ANCIENTLESHEN-DEATH-01 | — | — | [death effort] |

## 44. Angel — 42 записей (ElevenLabs `eleven_v4`)

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| ANGEL-SELECT-01 | Angel. Point me toward the dark. | Энджел. Укажи мне путь во тьму. | [select] |
| ANGEL-SELECT-02 | Redemption is earned one fight at a time. | Искупление зарабатывают по одному бою за раз. | [select] |
| ANGEL-MATCH-START-01 | Stay sharp, Faith. We finish this before sunrise. | Будь начеку, Фэйт. Покончим с этим до рассвета. | [match_start] |
| ANGEL-MATCH-START-02 | I have walked longer nights than this. | Я проходил и через более долгие ночи. | [match_start] |
| ANGEL-MATCH-START-03 | No shortcuts. Keep your back to the wall. | Никаких обходных путей. Прикрывай спину. | [match_start] |
| ANGEL-MATCHUP-ANCIENTLESHEN-01 | Old forest monster. I have put down worse. | Древнее лесное чудовище. Я укладывал тварей и похуже. | [matchup_ancientleshen] |
| ANGEL-MATCHUP-ANCIENTLESHEN-02 | Keep your wolves back. I do not bleed easy. | Придержи своих волков. Я не так просто истекаю кровью. | [matchup_ancientleshen] |
| ANGEL-TURN-START-01 | Watch the alleys. Move in. | Следи за переулками. Выдвигаемся. | [turn_start] |
| ANGEL-TURN-START-02 | Every mistake leaves an opening. | Каждая ошибка оставляет брешь. | [turn_start] |
| ANGEL-TURN-START-03 | No time to hesitate. | Нет времени колебаться. | [turn_start] |
| ANGEL-ABILITY-01 | Even a lost fight teaches me the next move. | Даже проигранный обмен подсказывает мне следующий шаг. | [ability] |
| ANGEL-ABILITY-02 | Take the hit, read the pattern, draw steel. | Прими удар, считай рисунок боя, обнажи клинок. | [ability] |
| ANGEL-CARD-ANGELUS-01 | Do not make me let the monster out. | Не заставляй меня выпускать чудовище наружу. | [card_angelus] |
| ANGEL-CARD-ANGELUS-02 | A soul keeps me steady, not gentle. | Душа удерживает меня, но не делает мягким. | [card_angelus] |
| ANGEL-CARD-SLAYER-01 | The dead do not stay standing around me. | Мёртвые рядом со мной долго не стоят. | [card_slayer] |
| ANGEL-CARD-SLAYER-02 | Quiet night. Good for settling old debts. | Тихая ночь. Хороша для старых долгов. | [card_slayer] |
| ANGEL-SCHEME-01 | Step into the shadows and wait for the opening. | Шагни в тень и выжди верный момент. | [scheme] |
| ANGEL-SCHEME-02 | I know how to hunt in the dark. | Я знаю, как охотиться во тьме. | [scheme] |
| ANGEL-ATTACK-01 | End of the road! | Конец пути! | [attack] |
| ANGEL-ATTACK-02 | Stay down! | Лежать! | [attack] |
| ANGEL-ATTACK-03 | Right where I wanted you! | Именно там, где мне нужно! | [attack] |
| ANGEL-ATTACK-04 | No mercy tonight! | Сегодня без пощады! | [attack] |
| ANGEL-DEFEND-01 | Too slow. I saw that coming. | Слишком медленно. Я видел этот замах. | [defend] |
| ANGEL-DEFEND-02 | You will need sharper steel than that. | Тебе понадобится сталь поострее. | [defend] |
| ANGEL-HURT-01 | I have felt worse. | Бывало и больнее. | [hurt] |
| ANGEL-HURT-02 | Clean hit. My turn. | Чистый удар. Моя очередь. | [hurt] |
| ANGEL-HURT-BIG-01 | That nearly dropped me! | Это едва не сбило меня с ног! | [hurt_big] |
| ANGEL-LOW-HP-01 | Still breathing. Still fighting. | Всё ещё дышу. Всё ещё сражаюсь. | [low_hp] |
| ANGEL-LOW-HP-02 | If tonight is the end, I make it count. | Если эта ночь последняя, она не пройдёт даром. | [low_hp] |
| ANGEL-ALLY-DOWN-01 | Faith! Get back, I will finish them! | Фэйт! Отходи, я сам с ними покончу! | [ally_down] |
| ANGEL-ALLY-DOWN-02 | You crossed the wrong line tonight. | Сегодня ты перешёл не ту черту. | [ally_down] |
| ANGEL-ENEMY-DOWN-01 | One less shadow on these streets. | Одним мраком меньше на этих улицах. | [enemy_down] |
| ANGEL-IDLE-01 | Rain always makes the old scars ache. | От дождя старые шрамы всегда ноют. | [idle] |
| ANGEL-IDLE-02 | Two centuries taught me how to wait. | Два века научили меня ждать. | [idle] |
| ANGEL-VICTORY-01 | The fight never really ends, but tonight is ours. | Битва никогда не кончается, но эта ночь за нами. | [victory] |
| ANGEL-VICTORY-02 | Put the blade away. We move on before dawn. | Убирай клинок. Уходим до рассвета. | [victory] |
| ANGEL-DEFEAT-01 | I fought the dark as long as I could. | Я бился с тьмой столько, сколько мог. | [defeat] |
| ANGEL-DEFEAT-02 | Get out of here, Faith. Live to fight tomorrow. | Уходи отсюда, Фэйт. Выживи ради завтрашнего боя. | [defeat] |
| ANGEL-ATTACK-05 | — | — | [effort] |
| ANGEL-HURT-03 | — | — | [effort] |
| ANGEL-HURT-BIG-02 | — | — | [effort] |
| ANGEL-DEATH-01 | — | — | [death effort] |

## 45. Huntsman — 24 записи (ElevenLabs `eleven_v4`)

Охотник — помощник Красной Шапочки. Для него выбран голос Brian. Слышны только открытые игровые события. Английская речь сопровождается субтитрами EN/RU, у шести бессловесных реакций нет субтитров. [Сценарий и проверка](../evidence/2026-12-12-huntsman-vo/README.md).

| ID | EN (текст озвучки) | RU (субтитр) | Направление |
|---|---|---|---|
| HUNTSMAN-ATTACK-01 | End of the trail! | Дальше пути нет! | [shouts] |
| HUNTSMAN-ATTACK-02 | There you are! | Ага, вот ты где! | [triumphant] |
| HUNTSMAN-ATTACK-03 | No more hiding! | Хватит прятаться! | [gruff, forceful] |
| HUNTSMAN-ATTACK-04 | — | — | [short chesty exertion] Hah! |
| HUNTSMAN-DEFEND-01 | Steady now. | Спокойно. | [low, firm] |
| HUNTSMAN-DEFEND-02 | You stop here. | Дальше не пройдёшь. | [firm, measured] |
| HUNTSMAN-DEFEND-03 | Saw that coming. | Так и знал. | [dry, amused] |
| HUNTSMAN-HURT-01 | — | — | [short rough grunt] Ugh! |
| HUNTSMAN-HURT-02 | — | — | [sharp pained gasp] Ah! |
| HUNTSMAN-HURT-03 | — | — | [clenched teeth, winded] Ngh! |
| HUNTSMAN-DEATH-01 | — | — | [long fading breath] Haaah... |
| HUNTSMAN-DEATH-02 | — | — | [low strained groan, fading] Uuugh... |
| HUNTSMAN-ENEMY-DOWN-01 | The woods are quiet. | В лесу тихо. | [weary, relieved] |
| HUNTSMAN-ENEMY-DOWN-02 | One less shadow. | Одной тенью меньше. | [grim, low] |
| HUNTSMAN-ALLY-LOW-01 | Red, get behind me! | Шапочка, мне за спину! | [urgent] |
| HUNTSMAN-ALLY-LOW-02 | Red! Stay with me. | Шапочка! Держись. | [worried, protective] |
| HUNTSMAN-CARD-TALE-01 | The wolf forgot one thing. | Кое-что волк упустил. | [darkly amused] |
| HUNTSMAN-CARD-TALE-02 | My turn to tell it. | Теперь я расскажу. | [quiet, wry] |
| HUNTSMAN-CARD-TRAIL-01 | Three nights on your trail. | Три ночи по твоему следу. | [gravelly, intense] |
| HUNTSMAN-CARD-TRAIL-02 | I know those tracks. | Знакомые следы. | [low, knowing] |
| HUNTSMAN-CARD-PELT-01 | A fine winter coat. | Славная зимняя шуба. | [wry, amused] |
| HUNTSMAN-CARD-PELT-02 | Good old wolfskin. | Волчья шкура не подвела. | [relieved, gruff] |
| HUNTSMAN-REPLY-01 | Right behind you. | Я за тобой. | [low, reassuring] |
| HUNTSMAN-REPLY-02 | On my way, Red! | Уже иду, Шапочка! | [confident] |
