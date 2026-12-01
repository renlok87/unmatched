/**
 * Card Model
 *
 * Типы для карт в игре Unmatched
 */

export type BasketSymbol = 'PELT' | 'WOLFSBANE' | 'KNIFE' | 'WILD';

/**
 * Тип карты
 */
export enum CardType {
  ATTACK = 'ATTACK',
  DEFENSE = 'DEFENSE',
  SCHEME = 'SCHEME',
  UNIVERSAL = 'UNIVERSAL',
  // Реальные значения Card.cardType из БД (см. prisma/seed-scraped.ts):
  // VERSATILE играется и как атака, и как защита (value в оба поля),
  // MANEUVER — карта движения (subType 'Movement')
  VERSATILE = 'VERSATILE',
  MANEUVER = 'MANEUVER',
}

/**
 * Базовый интерфейс карты
 */
export interface Card {
  readonly id: string;
  readonly cardId: string;
  readonly name: string;
  readonly nameEn: string;
  readonly nameRu: string;
  readonly cardType: CardType;
  readonly attackValue?: number;
  readonly defenseValue?: number;
  readonly boostValue?: number;
  readonly effects?: readonly CardEffect[];
  // Текст эффекта карты из БД (Card.text) — для отображения/ручного применения
  // в Game Tester при розыгрыше scheme-карт (авто-эффекты best-effort)
  readonly text?: string;
  /** Русский печатный текст карты (Card.textRu) — для клиента на русском; пусто → text */
  readonly textRu?: string;
  /** Кто может играть карту: 'Any'/пусто — любой боец, иначе имя бойца
   *  ('Medusa', 'Harpy'). Валидация — bannerAllows в game-rules.validator */
  readonly bannerName?: string;
  /** Исходный слаг героя-владельца колоды (для карт в чужой руке, напр. Loki Trick) */
  readonly sourceHeroSlug?: string;
}

/**
 * Эффект карты.
 * Источник: Prisma Card.effects (Json) — заполняется парсером текстов
 * (effect-text-parser) и ручной правкой через админку (admin updateCard).
 * Все новые поля optional — обратная совместимость старых сейвов.
 */
