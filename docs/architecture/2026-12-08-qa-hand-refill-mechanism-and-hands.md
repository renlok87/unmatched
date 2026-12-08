# Спецификация механизма QA-меню, детерминированного пополнения руки и проверочных рук (453 карты, 36 героев)

Дата: `2026-12-08`  
Покрытие каталога: **36 `UE5_READY` героев**, **453 уникальных карт**, **62 `EffectType`**, **36 `WhenKind`**, `0` runtime `UNSUPPORTED`.  
Машиночитаемый файл сценариев: `tools/s09/qa_hand_scenarios.json` (`18` парных full-deck матчей + `24` целевых edge-case сценария = **42 детерминированных QA-матча**).

---

## 1. Механизм детерминированного пополнения руки (`QaHandRefillEngine`)

### 1.1. Контракт конфигурации (`QaMatchConfig`)

Хранится без миграций Prisma: на этапе `LOBBY` — внутри `Game.boardState.__qaConfig`, при старте игры переносится в `GameState.metadata.qaConfig` (сериализуемый ключ `m.qa`, вырезаемый из публичного стейта для обычных клиентов). Активируется **строго** при `UNMATCHED_QA_MENU_ENABLED=1` (в production-режиме API возвращает `403 Forbidden`, а `DeckManagementService` / `GameInitializationService` не выполняют ни одной ветки QA-кода).

```ts
export type QaRefillPolicy =
  | 'NORMAL'                 // стандартная перетасовка Fisher-Yates
  | 'CYCLE_ALL_UNIQUE'       // сначала выдаёт по 1 копии каждой уникальной карты героя, затем повторы
  | 'ORDERED_DECK'           // колода выстроена строго по refillQueue без перетасовки
  | 'SCRIPTED_REFILL_QUEUE'; // при каждом доборе (и авто-пополнении) достаёт следующую карту по refillQueue[cursor]

export interface QaPlayerHandConfig {
  readonly policy: QaRefillPolicy;
  readonly refillQueue?: readonly string[];   // упорядоченный список catalog cardId
  readonly cursor?: number;                   // текущий индекс в refillQueue
  readonly loopQueue?: boolean;               // зацикливать очередь после прохождения всех уникальных карт
  readonly recycleFromDiscard?: boolean;      // если нужная карта уже в сбросе — безопасно пересобрать копию
  readonly allowExhaustion?: boolean;         // true для честного теста DECK_EMPTY и урона от истощения
  readonly autoRefillToSize?: number;         // авто-добор до N карт в руке в начале хода / после действия
}

export interface QaStatePreset {
  readonly adjacentStart?: boolean;           // поставить героев на смежные клетки сразу со старта
  readonly flankJoiner?: boolean;             // окружить героя оппонента двумя союзниками (OPPONENT_IS_FLANKED)
  readonly targetSidekickAdjacent?: boolean;  // поставить сайдкика оппонента вплотную к герою хоста
  readonly fogOnHostStart?: boolean;          // положить жетон тумана на стартовую клетку хоста (ON_FOG/STARTED_ON_FOG)
  readonly hostHp?: number;
  readonly joinerHp?: number;
  readonly boostHeroHpTo?: number;            // увеличить maxHP/HP обоих героев (чтобы успеть прогнать все 11–17 карт за 1 партию)
  readonly hostRage?: number;                 // стартовая ярость Беовульфа (RAGE_AT_LEAST)
  readonly hostDrawPileSize?: number;         // обрезать drawPile хоста до N (0 = DECK_EMPTY)
  readonly hostStartingHandSize?: number;     // стартовый размер руки хоста (1 = HAND_COUNT_AT_MOST, 3 = Bloody Mary)
  readonly joinerStartingHandSize?: number;   // стартовый размер руки оппонента (6 = OPPONENT_HAS_MORE_CARDS)
}
```

### 1.2. Алгоритм работы при инициализации и при каждом доборе

1. **Инициализация колоды (`GameInitializationService.initializeGameState`):**
   - Для `CYCLE_ALL_UNIQUE`: из развёрнутых 30 карт героя сначала формируется голова `drawPile` из **всех уникальных `cardId`** (с чередованием `ATTACK → DEFENSE → VERSATILE → SCHEME`, чтобы стартовая рука 5 карт сразу содержала и атаку, и защиту, и схему), затем оставшиеся копии. Стартовая рука берёт первые `startingHandSize` карт.
   - Для `ORDERED_DECK` / `SCRIPTED_REFILL_QUEUE`: из колоды извлекаются экземпляры в точном порядке `refillQueue`, затем не вошедшие в очередь копии; стартовая рука получает первые `startingHandSize` карт, а `cursor` сдвигается на `startingHandSize`.
   - Если задан `preset`, применяются точные стартовые условия (`adjacentStart`, `hostHp`, `joinerHp`, `boostHeroHpTo`, `hostRage`, `hostDrawPileSize`, `fogOnHostStart`, `flankJoiner`, `targetSidekickAdjacent`).
2. **Детерминированный добор (`DeckManagementService.drawCards`):**
   - При каждом доборе `count` карт (манёвр, эффект `DRAW_CARD`, способность героя) проверяется `state.metadata.qaConfig?.players[userId]`.
   - Если `policy === 'SCRIPTED_REFILL_QUEUE'` и задан `refillQueue`: для каждого из `count` доборов берётся `targetCatalogId = refillQueue[cursor]`.
     - Сначала ищется первый экземпляр с `card.cardId === targetCatalogId` в `drawPile`.
     - Если в `drawPile` такого экземпляра нет и `recycleFromDiscard === true` (и `!allowExhaustion`), карта возвращается из `discardPiles[userId]` (либо клонируется из `deck.cards` с уникальным QA-instance-id `qa::<cardId>::<seq>`) — при этом реальная механика сброса и колоды сохраняет инварианты.
     - Если `drawPile` пуста и `allowExhaustion === true`, применяется честный урон от истощения (`-2 HP`).
   - Если `policy === 'CYCLE_ALL_UNIQUE'`: при каждом доборе приоритетно выбирается карта из `drawPile`, чей `cardId` ещё не встречался в `seenCatalogIds[userId]`.
3. **Авто-пополнение руки (`autoRefillToSize`):**
   - При передаче хода (`advanceTurn`) и после завершения боя/схемы, если рука игрока меньше `autoRefillToSize` (например, 5) и `drawPile` не пуста (или `recycleFromDiscard=true`), добираются недостающие карты строго по `refillQueue`, чтобы следующий ход сразу имел следующую волну карт.
4. **Живые QA-мутации в активной партии (из UE5 QA-меню `F9` или оркестратора):**
   - `qaConfigureMatch(gameId, configJson)` — прикрепить/сменить политику и очереди в LOBBY или IN_PROGRESS.
   - `qaSetHand(gameId, targetUserId, cardIds)` — мгновенно собрать точную руку из выбранных `catalogId`.
   - `qaApplyPreset(gameId, presetJson)` — применить точечный пресет HP/позиций/ярости/размера колоды.
   - `qaInspectState(gameId)` — получить полный серверный дамп `qaTrace` + руки/колоды/счётчики для верификации каждого эффекта.

### 1.3. Авторитетная телеметрия механик (`metadata.qaTrace`)

В каждом QA-матче сервер при выполнении `attack`, `playDefense`, `resolveCombat`, `playScheme`, `maneuver`, `resolvePendingEffect`, `setStance`, `toggleDoor` фиксирует запись `QaMechanicEvent`:
- `seq`, `turn`, `action`, `playerId`, `heroSlug`
- `cards`: `[{ instanceId, catalogId, name, cardType, role: 'ATTACK' | 'DEFENSE' | 'SCHEME' | 'BOOST' }]`
- `effects`: `[{ effectId, catalogId, type, timing, whenKind?, outcome: 'APPLIED' | 'CHOICE' | 'NO_TARGETS' | 'MANUAL' | 'FAILED', value?, targets }]`
- `deltas`: `{ hpDeltas, movedFighters, handSizeDelta, deckSizeDelta, actionsDelta, stanceChanged, pendingOpened, pendingResolved, cancelledSide }`

---

## 2. UE5 Разработческое QA-меню (`UUmScreenQaMenu`, `#if !UE_BUILD_SHIPPING`)

- **Точки входа:** кнопка **`QA`** в шапке Лобби (`UUmScreenLobby`) + горячая клавиша **`F9`** на экранах Лобби / Комнаты / Игры + CLI-флаги `-S09QaMenuOpen` / `-S09QaMenuShot=<path>`.
- **Левая колонка (Конфигурация матча и серии):**
  - Режим: `1×1 QA` | `1 против всех (1×35)` | `Все против всех (36×36)`
  - Доска (цикл по 8 реальным авторским доскам)
  - Герой Хоста и Герой Оппонента (36 `UE5_READY` героев)
  - Политика пополнения руки: `Normal` | `Cycle All Unique` | `Ordered Deck` | `Scripted Queue`
  - Флаги: `Auto-Refill (5)` | `Recycle Discard` | `Loop Queue` | `Adjacent Start`
