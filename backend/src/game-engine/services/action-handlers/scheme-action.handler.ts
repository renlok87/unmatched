import type { GameState } from '../../models';
import { CardType, GamePhase, getActionsRemaining } from '../../models';
import type { EffectResult } from '../../effects/card-effect-executor.service';
import { applyTerminalState } from '../../engine/terminal-state';
import { finishPlayedTrick, isTrick } from '../../engine/loki';
import { isLittleRed } from '../../engine/little-red-basket';
import { pruneHeadPendingsWithoutTargets } from '../../effects/pending-targets';
import type { PlaySchemeDto } from '../../../games/dto/gameplay.dto';
import {
  type ActionContext,
  type ActionExecutorDeps,
  type ActionResult,
  type TurnLifecyclePort,
  findHandCard,
} from './action-handler.types';

export class SchemeActionHandler {
  constructor(
    private readonly deps: ActionExecutorDeps,
    private readonly lifecycle: TurnLifecyclePort,
  ) {}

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
    return this.deps.metrics.measureServiceDuration('executePlayScheme', 'GameActionExecutor', async () => {
      try {
        const { userId, currentState } = context;

        const playedCard = findHandCard(currentState, userId, dto.cardId);
        if (!playedCard) {
          this.deps.metrics.incrementGameAction('playScheme', undefined, 'error');
          return { success: false, error: 'Card not found in hand' };
        }

        if (playedCard.cardType !== CardType.SCHEME) {
          this.deps.metrics.incrementGameAction('playScheme', undefined, 'error');
          return {
            success: false,
            error: `Card is not a SCHEME card (got ${playedCard.cardType})`,
          };
        }

        const schemeOwnFighters = currentState.fighters.filter(
          (f) => f.ownerId === userId && f.health > 0,
        );
        const trackBasket = schemeOwnFighters.some(isLittleRed);
        if (schemeOwnFighters.length > 0) {
          const bannerOk = schemeOwnFighters.some(
            (f) => this.deps.rulesValidator.validateBanner(currentState, playedCard, f).valid,
          );
          if (!bannerOk) {
            this.deps.metrics.incrementGameAction('playScheme', undefined, 'error');
            return {
              success: false,
              error: `Карту с банером «${playedCard.bannerName}» нельзя разыграть: боец не в игре`,
            };
          }
        }

        const handBefore = currentState.handZones[userId];
        let nextState: GameState = handBefore
          ? {
              ...currentState,
              handZones: {
                ...currentState.handZones,
                [userId]: { ...handBefore, cards: handBefore.cards.filter(c => c.id !== playedCard.id) },
              },
            }
          : currentState;
        let appliedEffects: readonly EffectResult[] = [];
        if (playedCard.effects && playedCard.effects.length > 0) {
          const effectsResult = await this.deps.cardEffectExecutor.executeOnPlayEffects(
            nextState,
            playedCard,
            userId,
          );
          nextState = effectsResult.state;
          appliedEffects = effectsResult.appliedEffects;
          if (nextState.phase !== GamePhase.GAME_OVER) {
            nextState = pruneHeadPendingsWithoutTargets(nextState, this.deps.adjacencyService);
          }
        }

        const trick = isTrick(playedCard);
        const keepAsOngoing = (nextState.metadata.ongoingSchemes?.[userId] ?? []).some(
          card => card.id === playedCard.id,
        );
        const alreadyInHand = (nextState.handZones[userId]?.cards ?? []).some(
          card => card.id === playedCard.id,
        );
        const alreadyInDiscardOrCauldron =
          (nextState.discardPiles[userId] ?? []).some(card => card.id === playedCard.id) ||
          (nextState.metadata.cauldrons?.[userId] ?? []).some(card => card.id === playedCard.id);
        if (keepAsOngoing) {
          const handZone = nextState.handZones[userId];
          if (handZone && alreadyInHand) {
            nextState = {
              ...nextState,
              handZones: {
                ...nextState.handZones,
                [userId]: { ...handZone, cards: handZone.cards.filter(c => c.id !== playedCard.id) },
              },
            };
          }
        } else if (!alreadyInHand && !alreadyInDiscardOrCauldron) {
          const handAfterEffects = nextState.handZones[userId];
          const stateForDiscard: GameState = handAfterEffects
            ? {
                ...nextState,
                handZones: {
                  ...nextState.handZones,
                  [userId]: { ...handAfterEffects, cards: [...handAfterEffects.cards, playedCard] },
                },
              }
            : nextState;
          nextState = await this.deps.deckManagement.discardCard(
            stateForDiscard,
            userId,
            playedCard.id,
            undefined,
            trick,
          );
          const postHand = nextState.handZones[userId];
          if (postHand && postHand.cards.some(c => c.id === playedCard.id)) {
            nextState = {
              ...nextState,
              handZones: {
                ...nextState.handZones,
                [userId]: { ...postHand, cards: postHand.cards.filter(c => c.id !== playedCard.id) },
              },
            };
          }
          if (trick) nextState = finishPlayedTrick(nextState, userId, playedCard.id) ?? nextState;
        }

        nextState = applyTerminalState(await this.lifecycle.triggerHeroAfterScheme(nextState, userId));
        if (nextState.phase !== GamePhase.GAME_OVER) {
          nextState = pruneHeadPendingsWithoutTargets(nextState, this.deps.adjacencyService);
        }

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

        newState = await this.lifecycle.consumeAction(newState, userId);

        this.deps.metrics.incrementGameAction('playScheme', undefined, 'success');

        return {
          success: true,
          gameState: newState,
          metadata: {
            action: 'playScheme',
            performedAt: new Date(),
            performedBy: userId,
            sequenceNumber: newState.sequenceNumber,
            effectText: playedCard.text ?? playedCard.name,
            appliedEffects,
          },
        };
      } catch (error) {
        this.deps.logger.error(
          `Ошибка при розыгрыше scheme-карты [gameId=${context.gameId}]: ${error}`,
          { gameId: context.gameId, userId: context.userId, dto },
        );
        this.deps.metrics.incrementError('GameActionExecutor', 'executePlayScheme', error instanceof Error ? error.name : 'unknown');
        return {
          success: false,
          error: error instanceof Error ? error.message : 'Unknown error',
        };
      }
    });
  }
}
