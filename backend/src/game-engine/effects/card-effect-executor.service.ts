/**
 * Card Effect Executor Service
 *
 * Исполняет структурированные эффекты карт (Card.effects) по таймингам:
 * ON_REVEAL (вскрытие в COMBAT_RESOLVE) → DURING_COMBAT (модификаторы
 * значений) → урон (combat-resolver) → AFTER_COMBAT; плюс ON_PLAY (scheme),
 * TURN_START/TURN_END.
 *
 * Контракты:
 * - Эффекты НИКОГДА не меняют sequenceNumber — ровно +1 на мутацию делает
 *   executor действия (game-action-executor).
 * - В manualEffects едет ТОЛЬКО реально неподдержанное (UNSUPPORTED,
 *   CHOOSE_ONE без опций): текст для ручного применения (Game Tester),
 *   warn-лог + метрика. Легитимные pendingEffects (MOVE/PLACE/CHOOSE_ONE/
 *   RETURN_DEFEATED/…) резолвятся мутацией resolvePendingEffect и в
 *   manualEffects НЕ попадают.
 * - CANCEL_EFFECTS: отменённая карта не исполняет ни reveal-, ни during-,
 *   ни after-эффекты; её ПЕЧАТНОЕ значение сохраняется; отменённый атакующий
 *   не отменяет в ответ (его reveal уже не исполняется).
 */

import { Injectable, Logger, Optional } from '@nestjs/common';
import { MetricsService } from '../../metrics/metrics.service';
import type { GameState, Card, CombatContext, EffectContext } from '../models';
import { GamePhase } from '../models';
import { applyTerminalState } from '../engine/terminal-state';
import { CardEffect, EffectTiming, EffectType } from '../models/card.model';
import { ValueModifierService } from '../engine/value-modifier.service';
import { AdjacencyService } from '../engine/adjacency.service';
import { DeckManagementService } from '../services/deck-management.service';
import { NO_VALID_TARGETS_MESSAGE, pruneHeadPendingsWithoutTargets } from './pending-targets';
import { describeEffectSource } from './combat-effect-log';
import { HeroAbilityRegistry } from '../abilities/hero-ability-registry';
import { bannerAllows } from '../validators/game-rules.validator';
import {
  type AfterCombatResult,
  type ApplyOutcome,
  type CombatCalculation,
  type CombatStageResumeResult,
  type EffectExecutorDeps,
  type EffectResult,
  type EffectRunContext,
  type OnPlayResult,
  type RevealResult,
  createOutcomeHelpers,
  overridesOpposingCombatValue,
} from './handlers/effect-handler.types';
import { computeCount, passesWhen } from './handlers/effect-conditions.helper';
import {
  createCombatQueue,
  rebuildAttackRevealState,
  rebuildDefenseRevealState,
  runCombatQueue,
  updateCombatProgress,
} from './handlers/combat-queue.helper';
import { handleCombatModifierEffect } from './handlers/combat-modifiers.handler';
import { handleDamageHealEffect } from './handlers/damage-heal.handler';
import { handleMovementPlacementEffect } from './handlers/movement-placement.handler';
import { handleCardDeckEffect } from './handlers/card-deck.handler';
import { handleHeroSpecificEffect } from './handlers/hero-specific.handler';

export { fighterNameMatches } from './fighter-name';
export { overridesOpposingCombatValue };
export type {
  CombatContext,
  EffectContext,
  EffectResult,
  RevealResult,
  CombatCalculation,
  AfterCombatResult,
  OnPlayResult,
  CombatStageResumeResult,
};

@Injectable()
export class CardEffectExecutorService {
  private readonly logger = new Logger(CardEffectExecutorService.name);

  constructor(
    private readonly valueModifierService: ValueModifierService,
    private readonly metrics: MetricsService,
    private readonly adjacencyService: AdjacencyService,
    private readonly deckManagement: DeckManagementService,
    @Optional() private readonly abilityRegistry?: HeroAbilityRegistry,
  ) {}

  private get deps(): EffectExecutorDeps {
    return {
      logger: this.logger,
      valueModifierService: this.valueModifierService,
      metrics: this.metrics,
      adjacencyService: this.adjacencyService,
      deckManagement: this.deckManagement,
      abilityRegistry: this.abilityRegistry,
    };
  }