- **Правая колонка (Конструктор руки и очереди пополнения — вкладки Host / Joiner):**
  - Живой список всех уникальных карт выбранного героя из `catalogCards(heroId)` с типом (`ATK`/`DEF`/`VER`/`SCH`) и кликом `+` для добавления в очередь.
  - Быстрые пресеты: `Все уникальные`, `Боевая волна`, `Схемы первыми`, `Очистить`.
  - Текущая очередь пополнения с нумерацией слотов (`1..5 = стартовая рука`, `6..N = очередь добора`).
- **Нижняя панель действий:**
  - `Создать QA-матч` (в Лобби: создаёт комнату и отправляет `qaConfigureMatch`),
  - `Применить руку` (в матче: мгновенный `qaSetHand`),
  - `Экспорт JSON` (сохраняет готовый конфиг в `Saved/S08/qa-menu-export.json` для `run_ui_tournament_36x36.py`).

---

## 3. Целевые Edge-Case сценарии рук и пресетов (24 сценария — все редкие условия и механики)

| ID | Герой vs Оппонент | Доска | Целевые механики / `WhenKind` | Стартовая рука и очередь Хоста (первые карты) | Пресет состояния |
|---|---|---|---|---|---|
| `EDGE-01-DECK-EMPTY-AND-NOT-ADJACENT` | **Annie Christmas** vs King Arthur | Marmoreal | `DECK_EMPTY`, `NOT_ADJACENT_TO_OPPONENT`, `CARD_FROM_DECK`, `DAMAGE_GUARD` | Bottom Dealing, Long Shot, Mississippi Queen, A Few More Pearls, Better Together | `adjacentStart=True`, `hostDrawPileSize=0`, `hostHp=10` |
| `EDGE-02-HAND-EMPTY-AND-LOW-HP` | **Bruce Lee** vs Alice | Sarpedon | `HAND_COUNT_AT_MOST`, `HEALTH_AT_MOST`, `TURN_ATTACK_BONUS`, `RECOVER_FROM_DISCARD` | Little Dragon, Nunchaku, Taste of Blood, Be Like Water, "HOO! WHAAAAAA!" | `adjacentStart=True`, `hostHp=5`, `hostStartingHandSize=1` |
| `EDGE-03-BEOWULF-RAGE-AND-SIDEKICK` | **Beowulf** vs Achilles | Heorot | `RAGE_AT_LEAST`, `WON_ATTACK_AGAINST_SIDEKICK`, `NAMED_ALLIES_ADJACENT`, `MODIFY_RAGE`, `RAGE_FROM_OPPONENT_DISCARD` | No Contest Expecteth, The Ancient Heirloom, Remnant of Valor, Epic Poem, Vigor and Courage | `adjacentStart=True`, `hostRage=3`, `targetSidekickAdjacent=True`, `joinerStartingHandSize=1` |
| `EDGE-04-BLOODY-MARY-MATCHED-AND-THIRD-ACTION` | **Bloody Mary** vs Achilles | Baskerville Manor | `MATCHED_COMBAT_VALUES`, `THIRD_ACTION`, `LEFT_START_ZONE` | Broken Glass, Speak Three Times, Ghostly Touch, Out Of The Mirror, Jump Scare | `adjacentStart=True`, `boostHeroHpTo=18`, `hostStartingHandSize=3` |
| `EDGE-05-HOUDINI-ON-BOOST-ALL-6` | **Harry Houdini** vs Robin Hood | Sanctum Sanctorum | `IS_OWN_TURN`, `ON_BOOST`, `HOUDINI_HAND_SHIELD`, `SWAP_HOUDINI_COMBATANTS`, `HOUDINI_DEFEAT_RECOVERY`, `REPLACE_OWN_ATTACK`, `RECOVER_COMBAT_BOOST` | The Big Reveal, And the Beautiful Bess!, All Part of the Show, Flourish, Misdirection | `adjacentStart=True`, `hostHp=12` |
| `EDGE-06-SHAKESPEARE-10-SYLLABLE-COMPLETIONS` | **Shakespeare** vs Bigfoot | Marmoreal | `LINE_COMPLETION`, `SHAKESPEARE_LINE_CARD` | Places, Places!, Again, Deceive, My Kingdom For a Horse, Once More Unto The Breach | `adjacentStart=True`, `hostSidekickAdjacent=True`, `hostHp=16`, `joinerHp=18` |
| `EDGE-07-SHERLOCK-PREDICTED-AND-CALL-VALUE` | **Sherlock Holmes** vs King Arthur | Baskerville Manor | `PREDICTED_ATTACK_VALUE`, `CALL_OPPONENT_CARD_VALUE`, `SWAP_SPACES`, `DISCARD_FROM_OPPONENT_HAND` | Elementary, Confirm Suspicion, Eliminate the Impossible, Study Methods, Master of Disguise | `adjacentStart=True` |
| `EDGE-08-LOKI-TRICKS-AND-OPPONENT-MORE-CARDS` | **Loki** vs Dracula | Hanging Gardens | `IS_TRICK_OWNER`, `OPPONENT_PLAYED_TRICK`, `OPPONENT_HAS_MORE_CARDS`, `LOKI_TRICK`, `REPLACE_OPPOSING_DEFENSE` | TRICK: FREYJA'S RESCUE, GOD OF MISCHIEF, UNDERHANDED, Looking for trouble, LAEVATEINN | `adjacentStart=True`, `hostStartingHandSize=3`, `joinerStartingHandSize=6` |
| `EDGE-09-INVISIBLE-MAN-FOG-AND-FIRST-ACTION` | **Invisible Man** vs Sinbad | Soho | `ON_FOG`, `STARTED_ON_FOG`, `FIRST_ACTION`, `END_TURN`, `VANISH_FIGHTER`, `MOVE_FOG`, `STACK_FROM_HAND` | Vanish, Emerge From Mist, Surprise Attack, Dreaming of Revenge, Reign of Terror | `adjacentStart=True`, `fogOnHostStart=True` |
| `EDGE-10-LITTLE-RED-BASKET-SYMBOLS-AND-DEFENSE` | **Little Red** vs Oda Nobunaga | Sherwood Forest | `BASKET_SYMBOL`, `ALLOW_BASKET_DEFENSE`, `RECOVER_FROM_DISCARD` | What Big Ears You Have 🐺, Once Upon a Time 🌹, Stones in the Belly 🌹, A Grimm Tale 🌹, Never Leave the Path 🐺 | `adjacentStart=True`, `hostHp=10` |
| `EDGE-11-HAMLET-DAMAGED-AND-OPPONENT-VERSATILE` | **Hamlet** vs Yennenga | Marmoreal | `HAMLET_DAMAGED`, `OPPONENT_PLAYED_VERSATILE`, `HAMLET_CYCLE`, `HAMLET_RANDOM_DISCARD`, `HAMLET_RECOVER_TOP` | Blood Will Have Blood, Uncertain Doom, Nothing Either Good Or Bad, Method In The Madness, The Play's The Thing | `adjacentStart=True`, `hostHp=12` |
| `EDGE-12-WAYWARD-SISTERS-CAULDRON-SPELL` | **The Wayward Sisters** vs Dr. Jill Trent | Sarpedon | `SISTERS_CAULDRON`, `SISTERS_CAST` | Fire Burn And Cauldron Bubble, All-Seeing Familiar, Something Wicked This Way Comes, Curious Familiar, Unnatural Remedy | `adjacentStart=True` |
| `EDGE-13-TITANIA-GLAMOUR-AND-RETURN-OPPOSING` | **Sun Wukong** vs Titania | Hanging Gardens | `TITANIA_GLAMOUR`, `RETURN_OPPOSING_COMBAT_CARD`, `OFFER_DISCARD_TO_KEEP_DEFENSE`, `SHUFFLE_FROM_OPPONENT_HAND` | Taunting Laughter, Ruyi Jingo Bang, Sly Monkey, 72 Transformations, Fiery Eyes That See | `adjacentStart=True`, `hostStartingHandSize=2`, `joinerStartingHandSize=3` |
| `EDGE-14-SUN-WUKONG-DEFENSE-REFLECT-CLONE` | **Sun Wukong** vs Achilles | Heorot | `OPPONENT_PLAYED_DEFENSE`, `REFLECT_COMBAT_DAMAGE`, `OFFER_DISCARD_TO_KEEP_DEFENSE`, `WUKONG_CLONE_SWAP`, `RECOVER_WUKONG_FORM`, `BOTTOM_FROM_OPPONENT_HAND`, `PREVENT_DAMAGE` | Ruyi Jingo Bang, Taunting Laughter, Golden Chain Mail, Sly Monkey, 72 Transformations | `adjacentStart=True`, `hostStartingHandSize=2`, `joinerStartingHandSize=2` |
| `EDGE-15-MUHAMMAD-ALI-DAMAGE-THIS-TURN-AND-NOT-ZONE` | **Muhammad Ali** vs Sherlock Holmes | Hanging Gardens | `COMBAT_DAMAGE_THIS_TURN_AT_LEAST`, `WON_COMBAT_THIS_TURN`, `IMMOBILIZE`, `SHUFFLE_NON_SCHEME_FROM_DISCARD` | Stronger than the skill, The greatest, Champion of the world, Jab, Louisville lip | `adjacentStart=True`, `boostHeroHpTo=20`, `hostStartingHandSize=2`, `joinerStartingHandSize=3` |
| `EDGE-16-CHUPACABRA-LOW-HP-AND-ENEMY-IN-ZONE` | **Chupacabra** vs Golden Bat | Sanctum Sanctorum | `HEALTH_AT_MOST`, `HAS_ENEMY_IN_ZONE`, `WON_COMBAT_THIS_TURN`, `RETURN_TO_HAND` | Feeding, Wounded beast, Unsettle, Blood in the air, Natural toughness | `adjacentStart=True`, `hostHp=6` |
| `EDGE-17-JEKYLL-HYDE-ATTACKING-DEFENDING-TRANSFORM` | **Jekyll & Hyde** vs Achilles | Baskerville Manor | `IS_ATTACKING`, `IS_DEFENDING`, `TRANSFORM_JEKYLL`, `DISCARD_FOR_VALUE` | Succumb to Compulsion, Duality of Man, Forever Hyde, Madness Relents, Recoiling Blow | `adjacentStart=True`, `hostStartAsHyde=True`, `hostStartingHandSize=2` |
| `EDGE-18-BLACKBEARD-FLANKED-AND-RANSOM` | **Blackbeard** vs Pandora | Sarpedon | `OPPONENT_IS_FLANKED`, `BLACKBEARD_RANSOM`, `CHANGE_EXPANSION_COUNTER` | Give no quarter, Intimidating visage, Plunder, A brace of primed pistols, Avast Ye! | `adjacentStart=True`, `flankJoiner=True` |
| `EDGE-19-ANCIENT-LESHEN-ONGOING-AND-VANISH` | **Ancient Leshen** vs Nikola Tesla | Sherwood Forest | `ONGOING_SCHEME`, `VANISH_FIGHTER`, `MOVED_THIS_TURN` | Strength of the pack, Vanish into murder, Planted feet, Command the forest, Disturbing howls | `adjacentStart=True`, `hostHp=10` |
| `EDGE-20-KING-ARTHUR-EXCALIBUR-GRAIL-SPIRITS-LADY` | **King Arthur** vs Angel | Marmoreal | `SEARCH_ADD_TO_HAND`, `SET_HEALTH`, `ZONE_AREA_DAMAGE`, `PREVENT_DAMAGE` | The Lady of the Lake, The Holy Grail, Restless Spirits, Bewilderment, Excalibur | `adjacentStart=True`, `hostHp=6` |
| `EDGE-21-YENNENGA-ALLY-ZONE-AND-DAMAGE-SPLIT` | **Yennenga** vs Dracula | Hanging Gardens | `SHARES_ZONE_WITH_ALLY` | Divide and Conquer, Rain of Arrows, Stallion Charge, Shield Formation, Skirmish | `adjacentStart=True` |
| `EDGE-22-JILL-TRENT-GADGETS-AND-COMPARE-BOOSTS` | **Dr. Jill Trent** vs Achilles | Sanctum Sanctorum | `JILL_GADGET`, `NAMED_ALLIES_ADJACENT`, `COMPARE_TOP_BOOSTS`, `SHUFFLE_NAMED_FROM_DISCARD`, `DAMAGE_GUARD` | Battle of Wits, Ace Fighter, Utility Belt, Sisters in Arms, Hypnotist | `adjacentStart=True`, `hostStartingHandSize=1` |
| `EDGE-23-TOMOE-GOZEN-LIMIT-DAMAGE-AND-DISCARD-BENEFIT` | **Tomoe Gozen** vs Alice | Heorot | `IS_DEFENDING`, `LIMIT_COMBAT_DAMAGE`, `DISCARD_FOR_BENEFIT`, `OPPONENT_IS_HERO`, `IMMOBILIZE` | Deeds of Valor, A Warrior's Way, Five Against Thousands, Refuse to Retreat, Fearsome Strength | `adjacentStart=True` |
| `EDGE-24-GOLDEN-BAT-LEFT-START-AND-RECOVER-RANDOM` | **Golden Bat** vs Oda Nobunaga | Soho | `LEFT_START_ZONE`, `RECOVER_RANDOM_DISCARD`, `SHUFFLE_ANY_FROM_DISCARD`, `IMMOBILIZE` | Like a Flash of Golden Light, Insight of the Ancients, Alpine Fortress, Terrifying Roar, A Punch to Shake the Earth | `adjacentStart=False` |
| `EDGE-25-ANNIE-LONG-SHOT-NOT-ADJACENT` | **Medusa** vs Annie Christmas | Marmoreal | `NOT_ADJACENT_TO_OPPONENT` | Second Shot, Gaze of Stone, Dash, Clutching Claws, Hiss and Slither | `rangedSameZoneNonAdjacent=True`, `hostStartingHandSize=2`, `joinerStartingHandSize=1` |
| `EDGE-26-SHERLOCK-ELEMENTARY-PREDICT-3` | **Achilles** vs Sherlock Holmes | Baskerville Manor | `PREDICTED_ATTACK_VALUE` | Battle Frenzy, Wily Fighting, Blessed By Hermes, Skirmish, Brothers In Arms | `adjacentStart=True`, `hostStartingHandSize=2`, `joinerStartingHandSize=1` |
| `EDGE-27-LITTLE-RED-BASKET-DEFENSE` | **Achilles** vs Little Red | Sherwood Forest | `ALLOW_BASKET_DEFENSE` | Battle Frenzy, Skirmish, Wily Fighting, Brothers In Arms, Test For Weakness | `adjacentStart=True`, `hostStartingHandSize=2`, `joinerStartingHandSize=1` |
| `EDGE-28-HAMLET-OUTRAGEOUS-FORTUNE-AND-MISSING` | **Hamlet** vs Dr. Jill Trent | Marmoreal | `HAMLET_RECOVER_TOP` | Outrageous Fortune, The Readiness Is All, To Sleep, Perchance To Dream, Blood Will Have Blood, Method In The Madness | `adjacentStart=True`, `hostStartingHandSize=3`, `joinerStartingHandSize=2` |
| `EDGE-29-ALI-FANCY-FOOTWORK-DIFF-ZONES` | **Muhammad Ali** vs Achilles | Marmoreal | `NOT_SHARES_ZONE_WITH_OPPONENT` | Fancy footwork, Close and clinch, Champion of the world, The greatest, Jab | `adjacentDifferentZones=True`, `hostStartingHandSize=1`, `joinerStartingHandSize=2` |
| `EDGE-30-HOUDINI-HAND-SHIELD-AND-DEFEAT-RECOVERY` | **Sherlock Holmes** vs Harry Houdini | Sanctum Sanctorum | `HOUDINI_HAND_SHIELD`, `HOUDINI_DEFEAT_RECOVERY` | Eliminate the Impossible, Service Revolver, The Game is Afoot, Counterpunch, Deduce Strategy | `adjacentStart=True`, `joinerHp=2`, `hostStartingHandSize=2`, `joinerStartingHandSize=2` |
| `EDGE-31-BLOODY-MARY-LEFT-START-AND-BRUCE-TASTE` | **Bloody Mary** vs Bruce Lee | Marmoreal | `LEFT_START_ZONE` | Jump Scare, Out Of The Mirror, Broken Glass, Ghostly Touch, Speak Three Times | `distance2DifferentZone=True`, `boostHeroHpTo=18`, `hostStartingHandSize=2`, `joinerStartingHandSize=2` |
| `EDGE-32-BEOWULF-RAGE-AT-LEAST` | **Beowulf** vs Achilles | Heorot | `RAGE_AT_LEAST` | The Ancient Heirloom, Remnant of Valor, Epic Poem, Vigor and Courage, No Contest Expecteth | `adjacentStart=True`, `hostRage=3`, `hostStartingHandSize=2` |

