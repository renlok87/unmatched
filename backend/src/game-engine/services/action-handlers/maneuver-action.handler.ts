import type { GameState, LastMovementMove, PendingEffect } from '../../models';
import { FighterType, GamePhase, getActionsRemaining } from '../../models';
import { isLivingFighter } from '../../movement/traversal';
import { cardBoost, computeReach } from '../../movement/canonical-path';
import { applyTerminalState } from '../../engine/terminal-state';
import { applyDamagePacket } from '../../engine/fighter-damage';
import { HYDE, isJekyllHyde } from '../../engine/jekyll-hyde';
import { hamletManeuverDraw } from '../../engine/hamlet';
import { hasGlamour } from '../../engine/titania';
import { isTrick } from '../../engine/loki';
import { pruneHeadPendingsWithoutTargets } from '../../effects/pending-targets';
import { isAdjacent as isBoardAdjacent, neighbours as boardNeighbours } from '../../engine/board-topology';
import {
  isFighterOccupyingPosition,
  isLargeFighter,
  resolveLargeFighterSecondaryAfterMove,
} from '../../../games/board-mechanics';
import type { ManeuverDto, MoveFighterDto } from '../../../games/dto/gameplay.dto';
import {
  type ActionContext,
  type ActionExecutorDeps,
  type ActionResult,
  type TurnLifecyclePort,
  nextActionCount,
  withLastMovement,
} from './action-handler.types';

export class ManeuverActionHandler {
  constructor(
    private readonly deps: ActionExecutorDeps,
    private readonly lifecycle: TurnLifecyclePort,
  ) {}

