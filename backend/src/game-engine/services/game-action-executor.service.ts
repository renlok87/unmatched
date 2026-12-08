/**
 * Game Action Executor Service
 *
 * Единая точка входа (facade) для выполнения всех игровых действий в Unmatched.
 * Делегирует команды в специализированные хендлеры под `./action-handlers/`:
 *  - TurnLifecycleHandler (advanceTurn, drainAfterChoice, endTurn, pass, discardToLimit)
 *  - PendingChoiceHandler (resolvePendingEffect, declinePendingEffect, system fallback)
 *  - ManeuverActionHandler (beginManeuver, maneuver, moveFighter)
 *  - CombatActionHandler (attack, playDefense, resolveCombat)
 *  - SchemeActionHandler (playScheme)
 *  - BoardActionsHandler (createInitialState, toggleDoor, setStance)
 */

import { Injectable, Logger } from '@nestjs/common';
import { MetricsService } from '../../metrics/metrics.service';
import type { GameState, PendingEffect } from '../models';
import { applyTerminalState } from '../engine/terminal-state';
import { HeroAbilityRegistry } from '../abilities/hero-ability-registry';
import { CardEffectExecutorService } from '../effects/card-effect-executor.service';
import { GameRulesValidator } from '../validators/game-rules.validator';
import { CombatResolverService } from '../engine/combat-resolver.service';
import { MovementService } from '../engine/movement.service';
import { ValueModifierService } from '../engine/value-modifier.service';
import { AdjacencyService } from '../engine/adjacency.service';
import { DeckManagementService } from './deck-management.service';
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
import {
  type ActionContext,
  type ActionExecutorDeps,
  type ActionResult,
  type InitialGameStateParams,
  nextChoiceStepId,
} from './action-handlers/action-handler.types';
import { TurnLifecycleHandler } from './action-handlers/turn-lifecycle.handler';
import { PendingChoiceHandler } from './action-handlers/pending-choice.handler';
import { ManeuverActionHandler } from './action-handlers/maneuver-action.handler';
import { CombatActionHandler } from './action-handlers/combat-action.handler';
import { SchemeActionHandler } from './action-handlers/scheme-action.handler';
import { BoardActionsHandler } from './action-handlers/board-actions.handler';
import { recordQaMechanicTrace } from './qa-hand-refill.helper';

export { nextChoiceStepId };
export type { ActionResult, ActionContext, InitialGameStateParams };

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

  private get deps(): ActionExecutorDeps {
    return {
      logger: this.logger,
      rulesValidator: this.rulesValidator,
      combatResolver: this.combatResolver,
      movementService: this.movementService,
      valueModifier: this.valueModifier,
      adjacencyService: this.adjacencyService,
      metrics: this.metrics,
      deckManagement: this.deckManagement,
      cardEffectExecutor: this.cardEffectExecutor,
      abilityRegistry: this.abilityRegistry,
      resolveCombat: (dto, ctx) => this.executeResolveCombat(dto, ctx),
    };
  }

  private get turnLifecycle(): TurnLifecycleHandler {
    return new TurnLifecycleHandler(this.deps);
  }

  private get pendingChoices(): PendingChoiceHandler {
    const deps = this.deps;
    return new PendingChoiceHandler(deps, new TurnLifecycleHandler(deps));
  }

  private get maneuvers(): ManeuverActionHandler {
    const deps = this.deps;
    return new ManeuverActionHandler(deps, new TurnLifecycleHandler(deps));
  }

  private get combat(): CombatActionHandler {
    const deps = this.deps;
    return new CombatActionHandler(deps, new TurnLifecycleHandler(deps));
  }

  private get schemes(): SchemeActionHandler {
    const deps = this.deps;
    return new SchemeActionHandler(deps, new TurnLifecycleHandler(deps));
  }

  private get boardActions(): BoardActionsHandler {
    const deps = this.deps;
    return new BoardActionsHandler(deps, new TurnLifecycleHandler(deps));
  }

  private withQaTrace(action: string, context: ActionContext, res: ActionResult): ActionResult {
    if (!res.success || !res.gameState || !context.currentState.metadata.qaConfig?.recordTrace) {
      return res;
    }
    return {
      ...res,
      gameState: recordQaMechanicTrace(
        context.currentState,
        res.gameState,
        action,
        context.userId,
        res.metadata,
      ),
    };
  }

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
    return this.withQaTrace(
      'resolvePendingEffect',
      context,
      await this.pendingChoices.executeResolvePendingEffect(dto, context),
    );
  }

  async executeDeclinePendingEffect(
    dto: { gameId: string; effectId: string; expectedSequenceNumber?: number },
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace(
      'declinePendingEffect',
      context,
      await this.pendingChoices.executeDeclinePendingEffect(dto, context),
    );
  }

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
    return this.pendingChoices.buildSystemPendingFallback(pending, state);
  }

  async createInitialState(params: InitialGameStateParams): Promise<GameState> {
    return this.boardActions.createInitialState(params);
  }

  async executeBeginManeuver(
    dto: { gameId: string; expectedSequenceNumber: number },
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.maneuvers.executeBeginManeuver(dto, context);
  }

  async executeDiscardToLimit(
    dto: { gameId: string; pendingId: string; cardIds: string[] },
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.turnLifecycle.executeDiscardToLimit(dto, context);
  }

  async executeManeuver(
    dto: ManeuverDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('maneuver', context, await this.maneuvers.executeManeuver(dto, context));
  }

  async executeMoveFighter(
    dto: MoveFighterDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('moveFighter', context, await this.maneuvers.executeMoveFighter(dto, context));
  }

  async executeAttack(
    dto: AttackDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('attack', context, await this.combat.executeAttack(dto, context));
  }

  async executePlayDefense(
    dto: PlayDefenseDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('playDefense', context, await this.combat.executePlayDefense(dto, context));
  }

  async executePlayScheme(
    dto: PlaySchemeDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('playScheme', context, await this.schemes.executePlayScheme(dto, context));
  }

  async executeResolveCombat(
    dto: ResolveCombatDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('resolveCombat', context, await this.combat.executeResolveCombat(dto, context));
  }

  async executeEndTurn(
    dto: EndTurnDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('endTurn', context, await this.turnLifecycle.executeEndTurn(dto, context));
  }

  async executePass(
    dto: PassDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('pass', context, await this.turnLifecycle.executePass(dto, context));
  }

  async executeToggleDoor(
    dto: ToggleDoorDto,
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('toggleDoor', context, await this.boardActions.executeToggleDoor(dto, context));
  }

  async executeSetStance(
    dto: { gameId: string; stanceId: string },
    context: ActionContext,
  ): Promise<ActionResult> {
    return this.withQaTrace('setStance', context, await this.boardActions.executeSetStance(dto, context));
  }

  /** Shared hero-based terminal boundary; does not advance sequence. */
  private checkAndApplyGameOver(state: GameState): GameState {
    return applyTerminalState(state);
  }
}
