/**
 * Game Action Executor Service
 *
 * Единая точка входа для выполнения всех игровых действий в Unmatched.
 * Инкапсулирует логику выполнения действий с валидацией и изменением состояния.
 *
 * Все действия следуют единому паттерну:
 * 1. Валидация через GameRulesValidator
 * 2. Выполнение через соответствующий engine service
 * 3. Возврат результата с обновлённым состоянием
 */

import { Injectable, Logger, BadRequestException } from '@nestjs/common';
import { MetricsService } from '../../metrics/metrics.service';
// P3: единые engine-модели (GameState/GamePhase/CombatState) — value-импорт
// engine→games убран, рантайм-цикла модулей больше нет
import type {
  GameState,
  CombatState,
  HandCard,
  Card,
  PendingEffect,
  LastMovement,
  LastMovementMove,
  LastEffect,
  Position,
} from '../models';
import {
  GamePhase,
  CardType,
  EffectTiming,
  EffectType,
  FighterType,
  createEmptyBoardState,
  ACTIONS_PER_TURN,
  DEFENSE_TIMEOUT_SECONDS,
  RESOLVE_TIMEOUT_SECONDS,
  getActionsRemaining,
  getFighterAttackType,
} from '../models';
import {
  HeroAbilityRegistry,
  ValueModifierType,
  type ValueModifier,
  type AfterCombatContext,
} from '../abilities/hero-ability-registry';
import {
  CardEffectExecutorService,
  fighterNameMatches,
  overridesOpposingCombatValue,
  type EffectResult,
} from '../effects/card-effect-executor.service';
import { GameRulesValidator, bannerAllows } from '../validators/game-rules.validator';
import { CombatResolverService } from '../engine/combat-resolver.service';
import { MovementService } from '../engine/movement.service';
import { isCellPassable, isLivingFighter } from '../movement/traversal';
import { canonicalPath, cardBoost, computeReach, reachDistance } from '../movement/canonical-path';
import { ValueModifierService } from '../engine/value-modifier.service';
import { AdjacencyService } from '../engine/adjacency.service';
import { boardDistance, hasTopology } from '../engine/board-topology';
import { fogChoiceCells, fogPending, hasFog, isInvisibleMan, isOffBoard, resolveFogSelection } from '../engine/invisible-man';
import { DeckManagementService } from './deck-management.service';
import { applyTerminalState } from '../engine/terminal-state';
import { applyDamagePacket, beowulfRage, changeRage, damageFighter, damageOrOfferArchers, playerBeowulf } from '../engine/fighter-damage';
import { HYDE, isJekyllHyde, JEKYLL, openJekyllTurnChoice, setJekyllForm } from '../engine/jekyll-hyde';
import { openWukongTurnChoice, reviveClone, WUKONG_SLUG } from '../engine/wukong';
import { openGenieTurnChoice } from '../engine/genie';
import { answerHamletQuestion, hamletManeuverDraw, openHamletTurnChoice } from '../engine/hamlet';
import { optionalDrawPending } from '../effects/optional-draw';
import { hasGlamour, recoverGlamour, startTitaniaTurn } from '../engine/titania';
import { endExpansionTurn, resolveExpansionTurnChoice, startExpansionTurn } from '../engine/expansion-abilities';
import { finishPlayedTrick, isTrick, LOKI_TRICK_RECOVERY_OPTIONS, resolveTrickRecovery } from '../engine/loki';
import { resolvePandoraChoice } from '../engine/pandora';
import { addToCauldron, finishCauldronSpell, moveCombatCardToCauldron, offerSistersSpell, playerUsesCauldron, queueSistersSpellTarget, sistersSpellEffects } from '../engine/sisters';
import { addToShakespeareLine, flushShakespeareLine, shakespeareCompletionEffects } from '../engine/shakespeare';
import { validArcherDamage, yennengaDamagePending } from '../engine/yennenga';
import { isBasketDefenseCard, isLittleRed } from '../engine/little-red-basket';
import { stateShuffle } from '../engine/rng';
import { numberCardOptions } from '../effects/card-value-choice';
import { firstPendingPlacement, pendingDiscardSelection, pruneHeadPendingsWithoutTargets } from '../effects/pending-targets';
import { abilityConfigFor, abilityConfigOfPlayer } from '../abilities/ability-rules';
import { buildCombatEffectLog } from '../effects/combat-effect-log';
import type { CombatResolutionProgress } from '../engine/combat-progress';
// Residual-импорт engine→games: DTO-классы мутаций (runtime-импорт, но уже не
// value-критичный цикл — состояние/фазы идут из ../models). Перенос DTO — вне скоупа F3.
import {
  ManeuverDto,
  MoveFighterDto,
  AttackDto,
  PlayDefenseDto,
  PlaySchemeDto,
  ResolveCombatDto,
  EndTurnDto,
  PassDto,
  ToggleDoorDto,
} from '../../games/dto/gameplay.dto';

/**
 * SEL-01 / NET-2: следующий шаг многошагового выбора (CHOOSE_SPACE stage 2,
 * остаток CHOOSE_ONE при chooseCount > 1) — НОВЫЙ вопрос с новым id
 * `<корень>#<n>`, n ≥ 2. Повтор ответа на прежний шаг (потерянный ответ,
 * Game Tester) не находит свой id и отбивается STATE_CHANGED, а не
 * применяется к следующему шагу; восстановление клиента после потерянного
 * ответа видит, что его выбор закрыт. Корень до `#` не меняется: по нему
 * клиент узнаёт продолжение того же открытия (S09PendingPresenter).
 */
export function nextChoiceStepId(id: string): string {
  const match = /^(.*)#(\d+)$/.exec(id);
  return match ? `${match[1]}#${Number(match[2]) + 1}` : `${id}#2`;
}

/**
 * SEL-01: необязательный expectedSequenceNumber ответа на выбор (образец
 * BeginManeuverDto). Ответ, данный на другом seq, — ответ на устаревший
 * вопрос: STATE_CHANGED, ничего не применяется. Поэтому клиент может снять
 * лок восстановления, как только seq ушёл вперёд: его потерянная команда
 * либо уже применилась, либо будет отклонена.
 */
function staleChoiceAnswer(expected: number | null | undefined, state: GameState): ActionResult | null {
  // GraphQL отдаёт пропущенное nullable-поле как undefined, явный null — как null
  if (expected == null || expected === state.sequenceNumber) return null;
  return { success: false, error: 'State changed; reload before answering the choice', code: 'STATE_CHANGED' };
}

/**
 * Результат выполнения игрового действия
 */
export interface ActionResult {
  readonly success: boolean;
  readonly gameState?: GameState;
  readonly error?: string;
  /**
   * MS-T-06: machine code of a rejection (move-selection 02 §1.1). The
   * resolver forwards it as GraphQLError extensions.ruleCode; the message
   * text stays as it was for old clients and the web.
   */
  readonly code?: string;
  readonly metadata?: {
    readonly action: string;
    readonly performedAt: Date;
    readonly performedBy: string;
    readonly sequenceNumber: number;
    // playScheme: текст эффекта карты (для ручного применения в Game Tester)
    readonly effectText?: string;
    // playScheme: авто-применённые эффекты карты (best-effort, обычно пусто)
    readonly appliedEffects?: readonly EffectResult[];
    // Эффекты, требующие ручного применения (MOVE/PLACE/UNSUPPORTED) —
    // Game Tester печатает их в лог
    readonly manualEffects?: readonly string[];
    // resolveCombat: итог боя для лога
    readonly combatSummary?: {
      readonly finalAttack: number;
      readonly finalDefense: number;
      readonly attackerDamage: number;
      readonly defenderDamage: number;
      readonly attackerWon: boolean;
      readonly attackerCardCancelled: boolean;
      readonly defenderCardCancelled: boolean;
    };
  };
}

/**
 * Контекст выполнения действия
 */
export interface ActionContext {
  readonly userId: string;
  readonly gameId: string;
  readonly currentState: GameState;
  /** GD-026: системный вызов (серверный таймаут боя) — обходит запрет
   *  раннего резолва, но требует истёкшего combatInfo.timeoutAt. */
  readonly systemInitiator?: boolean;
  /** DET-2: the clock of this action. The rules read it instead of Date.now(),
   *  and the command journal records it, so a replay sees the same deadlines.
   *  Callers set it; without it the executor falls back to the wall clock. */
  readonly now?: Date;
}

/** The action's clock (ActionContext.now, else the wall clock). */
function actionNow(context: ActionContext): Date {
  return context.now ?? new Date();
}

/**
 * Параметры создания начального состояния игры
 */
export interface InitialGameStateParams {
  readonly gameId: string;
  readonly players: readonly {
    readonly userId: string;
    readonly heroId: string;
    readonly health: number;
    readonly maxHealth: number;
  }[];
  readonly boardId: string;
}

// Состояние боя (CombatState) перенесено в ../models/game-state.model —
// единый типизированный контракт metadata.combatInfo для executor'а и guard'ов

/**
 * MS-T-14: records the public movement trail (04 §4.3) on the FINAL state of
 * an action, so `seq` equals the sequenceNumber the client applies. Replaces
 * the previous trail; other actions leave it as it is.
 */
function withLastMovement(state: GameState, trail: Omit<LastMovement, 'seq'>): GameState {
  return {
    ...state,
    metadata: { ...state.metadata, lastMovement: { seq: state.sequenceNumber, ...trail } },
  };
}

/**
 * 2026-10-21 playtest F5c: records the public area-effect record (LastEffect)
 * on the FINAL state of a resolve, so `seq` equals the sequenceNumber the
 * client applies; `n` grows by one per record within the game.
 */
function withLastEffect(state: GameState, prev: GameState, record: Omit<LastEffect, 'n' | 'seq'>): GameState {
  return {
    ...state,
    metadata: {
      ...state.metadata,
      lastEffect: { n: (prev.metadata.lastEffect?.n ?? 0) + 1, seq: state.sequenceNumber, ...record },
    },
  };
}

@Injectable()
export class GameActionExecutorService {
  private readonly logger = new Logger(GameActionExecutorService.name);

  constructor(
    private readonly rulesValidator: GameRulesValidator,
    private readonly combatResolver: CombatResolverService,
    private readonly movementService: MovementService,
    private readonly valueModifier: ValueModifierService,
    private readonly adjacencyService: AdjacencyService,
    private readonly metrics: MetricsService,
    private readonly deckManagement: DeckManagementService,
    private readonly cardEffectExecutor: CardEffectExecutorService,
    private readonly abilityRegistry: HeroAbilityRegistry,
  ) {}

  /**
   * Способность героя разрешает BOOST атаки (R-15: King Arthur) — только если
   * играющий боец является HERO-бойцом этого героя (heroSlug/heroId совпадает
   * с ключом handler'а). Атака сайдкика (Merlin) способность не активирует.
   */
  private abilityBoostAllowed(
    fighter: { heroSlug?: string; heroId: string; type?: string } | undefined,
  ): boolean {
    if (!fighter) return false;
    const slug = fighter.heroSlug ?? fighter.heroId;
    const handler = this.abilityRegistry.getAny(slug) as
      | { allowsAttackBoost?: boolean; heroId?: string }
      | undefined;
    if (!handler?.allowsAttackBoost) return false;
    if (fighter.type !== undefined && fighter.type !== 'HERO') return false;
    return handler.heroId === slug;
  }

  /**
   * Передать ход следующему живому игроку.
   *
   * Фаза TURN_START исключена из продакшен-потока: ход сразу начинается
   * с ACTION_MANEUVER без автоматического добора карты.
   * Используется в executeEndTurn, executeResolveCombat и consumeAction
   * (авто-завершение хода после 2-го действия).
   *
   * ВАЖНО (контракт saveState): +1 к sequenceNumber только при incrementSeq=true —
   * тогда входное состояние должно приходить БЕЗ собственного инкремента.
   * incrementSeq=false — для вызова из consumeAction, где +1 уже сделало само действие.
   */
  /** GD-018: отложить передачу хода — очередь выборов ещё открыта. */
  private deferTurnEnd(
    state: GameState,
    incrementSeq: boolean,
    endEffectsApplied: boolean,
  ): GameState {
    return {
      ...state,
      sequenceNumber: state.sequenceNumber + (incrementSeq ? 1 : 0),
      metadata: {
        ...state.metadata,
        actionsRemaining: 0,
        pendingTurnEnd: { playerId: state.currentTurnPlayerId, endEffectsApplied },
      },
    };
  }

  /**
   * GD-018: общая точка дренирования после resolve/decline последнего выбора.
   * Очередь пуста →
   *  a) бой на паузе (combatResolutionProgress) → ре-вход в executeResolveCombat
   *     (seq и часы берём из команды выбора);
   *  b) отложенная передача хода (pendingTurnEnd) → advanceTurn с
   *     incrementSeq=false (+1 уже сделала сама мутация резолва) и
   *     endEffectsApplied из marker'а (не повторять TURN_END-хуки);
   *  c) иначе — состояние как есть (ход продолжается).
   * DE-016 (D-DE-11): сначала новая голова очереди без допустимых целей
   * снимается с заметкой skippedEffects — ввода без подсвеченной цели не ждём.
   */
  private async drainAfterChoice(
    resolvedChoice: GameState,
    context: ActionContext,
  ): Promise<GameState> {
    const { userId, gameId, currentState, now } = context;
    if (resolvedChoice.phase === GamePhase.GAME_OVER) return finishCauldronSpell(resolvedChoice);
    const previous = currentState.metadata.pendingEffects?.[0];
    let resolved = resolvedChoice;
    if (previous?.card && previous.nextSchemeEffects &&
        !resolved.metadata.pendingEffects?.some(choice => choice.id === previous.id)) {
      resolved = (await this.cardEffectExecutor.executeOnPlayEffects(
        resolved, previous.card, previous.playerId, previous.nextSchemeEffects,
      )).state;
    }
    resolved = pruneHeadPendingsWithoutTargets(resolved, this.adjacencyService);
    if ((resolved.metadata.pendingEffects?.length ?? 0) > 0) return resolved;
    resolved = finishCauldronSpell(resolved);
    if (resolved.metadata.pendingSchemeCardId) {
      resolved = this.finishPlayedCardDiscard(
        resolved, resolved.currentTurnPlayerId, resolved.metadata.pendingSchemeCardId,
      );
      resolved = { ...resolved, metadata: { ...resolved.metadata, pendingSchemeCardId: undefined } };
    }
    if (resolved.metadata.combatResolutionProgress) {
      const resumed = await this.executeResolveCombat({ gameId }, {
        userId, gameId, now, currentState: { ...resolved, sequenceNumber: currentState.sequenceNumber },
      });
      return resumed.success ? resumed.gameState! : resolved;
    }
    resolved = await this.resolveCompletedLines(resolved);
    if ((resolved.metadata.pendingEffects?.length ?? 0) > 0 || resolved.phase === GamePhase.GAME_OVER) return resolved;
    if (resolved.metadata.afterLoveManeuver) {
      const pendingManeuver = resolved.metadata.afterLoveManeuver;
      return { ...resolved, metadata: { ...resolved.metadata, pendingManeuver, afterLoveManeuver: undefined } };
    }
    if (resolved.metadata.pendingTurnEnd) {
      return this.advanceTurn(resolved, userId,
        /* incrementSeq */ false,
        resolved.metadata.pendingTurnEnd.endEffectsApplied ?? true);
    }
    return resolved;
  }

  private async resolveCompletedLines(state: GameState): Promise<GameState> {
    while (!(state.metadata.pendingEffects?.length)) {
      if (state.metadata.completedLinePlayerId) {
        state = flushShakespeareLine(state, state.metadata.completedLinePlayerId);
        state = { ...state, metadata: { ...state.metadata, completedLinePlayerId: undefined } };
      }
      const [line, ...remaining] = state.metadata.lineCompletions ?? [];
      if (!line) return state;
      const effects = shakespeareCompletionEffects(state, line);
      state = { ...state, metadata: { ...state.metadata, lineCompletions: remaining, completedLinePlayerId: line.playerId } };
      state = (await this.cardEffectExecutor.executeChosenEffects(state, effects, line.playerId, line.card, line)).state;
    }
    return state;
  }

  /** Finalize the discard of an in-play card previously recorded in the pile. */
  private finishPlayedCardDiscard(state: GameState, userId: string, cardId: string): GameState {
    const trick = finishPlayedTrick(state, userId, cardId);
    if (trick) return trick;
    const pile = state.discardPiles[userId];
    const card = pile?.find(candidate => candidate.id === cardId);
    if (!pile || !card || pile[pile.length - 1] === card) return state;
    return {
      ...state,
      discardPiles: {
        ...state.discardPiles,
        [userId]: [...pile.filter(candidate => candidate.id !== cardId), card],
      },
    };
  }

  /** Постоянные схемы на начале хода (Strength of the pack: Леший лечит 1 HP). */
  private startOngoingSchemes(state: GameState, playerId: string): GameState {
    const cards = state.metadata.ongoingSchemes?.[playerId];
    if (!cards?.length) return state;
    let next = state;
    for (const card of cards) {
      const hasLeshenHeal = card.effects?.some(
        e => e.type === EffectType.ONGOING_SCHEME && e.ongoingKind === 'LESHEN_STRENGTH_OF_THE_PACK',
      );
      if (!hasLeshenHeal) continue;
      next = {
        ...next,
        fighters: next.fighters.map(f =>
          f.ownerId === playerId && !f.isDefeated && f.health > 0 && fighterNameMatches(f.name, 'Ancient Leshen')
            ? { ...f, health: Math.min(f.maxHealth, f.health + 1) }
            : f,
        ),
      };
    }
    return next;
  }

  /** Проверка условий сброса постоянных схем в конце хода (Strength of the pack: сбросить, если нет Волков в зоне Лешего). */
  private endOngoingSchemes(state: GameState, playerId: string): GameState {
    const cards = state.metadata.ongoingSchemes?.[playerId];
    if (!cards?.length) return state;
    const kept: Card[] = [];
    const discarded: Card[] = [];
    for (const card of cards) {
      const isLeshenPack = card.effects?.some(
        e => e.type === EffectType.ONGOING_SCHEME && e.ongoingKind === 'LESHEN_STRENGTH_OF_THE_PACK',
      );
      if (!isLeshenPack) {
        kept.push(card);
        continue;
      }
      const leshen = state.fighters.find(
        f => f.ownerId === playerId && !f.isDefeated && f.health > 0 && !isOffBoard(f) &&
          fighterNameMatches(f.name, 'Ancient Leshen'),
      );
      const hasWolfInZone = Boolean(
        leshen &&
        state.fighters.some(
          f => f.ownerId === playerId && !f.isDefeated && f.health > 0 && !isOffBoard(f) &&
            fighterNameMatches(f.name, 'Wolf') &&
            this.adjacencyService.isInSameZone(state, leshen.position, f.position),
        ),
      );
      if (hasWolfInZone) kept.push(card);
      else discarded.push(card);
    }
    if (!discarded.length) return state;
    const nextOngoing = { ...(state.metadata.ongoingSchemes ?? {}) };
    if (kept.length) nextOngoing[playerId] = kept;
    else delete nextOngoing[playerId];
    return {
      ...state,
      discardPiles: {
        ...state.discardPiles,
        [playerId]: [...(state.discardPiles[playerId] ?? []), ...discarded],
      },
      metadata: {
        ...state.metadata,
        ongoingSchemes: Object.keys(nextOngoing).length ? nextOngoing : undefined,
      },
    };
  }

  private async advanceTurn(
    state: GameState,
    userId: string,
    incrementSeq = true,
    endEffectsApplied = false,
  ): Promise<GameState> {
    // GD-018 (ACC-008): открытая очередь выборов блокирует передачу хода —
    // истечение круга НЕ заменяет решение. Откладываем передачу через
    // persisted-marker pendingTurnEnd; hooks ещё не выполнялись.
    if ((state.metadata.pendingEffects?.length ?? 0) > 0) {
      return this.deferTurnEnd(state, incrementSeq, false);
    }

    // TURN_END-способности героя выполняются перед возможным выбором сброса,
    // поэтому extended-хук onTurnEnd встраивается ЗДЕСЬ — у
    // ЗАВЕРШАЮЩЕГО игрока, ДО снятия duration:'turn' эффектов и ДО
    // переключения currentTurnPlayerId. seq НЕ бампим отдельно: хук
    // «прицеплен» к той же передаче хода (+1 ниже), контракт saveState как у
    // turn-start. No-op для героев без onTurnEnd.
    const endingPlayerId = state.currentTurnPlayerId;
    if (!endEffectsApplied) {
      state = endExpansionTurn(await this.triggerHeroTurnEnd(state, endingPlayerId));
      state = this.endOngoingSchemes(state, endingPlayerId);
    }
    state = applyTerminalState(state);
    if (state.phase === GamePhase.GAME_OVER) {
      return { ...state, sequenceNumber: state.sequenceNumber + (incrementSeq ? 1 : 0) };
    }

    // GD-018: TURN_END-хук сам создал выборы — передача снова отложена,
    // но хуки уже выполнены (не повторять при возобновлении).
    if ((state.metadata.pendingEffects?.length ?? 0) > 0) {
      return this.deferTurnEnd(state, incrementSeq, true);
    }

    // Seven is an end-of-turn limit, never a draw limit. Keep the turn until
    // its owner selects exact instances; resume without replaying end effects.
    // Hero override: Michelangelo's maximum hand size is 3 (ABILITY_CONFIGS).
    const maxHand = this.getMaxHandSize(state, endingPlayerId);
    const excess = (state.handZones[endingPlayerId]?.cards.length ?? 0) - maxHand;
    if (excess > 0) {
      return { ...state, phase: GamePhase.TURN_END,
        sequenceNumber: state.sequenceNumber + (incrementSeq ? 1 : 0),
        metadata: { ...state.metadata, actionsRemaining: 0,
          pendingHandDiscard: { id: `discard:${state.turnCount}:${state.sequenceNumber}`, playerId: endingPlayerId, count: excess },
          lastActionAt: new Date(), lastActionBy: userId } };
    }

    // Находим следующего живого игрока по кругу
    const currentPlayerIndex = state.players.findIndex(
      (p) => p.userId === state.currentTurnPlayerId,
    );

    let nextPlayerIndex = (currentPlayerIndex + 1) % state.players.length;
    let attempts = 0;

    while (!state.players[nextPlayerIndex].isAlive && attempts < state.players.length) {
      nextPlayerIndex = (nextPlayerIndex + 1) % state.players.length;
      attempts++;
    }

    const nextPlayerId = state.players[nextPlayerIndex].userId;
    const isSamePlayer = nextPlayerId === state.currentTurnPlayerId;

    // Turn transfer itself never draws. Explicit hero hooks still may draw.
    const next = state;

    // Эффекты «до конца хода» (immobilized и т.п.) снимаются на передаче хода
    const fightersCleaned = next.fighters.map((f) =>
      f.effects.some((e) => e.duration === 'turn')
        ? { ...f, effects: f.effects.filter((e) => e.duration !== 'turn') }
        : f,
    );

    // Снапшот позиций на начало нового хода — условие MOVED_THIS_TURN
    // («started this turn in a different space»)
    const turnStartPositions = Object.fromEntries(
      fightersCleaned.map((f) => [f.id, { x: f.position.x, y: f.position.y }]),
    );
    const invisible = fightersCleaned.find(fighter => fighter.ownerId === nextPlayerId && isInvisibleMan(fighter));

    let started: GameState = {
      ...next,
      fighters: fightersCleaned,
      phase: GamePhase.ACTION_MANEUVER,
      currentTurnPlayerId: nextPlayerId,
      turnCount: isSamePlayer ? state.turnCount : state.turnCount + 1,
      sequenceNumber: incrementSeq ? state.sequenceNumber + 1 : state.sequenceNumber,
      metadata: {
        ...next.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        actionsRemaining: ACTIONS_PER_TURN, // новый ход — 2 действия
        actionsTakenThisTurn: undefined,
        startedOnFog: invisible ? hasFog(next.boardState, invisible.position) : undefined,
        pendingManeuver: undefined,
        pendingHandDiscard: undefined,
        turnStartPositions,
        // Per-turn флаги действий сбрасываются при передаче хода (TASK): у нового
        // активного игрока свежий ход — ещё не манёврил, не атаковал, не проигрывал.
        // Один общий набор флагов (за ход действует только один игрок).
        maneuveredThisTurn: false,
        fixedTurnCardValue: undefined,
        attackedThisTurn: false,
        lostCombatThisTurn: false,
        wonCombatThisTurn: false,
        combatDamageThisTurn: 0,
        // GD-018: отложенная передача выполнена — marker снят. Выборы больше
        // не протухают при передаче/возврате хода (удалённый circle-expiry
        // фильтр молча заменял решение игрока).
        pendingTurnEnd: undefined,
      },
    };

    // TURN_START-способности героя (TASK A): фаза TURN_START исключена из
    // потока, поэтому extended-хук onTurnStart встраивается ЗДЕСЬ — в
    // единственной точке, где у игрока реально начинается ход. Дизайн:
    //  - продакшен-поток зовёт ТОЛЬКО extended-диспетчер (мутирует GameState);
    //  - GameEvent[]-путь (triggerOnTurnStart) остаётся за логированием.
    // No-op-контракт: handler без onTurnStart (или вернувший state без
    // изменений — напр. ms-marvel, резерв) ничего не меняет и поток хода цел
    // (фаза остаётся ACTION_MANEUVER). seq НЕ инкрементируется отдельно —
    // мутация-хук «прицеплена» к той же передаче хода (контракт saveState).
    started = await this.triggerHeroTurnStart(started, nextPlayerId);
    started = this.startOngoingSchemes(started, nextPlayerId);
    started = openWukongTurnChoice(openJekyllTurnChoice(started));
    started = openGenieTurnChoice(started);
    started = startExpansionTurn(startTitaniaTurn(openHamletTurnChoice(started)));
    const vanished = started.fighters.filter(
      fighter => fighter.ownerId === nextPlayerId && !fighter.isDefeated && fighter.health > 0 && isOffBoard(fighter),
    );
    for (const fighter of vanished) {
      const drawAfterReturn = started.metadata.vanishedReturnDraw?.[fighter.id];
      const pending = fogPending(started, `fog-return:${fighter.id}:${started.turnCount}`, nextPlayerId,
        { mode: 'return', fighterId: fighter.id, ...(drawAfterReturn ? { drawAfterReturn } : {}) });
      if (pending) {
        const restDraw = started.metadata.vanishedReturnDraw
          ? Object.fromEntries(Object.entries(started.metadata.vanishedReturnDraw).filter(([id]) => id !== fighter.id))
          : undefined;
        started = {
          ...started,
          metadata: {
            ...started.metadata,
            pendingEffects: [pending, ...(started.metadata.pendingEffects ?? [])],
            ...(restDraw !== undefined
              ? { vanishedReturnDraw: Object.keys(restDraw).length ? restDraw : undefined }
              : {}),
          },
        };
      }
    }

    // TURN_START-способность могла нанести смертельный урон (damage-эффект):
    // герой противника повержен, его игрок isAlive=false. Пере-проверяем
    // game-over ПОСЛЕ хука — иначе игра «зависла» бы в ACTION_MANEUVER при
    // фактически побеждённом сопернике. No-op, если никто не умер (живых > 1):
    // обычный turn-start героев без урона оставляет фазу ACTION_MANEUVER.
    // seq НЕ бампим: «прицеплено» к той же передаче хода (+1 выше).
    started = this.checkAndApplyGameOver(started);

    return started;
  }

