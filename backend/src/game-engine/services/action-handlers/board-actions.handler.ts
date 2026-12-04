import type { GameState } from '../../models';
import {
  ACTIONS_PER_TURN,
  FighterType,
  GamePhase,
  createEmptyBoardState,
  getActionsRemaining,
} from '../../models';
import { applyTerminalState } from '../../engine/terminal-state';
import { abilityConfigFor } from '../../abilities/ability-rules';
import {
  closeHeorotDoor,
  isDoorwayClosed,
  openHeorotDoor,
} from '../../../games/board-mechanics';
import type { ToggleDoorDto } from '../../../games/dto/gameplay.dto';
import type {
  ActionContext,
  ActionExecutorDeps,
  ActionResult,
  InitialGameStateParams,
  TurnLifecyclePort,
} from './action-handler.types';

export class BoardActionsHandler {
  constructor(
    private readonly deps: ActionExecutorDeps,
    private readonly lifecycle: TurnLifecyclePort,
  ) {}

  async createInitialState(params: InitialGameStateParams): Promise<GameState> {
    const { gameId, players } = params;

    const state: GameState = {
      gameId,
      sequenceNumber: 0,
      phase: GamePhase.TURN_START,
      turnCount: 1,
      currentTurnPlayerId: players[0].userId,

      players: players.map((p) => ({
        userId: p.userId,
        heroId: p.heroId,
        health: p.health,
        maxHealth: p.maxHealth,
        fighterIds: [],
        isAlive: true,
      })),

      fighters: [],
      decks: {},
      discardPiles: {},
      handZones: {},
      boardState: createEmptyBoardState(20, 20),

      metadata: {
        lastActionAt: new Date(),
        lastActionBy: 'system',
        version: 1,
        actionsRemaining: ACTIONS_PER_TURN,
      },
    };

    this.deps.logger.debug(`Создано начальное состояние для игры ${gameId}`);
    return state;
  }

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

      // Heorot portable door tokens (4 doorways, 3 portable door tokens):
      // closing costs 0 movement (optional relocate if pool empty), opening costs 1 movement.
      if (dto.doorwayId && currentState.boardState.mechanics?.doors) {
        const canAct = this.deps.rulesValidator.canPlayerAct(currentState, userId);
        if (!canAct.valid) {
          return { success: false, error: canAct.error, ...(canAct.code ? { code: canAct.code } : {}) };
        }
        const actor = currentState.fighters.find(
          (f) => f.ownerId === userId && f.health > 0 && !f.isDefeated && f.position.x === dto.x && f.position.y === dto.y,
        );
        const closed = isDoorwayClosed(currentState.boardState, dto.doorwayId);
        const outcome = closed
          ? openHeorotDoor(currentState, dto.doorwayId, { fighterId: actor?.id })
          : closeHeorotDoor(currentState, dto.doorwayId, {
              fighterId: actor?.id,
              relocateFromDoorwayId: dto.relocateFromDoorwayId,
            });
        if (!outcome.success) {
          return {
            success: false,
            error: outcome.error || 'Toggle Heorot door failed',
            ...(outcome.code ? { code: outcome.code } : {}),
          };
        }
        const nextState: GameState = {
          ...outcome.state,
          sequenceNumber: currentState.sequenceNumber + 1,
          metadata: {
            ...outcome.state.metadata,
            lastActionAt: new Date(),
            lastActionBy: userId,
          },
        };
        return {
          success: true,
          gameState: nextState,
          metadata: {
            action: 'toggleDoor',
            performedAt: new Date(),
            performedBy: userId,
            sequenceNumber: nextState.sequenceNumber,
          },
        };
      }

      const validation = this.deps.rulesValidator.validateToggleDoor(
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

      const newState = await this.lifecycle.consumeAction(toggledState, userId);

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
      this.deps.logger.error(`Ошибка при переключении двери: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }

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

      const hero = currentState.fighters.find(
        (f) => f.ownerId === userId && f.type === FighterType.HERO,
      );
      if (!hero) {
        return { success: false, error: 'У игрока нет героя на доске' };
      }

      const slug = hero.heroSlug ?? hero.heroId;
      const stanceIds = this.deps.abilityRegistry.getStances(slug);
      if (stanceIds.length === 0) {
        return { success: false, error: 'У этого героя нет стоек' };
      }
      if (!stanceIds.includes(dto.stanceId)) {
        return {
          success: false,
          error: `Неизвестная стойка «${dto.stanceId}» (доступны: ${stanceIds.join(', ')})`,
        };
      }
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
      this.deps.logger.error(`Ошибка при смене стойки: ${error}`);
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Unknown error',
      };
    }
  }
}