  async executeRevealEffects(
    state: GameState,
    attackerCard: Card | null,
    defenderCard: Card | null,
    combat: CombatContext,
  ): Promise<RevealResult> {
    return runCombatQueue(
      state,
      createCombatQueue(state, 'ON_REVEAL', attackerCard, defenderCard, combat),
      this.deps,
      (s, e, c, p) => this.applyOneEffect(s, e, c, p),
    );
  }

  async executeCombatEffects(
    state: GameState,
    attackerCard: Card | null,
    defenderCard: Card | null,
    combat: CombatContext,
    cancelled: { attacker: boolean; defender: boolean } = { attacker: false, defender: false },
    reveal?: Pick<RevealResult, 'revealedAttackValue' | 'revealedDefenseValue'>,
  ): Promise<CombatCalculation> {
    return this.metrics.measureServiceDuration('executeCombatEffects', 'CardEffectExecutor', () =>
      runCombatQueue(
        state,
        {
          ...createCombatQueue(state, 'DURING_COMBAT', attackerCard, defenderCard, combat, cancelled),
          ...(reveal?.revealedAttackValue !== undefined &&
            { finalAttack: reveal.revealedAttackValue, attackValueLocked: true }),
          ...(reveal?.revealedDefenseValue !== undefined &&
            { finalDefense: reveal.revealedDefenseValue, defenseValueLocked: true }),
        },
        this.deps,
        (s, e, c, p) => this.applyOneEffect(s, e, c, p),
      ),
    );
  }

  async executeAfterCombatEffects(
    state: GameState,
    attackerCard: Card | null,
    defenderCard: Card | null,
    combat: CombatContext,
    outcome: { attackerWon: boolean; attackerDamage: number; defenderDamage: number; matchedCombatValues?: boolean },
    cancelled: { attacker: boolean; defender: boolean } = { attacker: false, defender: false },
  ): Promise<AfterCombatResult> {
    return runCombatQueue(
      state,
      createCombatQueue(state, 'AFTER_COMBAT', attackerCard, defenderCard, combat, cancelled, outcome),
      this.deps,
      (s, e, c, p) => this.applyOneEffect(s, e, c, p),
    );
  }

  /** Continue only after the action executor has applied/declined the pending choice. */
  async resumeCombatEffects(state: GameState): Promise<CombatStageResumeResult> {
    const continuation = state.metadata.combatEffectContinuation;
    if (!continuation) throw new Error('No combat effect continuation');
    if (state.metadata.pendingEffects?.length) throw new Error('Combat choice is still pending');
    return runCombatQueue(
      state,
      continuation,
      this.deps,
      (s, e, c, p) => this.applyOneEffect(s, e, c, p),
    );
  }

  async executeOnPlayEffects(
    state: GameState,
    card: Card,
    playerId: string,
    remainingEffects?: readonly CardEffect[],
  ): Promise<OnPlayResult> {
    const onPlayEffects = remainingEffects ?? (card.effects ?? []).filter(
      (e) => e.timing === EffectTiming.ON_PLAY || e.timing === EffectTiming.AFTER_COMBAT,
    );

    let currentState = applyTerminalState(state);
    const appliedEffects: EffectResult[] = [];
    const manualEffects: string[] = [];
    const allies = currentState.fighters.filter(f => f.ownerId === playerId && !f.isDefeated && f.health > 0);
    const fighter = (card.bannerName ? allies.find(f => bannerAllows(card.bannerName!, f)) : undefined) ?? allies[0];

    for (const [index, effect] of onPlayEffects.entries()) {
      if (currentState.phase === GamePhase.GAME_OVER) break;
      const context: EffectContext = { playerId, card, fighterId: fighter?.id };
      if (!(await passesWhen(currentState, effect, context, this.deps))) continue;
      const beforeIds = new Set((currentState.metadata.pendingEffects ?? []).map((p) => p.id));
      const outcome = await this.applyOneEffect(currentState, effect, context);
      currentState = applyTerminalState(outcome.state);
      appliedEffects.push(outcome.result);
      if (outcome.manual) manualEffects.push(outcome.manual);
      const pending = currentState.metadata.pendingEffects ?? [];
      const added = pending.some((p) => !beforeIds.has(p.id));
      if (effect.waitForChoice && added && index + 1 < onPlayEffects.length) {
        currentState = {
          ...currentState,
          metadata: {
            ...currentState.metadata,
            pendingEffects: [
              ...pending.slice(0, -1),
              { ...pending[pending.length - 1], card, nextSchemeEffects: onPlayEffects.slice(index + 1) },
            ],
          },
        };
        break;
      }
    }

    if (currentState.phase !== GamePhase.GAME_OVER) {
      currentState = pruneHeadPendingsWithoutTargets(currentState, this.adjacencyService);
    }

    return { state: currentState, appliedEffects, manualEffects };
  }