  /**
   * DE-016 (D-DE-11): hero hooks open choices directly (generic-hero-ability:
   * «move» of an ability). A choice opened on an EMPTY queue is its head at
   * once — drop it when it has no legal target, as applyOneEffect does for
   * card effects. On an open queue the drain checks the head later.
   */
  private pruneOpenedChoice(before: GameState, after: GameState): GameState {
    if ((before.metadata.pendingEffects?.length ?? 0) > 0) return after;
    return pruneHeadPendingsWithoutTargets(after, this.adjacencyService);
  }

  /**
   * Вызвать extended-хук onTurnStart героя текущего игрока (TASK A, infra).
   *
   * Слаг для реестра берём с бойца-героя игрока (heroSlug ?? heroId) — тот же
   * предикат, что в combat/turn-end путях. Возвращает (возможно) мутированный
   * GameState; для героев без хука — исходное состояние без изменений.
   * sequenceNumber не трогаем: вызывающий advanceTurn уже сделал свой +1.
   */
  private async triggerHeroTurnStart(
    state: GameState,
    playerId: string,
  ): Promise<GameState> {
    const heroFighter = state.fighters.find((f) => f.ownerId === playerId);
    if (!heroFighter) {
      return state;
    }
    const slug = heroFighter.heroSlug ?? heroFighter.heroId;
    return this.pruneOpenedChoice(state,
      await this.abilityRegistry.triggerOnTurnStartExtended(slug, state, playerId));
  }

  /**
   * Вызвать extended-хук onTurnEnd героя ЗАВЕРШАЮЩЕГО игрока (TASK, infra).
   *
   * Зеркало triggerHeroTurnStart: слаг бойца-героя игрока (heroSlug ?? heroId),
   * await extended-диспетчера triggerOnTurnEndExtended, замена state результатом.
   * Для героев без хука — исходное состояние без изменений. sequenceNumber не
   * трогаем: вызывающий advanceTurn делает свой +1 на передаче хода.
   */
  private async triggerHeroTurnEnd(
    state: GameState,
    playerId: string,
  ): Promise<GameState> {
    const heroFighter = state.fighters.find((f) => f.ownerId === playerId);
    if (!heroFighter) {
      return state;
    }
    const slug = heroFighter.heroSlug ?? heroFighter.heroId;
    if (hasGlamour(heroFighter, 'greed')) {
      const draw = optionalDrawPending({ id: `glamour-greed:${state.sequenceNumber}`, playerId, count: 1,
        text: 'Гламур жадности: можно взять карту' });
      return { ...state, metadata: { ...state.metadata, pendingEffects: [...(state.metadata.pendingEffects ?? []), draw] } };
    }
    return this.pruneOpenedChoice(state,
      await this.abilityRegistry.triggerOnTurnEndExtended(slug, state, playerId));
  }

  /**
   * Вызвать хук «после своей схемы» героя разыгравшего игрока (Michelangelo).
   * Зеркало triggerHeroTurnEnd; seq не трогаем — «прицеплено» к +1 схемы.
   */
  private async triggerHeroAfterScheme(
    state: GameState,
    playerId: string,
  ): Promise<GameState> {
    const heroFighter = state.fighters.find(
      (f) => f.ownerId === playerId && f.type === FighterType.HERO,
    );
    if (!heroFighter) {
      return state;
    }
    const slug = heroFighter.heroSlug ?? heroFighter.heroId;
    if (hasGlamour(heroFighter, 'rhyme')) {
      return { ...state, metadata: { ...state.metadata, actionsRemaining: getActionsRemaining(state) + 1 } };
    }
    return this.pruneOpenedChoice(state,
      await this.abilityRegistry.triggerOnAfterScheme(slug, state, playerId));
  }

  /**
   * Вызвать after-combat хук АТАКУЮЩЕГО героя (TASK, infra).
   *
   * Зеркало triggerHeroTurnEnd: слаг берём с АТАКУЮЩЕГО бойца
   * (heroSlug ?? heroId) — combatInfo.attackerId, даже если боец уже повержен
   * (объект остаётся в state.fighters с isDefeated=true). Если бойца в state
   * вовсе нет — no-op. await extended-диспетчера triggerOnAfterCombat, замена
   * state результатом. Для героев без хука — исходное состояние без изменений.
   * sequenceNumber не трогаем: «прицеплено» к инкременту резолва боя.
   */
  private async triggerHeroAfterCombat(
    state: GameState,
    ctx: AfterCombatContext,
  ): Promise<GameState> {
    const attackerFighter = state.fighters.find((f) => f.id === ctx.attackerFighterId);
    if (!attackerFighter) {
      return state;
    }
    const slug = attackerFighter.heroSlug ?? attackerFighter.heroId;
    return this.pruneOpenedChoice(state, await this.abilityRegistry.triggerOnAfterCombat(slug, state, {
      ...ctx, trigger: 'after-attack',
    }));
  }

  /**
   * Вызвать after-combat хук ЗАЩИЩАЮЩЕГОСЯ героя (defender-side, напр.
   * Spider-Sense). Зеркало triggerHeroAfterCombat, но слаг берём с
   * ЗАЩИЩАЮЩЕГОСЯ бойца (ctx.defenderFighterId). Тот же ctx (несёт
   * defenderPlayerId — цель defender-side эффектов). Generic-handler
   * обрабатывает 'after-defense' правила, применяя эффект к ctx.defenderPlayerId;
   * правила 'after-attack' защитника здесь не сработают (нет смысла). Если
   * защищающегося бойца в state нет — no-op. seq не трогаем.
   */
  private async triggerHeroAfterDefense(
    state: GameState,
    ctx: AfterCombatContext,
  ): Promise<GameState> {
    const defenderFighter = state.fighters.find((f) => f.id === ctx.defenderFighterId);
    if (!defenderFighter) {
      return state;
    }
    const slug = defenderFighter.heroSlug ?? defenderFighter.heroId;
    return this.pruneOpenedChoice(state, await this.abilityRegistry.triggerOnAfterCombat(slug, state, {
      ...ctx, trigger: 'after-defense',
    }));
  }

  /**
   * Применить РЕАКТИВНЫЕ on-move хуки героев после перемещения бойцов
   * (РЕАНИМИРОВАННЫЙ on-move через дифф позиций).
   *
   * Диффит позиции бойцов между stateBefore и stateAfter: для каждого бойца,
   * присутствующего в ОБОИХ состояниях, чья позиция изменилась (x или y) И
   * который НЕ повержен (в состоянии ПОСЛЕ), дёргает кросс-героевый
   * triggerOnFighterMoved (реагирует ДРУГОЙ герой, не двигающийся), протягивая
   * state через каждого сдвинувшегося бойца. ПОСЛЕ всех движений — единый
   * checkAndApplyGameOver (реактивный пинг мог добить героя). seq отдельно НЕ
   * бампим: «прицеплено» к инкременту вызывающего движения. No-op, если никто
   * не сдвинулся или ни один герой не реагирует.
   */
  private async applyMoveReactions(
    stateBefore: GameState,
    stateAfter: GameState,
    trails: LastMovementMove[] = [],
  ): Promise<GameState> {
    // Снимок позиций ДО движения по id бойца
    const beforePos = new Map(
      stateBefore.fighters.map((f) => [f.id, { x: f.position.x, y: f.position.y }]),
    );

    let next = stateAfter;
    // Список сдвинувшихся фиксируем по stateAfter (актуальные позиции/флаги)
    const movedIds = stateAfter.fighters
      .filter((f) => {
        const from = beforePos.get(f.id);
        if (!from) return false; // боец появился — не «движение»
        if (f.isDefeated) return false; // повержен — не реагируем на его движение
        if (f.heroSlug === WUKONG_SLUG && f.type === FighterType.MINION &&
            stateBefore.fighters.some(before => before.id === f.id && !isLivingFighter(before))) return false;
        return from.x !== f.position.x || from.y !== f.position.y;
      })
      .map((f) => f.id);

    for (const id of new Set([...trails.map(trail => trail.fighterId), ...movedIds])) {
      next = applyTerminalState(next);
      if (next.phase === GamePhase.GAME_OVER) break;
      let from = beforePos.get(id);
      const destination = next.fighters.find(f => f.id === id)?.position;
      if (!from || !destination) continue;
      const trailIndex = trails.findIndex(trail => trail.fighterId === id);
      const route = trails[trailIndex]?.path ?? [destination];
      for (const [index, to] of route.entries()) {
        const moved = next.fighters.find(f => f.id === id);
        if (!moved || !isLivingFighter(moved)) break;
        next = await this.abilityRegistry.triggerOnFighterMoved(next, moved, from, to);
        const after = next.fighters.find(f => f.id === id);
        if (after && !isLivingFighter(after)) {
          next = { ...next, fighters: next.fighters.map(f => f.id === id ? { ...f, position: to } : f) };
          if (trailIndex >= 0) trails[trailIndex] = { ...trails[trailIndex], path: route.slice(0, index + 1) };
          break;
        }
        if (next.phase === GamePhase.GAME_OVER) break;
        from = to;
      }
    }

    // Реактивный пинг мог нанести смертельный урон — пере-проверяем game-over.
    return this.abilityRegistry.triggerNewDefeats(stateBefore, next);
  }

