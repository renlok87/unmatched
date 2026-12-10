import type {
  GameState,
  CombatState,
  HandCard,
  PendingEffect,
} from '../../models';
import {
  GamePhase,
  CardType,
  EffectType,
  DEFENSE_TIMEOUT_SECONDS,
  RESOLVE_TIMEOUT_SECONDS,
  getActionsRemaining,
  getFighterAttackType,
} from '../../models';
import type { AfterCombatContext } from '../../abilities/hero-ability-registry';
import { overridesOpposingCombatValue } from '../../effects/card-effect-executor.service';
import { isCellPassable, isLivingFighter } from '../../movement/traversal';
import { boardDistance, hasTopology, isAdjacent as isBoardAdjacent } from '../../engine/board-topology';
import {
  areFightersAdjacent,
  getFighterOccupiedPositions,
  getHighGroundAttackBonus,
  getItemTokenCombatBonus,
  isLargeFighter,
} from '../../../games/board-mechanics';
import { hasFog, isInvisibleMan } from '../../engine/invisible-man';
import { applyTerminalState } from '../../engine/terminal-state';
import { applyDamagePacket } from '../../engine/fighter-damage';
import { hasGlamour } from '../../engine/titania';
import { isTrick } from '../../engine/loki';
import { moveCombatCardToCauldron, offerSistersSpell, playerUsesCauldron } from '../../engine/sisters';
import { addToShakespeareLine } from '../../engine/shakespeare';
import { yennengaDamagePending } from '../../engine/yennenga';
import { isBasketDefenseCard } from '../../engine/little-red-basket';
import { numberCardOptions } from '../../effects/card-value-choice';
import { buildCombatEffectLog } from '../../effects/combat-effect-log';
import type { CombatResolutionProgress } from '../../engine/combat-progress';
import type {
  AttackDto,
  PlayDefenseDto,
  ResolveCombatDto,
} from '../../../games/dto/gameplay.dto';
import {
  type ActionContext,
  type ActionExecutorDeps,
  type ActionResult,
  type TurnLifecyclePort,
  abilityBoostAllowed,
  actionNow,
  findCardAnywhere,
  findHandCard,
  finishPlayedCardDiscard,
  nextActionCount,
  sumAddModifiers,
} from './action-handler.types';

/**
 * BUG-LIVE-02: returns true only when a caller's resolveCombat request is provably
 * racing an already-completed combat (stale expectedSequenceNumber strictly before
 * state.sequenceNumber, metadata.lastCombat finished strictly after expectedSequenceNumber,
 * and caller was a participant in that combat). Never masks illegal calls at current seq
 * or without expectedSequenceNumber.
 */
export function isAlreadyResolvedCombatRace(
  state: Pick<GameState, 'sequenceNumber' | 'metadata'>,
  userId: string,
  expectedSequenceNumber?: number,
): boolean {
  if (
    typeof expectedSequenceNumber !== 'number' ||
    !Number.isInteger(expectedSequenceNumber) ||
    expectedSequenceNumber < 0
  ) {
    return false;
  }
  if (expectedSequenceNumber >= state.sequenceNumber) {
    return false;
  }
  const lastCombat = state.metadata.lastCombat;
  if (!lastCombat || lastCombat.seq <= expectedSequenceNumber) {
    return false;
  }
  return lastCombat.attackerPlayerId === userId || lastCombat.defenderPlayerId === userId;
}