export interface CardEffect {
  readonly id: string;
  readonly type: EffectType;
  readonly timing: EffectTiming;
  readonly target?: EffectTarget;
  readonly value?: number;
  /** Legacy-строковое условие ('low_health') — остаётся для старых данных */
  readonly condition?: string;
  /** Структурное условие применения */
  readonly when?: EffectCondition;
  readonly whenStance?: string;
  readonly bonusAttackName?: string;
  /** Счётчик для VALUE_PER_COUNT / draw-per-damage */
  readonly count?: CountSpec;
  /** «You may …» — игрок может отказаться (MVP: авто-применение выгодных;
   *  DRAW_CARD — выбор «не добирать / добрать») */
  readonly optional?: boolean;
  /** Resolve each scheme effect before finding the next effect's targets. */
  readonly waitForChoice?: boolean;
  /** RULE-01: «(This effect cannot be canceled.)» — эффект исполняется и на
   *  отменённой карте */
  readonly uncancellable?: boolean;
  /** Имя бойца для target NAMED_FIGHTER ('Dr. Watson') */
  readonly fighterName?: string;
  /** RETURN_TO_HAND takes other discard cards with this title prefix. */
  readonly returnOtherCardsWithPrefix?: string;
  readonly cardChoice?: CardChoice;
  readonly cardTitlePrefix?: string;
  readonly recoverPlayedOrBasketTop?: boolean;
  readonly immobilizeAfterPlace?: boolean;
  readonly cauldronOperation?: 'RECOVER' | 'REFILL' | 'DECK_TOP' | 'REMEDY' | 'REVEAL_TOP_FOR_BOOST';
  readonly glamourOperation?: 'RECOVER' | 'DRAW' | 'CANCEL' | 'SET_VALUE' | 'PLACE';
  readonly expansionCounter?: import('../engine/expansion-counters').ExpansionCounter;
  readonly gadgetOperation?: 'BOOST' | 'HEAL' | 'CANCEL';
  readonly opposingPrintedMultiplier?: number;
  readonly ransomCost?: number;
  readonly ransomEffect?: CardEffect;
  readonly afterRansom?: readonly CardEffect[];
  readonly trickOperation?: 'SWAP_VALUES' | 'SINDRI_BET' | 'RECOVER_OWNER_DISCARD' | 'REVEAL_HAND' |
    'DISCARD_BORROWER' | 'HEAL_OWNER';
  readonly excludeZonesOfFighterName?: string;
  readonly drawOnDecline?: number;
  /** Откуда берётся BOOST-карта (для type BOOST) */
  readonly boostSource?: BoostSource;
  /** BLIND BOOST — карта вскрывается с верха колоды (Daredevil) */
  readonly blind?: boolean;
  /** MOVE: путь может проходить через клетки врагов (Winged Frenzy);
   *  конечная клетка всё равно обязана быть свободной */
  readonly canPassThroughEnemies?: boolean;
  readonly canPassThroughEnemySidekicks?: boolean;
  /** RETURN_DEFEATED / pending: зона бойца с этим именем ограничивает выбор клетки */
  readonly zoneFighterName?: string;
  /** PLACE: ограничить выбор клетки зоной самого бойца, разыгравшего карту (Disengage) */
  readonly zoneSelf?: boolean;
  /** VANISH_FIGHTER: добрать N карт при возвращении бойца на доску в начале следующего хода */
  readonly drawAfterReturn?: number;
  /** ONGOING_SCHEME: идентификатор активной постоянной схемы */
  readonly ongoingKind?: 'LESHEN_STRENGTH_OF_THE_PACK';
  readonly placeAdjacentTo?: string;
  readonly placeAdjacentToOpponent?: boolean;
  readonly discardBanner?: string;
  readonly damagePassed?: number;
  readonly damageAdjacentAfterPlace?: number;
  readonly damageFromTopBoost?: boolean;
  readonly returnArcherOnDecline?: boolean;
  readonly reviveAsAttacker?: boolean;
  readonly repositionIfAllAlive?: boolean;
  readonly deckRemainderToBottom?: boolean;
  readonly opponentDeckOrder?: 'TOP' | 'LAST_TO_BOTTOM';
  readonly deckOperation?: 'REVEAL_TOP' | 'DISCARD_TOP' | 'BOOST_FROM_TOP_AND_DISCARD' | 'BOOST_FROM_BOTTOM' | 'BOTTOM_TO_TOP';
  /** Варианты выбора для type CHOOSE_ONE («Choose one: …») */
  readonly options?: ChooseOption[];
  /** Сколько опций выбирает игрок для CHOOSE_ONE (default 1; «choose 2 different effects» = 2) */
  readonly chooseCount?: number;
  /** SEARCH_ADD_TO_HAND: имя искомой карты ('Excalibur') */
  readonly searchCardName?: string;
  /** DECK_TOP_PICK: сколько карт сверху показать (Prophecy = 4) */
  readonly viewCount?: number;
  /** DECK_TOP_PICK: сколько из показанных взять в руку (Prophecy = 2) */
  readonly pickCount?: number;
  /** SET_HEALTH: порог здоровья для условия («4 or less health») */
  readonly threshold?: number;
  /** ZONE_AREA_DAMAGE: условный добор при ≥1 повержённом («draw 1 card») */
  readonly drawIfDefeated?: number;
  readonly recoverSourceOnDefeat?: boolean;
  readonly healPerDamage?: boolean;
  readonly damagePerAdjacentAlly?: string;
  readonly fogMove?: FogMove;
  readonly moveFogOnDecline?: boolean;
  readonly opposingCardValue?: 'boost' | 'printed' | 'zero' | 'ignore';
  /** Swap the defending fighter with its named ally, keeping the committed defense. */
  readonly replaceDefenderOnSwap?: boolean;
  readonly recoverSourceAfterDiscard?: boolean;
  readonly chooseTarget?: boolean;
  readonly maxTargets?: number;
  readonly rageCost?: number;
  /** Исходное предложение текста — для лога/manualEffects */
  readonly text?: string;
  /** Происхождение: парсер не перезаписывает manual при повторном backfill */
  readonly source?: 'parser' | 'manual';
  readonly parserVersion?: number;
}

