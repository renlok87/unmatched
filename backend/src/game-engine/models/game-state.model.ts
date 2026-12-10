/**
 * GameState Model
 *
 * Основная структура состояния игры Unmatched.
 * Используется во всём game-engine модуле.
 */

import type { Fighter, Position } from './fighter.model';
import type { Card, CardChoice, CardEffect, DeckState, HandZone } from './card.model';
import type { BoardState } from './board.model';
import type { CombatResolutionProgress } from '../engine/combat-progress';
import type { RngState } from '../engine/rng';

/**
 * GD-026: серверные дедлайны боя (секунды). Единственный источник значений
 * для executor'а (combatInfo.timeoutAt), планировщика BullMQ и recovery.
 * timeoutAt в combatInfo — дедлайн ТЕКУЩЕЙ стадии: COMBAT = окно защиты,
 * COMBAT_RESOLVE = окно ручного резолва после защиты.
 */
export const DEFENSE_TIMEOUT_SECONDS = 30;
export const RESOLVE_TIMEOUT_SECONDS = 10;

/**
 * Фазы игры
 */
export enum GamePhase {
  SETUP = 'SETUP', // Подготовка (размещение бойцов)
  TURN_START = 'TURN_START', // Начало хода (способности в начале хода)
  ACTION_MANEUVER = 'ACTION_MANEUVER', // Манёвр
  ACTION_ATTACK = 'ACTION_ATTACK', // Атака
  COMBAT = 'COMBAT', // Бой (ожидание защиты)
  COMBAT_RESOLVE = 'COMBAT_RESOLVE', // Разрешение боя
  TURN_END = 'TURN_END', // Конец хода
  GAME_OVER = 'GAME_OVER', // Игра окончена, победитель определён
}

/**
 * Полное состояние игры
 * Использует readonly для иммутабельности
 */
export interface GameState {
  readonly gameId: string;
  readonly sequenceNumber: number;
  readonly phase: GamePhase;
  readonly turnCount: number;
  readonly currentTurnPlayerId: string;

  // Игроки
  readonly players: readonly GameStatePlayer[];

  // Бойцы на доске
  readonly fighters: readonly Fighter[];

  // Колоды и сброс
  readonly decks: Readonly<Record<string, DeckState>>;
  readonly discardPiles: Readonly<Record<string, readonly Card[]>>;

  // Зоны ручек
  readonly handZones: Readonly<Record<string, HandZone>>;

  // Двери и туман войны
  readonly boardState: BoardState;

  // Метаданные
  readonly metadata: GameStateMetadata;
}

/**
 * Игрок в состоянии игры
 */
export interface GameStatePlayer {
  readonly userId: string;
  readonly heroId: string;
  readonly health: number;
  readonly maxHealth: number;
  readonly fighterIds: readonly string[];
  readonly isAlive: boolean;
}

/**
 * Состояние текущего боя (атака объявлена, ждём защиту/разрешение).
 * Живёт в metadata.combatInfo между executeAttack и executeResolveCombat.
 */
export interface CombatState {
  readonly attackerId: string;
  readonly defenderId: string;
  /** Атакованный боец (id из fighters). Optional — легаси-сейвы без поля:
   *  fallback на первого бойца защитника (старое поведение). */
  readonly targetFighterId?: string;
  readonly attackerCardId: string;
  readonly defenderCardId?: string;
  /** ТОЛЬКО печатное значение атакующей карты (без boost). Легаси-сейвы,
   *  писавшие printed+boost сюда, остаются корректными для расчёта: boost
   *  передаётся отдельно и по умолчанию 0. */
  readonly attackValue: number;
  /** Сумма boost значений (карта-BOOST + ability boost Arthur). Скрыто от
   *  защитника до reveal (filterPrivateData); отменённая карта (Feint, R-16)
   *  не добавляет его к расчёту. Карта-BOOST доигрывается в combatInfo на
   *  резолве BOOST_CHOICE (rulebook p.12-13: выбор ПОСЛЕ reveal). */
  readonly boostValue?: number;
  /** Instance id карты, израсходованной как BOOST-эффект карты (Second Shot);
   *  заполняется на резолве BOOST_CHOICE, НЕ при объявлении атаки */
  readonly cardBoostCardId?: string;
  readonly revealedAttackBoost?: number;
  readonly revealedDefenseBoost?: number;
  readonly spentBoostCardIds?: Readonly<Record<string, readonly string[]>>;
  readonly replacedOwnAttackIds?: readonly string[];
  /** Instance id карты ability-буста Arthur (отдельный слот от cardBoostCardId) */
  readonly abilityBoostCardId?: string;
  readonly defenseValue: number;
  readonly predictedAttackValue?: number;
  readonly attackFaceUp?: boolean;
  readonly defenseFaceUp?: boolean;
  readonly bonusAttackName?: string;
  readonly bonusAttackBoost?: number;
  readonly followUpAttack?: { readonly name: string; readonly value: number; readonly boost?: number };
  readonly startedAt: Date;
  readonly timeoutAt?: Date;
}