  async executeChosenEffects(
    state: GameState,
    effects: readonly CardEffect[],
    playerId: string,
    card?: Card,
    contextOverride?: EffectContext,
    fromPendingId?: string,
  ): Promise<OnPlayResult> {
    let currentState = applyTerminalState(state);
    const appliedEffects: EffectResult[] = [];
    const manualEffects: string[] = [];
    const fighter = currentState.fighters.find((f) => f.ownerId === playerId && !f.isDefeated);
    const ctxCard = card ?? ({ id: 'choose-one', effects: [] } as unknown as Card);

    for (let index = 0; index < effects.length; index++) {
      const effect = effects[index];
      if (currentState.phase === GamePhase.GAME_OVER) break;
      const context: EffectContext = contextOverride ?? { playerId, card: ctxCard, fighterId: fighter?.id };
      if (!(await passesWhen(currentState, effect, context, this.deps))) continue;
      const beforeIds = new Set((currentState.metadata.pendingEffects ?? []).map((p) => p.id));
      const outcome = await this.applyOneEffect(currentState, effect, context, fromPendingId);
      currentState = applyTerminalState(outcome.state);
      appliedEffects.push(outcome.result);
      if (outcome.manual) manualEffects.push(outcome.manual);
      const continuation = currentState.metadata.combatEffectContinuation;
      if (continuation && context.combat && currentState.phase !== GamePhase.GAME_OVER) {
        const isAttacker = context.playerId === context.combat.attackerPlayerId;
        let progress = updateCombatProgress(continuation, outcome, isAttacker);
        const paused = (currentState.metadata.pendingEffects ?? []).some((p) => !beforeIds.has(p.id));
        if (paused) {
          progress = {
            ...progress,
            remaining: [
              ...effects.slice(index + 1).map(e => ({ effect: e, context, isAttacker })),
              ...progress.remaining,
            ],
          };
        }
        currentState = { ...currentState, metadata: { ...currentState.metadata, combatEffectContinuation: progress } };
        if (paused) break;
      }
    }

    if (currentState.phase !== GamePhase.GAME_OVER) {
      currentState = pruneHeadPendingsWithoutTargets(currentState, this.adjacencyService);
    }

    return { state: currentState, appliedEffects, manualEffects };
  }

  async executeTurnStartEffects(state: GameState, playerId: string): Promise<GameState> {
    return this.executeHandTimingEffects(state, playerId, EffectTiming.TURN_START);
  }

  async executeTurnEndEffects(state: GameState, playerId: string): Promise<GameState> {
    return this.executeHandTimingEffects(state, playerId, EffectTiming.TURN_END);
  }

  rebuildAttackReveal(state: GameState, attack: Card, defense: Card | null, combat: CombatContext): GameState {
    return rebuildAttackRevealState(state, attack, defense, combat);
  }

  rebuildDefenseReveal(state: GameState, attack: Card, defense: Card, combat: CombatContext): GameState {
    return rebuildDefenseRevealState(state, attack, defense, combat);
  }

  private async executeHandTimingEffects(
    state: GameState,
    playerId: string,
    timing: EffectTiming,
  ): Promise<GameState> {
    const handZone = state.handZones[playerId];
    if (!handZone) return state;

    let currentState = applyTerminalState(state);
    for (const card of handZone.cards) {
      if (currentState.phase === GamePhase.GAME_OVER) break;
      const effects = (card.effects ?? []).filter((e) => e.timing === timing);
      for (const effect of effects) {
        if (currentState.phase === GamePhase.GAME_OVER) break;
        const context: EffectContext = { playerId, card };
        if (!(await passesWhen(currentState, effect, context, this.deps))) continue;
        const outcome = await this.applyOneEffect(currentState, effect, context);
        currentState = applyTerminalState(outcome.state);
      }
    }
    if (currentState.phase !== GamePhase.GAME_OVER) {
      currentState = pruneHeadPendingsWithoutTargets(currentState, this.adjacencyService);
    }
    return currentState;
  }