/**
 * Структурное условие эффекта.
 * WON/LOST_COMBAT: атакующий выиграл при finalAttack > finalDefense,
 * ничья — за защитником (правило Unmatched).
 */
export type EffectConditionKind =
  | 'FIGHTER_ALIVE'
  | 'BASKET_SYMBOL'
  | 'RAGE_AT_LEAST'
  | 'WON_ATTACK_AGAINST_SIDEKICK'
  | 'WON_COMBAT'
  | 'LOST_COMBAT'
  | 'PREDICTED_ATTACK_VALUE'
  | 'WON_COMBAT_THIS_TURN'
  | 'HAMLET_DAMAGED'
  | 'COMBAT_DAMAGE_THIS_TURN_AT_LEAST'
  | 'IS_ATTACKING'
  | 'IS_DEFENDING'
  | 'IS_OWN_TURN'
  | 'ADJACENT_TO_OPPONENT'
  | 'NOT_ADJACENT_TO_OPPONENT'
  | 'NAMED_ALLIES_ADJACENT'
  | 'DECK_EMPTY'
  | 'HAND_COUNT_AT_MOST'
  | 'HAND_COUNT_AT_LEAST'
  | 'HEALTH_AT_MOST'
  | 'IS_FIGHTER_NAMED'
  | 'HAS_ENEMY_IN_ZONE'
  // «started this turn in a different space» (Momentous Shift и др.)
  | 'MOVED_THIS_TURN'
  | 'FIRST_ACTION'
  | 'THIRD_ACTION'
  | 'LEFT_START_ZONE'
  | 'MATCHED_COMBAT_VALUES'
  | 'ON_FOG'
  | 'STARTED_ON_FOG'
  | 'OPPONENT_IS_HERO'
  | 'OPPONENT_IS_FLANKED'
  | 'OPPONENT_PLAYED_VERSATILE'
  | 'OPPONENT_PLAYED_DEFENSE'
  | 'OPPONENT_PLAYED_TRICK'
  | 'OPPONENT_HAS_MORE_CARDS'
  | 'IS_TRICK_OWNER'
  | 'SHARES_ZONE_WITH_ALLY'
  // зонные условия (C1, мультизонность): пересечение зон клеток бойцов
  | 'SHARES_ZONE_WITH_OPPONENT'
  | 'NOT_SHARES_ZONE_WITH_OPPONENT';

export interface EffectCondition {
  readonly kind: EffectConditionKind;
  readonly value?: number;
  readonly allyNames?: readonly [string, string];
  readonly fighterName?: string;
  readonly basketSymbol?: BasketSymbol;
  readonly allowWildBasket?: boolean;
  readonly negate?: boolean;
}

/**
 * Один вариант выбора для CHOOSE_ONE.
 * label — исходный текст опции (для UI/лога); effects — разобранные парсером
 * эффекты опции (UNSUPPORTED, если текст не распознан — игра не блокируется).
 */
export interface ChooseOption {
  readonly label: string;
  readonly effects: CardEffect[];
  readonly requiredRage?: number;
  readonly requiredCoils?: number;
}

/**
 * Источник счётчика для VALUE_PER_COUNT и draw-per-damage
 */
export type CountSource =
  // «for each other friendly fighter adjacent to the opposing fighter»
  | 'FRIENDLY_ADJACENT_TO_OPPONENT'
  | 'NAMED_ALLIES_IN_OPPONENT_ZONE'
  | 'LIVING_CLONES'
  // «equal to the number of cards in your hand» (вместе с SET_VALUE 0)
  | 'CARDS_IN_HAND'
  | 'OPPONENT_HAND_SIZE'
  // «for each other VOYAGE card in your discard pile» (namePrefix)
  | 'DISCARD_NAME_PREFIX'
  | 'RAGE'
  | 'DAMAGE_DEALT'
  | 'OPPONENT_ZONES'
  | 'CAULDRON_INGREDIENTS'
  | 'FRIENDLY_ZONES'
  | 'HORROR_IN_LINE'
  | 'ALLIES_ADJACENT_TO_OPPONENT'
  | 'GLAMOUR_DISCARD'
  | 'PANDORA_REVEALED_MISERIES'
  | 'TRICKS_IN_OPPONENT_HAND'
  | 'DAMAGE_TAKEN';