/**
 * Контекст боя для эффектов. Бойцы и игроки — РАЗНЫЕ id:
 * attackerFighterId/targetFighterId — из fighters, *PlayerId — userId.
 */
export interface CombatContext {
  readonly attackerFighterId: string;
  readonly targetFighterId: string;
  readonly attackerPlayerId: string;
  readonly defenderPlayerId: string;
  readonly attackCardId: string;
  readonly defenseCardId?: string;
  readonly attackValue: number;
  readonly defenseValue: number;
}

/**
 * Контекст выполнения эффекта (одна сторона)
 */
export interface EffectContext {
  readonly playerId: string;
  readonly card: Card;
  /** Боец, который играет карту (атакующий или цель атаки) */
  readonly fighterId?: string;
  /** Боец-противник в бою */
  readonly opposingFighterId?: string;
  readonly combat?: CombatContext;
  /** Исход боя (известен только в AFTER_COMBAT): победила ли ЭТА сторона */
  readonly wonCombat?: boolean;
  /** Final values at the combat damage step. */
  readonly matchedCombatValues?: boolean;
  /** Урон, нанесённый/полученный этой стороной (для count DAMAGE_*) */
  readonly damageDealt?: number;
  readonly damageTaken?: number;
  /** RULE-01: карту соперника отменить нельзя (печатный текст карты или
   *  способность его героя) — CANCEL_EFFECTS этой стороны не действует */
  readonly opposingCardUncancellable?: boolean;
  readonly opposingPrintedValue?: number;
  readonly opposingCardType?: Card['cardType'];
  readonly opposingBoostValue?: number;
  readonly currentCardValue?: number;
  readonly currentOpposingValue?: number;
}

/** A serializable, ordered combat stage paused for a player choice. */
export interface CombatEffectContinuation {
  readonly stage: 'ON_REVEAL' | 'DURING_COMBAT' | 'AFTER_COMBAT';
  readonly remaining: readonly { effect: CardEffect; context: EffectContext; isAttacker: boolean }[];
  readonly attackerCardCancelled: boolean;
  readonly defenderCardCancelled: boolean;
  readonly finalAttack: number;
  readonly finalDefense: number;
  readonly attackValueLocked?: boolean;
  readonly defenseValueLocked?: boolean;
  readonly preventDamageToAttacker: boolean;
  readonly preventDamageToDefender: boolean;
  readonly defenderDamageLimit?: number;
  readonly reflectDamageFromDefender?: boolean;
  readonly ignoreDefense?: boolean;
}

/**
 * MS-T-14 (move-selection 04 §4.3): the BOOST card of a maneuver in the
 * public trail. All fields are public: the card is already in its owner's
 * discard pile, which filterPrivateData shows to the opponent with its
 * instance id (MS-Q-05).
 */
export interface LastMovementBoost {
  /** Instance id of the discarded card (the same id as in discardPiles) */
  readonly cardId: string;
  /** Catalog id (Card.cardId) */
  readonly catalogId: string;
  readonly name: string;
  /** Printed BOOST; null when the card has none */
  readonly value: number | null;
}