export class CombatActionHandler {
  constructor(
    private readonly deps: ActionExecutorDeps,
    private readonly lifecycle: TurnLifecyclePort,
  ) {}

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
    return this.deps.metrics.measureServiceDuration('executeAttack', 'GameActionExecutor', async () => {
      try {
        const { userId, currentState } = context;

        const validation = await this.deps.metrics.measureValidation('attack', () =>
          this.deps.rulesValidator.validateAttackWithParams(
            currentState,
            dto.attackerId,
            dto.targetId,
            dto.cardId,
            userId,
          ),
        );

        if (!validation.valid) {
          this.deps.metrics.incrementGameAction('attack', undefined, 'error');
          return {
            success: false,
            error: validation.error || 'Attack validation failed',
            ...(validation.code ? { code: validation.code } : {}),
          };
        }

        const attacker = currentState.fighters.find((f) => f.id === dto.attackerId);
        const target = currentState.fighters.find((f) => f.id === dto.targetId);

        if (!attacker || !target) {
          this.deps.metrics.incrementGameAction('attack', undefined, 'error');
          return { success: false, error: 'Attacker or target not found' };
        }
        if (target.id === attacker.id || target.ownerId === userId) {
          this.deps.metrics.incrementGameAction('attack', undefined, 'error');
          return { success: false, error: 'Cannot attack your own fighter', code: 'FRIENDLY_FIRE' };
        }

        let adjacent = await this.deps.adjacencyService.isAdjacent(
          currentState,
          attacker.position,
          target.position,
        );
        const hasSecondaryFootprint = Boolean(attacker.secondaryPosition || target.secondaryPosition);
        if (!adjacent && hasSecondaryFootprint) {
          const aPositions = getFighterOccupiedPositions(attacker);
          const tPositions = getFighterOccupiedPositions(target);
          outerAdj: for (const pa of aPositions) {
            for (const pb of tPositions) {
              if (pa === attacker.position && pb === target.position) continue;
              if (await this.deps.adjacencyService.isAdjacent(currentState, pa, pb)) {
                adjacent = true;
                break outerAdj;
              }
            }
          }
        }
        const attackType = getFighterAttackType(attacker);
        let inRange = adjacent;
        if (!inRange && attackType === 'ranged') {
          inRange = this.deps.adjacencyService.isInSameZone(
            currentState,
            attacker.position,
            target.position,
          );
          if (!inRange && hasSecondaryFootprint) {
            const aPositions = getFighterOccupiedPositions(attacker);
            const tPositions = getFighterOccupiedPositions(target);
            outerZone: for (const pa of aPositions) {
              for (const pb of tPositions) {
                if (pa === attacker.position && pb === target.position) continue;
                if (this.deps.adjacencyService.isInSameZone(currentState, pa, pb)) {
                  inRange = true;
                  break outerZone;
                }
              }
            }
          }
        }

        if (!inRange) {
          const distBetween = (pa: { x: number; y: number }, pb: { x: number; y: number }) =>
            hasTopology(currentState.boardState)
              ? boardDistance(currentState.boardState, pa, pb)
              : this.deps.adjacencyService.manhattanDistance(pa, pb);
          let range = distBetween(attacker.position, target.position);
          if (hasSecondaryFootprint) {
            for (const pa of getFighterOccupiedPositions(attacker)) {
              for (const pb of getFighterOccupiedPositions(target)) {
                if (pa === attacker.position && pb === target.position) continue;
                range = Math.min(range, distBetween(pa, pb));
              }
            }
          }
          const attackerSlug = attacker.heroSlug ?? attacker.heroId;
          const attackerStance = currentState.metadata.heroStances?.[attacker.ownerId];
          if (
            this.deps.abilityRegistry.canAttackAtRange(
              attackerSlug,
              attacker.id,
              target.id,
              range,
              attackerStance,
            )
          ) {
            inRange = true;
          } else if (isLargeFighter(attacker)) {
            const largeReach = currentState.boardState.mechanics?.largeFighterSupport?.meleeReachSpaces ?? 2;
            if (range >= 1 && range <= largeReach) {
              inRange = true;
            }
          }
        }

        if (!inRange) {
          this.deps.metrics.incrementGameAction('attack', undefined, 'error');
          return {
            success: false,
            error:
              attackType === 'ranged'
                ? 'Ranged attack: target must be adjacent or in the same zone as attacker'
                : 'Melee attack: target must be adjacent to attacker',
          };
        }

        const playedCard = findHandCard(currentState, userId, dto.cardId);

        // UIBUG-008: Cards whose printed rule restricts targeting to an adjacent fighter (e.g. Tomoe Gozen — Witness My Last Battle).
        const playedCardRuleText = [
          playedCard?.text ?? '',
          ...(playedCard?.effects?.map((e) => e.text ?? '') ?? []),
        ].join(' ');
        const requiresAdjacentOnly =
          Boolean(playedCard) &&
          (/only target a fighter adjacent/i.test(playedCardRuleText) ||
            /^witness my last battle$/i.test(playedCard?.name ?? ''));
        if (requiresAdjacentOnly && !adjacent) {
          this.deps.metrics.incrementGameAction('attack', undefined, 'error');
          return {
            success: false,
            error: 'Эта атака может быть нацелена только на смежного бойца',
            code: 'TARGET_NOT_ADJACENT',
          };
        }
        const attackFaceUp =
          Boolean(playedCard) &&
          (/play (?:it|this card) face up/i.test(playedCardRuleText) ||
            /^witness my last battle$/i.test(playedCard?.name ?? ''));

        let abilityBoostCard: HandCard | undefined;
        if (dto.abilityBoostCardId) {
          abilityBoostCard = findHandCard(currentState, userId, dto.abilityBoostCardId);
          if (!abilityBoostCard) {
            this.deps.metrics.incrementGameAction('attack', undefined, 'error');
            return { success: false, error: 'Ability boost card not in hand' };
          }
          if (abilityBoostCard.id === playedCard?.id) {
            this.deps.metrics.incrementGameAction('attack', undefined, 'error');
            return { success: false, error: 'Нельзя BOOST-ить атаку той же картой' };
          }
          if (!abilityBoostAllowed(this.deps.abilityRegistry, attacker)) {
            this.deps.metrics.incrementGameAction('attack', undefined, 'error');
            return {
              success: false,
              error: 'Способность героя не разрешает BOOST этой атаки (только атака самого героя)',
            };
          }
          if (isTrick(abilityBoostCard)) {
            this.deps.metrics.incrementGameAction('attack', undefined, 'error');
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
            this.deps.metrics.incrementGameAction('attack', undefined, 'error');
            return {
              success: false,
              error: 'У карты нет значения усиления (BOOST)',
              code: 'BOOST_NO_VALUE',
            };
          }
        }

        let nextState = currentState;
        if (playedCard) {
          nextState = await this.deps.deckManagement.discardCard(nextState, userId, playedCard.id, undefined, true);
        }
        if (abilityBoostCard) {
          nextState = await this.deps.deckManagement.discardCard(nextState, userId, abilityBoostCard.id, undefined, true);
        }

        const combatState: CombatState = {
          attackerId: dto.attackerId,
          defenderId: target.ownerId,
          targetFighterId: target.id,
          attackerCardId: playedCard?.id ?? dto.cardId,
          attackValue: playedCard?.attackValue ?? 0,
          boostValue: abilityBoostCard?.boostValue ?? 0,
          abilityBoostCardId: abilityBoostCard?.id,
          defenseValue: 0,
          ...(attackFaceUp && { attackFaceUp: true }),
          startedAt: actionNow(context),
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
            actionsRemaining: Math.max(0, getActionsRemaining(currentState) - 1),
            actionsTakenThisTurn: nextActionCount(currentState),
          },
        };

        this.deps.metrics.incrementGameAction('attack', undefined, 'success');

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
        this.deps.logger.error(
          `Ошибка при выполнении атаки [gameId=${context.gameId}]: ${error}`,
          { gameId: context.gameId, userId: context.userId, dto },
        );
        this.deps.metrics.incrementError('GameActionExecutor', 'executeAttack', error instanceof Error ? error.name : 'unknown');
        return {
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error',
        };
      }
    });
  }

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

      if (currentState.phase !== GamePhase.COMBAT) {
        return { success: false, error: 'Not in combat phase' };
      }

      const combatInfo = currentState.metadata.combatInfo;
      if (!combatInfo) {
        return { success: false, error: 'No combat in progress' };
      }

      if (combatInfo.defenderId !== userId) {
        return { success: false, error: 'Only defender can play defense' };
      }

      if (combatInfo.timeoutAt && combatInfo.timeoutAt.getTime() <= actionNow(context).getTime()) {
        return { success: false, error: 'Defense window has expired' };
      }

      const validation = this.deps.rulesValidator.validateDefense(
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

      const defendingFighter =
        (combatInfo.targetFighterId
          ? currentState.fighters.find((f) => f.id === combatInfo.targetFighterId)
          : undefined) ??
        currentState.fighters.find((f) => f.ownerId === combatInfo.defenderId);
      const defenseCardForBanner = findHandCard(currentState, userId, dto.cardId);
      if (defendingFighter && defenseCardForBanner) {
        const bannerCheck = this.deps.rulesValidator.validateBanner(
          currentState,
          defenseCardForBanner,
          defendingFighter,
        );
        if (!bannerCheck.valid) {
          return { success: false, error: bannerCheck.error };
        }
      }

      const playedCard = findHandCard(currentState, userId, dto.cardId);

      let nextState = currentState;
      if (playedCard) {
        nextState = await this.deps.deckManagement.discardCard(nextState, userId, playedCard.id, undefined, true);
      }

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
      this.deps.logger.error(`Ошибка при игре защиты: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

  async executeResolveCombat(
    dto: ResolveCombatDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (context.currentState.metadata.pendingManeuver || context.currentState.metadata.pendingHandDiscard) {
      return { success: false, error: 'Resolve the pending resource choice first', code: 'PENDING_CHOICE_OPEN' };
    }
    if ((context.currentState.metadata.pendingEffects?.length ?? 0) > 0) {
      return { success: false, error: 'Resolve the pending choice first', code: 'PENDING_CHOICE_OPEN' };
    }
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      if (isAlreadyResolvedCombatRace(context.currentState, context.userId, dto.expectedSequenceNumber)) {
        return { success: false, error: 'Combat has already been resolved', code: 'COMBAT_ALREADY_RESOLVED' };
      }
      return { success: false, error: 'Game is already over' };
    }
    return this.deps.metrics.measureServiceDuration('executeResolveCombat', 'GameActionExecutor', async () => {
      try {
        const { userId, currentState } = context;
        if (currentState.metadata.combatResolutionProgress && currentState.metadata.pendingEffects?.length) {
          return { success: false, error: 'Resolve the pending combat effect first', code: 'PENDING_CHOICE_OPEN' };
        }
        const progress: CombatResolutionProgress = { ...currentState.metadata.combatResolutionProgress };
        let combatStateForEffects = currentState;
        if (progress.defeatedBefore) {
          const previouslyDefeated = new Set(progress.defeatedBefore);
          const before = {
            ...currentState,
            fighters: currentState.fighters.map((fighter) => fighter.isDefeated &&
              !previouslyDefeated.has(fighter.id)
              ? { ...fighter, health: 1, isDefeated: false }
              : fighter),
          };
          combatStateForEffects = await this.deps.abilityRegistry.triggerNewDefeats(before, currentState);
          delete progress.defeatedBefore;
        }
        const pause = (state: GameState): ActionResult => ({
          success: true,
          gameState: {
            ...state, phase: GamePhase.COMBAT_RESOLVE,
            sequenceNumber: currentState.sequenceNumber + 1,
            metadata: {
              ...state.metadata, combatResolutionProgress: progress,
              lastActionAt: new Date(), lastActionBy: userId,
            },
          },
          metadata: {
            action: 'resolveCombat', performedAt: new Date(), performedBy: userId,
            sequenceNumber: currentState.sequenceNumber + 1,
          },
        });
        const withoutState = <T extends { state: GameState }>(result: T): Omit<T, 'state'> => {
          const { state: _state, ...rest } = result;
          return rest;
        };

        if (currentState.phase !== GamePhase.COMBAT && currentState.phase !== GamePhase.COMBAT_RESOLVE) {
          if (isAlreadyResolvedCombatRace(currentState, userId, dto.expectedSequenceNumber)) {
            return { success: false, error: 'Combat has already been resolved', code: 'COMBAT_ALREADY_RESOLVED' };
          }
          this.deps.metrics.incrementGameAction('resolveCombat', undefined, 'error');
          return { success: false, error: 'Not in combat phase' };
        }

        const combatInfo = currentState.metadata.combatInfo;
        if (!combatInfo) {
          if (isAlreadyResolvedCombatRace(currentState, userId, dto.expectedSequenceNumber)) {
            return { success: false, error: 'Combat has already been resolved', code: 'COMBAT_ALREADY_RESOLVED' };
          }
          this.deps.metrics.incrementGameAction('resolveCombat', undefined, 'error');
          return { success: false, error: 'No combat in progress' };
        }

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

        const attacker = currentState.fighters.find((f) => f.id === combatInfo.attackerId);
        const defenderFighter =
          (combatInfo.targetFighterId
            ? currentState.fighters.find((f) => f.id === combatInfo.targetFighterId)
            : undefined) ??
          currentState.fighters.find((f) => f.ownerId === combatInfo.defenderId);

        if (!attacker || !defenderFighter) {
          this.deps.metrics.incrementGameAction('resolveCombat', undefined, 'error');
          return { success: false, error: 'Combat participants not found' };
        }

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
          : findCardAnywhere(currentState, combatInfo.attackerCardId);
        const committedDefense = combatInfo.defenderCardId
          ? findCardAnywhere(currentState, combatInfo.defenderCardId)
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

        // 1. ON_REVEAL
        const savedReveal = progress.reveal;
        let reveal = savedReveal
          ? savedReveal.paused
            ? await this.deps.cardEffectExecutor.resumeCombatEffects(combatStateForEffects)
            : { ...savedReveal, state: combatStateForEffects }
          : await this.deps.cardEffectExecutor.executeRevealEffects(combatStateForEffects, attackerCard, defenderCard, combatCtx);
        if (savedReveal?.paused) {
          reveal = {
            ...reveal,
            appliedEffects: [...savedReveal.appliedEffects, ...reveal.appliedEffects],
            manualEffects: [...savedReveal.manualEffects, ...reveal.manualEffects],
          };
        }
        progress.reveal = withoutState(reveal);
        if (reveal.paused) return pause(reveal.state);
        const cancelled = {
          attacker: reveal.attackerCardCancelled,
          defender: reveal.defenderCardCancelled,
        };

        // 2. DURING_COMBAT
        const savedCalculation = progress.calculation;
        let calc = savedCalculation
          ? savedCalculation.paused
            ? await this.deps.cardEffectExecutor.resumeCombatEffects(reveal.state)
            : { ...savedCalculation, state: reveal.state }
          : await this.deps.cardEffectExecutor.executeCombatEffects(reveal.state, attackerCard, defenderCard, {
              ...combatCtx,
              attackValue: cancelled.attacker
                ? (attackerCard?.attackValue ?? combatCtx.attackValue)
                : combatCtx.attackValue + (combatInfo.boostValue ?? 0) + (combatInfo.revealedAttackBoost ?? 0),
              defenseValue: cancelled.defender ? (defenderCard?.defenseValue ?? combatCtx.defenseValue)
                : combatCtx.defenseValue + (combatInfo.revealedDefenseBoost ?? 0),
            }, cancelled, reveal);
        if (savedCalculation?.paused) {
          calc = {
            ...calc,
            appliedEffects: [...savedCalculation.appliedEffects, ...calc.appliedEffects],
            manualEffects: [...savedCalculation.manualEffects, ...calc.manualEffects],
          };
        }
        progress.calculation = withoutState(calc);
        if (calc.paused) return pause(calc.state);
        if ('attackerCardCancelled' in calc) cancelled.attacker = calc.attackerCardCancelled === true;
        if ('defenderCardCancelled' in calc) cancelled.defender = calc.defenderCardCancelled === true;

        const heroMods = this.deps.combatResolver.getHeroCombatModifiers(attacker, defenderFighter, {
          attackerId: attacker.id,
          defenderId: defenderFighter.id,
          attackCardId: combatInfo.attackerCardId,
          defenseCardId: combatInfo.defenderCardId,
        });

        const statefulAttackMods = this.deps.abilityRegistry.getStatefulCombatModifiers(
          attacker.heroSlug ?? attacker.heroId,
          calc.state,
          combatInfo,
          attacker,
          'attacker',
        );
        const statefulAttack = sumAddModifiers(statefulAttackMods);
        const statefulDefense = sumAddModifiers(
          this.deps.abilityRegistry.getStatefulCombatModifiers(
            defenderFighter.heroSlug ?? defenderFighter.heroId,
            calc.state,
            combatInfo,
            defenderFighter,
            'defender',
          ),
        );

        const currentAttacker = calc.state.fighters.find(f => f.id === attacker.id) ?? attacker;
        const currentDefender = calc.state.fighters.find(f => f.id === defenderFighter.id) ?? defenderFighter;
        const turnAttack = currentAttacker.effects.reduce(
          (sum, effect) => effect.type === 'turnAttackBonus' ? sum + (effect.value ?? 0) : sum, 0,
        );
        // Hanging Gardens High Ground: +1 to adjacent attacks along highGroundArrows; cannot be cancelled by Feint.
        const highGroundBonus = areFightersAdjacent(
          calc.state.boardState,
          currentAttacker,
          currentDefender,
          isBoardAdjacent,
        )
          ? getHighGroundAttackBonus(calc.state.boardState, currentAttacker, currentDefender)
          : 0;
        const itemTokenAttackBonus = getItemTokenCombatBonus(currentAttacker);
        const itemTokenDefenseBonus = defenderCard ? getItemTokenCombatBonus(currentDefender) : 0;
        const fixed = calc.state.metadata.fixedTurnCardValue;
        const fixedAttack = !!attackerCard && fixed?.playerId === attacker.ownerId ? fixed.value : undefined;
        const fixedDefense = !!defenderCard && fixed?.playerId === defenderFighter.ownerId ? fixed.value : undefined;
        const valueEffects = [...reveal.appliedEffects, ...calc.appliedEffects];
        const ignoreAttack = overridesOpposingCombatValue(defenderCard, defenderFighter.ownerId, valueEffects, 'ignore');
        const ignoreDefense = reveal.ignoreDefense ||
          overridesOpposingCombatValue(attackerCard, attacker.ownerId, valueEffects, 'ignore');
        const lockAttack = overridesOpposingCombatValue(defenderCard, defenderFighter.ownerId, valueEffects, 'printed');
        const lockDefense = overridesOpposingCombatValue(attackerCard, attacker.ownerId, valueEffects, 'printed');
        const applyAttackAura = !progress.damage && !combatInfo.bonusAttackName && fixedAttack === undefined &&
          !ignoreAttack && !lockAttack;
        const applyDefenseAura = !progress.damage && !!combatInfo.defenderCardId && fixedDefense === undefined &&
          !ignoreDefense && !lockDefense;
        const auraAttackBonus = progress.damage?.auraAttackBonus ?? (applyAttackAura
          ? sumAddModifiers(this.deps.abilityRegistry.getAuraCombatModifiers(calc.state, attacker, 'attacker')) : 0);
        const auraDefenseBonus = progress.damage?.auraDefenseBonus ?? (applyDefenseAura
          ? sumAddModifiers(this.deps.abilityRegistry.getAuraCombatModifiers(calc.state, defenderFighter, 'defender')) : 0);
        const abilityAttackBonus = progress.damage?.abilityAttackBonus ??
          (fixedAttack === undefined && !ignoreAttack && !lockAttack && statefulAttack > 0 ? statefulAttack : 0);
        const rawAbilitySource = abilityAttackBonus > 0
          ? statefulAttackMods.find(m => m.value > 0 && m.source)?.source : undefined;
        const abilityAttackName = progress.damage?.abilityAttackName ??
          rawAbilitySource?.replace(/^hero-ability:[^:]+:/, '');
        const finalAttack = progress.damage?.finalAttack ?? fixedAttack ??
          (ignoreAttack ? 0 : lockAttack ? (attackerCard?.attackValue ?? calc.finalAttack) + highGroundBonus :
            Math.max(0, calc.finalAttack + heroMods.attackModifier + statefulAttack + auraAttackBonus + turnAttack + highGroundBonus + itemTokenAttackBonus));
        const finalDefense = progress.damage?.finalDefense ?? fixedDefense ??
          (ignoreDefense ? 0 : lockDefense ? defenderCard?.defenseValue ?? calc.finalDefense :
            Math.max(0, calc.finalDefense + heroMods.defenseModifier + statefulDefense + auraDefenseBonus + itemTokenDefenseBonus +
              (defenderCard && isInvisibleMan(defenderFighter) && hasFog(calc.state.boardState, defenderFighter.position) ? 1 : 0)));

        const participantsAlive = [attacker.id, defenderFighter.id].every(id =>
          calc.state.fighters.some(f => f.id === id && f.health > 0 && !f.isDefeated));
        const damage = calc.state.phase === GamePhase.GAME_OVER || !participantsAlive || calc.preventDamageToDefender
          ? 0 : Math.min(Math.max(0, finalAttack - finalDefense), calc.defenderDamageLimit ?? Infinity);
        const attackerDamage = progress.damage?.attackerDamage ??
          (calc.reflectDamageFromDefender && !calc.preventDamageToAttacker ? damage : 0);
        const defenderDamage = progress.damage?.defenderDamage ?? (calc.reflectDamageFromDefender ? 0 : damage);
        const attackerWon = defenderDamage > 0;
        const resolvedDamage = {
          finalAttack, finalDefense, attackerDamage, defenderDamage, attackerWon,
          auraAttackBonus, auraDefenseBonus, abilityAttackBonus, abilityAttackName,
        };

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
            workState = {
              ...workState,
              fighters: workState.fighters.map(fighter => fighter.id === damaged.id
                ? { ...fighter, health: Math.min(fighter.maxHealth, recovery.value ?? 4), isDefeated: false } : fighter),
            };
            const allowedCells = workState.boardState.cells.flatMap((row, y) => row.flatMap((cell, x) =>
              isCellPassable(cell) && (x !== damaged.position.x || y !== damaged.position.y) &&
              !workState.fighters.some(fighter => isLivingFighter(fighter) && fighter.position.x === x && fighter.position.y === y)
                ? [{ x, y }] : []));
            if (allowedCells.length) {
              const pending: PendingEffect = {
                id: `${recovery.id}-s${currentState.sequenceNumber}`,
                type: 'PLACE', playerId: damaged.ownerId, fighterIds: [damaged.id], allowedCells,
                text: 'Разместите спасённого бойца на свободной клетке',
              };
              progress.damage = resolvedDamage;
              return pause({ ...workState, metadata: { ...workState.metadata, pendingEffects: [pending] } });
            }
          }
          workState = await this.deps.abilityRegistry.triggerNewDefeats(calc.state, workState);
        }
        progress.damage = resolvedDamage;

        // 4. AFTER_COMBAT
        const savedAfter = progress.after;
        let after = workState.phase === GamePhase.GAME_OVER
          ? { state: workState, appliedEffects: [], manualEffects: [], paused: false }
          : savedAfter?.paused
            ? await this.deps.cardEffectExecutor.resumeCombatEffects(workState)
            : await this.deps.cardEffectExecutor.executeAfterCombatEffects(workState, attackerCard, defenderCard,
                combatCtx, {
                  attackerWon, attackerDamage, defenderDamage,
                  ...(finalAttack === finalDefense && { matchedCombatValues: true }),
                }, cancelled);
        if (savedAfter?.paused) {
          after = {
            ...after,
            appliedEffects: [...savedAfter.appliedEffects, ...after.appliedEffects],
            manualEffects: [...savedAfter.manualEffects, ...after.manualEffects],
          };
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

        const firstLossThisTurn = !attackerWon && !resolvedState.metadata.lostCombatThisTurn;
        const prevAttackedFighters = resolvedState.metadata.attackedFighterIdsThisTurn ?? [];
        const attackedFighterIdsThisTurn = prevAttackedFighters.includes(attacker.id)
          ? prevAttackedFighters
          : [...prevAttackedFighters, attacker.id];
        resolvedState = {
          ...resolvedState,
          metadata: {
            ...resolvedState.metadata,
            attackedThisTurn: true,
            attackedFighterIdsThisTurn,
            lostCombatThisTurn: resolvedState.metadata.lostCombatThisTurn || !attackerWon,
            wonCombatThisTurn: resolvedState.metadata.wonCombatThisTurn || attackerWon,
            combatDamageThisTurn: (resolvedState.metadata.combatDamageThisTurn ?? 0) + defenderDamage,
          },
        };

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
          resolvedState = applyTerminalState(await this.lifecycle.triggerHeroAfterDefense(resolvedState, afterCombatCtx));
        }
        if (resolvedState.phase !== GamePhase.GAME_OVER) {
          resolvedState = applyTerminalState(await this.lifecycle.triggerHeroAfterCombat(resolvedState, afterCombatCtx));
        }
        if (!combatInfo.bonusAttackName) {
          resolvedState = finishPlayedCardDiscard(resolvedState, attacker.ownerId, combatInfo.attackerCardId);
        }
        if (combatInfo.defenderCardId) {
          resolvedState = finishPlayedCardDiscard(resolvedState, defenderFighter.ownerId, combatInfo.defenderCardId);
          resolvedState = moveCombatCardToCauldron(resolvedState, defenderFighter.ownerId, combatInfo.defenderCardId);
        }
        if (!combatInfo.bonusAttackName) {
          resolvedState = moveCombatCardToCauldron(resolvedState, attacker.ownerId, combatInfo.attackerCardId);
        }
        if (defenderCard) {
          resolvedState = addToShakespeareLine(resolvedState, {
            playerId: defenderFighter.ownerId, card: defenderCard,
            fighterId: defenderFighter.id, opposingFighterId: attacker.id, combat: combatCtx,
          });
        }
        if (attackerCard && !combatInfo.bonusAttackName) {
          resolvedState = addToShakespeareLine(resolvedState, {
            playerId: attacker.ownerId, card: attackerCard,
            fighterId: attacker.id, opposingFighterId: defenderFighter.id, combat: combatCtx,
          });
        }
        resolvedState = await this.lifecycle.resolveCompletedLines(resolvedState);
        if (resolvedState.phase !== GamePhase.GAME_OVER && playerUsesCauldron(resolvedState, attacker.ownerId)) {
          resolvedState = offerSistersSpell(resolvedState, attacker.ownerId);
        }

        const afterGameOver = this.lifecycle.checkAndApplyGameOver(resolvedState);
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
          const followUpTargetId = currentCombat?.targetFighterId ?? defenderFighter.id;
          const participants = [attacker.id, followUpTargetId];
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
                  targetFighterId: followUpTargetId,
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
            newState = await this.lifecycle.advanceTurn(intermediate, userId);
          }
        }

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
              ...(abilityAttackBonus ? { abilityAttackBonus } : {}),
              ...(abilityAttackName ? { abilityAttackName } : {}),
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

        this.deps.metrics.incrementGameAction('resolveCombat', undefined, 'success');

        return {
          success: true,
          gameState: newState,
          metadata: {
            action: 'resolveCombat',
            performedAt: new Date(),
            performedBy: userId,
            sequenceNumber: newState.sequenceNumber,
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
        this.deps.logger.error(
          `Ошибка при разрешении боя [gameId=${context.gameId}]: ${error}`,
          { gameId: context.gameId, userId: context.userId, dto },
        );
        this.deps.metrics.incrementError('GameActionExecutor', 'executeResolveCombat', error instanceof Error ? error.name : 'unknown');
        return {
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error',
        };
      }
    });
  }
}