---

## 4. Полная роспись детерминированных рук и очередей пополнения для всех 36 героев (453/453 уникальные карты)

Каждый герой расписан по **3 волнам** (`Волна 1: Боевое ядро`, `Волна 2: Схемы и Pending-выборы`, `Волна 3: Редкие условия / ON_BOOST / LINE_COMPLETION`), а стартовые 5 карт автоматически балансируются (`ATK + DEF + VER + SCH + ATK/VER`), после чего очередь `SCRIPTED_REFILL_QUEUE` добирает все оставшиеся уникальные карты до 100% покрытия колоды.

### 1. Achilles (`achilles`, HP=18, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Battle Frenzy` (A:3/B2) → `Achilles' Heel` (D:4/B2) → `Blessed By Hermes` (V:3/B1) → `Spear Throw` (S:-/B1) → `Test For Weakness` (A:1/B3)
- **Очередь пополнения (слоты 6–12):** `Feint` (V) → `Skirmish` (V) → `Wily Fighting` (V) → `Battle Hardened` (V) → `Brothers In Arms` (A) → `The Day of Your Doom` (A) → `Under Achilles' Helm` (D)
- **Разбивка по волнам:** Волна 1 (7): Battle Frenzy, Test For Weakness, Blessed By Hermes, Feint, Skirmish, Wily Fighting, Achilles' Heel | Волна 2 (2): Battle Hardened, Spear Throw | Волна 3 (3): Brothers In Arms, The Day of Your Doom, Under Achilles' Helm

