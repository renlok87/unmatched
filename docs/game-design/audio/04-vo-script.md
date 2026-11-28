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