export interface CountSpec {
  readonly source: CountSource;
  readonly namePrefix?: string;
  /** Множитель за единицу счётчика (default 1) */
  readonly per?: number;
}

export interface FogMove {
  readonly distance?: number;
  readonly opponent?: boolean;
  readonly different?: boolean;
  readonly fromFighter?: boolean;
  readonly bringFighter?: boolean;
  readonly all?: boolean;
}

/**
 * Откуда берётся карта для BOOST
 */
export type BoostSource =
  // игрок сбрасывает карту из руки по выбору (передаётся boostCardId в мутации)
  | 'PLAYER_CHOICE_HAND'
  | 'OPPONENT_CHOICE_HAND'
  // верх своей колоды (BLIND BOOST — авто)
  | 'SELF_DECK_TOP'
  // верх колоды оппонента — добавляет BOOST к карте оппонента (Primeval guardian)
  | 'OPPONENT_DECK_TOP'
  // случайная карта из руки оппонента («opponent discards 1 random card. Add its BOOST...»)
  | 'OPPONENT_RANDOM_HAND';

/**
 * Тип эффекта
 */
export type CardChoice =
  | 'RECOVER_FROM_DISCARD'
  | 'RECOVER_WUKONG_FORM'
  | 'BOTTOM_FROM_OPPONENT_HAND'
  | 'RECOVER_COMBAT_BOOST'
  | 'RECOVER_ON_TOP_FROM_DISCARD'
  | 'BOTTOM_AND_DRAW'
  | 'RECOVER_CAULDRON'
  | 'MOVE_DISCARD_TO_CAULDRON'
  | 'DISCARD_FROM_CAULDRON'
  | 'INSPECT_OPPONENT_HAND'
  | 'DISCARD_FROM_OPPONENT_HAND'
  | 'SHUFFLE_NON_SCHEME_FROM_DISCARD'
  | 'SHUFFLE_ANY_FROM_DISCARD'
  | 'SHUFFLE_NAMED_FROM_DISCARD'
  | 'REVEAL_MATCHING_PAIR'
  | 'SHUFFLE_FROM_OPPONENT_HAND'
  | 'CHOOSE_OPPONENT_DISCARD_OR_DAMAGE'
  | 'DISCARD_SELECTED_OR_DAMAGE'
  | 'STACK_FROM_HAND'
  | 'REPLACE_ATTACK'
  | 'REPLACE_OWN_ATTACK'
  | 'REPLACE_OPPOSING_DEFENSE'
  | 'REVEAL_HAND_SHIELD'
  | 'DISCARD_OWN_AND_DAMAGE_HERO';