### 2. Alice (`alice`, HP=13, уникальных карт: 15)

- **Стартовая рука (слоты 1–5):** `Jaws That Bite` (A:4/B2) → `Looking Glass` (D:2/B4) → `Feint` (V:2/B2) → `Drink Me` (S:-/B2) → `O Frabjous Day!` (A:4/B4)
- **Очередь пополнения (слоты 6–15):** `The Other Side of the Mushroom` (A) → `I'm Late, I'm Late` (V) → `Mad as a Hatter` (V) → `Manxome Foe` (V) → `Momentous Shift` (V) → `Regroup` (V) → `Skirmish` (V) → `Snicker-Snack` (A) → `Eat Me` (S) → `Claws That Catch` (A)
- **Разбивка по волнам:** Волна 1 (10): Jaws That Bite, O Frabjous Day!, The Other Side of the Mushroom, Feint, I'm Late, I'm Late, Mad as a Hatter, Manxome Foe, Momentous Shift, Regroup, Skirmish | Волна 2 (4): Snicker-Snack, Looking Glass, Drink Me, Eat Me | Волна 3 (1): Claws That Catch

### 3. Ancient Leshen (`ancient-leshen`, HP=13, уникальных карт: 11)

- **Стартовая рука (слоты 1–5):** `Command the forest` (A:4/B2) → `Primeval guardian` (D:5/B2) → `Harrying strike` (V:2/B2) → `Strength of the pack` (S:-/B1) → `Disturbing howls` (A:1/B1)
- **Очередь пополнения (слоты 6–11):** `Nature abounds` (A) → `Planted feet` (V) → `Wily Fighting` (V) → `Flock of birds` (A) → `Primeval slam` (A) → `Vanish into murder` (S)
- **Разбивка по волнам:** Волна 1 (7): Command the forest, Disturbing howls, Nature abounds, Harrying strike, Planted feet, Wily Fighting, Primeval guardian | Волна 2 (4): Flock of birds, Primeval slam, Strength of the pack, Vanish into murder | Волна 3 (0): —

### 4. Angel (`angel`, HP=16, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Angelus, Scourge of Europe` (A:5/B3) → `Haunted by the Faces` (D:3/B2) → `Brooding` (V:3/B2) → `Killer of the Dead` (S:-/B3) → `Cursed with a Soul` (A:4/B3)
- **Очередь пополнения (слоты 6–12):** `Five by Five` (A) → `Wisdom of Ages` (A) → `Feint` (V) → `Momentous Shift` (V) → `Regroup` (V) → `The Rogue Slayer` (V) → `Disengage` (A)
- **Разбивка по волнам:** Волна 1 (9): Angelus, Scourge of Europe, Cursed with a Soul, Five by Five, Wisdom of Ages, Brooding, Feint, Momentous Shift, Regroup, The Rogue Slayer | Волна 2 (3): Disengage, Haunted by the Faces, Killer of the Dead | Волна 3 (0): —

### 5. Annie Christmas (`annie-christmas`, HP=14, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Lagniappe` (A:5/B2) → `Mississippi Queen` (D:2/B3) → `Better Together` (V:4/B1) → `A Few More Pearls` (S:-/B2) → `Bottom Dealing` (A:3/B2)
- **Очередь пополнения (слоты 6–12):** `Keep Your Hands to Yourself` (V) → `Striking Beauty` (V) → `The Turn and the River` (V) → `Quite a Pair` (V) → `Slick Talker` (D) → `Captain's Orders` (S) → `Long Shot` (V)
- **Разбивка по волнам:** Волна 1 (5): Better Together, Keep Your Hands to Yourself, Striking Beauty, The Turn and the River, Mississippi Queen | Волна 2 (5): Lagniappe, Quite a Pair, Slick Talker, A Few More Pearls, Captain's Orders | Волна 3 (2): Bottom Dealing, Long Shot

### 6. Beowulf (`beowulf`, HP=17, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Epic Poem` (A:2/B2) → `The Equal of Grendel` (D:3/B1) → `Feint` (V:2/B1) → `Golden Drinking Horn` (S:-/B3) → `Fatal Struggle` (A:4/B2)
- **Очередь пополнения (слоты 6–12):** `Skirmish` (V) → `The War-King` (V) → `Vigor and Courage` (S) → `Hot for the Battle` (A) → `No Contest Expecteth` (A) → `The Ancient Heirloom` (A) → `Remnant of Valor` (S)
- **Разбивка по волнам:** Волна 1 (4): Epic Poem, Fatal Struggle, Feint, Skirmish | Волна 2 (4): The War-King, The Equal of Grendel, Golden Drinking Horn, Vigor and Courage | Волна 3 (4): Hot for the Battle, No Contest Expecteth, The Ancient Heirloom, Remnant of Valor

### 7. Bigfoot (`bigfoot`, HP=16, уникальных карт: 11)

- **Стартовая рука (слоты 1–5):** `Larger Than Life` (A:6/B3) → `It's Just Your Imagination` (D:3/B3) → `Feint` (V:2/B2) → `Crash Through the Trees` (S:-/B3) → `Savagery` (A:4/B3)
- **Очередь пополнения (слоты 6–11):** `Hoax` (V) → `Momentous Shift` (V) → `Regroup` (V) → `Skirmish` (V) → `Disengage` (A) → `Jackalope Horns` (S)
- **Разбивка по волнам:** Волна 1 (8): Larger Than Life, Savagery, Feint, Hoax, Momentous Shift, Regroup, Skirmish, It's Just Your Imagination | Волна 2 (3): Disengage, Crash Through the Trees, Jackalope Horns | Волна 3 (0): —

### 8. Blackbeard (`blackbeard`, HP=13, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `A brace of primed pistols` (A:2/B2) → `Intimidating visage` (D:4/B1) → `Fearsome and calculating` (V:3/B1) → `Plunder` (S:-/B2) → `Avast Ye!` (A:5/B3)
- **Очередь пополнения (слоты 6–12):** `Light the fuse` (A) → `No prey, no pay` (V) → `Parley` (V) → `Queen Anne's revenge` (V) → `Show a leg!` (V) → `Scourge of the seven seas` (S) → `Give no quarter` (A)
- **Разбивка по волнам:** Волна 1 (8): A brace of primed pistols, Avast Ye!, Light the fuse, Fearsome and calculating, No prey, no pay, Parley, Queen Anne's revenge, Intimidating visage | Волна 2 (3): Show a leg!, Plunder, Scourge of the seven seas | Волна 3 (1): Give no quarter

### 9. Bloody Mary (`bloody-mary`, HP=16, уникальных карт: 13)

- **Стартовая рука (слоты 1–5):** `Bloody Requiem` (A:3/B4) → `Evade` (D:3/B1) → `Feint` (V:2/B2) → `Closer Than She Appears` (S:-/B2) → `Ghostly Touch` (A:1/B2)
- **Очередь пополнения (слоты 6–13):** `Infinity Mirror` (V) → `Mirror Image` (D) → `Trick of the Light` (V) → `Stolen Memories` (S) → `Out Of The Mirror` (A) → `Speak Three Times` (A) → `Broken Glass` (V) → `Jump Scare` (V)
- **Разбивка по волнам:** Волна 1 (5): Bloody Requiem, Feint, Infinity Mirror, Evade, Mirror Image | Волна 2 (3): Trick of the Light, Closer Than She Appears, Stolen Memories | Волна 3 (5): Ghostly Touch, Out Of The Mirror, Speak Three Times, Broken Glass, Jump Scare

### 10. Bruce Lee (`bruce-lee`, HP=14, уникальных карт: 17)