  /**
   * Резолв отложенного эффекта (C2): игрок выбирает бойца/клетку для
   * MOVE/PLACE-эффекта карты (metadata.pendingEffects).
   * Действие НЕ тратится (эффект уже оплачен картой), seq +1.
   */
  async executeResolvePendingEffect(
    dto: {
      gameId: string;
      effectId: string;
      fighterId?: string;
      x?: number;
      y?: number;
      optionIndex?: number;
      cardIds?: string[];
      expectedSequenceNumber?: number;
    },
    context: ActionContext,
  ): Promise<ActionResult> {
    const stale = staleChoiceAnswer(dto.expectedSequenceNumber, context.currentState);
    if (stale) return stale;
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first', code: 'PENDING_CHOICE_OPEN' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over', code: 'GAME_OVER' };
    }
    try {
      const { userId, currentState } = context;
      const pending = (currentState.metadata.pendingEffects ?? []).find(
        (p) => p.id === dto.effectId,
      );
      if (!pending) {
        return {
          success: false,
          error: 'Отложенный эффект не найден (протух или уже резолвлен)',
          code: 'STATE_CHANGED',
        };
      }
      // GD-018: голова очереди — ВСЕГДА (не только в бою): выборы
      // выполняются строго последовательно, out-of-order отклоняется.
      if (currentState.metadata.pendingEffects?.[0]?.id !== pending.id) {
        return { success: false, error: 'Resolve the first pending choice first', code: 'STATE_CHANGED' };
      }
      if (pending.playerId !== userId) {
        return { success: false, error: 'Этот выбор принадлежит другому игроку' };
      }

      // --- CHOOSE_ONE: исполняем эффекты выбранной опции (без бойца/клетки) ---
      if (pending.type === 'CHOOSE_ONE') {
        return this.resolveChooseOne(pending, dto.optionIndex, context);
      }

      // --- TARGET_FIGHTER (S05): выбор цели для прямого урона («any one
      //     fighter in X's zone», способность Medusa). Клетка не нужна. ---
      if (pending.type === 'TARGET_FIGHTER') {
        return this.resolveTargetFighter(pending, dto.fighterId, context);
      }

      // --- DISCARD_CARDS (S05, Hiss and Slither / Clutching Claws): печатный
      //     сброс без «random» — карту выбирает СБРАСЫВАЮЩИЙ (владелец выбора).
      //     Ровно value instance id из СВОЕЙ руки; mandatory (decline запрещён). ---
      if (pending.type === 'DISCARD_CARDS') {
        return this.resolveDiscardCards(pending, dto.cardIds, context);
      }

      // --- BOOST_CHOICE (S05, Second Shot / Noble Sacrifice): optional буст
      //     боя картой из руки ПОСЛЕ reveal. Ровно ОДНА своя карта; её
      //     boostValue добавляется в боевую цепочку (DURING_COMBAT) и
      //     combatInfo; отказ — declinePendingEffect. ---
      if (pending.type === 'BOOST_CHOICE') {
        return this.resolveBoostChoice(pending, dto.cardIds, context);
      }

      // --- CHOOSE_SPACE (S06, Restless Spirits): stage 1 — клетка в зоне
      //     zoneFighterName; stage 2 — клетка, смежная с anchor; после stage 2
      //     — урон damage каждому вражескому бойцу обеих клеток + условный
      //     добор drawIfDefeated при ≥1 повержённом. ---
      if (pending.type === 'CHOOSE_SPACE') {
        return this.resolveChooseSpace(pending, dto.x, dto.y, context);
      }

      // --- DECK_TOP_PICK (S06, Prophecy): PICK — взять ровно value карт из
      //     revealedCards в руку; ORDER — задать порядок возврата остатка
      //     НАВЕРХ колоды. Ревалидация: только карты из revealedCards. ---
      if (pending.type === 'DECK_TOP_PICK') {
        return this.resolveDeckTopPick(pending, dto.cardIds, context);
      }
      if (pending.type === 'REVEALED_CARD_CHOICE') {
        return this.resolveRevealedCardChoice(pending, dto.cardIds ?? [], context);
      }

      // MOVE/PLACE требуют бойца и клетку
      if (!dto.fighterId || dto.x === undefined || dto.y === undefined) {
        return { success: false, error: 'MOVE/PLACE требует fighterId, x, y' };
      }

      const fighter = currentState.fighters.find((f) => f.id === dto.fighterId);
      if (pending.fighterIds && !pending.fighterIds.includes(dto.fighterId)) {
        return {
          success: false,
          error: 'This fighter is not a target of the pending effect',
          code: 'PENDING_WRONG_FIGHTER',
        };
      }
      // Revive-PLACE (Winged Frenzy: return a defeated Harpy) возвращает
      // ПОВЕРЖЕННОГО бойца — defeated разрешён ровно для этого pending-типа.
      if (!fighter || (fighter.health <= 0 && pending.restoreFullHealth !== true) || (fighter.isDefeated && pending.restoreFullHealth !== true)) {
        return {
          success: false,
          error: 'Боец не найден или повержен',
          code: fighter ? 'FIGHTER_DEFEATED' : 'FIGHTER_NOT_FOUND',
        };
      }

      // Чей боец двигается: свой (обычные MOVE) или противника
      // («Place the opposing fighter…»). Skirmish (anyOwner): ЛЮБОЙ боец из
      // списка эффекта — свой или чужой («choose one of the fighters in the
      // combat»); проверка владельца выключена.
      if (!pending.anyOwner &&
          (pending.targetsOpponent ? fighter.ownerId === userId : fighter.ownerId !== userId)) {
        return { success: false, error: 'Эффект двигает не этого бойца', code: 'PENDING_WRONG_FIGHTER' };
      }

      // Именное ограничение из текста карты («Move Daredevil…», «each Harpy»)
      if (pending.fighterName && !bannerAllows(pending.fighterName, fighter)) {
        return {
          success: false,
          error: `Эффект двигает только «${pending.fighterName}» (выбран ${fighter.name})`,
          code: 'PENDING_WRONG_FIGHTER',
        };
      }

      const target = { x: dto.x, y: dto.y };
      if (
        target.x < 0 ||
        target.y < 0 ||
        target.x >= currentState.boardState.width ||
        target.y >= currentState.boardState.height
      ) {
        return { success: false, error: 'Клетка вне доски', code: 'INVALID_POSITION' };
      }
      const cell = currentState.boardState.cells[target.y]?.[target.x];
      // GD-015-семантика isCellPassable: стены/препятствия/закрытые двери И
      // дыры сетки (undefined внутри границ) — непроходимы для MOVE/PLACE.
      if (!isCellPassable(cell)) {
        return { success: false, error: 'Клетка непроходима', code: 'INVALID_POSITION' };
      }
      const occupied = currentState.fighters.some(
        (f) => f.id !== fighter.id && isLivingFighter(f) && f.position.x === target.x && f.position.y === target.y,
      );
      if (occupied) {
        return { success: false, error: 'Клетка занята', code: 'POSITION_OCCUPIED' };
      }
      if (pending.type === 'PLACE' && pending.anchor &&
          !await this.adjacencyService.isAdjacent(currentState, pending.anchor, target)) {
        return { success: false, error: 'Клетка должна быть смежной', code: 'PLACE_NOT_ADJACENT' };
      }

      // MS-T-14: path of the public trail (04 §4.3) — the canonical path for
      // MOVE, the target cell for PLACE; [] when the fighter stays.
      const from = { x: fighter.position.x, y: fighter.position.y };
      const staysInPlace = target.x === from.x && target.y === from.y;
      if (!staysInPlace && fighter.effects.some(effect => effect.type === 'immobilized')) {
        return { success: false, error: 'Боец обездвижен до конца хода', code: 'FIGHTER_IMMOBILIZED' };
      }
      let trailPath: Position[] = [];
      if (pending.type === 'PLACE' && !staysInPlace) trailPath = [{ x: target.x, y: target.y }];

      if (pending.type === 'MOVE') {
        // Нулевой шаг легален для «up to N»: остаться на месте — валидный
        // резолв (mandatory-MOVE без достижимых свободных клеток не strand'ит).
        if (!staysInPlace) {
          // Дистанция эффекта (не movement бойца): союзники проходимы,
          // враги (относительно владельца двигаемого бойца) блокируют путь,
          // занятое назначение уже проверено выше. Winged Frenzy:
          // canPassThroughEnemies — враги НЕ блокируют путь, конечная клетка
          // всё равно свободна. MS-T-02: каноническая достижимость
          // movement/canonical-path (та же BFS, что была здесь через
          // getReachableCells + blockedPositions — property-тест сверяет их).
          const allowance = pending.value ?? 1;
          const reach = computeReach(currentState, fighter.id, allowance, {
            passThroughEnemies: Boolean(pending.canPassThroughEnemies),
            passThroughEnemySidekicks: pending.canPassThroughEnemySidekicks,
          });
          if (reachDistance(reach, target) === undefined) {
            return {
              success: false,
              error: `До клетки (${target.x}, ${target.y}) не добраться за ${allowance} шаг(ов)`,
              code: 'NOT_ENOUGH_MOVEMENT',
            };
          }
          // The end cell was checked free above (the rule of isFreeEndpoint),
          // so a reached target always has a canonical path (MS-D-05). Were it
          // ever missing, the trail would list no move (the client then takes
          // its own canonical path, 04 §4.6) — a trail never rejects a move.
          trailPath = canonicalPath(reach, currentState, target) ?? [];
        }
      }
      // PLACE: любая валидная свободная клетка. Зонное ограничение
      // (Winged Frenzy: «to any space in Medusa's zone», Disengage: «in this fighter's zone»)
      if (pending.zoneFighterId || pending.zoneFighterName) {
        const zoneAnchor = pending.zoneFighterId
          ? currentState.fighters.find((f) => f.id === pending.zoneFighterId)
          : currentState.fighters.find((f) =>
              (pending.type !== 'PLACE' || f.ownerId === pending.playerId) && fighterNameMatches(f.name, pending.zoneFighterName!),
            );
        if (!zoneAnchor || !this.adjacencyService.isInSameZone(currentState, zoneAnchor.position, target)) {
          return {
            success: false,
            error: `Клетка должна быть в зоне «${pending.zoneFighterName ?? zoneAnchor?.name ?? ''}»`,
            code: 'PLACE_OUTSIDE_ZONE',
          };
        }
      }
      if (pending.allowedCells && !pending.allowedCells.some(cell => cell.x === target.x && cell.y === target.y)) {
        return { success: false, error: 'Эта клетка не входит в допустимые цели', code: 'PLACE_OUTSIDE_ZONE' };
      }
      const combat = currentState.metadata.combatInfo;
      if (pending.reviveAsAttacker && (!combat || !fighter.isDefeated)) {
        return { success: false, error: 'Возвращение лучника больше недоступно', code: 'STATE_CHANGED' };
      }
      const summon = pending.wukongSummon;
      const replacesHero = summon?.replacesHero === true;
      if (summon) {
        const hero = currentState.fighters.find(candidate => candidate.id === summon.heroId);
        const clone = currentState.fighters.find(candidate => candidate.id === summon.cloneId);
        const valid = hero && hero.ownerId === userId && hero.heroSlug === WUKONG_SLUG &&
          hero.type === FighterType.HERO && isLivingFighter(hero) &&
          clone && clone.ownerId === userId && clone.heroSlug === WUKONG_SLUG &&
          clone.type === FighterType.MINION && !isLivingFighter(clone) &&
          (replacesHero ? fighter.id === hero.id && !staysInPlace &&
            this.adjacencyService.isInSameZone(currentState, hero.position, target)
            : fighter.id === clone.id && currentState.currentTurnPlayerId === userId &&
              await this.adjacencyService.isAdjacent(currentState, hero.position, target));
        if (!valid) {
          return { success: false, error: 'Призыв клона больше недоступен', code: 'STATE_CHANGED' };
        }
      }

      let newState: GameState = {
        ...currentState,
        sequenceNumber: currentState.sequenceNumber + 1,
        fighters: currentState.fighters.map((f) =>
          f.id === fighter.id
            ? summon && !replacesHero ? reviveClone(f, target)
            : pending.restoreFullHealth === true && f.isDefeated
              // Revive (return a defeated Harpy): identity сохраняется,
              // здоровье восстанавливается до maxHealth.
              ? { ...f, position: target, health: f.maxHealth, isDefeated: false }
              : { ...f, position: target, ...(pending.immobilizeAfterPlace && { effects: [...f.effects,
                { type: 'immobilized', duration: 'turn' as const }] }) }
            : replacesHero && f.id === summon?.cloneId ? reviveClone(f, from) : f,
        ),
        metadata: {
          ...currentState.metadata,
          ...(pending.reviveAsAttacker && combat && { combatInfo: { ...combat, attackerId: fighter.id } }),
          lastActionAt: new Date(),
          lastActionBy: userId,
          pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
            (p) => p.id !== pending.id,
          ),
        },
      };

      if (summon && !replacesHero) newState = applyDamagePacket(newState, summon.heroId, 1);

      if (pending.damagePerAdjacentAlly && !staysInPlace) {
        const adjacent = await Promise.all(newState.fighters.filter(candidate => candidate.id !== fighter.id &&
          candidate.ownerId === userId && isLivingFighter(candidate) &&
          fighterNameMatches(candidate.name, pending.damagePerAdjacentAlly!))
          .map(candidate => this.adjacencyService.isAdjacent(newState, candidate.position, target)));
        const damage = adjacent.filter(Boolean).length;
        if (damage) newState = damageOrOfferArchers(newState, fighter.id, damage);
      }
      if (pending.damagePassed && !staysInPlace) {
        for (const candidate of newState.fighters) {
          if (candidate.ownerId !== userId && isLivingFighter(candidate) &&
              trailPath.some(cell => cell.x === candidate.position.x && cell.y === candidate.position.y)) {
            newState = damageOrOfferArchers(newState, candidate.id, pending.damagePassed);
          }
        }
      }
      if (pending.damageAdjacentAfterPlace) {
        for (const candidate of newState.fighters) {
          if (candidate.id !== fighter.id && isLivingFighter(candidate) &&
              await this.adjacencyService.isAdjacent(newState, target, candidate.position)) {
            newState = damageOrOfferArchers(newState, candidate.id, pending.damageAdjacentAfterPlace);
          }
        }
      }

      // РЕАКТИВНЫЕ on-move хуки (РЕАНИМАЦИЯ): MOVE/PLACE-эффект сдвинул бойца —
      // диффим позиции (currentState ДО vs newState ПОСЛЕ) и даём ДРУГИМ героям
      // отреагировать. seq НЕ бампим: «прицеплено» к +1 резолва эффекта выше.
      const trails: LastMovementMove[] = trailPath.length && (!summon || replacesHero)
        ? [{ order: 0, fighterId: fighter.id, kind: pending.type === 'PLACE' ? 'PLACE' : 'MOVE', from, path: trailPath }]
        : [];
      newState = await this.applyMoveReactions(currentState, newState, trails);
      newState = await this.drainAfterChoice(newState, context);
      if (!summon || replacesHero) {
        // MS-T-14: the trail carries the final seq of this resolution (the drain
        // above does not add its own +1).
        newState = withLastMovement(newState, {
          playerId: userId,
          source: 'EFFECT',
          sourceRef: pending.id,
          boost: null,
          moves: trails,
        });
      }

      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'resolvePendingEffect',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
          effectText: pending.text,
        },
      };
    } catch (error) {
      this.logger.error(`Ошибка resolvePendingEffect: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  /**
   * GD-018 (ACC-008): отказ от OPTIONAL-выбора («You may …»).
   * Только голова очереди, только владелец, только optional — mandatory
   * отклонить нельзя. Убирает выбор, seq +1, затем общая точка дренирования
   * (продолжение боя / отложенная передача хода).
   */
  async executeDeclinePendingEffect(
    dto: { gameId: string; effectId: string; expectedSequenceNumber?: number },
    context: ActionContext,
  ): Promise<ActionResult> {
    const { currentState, userId } = context;
    const stale = staleChoiceAnswer(dto.expectedSequenceNumber, currentState);
    if (stale) return stale;
    if (currentState.metadata.pendingManeuver || currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if (applyTerminalState(currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    const pending = (currentState.metadata.pendingEffects ?? []).find(
      (p) => p.id === dto.effectId,
    );
    if (!pending) {
      return {
        success: false,
        error: 'Отложенный эффект не найден (протух или уже резолвлен)',
        code: 'STATE_CHANGED',
      };
    }
    if (currentState.metadata.pendingEffects?.[0]?.id !== pending.id) {
      return { success: false, error: 'Resolve the first pending choice first', code: 'STATE_CHANGED' };
    }
    if (pending.playerId !== userId) {
      return { success: false, error: 'Этот выбор принадлежит другому игроку' };
    }
    if (!pending.optional) {
      return { success: false, error: 'Этот выбор обязателен — его нельзя отклонить' };
    }

    let newState: GameState = {
      ...currentState,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...currentState.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    };
    if (pending.declineDraw) {
      newState = await this.deckManagement.drawCards(newState, pending.declineDraw.playerId, pending.declineDraw.count);
    }
    if (pending.declineFogPlayerId && pending.effectContext?.fighterId) {
      const fog = fogPending(newState, `${pending.id}-fog`, pending.declineFogPlayerId,
        { mode: 'source', fighterId: pending.effectContext.fighterId, all: true }, true);
      if (fog) newState = { ...newState, metadata: { ...newState.metadata, pendingEffects: [fog, ...(newState.metadata.pendingEffects ?? [])] } };
    }
    if (pending.declineChoice) {
      newState = { ...newState, metadata: { ...newState.metadata,
        pendingEffects: [pending.declineChoice, ...(newState.metadata.pendingEffects ?? [])] } };
    }
    if (pending.ignoreDefenseOnDecline) {
      const chain = currentState.metadata.combatEffectContinuation;
      if (chain?.stage !== 'ON_REVEAL') return { success: false, error: 'Бой больше не ждёт сброса', code: 'STATE_CHANGED' };
      newState = { ...newState, metadata: { ...newState.metadata,
        combatEffectContinuation: { ...chain, finalDefense: 0, defenseValueLocked: true, ignoreDefense: true } } };
    }
    if (pending.declineOpposingValue) {
      const chain = currentState.metadata.combatEffectContinuation;
      const combat = currentState.metadata.combatInfo;
      if (!chain || !combat) return { success: false, error: 'Выбор больше недоступен', code: 'STATE_CHANGED' };
      const delta = pending.declineOpposingValue.delta;
      const isDefender = combat.defenderId === userId;
      const continuation = isDefender ? { ...chain, finalDefense: chain.defenseValueLocked
        ? chain.finalDefense : Math.max(0, chain.finalDefense + delta) }
        : { ...chain, finalAttack: chain.attackValueLocked ? chain.finalAttack : Math.max(0, chain.finalAttack + delta) };
      newState = { ...newState, metadata: { ...newState.metadata, combatEffectContinuation: continuation } };
    }
    if (pending.reviveAsAttacker) {
      newState = { ...newState, metadata: { ...newState.metadata, actionsRemaining: getActionsRemaining(newState) + 1 } };
    }
    if (pending.cardChoice === 'DISCARD_SELECTED_OR_DAMAGE') {
      const card = pending.revealedCards?.[0];
      const stillInHand = card && currentState.handZones[userId]?.cards.some(candidate => candidate.id === card.id);
      if (stillInHand && pending.cardOwnerId === userId) {
        const fighters = newState.fighters.map(fighter => fighter.ownerId === userId &&
          [FighterType.HERO, FighterType.HUGE].includes(fighter.type) ? damageFighter(fighter, card.boostValue ?? 0) : fighter);
        newState = await this.abilityRegistry.triggerNewDefeats(newState, { ...newState, fighters });
      }
    }
    newState = await this.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'declinePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: pending.text,
      },
    };
  }

  /**
   * GD-026: детерминированный легальный DTO для обязательного выбора, когда
   * владелец офлайн и истёк дедлайн стадии. Только данные для
   * executeResolvePendingEffect — применение идёт ПРОИЗВОДСТВЕННЫМ
   * резолвером (никаких собственных эффектов). null = безопасного
   * авто-резолва нет (выбор остаётся за игроком).
   *
   * Политика по типам (детерминизм и приватность):
   * - CHOOSE_ONE → optionIndex 0 (первая опция);
   * - TARGET_FIGHTER → первый живой боец из допустимых целей (порядок
   *   targetFighterIds, иначе порядок fighters);
   * - DISCARD_CARDS → первые value карт руки владельца в хранимом порядке
   *   (сброс публичен по правилам, порядок колоды не раскрывается);
   * - DECK_TOP_PICK PICK → первые value из revealedCards (порядок reveal);
   *   ORDER → тождественная перестановка (порядок колоды не меняется и
   *   не раскрывается);
   * - MOVE → нулевой шаг (остаться на месте — легальный резолв «up to N»);
   * - PLACE / CHOOSE_SPACE → первая свободная проходимая клетка в
   *   row-major-порядке, удовлетворяющая зонным/смежным ограничениям
   *   (занятая доска без легальной клетки → null);
   * - BOOST_CHOICE mandatory → null: выбор карты из руки за игрока
   *   небезопасен (боевые решения не делаются сервером сверх правил).
   */
  async buildSystemPendingFallback(
    pending: PendingEffect,
    state: GameState,
  ): Promise<{
    fighterId?: string;
    x?: number;
    y?: number;
    optionIndex?: number;
    cardIds?: string[];
  } | null> {
    switch (pending.type) {
      case 'CHOOSE_ONE': {
        if (pending.lokiRecoveryCardId) return { optionIndex: LOKI_TRICK_RECOVERY_OPTIONS[0].index };
        if (!(pending.options?.length)) return null;
        return { optionIndex: 0 };
      }
      case 'TARGET_FIGHTER': {
        const candidates = pending.targetFighterIds
          ? state.fighters.filter((f) => pending.targetFighterIds!.includes(f.id))
          : [...state.fighters];
        const target = candidates.find((f) => isLivingFighter(f));
        return target ? { fighterId: target.id } : null;
      }
      case 'DISCARD_CARDS': {
        const hand = state.handZones[pending.playerId]?.cards ?? [];
        const { cards, count } = pendingDiscardSelection(hand, pending);
        if ((pending.discardForValue && count === 0) || cards.length < count) return null;
        return { cardIds: cards.slice(0, count).map(card => card.id) };
      }
      case 'BOOST_CHOICE': {
        return null;
      }
      case 'DECK_TOP_PICK': {
        const revealed = pending.revealedCards ?? [];
        if ((pending.mode ?? 'PICK') === 'PICK') {
          const need = pending.value ?? 2;
          if (revealed.length < need) return null;
          return { cardIds: revealed.slice(0, need).map((c) => c.id) };
        }
        return { cardIds: revealed.map((c) => c.id) };
      }
      case 'REVEALED_CARD_CHOICE': {
        const revealed = (pending.revealedCards ?? []).filter(card => !pending.selectableCardIds || pending.selectableCardIds.includes(card.id));
        const count = pending.value ?? 1;
        if (revealed.length < count) return null;
        return { cardIds: revealed.slice(0, count).map((card) => card.id) };
      }
      case 'CHOOSE_SPACE': {
        if (pending.fogChoice) return fogChoiceCells(state, pending.fogChoice)[0] ?? null;
        if (pending.stage !== 2) {
          const anchor = state.fighters.find((f) =>
            fighterNameMatches(f.name, pending.zoneFighterName ?? ''),
          );
          if (!anchor) return null;
          const cell = await this.firstFreePassableCell(state, (pos) =>
            this.adjacencyService.isInSameZone(state, anchor.position, pos),
          );
          return cell ? { x: cell.x, y: cell.y } : null;
        }
        const anchor = pending.anchor!;
        const cell = await this.firstFreePassableCell(state, (pos) =>
          this.adjacencyService.isAdjacent(state, anchor, pos),
        );
        return cell ? { x: cell.x, y: cell.y } : null;
      }
      case 'PLACE':
        return firstPendingPlacement(state, pending, this.adjacencyService);
      case 'MOVE': {
        const fighter = this.pickFallbackFighter(pending, state);
        if (!fighter) return null;
        // Нулевой шаг легален для «up to N» и не требует свободных клеток.
        return { fighterId: fighter.id, x: fighter.position.x, y: fighter.position.y };
      }
      default:
        return null;
    }
  }

  /** Первый боец, проходящий OWNERSHIP/banner/живость-валидацию резолвера. */
  private pickFallbackFighter(pending: PendingEffect, state: GameState) {
    const candidates = pending.fighterIds
      ? state.fighters.filter((f) => pending.fighterIds!.includes(f.id))
      : [...state.fighters];
    for (const f of candidates) {
      const dead = f.health <= 0 || f.isDefeated;
      if (dead && pending.restoreFullHealth !== true) continue;
      if (
        !pending.anyOwner &&
        (pending.targetsOpponent ? f.ownerId === pending.playerId : f.ownerId !== pending.playerId)
      ) {
        continue;
      }
      if (pending.fighterName && !bannerAllows(pending.fighterName, f)) continue;
      return f;
    }
    return undefined;
  }

  /** Row-major-скан первой проходимой свободной клетки под предикат. */
  private async firstFreePassableCell(
    state: GameState,
    predicate: (pos: { x: number; y: number }) => boolean | Promise<boolean>,
  ): Promise<{ x: number; y: number } | null> {
    for (let y = 0; y < state.boardState.height; y++) {
      for (let x = 0; x < state.boardState.width; x++) {
        const cell = state.boardState.cells[y]?.[x];
        if (!isCellPassable(cell)) continue;
        const occupied = state.fighters.some(
          (f) => isLivingFighter(f) && f.position.x === x && f.position.y === y,
        );
        if (occupied) continue;
        if (!(await predicate({ x, y }))) continue;
        return { x, y };
      }
    }
    return null;
  }

  /**
   * Резолв CHOOSE_ONE: исполняет эффекты выбранной опции через
   * cardEffectExecutor (вне боя). При chooseCount > 1 («choose 2 different
   * effects») остаётся pending с оставшимися опциями (выбранная удалена —
   * «different») под новым id шага (nextChoiceStepId). Действие НЕ
   * тратится, seq +1.
   */
  private async resolveChooseOne(
    pending: PendingEffect,
    optionIndex: number | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    if (pending.lokiRecoveryCardId) {
      const selected = LOKI_TRICK_RECOVERY_OPTIONS.find((option) => option.index === optionIndex);
      if (!selected) return { success: false, error: 'Выберите руку или верх колоды' };
      return this.resolveRosterChoice(pending, selected.index, context);
    }
    const options = pending.options ?? [];
    if (optionIndex === undefined || !Number.isInteger(optionIndex) || optionIndex < 0 || optionIndex >= options.length) {
      return {
        success: false,
        error: `Нужен валидный optionIndex (0..${Math.max(0, options.length - 1)})`,
      };
    }
    if (pending.numberChoice) {
      return this.resolveCardValueChoice(pending, optionIndex, context);
    }
    if (pending.jekyllFighterId || pending.yennengaDamage || pending.hamletQuestion || pending.sistersSpell
        || pending.hamletCycle || pending.glamourChoices || pending.sistersDeckTop || pending.cauldronRemedy
        || pending.expansionTurnChoice || pending.lokiInspect || pending.pandoraChoice) {
      return this.resolveRosterChoice(pending, optionIndex, context);
    }

    const chosenEffects = pending.optionEffects?.[optionIndex] ?? [];
    const applied = await this.cardEffectExecutor.executeChosenEffects(
      currentState,
      chosenEffects,
      userId,
      pending.card,
      pending.effectContext,
      pending.id,
    );

    const remainingCount = (pending.chooseCount ?? 1) - 1;
    const restPending: PendingEffect[] =
      remainingCount > 0
        ? [
            {
              ...pending,
              id: nextChoiceStepId(pending.id),
              chooseCount: remainingCount,
              options: options
                .filter((_, i) => i !== optionIndex)
                .map((o, i) => ({ index: i, label: o.label })),
              optionEffects: (pending.optionEffects ?? []).filter((_, i) => i !== optionIndex),
            },
          ]
        : [];

    let newState: GameState = {
      ...applied.state,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...applied.state.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        // выполненный CHOOSE_ONE убираем; вложенные pending (MOVE/PLACE из
        // опции) и остаток chooseCount сохраняем
        pendingEffects: applied.state.phase === GamePhase.GAME_OVER ? [] : [
          ...(applied.state.metadata.pendingEffects ?? []).filter((p) => p.id !== pending.id),
          ...restPending,
        ],
      },
    };

    const combatProgress = newState.metadata.combatResolutionProgress;
    const stage = newState.metadata.combatEffectContinuation?.stage;
    if (combatProgress && stage) {
      const field = stage === 'ON_REVEAL' ? 'reveal' : stage === 'DURING_COMBAT' ? 'calculation' : 'after';
      const saved = combatProgress[field];
      if (saved) newState = { ...newState, metadata: { ...newState.metadata,
        combatResolutionProgress: { ...combatProgress, [field]: {
          ...saved, appliedEffects: [...saved.appliedEffects, ...applied.appliedEffects],
          manualEffects: [...saved.manualEffects, ...applied.manualEffects],
        } },
      } };
    }

    if (chosenEffects.some(effect => effect.type === EffectType.SWAP_HOUDINI_COMBATANTS)) {
      newState = await this.applyMoveReactions(currentState, newState);
    }
    newState = await this.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: options[optionIndex].label,
        appliedEffects: applied.appliedEffects,
        manualEffects: applied.manualEffects,
      },
    };
  }

  private async resolveRosterChoice(pending: PendingEffect, index: number, context: ActionContext): Promise<ActionResult> {
    const { currentState: state, userId } = context;
    let changed: GameState = {
      ...state, sequenceNumber: state.sequenceNumber + 1,
      metadata: { ...state.metadata, lastActionAt: actionNow(context), lastActionBy: userId,
        pendingEffects: (state.metadata.pendingEffects ?? []).slice(1) },
    };
    if (pending.lokiInspect) {
      const { ownerId, cards, mode } = pending.lokiInspect;
      const hand = changed.handZones[ownerId];
      const picked = hand?.cards.find(card => card.id === cards[index] && card.id !== pending.effectContext?.card.id);
      if (!picked) return { success: false, error: 'Выбранной карты больше нет в руке', code: 'STATE_CHANGED' };
      if (mode === 'DISCARD') {
        changed = await this.deckManagement.discardCard(changed, ownerId, picked.id, userId);
      } else {
        const effectContext = pending.effectContext;
        const chooserHand = changed.handZones[userId];
        if (!effectContext?.combat || !chooserHand) return { success: false, error: 'Бой завершён', code: 'STATE_CHANGED' };
        if (isTrick(picked)) {
          changed = { ...changed, handZones: { ...changed.handZones,
            [ownerId]: { ...hand, cards: hand.cards.filter(card => card.id !== picked.id) },
            [userId]: { ...chooserHand, cards: [...chooserHand.cards, { ...picked, isVisible: false }] },
          } };
        }
        changed = (await this.cardEffectExecutor.executeChosenEffects(changed, [{
          id: `${pending.id}:boost`, timing: EffectTiming.DURING_COMBAT, type: EffectType.MODIFY_VALUE,
          value: picked.boostValue ?? 0, text: picked.nameRu || picked.name,
        }], userId, effectContext.card, effectContext)).state;
      }
    } else if (pending.pandoraChoice) {
      const reveal = resolvePandoraChoice(changed, userId, pending.pandoraChoice, index);
      if (!reveal) return { success: false, error: 'Выбор ящика Пандоры уже завершён', code: 'STATE_CHANGED' };
      changed = (await this.cardEffectExecutor.executeChosenEffects(reveal.state, reveal.effects, userId)).state;
      if (reveal.prompt && changed.phase !== GamePhase.GAME_OVER) {
        changed = { ...changed, metadata: { ...changed.metadata,
          pendingEffects: [...(changed.metadata.pendingEffects ?? []), reveal.prompt] } };
      }
    } else if (pending.lokiRecoveryCardId) {
      const answer = resolveTrickRecovery(changed, userId, pending.lokiRecoveryCardId, index);
      if (!answer) return { success: false, error: 'Карта уже недоступна', code: 'STATE_CHANGED' };
      changed = answer;
    } else if (pending.expansionTurnChoice) {
      const answer = resolveExpansionTurnChoice(changed, userId, pending.expansionTurnChoice, index);
      if (!answer) return { success: false, error: 'Выбор больше недоступен', code: 'STATE_CHANGED' };
      changed = answer;
    } else if (pending.cauldronRemedy) {
      if (index) {
        const cauldron = state.metadata.cauldrons?.[userId] ?? [];
        if (cauldron.length < index) return { success: false, error: 'В котле недостаточно карт', code: 'STATE_CHANGED' };
        changed = { ...changed, metadata: { ...changed.metadata, pendingEffects: [{
          id: `${pending.id}-cards`, type: 'REVEALED_CARD_CHOICE', playerId: userId, cardOwnerId: userId,
          cardChoice: 'DISCARD_FROM_CAULDRON', value: index, revealedCards: cauldron, text: 'Выберите карты для сброса из котла',
        }, ...(changed.metadata.pendingEffects ?? [])] } };
      }
    } else if (pending.sistersDeckTop) {
      const { ownerId, cardId, combatBoost } = pending.sistersDeckTop;
      const deck = changed.decks[ownerId];
      const card = deck?.drawPile[0];
      if (!card || card.id !== cardId) return { success: false, error: 'Верхняя карта изменилась', code: 'STATE_CHANGED' };
      if (!index) {
        changed = await this.deckManagement.drawCards(changed, ownerId, 1);
      } else {
        changed = addToCauldron({ ...changed, decks: { ...changed.decks,
          [ownerId]: { ...deck, drawPile: deck.drawPile.slice(1), topCard: deck.drawPile[1] },
        } }, ownerId, card);
        const chain = changed.metadata.combatEffectContinuation;
        if (combatBoost && chain?.stage === 'DURING_COMBAT') {
          const field = changed.metadata.combatInfo?.defenderId === ownerId ? 'finalDefense' : 'finalAttack';
          const locked = field === 'finalDefense' ? chain.defenseValueLocked : chain.attackValueLocked;
          if (!locked) changed = { ...changed, metadata: { ...changed.metadata,
            combatEffectContinuation: { ...chain, [field]: chain[field] + (card.boostValue ?? 0) },
          } };
        }
      }
    } else if (pending.glamourChoices) {
      const glamour = pending.glamourChoices[index];
      if (!glamour || !state.metadata.glamours?.[userId]?.discard.includes(glamour)) {
        return { success: false, error: 'Гламур больше недоступен', code: 'STATE_CHANGED' };
      }
      changed = recoverGlamour(changed, userId, glamour);
    } else if (pending.hamletCycle) {
      if (pending.hamletCycle === 'BOTTOM_COUNT' && index > 0) {
        const hand = changed.handZones[userId]?.cards ?? [];
        if (hand.length < index) return { success: false, error: 'В руке недостаточно карт', code: 'STATE_CHANGED' };
        changed = { ...changed, metadata: { ...changed.metadata, pendingEffects: [{
          id: `${pending.id}-cards`, type: 'REVEALED_CARD_CHOICE', playerId: userId, cardOwnerId: userId,
          cardChoice: 'BOTTOM_AND_DRAW', revealedCards: hand, value: index, text: 'Положите выбранные карты под колоду',
        }, ...(changed.metadata.pendingEffects ?? [])] } };
      } else {
        if (pending.hamletCycle === 'DRAW_COUNT') changed = await this.deckManagement.drawCards(changed, userId, index);
        changed = { ...changed, metadata: { ...changed.metadata, actionsRemaining: getActionsRemaining(changed) + 1 } };
      }
    } else if (pending.sistersSpell) {
      const spell = pending.sistersSpell.indexes[index];
      if (!pending.sistersSpell.free) changed = { ...changed, metadata: { ...changed.metadata, cauldronSpellOwner: userId } };
      changed = (await this.cardEffectExecutor.executeChosenEffects(changed, sistersSpellEffects(spell), userId)).state;
      if (changed.phase !== GamePhase.GAME_OVER) {
        changed = queueSistersSpellTarget(changed, userId, spell);
        if (pending.sistersSpell.left === 2) changed = offerSistersSpell(changed, userId, 1, spell);
      }
    } else if (pending.hamletQuestion) {
      const answer = answerHamletQuestion(changed, userId, index === 1);
      if (!answer) return { success: false, error: 'Выбор Гамлета больше недоступен', code: 'STATE_CHANGED' };
      changed = answer;
    } else if (pending.jekyllFighterId) {
      const form = pending.options?.[index]?.label;
      if ((form !== JEKYLL && form !== HYDE) || state.currentTurnPlayerId !== userId) {
        return { success: false, error: 'Form choice is no longer available', code: 'STATE_CHANGED' };
      }
      changed = setJekyllForm(changed, pending.jekyllFighterId, form);
    } else if (pending.yennengaDamage) {
      const packet = pending.yennengaDamage;
      const archerId = pending.damageArcherId;
      if (!archerId) return { success: false, error: 'Damage target is missing', code: 'STATE_CHANGED' };
      const allocation = index ? { ...packet.assigned, [archerId]: index } : (packet.assigned ?? {});
      if (!validArcherDamage(state, packet, allocation)) {
        return { success: false, error: 'Damage allocation is no longer available', code: 'STATE_CHANGED' };
      }
      const next = yennengaDamagePending(changed, { ...packet, assigned: allocation, visited: [...(packet.visited ?? []), archerId] });
      if (next) {
        changed = { ...changed, metadata: { ...changed.metadata, pendingEffects: [next, ...(changed.metadata.pendingEffects ?? [])] } };
      } else if (packet.combat) {
        const progress = state.metadata.combatResolutionProgress;
        if (!progress || progress.damage) return { success: false, error: 'Combat damage was already assigned', code: 'STATE_CHANGED' };
        changed = { ...changed, metadata: { ...changed.metadata,
          combatResolutionProgress: { ...progress, archerDamage: allocation } } };
      } else {
        changed = await this.abilityRegistry.triggerNewDefeats(state,
          applyDamagePacket(changed, packet.fighterId, packet.amount, allocation));
      }
    }
    const drained = await this.drainAfterChoice(changed, context);
    const abilityHero = pending.pandoraChoice === 'OPEN' ? 'pandora'
      : pending.expansionTurnChoice === 'blackbeard-action' && index === 1 ? 'blackbeard' : undefined;
    const gameState: GameState = abilityHero ? {
      ...drained, metadata: { ...drained.metadata, lastExpansionAbility: {
        heroSlug: abilityHero, playerId: userId, sequenceNumber: drained.sequenceNumber,
      } },
    } : drained;
    return { success: true, gameState, metadata: {
      action: 'resolvePendingEffect', performedAt: actionNow(context), performedBy: userId,
      sequenceNumber: gameState.sequenceNumber, effectText: pending.options?.[index]?.label,
    } };
  }

  private async resolveCardValueChoice(
    pending: PendingEffect,
    value: number,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState: state } = context;
    let combat = state.metadata.combatInfo;
    let queue = (state.metadata.pendingEffects ?? []).slice(1);
    if (pending.numberChoice === 'PREDICT_ATTACK') {
      if (!combat?.defenseFaceUp || userId !== combat.defenderId || state.metadata.combatResolutionProgress) {
        return { success: false, error: 'Окно прогноза закрыто', code: 'STATE_CHANGED' };
      }
      combat = { ...combat, predictedAttackValue: value };
    } else {
      const opponent = pending.cardOwnerId;
      const hand = opponent ? state.handZones[opponent] : undefined;
      if (!opponent || !hand) return { success: false, error: 'Рука соперника недоступна', code: 'STATE_CHANGED' };
      const matching = hand.cards.filter(card => card.attackValue === value || card.defenseValue === value);
      const matched = matching.length > 0;
      if (hand.cards.length > 0) {
        queue = [{
          id: nextChoiceStepId(pending.id),
          type: 'REVEALED_CARD_CHOICE',
          playerId: matched ? opponent : userId,
          cardOwnerId: opponent,
          cardChoice: matched ? 'DISCARD_OWN_AND_DAMAGE_HERO' : 'INSPECT_OPPONENT_HAND',
          value: matched ? 1 : 0,
          revealedCards: matched ? matching : hand.cards,
          text: matched ? `Сбросьте карту со значением ${value}` : `В руке соперника нет карт со значением ${value}`,
        }, ...queue];
      }
    }
    const next = await this.drainAfterChoice({
      ...state,
      sequenceNumber: state.sequenceNumber + 1,
      metadata: {
        ...state.metadata, combatInfo: combat, pendingEffects: queue, lastActionAt: new Date(), lastActionBy: userId,
      },
    }, context);
    return {
      success: true,
      gameState: next,
      metadata: {
        action: 'resolvePendingEffect', performedAt: new Date(), performedBy: userId,
        sequenceNumber: next.sequenceNumber, effectText: pending.text,
      },
    };
  }

  /**
   * Резолв TARGET_FIGHTER (S05): выбор цели для прямого урона — «any one
   * fighter in X's zone» (A Momentary Glance), способность Medusa.
   * Цель РЕВАЛИДИРУЕТСЯ на резолве (могла пасть между созданием и выбором).
   * Урон применяется иммутабельно, terminal-состояние пересчитывается,
   * pending снимается, затем drainAfterChoice.
   */
  private async resolveTargetFighter(
    pending: PendingEffect,
    fighterId: string | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    if (!fighterId) {
      return { success: false, error: 'Нужен fighterId — цель урона' };
    }
    // РеVALIDATION: список целей и жива ли цель СЕЙЧАС
    if (pending.targetFighterIds && !pending.targetFighterIds.includes(fighterId)) {
      return { success: false, error: 'Боец не входит в допустимые цели' };
    }
    const target = currentState.fighters.find((f) => f.id === fighterId);
    if (!target || !isLivingFighter(target)) {
      return { success: false, error: 'Цель не найдена или повержена' };
    }
    if (pending.swap) {
      const swap = pending.swap;
      const source = currentState.fighters.find(f => f.id === swap.fighterId && f.ownerId === userId);
      const combat = currentState.metadata.combatInfo;
      if (!source || !isLivingFighter(source) || source.id === target.id ||
          (swap.allyOnly && target.ownerId !== userId) ||
          (swap.redirectDefense && combat?.targetFighterId !== source.id) ||
          [source, target].some(f => f.effects.some(effect => effect.type === 'immobilized')) ||
          (swap.fromGlamour ? !hasGlamour(source, 'jealousy') || !hasGlamour(target, 'jealousy')
            : !await this.adjacencyService.isAdjacent(currentState, source.position, target.position))) {
        return { success: false, error: 'Боец недоступен для обмена', code: 'STATE_CHANGED' };
      }
      const swapped: GameState = {
        ...currentState,
        sequenceNumber: currentState.sequenceNumber + 1,
        fighters: currentState.fighters.map(fighter => fighter.id === source.id
          ? { ...fighter, position: target.position }
          : fighter.id === target.id ? { ...fighter, position: source.position } : fighter),
        metadata: {
          ...currentState.metadata,
          lastActionAt: actionNow(context),
          lastActionBy: userId,
          pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(effect => effect.id !== pending.id),
          ...(swap.redirectDefense && combat && { combatInfo: { ...combat, targetFighterId: target.id } }),
        },
      };
      const reacted = await this.applyMoveReactions(currentState, swapped);
      return { success: true, gameState: await this.drainAfterChoice(reacted, context) };
    }
    const damage = pending.damage ?? 0;
    const healed = (pending.heal ?? 0) > 0;
    const owner = pending.playerId;
    const pile = currentState.discardPiles[owner] ?? [];
    const hand = currentState.handZones[owner];
    let newState = damageOrOfferArchers({
      ...currentState,
      fighters: healed ? currentState.fighters.map(fighter => fighter.id === target.id
        ? { ...fighter, health: Math.min(fighter.maxHealth, fighter.health + pending.heal!) }
        : fighter) : currentState.fighters,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...currentState.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    }, fighterId, damage);
    if (pending.healAttackerOnDamageId && newState.fighters.some(fighter => fighter.id === fighterId && fighter.health < target.health)) {
      newState = { ...newState, fighters: newState.fighters.map(fighter => fighter.id === pending.healAttackerOnDamageId && isLivingFighter(fighter)
        ? { ...fighter, health: Math.min(fighter.maxHealth, fighter.health + 1) } : fighter) };
    }
    const remainingTargets = (pending.targetFighterIds ?? []).filter(id => id !== fighterId);
    if ((pending.damageTargetsRemaining ?? 0) > 1 && remainingTargets.length) {
      newState = { ...newState, metadata: { ...newState.metadata, pendingEffects: [
        ...(newState.metadata.pendingEffects ?? []), { ...pending, id: `${pending.id}-${newState.sequenceNumber}`,
          targetFighterIds: remainingTargets, damageTargetsRemaining: pending.damageTargetsRemaining! - 1 },
      ] } };
    }
    const recovered = pending.recoverCardOnDefeatId && newState.fighters.find(f => f.id === fighterId)?.health === 0
      ? pile.find(card => card.id === pending.recoverCardOnDefeatId) : undefined;
    if (recovered && hand) {
      newState = { ...newState, handZones: { ...newState.handZones,
        [owner]: { ...hand, cards: [...hand.cards, { ...recovered, isVisible: true }] } },
        discardPiles: { ...newState.discardPiles, [owner]: pile.filter(card => card.id !== recovered.id) } };
    }

    newState = await this.abilityRegistry.triggerNewDefeats(currentState, newState);
    // Dracula: «If you do, draw a card» — добор только после нанесённого урона
    const drawn = pending.drawAfterDamage ?? 0;
    if (drawn > 0 && newState.phase !== GamePhase.GAME_OVER) {
      newState = applyTerminalState(await this.deckManagement.drawCards(newState, pending.playerId, drawn));
    }

    newState = await this.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [
          {
            success: true,
            effectId: pending.id,
            targetIds: [fighterId],
            valueApplied: damage,
            message: `DAMAGE ${damage} → ${target.name}`,
          },
          ...(drawn > 0
            ? [{
                success: true,
                effectId: `${pending.id}-draw`,
                targetIds: [pending.playerId],
                valueApplied: drawn,
                message: `DRAW ${drawn}`,
              }]
            : []),
        ],
      },
    };
  }

  /** Shared hero-based terminal boundary; does not advance sequence. */
  private checkAndApplyGameOver(state: GameState): GameState {
    return applyTerminalState(state);
  }

  /**
   * Резолв DISCARD_CARDS (S05): владелец выбора («Your opponent discards 1
   * card.» — сбрасывающий оппонент) называет ровно value instance id из СВОЕЙ
   * руки. Карты уходят в его сброс, pending снимается, seq +1, боевая цепочка
   * (если выбор родился в AFTER_COMBAT) продолжается через drainAfterChoice.
   */
  private async resolveDiscardCards(
    pending: PendingEffect,
    cardIds: string[] | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    const hand = currentState.handZones[userId]?.cards ?? [];
    const selected = cardIds ?? [];
    const requested = pending.value ?? 1;
    const limit = pending.optional ? requested : Math.min(requested, hand.length);
    const count = pending.discardForValue ? selected.length : limit;
    const recovered = pending.recoverCardAfterDiscardId
      ? (currentState.discardPiles[userId] ?? []).find(card => card.id === pending.recoverCardAfterDiscardId)
      : undefined;
    if (pending.recoverCardAfterDiscardId && !recovered) {
      return { success: false, error: 'Карта для возврата больше недоступна', code: 'STATE_CHANGED' };
    }
    if (
      !Array.isArray(selected) ||
      (pending.discardForValue && (count < 1 || count > limit)) ||
      selected.length !== count ||
      new Set(selected).size !== count ||
      selected.some(id => pending.selectableCardIds && !pending.selectableCardIds.includes(id)) ||
      selected.some((id) => !hand.some((c) => c.id === id))
    ) {
      return {
        success: false,
        error: `Выберите ровно ${count} карты (по instance id) из своей руки`,
      };
    }

    let next = currentState;
    for (const id of selected) {
      next = await this.deckManagement.discardCard(next, userId, id, pending.discardCausedBy);
    }
    if (recovered) {
      const ownerHand = next.handZones[userId];
      next = {
        ...next,
        discardPiles: { ...next.discardPiles, [userId]: (next.discardPiles[userId] ?? []).filter(card => card.id !== recovered.id) },
        handZones: { ...next.handZones, [userId]: { ...ownerHand, cards: [...ownerHand.cards, { ...recovered, isVisible: true }] } },
      };
    }
    const gain = pending.gainActionsOnDiscard;
    if (gain) {
      if (next.currentTurnPlayerId !== userId) {
        return { success: false, error: 'Дополнительное действие больше недоступно', code: 'STATE_CHANGED' };
      }
      next = { ...next, metadata: { ...next.metadata, actionsRemaining: getActionsRemaining(next) + gain } };
    }
    if (pending.damageChoiceAfterDiscard) {
      next = { ...next, metadata: { ...next.metadata,
        pendingEffects: [pending.damageChoiceAfterDiscard, ...(next.metadata.pendingEffects ?? [])] } };
    }
    if (pending.discardForValue) {
      const chain = next.metadata.combatEffectContinuation;
      if (!chain || chain.stage !== 'DURING_COMBAT') return { success: false, error: 'Бой больше не ждёт сброса', code: 'STATE_CHANGED' };
      const attackSide = next.fighters.some(fighter => fighter.id === next.metadata.combatInfo?.attackerId && fighter.ownerId === userId);
      const field = attackSide ? 'finalAttack' : 'finalDefense';
      const locked = attackSide ? chain.attackValueLocked : chain.defenseValueLocked;
      next = { ...next, metadata: { ...next.metadata,
        combatEffectContinuation: { ...chain, [field]: chain[field] + (locked ? 0 : count * (pending.discardValuePerCard ?? 1)) } } };
    }

    let newState: GameState = {
      ...next,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...next.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (next.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    };

    newState = await this.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [
          {
            success: true,
            effectId: pending.id,
            targetIds: [userId],
            valueApplied: count,
            message: `DISCARD ${count} (выбор сбрасывающего)`,
          },
        ],
      },
    };
  }

  /**
   * Резолв BOOST_CHOICE (S05): optional буст боя («You may BOOST this
   * attack/defense», Second Shot / Noble Sacrifice) — владелец называет ровно
   * ОДНУ карту СВОЕЙ руки. Ревалидация атомарна (валидация ДО мутаций):
   * чужая карта / не из руки / не одна → отказ без изменений состояния.
   * Применение: карта → в сброс владельца; её boostValue — в
   * combatEffectContinuation (finalAttack атакующего / finalDefense
   * защитника — сторона по combatInfo) и в combatInfo (boostValue +
   * cardBoostCardId). pending снимается, seq +1, приостановленный расчёт
   * урона продолжается через drainAfterChoice.
   */
  private async resolveBoostChoice(
    pending: PendingEffect,
    cardIds: string[] | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    const combatInfo = currentState.metadata.combatInfo;
    const continuation = currentState.metadata.combatEffectContinuation;
    if (!combatInfo || !continuation) {
      return { success: false, error: 'Нет боя — BOOST-выбор протух' };
    }
    const hand = currentState.handZones[userId]?.cards ?? [];
    if (
      !Array.isArray(cardIds) ||
      cardIds.length !== 1 ||
      new Set(cardIds).size !== 1 ||
      !hand.some((c) => c.id === cardIds[0])
    ) {
      return { success: false, error: 'Выберите ровно одну карту (instance id) из своей руки' };
    }
    const card = hand.find((c) => c.id === cardIds[0])!;
    if (isTrick(card)) return { success: false, error: 'Карты TRICK нельзя использовать для усиления' };
    const boost = card.boostValue ?? 0;
    const rageCost = pending.rageCost ?? 0;
    const beowulf = rageCost ? playerBeowulf(currentState, userId) : undefined;
    if (rageCost && (!beowulf || beowulfRage(beowulf) < rageCost)) {
      return { success: false, error: 'Недостаточно ярости для усиления' };
    }

    let next = await this.deckManagement.discardCard(currentState, userId, card.id);
    if (rageCost) next = changeRage(next, userId, -rageCost);

    // Сторона выбора: владелец атакующего бойца бустит attack, иначе defense.
    // BOOST_CHOICE рождается только в paused-стадии боевой цепочки, поэтому
    // continuation для живого выбора гарантированно существует (guard убран).
    const attackerOwner = currentState.fighters.find((f) => f.id === combatInfo.attackerId)?.ownerId;
    const isAttackerSide = attackerOwner === userId;

    const field = isAttackerSide ? 'finalAttack' : 'finalDefense';
    const locked = isAttackerSide ? continuation.attackValueLocked : continuation.defenseValueLocked;
    next = {
      ...next,
      metadata: {
        ...next.metadata,
        combatEffectContinuation: {
          ...continuation,
          [field]: continuation[field] + (locked ? 0 : boost),
        },
      },
    };

    next = {
      ...next,
      metadata: {
        ...next.metadata,
        combatInfo: {
          ...next.metadata.combatInfo!,
          ...(continuation.stage === 'ON_REVEAL'
            ? isAttackerSide
              ? { revealedAttackBoost: (combatInfo.revealedAttackBoost ?? 0) + boost }
              : { revealedDefenseBoost: (combatInfo.revealedDefenseBoost ?? 0) + boost }
            : { boostValue: (combatInfo.boostValue ?? 0) + boost }),
          cardBoostCardId: card.id,
          spentBoostCardIds: { ...combatInfo.spentBoostCardIds,
            [userId]: [...(combatInfo.spentBoostCardIds?.[userId] ?? []), card.id] },
        },
      },
    };

    let newState: GameState = {
      ...next,
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...next.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (next.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    };

    newState = await this.applyBoostedCard(newState, card, userId);
    newState = await this.drainAfterChoice(newState, context);

    return {
      success: true,
      gameState: newState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: newState.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [
          {
            success: true,
            effectId: pending.id,
            targetIds: [userId],
            valueApplied: boost,
            message: `BOOST +${boost} («${card.name}» ${isAttackerSide ? '→ атака' : 'защита'})`,
          },
        ],
      },
    };
  }

  private async applyBoostedCard(state: GameState, card: Card, playerId: string): Promise<GameState> {
    const effects = card.effects?.filter(effect => effect.timing === EffectTiming.ON_BOOST) ?? [];
    if (!effects.length) return state;
    return (await this.cardEffectExecutor.executeChosenEffects(state, effects, playerId, card)).state;
  }

  /**
   * Резолв CHOOSE_SPACE (S06 GD-022, Restless Spirits): stage 1 — клетка в
   * зоне named-бойца (ревалидация: якорь жив на доске, клетка в зоне);
   * выбрав, pending заменяется на stage 2 (клетка, смежная с anchor).
   * Stage 2 применяет damage каждому живому ВРАЖЕСКОМУ (относительно
   * владельца эффекта) бойцу в обеих клетках; при ≥1 повержённом этим
   * уроном — добор drawIfDefeated (истощение — внутри drawCards, R-04/R-05).
   * terminal-состояние пересчитывается, seq +1, drainAfterChoice.
   */
  private async resolveChooseSpace(
    pending: PendingEffect,
    x: number | undefined,
    y: number | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    if (x === undefined || y === undefined) {
      return { success: false, error: 'CHOOSE_SPACE требует x, y' };
    }
    const target = { x, y };
    if (pending.fogChoice) {
      let resolved = resolveFogSelection(currentState, pending, target);
      if (!resolved) return { success: false, error: 'Эта клетка недоступна для эффекта тумана', code: 'INVALID_POSITION' };
      if (pending.fogChoice.mode === 'return' && pending.fogChoice.drawAfterReturn) {
        resolved = await this.deckManagement.drawCards(resolved, userId, pending.fogChoice.drawAfterReturn);
      }
      const applied = await this.applyMoveReactions(currentState, {
        ...resolved, sequenceNumber: currentState.sequenceNumber + 1,
        metadata: { ...resolved.metadata, lastActionAt: new Date(), lastActionBy: userId },
      });
      const gameState = await this.drainAfterChoice(applied, context);
      return { success: true, gameState, metadata: {
        action: 'resolvePendingEffect', performedAt: new Date(), performedBy: userId,
        sequenceNumber: gameState.sequenceNumber, effectText: pending.text,
      } };
    }
    if (
      target.x < 0 || target.y < 0 ||
      target.x >= currentState.boardState.width || target.y >= currentState.boardState.height
    ) {
      return { success: false, error: 'Клетка вне доски' };
    }
    const cell = currentState.boardState.cells[target.y]?.[target.x];
    if (!isCellPassable(cell)) {
      return { success: false, error: 'Клетка непроходима' };
    }

    if (pending.stage !== 2) {
      // --- Stage 1: клетка в зоне named-бойца ---
      const zoneAnchor = currentState.fighters.find((f) =>
        fighterNameMatches(f.name, pending.zoneFighterName ?? ''),
      );
      if (!zoneAnchor || !this.adjacencyService.isInSameZone(currentState, zoneAnchor.position, target)) {
        return { success: false, error: `Клетка должна быть в зоне «${pending.zoneFighterName}»` };
      }
      // Замена головы очереди на stage 2 (одна мутация = +1 seq) — новый
      // вопрос под новым id шага (SEL-01, nextChoiceStepId)
      const nextPending: PendingEffect = {
        ...pending,
        id: nextChoiceStepId(pending.id),
        stage: 2,
        anchor: target,
        zoneFighterName: undefined,
        text: `${pending.text} — теперь выберите смежную клетку`,
      };
      const newState: GameState = {
        ...currentState,
        sequenceNumber: currentState.sequenceNumber + 1,
        metadata: {
          ...currentState.metadata,
          lastActionAt: new Date(),
          lastActionBy: userId,
          pendingEffects: [
            nextPending,
            ...(currentState.metadata.pendingEffects ?? []).slice(1),
          ],
        },
      };
      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'resolvePendingEffect',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
          effectText: pending.text,
          appliedEffects: [{
            success: true, effectId: pending.id, targetIds: [userId],
            message: `Выбрана клетка (${target.x}, ${target.y})`,
          }],
        },
      };
    }

    // --- Stage 2: клетка, смежная с anchor; урон по обеим клеткам ---
    const anchor = pending.anchor!;
    if (!await this.adjacencyService.isAdjacent(currentState, anchor, target)) {
      return { success: false, error: 'Клетка должна быть смежной с выбранной ранее' };
    }
    const damage = pending.damage ?? 0;
    const cells = new Set([`${anchor.x}:${anchor.y}`, `${target.x}:${target.y}`]);
    const targets = currentState.fighters.filter(
      (f) =>
        f.ownerId !== userId && !f.isDefeated && f.health > 0 &&
        cells.has(`${f.position.x}:${f.position.y}`),
    );

    const defeatedBefore = new Set(
      currentState.fighters.filter((f) => f.isDefeated).map((f) => f.id),
    );
    let nextState: GameState = applyTerminalState({
      ...currentState,
      // Одна мутация = +1 seq (как stage 1 и все прочие резолвы головы):
      // без инкремента saveState падает на optimistic-проверке
      // «existing !== state - 1» («Expected N, got N»).
      sequenceNumber: currentState.sequenceNumber + 1,
      fighters: currentState.fighters.map((f) =>
        targets.some(t => t.id === f.id) ? damageFighter(f, damage) : f,
      ),
      metadata: {
        ...currentState.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    });
    // Повержённые ИМЕННО этим уроном (не добор от чужих поверженных ранее)
    const defeatedByEffect = nextState.fighters.some(
      (f) => !defeatedBefore.has(f.id) && f.isDefeated && targets.some((t) => t.id === f.id),
    );
    const applied = [{
      success: true, effectId: pending.id,
      targetIds: targets.map((t) => t.id),
      valueApplied: damage,
      message: targets.length
        ? `ZONE_AREA_DAMAGE ${damage} → ${targets.map((t) => t.name).join(', ')}`
        : 'В выбранных клетках нет вражеских бойцов',
    }];
    nextState = await this.abilityRegistry.triggerNewDefeats(currentState, nextState);
    const drawn = defeatedByEffect ? (pending.drawIfDefeated ?? 0) : 0;
    if (defeatedByEffect && (pending.drawIfDefeated ?? 0) > 0) {
      nextState = await this.deckManagement.drawCards(nextState, userId, pending.drawIfDefeated ?? 1);
      applied.push({
        success: true, effectId: `${pending.id}-draw`, targetIds: [userId],
        valueApplied: pending.drawIfDefeated,
        message: `Повержен боец — добор ${pending.drawIfDefeated}`,
      });
    }
    nextState = await this.drainAfterChoice(nextState, context);
    // 2026-10-21 playtest F5c: the public record of the area (the client's journal line and the pulse on both spaces);
    // only fighter ids and positions - the pending id is already public in pendingEffects
    const defeatedIds = nextState.fighters
      .filter((f) => !defeatedBefore.has(f.id) && f.isDefeated && targets.some((t) => t.id === f.id))
      .map((f) => f.id);
    nextState = withLastEffect(nextState, currentState, {
      playerId: userId,
      sourceRef: pending.id.replace(/#\d+$/, ''),
      kind: 'ZONE_AREA_DAMAGE',
      cells: [{ x: anchor.x, y: anchor.y }, { x: target.x, y: target.y }],
      targets: targets.map((t) => t.id),
      damage,
      defeated: defeatedIds,
      drawn,
    });

    return {
      success: true,
      gameState: nextState,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: nextState.sequenceNumber,
        effectText: pending.text,
        appliedEffects: applied,
      },
    };
  }

  private async resolveRevealedCardChoice(
    pending: PendingEffect,
    cardIds: readonly string[],
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState: state } = context;
    const choice = pending.cardChoice;
    const ownerId = pending.cardOwnerId;
    const ownerHand = ownerId ? state.handZones[ownerId] : undefined;
    const expected = pending.value ?? (choice === 'INSPECT_OPPONENT_HAND' ? 0 : 1);
    if ((pending.flexibleCardCount ? cardIds.length < 1 || cardIds.length > expected : cardIds.length !== expected) ||
      new Set(cardIds).size !== cardIds.length || cardIds.some(id =>
      !pending.revealedCards?.some(card => card.id === id) || (pending.selectableCardIds && !pending.selectableCardIds.includes(id)))) {
      return { success: false, error: `Выберите ровно ${expected} карт из показанных` };
    }
    if (!choice || !ownerId || !ownerHand) {
      return { success: false, error: 'Источник показанных карт недоступен', code: 'STATE_CHANGED' };
    }

    let next = state;
    if (choice === 'REVEAL_MATCHING_PAIR') {
      const [first, second] = cardIds.map(id => ownerHand.cards.find(card => card.id === id));
      const firstName = first?.nameEn || first?.name;
      const secondName = second?.nameEn || second?.name;
      const chain = state.metadata.combatEffectContinuation;
      const effectContext = pending.effectContext;
      const combat = effectContext?.combat;
      if (ownerId !== userId || !firstName || firstName !== secondName || !combat ||
          chain?.stage !== 'ON_REVEAL') {
        return { success: false, error: 'Выберите две карты с одинаковым названием из вашей руки' };
      }
      const attacker = combat.attackerPlayerId === userId;
      const opposingCardId = attacker ? combat.defenseCardId : combat.attackCardId;
      const continuation = opposingCardId && !effectContext.opposingCardUncancellable
        ? { ...chain, ...(attacker ? { defenderCardCancelled: true } : { attackerCardCancelled: true }) }
        : chain;
      next = { ...state, metadata: { ...state.metadata, combatEffectContinuation: continuation,
        lastHandShield: { playerId: userId, cardName: `${firstName} ×2`, sequenceNumber: state.sequenceNumber + 1 } } };
    } else if (choice === 'REVEAL_HAND_SHIELD') {
      const shield = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
      if (!shield || ownerId !== userId || !shield.effects?.some(effect => effect.type === EffectType.HOUDINI_HAND_SHIELD)) {
        return { success: false, error: 'Эта карта больше недоступна', code: 'STATE_CHANGED' };
      }
      next = { ...state, metadata: { ...state.metadata,
        lastHandShield: { playerId: userId, cardName: shield.nameEn ?? shield.name, sequenceNumber: state.sequenceNumber + 1 },
      } };
    } else if (choice === 'STACK_FROM_HAND' || choice === 'BOTTOM_AND_DRAW') {
      const cards = cardIds.map(id => ownerHand.cards.find(card => card.id === id));
      const deck = state.decks[ownerId];
      if (ownerId !== userId || !deck || cards.some(card => !card)) {
        return { success: false, error: 'Карты для возврата в колоду недоступны', code: 'STATE_CHANGED' };
      }
      const bottom = choice === 'BOTTOM_AND_DRAW';
      const transferred = cards.map(card => ({ ...card!, isVisible: false }));
      const drawPile = bottom ? [...deck.drawPile, ...transferred] : [...transferred, ...deck.drawPile];
      next = { ...state, decks: { ...state.decks, [ownerId]: { ...deck, drawPile, topCard: drawPile[0] } },
        handZones: { ...state.handZones, [ownerId]: { ...ownerHand, cards: ownerHand.cards.filter(card => !cardIds.includes(card.id)) } } };
      if (bottom) next = { ...next, metadata: { ...next.metadata, pendingEffects: [pending, {
        id: `${pending.id}-draw`, type: 'CHOOSE_ONE', playerId: userId, hamletCycle: 'DRAW_COUNT',
        options: Array.from({ length: expected + 1 }, (_, index) => ({ index, label: String(index) })),
        text: 'Сколько карт добрать?',
      }, ...(next.metadata.pendingEffects ?? []).slice(1)] } };
    } else if (choice === 'DISCARD_FROM_CAULDRON') {
      const cauldron = state.metadata.cauldrons?.[ownerId] ?? [];
      const discarded = cauldron.filter(card => cardIds.includes(card.id));
      if (ownerId !== userId || !playerUsesCauldron(state, userId) || discarded.length !== expected) {
        return { success: false, error: 'Карты больше недоступны', code: 'STATE_CHANGED' };
      }
      const allies = state.fighters.filter(fighter => fighter.ownerId === userId && isLivingFighter(fighter));
      const heal: PendingEffect[] = allies.length ? discarded.map((_, index) => ({
        id: `${pending.id}-heal-${index}`, type: 'TARGET_FIGHTER', playerId: userId, heal: 1,
        targetFighterIds: allies.map(fighter => fighter.id), text: 'Восстановите 1 здоровье своему бойцу',
      })) : [];
      next = { ...state,
        discardPiles: { ...state.discardPiles, [ownerId]: [...(state.discardPiles[ownerId] ?? []), ...discarded] },
        metadata: { ...state.metadata, cauldrons: { ...state.metadata.cauldrons, [ownerId]: cauldron.filter(card => !cardIds.includes(card.id)) },
          pendingEffects: [pending, ...heal, ...(state.metadata.pendingEffects ?? []).slice(1)],
        },
      };
    } else if (choice === 'RECOVER_CAULDRON' || choice === 'MOVE_DISCARD_TO_CAULDRON') {
      const cauldron = state.metadata.cauldrons?.[ownerId] ?? [];
      const discard = state.discardPiles[ownerId] ?? [];
      const recover = choice === 'RECOVER_CAULDRON';
      const card = (recover ? cauldron : discard).find(item => item.id === cardIds[0]);
      if (!card || ownerId !== userId || !playerUsesCauldron(state, userId)) {
        return { success: false, error: 'Карта больше недоступна', code: 'STATE_CHANGED' };
      }
      next = recover ? {
        ...state,
        handZones: { ...state.handZones, [ownerId]: { ...ownerHand, cards: [...ownerHand.cards, { ...card, isVisible: false }] } },
        metadata: { ...state.metadata, cauldrons: { ...state.metadata.cauldrons, [ownerId]: cauldron.filter(item => item.id !== card.id) } },
      } : addToCauldron({ ...state, discardPiles: { ...state.discardPiles, [ownerId]: discard.filter(item => item.id !== card.id) } }, ownerId, card);
    } else if (choice === 'REPLACE_OPPOSING_DEFENSE') {
      const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
      const info = state.metadata.combatInfo;
      const fighter = state.fighters.find(candidate => candidate.id === info?.targetFighterId);
      const attack = info && this.findCardAnywhere(state, info.attackerCardId);
      if (!card || !info || !fighter || !attack || ownerId === userId || fighter.ownerId !== ownerId ||
          state.metadata.combatEffectContinuation?.stage !== 'ON_REVEAL' ||
          ![CardType.DEFENSE, CardType.VERSATILE, CardType.UNIVERSAL].includes(card.cardType) ||
          !this.rulesValidator.validateBanner(state, card, fighter).valid) {
        return { success: false, error: 'Выберите допустимую карту защиты', code: 'STATE_CHANGED' };
      }
      const defenseValue = card.defenseValue ?? 0;
      next = await this.deckManagement.discardCard(state, ownerId, card.id, undefined, true);
      next = { ...next, metadata: { ...next.metadata, combatInfo: { ...info, defenderCardId: card.id, defenseValue } } };
      next = this.cardEffectExecutor.rebuildDefenseReveal(next, attack, card, {
        attackerFighterId: info.attackerId, targetFighterId: fighter.id,
        attackerPlayerId: userId, defenderPlayerId: ownerId,
        attackCardId: attack.id, defenseCardId: card.id, attackValue: info.attackValue, defenseValue,
      });
    } else if (choice === 'REPLACE_ATTACK' || choice === 'REPLACE_OWN_ATTACK') {
      const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
      const info = state.metadata.combatInfo;
      const fighter = state.fighters.find(candidate => candidate.id === info?.attackerId);
      const own = choice === 'REPLACE_OWN_ATTACK';
      if (!card || !info || !fighter || (ownerId === userId) !== own || fighter.ownerId !== ownerId || !info.targetFighterId ||
          state.metadata.combatEffectContinuation?.stage !== 'ON_REVEAL') {
        return { success: false, error: 'Бой больше не ждёт новой атаки', code: 'STATE_CHANGED' };
      }
      const attackValue = card.attackValue ?? 0;
      if (own) {
        const pile = state.discardPiles[ownerId] ?? [];
        const original = pile.find(item => item.id === info.attackerCardId);
        if (!original || card.id === original.id || info.replacedOwnAttackIds?.includes(card.id) ||
            ![CardType.ATTACK, CardType.VERSATILE, CardType.UNIVERSAL].includes(card.cardType) ||
            (card.bannerName && !bannerAllows(card.bannerName, fighter))) {
          return { success: false, error: 'Выберите другую допустимую карту атаки', code: 'STATE_CHANGED' };
        }
        next = { ...state, discardPiles: { ...state.discardPiles, [ownerId]: pile.filter(item => item.id !== original.id) },
          handZones: { ...state.handZones, [ownerId]: { ...ownerHand, cards: [...ownerHand.cards, { ...original, isVisible: true }] } } };
      }
      next = await this.deckManagement.discardCard(next, ownerId, card.id);
      next = { ...next, metadata: { ...next.metadata, combatInfo: { ...info, attackerCardId: card.id, attackValue,
        ...(own && { replacedOwnAttackIds: [...(info.replacedOwnAttackIds ?? []), info.attackerCardId] }),
      } } };
      const defense = info.defenderCardId ? this.findCardAnywhere(state, info.defenderCardId) : null;
      next = this.cardEffectExecutor.rebuildAttackReveal(next, card, defense, {
        attackerFighterId: info.attackerId, targetFighterId: info.targetFighterId,
        attackerPlayerId: ownerId, defenderPlayerId: info.defenderId,
        attackCardId: card.id, defenseCardId: info.defenderCardId, attackValue, defenseValue: info.defenseValue,
      });
    } else if (choice === 'BOTTOM_FROM_OPPONENT_HAND') {
      const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
      const deck = state.decks[ownerId];
      if (ownerId === userId || !deck || !card) {
        return { success: false, error: 'Карта отсутствует в руке соперника', code: 'STATE_CHANGED' };
      }
      const drawPile = [...deck.drawPile, { ...card, isVisible: false }];
      next = {
        ...state,
        decks: { ...state.decks, [ownerId]: { ...deck, drawPile, topCard: drawPile[0] } },
        handZones: { ...state.handZones, [ownerId]: { ...ownerHand, cards: ownerHand.cards.filter(item => item.id !== card.id) } },
      };
      next = await this.deckManagement.drawCards(next, userId, 1);
      next = await this.deckManagement.drawCards(next, ownerId, 1);
    } else if (choice === 'RECOVER_ON_TOP_FROM_DISCARD') {
      const discard = state.discardPiles[ownerId] ?? [];
      const card = discard.find(candidate => candidate.id === cardIds[0]);
      const deck = state.decks[ownerId];
      if (!card || !deck || ownerId !== userId) {
        return { success: false, error: 'Карта отсутствует в вашем сбросе', code: 'STATE_CHANGED' };
      }
      next = { ...state,
        decks: { ...state.decks, [ownerId]: { ...deck, drawPile: [card, ...deck.drawPile], topCard: card } },
        discardPiles: { ...state.discardPiles, [ownerId]: discard.filter(item => item.id !== card.id) },
      };
    } else if (choice === 'RECOVER_FROM_DISCARD' || choice === 'RECOVER_WUKONG_FORM' || choice === 'RECOVER_COMBAT_BOOST') {
      const discard = state.discardPiles[ownerId] ?? [];
      const card = discard.find(candidate => candidate.id === cardIds[0]);
      if (!card || ownerId !== userId) {
        return { success: false, error: 'Карта отсутствует в вашем сбросе', code: 'STATE_CHANGED' };
      }
      next = {
        ...state,
        handZones: {
          ...state.handZones,
          [ownerId]: { ...ownerHand, cards: [...ownerHand.cards, { ...card, isVisible: true }] },
        },
        discardPiles: { ...state.discardPiles, [ownerId]: discard.filter(candidate => candidate.id !== card.id) },
      };
    } else if (choice === 'DISCARD_FROM_OPPONENT_HAND' || choice === 'CHOOSE_OPPONENT_DISCARD_OR_DAMAGE' ||
      choice === 'DISCARD_SELECTED_OR_DAMAGE') {
      const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
      if (!card || (ownerId === userId) !== (choice === 'DISCARD_SELECTED_OR_DAMAGE')) {
        return { success: false, error: 'Карта отсутствует в руке соперника', code: 'STATE_CHANGED' };
      }
      if (choice === 'CHOOSE_OPPONENT_DISCARD_OR_DAMAGE') {
        const reply: PendingEffect = {
          id: `${pending.id}-reply`, type: 'REVEALED_CARD_CHOICE', cardChoice: 'DISCARD_SELECTED_OR_DAMAGE',
          playerId: ownerId, cardOwnerId: ownerId, value: 1, revealedCards: [card], optional: true,
          text: `Сбросьте выбранную карту или ваш герой получит ${card.boostValue ?? 0} урона`,
          discardCausedBy: userId,
        };
        next = { ...state, metadata: {
          ...state.metadata, pendingEffects: [pending, reply, ...(state.metadata.pendingEffects ?? []).slice(1)],
        } };
      } else {
        next = await this.deckManagement.discardCard(state, ownerId, card.id, pending.discardCausedBy ?? userId);
      }
    } else if (choice === 'DISCARD_OWN_AND_DAMAGE_HERO') {
      const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
      if (!card || ownerId !== userId) {
        return { success: false, error: 'Карта отсутствует в вашей руке', code: 'STATE_CHANGED' };
      }
      next = await this.deckManagement.discardCard(state, ownerId, card.id);
      next = {
        ...next,
        fighters: next.fighters.map(fighter => fighter.ownerId === ownerId && fighter.type === FighterType.HERO
          ? damageFighter(fighter, card.boostValue ?? 0) : fighter),
      };
      next = await this.abilityRegistry.triggerNewDefeats(state, next);
    } else if (choice === 'SHUFFLE_NON_SCHEME_FROM_DISCARD' || choice === 'SHUFFLE_ANY_FROM_DISCARD' ||
               choice === 'SHUFFLE_NAMED_FROM_DISCARD' ||
               choice === 'SHUFFLE_FROM_OPPONENT_HAND') {
      const fromDiscard = choice !== 'SHUFFLE_FROM_OPPONENT_HAND';
      const source = fromDiscard ? state.discardPiles[ownerId] ?? [] : ownerHand.cards;
      const cards = source.filter(candidate => cardIds.includes(candidate.id));
      const deck = state.decks[ownerId];
      if (cards.length !== cardIds.length || !deck || (ownerId === userId) !== fromDiscard ||
          (choice === 'SHUFFLE_NON_SCHEME_FROM_DISCARD' && cards.some(card => card.cardType === CardType.SCHEME))) {
        return { success: false, error: 'Карта недоступна для замешивания', code: 'STATE_CHANGED' };
      }
      const shuffled = stateShuffle(state, [...deck.drawPile, ...cards.map(card => ({ ...card, isVisible: false }))]);
      next = {
        ...shuffled.state,
        decks: { ...state.decks, [ownerId]: { ...deck, drawPile: shuffled.items, topCard: shuffled.items[0] } },
        discardPiles: fromDiscard
          ? { ...state.discardPiles, [ownerId]: source.filter(candidate => !cardIds.includes(candidate.id)) }
          : state.discardPiles,
        handZones: fromDiscard ? state.handZones : {
          ...state.handZones,
          [ownerId]: { ...ownerHand, cards: ownerHand.cards.filter(candidate => !cardIds.includes(candidate.id)) },
        },
      };
    }

    next = {
      ...next,
      sequenceNumber: state.sequenceNumber + 1,
      metadata: {
        ...next.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (next.metadata.pendingEffects ?? []).slice(1),
      },
    };
    next = await this.drainAfterChoice(applyTerminalState(next), context);
    return {
      success: true,
      gameState: next,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: next.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [{
          success: true, effectId: pending.id, targetIds: [ownerId],
          valueApplied: expected, message: expected ? 'Выбор карты применён' : 'Просмотр завершён',
        }],
      },
    };
  }

  /**
   * Резолв DECK_TOP_PICK (S06 GD-021, Prophecy).
   * mode PICK: cardIds — ровно value instance id из revealedCards → в руку;
   * остаток >1 → новая голова очереди mode ORDER (порядок возврата наверх),
   * иначе остаток (0/1 карта) возвращается как есть.
   * mode ORDER: cardIds — перестановка ВСЕГО revealedCards (top→bottom);
   * колода = ordered + прежний drawPile. Ревалидация строгая, мутации
   * атомарны (после всех проверок), seq +1, drainAfterChoice.
   */
  private async resolveDeckTopPick(
    pending: PendingEffect,
    cardIds: string[] | undefined,
    context: ActionContext,
  ): Promise<ActionResult> {
    const { userId, currentState } = context;
    const revealed = pending.revealedCards ?? [];
    const pick = (pending.mode ?? 'PICK') === 'PICK';
    const need = pick ? (pending.value ?? 2) : revealed.length;
    if (
      !Array.isArray(cardIds) ||
      cardIds.length !== need ||
      new Set(cardIds).size !== need ||
      cardIds.some((id) => !revealed.some((c) => c.id === id))
    ) {
      return {
        success: false,
        error: pick
          ? `Выберите ровно ${need} карт(у) из открытых (instance id)`
          : `Задайте порядок ВСЕХ ${need} оставшихся карт (top→bottom)`,
      };
    }
    const hand = currentState.handZones[userId];
    const deckOwnerId = pick ? userId : pending.cardOwnerId ?? userId;
    const deck = currentState.decks[deckOwnerId];
    if (!hand || !deck) {
      return { success: false, error: 'Нет колоды/руки у владельца выбора' };
    }
    const reorderDeck = (cards: readonly Card[]) => {
      const last = pending.orderLastCardToBottom ? cards.at(-1) : undefined;
      const drawPile = last ? [...cards.slice(0, -1), ...deck.drawPile, last]
        : pending.deckRemainderToBottom ? [...deck.drawPile, ...cards] : [...cards, ...deck.drawPile];
      return { ...deck, drawPile, topCard: drawPile[0] };
    };

    if (pick) {
      const picked = cardIds.map((id) => revealed.find((c) => c.id === id)!);
      const rest = revealed.filter((c) => !cardIds.includes(c.id));
      let next: GameState;
      if (rest.length > 1) {
        // ORDER-стадия: остаток ждёт порядок возврата (новая голова очереди)
        const orderPending: PendingEffect = {
          ...pending,
          id: `${pending.id}-order`,
          mode: 'ORDER',
          value: rest.length,
          revealedCards: rest,
          text: `Верните ${rest.length} карты ${pending.deckRemainderToBottom ? 'под низ' : 'на верх'} колоды в любом порядке`,
        };
        next = {
          ...currentState,
          handZones: {
            ...currentState.handZones,
            [userId]: { ...hand, cards: [...hand.cards, ...picked.map((c) => ({ ...c, isVisible: true }))] },
          },
          sequenceNumber: currentState.sequenceNumber + 1,
          metadata: {
            ...currentState.metadata,
            lastActionAt: new Date(),
            lastActionBy: userId,
            pendingEffects: [
              orderPending,
              ...(currentState.metadata.pendingEffects ?? []).slice(1),
            ],
          },
        };
      } else {
        // 0/1 остаток: порядок тривиален — сразу наверх
        next = {
          ...currentState,
          handZones: {
            ...currentState.handZones,
            [userId]: { ...hand, cards: [...hand.cards, ...picked.map((c) => ({ ...c, isVisible: true }))] },
          },
          decks: {
            ...currentState.decks,
            [userId]: reorderDeck(rest),
          },
          sequenceNumber: currentState.sequenceNumber + 1,
          metadata: {
            ...currentState.metadata,
            lastActionAt: new Date(),
            lastActionBy: userId,
            pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
              (p) => p.id !== pending.id,
            ),
          },
        };
      }
      next = await this.drainAfterChoice(next, context);
      return {
        success: true,
        gameState: next,
        metadata: {
          action: 'resolvePendingEffect',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: next.sequenceNumber,
          effectText: pending.text,
          appliedEffects: [{
            success: true, effectId: pending.id, targetIds: [userId],
            valueApplied: cardIds.length,
            message: `В руку: ${picked.map((c) => c.name).join(', ')}`,
          }],
        },
      };
    }

    // ORDER: cardIds — полный порядок остатка (top→bottom)
    const ordered = cardIds.map((id) => revealed.find((c) => c.id === id)!);
    const next: GameState = {
      ...currentState,
      decks: {
        ...currentState.decks,
        [deckOwnerId]: reorderDeck(ordered),
      },
      sequenceNumber: currentState.sequenceNumber + 1,
      metadata: {
        ...currentState.metadata,
        lastActionAt: new Date(),
        lastActionBy: userId,
        pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
          (p) => p.id !== pending.id,
        ),
      },
    };
    const drained = await this.drainAfterChoice(next, context);
    return {
      success: true,
      gameState: drained,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: drained.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [{
          success: true, effectId: pending.id, targetIds: [userId],
          message: `Наверх колоды: ${ordered.map((c) => c.name).join(' → ')}`,
        }],
      },
    };
  }

  /**
   * Списать 1 действие текущего хода (экономика «2 действия за ход»).
   *
   * ВЫЗЫВАТЬ ПОСЛЕ того, как действие сделало свой +1 к sequenceNumber.
   * При остатке 0 — авто-завершение хода через advanceTurn БЕЗ инкремента seq
   * (суммарно за мутацию ровно +1, контракт saveState соблюдён).
   */
  private async consumeAction(state: GameState, userId: string): Promise<GameState> {
    state = applyTerminalState(state);
    if (state.phase === GamePhase.GAME_OVER) return state;
    const remaining = getActionsRemaining(state) - 1;
    const metadata = { ...state.metadata, actionsTakenThisTurn: this.nextActionCount(state) };
    if (remaining <= 0) {
      return this.advanceTurn(
        { ...state, metadata: { ...metadata, actionsRemaining: 0 } },
        userId,
        /* incrementSeq */ false,
      );
    }
    return { ...state, metadata: { ...metadata, actionsRemaining: remaining } };
  }

  private nextActionCount(state: GameState): number | undefined {
    const tracksActions = state.fighters.some(fighter => fighter.ownerId === state.currentTurnPlayerId &&
      fighter.type === FighterType.HERO && ((fighter.heroSlug ?? fighter.heroId) === 'bloody-mary' || isInvisibleMan(fighter)));
    return tracksActions ? (state.metadata.actionsTakenThisTurn ?? 0) + 1 : undefined;
  }

  /**
   * Создаёт начальное состояние игры.
   * Только для спеков (сетка 20×20 — тестовая геометрия): живой старт игры строит
   * состояние в GameInitializationService на реальной доске (НД-2).
   */
  async createInitialState(params: InitialGameStateParams): Promise<GameState> {
    const { gameId, players, boardId } = params;

    // Создаём начальное состояние
    const state: GameState = {
      gameId,
      sequenceNumber: 0,
      phase: GamePhase.TURN_START,
      turnCount: 1,
      currentTurnPlayerId: players[0].userId,

      // Игроки
      players: players.map((p) => ({
        userId: p.userId,
        heroId: p.heroId,
        health: p.health,
        maxHealth: p.maxHealth,
        fighterIds: [], // Заполняется при размещении бойцов
        isAlive: true,
      })),

      // Бойцы (пока нет)
      fighters: [],

      // Колоды
      decks: {},
      discardPiles: {},

      // Зоны ручек
      handZones: {},

      // Состояние доски - используем вспомогательную функцию
      boardState: createEmptyBoardState(20, 20),

      // Метаданные
      metadata: {
        lastActionAt: new Date(),
        lastActionBy: 'system',
        version: 1,
        actionsRemaining: ACTIONS_PER_TURN,
      },
    };

    this.logger.debug(`Создано начальное состояние для игры ${gameId}`);
    return state;
  }

  /** Begin a maneuver atomically: spend one action and draw before any decision. */
  async executeBeginManeuver(
    dto: { gameId: string; expectedSequenceNumber: number }, context: ActionContext,
  ): Promise<ActionResult> {
    const { currentState: state, userId } = context;
    const validation = this.rulesValidator.canPlayerAct(state, userId);
    if (!validation.valid) return { success: false, error: validation.error, code: validation.code };
    if (applyTerminalState(state).phase === GamePhase.GAME_OVER ||
        ![GamePhase.ACTION_MANEUVER, GamePhase.ACTION_ATTACK].includes(state.phase) ||
        state.metadata.combatResolutionProgress || state.metadata.pendingManeuver || state.metadata.pendingHandDiscard ||
        (state.metadata.pendingEffects?.length ?? 0) > 0 ||
        getActionsRemaining(state) <= 0) {
      return { success: false, error: 'Cannot begin maneuver in current state', code: 'BEGIN_NOT_ALLOWED' };
    }
    if (!Number.isInteger(dto.expectedSequenceNumber) || dto.expectedSequenceNumber !== state.sequenceNumber) {
      return { success: false, error: 'State changed; reload before beginning maneuver', code: 'STATE_CHANGED' };
    }
    try {
      let next = await this.deckManagement.drawCards({ ...state, metadata: { ...state.metadata,
        actionsRemaining: getActionsRemaining(state) - 1, actionsTakenThisTurn: this.nextActionCount(state),
        maneuveredThisTurn: true } }, userId, 1 + hamletManeuverDraw(state, userId));
      const pendingManeuver = next.phase === GamePhase.GAME_OVER ? undefined
        : { id: `maneuver:${state.turnCount}:${state.sequenceNumber}`, playerId: userId };
      const love = pendingManeuver && next.fighters.some(fighter => fighter.ownerId === userId && hasGlamour(fighter, 'love'));
      const enemyIds = love ? next.fighters.filter(fighter => fighter.ownerId !== userId && isLivingFighter(fighter) &&
        !fighter.effects.some(effect => effect.type === 'immobilized') &&
        [...computeReach(next, fighter.id, 1).dist].some(([cell, distance]) => distance === 1 &&
          !next.fighters.some(other => isLivingFighter(other) && `${other.position.x}:${other.position.y}` === cell)))
        .map(fighter => fighter.id) : [];
      next = { ...next, sequenceNumber: state.sequenceNumber + 1,
        metadata: { ...next.metadata, lastActionAt: new Date(), lastActionBy: userId,
          ...(enemyIds.length ? { afterLoveManeuver: pendingManeuver, pendingEffects: [{
            id: `glamour-love:${state.sequenceNumber}`, type: 'MOVE' as const, playerId: userId, optional: true,
            fighterIds: enemyIds, targetsOpponent: true, value: 1, text: 'Гламур любви: передвиньте бойца противника',
          }] } : { pendingManeuver }) } };
      return { success: true, gameState: next };
    } catch (e) { return { success: false, error: e instanceof Error ? e.message : 'Maneuver draw failed' }; }
  }

  private getMaxHandSize(state: GameState, playerId: string): number {
    return abilityConfigOfPlayer(state, playerId)?.maxHandSize ?? 7;
  }

  /** Resolve the exact excess instances, then resume the already-started turn end. */
  async executeDiscardToLimit(
    dto: { gameId: string; pendingId: string; cardIds: string[] }, context: ActionContext,
  ): Promise<ActionResult> {
    const { currentState: state, userId } = context;
    const pending = state.metadata.pendingHandDiscard;
    if (state.phase !== GamePhase.TURN_END || !pending || pending.id !== dto.pendingId ||
        pending.playerId !== userId || state.currentTurnPlayerId !== userId) {
      return { success: false, error: 'No matching discard choice for this player' };
    }
    const cards = state.handZones[userId]?.cards ?? [];
    const maxHand = this.getMaxHandSize(state, userId);
    if (!Array.isArray(dto.cardIds) || dto.cardIds.length !== pending.count ||
        new Set(dto.cardIds).size !== pending.count || cards.length - maxHand !== pending.count ||
        dto.cardIds.some(id => !cards.some(c => c.id === id))) {
      return { success: false, error: 'Choose exactly the excess card instances from your hand' };
    }
    let next = state;
    for (const id of dto.cardIds) next = await this.deckManagement.discardCard(next, userId, id);
    next = { ...next, metadata: { ...next.metadata, pendingHandDiscard: undefined } };
    return { success: true, gameState: await this.advanceTurn(next, userId, true, true) };
  }

  /** Complete the persisted maneuver without another draw or action charge. */
  async executeManeuver(
    dto: ManeuverDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first', code: 'PENDING_CHOICE_OPEN' };
    }
    if (context.currentState.metadata.combatResolutionProgress) {
      return { success: false, error: 'Resolve the pending combat effect first', code: 'COMBAT_IN_PROGRESS' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over', code: 'GAME_OVER' };
    }
    return this.metrics.measureServiceDuration('executeManeuver', 'GameActionExecutor', async () => {
      try {
        const { userId, currentState, gameId } = context;
        const pending = currentState.metadata.pendingManeuver;
        if (!pending || pending.id !== dto.maneuverId || pending.playerId !== userId ||
            currentState.currentTurnPlayerId !== userId || currentState.metadata.pendingHandDiscard) {
          return {
            success: false,
            error: 'Begin maneuver first, then resolve its matching choice',
            code: 'MANEUVER_NOT_OPEN',
          };
        }

        // BOOST-карта манёвра: явный boostCardId, либо legacy cardId
        // (старые клиенты слали cardId — трактуем как boost). Манёвр без
        // карты валиден: чистые «добор 1 + движение» (правила Unmatched).
        const boostCardId = dto.boostCardId ?? dto.cardId;
        if (boostCardId) {
          const boost = currentState.handZones[userId]?.cards.find(card => card.id === boostCardId);
          if (!boost) return { success: false, error: 'Boost must be a card instance in your hand', code: 'CARD_NOT_IN_HAND' };
          if (isTrick(boost)) return { success: false, error: 'Карты TRICK нельзя использовать для усиления', code: 'BOOST_NO_VALUE' };
          if (typeof boost.boostValue !== 'number' || !Number.isFinite(boost.boostValue) || boost.boostValue < 0) {
            return { success: false, error: 'У карты нет значения усиления (BOOST)', code: 'BOOST_NO_VALUE' };
          }
        }

        // Манёвр двигает ВСЕХ своих бойцов (C3): moves[] — несколько ходов,
        // legacy fighterId+path — один. BOOST добавляется каждому бойцу.
        const moves: Array<{ fighterId: string; path: Array<{ x: number; y: number }> }> =
          dto.moves && dto.moves.length > 0
            ? dto.moves
            : dto.fighterId && dto.path
              ? [{ fighterId: dto.fighterId, path: dto.path }]
              : [];
        const uniqueFighters = new Set(moves.map((m) => m.fighterId));
        if (uniqueFighters.size !== moves.length) {
          this.metrics.incrementGameAction('maneuver', undefined, 'error');
          return {
            success: false,
            error: 'Каждый боец двигается в манёвре не более одного раза',
            code: 'DUPLICATE_FIGHTER',
          };
        }

        // Ходы применяются ПОСЛЕДОВАТЕЛЬНО: валидация каждого — на состоянии
        // после предыдущего (освободившиеся/занятые клетки учитываются)
        let workState: GameState = currentState;
        // MS-T-14: public trail — the paths the client sent, in the order applied
        const trailMoves: LastMovementMove[] = [];
        for (const mv of moves) {
          const validation = await this.metrics.measureValidation('maneuver', () =>
            this.rulesValidator.validateManeuver(
              workState,
              mv.fighterId,
              boostCardId,
              mv.path,
              userId,
            ),
          );
          if (!validation.valid) {
            this.metrics.incrementGameAction('maneuver', undefined, 'error');
            return {
              success: false,
              error: validation.error || 'Maneuver validation failed',
              code: validation.code,
            };
          }

          // Конечная клетка пути свободна от живых бойцов (промежуточные
          // можно проходить; правила занятости — movement/traversal.ts)
          const dest = mv.path[mv.path.length - 1];
          const occupied = workState.fighters.some(
            (f) =>
              f.id !== mv.fighterId &&
              isLivingFighter(f) &&
              f.position.x === dest.x &&
              f.position.y === dest.y,
          );
          if (occupied) {
            this.metrics.incrementGameAction('maneuver', undefined, 'error');
            return { success: false, error: `Клетка (${dest.x}, ${dest.y}) занята`, code: 'POSITION_OCCUPIED' };
          }

          // validateManeuver found the fighter on workState
          const mover = workState.fighters.find((f) => f.id === mv.fighterId)!;
          trailMoves.push({
            order: trailMoves.length,
            fighterId: mv.fighterId,
            kind: 'MOVE',
            from: { x: mover.position.x, y: mover.position.y },
            path: mv.path.map((p) => ({ x: p.x, y: p.y })),
          });

          workState = {
            ...workState,
            fighters: workState.fighters.map((f) =>
              f.id === mv.fighterId ? { ...f, position: { x: dest.x, y: dest.y } } : f,
            ),
          };
        }

        // Единый +1 к seq за весь манёвр (контракт saveState)
        let newState: GameState = {
          ...workState,
          sequenceNumber: currentState.sequenceNumber + 1,
        };

        if (boostCardId) {
          newState = await this.deckManagement.discardCard(newState, userId, boostCardId);
        }

        // РЕАКТИВНЫЕ on-move хуки (РЕАНИМАЦИЯ): диффим позиции (currentState ДО
        // мутации vs newState ПОСЛЕ) и даём ДРУГИМ героям отреагировать на
        // сдвинувшихся бойцов. seq отдельно НЕ бампим — «прицеплено» к +1
        // манёвра выше. No-op, если никто не реагирует.
        newState = await this.applyMoveReactions(currentState, newState, trailMoves);
        const hyde = newState.fighters.find(f => f.ownerId === userId && isJekyllHyde(f) && f.name === HYDE);
        if (hyde) {
          newState = await this.abilityRegistry.triggerNewDefeats(newState, applyDamagePacket(newState, hyde.id, 1));
        }


        // Фазу НЕ переключаем (экономика «2 действия за ход»): манёвр — одно из
        // двух действий, после него можно манёврить/атаковать снова из той же фазы.
        // Единый +1 к seq уже сделан выше (за весь мульти-ход манёвра).
        newState = {
          ...newState,
          metadata: {
            ...newState.metadata,
            lastActionAt: new Date(),
            lastActionBy: userId,
            // Per-turn флаг (TASK): игрок сделал манёвр в этом ходу. Сбрасывается
            // в advanceTurn при передаче хода. Ставим один раз за манёвр —
            // даже если manёвр двигал нескольких бойцов (moves[]).
            maneuveredThisTurn: true,
            pendingManeuver: undefined,
          },
        };

        const boostCard = boostCardId
          ? currentState.handZones[userId]?.cards.find((c) => c.id === boostCardId)
          : undefined;
        if (boostCard) newState = await this.applyBoostedCard(newState, boostCard, userId);

        if (boostCardId && newState.phase !== GamePhase.GAME_OVER) {
          const houdini = newState.fighters.find(fighter => fighter.ownerId === userId && fighter.heroSlug === 'harry-houdini' &&
            fighter.type === FighterType.HERO && isLivingFighter(fighter) &&
            !uniqueFighters.has(fighter.id) && !fighter.effects.some(status => status.type === 'immobilized'));
          if (houdini) {
            const escape: PendingEffect = {
              id: `escape-artist:${pending.id}`, type: 'PLACE', playerId: userId, fighterIds: [houdini.id],
              optional: true, text: 'Мастер побега: разместите Гудини на свободной клетке',
            };
            newState = { ...newState, metadata: { ...newState.metadata,
              pendingEffects: [...(newState.metadata.pendingEffects ?? []), escape] } };
            newState = pruneHeadPendingsWithoutTargets(newState, this.adjacencyService);
          }
        }

        // Действие уже списано на begin; последний манёвр завершает ход после выбора.
        if (newState.phase !== GamePhase.GAME_OVER && getActionsRemaining(newState) === 0) {
          newState = await this.advanceTurn(newState, userId, false);
        }

        // MS-T-14: public trail on the final state (the turn may have passed in
        // the same seq, MS-E-45). The BOOST card is public: it is now in the
        // discard pile with the same instance id (MS-Q-05).
        newState = withLastMovement(newState, {
          playerId: userId,
          source: 'MANEUVER',
          sourceRef: pending.id,
          boost: boostCard
            ? {
                cardId: boostCard.id,
                catalogId: boostCard.cardId,
                name: boostCard.name,
                value: cardBoost(boostCard),
              }
            : null,
          moves: trailMoves,
        });

        this.metrics.incrementGameAction('maneuver', undefined, 'success');

        return {
          success: true,
          gameState: newState,
          metadata: {
            action: 'maneuver',
            performedAt: new Date(),
            performedBy: userId,
            sequenceNumber: newState.sequenceNumber,
          },
        };
      } catch (error) {
        this.logger.error(
          `Ошибка при выполнении манёвра [gameId=${context.gameId}]: ${error}`,
          { gameId: context.gameId, userId: context.userId, dto },
        );
        this.metrics.incrementError('GameActionExecutor', 'executeManeuver', error instanceof Error ? error.name : 'unknown');
        return {
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error',
        };
      }
    });
  }

  /**
   * Legacy endpoint: ordinary movement requires the persisted maneuver flow.
   */
  async executeMoveFighter(
    dto: MoveFighterDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    return { success: false, error: 'Use beginManeuver and maneuver to move fighters' };
  }

  /**
   * Выполнить атаку
   */
  async executeAttack(
    dto: AttackDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first' };
    }
    if (context.currentState.metadata.combatResolutionProgress) {
      return { success: false, error: 'Resolve the pending combat effect first' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    const actionState = context.currentState;
    if (actionState.currentTurnPlayerId !== context.userId || getActionsRemaining(actionState) <= 0 ||
        ![GamePhase.ACTION_MANEUVER, GamePhase.ACTION_ATTACK].includes(actionState.phase)) {
      return { success: false, error: 'No action available for this player in the current phase' };
    }
    return this.metrics.measureServiceDuration('executeAttack', 'GameActionExecutor', async () => {
      try {
        const { userId, currentState, gameId } = context;

        // Валидация с замером времени
        const validation = await this.metrics.measureValidation('attack', () =>
          this.rulesValidator.validateAttackWithParams(
            currentState,
            dto.attackerId,
            dto.targetId,
            dto.cardId,
            userId,
          ),
        );

        if (!validation.valid) {
          this.metrics.incrementGameAction('attack', undefined, 'error');
          return {
            success: false,
            error: validation.error || 'Attack validation failed',
            ...(validation.code ? { code: validation.code } : {}),
          };
        }

        // Проверяем смежность позиций
        const attacker = currentState.fighters.find((f) => f.id === dto.attackerId);
        const target = currentState.fighters.find((f) => f.id === dto.targetId);

        if (!attacker || !target) {
          this.metrics.incrementGameAction('attack', undefined, 'error');
          return { success: false, error: 'Attacker or target not found' };
        }
        if (target.id === attacker.id || target.ownerId === userId) {
          this.metrics.incrementGameAction('attack', undefined, 'error');
          return { success: false, error: 'Cannot attack your own fighter', code: 'FRIENDLY_FIRE' };
        }

        // Дистанция атаки: melee — только смежная цель; ranged — смежная
        // ИЛИ в той же зоне доски (Cell.zone клеток атакующего и цели совпадают)
        const adjacent = await this.adjacencyService.isAdjacent(
          currentState,
          attacker.position,
          target.position,
        );
        const attackType = getFighterAttackType(attacker);
        let inRange = adjacent;
        if (!inRange && attackType === 'ranged') {
          inRange = this.adjacencyService.isInSameZone(
            currentState,
            attacker.position,
            target.position,
          );
        }

        // Extended-range способность героя (например Ms. Marvel, range<=2):
        // если обычные melee/ranged-правила цель НЕ достают — спрашиваем реестр.
        // Хук ТОЛЬКО добавляет разрешение, никогда не отнимает уже выданное.
        if (!inRange) {
          // Дистанция в пространствах: топологическая доска — число переходов
          // по линиям (board-topology graph distance); сетка — манхэттен
          // (прежний контракт AdjacencyService.manhattanDistance).
          const range = hasTopology(currentState.boardState)
            ? boardDistance(currentState.boardState, attacker.position, target.position)
            : this.adjacencyService.manhattanDistance(attacker.position, target.position);
          const attackerSlug = attacker.heroSlug ?? attacker.heroId;
          // STANCE: текущая стойка атакующего — для stance-aware дальности
          // (Muhammad Ali FLOAT: range 2; STING — нет дальней атаки).
          const attackerStance = currentState.metadata.heroStances?.[attacker.ownerId];
          if (
            this.abilityRegistry.canAttackAtRange(
              attackerSlug,
              attacker.id,
              target.id,
              range,
              attackerStance,
            )
          ) {
            inRange = true;
          }
        }

        if (!inRange) {
          this.metrics.incrementGameAction('attack', undefined, 'error');
          return {
            success: false,
            error:
              attackType === 'ranged'
                ? 'Ranged attack: target must be adjacent or in the same zone as attacker'
                : 'Melee attack: target must be adjacent to attacker',
          };
        }

        // Сыгранная карта: реальное значение атаки + сброс из руки.
        // В combatInfo пишем instance id (`${cardId}::n`) — по нему resolveCombat
        // найдёт карту в decks[].cards даже после сброса (cards — полный список).
        const playedCard = this.findHandCard(currentState, userId, dto.cardId);

        // BOOST-эффект КАРТЫ («You may BOOST this attack», Second Shot /
        // Noble Sacrifice) НЕ коммитится здесь: по rulebook (Battle of Legends
        // Vol.1, p.12-13) выбор карты происходит после reveal обеих карт и
        // отмены Feint — движок создаёт BOOST_CHOICE pending на стадии
        // DURING_COMBAT (card-effect-executor). Защитник до reveal не видит
        // даже факта второй карты. Способность Arthur (R-15) — наоборот,
        // печатным текстом коммитится вместе с атакой, face-down.
        let abilityBoostCard: HandCard | undefined;
        if (dto.abilityBoostCardId) {
          abilityBoostCard = this.findHandCard(currentState, userId, dto.abilityBoostCardId);
          if (!abilityBoostCard) {
            this.metrics.incrementGameAction('attack', undefined, 'error');
            return { success: false, error: 'Ability boost card not in hand' };
          }
          if (abilityBoostCard.id === playedCard?.id) {
            this.metrics.incrementGameAction('attack', undefined, 'error');
            return { success: false, error: 'Нельзя BOOST-ить атаку той же картой' };
          }
          if (!this.abilityBoostAllowed(attacker)) {
            this.metrics.incrementGameAction('attack', undefined, 'error');
            return {
              success: false,
              error: 'Способность героя не разрешает BOOST этой атаки (только атака самого героя)',
            };
          }
          if (isTrick(abilityBoostCard)) {
            this.metrics.incrementGameAction('attack', undefined, 'error');
            return {
              success: false,
              error: 'Карты TRICK нельзя использовать для усиления',
              code: 'BOOST_NO_VALUE',
            };
          }
          if (
            typeof abilityBoostCard.boostValue !== 'number' ||
            !Number.isFinite(abilityBoostCard.boostValue) ||
            abilityBoostCard.boostValue < 0
          ) {
            this.metrics.incrementGameAction('attack', undefined, 'error');
            return {
              success: false,
              error: 'У карты нет значения усиления (BOOST)',
              code: 'BOOST_NO_VALUE',
            };
          }
        }

        let nextState = currentState;
        if (playedCard) {
          nextState = await this.deckManagement.discardCard(nextState, userId, playedCard.id, undefined, true);
        }
        if (abilityBoostCard) {
          nextState = await this.deckManagement.discardCard(nextState, userId, abilityBoostCard.id, undefined, true);
        }

        // Сохраняем состояние боя в metadata: attackValue — ТОЛЬКО печатное
        // значение; ability boost Arthur — отдельно в boostValue (карта-BOOST
        // добавит своё значение позже, на резолве BOOST_CHOICE).
        // Отмена эффектов карты (Feint, R-16) не прибавит boost к расчёту.
        const combatState: CombatState = {
          attackerId: dto.attackerId,
          defenderId: target.ownerId,
          targetFighterId: target.id,
          attackerCardId: playedCard?.id ?? dto.cardId,
          attackValue: playedCard?.attackValue ?? 0,
          boostValue: abilityBoostCard?.boostValue ?? 0,
          abilityBoostCardId: abilityBoostCard?.id,
          defenseValue: 0,
          startedAt: actionNow(context),
          // GD-026: персистентный дедлайн окна защиты — планировщик BullMQ
          // и recovery после рестарта читают его, а не process-local таймер
          timeoutAt: new Date(actionNow(context).getTime() + DEFENSE_TIMEOUT_SECONDS * 1000),
        };

        const jealousCompanion = hasGlamour(target, 'jealousy') ? nextState.fighters.find(fighter =>
          fighter.ownerId === target.ownerId && fighter.id !== target.id && isLivingFighter(fighter) && hasGlamour(fighter, 'jealousy') &&
          ![target, fighter].some(participant => participant.effects.some(effect => effect.type === 'immobilized'))) : undefined;
        const jealousy: PendingEffect | undefined = jealousCompanion ? {
          id: `glamour-jealousy:${currentState.sequenceNumber}`, type: 'TARGET_FIGHTER', playerId: target.ownerId,
          optional: true, targetFighterIds: [jealousCompanion.id], text: 'Гламур ревности: поменяйте защитника',
          swap: { fighterId: target.id, allyOnly: true, redirectDefense: true, fromGlamour: true },
        } : undefined;
        const newState: GameState = {
          ...nextState,
          phase: GamePhase.COMBAT,
          sequenceNumber: currentState.sequenceNumber + 1,
          metadata: {
            ...nextState.metadata,
            lastActionAt: new Date(),
            lastActionBy: userId,
            combatInfo: combatState,
            ...(jealousy && { pendingEffects: [jealousy] }),
            // Атака тратит действие в момент объявления (НЕ consumeAction — ход
            // не завершаем, бой не разрешён). Остаток смотрит executeResolveCombat.
            actionsRemaining: Math.max(0, getActionsRemaining(currentState) - 1),
            actionsTakenThisTurn: this.nextActionCount(currentState),
          },
        };

        this.metrics.incrementGameAction('attack', undefined, 'success');

        return {
          success: true,
          gameState: newState,
          metadata: {
            action: 'attack',
            performedAt: new Date(),
            performedBy: userId,
            sequenceNumber: newState.sequenceNumber,
          },
        };
      } catch (error) {
        this.logger.error(
          `Ошибка при выполнении атаки [gameId=${context.gameId}]: ${error}`,
          { gameId: context.gameId, userId: context.userId, dto },
        );
        this.metrics.incrementError('GameActionExecutor', 'executeAttack', error instanceof Error ? error.name : 'unknown');
        return {
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error',
        };
      }
    });
  }

  /**
   * Выполнить защиту
   */
  async executePlayDefense(
    dto: PlayDefenseDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first' };
    }
    if (context.currentState.metadata.combatResolutionProgress) {
      return { success: false, error: 'Resolve the pending combat effect first' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    try {
      const { userId, currentState } = context;

      // Проверяем фазу
      if (currentState.phase !== GamePhase.COMBAT) {
        return { success: false, error: 'Not in combat phase' };
      }

      // Проверяем, что пользователь - защищающийся
      const combatInfo = currentState.metadata.combatInfo;
      if (!combatInfo) {
        return { success: false, error: 'No combat in progress' };
      }

      if (combatInfo.defenderId !== userId) {
        return { success: false, error: 'Only defender can play defense' };
      }

      // GD-026: дедлайн окна защиты серверно-авторитетен (combatInfo.timeoutAt).
      // Если срок истёк — auto-resolve job вот-вот применит исход; опоздавшая
      // защита не должна продлевать окно (ноль локального таймера не даёт
      // права на просроченную защиту).
      if (combatInfo.timeoutAt && combatInfo.timeoutAt.getTime() <= actionNow(context).getTime()) {
        return { success: false, error: 'Defense window has expired' };
      }

      // Валидация карты защиты
      const validation = this.rulesValidator.validateDefense(
        currentState,
        dto.cardId,
        userId,
      );

      if (!validation.valid) {
        return {
          success: false,
          error: validation.error || 'Defense validation failed',
        };
      }

      // bannerName: защитную карту играет АТАКОВАННЫЙ боец (targetFighterId
      // из A0; легаси-сейвы без поля → первый боец защитника)
      const defendingFighter =
        (combatInfo.targetFighterId
          ? currentState.fighters.find((f) => f.id === combatInfo.targetFighterId)
          : undefined) ??
        currentState.fighters.find((f) => f.ownerId === combatInfo.defenderId);
      const defenseCardForBanner = this.findHandCard(currentState, userId, dto.cardId);
      if (defendingFighter && defenseCardForBanner) {
        const bannerCheck = this.rulesValidator.validateBanner(
          currentState,
          defenseCardForBanner,
          defendingFighter,
        );
        if (!bannerCheck.valid) {
          return { success: false, error: bannerCheck.error };
        }
      }

      // Сыгранная карта защиты: реальное значение + сброс из руки
      // (instance id в combatInfo — см. комментарий в executeAttack).
      // BOOST-эффект карты защиты («You may BOOST this defense») здесь НЕ
      // коммитится — как и у атаки, выбор идёт после reveal через
      // BOOST_CHOICE pending на стадии DURING_COMBAT (rulebook p.12-13).
      const playedCard = this.findHandCard(currentState, userId, dto.cardId);

      let nextState = currentState;
      if (playedCard) {
        nextState = await this.deckManagement.discardCard(nextState, userId, playedCard.id, undefined, true);
      }

      // Обновляем состояние боя
      const prediction: PendingEffect | undefined = playedCard?.effects?.some(
        effect => effect.when?.kind === 'PREDICTED_ATTACK_VALUE',
      ) ? {
        id: `${playedCard.id}-predict-${currentState.sequenceNumber}`,
        type: 'CHOOSE_ONE', mode: 'NUMBER', numberChoice: 'PREDICT_ATTACK', playerId: userId,
        options: numberCardOptions(), text: 'Предскажите напечатанное значение атаки соперника',
      } : undefined;
      const updatedCombatInfo: CombatState = {
        ...combatInfo,
        defenderCardId: playedCard?.id ?? dto.cardId,
        defenseValue: playedCard?.defenseValue ??
          (playedCard && isBasketDefenseCard(playedCard) ? playedCard.attackValue ?? 0 : 0),
        ...(prediction ? { defenseFaceUp: true } : {}),
        // GD-026: после защиты наступает окно ручного резолва — таймаут
        // перепланируется (CombatTimeoutService в резолвере), а дедлайн
        // новой стадии персистится здесь. Если защита породила интерактивный
        // выбор предсказания (PREDICTED_ATTACK_VALUE), даём игроку полное
        // окно DEFENSE_TIMEOUT_SECONDS (30с) вместо короткого 10с окна резолва.
        timeoutAt: new Date(
          actionNow(context).getTime() +
            (prediction ? DEFENSE_TIMEOUT_SECONDS : RESOLVE_TIMEOUT_SECONDS) * 1000,
        ),
      };

      const newState: GameState = {
        ...nextState,
        phase: GamePhase.COMBAT_RESOLVE,
        sequenceNumber: currentState.sequenceNumber + 1,
        metadata: {
          ...nextState.metadata,
          lastActionAt: new Date(),
          lastActionBy: userId,
          combatInfo: updatedCombatInfo,
          ...(prediction ? { pendingEffects: [prediction] } : {}),
        },
      };

      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'playDefense',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
        },
      };
    } catch (error) {
      this.logger.error(`Ошибка при игре защиты: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  /**
   * Разыграть scheme-карту из руки текущего игрока (тратит 1 действие).
   *
   * Фаза/ход закрыты ActionPhaseGuard на мутации — здесь только карта:
   * 1. Карта должна быть в руке вызвавшего и иметь cardType SCHEME
   *    (VERSATILE сознательно не принимаем — играется как атака/защита).
   * 2. Авто-эффекты best-effort через CardEffectExecutorService (в БД у карт
   *    effects почти всегда [] — ветка фактически спящая, ошибки не фатальны).
   * 3. Карта ВСЕГДА уходит в сброс; текст эффекта едет в metadata результата
   *    для ручного применения в Game Tester.
   * 4. consumeAction: после 2-го действия — авто-завершение хода
   *    (суммарно за мутацию ровно +1 к seq — контракт saveState).
   */
  async executePlayScheme(
    dto: PlaySchemeDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first' };
    }
    if (context.currentState.metadata.combatResolutionProgress) {
      return { success: false, error: 'Resolve the pending combat effect first' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    const actionState = context.currentState;
    if (actionState.currentTurnPlayerId !== context.userId || getActionsRemaining(actionState) <= 0 ||
        ![GamePhase.ACTION_MANEUVER, GamePhase.ACTION_ATTACK].includes(actionState.phase)) {
      return { success: false, error: 'No action available for this player in the current phase' };
    }
    return this.metrics.measureServiceDuration('executePlayScheme', 'GameActionExecutor', async () => {
      try {
        const { userId, currentState } = context;

        // Карта в руке (принимает и instance id `${cardId}::n`, и базовый cardId)
        const playedCard = this.findHandCard(currentState, userId, dto.cardId);
        if (!playedCard) {
          this.metrics.incrementGameAction('playScheme', undefined, 'error');
          return { success: false, error: 'Card not found in hand' };
        }

        if (playedCard.cardType !== CardType.SCHEME) {
          this.metrics.incrementGameAction('playScheme', undefined, 'error');
          return {
            success: false,
            error: `Card is not a SCHEME card (got ${playedCard.cardType})`,
          };
        }

        // bannerName: именная scheme требует живого бойца с этим именем
        const schemeOwnFighters = currentState.fighters.filter(
          (f) => f.ownerId === userId && f.health > 0,
        );
        const trackBasket = schemeOwnFighters.some(isLittleRed);
        if (schemeOwnFighters.length > 0) {
          const bannerOk = schemeOwnFighters.some(
            (f) => this.rulesValidator.validateBanner(currentState, playedCard, f).valid,
          );
          if (!bannerOk) {
            this.metrics.incrementGameAction('playScheme', undefined, 'error');
            return {
              success: false,
              error: `Карту с банером «${playedCard.bannerName}» нельзя разыграть: боец не в игре`,
            };
          }
        }

        // Выполняем эффекты схемы ДО списания карты и действия: при сбое
        // эффекта карта не должна безвозвратно уходить в сброс.
        let nextState: GameState = currentState;
        let appliedEffects: readonly EffectResult[] = [];
        if (playedCard.effects && playedCard.effects.length > 0) {
          const effectsResult = await this.cardEffectExecutor.executeOnPlayEffects(
            nextState,
            playedCard,
            userId,
          );
          nextState = effectsResult.state;
          appliedEffects = effectsResult.appliedEffects;
        }

        // Карта уходит в сброс (кроме Trick и активных постоянных схем)
        const trick = isTrick(playedCard);
        const keepAsOngoing = (nextState.metadata.ongoingSchemes?.[userId] ?? []).some(
          card => card.id === playedCard.id,
        );
        if (keepAsOngoing) {
          const handZone = nextState.handZones[userId];
          if (handZone) {
            nextState = {
              ...nextState,
              handZones: {
                ...nextState.handZones,
                [userId]: { ...handZone, cards: handZone.cards.filter(c => c.id !== playedCard.id) },
              },
            };
          }
        } else {
          nextState = await this.deckManagement.discardCard(nextState, userId, playedCard.id, undefined, trick);
          if (trick) nextState = finishPlayedTrick(nextState, userId, playedCard.id) ?? nextState;
        }

        // Способность «после схемы» (Michelangelo: «After you attack or scheme,
        // draw 1 card») — после эффектов карты, до списания действия
        nextState = applyTerminalState(await this.triggerHeroAfterScheme(nextState, userId));

        // Свой +1 к seq — у scheme нет movementService, инкрементим сами
        let newState: GameState = {
          ...nextState,
          sequenceNumber: currentState.sequenceNumber + 1,
          metadata: {
            ...nextState.metadata,
            ...(trackBasket && (nextState.metadata.pendingEffects?.length ?? 0) > 0 &&
              { pendingSchemeCardId: playedCard.id }),
            lastActionAt: new Date(),
            lastActionBy: userId,
          },
        };

        // Списываем 1 действие (после 2-го — авто-завершение хода без доп. +1 к seq)
        newState = await this.consumeAction(newState, userId);

        this.metrics.incrementGameAction('playScheme', undefined, 'success');

        return {
          success: true,
          gameState: newState,
          metadata: {
            action: 'playScheme',
            performedAt: new Date(),
            performedBy: userId,
            sequenceNumber: newState.sequenceNumber,
            // Текст эффекта — для ручного применения в тестере (fallback на имя)
            effectText: playedCard.text ?? playedCard.name,
            appliedEffects,
          },
        };
      } catch (error) {
        this.logger.error(
          `Ошибка при розыгрыше scheme-карты [gameId=${context.gameId}]: ${error}`,
          { gameId: context.gameId, userId: context.userId, dto },
        );
        this.metrics.incrementError('GameActionExecutor', 'executePlayScheme', error instanceof Error ? error.name : 'unknown');
        return {
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error',
        };
      }
    });
  }

  /**
   * Разрешить бой
   */
  async executeResolveCombat(
    dto: ResolveCombatDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    return this.metrics.measureServiceDuration('executeResolveCombat', 'GameActionExecutor', async () => {
      try {
        const { userId, currentState, gameId } = context;
        if (currentState.metadata.combatResolutionProgress && currentState.metadata.pendingEffects?.length) {
          return { success: false, error: 'Resolve the pending combat effect first' };
        }
        const progress: CombatResolutionProgress = { ...currentState.metadata.combatResolutionProgress };
        let combatStateForEffects = currentState;
        if (progress.defeatedBefore) {
          // Older paused combats deferred this reaction until the combat ended.
          const previouslyDefeated = new Set(progress.defeatedBefore);
          const before = {
            ...currentState,
            fighters: currentState.fighters.map((fighter) => fighter.isDefeated &&
              !previouslyDefeated.has(fighter.id)
              ? { ...fighter, health: 1, isDefeated: false }
              : fighter),
          };
          combatStateForEffects = await this.abilityRegistry.triggerNewDefeats(before, currentState);
          delete progress.defeatedBefore;
        }
        const pause = (state: GameState): ActionResult => ({
          success: true,
          gameState: { ...state, phase: GamePhase.COMBAT_RESOLVE,
            sequenceNumber: currentState.sequenceNumber + 1,
            metadata: { ...state.metadata, combatResolutionProgress: progress,
              lastActionAt: new Date(), lastActionBy: userId } },
          metadata: { action: 'resolveCombat', performedAt: new Date(), performedBy: userId,
            sequenceNumber: currentState.sequenceNumber + 1 },
        });
        const withoutState = <T extends { state: GameState }>(result: T): Omit<T, 'state'> => {
          const { state: _state, ...rest } = result;
          return rest;
        };


        // Проверяем фазу
        if (currentState.phase !== GamePhase.COMBAT && currentState.phase !== GamePhase.COMBAT_RESOLVE) {
          this.metrics.incrementGameAction('resolveCombat', undefined, 'error');
          return { success: false, error: 'Not in combat phase' };
        }

        const combatInfo = currentState.metadata.combatInfo;
        if (!combatInfo) {
          this.metrics.incrementGameAction('resolveCombat', undefined, 'error');
          return { success: false, error: 'No combat in progress' };
        }

        // GD-026 (ACC-010): ранний резолв запрещён. В фазе COMBAT окно защиты
        // ещё открыто — резолв доступен ТОЛЬКО самому защитнику (легальный
        // «Без защиты»); атакующий не может закрыть окно кнопкой. Системный
        // вызов (серверный таймаут) требует истёкшего дедлайна ТЕКУЩЕЙ стадии
        // (защиты или ручного резолва после защиты).
        if (context.systemInitiator) {
          const deadline = combatInfo.timeoutAt?.getTime() ?? Number.NaN;
          if (!(deadline <= actionNow(context).getTime())) {
            return { success: false, error: 'Combat stage deadline has not expired yet' };
          }
        } else if (currentState.phase === GamePhase.COMBAT && combatInfo.defenderId !== userId) {
          return {
            success: false,
            error: 'Defender has not responded yet; wait for defense or timeout',
          };
        }

        // Цель — атакованный боец из combatInfo.targetFighterId (атака по
        // сайдкику ранит сайдкика); легаси-сейвы без поля → fallback на
        // первого бойца защитника (старое поведение)
        const attacker = currentState.fighters.find((f) => f.id === combatInfo.attackerId);
        const defenderFighter =
          (combatInfo.targetFighterId
            ? currentState.fighters.find((f) => f.id === combatInfo.targetFighterId)
            : undefined) ??
          currentState.fighters.find((f) => f.ownerId === combatInfo.defenderId);

        if (!attacker || !defenderFighter) {
          this.metrics.incrementGameAction('resolveCombat', undefined, 'error');
          return { success: false, error: 'Combat participants not found' };
        }

        // Сыгранные карты (обе уже в сбросе — ищем везде по instance id)
        const attackerCard = combatInfo.bonusAttackName
          ? {
              id: combatInfo.attackerCardId,
              cardId: combatInfo.attackerCardId,
              name: combatInfo.bonusAttackName,
              nameEn: combatInfo.bonusAttackName,
              nameRu: combatInfo.bonusAttackName,
              cardType: CardType.ATTACK,
              attackValue: combatInfo.attackValue,
              boostValue: combatInfo.bonusAttackBoost,
            }
          : this.findCardAnywhere(currentState, combatInfo.attackerCardId);
        const committedDefense = combatInfo.defenderCardId
          ? this.findCardAnywhere(currentState, combatInfo.defenderCardId)
          : null;
        const defenderCard = committedDefense && isBasketDefenseCard(committedDefense)
          ? { ...committedDefense, defenseValue: combatInfo.defenseValue }
          : committedDefense;

        const combatCtx = {
          attackerFighterId: attacker.id,
          targetFighterId: defenderFighter.id,
          attackerPlayerId: attacker.ownerId,
          defenderPlayerId: combatInfo.defenderId,
          attackCardId: combatInfo.attackerCardId,
          defenseCardId: combatInfo.defenderCardId,
          attackValue: combatInfo.attackValue,
          defenseValue: combatInfo.defenseValue,
        };

        // === Пайплайн боя (правила Unmatched) ===
        // 1. ON_REVEAL (вскрытие): защитник → атакующий, cancel-флаги
        const savedReveal = progress.reveal;
        let reveal = savedReveal
          ? savedReveal.paused
            ? await this.cardEffectExecutor.resumeCombatEffects(combatStateForEffects)
            : { ...savedReveal, state: combatStateForEffects }
          : await this.cardEffectExecutor.executeRevealEffects(combatStateForEffects, attackerCard, defenderCard, combatCtx);
        if (savedReveal?.paused) {
          reveal = { ...reveal, appliedEffects: [...savedReveal.appliedEffects, ...reveal.appliedEffects],
            manualEffects: [...savedReveal.manualEffects, ...reveal.manualEffects] };
        }
        progress.reveal = withoutState(reveal);
        if (reveal.paused) return pause(reveal.state);
        const cancelled = {
          attacker: reveal.attackerCardCancelled,
          defender: reveal.defenderCardCancelled,
        };

        // 2. DURING_COMBAT: эффекты карт → финальные значения
        const savedCalculation = progress.calculation;
        let calc = savedCalculation
          ? savedCalculation.paused
            ? await this.cardEffectExecutor.resumeCombatEffects(reveal.state)
            : { ...savedCalculation, state: reveal.state }
          : await this.cardEffectExecutor.executeCombatEffects(reveal.state, attackerCard, defenderCard, {
              ...combatCtx,
              // R-16: отменённая карта (Feint) сохраняет печатное значение, но
              // boost (карта + способность Arthur) сбрасывается без эффекта.
              attackValue: cancelled.attacker
                ? (attackerCard?.attackValue ?? combatCtx.attackValue)
                : combatCtx.attackValue + (combatInfo.boostValue ?? 0) + (combatInfo.revealedAttackBoost ?? 0),
              defenseValue: cancelled.defender ? (defenderCard?.defenseValue ?? combatCtx.defenseValue)
                : combatCtx.defenseValue + (combatInfo.revealedDefenseBoost ?? 0),
            }, cancelled, reveal);
        if (savedCalculation?.paused) {
          calc = { ...calc, appliedEffects: [...savedCalculation.appliedEffects, ...calc.appliedEffects],
            manualEffects: [...savedCalculation.manualEffects, ...calc.manualEffects] };
        }
        progress.calculation = withoutState(calc);
        if (calc.paused) return pause(calc.state);
        if ('attackerCardCancelled' in calc) cancelled.attacker = calc.attackerCardCancelled === true;
        if ('defenderCardCancelled' in calc) cancelled.defender = calc.defenderCardCancelled === true;


        // Модификаторы способностей героев — ПОСЛЕ карточных SET/MODIFY
        // (set value заменяет значение карты, ability добавляется поверх)
        const heroMods = this.combatResolver.getHeroCombatModifiers(attacker, defenderFighter, {
          attackerId: attacker.id,
          defenderId: defenderFighter.id,
          attackCardId: combatInfo.attackerCardId,
          defenseCardId: combatInfo.defenderCardId,
        });

        // STATEFUL-модификаторы способностей (доступ к GameState): классический
        // applyCombatModifier видит только CombatState+fighter+role и не может
        // оценивать условия на состоянии игры. Этот хук читает GameState.
        // ADD-семантика та же — суммируем ТОЛЬКО ADD и добавляем поверх heroMods.
        // Аддитивно: математику heroMods не трогаем. Slug — heroSlug ?? heroId.
        const statefulAttack = this.sumAddModifiers(
          this.abilityRegistry.getStatefulCombatModifiers(
            attacker.heroSlug ?? attacker.heroId,
            calc.state,
            combatInfo,
            attacker,
            'attacker',
          ),
        );
        const statefulDefense = this.sumAddModifiers(
          this.abilityRegistry.getStatefulCombatModifiers(
            defenderFighter.heroSlug ?? defenderFighter.heroId,
            calc.state,
            combatInfo,
            defenderFighter,
            'defender',
          ),
        );

        const turnAttack = calc.state.fighters.find(f => f.id === attacker.id)?.effects.reduce(
          (sum, effect) => effect.type === 'turnAttackBonus' ? sum + (effect.value ?? 0) : sum, 0,
        ) ?? 0;
        const fixed = calc.state.metadata.fixedTurnCardValue;
        const fixedAttack = !!attackerCard && fixed?.playerId === attacker.ownerId ? fixed.value : undefined;
        const fixedDefense = !!defenderCard && fixed?.playerId === defenderFighter.ownerId ? fixed.value : undefined;
        const valueEffects = [...reveal.appliedEffects, ...calc.appliedEffects];
        const ignoreAttack = overridesOpposingCombatValue(defenderCard, defenderFighter.ownerId, valueEffects, 'ignore');
        const ignoreDefense = reveal.ignoreDefense ||
          overridesOpposingCombatValue(attackerCard, attacker.ownerId, valueEffects, 'ignore');
        const lockAttack = overridesOpposingCombatValue(defenderCard, defenderFighter.ownerId, valueEffects, 'printed');
        const lockDefense = overridesOpposingCombatValue(attackerCard, attacker.ownerId, valueEffects, 'printed');
        // The aura modifies a played card, never an undefended hit or a scripted attack.
        const applyAttackAura = !progress.damage && !combatInfo.bonusAttackName && fixedAttack === undefined &&
          !ignoreAttack && !lockAttack;
        const applyDefenseAura = !progress.damage && !!combatInfo.defenderCardId && fixedDefense === undefined &&
          !ignoreDefense && !lockDefense;
        const auraAttackBonus = progress.damage?.auraAttackBonus ?? (applyAttackAura
          ? this.sumAddModifiers(this.abilityRegistry.getAuraCombatModifiers(calc.state, attacker, 'attacker')) : 0);
        const auraDefenseBonus = progress.damage?.auraDefenseBonus ?? (applyDefenseAura
          ? this.sumAddModifiers(this.abilityRegistry.getAuraCombatModifiers(calc.state, defenderFighter, 'defender')) : 0);
        const finalAttack = progress.damage?.finalAttack ?? fixedAttack ??
          (ignoreAttack ? 0 : lockAttack ? attackerCard?.attackValue ?? calc.finalAttack :
            Math.max(0, calc.finalAttack + heroMods.attackModifier + statefulAttack + auraAttackBonus + turnAttack));
        const finalDefense = progress.damage?.finalDefense ?? fixedDefense ??
          (ignoreDefense ? 0 : lockDefense ? defenderCard?.defenseValue ?? calc.finalDefense :
            Math.max(0, calc.finalDefense + heroMods.defenseModifier + statefulDefense + auraDefenseBonus +
              (defenderCard && isInvisibleMan(defenderFighter) && hasFog(calc.state.boardState, defenderFighter.position) ? 1 : 0)));

        const participantsAlive = [attacker.id, defenderFighter.id].every(id =>
          calc.state.fighters.some(f => f.id === id && f.health > 0 && !f.isDefeated));
        const damage = calc.state.phase === GamePhase.GAME_OVER || !participantsAlive || calc.preventDamageToDefender
          ? 0 : Math.min(Math.max(0, finalAttack - finalDefense), calc.defenderDamageLimit ?? Infinity);
        const attackerDamage = progress.damage?.attackerDamage ??
          (calc.reflectDamageFromDefender && !calc.preventDamageToAttacker ? damage : 0);
        const defenderDamage = progress.damage?.defenderDamage ?? (calc.reflectDamageFromDefender ? 0 : damage);
        const attackerWon = defenderDamage > 0;
        const resolvedDamage = { finalAttack, finalDefense, attackerDamage, defenderDamage, attackerWon,
          auraAttackBonus, auraDefenseBonus };

        let workState = calc.state;
        const targetId = attackerDamage > 0 ? attacker.id : defenderFighter.id;
        const packet = attackerDamage || defenderDamage;
        if (!progress.damage && packet > 0) {
          if (!progress.archerDamage) {
            const pending = yennengaDamagePending(calc.state, { fighterId: targetId, amount: packet, combat: true });
            if (pending) return pause({ ...calc.state, metadata: { ...calc.state.metadata, pendingEffects: [pending] } });
          }
          workState = applyDamagePacket(calc.state, targetId, packet, progress.archerDamage, true);
          const damaged = workState.fighters.find(fighter => fighter.id === targetId);
          const recovery = defenderDamage > 0 && damaged?.health === 0 && defenderCard?.effects?.find(effect =>
            effect.type === EffectType.HOUDINI_DEFEAT_RECOVERY && (effect.uncancellable || !cancelled.defender));
          if (recovery && damaged) {
            workState = { ...workState, fighters: workState.fighters.map(fighter => fighter.id === damaged.id
              ? { ...fighter, health: Math.min(fighter.maxHealth, recovery.value ?? 4), isDefeated: false } : fighter) };
            const allowedCells = workState.boardState.cells.flatMap((row, y) => row.flatMap((cell, x) =>
              isCellPassable(cell) && (x !== damaged.position.x || y !== damaged.position.y) &&
              !workState.fighters.some(fighter => isLivingFighter(fighter) && fighter.position.x === x && fighter.position.y === y)
                ? [{ x, y }] : []));
            if (allowedCells.length) {
              const pending: PendingEffect = { id: `${recovery.id}-s${currentState.sequenceNumber}`,
                type: 'PLACE', playerId: damaged.ownerId, fighterIds: [damaged.id], allowedCells,
                text: 'Разместите спасённого бойца на свободной клетке' };
              progress.damage = resolvedDamage;
              return pause({ ...workState, metadata: { ...workState.metadata, pendingEffects: [pending] } });
            }
          }
          workState = await this.abilityRegistry.triggerNewDefeats(calc.state, workState);
        }
        progress.damage = resolvedDamage;

        // 4. AFTER_COMBAT: defender first, unless the duel has ended.
        const savedAfter = progress.after;
        let after = workState.phase === GamePhase.GAME_OVER
          ? { state: workState, appliedEffects: [], manualEffects: [], paused: false }
          : savedAfter?.paused
            ? await this.cardEffectExecutor.resumeCombatEffects(workState)
            : await this.cardEffectExecutor.executeAfterCombatEffects(workState, attackerCard, defenderCard,
                combatCtx, { attackerWon, attackerDamage, defenderDamage,
                  ...(finalAttack === finalDefense && { matchedCombatValues: true }) }, cancelled);
        if (savedAfter?.paused) {
          after = { ...after, appliedEffects: [...savedAfter.appliedEffects, ...after.appliedEffects],
            manualEffects: [...savedAfter.manualEffects, ...after.manualEffects] };
        }
        progress.after = withoutState(after);
        if (after.paused) return pause(after.state);
        workState = after.state;

        const appliedEffects = [
          ...reveal.appliedEffects,
          ...calc.appliedEffects,
          ...after.appliedEffects,
        ];
        const manualEffects = [
          ...reveal.manualEffects,
          ...calc.manualEffects,
          ...after.manualEffects,
        ];

        let resolvedState = applyTerminalState(workState);

        // Per-turn флаги действий (TASK). ВАЖНО про порядок:
        //  - stateful combat-модификаторы ЭТОЙ атаки уже собраны выше (видели
        //    attackedThisTurn в значении ДО этой атаки — первая атака видит
        //    false, вторая true);
        //  - firstLossThisTurn считаем ДО установки lostCombatThisTurn: при
        //    проигрыше (won===false) это первый проигрыш хода, если флаг ещё
        //    не стоял; при победе — всегда false;
        //  - attackedThisTurn ставим в true в КОНЦЕ резолва (после сбора
        //    модификаторов), чтобы СЛЕДУЮЩАЯ атака того же хода видела true.
        const firstLossThisTurn = !attackerWon && !resolvedState.metadata.lostCombatThisTurn;
        resolvedState = {
          ...resolvedState,
          metadata: {
            ...resolvedState.metadata,
            attackedThisTurn: true,
            lostCombatThisTurn: resolvedState.metadata.lostCombatThisTurn || !attackerWon,
            wonCombatThisTurn: resolvedState.metadata.wonCombatThisTurn || attackerWon,
            combatDamageThisTurn: (resolvedState.metadata.combatDamageThisTurn ?? 0) + defenderDamage,
          },
        };

        // AFTER-COMBAT хуки способностей: защитник первым; урон применён,
        // флаги поражения проставлены, combat-модификаторы собраны. Бьём ДО
        // передачи хода (advanceTurn), чтобы любой добор/лечение/доп. действие
        // легли в ТОТ ЖЕ резолв — и независимо от того, авто-завершается ли ход.
        // Слаг резолвится с атакующего бойца (combatInfo.attackerId) внутри
        // helper'а — даже если боец повержен (он остаётся в state.fighters).
        // seq отдельно НЕ бампим: «прицеплено» к инкременту резолва ниже.
        const afterCombatCtx: AfterCombatContext = {
          playerId: attacker.ownerId,
          defenderPlayerId: defenderFighter.ownerId,
          attackerFighterId: combatInfo.attackerId,
          defenderFighterId: defenderFighter.id,
          won: attackerWon,
          damageDealt: defenderDamage,
          firstLossThisTurn,
        };
        if (resolvedState.phase !== GamePhase.GAME_OVER) {
          resolvedState = applyTerminalState(await this.triggerHeroAfterDefense(resolvedState, afterCombatCtx));
        }
        // Затем after-attack хук атакующего героя.
        // Бьём тем же ctx, ДО передачи хода, теми же seq-правилами.
        if (resolvedState.phase !== GamePhase.GAME_OVER) {
          resolvedState = applyTerminalState(await this.triggerHeroAfterCombat(resolvedState, afterCombatCtx));
        }
        // Cards stay available to the combat engine while effects resolve.
        // Cleanup puts them above any cards discarded during those effects.
        if (!combatInfo.bonusAttackName) {
          resolvedState = this.finishPlayedCardDiscard(resolvedState, attacker.ownerId, combatInfo.attackerCardId);
        }
        if (combatInfo.defenderCardId) {
          resolvedState = this.finishPlayedCardDiscard(resolvedState, defenderFighter.ownerId, combatInfo.defenderCardId);
          resolvedState = moveCombatCardToCauldron(resolvedState, defenderFighter.ownerId, combatInfo.defenderCardId);
        }
        if (!combatInfo.bonusAttackName) {
          resolvedState = moveCombatCardToCauldron(resolvedState, attacker.ownerId, combatInfo.attackerCardId);
        }
        if (defenderCard) {
          resolvedState = addToShakespeareLine(resolvedState, { playerId: defenderFighter.ownerId, card: defenderCard,
            fighterId: defenderFighter.id, opposingFighterId: attacker.id, combat: combatCtx });
        }
        if (attackerCard && !combatInfo.bonusAttackName) {
          resolvedState = addToShakespeareLine(resolvedState, { playerId: attacker.ownerId, card: attackerCard,
            fighterId: attacker.id, opposingFighterId: defenderFighter.id, combat: combatCtx });
        }
        resolvedState = await this.resolveCompletedLines(resolvedState);
        if (resolvedState.phase !== GamePhase.GAME_OVER && playerUsesCauldron(resolvedState, attacker.ownerId)) {
          resolvedState = offerSistersSpell(resolvedState, attacker.ownerId);
        }

        // Конец игры (правило «остался один живой игрок») — единый helper.
        // checkAndApplyGameOver no-op при живых > 1 (фаза/metadata не тронуты);
        // при game-over ставит GAME_OVER + winnerId + чистит combatInfo.
        const afterGameOver = this.checkAndApplyGameOver(resolvedState);
        const gameEnded = afterGameOver.phase === GamePhase.GAME_OVER;

        let newState: GameState;
        if (gameEnded) {
          newState = {
            ...afterGameOver,
            sequenceNumber: currentState.sequenceNumber + 1,
            metadata: {
              ...afterGameOver.metadata,
              lastActionAt: new Date(),
              lastActionBy: userId,
            },
          };
        } else {
          // Бой завершён. Действие списано при объявлении атаки (executeAttack),
          // поэтому здесь только смотрим остаток: >0 — ход ПРОДОЛЖАЕТСЯ (атака
          // могла быть первым действием), 0 — авто-завершение хода.
          // GAIN_ACTION/END_TURN из after-эффектов уже изменили actionsRemaining.
          // Промежуточное состояние БЕЗ инкремента seq — +1 делает advanceTurn
          // или ветка продолжения хода. Остаток/следующий игрок считаются от
          // currentTurnPlayerId (атакующего), даже если мутацию вызвал защитник
          // (CombatResolveGuard).
          const intermediate: GameState = {
            ...resolvedState,
            fighters: resolvedState.fighters.map(fighter => fighter.effects.some(effect => effect.duration === 'combat')
              ? { ...fighter, effects: fighter.effects.filter(effect => effect.duration !== 'combat') } : fighter),
            metadata: {
              ...resolvedState.metadata,
              combatInfo: undefined,
              combatResolutionProgress: undefined,
              combatEffectContinuation: undefined,
            },
          };
          const currentCombat = resolvedState.metadata.combatInfo;
          const followUp = currentCombat?.followUpAttack;
          const targetId = currentCombat?.targetFighterId ?? defenderFighter.id;
          const participants = [attacker.id, targetId];
          const canFight = participants.every((id) =>
            intermediate.fighters.some((f) => f.id === id && !f.isDefeated && f.health > 0),
          );
          if (followUp && canFight) {
            const startedAt = actionNow(context);
            newState = {
              ...intermediate,
              phase: GamePhase.COMBAT,
              sequenceNumber: currentState.sequenceNumber + 1,
              metadata: {
                ...intermediate.metadata,
                lastActionAt: startedAt,
                lastActionBy: userId,
                combatInfo: {
                  attackerId: attacker.id,
                  defenderId: combatInfo.defenderId,
                  targetFighterId: targetId,
                  attackerCardId: `bonus-attack::${currentState.sequenceNumber + 1}`,
                  bonusAttackName: followUp.name,
                  bonusAttackBoost: followUp.boost,
                  attackValue: followUp.value,
                  defenseValue: 0,
                  startedAt,
                  timeoutAt: new Date(startedAt.getTime() + DEFENSE_TIMEOUT_SECONDS * 1000),
                },
              },
            };
          } else if (getActionsRemaining(intermediate) > 0) {
            // У атакующего остались действия — возвращаем ему ход (свой +1 к seq)
            newState = {
              ...intermediate,
              phase: GamePhase.ACTION_MANEUVER,
              sequenceNumber: currentState.sequenceNumber + 1,
              metadata: {
                ...intermediate.metadata,
                lastActionAt: new Date(),
                lastActionBy: userId,
              },
            };
          } else {
            newState = await this.advanceTurn(intermediate, userId);
          }
        }

        // R-01 (DE-018 tail, F-01): the public record of this combat — its fired
        // effects in order with their causes — rides on the snapshot that
        // resolved it; filterPrivateData drops owner-only details per viewer.
        const attackerBoostCardIds = [combatInfo.abilityBoostCardId, combatInfo.cardBoostCardId].filter(
          (id): id is string => !!id && (currentState.discardPiles[attacker.ownerId] ?? []).some(card => card.id === id),
        );
        newState = {
          ...newState,
          metadata: {
            ...newState.metadata,
            lastCombat: {
              n: (currentState.metadata.lastCombat?.n ?? 0) + 1,
              seq: newState.sequenceNumber,
              attackerFighterId: attacker.id,
              targetFighterId: defenderFighter.id,
              attackerPlayerId: attacker.ownerId,
              defenderPlayerId: combatInfo.defenderId,
              attackerCardId: combatInfo.attackerCardId,
              ...(combatInfo.defenderCardId ? { defenderCardId: combatInfo.defenderCardId } : {}),
              attackerBoostCardIds,
              finalAttack,
              finalDefense,
              ...(auraAttackBonus ? { auraAttackBonus } : {}),
              ...(auraDefenseBonus ? { auraDefenseBonus } : {}),
              defenderDamage,
              attackerWon,
              attackerCardCancelled: cancelled.attacker,
              defenderCardCancelled: cancelled.defender,
              appliedEffects: buildCombatEffectLog([
                { timing: 'IMMEDIATELY', results: reveal.appliedEffects },
                { timing: 'DURING', results: calc.appliedEffects },
                { timing: 'AFTER', results: after.appliedEffects },
              ], attacker.ownerId, newState),
            },
          },
        };

        this.metrics.incrementGameAction('resolveCombat', undefined, 'success');

        return {
          success: true,
          gameState: newState,
          metadata: {
            action: 'resolveCombat',
            performedAt: new Date(),
            performedBy: userId,
            sequenceNumber: newState.sequenceNumber,
            // Лог эффектов для Game Tester: применённые + требующие рук
            appliedEffects,
            manualEffects,
            combatSummary: {
              finalAttack,
              finalDefense,
              attackerDamage,
              defenderDamage,
              attackerWon,
              attackerCardCancelled: cancelled.attacker,
              defenderCardCancelled: cancelled.defender,
            },
          },
        };
      } catch (error) {
        this.logger.error(
          `Ошибка при разрешении боя [gameId=${context.gameId}]: ${error}`,
          { gameId: context.gameId, userId: context.userId, dto },
        );
        this.metrics.incrementError('GameActionExecutor', 'executeResolveCombat', error instanceof Error ? error.name : 'unknown');
        return {
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error',
        };
      }
    });
  }

  /**
   * Завершить ход
   */
  async executeEndTurn(
    dto: EndTurnDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first' };
    }
    if (context.currentState.metadata.combatResolutionProgress) {
      return { success: false, error: 'Resolve the pending combat effect first' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    try {
      const { userId, currentState } = context;

      // Валидация
      const validation = this.rulesValidator.validateEndTurn(currentState, userId);
      if (!validation.valid) {
        return {
          success: false,
          error: validation.error || 'End turn validation failed',
        };
      }

      // Передаём ход следующему игроку: сразу ACTION_MANEUVER без добора карты
      // (фаза TURN_START пропускается — см. advanceTurn)
      const newState = await this.advanceTurn(currentState, userId);

      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'endTurn',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
        },
      };
    } catch (error) {
      this.logger.error(`Ошибка при завершении хода: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  /**
   * Legacy endpoint: passing cannot replace a mandatory action.
   */
  async executePass(
    dto: PassDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    return { success: false, error: 'Passing is not a legal action; use maneuver even without movement' };
  }

  /**
   * Переключить дверь (специальная способность Bjorn)
   */
  async executeToggleDoor(
    dto: ToggleDoorDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first' };
    }
    if (context.currentState.metadata.combatResolutionProgress) {
      return { success: false, error: 'Resolve the pending combat effect first' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    try {
      const { userId, currentState } = context;

      // Валидация
      const validation = this.rulesValidator.validateToggleDoor(
        currentState,
        dto.x,
        dto.y,
        userId,
      );

      if (!validation.valid) {
        return {
          success: false,
          error: validation.error || 'Toggle door validation failed',
          ...(validation.code ? { code: validation.code } : {}),
        };
      }

      const doorKey = `${dto.x}:${dto.y}`;
      const currentOpen = currentState.boardState.doors?.[doorKey] ?? false;

      const toggledState: GameState = {
        ...currentState,
        sequenceNumber: currentState.sequenceNumber + 1,
        boardState: {
          ...currentState.boardState,
          doors: {
            ...currentState.boardState.doors,
            [doorKey]: !currentOpen,
          },
        },
        metadata: {
          ...currentState.metadata,
          lastActionAt: new Date(),
          lastActionBy: userId,
        },
      };

      const newState = await this.consumeAction(toggledState, userId);

      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'toggleDoor',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
        },
      };
    } catch (error) {
      this.logger.error(`Ошибка при переключении двери: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  /**
   * Сменить стойку героя (STANCE-подсистема).
   *
   * Мутация-аналог toggleDoor/pass, но НЕ тратит действие (выбор стойки
   * бесплатен — размещение / начало хода / «Change size»-карты). Валидация:
   *  - у вызвавшего игрока есть HERO-боец (его герой);
   *  - этот герой stance-aware (registry.getStances непустой);
   *  - dto.stanceId существует среди стоек героя.
   * Эффект: metadata.heroStances[userId] = stanceId, seq +1, no-op для действий.
   */
  async executeSetStance(
    dto: { gameId: string; stanceId: string },
    context: ActionContext,
  ): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first' };
    }
    if (context.currentState.metadata.combatResolutionProgress) {
      return { success: false, error: 'Resolve the pending combat effect first' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    try {
      const { userId, currentState } = context;

      // HERO-боец вызвавшего (его герой) — источник слага для реестра стоек.
      const hero = currentState.fighters.find(
        (f) => f.ownerId === userId && f.type === FighterType.HERO,
      );
      if (!hero) {
        return { success: false, error: 'У игрока нет героя на доске' };
      }

      const slug = hero.heroSlug ?? hero.heroId;
      const stanceIds = this.abilityRegistry.getStances(slug);
      if (stanceIds.length === 0) {
        return { success: false, error: 'У этого героя нет стоек' };
      }
      if (!stanceIds.includes(dto.stanceId)) {
        return {
          success: false,
          error: `Неизвестная стойка «${dto.stanceId}» (доступны: ${stanceIds.join(', ')})`,
        };
      }
      // RULE-03: стойку выбирают только в начале игры (Alice «When you place
      // Alice, choose…»), один раз и до первого действия своего первого хода.
      // Дальше стойку меняют только эффекты (CHANGE_SIZE, авто-флип Ali).
      if (!abilityConfigFor(slug)?.stanceChoiceAtStart) {
        return { success: false, error: 'Стойку этого героя меняют только эффекты карт и способности' };
      }
      if (currentState.metadata.heroStances?.[userId] !== undefined) {
        return { success: false, error: 'Стойка уже выбрана — дальше её меняют только эффекты карт' };
      }
      const firstTurn = currentState.turnCount <= Math.max(1, currentState.players.length);
      if (!firstTurn || getActionsRemaining(currentState) < ACTIONS_PER_TURN) {
        return { success: false, error: 'Стойку выбирают в начале игры, до первого действия' };
      }

      const newState: GameState = {
        ...currentState,
        sequenceNumber: currentState.sequenceNumber + 1,
        metadata: {
          ...currentState.metadata,
          lastActionAt: new Date(),
          lastActionBy: userId,
          heroStances: {
            ...(currentState.metadata.heroStances ?? {}),
            [userId]: dto.stanceId,
          },
        },
      };

      return {
        success: true,
        gameState: newState,
        metadata: {
          action: 'setStance',
          performedAt: new Date(),
          performedBy: userId,
          sequenceNumber: newState.sequenceNumber,
        },
      };
    } catch (error) {
      this.logger.error(`Ошибка при смене стойки: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  /**
   * Найти сыгранную карту в руке игрока.
   * Принимает и instance id (`${cardId}::n`), и базовый cardId —
   * тот же предикат, что в GameRulesValidator (validateAttackWithParams и др.).
   */
  private findHandCard(state: GameState, userId: string, cardId: string): HandCard | undefined {
    return state.handZones[userId]?.cards.find(
      (c) => c.id === cardId || c.cardId === cardId,
    );
  }

  /**
   * Сумма ADD-модификаторов (та же семантика, что в CombatResolverService.
   * sumValueModifiers — приватен там, поэтому считаем здесь). SET/MULTIPLY/
   * IGNORE сознательно игнорируются: stateful-хук аддитивен к итогам боя.
   */
  private sumAddModifiers(modifiers: readonly ValueModifier[]): number {
    return modifiers.reduce(
      (sum, m) => (m.type === ValueModifierType.ADD ? sum + m.value : sum),
      0,
    );
  }

  /**
   * Найти карту по instance id где угодно: руки, сбросы, полные списки колод.
   * Нужен resolveCombat — сыгранные карты боя уже в сбросе.
   */
  private findCardAnywhere(state: GameState, cardId: string): Card | null {
    for (const handZone of Object.values(state.handZones)) {
      const card = handZone.cards.find((c) => c.id === cardId);
      if (card) return card;
    }
    for (const pile of Object.values(state.discardPiles)) {
      const card = pile.find((c) => c.id === cardId);
      if (card) return card;
    }
    for (const deck of Object.values(state.decks)) {
      const card = deck.cards.find((c) => c.id === cardId);
      if (card) return card;
    }
    return null;
  }
}