/** One movement in the trail, in the order it was applied. */
export interface LastMovementMove {
  readonly order: number;
  readonly fighterId: string;
  /** MOVE: step by step along `path`; PLACE: a jump to the single cell of `path` */
  readonly kind: 'MOVE' | 'PLACE';
  /** Position before this movement (after the previous moves of the same maneuver) */
  readonly from: Position;
  /** Cells WITHOUT the start (the maneuver wire format); PLACE — the target only */
  readonly path: readonly Position[];
}

/**
 * MS-T-14 (04 §4.3, MS-D-11): public trail of the last recorded movement.
 * Written by executeManeuver (source MANEUVER) and by the resolution of a
 * pending MOVE/PLACE effect (source EFFECT); hero abilities and reactions do
 * not write it. It lives until the next recorded movement replaces it: the
 * client uses it only when `seq` equals the applied snapshot's sequenceNumber.
 * Stored in the DB under the short key `lm`; saves without it read as "no trail".
 */
export interface LastMovement {
  /** sequenceNumber of the state this movement produced */
  readonly seq: number;
  /** Player whose command or choice moved the fighters */
  readonly playerId: string;
  readonly source: 'MANEUVER' | 'EFFECT';
  /** MANEUVER — the maneuverId; EFFECT — the id of the resolved pending effect */
  readonly sourceRef: string;
  /** MANEUVER with a BOOST card only; null otherwise */
  readonly boost: LastMovementBoost | null;
  /** In the order applied; fighters that stayed are not listed ([] = nothing moved) */
  readonly moves: readonly LastMovementMove[];
}

/** DE-016: why an effect was skipped without waiting for input (why.effect.no.targets on the client). */
export type SkippedEffectReason = 'NO_VALID_TARGETS';

/**
 * DE-016 (D-DE-11, SD-10, SD-16): an effect the server skipped because it had
 * no legal target — a choice is never left waiting without a highlighted
 * target. Kept in metadata.skippedEffects (the last SKIPPED_EFFECTS_KEPT
 * notes, oldest first). Stored in the DB under the short key `se`.
 */
export interface SkippedEffect {
  /** Monotonic within the game (1, 2, …): the client explains every note whose n is above the last it has seen */
  readonly n: number;
  /** sequenceNumber of the state the skip was made on; the snapshot that first carries the note has seq >= it */
  readonly seq: number;
  readonly reason: SkippedEffectReason;
  /** Owner of the effect (the player who would have chosen) */
  readonly playerId: string;
  /** PendingEffect.id of a dropped choice, CardEffect.id of an automatic effect */
  readonly effectId: string;
  /** PendingEffect.type of a dropped choice, EffectType of an automatic effect */
  readonly kind: string;
  /** Printed effect text, when known */
  readonly text?: string;
}

/** How many SkippedEffect notes metadata keeps */
export const SKIPPED_EFFECTS_KEPT = 8;

/** R-01: the combat stage an effect fired in (the card's Immediately / During combat / After combat line). */
export type CombatEffectTiming = 'IMMEDIATELY' | 'DURING' | 'AFTER';

/**
 * R-01: what came of a fired effect.
 *  - APPLIED — changed the state (or a value of the combat);
 *  - CHOICE — opened a player choice (its result is logged as children, see `parent`);
 *  - NO_TARGETS — skipped for lack of a legal target (DE-016);
 *  - MANUAL — not supported by the engine (manualEffects);
 *  - FAILED — fired but could not be applied.
 */
export type CombatEffectOutcome = 'APPLIED' | 'CHOICE' | 'NO_TARGETS' | 'MANUAL' | 'FAILED';

/**
 * R-01 (RESEARCH-2026-10-05 findings 5–6): one fired effect of a combat, in
 * the order the server applied it. Only card effects whose condition held are
 * logged (a cancelled card or a failed `when` fires nothing). Everything but
 * `hidden` is public: both combat cards are revealed when the combat resolves.
 */