export enum EffectType {
  // legacy — остаются для старых данных
  MODIFY_ATTACK = 'MODIFY_ATTACK',
  MODIFY_DEFENSE = 'MODIFY_DEFENSE',
  DAMAGE = 'DAMAGE',
  DAMAGE_GUARD = 'DAMAGE_GUARD',
  HEAL = 'HEAL',
  MOVE = 'MOVE',
  PLACE = 'PLACE',
  DRAW_CARD = 'DRAW_CARD',
  RECOVER_RANDOM_DISCARD = 'RECOVER_RANDOM_DISCARD',
  COMPARE_TOP_BOOSTS = 'COMPARE_TOP_BOOSTS',
  CARD_FROM_DECK = 'CARD_FROM_DECK',
  DISCARD = 'DISCARD',
  // +N к значению СВОЕЙ карты; роль (атака/защита) решается в бою — для VERSATILE
  MODIFY_VALUE = 'MODIFY_VALUE',
  // «the value of this card is N instead»
  SET_VALUE = 'SET_VALUE',
  // +per за каждую сущность из count
  VALUE_PER_COUNT = 'VALUE_PER_COUNT',
  // добавить BOOST-значение карты из boostSource
  BOOST = 'BOOST',
  // «Cancel all effects on your opponent's card»
  CANCEL_EFFECTS = 'CANCEL_EFFECTS',
  OPPONENT_DISCARD = 'OPPONENT_DISCARD',
  // вернуть ЭТУ карту из сброса в руку
  RETURN_TO_HAND = 'RETURN_TO_HAND',
  REVEALED_CARD_CHOICE = 'REVEALED_CARD_CHOICE',
  DISCARD_FOR_VALUE = 'DISCARD_FOR_VALUE',
  MOVE_FOG = 'MOVE_FOG',
  PLACE_ON_FOG = 'PLACE_ON_FOG',
  VANISH_FIGHTER = 'VANISH_FIGHTER',
  TURN_ATTACK_BONUS = 'TURN_ATTACK_BONUS',
  SWAP_SPACES = 'SWAP_SPACES',
  TRANSFORM_JEKYLL = 'TRANSFORM_JEKYLL',
  SET_OPPONENT_CARD_VALUE = 'SET_OPPONENT_CARD_VALUE',
  REFLECT_COMBAT_DAMAGE = 'REFLECT_COMBAT_DAMAGE',
  OFFER_DISCARD_TO_KEEP_DEFENSE = 'OFFER_DISCARD_TO_KEEP_DEFENSE',
  WUKONG_CLONE_SWAP = 'WUKONG_CLONE_SWAP',
  SWAP_HOUDINI_COMBATANTS = 'SWAP_HOUDINI_COMBATANTS',
  HOUDINI_DEFEAT_RECOVERY = 'HOUDINI_DEFEAT_RECOVERY',
  HOUDINI_HAND_SHIELD = 'HOUDINI_HAND_SHIELD',
  DISCARD_FOR_BENEFIT = 'DISCARD_FOR_BENEFIT',
  FIX_TURN_CARD_VALUE = 'FIX_TURN_CARD_VALUE',
  OPPONENTS_CHOOSE_DISCARD = 'OPPONENTS_CHOOSE_DISCARD',
  CALL_OPPONENT_CARD_VALUE = 'CALL_OPPONENT_CARD_VALUE',
  // «cannot leave their space this turn»
  IMMOBILIZE = 'IMMOBILIZE',
  GAIN_ACTION = 'GAIN_ACTION',
  // «Prevent all damage»
  PREVENT_DAMAGE = 'PREVENT_DAMAGE',
  LIMIT_COMBAT_DAMAGE = 'LIMIT_COMBAT_DAMAGE',
  END_TURN = 'END_TURN',
  // «Choose one: …» — игрок выбирает chooseCount опций из options (интерактивно)
  CHOOSE_ONE = 'CHOOSE_ONE',
  // «return a defeated <Name> to any space in X's zone» — возврат побеждённого
  // сайдкика в зону X (PLACE-pending с restoreFullHealth)
  RETURN_DEFEATED = 'RETURN_DEFEATED',
  // S06 (GD-021, The Lady of the Lake): «Search your deck and discard pile for
  // the EXCALIBUR card. Add it to your hand. If you searched your deck,
  // shuffle it.» — авто-поиск по имени карты в своих зонах (выбора игрока нет)
  SEARCH_ADD_TO_HAND = 'SEARCH_ADD_TO_HAND',
  // S06 (GD-021, Prophecy): «Look at the top 4 cards… Add 2… put the other 2
  // back on top, in any order» — persisted DECK_TOP_PICK-выбор владельца
  DECK_TOP_PICK = 'DECK_TOP_PICK',
  // S06 (GD-022, Restless Spirits): выбор клетки в зоне + смежной клетки,
  // урон каждым вражеским бойцам обеих, условный добор
  ZONE_AREA_DAMAGE = 'ZONE_AREA_DAMAGE',
  // S06 (GD-022, The Holy Grail): «If King Arthur has 4 or less health but is
  // not defeated, set his health to 8» — точная установка (НЕ heal)
  SET_HEALTH = 'SET_HEALTH',
  // RULE-03 (Alice): «Change size.» — герой игрока переходит в другую стойку
  // (BIG ↔ SMALL); у героя без стоек — no-op
  CHANGE_SIZE = 'CHANGE_SIZE',
  MODIFY_RAGE = 'MODIFY_RAGE',
  RAGE_FROM_OPPONENT_DISCARD = 'RAGE_FROM_OPPONENT_DISCARD',
  DEFEAT_FIGHTER = 'DEFEAT_FIGHTER',
  BONUS_ATTACK = 'BONUS_ATTACK',
  ALLOW_BASKET_DEFENSE = 'ALLOW_BASKET_DEFENSE',
  HAMLET_CYCLE = 'HAMLET_CYCLE',
  HAMLET_RANDOM_DISCARD = 'HAMLET_RANDOM_DISCARD',
  HAMLET_RECOVER_TOP = 'HAMLET_RECOVER_TOP',
  SISTERS_CAST = 'SISTERS_CAST',
  SISTERS_CAULDRON = 'SISTERS_CAULDRON',
  SHAKESPEARE_LINE_CARD = 'SHAKESPEARE_LINE_CARD',
  TITANIA_GLAMOUR = 'TITANIA_GLAMOUR',
  CHANGE_EXPANSION_COUNTER = 'CHANGE_EXPANSION_COUNTER',
  BLACKBEARD_RANSOM = 'BLACKBEARD_RANSOM',
  LOKI_TRICK = 'LOKI_TRICK',
  JILL_GADGET = 'JILL_GADGET',
  RETURN_OPPOSING_COMBAT_CARD = 'RETURN_OPPOSING_COMBAT_CARD',
  ONGOING_SCHEME = 'ONGOING_SCHEME',
  // маркер нераспознанного текста: не исполняется, едет в manualEffects + warn
  UNSUPPORTED = 'UNSUPPORTED',
}