- **Стартовая рука (слоты 1–5):** `Jeet Kune Do: Corkscrew Finger Jab` (A:3/B2) → `Be Like Water` (D:3/B4) → `Feint` (V:2/B2) → `"HOO! WHAAAAAA!"` (S:-/B3) → `Jeet Kune Do: Downward Side Kick` (A:3/B2)
- **Очередь пополнения (слоты 6–17):** `Jeet Kune Do: High Straight Lead` (A) → `Jeet Kune Do: Intercepting Fist` (A) → `Jeet Kune Do: Wrist Lock` (A) → `Momentous Shift` (V) → `Regroup` (V) → `Skirmish` (V) → `Jeet Kune Do: Short Lead Hook` (A) → `Bring It On` (S) → `Nunchaku` (S) → `One-Inch Punch` (S) → `Little Dragon` (V) → `Taste of Blood` (D)
- **Разбивка по волнам:** Волна 1 (9): Jeet Kune Do: Corkscrew Finger Jab, Jeet Kune Do: Downward Side Kick, Jeet Kune Do: High Straight Lead, Jeet Kune Do: Intercepting Fist, Jeet Kune Do: Wrist Lock, Feint, Momentous Shift, Regroup, Skirmish | Волна 2 (6): Jeet Kune Do: Short Lead Hook, Be Like Water, "HOO! WHAAAAAA!", Bring It On, Nunchaku, One-Inch Punch | Волна 3 (2): Little Dragon, Taste of Blood

### 11. Chupacabra (`chupacabra`, HP=14, уникальных карт: 11)

- **Стартовая рука (слоты 1–5):** `Ambush` (A:2/B3) → `Natural toughness` (D:3/B3) → `Feint` (V:2/B2) → `Traveler of the night` (S:-/B3) → `The more they struggle` (A:0/B3)
- **Очередь пополнения (слоты 6–11):** `Ravenous lunge` (V) → `Tooth and tail` (V) → `Blood in the air` (A) → `Feeding` (A) → `Wounded beast` (V) → `Unsettle` (S)
- **Разбивка по волнам:** Волна 1 (6): Ambush, The more they struggle, Feint, Ravenous lunge, Tooth and tail, Natural toughness | Волна 2 (1): Traveler of the night | Волна 3 (4): Blood in the air, Feeding, Wounded beast, Unsettle

### 12. Dr. Jill Trent (`dr-jill-trent`, HP=13, уникальных карт: 13)

- **Стартовая рука (слоты 1–5):** `Battle of Wits` (A:2/B4) → `Hypnotist` (D:3/B1) → `Ace Fighter` (V:5/B3) → `Helpful Assistant` (S:-/B3) → `Energizing Spray` (A:5/B1)
- **Очередь пополнения (слоты 6–13):** `Caught Red-Handed` (V) → `Gyroscopic Jetpack` (V) → `Insightful Deduction` (V) → `Laser Pen` (V) → `Stasis Diffuser` (V) → `Indestructible Cloth` (D) → `Utility Belt` (V) → `Sisters in Arms` (V)
- **Разбивка по волнам:** Волна 1 (10): Battle of Wits, Energizing Spray, Ace Fighter, Caught Red-Handed, Gyroscopic Jetpack, Insightful Deduction, Laser Pen, Stasis Diffuser, Hypnotist, Indestructible Cloth | Волна 2 (2): Utility Belt, Helpful Assistant | Волна 3 (1): Sisters in Arms

### 13. Dracula (`dracula`, HP=13, уникальных карт: 13)

- **Стартовая рука (слоты 1–5):** `Ambush` (A:2/B3) → `Look Into My Eyes` (D:1/B2) → `Dash` (V:3/B1) → `Baptism of Blood` (S:-/B2) → `Beastform` (A:6/B4)
- **Очередь пополнения (слоты 6–13):** `Feeding Frenzy` (A) → `Exploit` (V) → `Feint` (V) → `Thirst for Sustenance` (A) → `Do My Bidding` (D) → `Mistform` (S) → `Prey Upon` (S) → `Ravening Seduction` (S)
- **Разбивка по волнам:** Волна 1 (7): Ambush, Beastform, Feeding Frenzy, Dash, Exploit, Feint, Look Into My Eyes | Волна 2 (6): Thirst for Sustenance, Do My Bidding, Baptism of Blood, Mistform, Prey Upon, Ravening Seduction | Волна 3 (0): —

### 14. Golden Bat (`golden-bat`, HP=18, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `A Punch to Shake the Earth` (A:1/B1) → `He Laughs at Your Feebleness` (D:5/B3) → `Insight of the Ancients` (V:3/B2) → `Alpine Fortress` (S:-/B3) → `Super Strength` (A:5/B1)
- **Очередь пополнения (слоты 6–12):** `Vaporizing Eyebeams` (A) → `Sight Beyond Sight` (V) → `Skirmish` (V) → `Terrifying Roar` (V) → `Imposing Presence` (D) → `Arrive Just in Time` (S) → `Like a Flash of Golden Light` (V)
- **Разбивка по волнам:** Волна 1 (9): A Punch to Shake the Earth, Super Strength, Vaporizing Eyebeams, Insight of the Ancients, Sight Beyond Sight, Skirmish, Terrifying Roar, He Laughs at Your Feebleness, Imposing Presence | Волна 2 (2): Alpine Fortress, Arrive Just in Time | Волна 3 (1): Like a Flash of Golden Light

### 15. Hamlet (`hamlet`, HP=15, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Cruel To Be Kind` (A:2/B4) → `Maddening Insight` (D:0/B1) → `Outrageous Fortune` (V:1/B2) → `Method In The Madness` (S:-/B3) → `To Sleep, Perchance To Dream` (A:3/B2)
- **Очередь пополнения (слоты 6–12):** `The Play's The Thing` (V) → `The Rest Is Silence` (D) → `The Readiness Is All` (V) → `The Ghost` (S) → `Uncertain Doom` (A) → `Blood Will Have Blood` (V) → `Nothing Either Good Or Bad` (D)
- **Разбивка по волнам:** Волна 1 (6): Cruel To Be Kind, To Sleep, Perchance To Dream, Outrageous Fortune, The Play's The Thing, Maddening Insight, The Rest Is Silence | Волна 2 (3): The Readiness Is All, Method In The Madness, The Ghost | Волна 3 (3): Uncertain Doom, Blood Will Have Blood, Nothing Either Good Or Bad

### 16. Harry Houdini (`harry-houdini`, HP=14, уникальных карт: 13)

- **Стартовая рука (слоты 1–5):** `An Illusion of My Own Design` (A:4/B2) → `Grand Escape` (D:2/B3) → `Smoke and Mirrors` (V:3/B1) → `A Magician Never Reveals His Secrets` (S:-/B4) → `For My Next Trick` (A:2/B2)
- **Очередь пополнения (слоты 6–13):** `Vanishing Act` (V) → `The Big Reveal` (A) → `Flourish` (A) → `Sleight of Hand` (A) → `And the Beautiful Bess!` (V) → `Misdirection` (V) → `All Part of the Show` (D) → `Set the Stage` (S)
- **Разбивка по волнам:** Волна 1 (4): An Illusion of My Own Design, For My Next Trick, Smoke and Mirrors, Vanishing Act | Волна 2 (3): The Big Reveal, Grand Escape, A Magician Never Reveals His Secrets | Волна 3 (6): Flourish, Sleight of Hand, And the Beautiful Bess!, Misdirection, All Part of the Show, Set the Stage

### 17. Invisible Man (`invisible-man`, HP=15, уникальных карт: 14)

- **Стартовая рука (слоты 1–5):** `Slip Away` (A:3/B2) → `Into Thin Air` (D:4/B1) → `Confound` (V:3/B2) → `Rolling Fog` (S:-/B1) → `Emerge From Mist` (A:3/B2)
- **Очередь пополнения (слоты 6–14):** `Covert Preparation` (V) → `Impossible to See` (V) → `Coded Notes` (D) → `Lurking` (D) → `Surprise Attack` (A) → `Dreaming of Revenge` (V) → `Reign of Terror` (S) → `Step Lightly` (S) → `Vanish` (S)
- **Разбивка по волнам:** Волна 1 (5): Slip Away, Confound, Covert Preparation, Impossible to See, Into Thin Air | Волна 2 (3): Coded Notes, Lurking, Rolling Fog | Волна 3 (6): Emerge From Mist, Surprise Attack, Dreaming of Revenge, Reign of Terror, Step Lightly, Vanish

### 18. Jekyll & Hyde (`jekyll-hyde`, HP=16, уникальных карт: 13)

- **Стартовая рука (слоты 1–5):** `Forever Hyde` (A:5/B2) → `Scientific Method` (D:2/B2) → `Distracted Triage` (V:3/B3) → `Calming Research` (S:-/B3) → `Recoiling Blow` (A:5/B2)
- **Очередь пополнения (слоты 6–13):** `Feint` (V) → `Madness Relents` (V) → `Skirmish` (V) → `Succumb to Compulsion` (V) → `With Haste!` (D) → `Pure Evil` (S) → `Strange Case` (S) → `Duality of Man` (V)
- **Разбивка по волнам:** Волна 1 (8): Forever Hyde, Distracted Triage, Feint, Madness Relents, Skirmish, Succumb to Compulsion, Scientific Method, With Haste! | Волна 2 (4): Recoiling Blow, Calming Research, Pure Evil, Strange Case | Волна 3 (1): Duality of Man

### 19. King Arthur (`king-arthur`, HP=18, уникальных карт: 16)