  /** Begin a maneuver atomically: spend one action and draw before any decision. */
  async executeBeginManeuver(
    dto: { gameId: string; expectedSequenceNumber: number },
    context: ActionContext,
  ): Promise<ActionResult> {
    const { currentState: state, userId } = context;
    const validation = this.deps.rulesValidator.canPlayerAct(state, userId);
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
      let next = await this.deps.deckManagement.drawCards({
        ...state,
        metadata: {
          ...state.metadata,
          actionsRemaining: getActionsRemaining(state) - 1,
          actionsTakenThisTurn: nextActionCount(state),
          maneuveredThisTurn: true,
        },
      }, userId, 1 + hamletManeuverDraw(state, userId));
      const pendingManeuver = next.phase === GamePhase.GAME_OVER ? undefined
        : { id: `maneuver:${state.turnCount}:${state.sequenceNumber}`, playerId: userId };
      const love = pendingManeuver && next.fighters.some(fighter => fighter.ownerId === userId && hasGlamour(fighter, 'love'));
      const enemyIds = love ? next.fighters.filter(fighter => fighter.ownerId !== userId && isLivingFighter(fighter) &&
        !fighter.effects.some(effect => effect.type === 'immobilized') &&
        [...computeReach(next, fighter.id, 1).dist].some(([cell, distance]) => distance === 1 &&
          !next.fighters.some(other => isLivingFighter(other) && `${other.position.x}:${other.position.y}` === cell)))
        .map(fighter => fighter.id) : [];
      next = {
        ...next,
        sequenceNumber: state.sequenceNumber + 1,
        metadata: {
          ...next.metadata,
          lastActionAt: new Date(),
          lastActionBy: userId,
          ...(enemyIds.length ? {
            afterLoveManeuver: pendingManeuver,
            pendingEffects: [{
              id: `glamour-love:${state.sequenceNumber}`, type: 'MOVE' as const, playerId: userId, optional: true,
              fighterIds: enemyIds, targetsOpponent: true, value: 1, text: 'Гламур любви: передвиньте бойца противника',
            }],
          } : { pendingManeuver }),
        },
      };
      return { success: true, gameState: next };
    } catch (e) {
      return { success: false, error: e instanceof Error ? e.message : 'Maneuver draw failed' };
    }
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
    return this.deps.metrics.measureServiceDuration('executeManeuver', 'GameActionExecutor', async () => {
      try {
        const { userId, currentState } = context;
        const pending = currentState.metadata.pendingManeuver;
        if (!pending || pending.id !== dto.maneuverId || pending.playerId !== userId ||
            currentState.currentTurnPlayerId !== userId || currentState.metadata.pendingHandDiscard) {
          return {
            success: false,
            error: 'Begin maneuver first, then resolve its matching choice',
            code: 'MANEUVER_NOT_OPEN',
          };
        }

        const boostCardId = dto.boostCardId ?? dto.cardId;
        if (boostCardId) {
          const boost = currentState.handZones[userId]?.cards.find(card => card.id === boostCardId);
          if (!boost) return { success: false, error: 'Boost must be a card instance in your hand', code: 'CARD_NOT_IN_HAND' };
          if (isTrick(boost)) return { success: false, error: 'Карты TRICK нельзя использовать для усиления', code: 'BOOST_NO_VALUE' };
          if (typeof boost.boostValue !== 'number' || !Number.isFinite(boost.boostValue) || boost.boostValue < 0) {
            return { success: false, error: 'У карты нет значения усиления (BOOST)', code: 'BOOST_NO_VALUE' };
          }
        }

        const moves: Array<{ fighterId: string; path: Array<{ x: number; y: number }> }> =
          dto.moves && dto.moves.length > 0
            ? dto.moves
            : dto.fighterId && dto.path
              ? [{ fighterId: dto.fighterId, path: dto.path }]
              : [];
        const uniqueFighters = new Set(moves.map((m) => m.fighterId));
        if (uniqueFighters.size !== moves.length) {
          this.deps.metrics.incrementGameAction('maneuver', undefined, 'error');
          return {
            success: false,
            error: 'Каждый боец двигается в манёвре не более одного раза',
            code: 'DUPLICATE_FIGHTER',
          };
        }

        let workState: GameState = currentState;
        const trailMoves: LastMovementMove[] = [];
        for (const mv of moves) {
          const validation = await this.deps.metrics.measureValidation('maneuver', () =>
            this.deps.rulesValidator.validateManeuver(
              workState,
              mv.fighterId,
              boostCardId,
              mv.path,
              userId,
            ),
          );
          if (!validation.valid) {
            this.deps.metrics.incrementGameAction('maneuver', undefined, 'error');
            return {
              success: false,
              error: validation.error || 'Maneuver validation failed',
              code: validation.code,
            };
          }

          const dest = mv.path[mv.path.length - 1];
          const occupied = workState.fighters.some(
            (f) =>
              f.id !== mv.fighterId &&
              isLivingFighter(f) &&
              isFighterOccupyingPosition(f, dest),
          );
          if (occupied) {
            this.deps.metrics.incrementGameAction('maneuver', undefined, 'error');
            return { success: false, error: `Клетка (${dest.x}, ${dest.y}) занята`, code: 'POSITION_OCCUPIED' };
          }

          const mover = workState.fighters.find((f) => f.id === mv.fighterId)!;
          trailMoves.push({
            order: trailMoves.length,
            fighterId: mv.fighterId,
            kind: 'MOVE',
            from: { x: mover.position.x, y: mover.position.y },
            path: mv.path.map((p) => ({ x: p.x, y: p.y })),
          });

          const nextSecondary = isLargeFighter(mover)
            ? resolveLargeFighterSecondaryAfterMove(
                workState,
                mv.fighterId,
                mover.position,
                dest,
                mv.path,
                boardNeighbours,
                isBoardAdjacent,
              )
            : undefined;

          workState = {
            ...workState,
            fighters: workState.fighters.map((f) =>
              f.id === mv.fighterId
                ? {
                    ...f,
                    position: { x: dest.x, y: dest.y },
                    ...(isLargeFighter(f) && nextSecondary ? { secondaryPosition: nextSecondary } : {}),
                  }
                : f,
            ),
          };
        }

        let newState: GameState = {
          ...workState,
          sequenceNumber: currentState.sequenceNumber + 1,
        };

        if (boostCardId) {
          newState = await this.deps.deckManagement.discardCard(newState, userId, boostCardId);
        }

        newState = await this.lifecycle.applyMoveReactions(currentState, newState, trailMoves);
        const hyde = newState.fighters.find(f => f.ownerId === userId && isJekyllHyde(f) && f.name === HYDE);
        if (hyde) {
          newState = await this.deps.abilityRegistry.triggerNewDefeats(newState, applyDamagePacket(newState, hyde.id, 1));
        }

        newState = {
          ...newState,
          metadata: {
            ...newState.metadata,
            lastActionAt: new Date(),
            lastActionBy: userId,
            maneuveredThisTurn: true,
            pendingManeuver: undefined,
          },
        };

        const boostCard = boostCardId
          ? currentState.handZones[userId]?.cards.find((c) => c.id === boostCardId)
          : undefined;
        if (boostCard) newState = await this.lifecycle.applyBoostedCard(newState, boostCard, userId);

        if (boostCardId && newState.phase !== GamePhase.GAME_OVER) {
          const houdini = newState.fighters.find(fighter => fighter.ownerId === userId && fighter.heroSlug === 'harry-houdini' &&
            fighter.type === FighterType.HERO && isLivingFighter(fighter) &&
            !uniqueFighters.has(fighter.id) && !fighter.effects.some(status => status.type === 'immobilized'));
          if (houdini) {
            const escape: PendingEffect = {
              id: `escape-artist:${pending.id}`, type: 'PLACE', playerId: userId, fighterIds: [houdini.id],
              optional: true, text: 'Мастер побега: разместите Гудини на свободной клетке',
            };
            newState = {
              ...newState,
              metadata: {
                ...newState.metadata,
                pendingEffects: [...(newState.metadata.pendingEffects ?? []), escape],
              },
            };
            newState = pruneHeadPendingsWithoutTargets(newState, this.deps.adjacencyService);
          }
        }

        if (newState.phase !== GamePhase.GAME_OVER && getActionsRemaining(newState) === 0) {
          newState = await this.lifecycle.advanceTurn(newState, userId, false);
        }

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

        this.deps.metrics.incrementGameAction('maneuver', undefined, 'success');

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
        this.deps.logger.error(
          `Ошибка при выполнении манёвра [gameId=${context.gameId}]: ${error}`,
          { gameId: context.gameId, userId: context.userId, dto },
        );
        this.deps.metrics.incrementError('GameActionExecutor', 'executeManeuver', error instanceof Error ? error.name : 'unknown');
        return {
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error',
        };
      }
    });
  }

  /** Legacy endpoint: ordinary movement requires the persisted maneuver flow. */
  async executeMoveFighter(
    _dto: MoveFighterDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    if (applyTerminalState(context.currentState).phase === GamePhase.GAME_OVER) {
      return { success: false, error: 'Game is already over' };
    }
    return { success: false, error: 'Use beginManeuver and maneuver to move fighters' };
  }
}