  private async applyOneEffect(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
    fromPendingId?: string,
  ): Promise<ApplyOutcome> {
    const outcome = await this.applyOneEffectPruned(state, effect, context);
    const source = describeEffectSource(state, outcome.state, effect, context, fromPendingId);
    const enrichedResult: EffectResult = { ...outcome.result, source };
    let nextState = outcome.state;
    if (nextState.metadata.qaConfig?.enabled && nextState.metadata.qaConfig?.recordTrace) {
      const msg = (enrichedResult.message ?? '').toLowerCase();
      const recOutcome = enrichedResult.manual
        ? 'MANUAL'
        : !enrichedResult.success
          ? msg.includes('no valid target') ||
            msg.includes('подходящих') ||
            msg.includes('нет целей') ||
            msg.includes('не найдено') ||
            msg.includes('нет карт')
            ? 'NO_TARGETS'
            : 'FAILED'
          : source.opened?.length
            ? 'CHOICE'
            : 'APPLIED';
      const stepRec = {
        effectId: effect.id,
        catalogId: context.card.cardId,
        cardName: context.card.nameEn ?? context.card.name,
        type: effect.type,
        timing: effect.timing,
        ...(effect.when?.kind ? { whenKind: effect.when.kind } : {}),
        outcome: recOutcome as 'APPLIED' | 'CHOICE' | 'NO_TARGETS' | 'MANUAL' | 'FAILED',
        ...(enrichedResult.valueApplied !== undefined ? { value: enrichedResult.valueApplied } : {}),
        targets: enrichedResult.targetIds ?? [],
        ...(enrichedResult.message ? { note: enrichedResult.message } : {}),
      };
      nextState = {
        ...nextState,
        metadata: {
          ...nextState.metadata,
          qaStepEffects: [...(nextState.metadata.qaStepEffects ?? []), stepRec],
        },
      };
    }
    return {
      ...outcome,
      state: nextState,
      result: enrichedResult,
    };
  }

  private async applyOneEffectPruned(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): Promise<ApplyOutcome> {
    const outcome = await this.applyOneEffectRaw(state, effect, context);
    if (applyTerminalState(outcome.state).phase === GamePhase.GAME_OVER) return outcome;
    const priorIds = new Set((state.metadata.pendingEffects ?? []).map((p) => p.id));
    const addedIds = (outcome.state.metadata.pendingEffects ?? [])
      .filter((p) => !priorIds.has(p.id))
      .map((p) => p.id);
    const pruned = pruneHeadPendingsWithoutTargets(outcome.state, this.adjacencyService);
    if (pruned === outcome.state) return outcome;
    const remainingIds = new Set((pruned.metadata.pendingEffects ?? []).map((p) => p.id));
    const allAddedPruned = addedIds.length > 0 && addedIds.every((id) => !remainingIds.has(id));
    return {
      ...outcome,
      state: pruned,
      result: allAddedPruned
        ? { success: false, effectId: effect.id, targetIds: [], message: NO_VALID_TARGETS_MESSAGE }
        : outcome.result,
    };
  }

  private async applyOneEffectRaw(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): Promise<ApplyOutcome> {
    const deps = this.deps;
    const value = effect.count && (effect.type === EffectType.MOVE || effect.type === EffectType.DAMAGE)
      ? await computeCount(state, effect, context, deps)
      : effect.value ?? 0;
    const { ok, noTargets } = createOutcomeHelpers(state, effect, context);
    const runCtx: EffectRunContext = {
      deps,
      state,
      effect,
      context,
      value,
      ok,
      noTargets,
      applySubEffect: (s, e, c) => this.applyOneEffectRaw(s, e, c),
      applySubEffectPruned: (s, e, c) => this.applyOneEffect(s, e, c),
    };

    const handlers = [
      handleHeroSpecificEffect,
      handleCombatModifierEffect,
      handleDamageHealEffect,
      handleMovementPlacementEffect,
      handleCardDeckEffect,
    ];
    for (const handler of handlers) {
      const outcome = await handler(runCtx);
      if (outcome) return outcome;
    }

    const text = effect.text ?? `Неподдержанный эффект: ${effect.type}`;
    this.logger.warn(`UNSUPPORTED effect executed manually: ${text}`, {
      effectId: effect.id,
      cardId: context.card.id,
    });
    this.metrics.incrementError('CardEffectExecutor', 'unsupported-effect', effect.type);
    return {
      state,
      result: {
        success: false,
        effectId: effect.id,
        targetIds: [],
        manual: true,
        message: text,
      },
      manual: text,
    };
  }
}