- **Стартовая рука (слоты 1–5):** `Aid the Chosen One` (A:4/B2) → `The Holy Grail` (D:1/B2) → `Divine Intervention` (V:3/B2) → `Command the Storms` (S:-/B2) → `Excalibur` (A:6/B3)
- **Очередь пополнения (слоты 6–16):** `Noble Sacrifice` (A) → `Swift Strike` (A) → `The Aid of Morgana` (A) → `Feint` (V) → `Momentous Shift` (V) → `Regroup` (V) → `Skirmish` (V) → `Bewilderment` (D) → `Prophecy` (S) → `Restless Spirits` (S) → `The Lady of the Lake` (S)
- **Разбивка по волнам:** Волна 1 (11): Aid the Chosen One, Excalibur, Noble Sacrifice, Swift Strike, The Aid of Morgana, Divine Intervention, Feint, Momentous Shift, Regroup, Skirmish, The Holy Grail | Волна 2 (5): Bewilderment, Command the Storms, Prophecy, Restless Spirits, The Lady of the Lake | Волна 3 (0): —

### 20. Little Red (`little-red`, HP=14, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Long Have I Sought You ⚔️` (A:4/B2) → `The Wolf's Skin ⚔️` (D:2/B2) → `What's That In My Basket? 🌟` (V:4/B3) → `Into the Woods 🐺🌹⚔️` (S:-/B2) → `What Big Ears You Have 🐺` (A:4/B2)
- **Очередь пополнения (слоты 6–12):** `What Large Hands You Have 🐺` (A) → `Once Upon a Time 🌹` (V) → `Stones in the Belly 🌹` (V) → `What Big Eyes You Have 🐺` (V) → `What a Terrible Big Mouth You Have ⚔️` (D) → `A Grimm Tale 🌹` (S) → `Never Leave the Path 🐺` (S)
- **Разбивка по волнам:** Волна 1 (3): Long Have I Sought You ⚔️, What Big Ears You Have 🐺, What's That In My Basket? 🌟 | Волна 2 (2): What Large Hands You Have 🐺, Into the Woods 🐺🌹⚔️ | Волна 3 (7): Once Upon a Time 🌹, Stones in the Belly 🌹, What Big Eyes You Have 🐺, The Wolf's Skin ⚔️, What a Terrible Big Mouth You Have ⚔️, A Grimm Tale 🌹, Never Leave the Path 🐺

### 21. Loki (`loki`, HP=16, уникальных карт: 11)

- **Стартовая рука (слоты 1–5):** `RAGNARÖK` (A:0/B3) → `TRICK: SINDRI'S BET` (D:3/B0) → `LAEVATEINN` (V:2/B3) → `TRICK: SVADILFARI'S LURE` (S:-/B0) → `Looking for trouble` (A:4/B3)
- **Очередь пополнения (слоты 6–11):** `Shapershifter` (A) → `Trick: Baldr's downfall` (A) → `GOD OF MISCHIEF` (V) → `MALICIOUS FLYTING` (V) → `TRICK: FREYJA'S RESCUE` (V) → `UNDERHANDED` (V)
- **Разбивка по волнам:** Волна 1 (2): RAGNARÖK, LAEVATEINN | Волна 2 (2): Looking for trouble, Shapershifter | Волна 3 (7): Trick: Baldr's downfall, GOD OF MISCHIEF, MALICIOUS FLYTING, TRICK: FREYJA'S RESCUE, UNDERHANDED, TRICK: SINDRI'S BET, TRICK: SVADILFARI'S LURE

### 22. Medusa (`medusa`, HP=16, уникальных карт: 11)

- **Стартовая рука (слоты 1–5):** `Gaze of Stone` (A:2/B4) → `Hiss and Slither` (D:4/B3) → `Clutching Claws` (V:3/B2) → `A Momentary Glance` (S:-/B4) → `Second Shot` (A:3/B3)
- **Очередь пополнения (слоты 6–11):** `Dash` (V) → `Feint` (V) → `Regroup` (V) → `Snipe` (V) → `The Hounds of Mighty Zeus` (V) → `Winged Frenzy` (S)
- **Разбивка по волнам:** Волна 1 (9): Gaze of Stone, Second Shot, Clutching Claws, Dash, Feint, Regroup, Snipe, The Hounds of Mighty Zeus, Hiss and Slither | Волна 2 (2): A Momentary Glance, Winged Frenzy | Волна 3 (0): —

### 23. Muhammad Ali (`muhammad-ali`, HP=16, уникальных карт: 13)

- **Стартовая рука (слоты 1–5):** `Jab` (A:1/B3) → `Rope-a-dope` (D:2/B3) → `Champion of the world` (V:4/B3) → `Answer the bell` (S:-/B2) → `Ali Shuffle` (A:2/B2)
- **Очередь пополнения (слоты 6–13):** `Momentous Shift` (V) → `Stick and move` (V) → `Stronger than the skill` (A) → `Close and clinch` (V) → `Hard to be humble` (D) → `The greatest` (A) → `Fancy footwork` (V) → `Louisville lip` (S)
- **Разбивка по волнам:** Волна 1 (5): Jab, Champion of the world, Momentous Shift, Stick and move, Rope-a-dope | Волна 2 (5): Ali Shuffle, Stronger than the skill, Close and clinch, Hard to be humble, Answer the bell | Волна 3 (3): The greatest, Fancy footwork, Louisville lip

### 24. Nikola Tesla (`nikola-tesla`, HP=14, уникальных карт: 11)

- **Стартовая рука (слоты 1–5):** `7 Hertz` (A:4/B3) → `Intense Experimentation` (D:3/B2) → `Kinetic Induction` (V:2/B1) → `Fully Charged` (S:-/B1) → `Death Ray` (A:3/B4)
- **Очередь пополнения (слоты 6–11):** `The Alternating Current` (A) → `Lightning Storm` (V) → `Polyphase Coils` (V) → `Repulsion Blast` (V) → `X-Ray Radiation` (V) → `Remote Control` (S)
- **Разбивка по волнам:** Волна 1 (1): Kinetic Induction | Волна 2 (10): 7 Hertz, Death Ray, The Alternating Current, Lightning Storm, Polyphase Coils, Repulsion Blast, X-Ray Radiation, Intense Experimentation, Fully Charged, Remote Control | Волна 3 (0): —

### 25. Oda Nobunaga (`oda-nobunaga`, HP=13, уникальных карт: 11)

- **Стартовая рука (слоты 1–5):** `Student of War` (A:5/B2) → `Pragmatism` (D:3/B1) → `Battle Maneuvers` (V:2/B2) → `Demon King of the Sixth Heaven` (S:-/B3) → `Fire and Flames` (A:3/B3)
- **Очередь пополнения (слоты 6–11):** `Momentous Shift` (V) → `Spring the Trap` (D) → `Reinforce` (S) → `Lightning and Thunder` (A) → `Sun and Moon` (A) → `Patience and Strategy` (V)
- **Разбивка по волнам:** Волна 1 (4): Student of War, Battle Maneuvers, Momentous Shift, Pragmatism | Волна 2 (3): Spring the Trap, Demon King of the Sixth Heaven, Reinforce | Волна 3 (4): Fire and Flames, Lightning and Thunder, Sun and Moon, Patience and Strategy

### 26. Pandora (`pandora`, HP=14, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `APHRODITE'S BEAUTY` (A:3/B2) → `CELESTIAL RAIMENTS` (D:0/B3) → `DIVINE INTERVENTION` (V:3/B1) → `FORGED BY HEPHAESTUS` (S:-/B1) → `Spite` (A:3/B2)
- **Очередь пополнения (слоты 6–12):** `Feint` (V) → `GUIDED BY THE FATES` (V) → `Malice` (V) → `OFFERING TO THE GODS` (D) → `HERA'S CURIOSITY` (A) → `HINDSIGHT` (A) → `ZEUS'S MISCHIEF` (S)
- **Разбивка по волнам:** Волна 1 (8): APHRODITE'S BEAUTY, Spite, DIVINE INTERVENTION, Feint, GUIDED BY THE FATES, Malice, CELESTIAL RAIMENTS, OFFERING TO THE GODS | Волна 2 (4): HERA'S CURIOSITY, HINDSIGHT, FORGED BY HEPHAESTUS, ZEUS'S MISCHIEF | Волна 3 (0): —

### 27. Robin Hood (`robin-hood`, HP=13, уникальных карт: 11)

- **Стартовая рука (слоты 1–5):** `A Hunter's Eye` (A:5/B4) → `Defenders of Sherwood` (D:3/B2) → `Feint` (V:2/B2) → `Steal From the Rich` (S:-/B3) → `Ambush` (A:2/B3)
- **Очередь пополнения (слоты 6–11):** `Disarming Shot` (A) → `Highway Robbery` (A) → `Piercing Shot` (A) → `Regroup` (V) → `Snark` (V) → `Wily Fighting` (V)
- **Разбивка по волнам:** Волна 1 (9): A Hunter's Eye, Ambush, Disarming Shot, Highway Robbery, Piercing Shot, Feint, Regroup, Snark, Wily Fighting | Волна 2 (2): Defenders of Sherwood, Steal From the Rich | Волна 3 (0): —