export interface CombatEffectLogEntry {
  /** 0-based order within the combat */
  readonly i: number;
  readonly timing: CombatEffectTiming;
  readonly side: 'ATTACKER' | 'DEFENDER';
  /** Owner of the effect */
  readonly playerId: string;
  /** The card that carries the effect (instance id as in discardPiles, catalog id, name) */
  readonly source: {
    readonly kind: 'CARD';
    readonly cardId: string;
    readonly catalogId: string;
    readonly name: string;
  };
  /** CardEffect.id */
  readonly effectId: string;
  /** EffectType */
  readonly kind: string;
  readonly outcome: CombatEffectOutcome;
  /** Value the effect applied (modifier, damage, cards drawn), when it has one */
  readonly value?: number;
  /** Public entities the effect hit: fighter and player ids only */
  readonly targets: readonly string[];
  /** Printed effect sentence, when known */
  readonly text?: string;
  /** `i` of the entry that caused this one (an option chosen in a CHOOSE_ONE) */
  readonly parent?: number;
  /**
   * Owner-only details: the engine note and any non-public reference (a card
   * instance id). filterPrivateData drops it for every other viewer — hidden
   * entities stay opaque, as in a hidden-information dispatcher.
   */
  readonly hidden?: {
    readonly note?: string;
    readonly refs?: readonly string[];
  };
}

/**
 * R-01 (DE-018 tail, F-01): public record of the last resolved combat, written
 * by executeResolveCombat when the combat ends (also on GAME_OVER). It lives
 * until the next combat replaces it: the client (R-02, FS09LastCombat::Matches)
 * stages it only for the combat it closed - `seq` after the last snapshot of
 * the open combat and no later than the closing snapshot (merged snapshots),
 * between the same fighters. A combat paused for a choice
 * has no record until it resumes and ends. Stored in the DB under `lcr`;
 * saves without it read as "no record".
 */
export interface LastCombat {
  /** Monotonic within the game (1, 2, …) */
  readonly n: number;
  /** sequenceNumber of the state that resolved the combat */
  readonly seq: number;
  readonly attackerFighterId: string;
  readonly targetFighterId: string;
  readonly attackerPlayerId: string;
  readonly defenderPlayerId: string;
  readonly attackerCardId: string;
  readonly defenderCardId?: string;
  /** Public support cards used by the attacker, in the order they were played. */
  readonly attackerBoostCardIds?: readonly string[];
  readonly finalAttack: number;
  readonly finalDefense: number;
  readonly auraAttackBonus?: number;
  readonly auraDefenseBonus?: number;
  readonly abilityAttackBonus?: number;
  readonly abilityAttackName?: string;
  readonly defenderDamage: number;
  readonly attackerWon: boolean;
  readonly attackerCardCancelled: boolean;
  readonly defenderCardCancelled: boolean;
  /** Fired effects in order; [] when no effect fired */
  readonly appliedEffects: readonly CombatEffectLogEntry[];
}

/**
 * 2026-10-21 playtest F5c: public record of the last area effect resolved
 * out of combat (CHOOSE_SPACE stage 2, Restless Spirits) - the spaces, the
 * fighters hit, the damage. The choice step itself left no public trace: the
 * client's journal and the board had nothing to show (the damage, the
 * defeated, «no enemies there»). Written on the FINAL state of the resolve
 * (`seq`); `n` is monotonic within the game, so a client shows each record
 * once. Only fighter ids, positions and the pending effect's own id (public
 * in pendingEffects) - never a card instance id. Stored in the DB under `le`;
 * saves without it read as "no record". A presentation record: the replay
 * hash (canonicalStateHash) leaves it out, so journals before it still match.
 */
export interface LastEffect {
  /** Monotonic within the game (1, 2, …) */
  readonly n: number;
  /** sequenceNumber of the state that resolved the effect */
  readonly seq: number;
  /** The owner of the effect (who chose the spaces) */
  readonly playerId: string;
  /** The pending effect's root id, or the reacting fighter's id for a zone exit. */
  readonly sourceRef: string;
  readonly kind: 'ZONE_AREA_DAMAGE' | 'ZONE_LEAVE_DAMAGE';
  /** The chosen spaces: the stage-1 anchor first, then the stage-2 space */
  readonly cells: readonly { readonly x: number; readonly y: number }[];
  /** Enemy fighters in those spaces that took the damage */
  readonly targets: readonly string[];
  readonly damage: number;
  /** Of `targets`, the ones this damage defeated */
  readonly defeated: readonly string[];
  /** Cards the owner drew for a defeat (drawIfDefeated), 0 when none */
  readonly drawn: number;
}