/**
 * Время применения эффекта
 */
export enum EffectTiming {
  BEFORE_COMBAT = 'BEFORE_COMBAT',
  DURING_COMBAT = 'DURING_COMBAT',
  AFTER_COMBAT = 'AFTER_COMBAT',
  ON_PLAY = 'ON_PLAY',
  ON_BOOST = 'ON_BOOST',
  ON_DISCARD = 'ON_DISCARD',
  TURN_START = 'TURN_START',
  TURN_END = 'TURN_END',
  // effectImmediately — при вскрытии карт в COMBAT_RESOLVE (до during)
  ON_REVEAL = 'ON_REVEAL',
  LINE_COMPLETION = 'LINE_COMPLETION',
}

/**
 * Цель эффекта
 */
export enum EffectTarget {
  ATTACKER = 'ATTACKER',
  DEFENDER = 'DEFENDER',
  SELF = 'SELF',
  ALL_ENEMIES = 'ALL_ENEMIES',
  FLANKED_ENEMIES = 'FLANKED_ENEMIES',
  OTHERS_IN_FIGHTER_ZONE = 'OTHERS_IN_FIGHTER_ZONE',
  ALL_ALLIES = 'ALL_ALLIES',
  OTHER_ALLIES = 'OTHER_ALLIES',
  // противник в текущем бою
  OPPOSING_FIGHTER = 'OPPOSING_FIGHTER',
  // «each opposing fighter adjacent to your fighter»
  ENEMIES_ADJACENT_TO_SELF = 'ENEMIES_ADJACENT_TO_SELF',
  FIGHTERS_ADJACENT_TO_SELF = 'FIGHTERS_ADJACENT_TO_SELF',
  SELF_AND_ADJACENT_ALLIES = 'SELF_AND_ADJACENT_ALLIES',
  // один смежный враг (MVP: первый валидный + warn, до pendingEffects)
  ADJACENT_ENEMY = 'ADJACENT_ENEMY',
  ENEMIES_ON_FOG = 'ENEMIES_ON_FOG',
  ANY_FIGHTER = 'ANY_FIGHTER',
  ANY_ADJACENT_FIGHTER = 'ANY_ADJACENT_FIGHTER',
  ADJACENT_ALLY = 'ADJACENT_ALLY',
  // «Move Daredevil…» / «Dr. Watson recovers…» — по fighterName
  NAMED_FIGHTER = 'NAMED_FIGHTER',
  // игрок-оппонент (для OPPONENT_DISCARD)
  OPPONENT_PLAYER = 'OPPONENT_PLAYER',
  EACH_OPPONENT_PLAYER = 'EACH_OPPONENT_PLAYER',
  OPPONENT_HERO = 'OPPONENT_HERO',
  OWN_HERO = 'OWN_HERO',
  OPPONENT_FIGHTERS_IN_ZONE = 'OPPONENT_FIGHTERS_IN_ZONE',
  // «Move each of your fighters…» — все живые свои бойцы (последовательно)
  EACH_OWN_FIGHTER = 'EACH_OWN_FIGHTER',
  // «any one fighter in X's zone» — выбор цели из всех живых бойцов зоны X
  ANY_FIGHTER_IN_ZONE = 'ANY_FIGHTER_IN_ZONE',
  // S06 (GD-022, Command the Storms): «Move each fighter…» — ВСЕ живые бойцы
  // (свои и чужие), последовательная очередь перемещений за владельцем эффекта
  EACH_FIGHTER = 'EACH_FIGHTER',
  // S06 (GD-023, Skirmish): «choose one of the fighters in the combat» —
  // любой живой участник текущего боя (атакующий или защитник)
  COMBAT_FIGHTER = 'COMBAT_FIGHTER',
}