### 28. Shakespeare (`shakespeare`, HP=13, уникальных карт: 16)

- **Стартовая рука (слоты 1–5):** `Horror` (A:4/B3) → `Again` (V:3/B2) → `Horror` (A:4/B3) → `Alas` (V:2/B2) → `Horror` (A:4/B3)
- **Очередь пополнения (слоты 6–16):** `Horror` (A) → `Horror` (A) → `All Are Punished` (A) → `My Kingdom For a Horse` (A) → `Places, Places!` (A) → `Deceive` (V) → `Et Tu, Brute?` (V) → `Once More Unto The Breach` (V) → `Revise` (V) → `Such Sweet Sorrow` (V) → `The Ides Of March` (V)
- **Разбивка по волнам:** Волна 1 (5): Horror, Horror, Horror, Horror, Horror | Волна 2 (0): — | Волна 3 (11): All Are Punished, My Kingdom For a Horse, Places, Places!, Again, Alas, Deceive, Et Tu, Brute?, Once More Unto The Breach, Revise, Such Sweet Sorrow, The Ides Of March

### 29. Sherlock Holmes (`sherlock-holmes`, HP=16, уникальных карт: 13)

- **Стартовая рука (слоты 1–5):** `Service Revolver` (A:5/B3) → `Elementary` (D:3/B3) → `Counterpunch` (V:3/B1) → `Administer Aid` (S:-/B2) → `The Game is Afoot` (A:5/B2)
- **Очередь пополнения (слоты 6–13):** `Education Never Ends` (V) → `Feint` (V) → `Deduce Strategy` (V) → `Study Methods` (V) → `Confirm Suspicion` (S) → `Eliminate the Impossible` (S) → `Master of Disguise` (S) → `Fixed Point in a Changing Age` (V)
- **Разбивка по волнам:** Волна 1 (5): Service Revolver, The Game is Afoot, Counterpunch, Education Never Ends, Feint | Волна 2 (6): Deduce Strategy, Study Methods, Administer Aid, Confirm Suspicion, Eliminate the Impossible, Master of Disguise | Волна 3 (2): Fixed Point in a Changing Age, Elementary

### 30. Sinbad (`sinbad`, HP=15, уникальных карт: 16)

- **Стартовая рука (слоты 1–5):** `By Fortune and Fate` (A:3/B1) → `Exploit` (V:4/B1) → `Riches Beyond Compare` (S:-/B1) → `Commanding Impact` (A:5/B2) → `Feint` (V:2/B1)
- **Очередь пополнения (слоты 6–16):** `Voyage Home` (A) → `Voyage to the Cannibals With the Root of Madness` (A) → `Voyage to the City of the King of Serendib` (A) → `Voyage to the City of the Man-Eating Apes` (A) → `Voyage to the Creature With Eyes Like Coals of Fire` (A) → `Voyage to the Island That Was a Whale` (A) → `Leap Away` (V) → `Momentous Shift` (V) → `Regroup` (V) → `Toil and Danger` (V) → `Voyage to the Valley of the Giant Snakes` (A)
- **Разбивка по волнам:** Волна 1 (14): By Fortune and Fate, Commanding Impact, Voyage Home, Voyage to the Cannibals With the Root of Madness, Voyage to the City of the King of Serendib, Voyage to the City of the Man-Eating Apes, Voyage to the Creature With Eyes Like Coals of Fire, Voyage to the Island That Was a Whale, Exploit, Feint, Leap Away, Momentous Shift, Regroup, Toil and Danger | Волна 2 (2): Voyage to the Valley of the Giant Snakes, Riches Beyond Compare | Волна 3 (0): —

### 31. Sun Wukong (`sun-wukong`, HP=17, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Infinite Strikes` (A:2/B2) → `Golden Chain Mail` (D:4/B2) → `Sly Monkey` (V:2/B3) → `Fiery Eyes That See` (S:-/B1) → `Ox Form` (A:7/B2)
- **Очередь пополнения (слоты 6–12):** `Taunting Laughter` (A) → `Wily Fighting` (V) → `Tortoise Form` (D) → `72 Transformations` (V) → `Bewilderment` (D) → `Phoenix Form` (S) → `Ruyi Jingo Bang` (A)
- **Разбивка по волнам:** Волна 1 (7): Infinite Strikes, Ox Form, Taunting Laughter, Sly Monkey, Wily Fighting, Golden Chain Mail, Tortoise Form | Волна 2 (4): 72 Transformations, Bewilderment, Fiery Eyes That See, Phoenix Form | Волна 3 (1): Ruyi Jingo Bang

### 32. The Genie (`the-genie`, HP=16, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Careful What You Wish For` (A:4/B2) → `Back In The Lamp` (D:0/B1) → `Feint` (V:2/B1) → `Three Wishes` (S:-/B3) → `Imprisoned Wrath` (A:3/B1)
- **Очередь пополнения (слоты 6–12):** `Your Wish is My Command` (A) → `I Grant You Death` (V) → `This is No Parlor Trick` (V) → `Wishing For More Wishes` (V) → `Prisoner's Torment` (D) → `I Am Freed` (A) → `I've Made Sultans Out of Less` (V)
- **Разбивка по волнам:** Волна 1 (9): Careful What You Wish For, Imprisoned Wrath, Your Wish is My Command, Feint, I Grant You Death, This is No Parlor Trick, Wishing For More Wishes, Back In The Lamp, Prisoner's Torment | Волна 2 (3): I Am Freed, I've Made Sultans Out of Less, Three Wishes | Волна 3 (0): —

### 33. The Wayward Sisters (`the-wayward-sisters`, HP=6, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `All-Seeing Familiar` (A:4/B2) → `Pricking Of My Thumbs` (D:2/B1) → `Curious Familiar` (V:2/B3) → `Prophecy` (S:-/B2) → `Double, Double` (A:3/B2)
- **Очередь пополнения (слоты 6–12):** `Hurly-Burly` (A) → `Fire Burn And Cauldron Bubble` (V) → `The Stars Align` (V) → `Toil And Trouble` (D) → `Unnatural Remedy` (D) → `Ward` (V) → `Something Wicked This Way Comes` (S)
- **Разбивка по волнам:** Волна 1 (9): All-Seeing Familiar, Double, Double, Hurly-Burly, Curious Familiar, Fire Burn And Cauldron Bubble, The Stars Align, Pricking Of My Thumbs, Toil And Trouble, Unnatural Remedy | Волна 2 (3): Ward, Prophecy, Something Wicked This Way Comes | Волна 3 (0): —

### 34. Titania (`titania`, HP=12, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Queen Of The Fairies` (A:2/B3) → `But A Dream` (D:0/B2) → `As Wise As Beautiful` (V:2/B2) → `A Momentary Glance` (S:-/B4) → `Met By Moonlight` (A:5/B2)
- **Очередь пополнения (слоты 6–12):** `Fairy Song` (V) → `Parting Gift` (V) → `The Moon Looks Down` (V) → `Whisked Away` (V) → `Protection Of The Fairy Woods` (D) → `Gift Of The Fair Folk` (S) → `What Fools These Mortals Be` (S)
- **Разбивка по волнам:** Волна 1 (8): Queen Of The Fairies, As Wise As Beautiful, Fairy Song, Parting Gift, The Moon Looks Down, Whisked Away, But A Dream, Protection Of The Fairy Woods | Волна 2 (4): Met By Moonlight, A Momentary Glance, Gift Of The Fair Folk, What Fools These Mortals Be | Волна 3 (0): —

### 35. Tomoe Gozen (`tomoe-gozen`, HP=14, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Five Against Thousands` (A:4/B1) → `Refuse to Retreat` (D:3/B2) → `Skirmish` (V:4/B1) → `Lord Kiso's Final Stand` (S:-/B2) → `Piercing Shot` (A:2/B1)
- **Очередь пополнения (слоты 6–12):** `Witness My Last Battle` (A) → `Fearsome Strength` (A) → `Confront Any Demon or God` (V) → `A Warrior's Way` (A) → `A Worthy Opponent` (V) → `Flash of Steel` (V) → `Deeds of Valor` (D)
- **Разбивка по волнам:** Волна 1 (5): Five Against Thousands, Piercing Shot, Witness My Last Battle, Skirmish, Refuse to Retreat | Волна 2 (3): Fearsome Strength, Confront Any Demon or God, Lord Kiso's Final Stand | Волна 3 (4): A Warrior's Way, A Worthy Opponent, Flash of Steel, Deeds of Valor

### 36. Yennenga (`yennenga`, HP=15, уникальных карт: 12)