/**
 * Метаданные состояния
 */
export interface GameStateMetadata {
  readonly afterLoveManeuver?: GameStateMetadata['pendingManeuver'];
  readonly shakespeareLines?: Readonly<Record<string, readonly Card[]>>;
  readonly shakespeareCompletions?: Readonly<Record<string, number>>;
  readonly lineCompletions?: readonly EffectContext[];
  readonly completedLinePlayerId?: string;
  readonly cauldrons?: Readonly<Record<string, readonly Card[]>>;
  readonly cauldronSpellOwner?: string;
  readonly glamours?: Readonly<Record<string, import('../engine/titania').GlamourState>>;
  readonly pandoraBoxes?: Readonly<Record<string, import('../engine/pandora').PandoraBox>>;
  /** Активные постоянные схемы игроков (например Strength of the pack Лешего) */
  readonly ongoingSchemes?: Readonly<Record<string, readonly Card[]>>;
  /** Число карт к добору при возврате исчезнувшего бойца на доску (fighterId -> count) */
  readonly vanishedReturnDraw?: Readonly<Record<string, number>>;
  /** Public confirmation for audio. It carries no card or pending-choice data. */
  readonly lastExpansionAbility?: {
    readonly heroSlug: 'blackbeard' | 'pandora';
    readonly playerId: string;
    readonly sequenceNumber: number;
  };
  readonly fixedTurnCardValue?: { readonly playerId: string; readonly value: number };
  readonly lastHandShield?: { readonly playerId: string; readonly cardName: string; readonly sequenceNumber: number };
  /** Maneuver has drawn and spent its action; movement/boost still await the owner. */
  readonly pendingManeuver?: { readonly id: string; readonly playerId: string };
  readonly pendingSchemeCardId?: string;
  /** MS-T-14: public trail of the last maneuver or MOVE/PLACE effect (see LastMovement) */
  readonly lastMovement?: LastMovement;
  /** DE-016: effects skipped for lack of a legal target (see SkippedEffect) */
  readonly skippedEffects?: readonly SkippedEffect[];
  /** R-01: public record of the last resolved combat and its fired effects (see LastCombat) */
  readonly lastCombat?: LastCombat;
  /** 2026-10-21 playtest F5c: public record of the last out-of-combat area effect (see LastEffect) */
  readonly lastEffect?: LastEffect;
  /** End-turn effects have completed; selected excess instances must be discarded. */
  readonly pendingHandDiscard?: { readonly id: string; readonly playerId: string; readonly count: number };
  readonly lastActionAt: Date;
  readonly lastActionBy: string;
  readonly version: number;
  readonly compressed?: boolean; // Опционально: сжатие для оптимизации
  // Фактический контракт executor'а/guard'ов (раньше писался через "as any"):
  readonly combatResolutionProgress?: CombatResolutionProgress;
  readonly combatEffectContinuation?: CombatEffectContinuation;
  readonly combatInfo?: CombatState; // Текущий бой (между attack и resolveCombat)
  readonly passCount?: number; // Счётчик pass-действий
  readonly winnerId?: string; // Победитель (заполняется при GAME_OVER)
  /** Оставшиеся действия текущего игрока в этом ходу (легаси-сейвы без поля → дефолт в getActionsRemaining) */
  readonly actionsRemaining?: number;
  /** Actual actions spent this turn by heroes with effects that depend on action order. */
  readonly actionsTakenThisTurn?: number;
  readonly startedOnFog?: boolean;
  /** Позиции бойцов на начало хода (пишет advanceTurn) — для условия
   *  MOVED_THIS_TURN («started this turn in a different space») */
  readonly turnStartPositions?: Readonly<Record<string, { x: number; y: number }>>;
  /** Эффекты, ждущие выбора игрока (MOVE/PLACE из карт) — резолвятся
   *  мутацией resolvePendingEffect; протухают при передаче хода */
  readonly pendingEffects?: readonly PendingEffect[];
  /** Per-turn флаги действий текущего игрока (TASK): нужны combat-условиям
   *  способностей («сделал ли манёвр / атаковал ли / первый ли проигрыш в этом
   *  ходу»). Выставляются в executor'е, сбрасываются в advanceTurn при передаче
   *  хода. Легаси-сейвы без полей → undefined (трактуется как false). */
  /** Игрок выполнил MANEUVER в этом ходу (executeManeuver) */
  readonly maneuveredThisTurn?: boolean;
  /** Игрок завершил хотя бы одну атаку в этом ходу (конец executeResolveCombat) */
  readonly attackedThisTurn?: boolean;
  /** ID бойцов, уже завершивших атаку в текущем ходу (для Heart of the Forest и др.) */
  readonly attackedFighterIdsThisTurn?: readonly string[];
  /** Игрок проиграл хотя бы один бой в этом ходу (executeResolveCombat, won===false) */
  readonly lostCombatThisTurn?: boolean;
  readonly wonCombatThisTurn?: boolean;
  readonly combatDamageThisTurn?: number;
  /**
   * STANCE-подсистема: текущая стойка героя КАЖДОГО игрока (id стойки из
   * AbilityConfig.stances), ключ — userId. Меняется мутацией setStance
   * (выбор при размещении / «Change size»-карты) и авто-эффектами способностей
   * (set-stance/cycle-stance). Легаси-сейвы без поля → undefined: handler
   * фолбэчит на стойку с default:true (или первую в config.stances).
   */
  readonly heroStances?: Readonly<Record<string, string>>;
  /** Явный первый игрок матча (GD-016): ставится при инициализации,
   *  не меняется после; currentTurnPlayerId двигается по ходу игры. */
  readonly firstPlayerId?: string;
  /** GD-018: передача хода отложена до дренирования очереди выборов
   *  (pendingEffects). endEffectsApplied — были ли уже выполнены TURN_END-хуки
   *  завершающего игрока (true — не повторять при возобновлении). */
  readonly pendingTurnEnd?: { readonly playerId: string; readonly endEffectsApplied?: boolean };
  /** DET-1: state of the game RNG (engine/rng.ts). Server-only: it reveals every
   *  future shuffle, filterPrivateData removes it. Saves without it get a fresh
   *  crypto state on their first random step. */
  readonly rng?: RngState;
  /** Developer / QA Match Lab deterministic hand-refill config (server-only, gated by UNMATCHED_QA_MENU_ENABLED). */
  readonly qaConfig?: import('./qa-config.model').QaMatchConfig;
  /** Developer / QA Match Lab authoritative mechanic-verification telemetry ring buffer (server-only). */
  readonly qaTrace?: readonly import('./qa-config.model').QaMechanicTraceEntry[];
  /** Transient per-action QA trace collector populated only when qaConfig.recordTrace is true, drained by recordQaMechanicTrace. */
  readonly qaStepEffects?: readonly import('./qa-config.model').QaMechanicEffectRecord[];
}