/**
 * Нормализация Prisma Card.effects (Json) → CardEffect[].
 * Никогда не бросает: валидный массив → как есть (с дефолтом id),
 * строка с двойной сериализацией → повторный parse,
 * любой мусор → один UNSUPPORTED-эффект с сырым текстом.
 */
export function normalizeCardEffects(raw: unknown, cardId: string): CardEffect[] {
  if (raw == null) return [];
  let value: unknown = raw;
  if (typeof value === 'string') {
    const s = value.trim();
    if (s === '' || s === '[]' || s === 'null') return [];
    try {
      value = JSON.parse(s);
    } catch {
      return [unsupportedEffect(cardId, s)];
    }
  }
  if (!Array.isArray(value)) {
    // одиночный объект-эффект тоже принимаем
    if (typeof value === 'object') value = [value];
    else return [unsupportedEffect(cardId, String(value))];
  }
  return (value as unknown[]).flatMap((e, i) => {
    if (e == null || typeof e !== 'object') {
      return [unsupportedEffect(`${cardId}-${i}`, String(e))];
    }
    const eff = e as Record<string, unknown>;
    if (typeof eff.type !== 'string' || typeof eff.timing !== 'string') {
      return [unsupportedEffect(`${cardId}-${i}`, JSON.stringify(eff))];
    }
    return [
      {
        ...(eff as object),
        id: typeof eff.id === 'string' ? eff.id : `${cardId}-e${i}`,
        type: (Object.values(EffectType) as string[]).includes(eff.type)
          ? (eff.type as EffectType)
          : EffectType.UNSUPPORTED,
        timing: (Object.values(EffectTiming) as string[]).includes(eff.timing)
          ? (eff.timing as EffectTiming)
          : EffectTiming.AFTER_COMBAT,
      } as CardEffect,
    ];
  });
}

function unsupportedEffect(id: string, text: string): CardEffect {
  return {
    id: `${id}-unsupported`,
    type: EffectType.UNSUPPORTED,
    timing: EffectTiming.AFTER_COMBAT,
    text,
  };
}

/**
 * Карта в руке (с видимостью)
 */
export interface HandCard extends Card {
  readonly isVisible: boolean;
}

/**
 * Состояние колоды
 */
export interface DeckState {
  readonly cards: readonly Card[];
  readonly drawPile: readonly Card[];
  readonly topCard?: Card;
}

/**
 * Зона руки
 */
export interface HandZone {
  readonly cards: readonly HandCard[];
  readonly maxSize: number;
}