- **Стартовая рука (слоты 1–5):** `Rain of Arrows` (A:3/B3) → `Shield Formation` (D:3/B3) → `Jaws of the Beast` (V:3/B3) → `Master of the Hunt` (S:-/B3) → `Surprise Volley` (A:3/B3)
- **Очередь пополнения (слоты 6–12):** `Momentous Shift` (V) → `Pin the Prey` (V) → `Point Blank` (V) → `Skirmish` (V) → `Stallion Charge` (V) → `One With The Land` (S) → `Divide and Conquer` (V)
- **Разбивка по волнам:** Волна 1 (8): Rain of Arrows, Jaws of the Beast, Momentous Shift, Pin the Prey, Point Blank, Skirmish, Stallion Charge, Shield Formation | Волна 2 (3): Surprise Volley, Master of the Hunt, One With The Land | Волна 3 (1): Divide and Conquer

---

## 5. Контракт верификации всех 62 `EffectType` и 36 `WhenKind`

Каждый эффект из `qaTrace` проверяется по трём уровням:
1. **Отсутствие сбоев исполнения:** `outcome !== 'FAILED'` и `outcome !== 'MANUAL'` и нет `UNSUPPORTED`.
2. **Факт срабатывания (`VERIFIED`):** хотя бы в одном QA-матче каждый `catalogId` из 453 уникальных карт был сыгран в реальном UE5 UI, а каждый из 62 `EffectType` и 36 `WhenKind` зафиксировал `outcome ∈ {APPLIED, CHOICE}` (с подтверждённым изменением `GameState` — HP / позиции / руки / колоды / стоек / счётчиков / отмены / pending).
3. **Консистентность UE5 UMG HUD:** `0` нарушений локализации (`RU_LOC_LEAK`), `0` сломанных pending-модалок (`PENDING_*`), `0` битых карт/портретов (`CARD_ART_FALLBACK` / `PORTRAIT_FALLBACK`), `0` клиентских отказов сервера (`rej=0`), `0` крашей/зависаний.

### Сводка по 62 `EffectType` в каталоге 453 карт

| EffectType | Кол-во в каталоге | Проверяемый инвариант состояния |
|---|---|---|
| `ALLOW_BASKET_DEFENSE` | 1 | Разрешение защиты картой с символом корзины Little Red |
| `BLACKBEARD_RANSOM` | 8 | Изменение дублонов Blackbeard / откуп оппонента |
| `BONUS_ATTACK` | 4 | Запуск дополнительной фазы боя (`followUpAttack`) |
| `BOOST` | 26 | Добавление `boostValue` к боевому значению + сброс boost-карты |
| `CALL_OPPONENT_CARD_VALUE` | 1 | Называние значения карты оппонента (`Confirm Suspicion`) |
| `CANCEL_EFFECTS` | 32 | Флаг `cancelled` в `lastCombat`, эффекты оппонента подавлены |
| `CARD_FROM_DECK` | 2 | Поиск/добавление карты из колоды в руку |
| `CHANGE_EXPANSION_COUNTER` | 4 | Изменение уникального счётчика героя (Tesla coils / Pandora / Blackbeard) |
| `CHANGE_SIZE` | 6 | Переключение стойки Alice (`BIG`/`SMALL`) в `metadata.heroStances` |
| `CHOOSE_ONE` | 34 | Открытие и разрешение `PendingEffect(CHOOSE_ONE)` в `UUmHudPending` |
| `COMPARE_TOP_BOOSTS` | 1 | Сравнение boost-значений верхних карт обеих колод |
| `DAMAGE` | 58 | Убыль `fighter.health` на ожидаемую дельту (с учётом щитов/защиты) |
| `DAMAGE_GUARD` | 2 | Блокировка/снижение урона от эффектов |
| `DECK_TOP_PICK` | 4 | Просмотр и распределение верхних карт колоды (`DECK_TOP_PICK`) |
| `DISCARD` | 4 | Сброс своей карты в `discardPiles` |
| `DISCARD_FOR_BENEFIT` | 3 | Опциональный сброс ради бонуса (`PendingEffect`) |
| `DISCARD_FOR_VALUE` | 2 | Сброс карт за увеличение боевого значения |
| `DRAW_CARD` | 84 | Рост `handSize` / убыль `drawPile` (или истощение `-2 HP`) |
| `END_TURN` | 3 | Мгновенное завершение хода (`actionsRemaining = 0` → `advanceTurn`) |
| `GAIN_ACTION` | 36 | Инкремент `metadata.actionsRemaining` |
| `HAMLET_CYCLE` | 1 | Цикл карт Гамлета (`BOTTOM_COUNT`/`DRAW_COUNT`) |
| `HAMLET_RANDOM_DISCARD` | 1 | Сброс случайной карты оппонента с эффектом Гамлета |
| `HAMLET_RECOVER_TOP` | 1 | Возврат верхней карты сброса Гамлета |
| `HEAL` | 30 | Рост `fighter.health` (<= `maxHealth`) |
| `HOUDINI_DEFEAT_RECOVERY` | 1 | Восстановление/возврат Бесс при гибели |
| `HOUDINI_HAND_SHIELD` | 1 | Защита руки Гудини (`lastHandShield`) |
| `IMMOBILIZE` | 3 | Накладывание эффекта `immobilized` на бойца |
| `JILL_GADGET` | 3 | Срабатывание активного гаджета Dr. Jill Trent |
| `LIMIT_COMBAT_DAMAGE` | 1 | Ограничение получаемого боевого урона (`Deeds of Valor`) |
| `LOKI_TRICK` | 6 | Передача/розыгрыш/возврат Trick-карты Локи |
| `MODIFY_DEFENSE` | 1 | Модификация значения защиты |
| `MODIFY_RAGE` | 1 | Изменение счётчика `rage` Беовульфа |
| `MOVE` | 71 | Смена координат бойца + `lastMovement` / pending `MOVE` |
| `MOVE_FOG` | 6 | Перемещение жетона тумана в `boardState.fog` |
| `OFFER_DISCARD_TO_KEEP_DEFENSE` | 1 | Предложение сброса для удержания защиты |
| `ONGOING_SCHEME` | 1 | Постановка схемы в `metadata.ongoingSchemes` и тик на старте/конце хода |
| `OPPONENT_DISCARD` | 12 | Сброс карты из руки оппонента (`DISCARD_CARDS` или random) |
| `PLACE` | 28 | Телепорт бойца на целевую клетку через `PendingEffect(PLACE)` |
| `PREVENT_DAMAGE` | 2 | Предотвращение боевого урона (`damageDealt=0`) |
| `RAGE_FROM_OPPONENT_DISCARD` | 1 | Прирост ярости от сброса оппонента |
| `RECOVER_RANDOM_DISCARD` | 1 | Возврат случайной карты из сброса в руку |
| `REFLECT_COMBAT_DAMAGE` | 1 | Отражение боевого урона атакующему (Golden Chain Mail) |
| `RETURN_DEFEATED` | 9 | Возврат павшего сайдкика/клона на доску (`isDefeated=false`) |
| `RETURN_OPPOSING_COMBAT_CARD` | 1 | Возврат боевой карты оппонента в руку (`But A Dream`) |
| `RETURN_TO_HAND` | 2 | Возврат карты в руку владельца вместо сброса |
| `REVEALED_CARD_CHOICE` | 30 | Открытие и разрешение `PendingEffect(REVEALED_CARD_CHOICE)` с видимыми картами |
| `SEARCH_ADD_TO_HAND` | 1 | Поиск карты (Excalibur) в колоде/сбросе и добавление в руку |
| `SET_HEALTH` | 1 | Установка HP бойца (Holy Grail) |
| `SET_OPPONENT_CARD_VALUE` | 13 | Изменение или игнорирование печатного значения карты оппонента |
| `SET_VALUE` | 30 | Переопределение боевого значения в `lastCombat` |
| `SHAKESPEARE_LINE_CARD` | 2 | Манипуляция строкой Шекспира (`metadata.shakespeareLines`) |
| `SISTERS_CAST` | 1 | Чтение заклинания котла из 3 ингредиентов |
| `SISTERS_CAULDRON` | 6 | Добавление/использование ингредиентов котла в `metadata.cauldrons` |
| `SWAP_HOUDINI_COMBATANTS` | 1 | Подмена сражающегося бойца Гудини ↔ Бесс |
| `SWAP_SPACES` | 3 | Обмен позициями двух бойцов на доске |
| `TITANIA_GLAMOUR` | 5 | Применение/смена чар Титании в `metadata.glamours` |
| `TRANSFORM_JEKYLL` | 3 | Смена формы Jekyll ↔ Hyde в `metadata.heroStances` |
| `TURN_ATTACK_BONUS` | 1 | Бонус атак на текущий ход (Nunchaku) |
| `VALUE_PER_COUNT` | 25 | Динамический расчёт значения от счётчика (рука/зоны/сброс/котёл/гламур) |
| `VANISH_FIGHTER` | 2 | Снятие бойца с доски до следующего хода (`vanished`) |
| `WUKONG_CLONE_SWAP` | 1 | Подмена Сунь Укуна клоном |
| `ZONE_AREA_DAMAGE` | 1 | Урон по зоне (`lastEffect` + HP-дельты бойцов в зоне) |