/**
 * Эффект карты, требующий выбора игрока (C2).
 * During combat the pending choice blocks the remaining combat chain and actions.
 * Other legacy pending effects retain their existing turn-expiry behavior.
 */
export interface PendingEffect {
  readonly cauldronRemedy?: boolean;
  readonly sistersDeckTop?: { readonly cardId: string; readonly ownerId: string; readonly combatBoost?: boolean };
  readonly hamletCycle?: 'BOTTOM_COUNT' | 'DRAW_COUNT';
  readonly glamourChoices?: readonly import('../engine/titania').Glamour[];
  readonly immobilizeAfterPlace?: boolean;
  readonly sistersSpell?: { readonly free: boolean; readonly left: number; readonly indexes: readonly number[] };
  readonly id: string;
  readonly jekyllFighterId?: string;
  readonly wukongSummon?: { readonly heroId: string; readonly cloneId: string; readonly replacesHero?: boolean };
  readonly ignoreDefenseOnDecline?: boolean;
  readonly declineOpposingValue?: { readonly playerId: string; readonly delta: number };
  readonly yennengaDamage?: import('../engine/yennenga').YennengaDamage;
  readonly damageArcherId?: string;
  readonly declineChoice?: PendingEffect;
  readonly reviveAsAttacker?: boolean;
  readonly declineDraw?: { readonly playerId: string; readonly count: number };
  readonly declineFogPlayerId?: string;
  readonly damagePerAdjacentAlly?: string;
  readonly discardForValue?: boolean;
  readonly gainActionsOnDiscard?: number;
  readonly discardCausedBy?: string;
  readonly damageChoiceAfterDiscard?: PendingEffect;
  readonly discardValuePerCard?: number;
  readonly damagePassed?: number;
  readonly damageAdjacentAfterPlace?: number;
  readonly deckRemainderToBottom?: boolean;
  readonly selectableCardIds?: readonly string[];
  readonly fogChoice?: import('../engine/invisible-man').FogChoice;
  readonly allowedCells?: readonly Position[];
  /** Combat choices retain exact participants and effect context across resume. */
  readonly fighterIds?: readonly string[];
  readonly effectContext?: EffectContext;
  /**
   * 'MOVE' (до value шагов) | 'PLACE' (любая свободная клетка) |
   * 'CHOOSE_ONE' (игрок выбирает chooseCount опций из options) |
   * 'TARGET_FIGHTER' (выбор бойца-цели из targetFighterIds; damage применяется сразу) |
   * 'DISCARD_CARDS' (владелец выбора сбрасывает ровно value своих карт из руки;
   * печатный сброс БЕЗ слова «random» — карту выбирает сбрасывающий, не движок) |
   * 'BOOST_CHOICE' (S05: optional BOOST this attack/defense — «You may BOOST…»
   * карты эффекта; владелец СВОЕЙ руки выбирает ОДНУ карту как буст ПОСЛЕ
   * reveal, в паузе DURING_COMBAT; резолв — cardIds[0], отказ — decline) |
   * 'CHOOSE_SPACE' (S06 GD-022, Restless Spirits: stage 1 — клетка в зоне
   * zoneFighterName; stage 2 — клетка, смежная с anchor; затем damage урона
   * каждому вражескому бойцу обеих клеток + условный добор drawIfDefeated) |
   * 'DECK_TOP_PICK' (S06 GD-021, Prophecy: mode 'PICK' — cardIds ровно
   * pickCount из revealedCards уходят в руку; mode 'ORDER' — cardIds задают
   * порядок возврата остатка НАВЕРХ колоды; revealedCards видны ТОЛЬКО
   * владельцу выбора — filterPrivateData прячет их от соперника)
   */
  readonly type: 'MOVE' | 'PLACE' | 'CHOOSE_ONE' | 'TARGET_FIGHTER' | 'DISCARD_CARDS' | 'BOOST_CHOICE' | 'CHOOSE_SPACE' | 'DECK_TOP_PICK' | 'REVEALED_CARD_CHOICE';
  /** Кому принадлежит выбор */
  readonly playerId: string;
  /** Дистанция для MOVE; количество карт для DISCARD_CARDS */
  readonly value?: number;
  /** Ограничение бойца: имя из текста карты («Move Daredevil…») */
  readonly fighterName?: string;
  /** Двигается боец противника («Place the opposing fighter…») */
  readonly targetsOpponent?: boolean;
  /** TARGET_FIGHTER: допустимые цели (живые бойцы, revalidated на резолве) */
  readonly targetFighterIds?: readonly string[];
  readonly heal?: number;
  /** TARGET_FIGHTER: урон выбранной цели */
  readonly damage?: number;
  readonly damageTargetsRemaining?: number;
  readonly healAttackerOnDamageId?: string;
  /** TARGET_FIGHTER: добор владельца выбора ПОСЛЕ урона (Dracula: «If you do,
   *  draw a card»); отказ от выбора — без добора */
  readonly drawAfterDamage?: number;
  readonly recoverCardOnDefeatId?: string;
  readonly swap?: {
    readonly fighterId: string;
    readonly allyOnly: boolean;
    readonly redirectDefense: boolean;
    readonly fromGlamour?: boolean;
  };
  readonly recoverCardAfterDiscardId?: string;
  readonly hamletQuestion?: boolean;
  readonly expansionTurnChoice?: import('../engine/expansion-abilities').ExpansionTurnChoice;
  readonly lokiRecoveryCardId?: string;
  readonly lokiInspect?: {
    readonly ownerId: string;
    readonly cards: readonly string[];
    readonly mode: 'BOOST' | 'DISCARD';
  };
  readonly pandoraChoice?: import('../engine/pandora').PandoraChoice;
  readonly nextSchemeEffects?: readonly CardEffect[];
  readonly flexibleCardCount?: boolean;
  readonly orderLastCardToBottom?: boolean;
  /** MOVE: путь может проходить через врагов (Winged Frenzy) */
  readonly canPassThroughEnemies?: boolean;
  readonly canPassThroughEnemySidekicks?: boolean;
  /** PLACE: клетка обязана делить зону с этим бойцом (return Harpy в зону Medusa) */
  readonly zoneFighterName?: string;
  /** PLACE: клетка обязана делить зону с бойцом по точному id (Disengage) */
  readonly zoneFighterId?: string;
  /** PLACE: revive — боец может быть defeated, возвращается с maxHealth */
  readonly restoreFullHealth?: boolean;
  /** MOVE (Skirmish): разрешён ЛЮБОЙ боец из fighterIds — свой или чужой
   *  («choose one of the fighters in the combat»); ownership-check выключен */
  readonly anyOwner?: boolean;
  /** CHOOSE_SPACE: стадия 1 (клетка в зоне) | 2 (клетка, смежная с anchor) */
  readonly stage?: 1 | 2;
  /** CHOOSE_SPACE stage 2: выбранная в stage 1 клетка-якорь смежности */
  readonly anchor?: { readonly x: number; readonly y: number };
  /** CHOOSE_SPACE: условный добор при ≥1 повержённом уроном эффекта */
  readonly drawIfDefeated?: number;
  /** Карты для частного просмотра или выбора. Видны только владельцу выбора. */
  readonly revealedCards?: readonly Card[];
  /** Сколько карт открыто владельцу выбора. Видно сопернику. */
  readonly revealedCount?: number;
  /** DECK_TOP_PICK: стадия выбора — PICK (взять в руку) | ORDER (порядок возврата) */
  readonly mode?: 'PICK' | 'ORDER' | 'NUMBER';
  readonly numberChoice?: 'PREDICT_ATTACK' | 'CALL_OPPONENT_CARD_VALUE';
  readonly cardChoice?: CardChoice;
  readonly cardOwnerId?: string;
  readonly rageCost?: number;
  /** Исходный текст — для лога/тестера */
  readonly text?: string;

  // --- CHOOSE_ONE («Choose one: …») ---
  /** Варианты выбора для UI: индекс + текст опции */
  readonly options?: ReadonlyArray<{ readonly index: number; readonly label: string }>;
  /** Сколько опций выбрать (default 1; «choose 2 different effects» = 2) */
  readonly chooseCount?: number;
  /** Эффекты каждой опции (параллельно options) — исполняются при резолве */
  readonly optionEffects?: ReadonlyArray<readonly CardEffect[]>;
  /** Карта-источник CHOOSE_ONE — контекст для исполнения эффектов опции */
  readonly card?: Card;
  /** GD-018: «You may …» — выбор можно отклонить (declinePendingEffect).
   *  Mandatory-выборы отклонять нельзя. */
  readonly optional?: boolean;
}

/**
 * Действий за ход по правилам Unmatched: ровно 2
 * (манёвр / атака / scheme в любой комбинации, атаковать можно дважды).
 */
export const ACTIONS_PER_TURN = 2;

/**
 * Оставшиеся действия текущего игрока. Единственная точка дефолта
 * (паттерн getFighterMovement): легаси-сейвы/мусор (null, NaN, отрицательное,
 * строка) → ACTIONS_PER_TURN.
 */
export function getActionsRemaining(state: GameState): number {
  const n = Number(state.metadata.actionsRemaining);
  return Number.isInteger(n) && n >= 0 ? n : ACTIONS_PER_TURN;
}
