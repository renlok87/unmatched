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
import type { GameState, Card, CombatContext, EffectContext, CombatEffectContinuation, PendingEffect } from '../models';
import { CardType, FighterType, GamePhase } from '../models';
import { applyTerminalState } from '../engine/terminal-state';
import { beowulfRage, changeRage, damageOrOfferArchers, playerBeowulf } from '../engine/fighter-damage';
import { HYDE, JEKYLL, setJekyllForm } from '../engine/jekyll-hyde';
import { getCellZones } from '../models/board.model';
import { isCellPassable, isFreeEndpoint } from '../movement/traversal';
import { basketSymbol, topBasketCard } from '../engine/little-red-basket';
import { stateShuffle } from '../engine/rng';
import {
  CardEffect,
  EffectCondition,
  EffectTiming,
  EffectType,
  EffectTarget,
} from '../models/card.model';
import { ValueModifierService } from '../engine/value-modifier.service';
import { AdjacencyService } from '../engine/adjacency.service';
import { DeckManagementService } from '../services/deck-management.service';
import { fighterNameMatches } from './fighter-name';
import {
  NO_VALID_TARGETS_MESSAGE,
  pruneHeadPendingsWithoutTargets,
  withSkippedEffect,
} from './pending-targets';
import { describeEffectSource, type EffectSource } from './combat-effect-log';
import { optionalDrawPending } from './optional-draw';
import { numberCardOptions } from './card-value-choice';
import { abilityConfigOfPlayer, isCardUncancellable, toggleHeroStance } from '../abilities/ability-rules';
import { HeroAbilityRegistry } from '../abilities/hero-ability-registry';
import { bannerAllows } from '../validators/game-rules.validator';
import { fogPending, hasFog, isOffBoard } from '../engine/invisible-man';
import { availableClone, WUKONG_SLUG } from '../engine/wukong';
import { addToCauldron, cauldronIngredients, offerSistersSpell, playerUsesCauldron } from '../engine/sisters';
import { setShakespeareLine, shakespeareLine } from '../engine/shakespeare';
import { discardGlamour } from '../engine/titania';
import { changeExpansionCounter, expansionCounterFor } from '../engine/expansion-abilities';
import { isTrick, trickOwner } from '../engine/loki';

/**
 * Результат выполнения одного эффекта
 */
export interface EffectResult {
  readonly success: boolean;
  readonly effectId: string;
  readonly targetIds: readonly string[];
  readonly valueApplied?: number;
  readonly message?: string;
  /** Эффект требует ручного применения (только UNSUPPORTED-семантика) */
  readonly manual?: boolean;
  /** R-01: who and what fired it — the public combat log is built from it (combat-effect-log.ts) */
  readonly source?: EffectSource;
}

/** Find value effects that also override modifiers from outside the opposing card. */
export function overridesOpposingCombatValue(
  card: Card | null,
  playerId: string,
  results: readonly EffectResult[],
  mode: 'ignore' | 'printed',
): boolean {
  return card?.effects?.some(effect =>
    effect.type === EffectType.SET_OPPONENT_CARD_VALUE &&
    // Older saved copies of What Big Eyes used the zero-value modifier.
    (effect.opposingCardValue === mode ||
      (mode === 'ignore' && effect.opposingCardValue === 'zero' && effect.when?.kind === 'BASKET_SYMBOL')) &&
    results.some(result => result.success && result.effectId === effect.id &&
      result.source?.playerId === playerId && result.source.cardId === card.id),
  ) ?? false;
}

export { fighterNameMatches } from './fighter-name';
export type { CombatContext, EffectContext } from '../models';

/** Результат стадии ON_REVEAL */
export interface RevealResult {
  readonly ignoreDefense?: boolean;
  readonly paused?: boolean;
  readonly state: GameState;
  readonly appliedEffects: readonly EffectResult[];
  readonly manualEffects: readonly string[];
  readonly attackerCardCancelled: boolean;
  readonly defenderCardCancelled: boolean;
  readonly revealedAttackValue?: number;
  readonly revealedDefenseValue?: number;
}

/** Результат стадии DURING_COMBAT */
export interface CombatCalculation {
  readonly paused?: boolean;
  readonly state: GameState;
  readonly finalAttack: number;
  readonly finalDefense: number;
  readonly preventDamageToAttacker: boolean;
  readonly preventDamageToDefender: boolean;
  readonly defenderDamageLimit?: number;
  readonly reflectDamageFromDefender?: boolean;
  readonly appliedEffects: readonly EffectResult[];
  readonly manualEffects: readonly string[];
}

/** Результат стадии AFTER_COMBAT */
export interface AfterCombatResult {
  readonly paused?: boolean;
  readonly state: GameState;
  readonly appliedEffects: readonly EffectResult[];
  readonly manualEffects: readonly string[];
}

export interface OnPlayResult {
  readonly state: GameState;
  readonly appliedEffects: readonly EffectResult[];
  readonly manualEffects: readonly string[];
}

export interface CombatStageResumeResult extends RevealResult, CombatCalculation, AfterCombatResult {
  readonly stage: CombatEffectContinuation['stage'];
  readonly paused: boolean;
}

/** Внутренний результат применения одного эффекта */
interface ApplyOutcome {
  state: GameState;
  result: EffectResult;
  manual?: string;
  cancelOpposingCard?: boolean;
  preventDamage?: boolean;
  defenderDamageLimit?: number;
  reflectDamage?: boolean;
  ignoreDefense?: boolean;
  valueDelta?: number;
  setValue?: number;
  opposingValue?: { value: number; locked: boolean };
}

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

  async executeRevealEffects(
    state: GameState,
    attackerCard: Card | null,
    defenderCard: Card | null,
    combat: CombatContext,
  ): Promise<RevealResult> {
    return this.runCombatQueue(state, this.createCombatQueue(
      state, 'ON_REVEAL', attackerCard, defenderCard, combat,
    ));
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
      this.runCombatQueue(state, {
        ...this.createCombatQueue(state, 'DURING_COMBAT', attackerCard, defenderCard, combat, cancelled),
        ...(reveal?.revealedAttackValue !== undefined &&
          { finalAttack: reveal.revealedAttackValue, attackValueLocked: true }),
        ...(reveal?.revealedDefenseValue !== undefined &&
          { finalDefense: reveal.revealedDefenseValue, defenseValueLocked: true }),
      }),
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
    return this.runCombatQueue(state, this.createCombatQueue(
      state, 'AFTER_COMBAT', attackerCard, defenderCard, combat, cancelled, outcome,
    ));
  }

  /** Continue only after the action executor has applied/declined the pending choice. */
  async resumeCombatEffects(state: GameState): Promise<CombatStageResumeResult> {
    const continuation = state.metadata.combatEffectContinuation;
    if (!continuation) throw new Error('No combat effect continuation');
    if (state.metadata.pendingEffects?.length) throw new Error('Combat choice is still pending');
    return this.runCombatQueue(state, continuation);
  }

  private createCombatQueue(
    state: GameState,
    stage: CombatEffectContinuation['stage'],
    attackerCard: Card | null,
    defenderCard: Card | null,
    combat: CombatContext,
    cancelled = { attacker: false, defender: false },
    outcome?: { attackerWon: boolean; attackerDamage: number; defenderDamage: number; matchedCombatValues?: boolean },
  ): CombatEffectContinuation {
    // Defender first at every timing. Retain card order within each side, except
    // the established numeric modifier precedence during combat.
    const remaining: CombatEffectContinuation['remaining'][number][] = [];
    for (const role of ['defender', 'attacker'] as const) {
      const card = role === 'attacker' ? attackerCard : defenderCard;
      if (!card) continue;
      const isAttacker = role === 'attacker';
      // RULE-01: CANCEL_EFFECTS этой стороны не действует на неотменяемую карту соперника
      const opposingCard = isAttacker ? defenderCard : attackerCard;
      const opposingFighterId = isAttacker ? combat.targetFighterId : combat.attackerFighterId;
      const effects = (card.effects ?? []).filter(e => e.timing === stage);
      const attacker = state.fighters.find(fighter => fighter.id === combat.attackerFighterId);
      if (isAttacker && attacker?.type === FighterType.HERO && attacker.heroSlug === 'dr-jill-trent' &&
          (stage === 'DURING_COMBAT' || stage === 'AFTER_COMBAT')) {
        const timing = stage === 'DURING_COMBAT' ? EffectTiming.DURING_COMBAT : EffectTiming.AFTER_COMBAT;
        effects.push({ id: `${card.id}:gadget:${stage}`, type: EffectType.JILL_GADGET, timing,
          gadgetOperation: stage === 'DURING_COMBAT' ? 'BOOST' : 'HEAL', uncancellable: true });
      }
      const context: EffectContext = {
        ...this.combatSideContext(card, combat, role),
        ...(opposingCard ? {
          opposingPrintedValue: (isAttacker ? opposingCard.defenseValue : opposingCard.attackValue) ?? 0,
          opposingCardType: opposingCard.cardType,
          opposingBoostValue: opposingCard.boostValue ?? 0,
        } : {}),
        ...(isCardUncancellable(state, opposingCard, opposingFighterId)
          ? { opposingCardUncancellable: true } : {}),
        ...(outcome ? {
          wonCombat: isAttacker ? outcome.attackerWon : !outcome.attackerWon,
          ...(outcome.matchedCombatValues && effects.some(effect => effect.when?.kind === 'MATCHED_COMBAT_VALUES') &&
            { matchedCombatValues: true }),
          damageDealt: isAttacker ? outcome.defenderDamage : outcome.attackerDamage,
          damageTaken: isAttacker ? outcome.attackerDamage : outcome.defenderDamage,
        } : {}),
      };
      if (stage === 'DURING_COMBAT') {
        const order = (e: CardEffect): number => e.type === EffectType.SET_VALUE ? 0
          : [EffectType.MODIFY_VALUE, EffectType.MODIFY_ATTACK, EffectType.MODIFY_DEFENSE].includes(e.type) ? 1
            : e.type === EffectType.VALUE_PER_COUNT ? 2 : 3;
        effects.sort((a, b) => order(a) - order(b));
      }
      remaining.push(...effects.map(effect => ({ effect, context, isAttacker })));
    }
    return { stage, remaining, attackerCardCancelled: cancelled.attacker,
      defenderCardCancelled: cancelled.defender, finalAttack: combat.attackValue,
      finalDefense: combat.defenseValue, preventDamageToAttacker: false, preventDamageToDefender: false };
  }

  private async runCombatQueue(state: GameState, queue: CombatEffectContinuation): Promise<CombatStageResumeResult> {
    let currentState = applyTerminalState({
      ...state, metadata: { ...state.metadata, combatEffectContinuation: undefined },
    });
    const appliedEffects: EffectResult[] = [];
    const manualEffects: string[] = [];
    let progress = { ...queue, remaining: [] as CombatEffectContinuation['remaining'][number][] };
    let paused = false;
    for (let index = 0; index < queue.remaining.length; index++) {
      if (currentState.phase === GamePhase.GAME_OVER) break;
      const { effect, context: savedContext, isAttacker } = queue.remaining[index];
      const targetFighterId = currentState.metadata.combatInfo?.targetFighterId;
      const sideContext = targetFighterId && savedContext.combat &&
        targetFighterId !== savedContext.combat.targetFighterId
        ? { ...savedContext, combat: { ...savedContext.combat, targetFighterId },
          ...(isAttacker ? { opposingFighterId: targetFighterId } : { fighterId: targetFighterId }) }
        : savedContext;
      const context = { ...sideContext,
        currentCardValue: isAttacker ? progress.finalAttack : progress.finalDefense,
        currentOpposingValue: isAttacker ? progress.finalDefense : progress.finalAttack };
      // «(This effect cannot be canceled.)» — эффект исполняется и на отменённой карте
      if ((isAttacker ? progress.attackerCardCancelled : progress.defenderCardCancelled) &&
          !effect.uncancellable) continue;
      if (!(await this.passesWhen(currentState, effect, context))) continue;
      const pendingBefore = currentState.metadata.pendingEffects?.length ?? 0;
      const outcome = await this.applyOneEffect(currentState, effect, context);
      currentState = applyTerminalState(outcome.state);
      appliedEffects.push(outcome.result);
      if (outcome.manual) manualEffects.push(outcome.manual);
      progress = { ...this.updateCombatProgress(progress, outcome, isAttacker), remaining: progress.remaining };
      if (currentState.phase !== GamePhase.GAME_OVER &&
          (currentState.metadata.pendingEffects?.length ?? 0) > pendingBefore) {
        // Even an empty remainder pauses: the choice precedes the next combat stage.
        progress = { ...progress, remaining: queue.remaining.slice(index + 1) };
        currentState = { ...currentState, metadata: {
          ...currentState.metadata, combatEffectContinuation: progress,
        } };
        paused = true;
        break;
      }
    }
    return {
      ...progress, state: currentState, appliedEffects, manualEffects, paused,
      ...(progress.stage === 'ON_REVEAL' && progress.attackValueLocked && { revealedAttackValue: progress.finalAttack }),
      ...(progress.stage === 'ON_REVEAL' && progress.defenseValueLocked && { revealedDefenseValue: progress.finalDefense }),
    };
  }

  private updateCombatProgress(
    queue: CombatEffectContinuation, outcome: ApplyOutcome, isAttacker: boolean,
  ): CombatEffectContinuation {
    const next = { ...queue };
    if (outcome.cancelOpposingCard) {
      if (isAttacker) next.defenderCardCancelled = true;
      else next.attackerCardCancelled = true;
    }
    if (queue.stage === 'DURING_COMBAT' || queue.stage === 'ON_REVEAL') {
      if (outcome.ignoreDefense && isAttacker) {
        next.finalDefense = 0;
        next.defenseValueLocked = true;
        next.ignoreDefense = true;
      }
      if (outcome.reflectDamage && !isAttacker && queue.stage === 'DURING_COMBAT') {
        next.reflectDamageFromDefender = true;
      }
      const field = isAttacker ? 'finalAttack' : 'finalDefense';
      const lock = isAttacker ? 'attackValueLocked' : 'defenseValueLocked';
      if (!next[lock] && queue.stage === 'DURING_COMBAT') {
        if (outcome.setValue !== undefined) next[field] = outcome.setValue;
        if (outcome.valueDelta) next[field] += outcome.valueDelta;
      }
      const otherField = isAttacker ? 'finalDefense' : 'finalAttack';
      const otherLock = isAttacker ? 'defenseValueLocked' : 'attackValueLocked';
      if (outcome.opposingValue && !next[otherLock]) {
        if (outcome.opposingValue.locked) {
          next[otherField] = outcome.opposingValue.value;
          next[otherLock] = true;
        } else {
          next[otherField] += outcome.opposingValue.value;
        }
      }
      if (outcome.preventDamage && queue.stage === 'DURING_COMBAT') {
        if (isAttacker) next.preventDamageToAttacker = true;
        else next.preventDamageToDefender = true;
      }
      if (!isAttacker && outcome.defenderDamageLimit !== undefined && queue.stage === 'DURING_COMBAT') {
        next.defenderDamageLimit = Math.min(next.defenderDamageLimit ?? Infinity, outcome.defenderDamageLimit);
      }
    }
    return next;
  }

  // =========================================================================
  // ON_PLAY (scheme-карты)
  // =========================================================================

  async executeOnPlayEffects(
    state: GameState,
    card: Card,
    playerId: string,
    remainingEffects?: readonly CardEffect[],
  ): Promise<OnPlayResult> {
    const onPlayEffects = remainingEffects ?? (card.effects ?? []).filter(
      // scheme-карта: исполняем и ON_PLAY, и AFTER_COMBAT-тексты (effectAfter
      // у scheme-карт описывает «после розыгрыша»)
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
      if (!(await this.passesWhen(currentState, effect, context))) continue;
      const before = currentState.metadata.pendingEffects?.length ?? 0;
      const outcome = await this.applyOneEffect(currentState, effect, context);
      currentState = applyTerminalState(outcome.state);
      appliedEffects.push(outcome.result);
      if (outcome.manual) manualEffects.push(outcome.manual);
      const pending = currentState.metadata.pendingEffects ?? [];
      if (effect.waitForChoice && pending.length > before && index + 1 < onPlayEffects.length) {
        currentState = { ...currentState, metadata: { ...currentState.metadata, pendingEffects: [
          ...pending.slice(0, -1), { ...pending[pending.length - 1], card, nextSchemeEffects: onPlayEffects.slice(index + 1) },
        ] } };
        break;
      }
    }

    return { state: currentState, appliedEffects, manualEffects };
  }

  // =========================================================================
  // CHOOSE_ONE: исполнение эффектов выбранной игроком опции (вне боя)
  // =========================================================================

  /**
   * Применяет эффекты ОДНОЙ выбранной опции CHOOSE_ONE (резолв
   * resolvePendingEffect). Combat choices preserve their original participants,
   * cancellation and numeric flags. Nested choices pause the remaining effects.
   */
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
      if (!(await this.passesWhen(currentState, effect, context))) continue;
      const pendingBefore = currentState.metadata.pendingEffects?.length ?? 0;
      const outcome = await this.applyOneEffect(currentState, effect, context, fromPendingId);
      currentState = applyTerminalState(outcome.state);
      appliedEffects.push(outcome.result);
      if (outcome.manual) manualEffects.push(outcome.manual);
      const continuation = currentState.metadata.combatEffectContinuation;
      if (continuation && context.combat && currentState.phase !== GamePhase.GAME_OVER) {
        const isAttacker = context.playerId === context.combat.attackerPlayerId;
        let progress = this.updateCombatProgress(continuation, outcome, isAttacker);
        const paused = (currentState.metadata.pendingEffects?.length ?? 0) > pendingBefore;
        if (paused) progress = { ...progress, remaining: [
          ...effects.slice(index + 1).map(effect => ({ effect, context, isAttacker })),
          ...progress.remaining,
        ] };
        currentState = { ...currentState, metadata: { ...currentState.metadata, combatEffectContinuation: progress } };
        if (paused) break;
      }
    }

    return { state: currentState, appliedEffects, manualEffects };
  }

  // =========================================================================
  // TURN_START / TURN_END (карты в руке игрока)
  // =========================================================================

  async executeTurnStartEffects(state: GameState, playerId: string): Promise<GameState> {
    return this.executeHandTimingEffects(state, playerId, EffectTiming.TURN_START);
  }

  async executeTurnEndEffects(state: GameState, playerId: string): Promise<GameState> {
    return this.executeHandTimingEffects(state, playerId, EffectTiming.TURN_END);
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
        if (!(await this.passesWhen(currentState, effect, context))) continue;
        const outcome = await this.applyOneEffect(currentState, effect, context);
        currentState = applyTerminalState(outcome.state);
      }
    }
    return currentState;
  }

  // =========================================================================
  // Применение одного эффекта (единая точка)
  // =========================================================================

  /**
   * DE-016 (D-DE-11): a choice this effect opens on an EMPTY queue becomes its
   * head at once — if it has no legal target it is dropped here with a
   * SkippedEffect note, so nothing waits for input. On an open queue the new
   * choice is checked when it reaches the head (pruneHeadPendingsWithoutTargets
   * from the drain after every resolve/decline).
   */
  private async applyOneEffect(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
    fromPendingId?: string,
  ): Promise<ApplyOutcome> {
    const outcome = await this.applyOneEffectPruned(state, effect, context);
    // R-01: every result carries its source, so the combat log needs no guessing.
    return {
      ...outcome,
      result: { ...outcome.result, source: describeEffectSource(state, outcome.state, effect, context, fromPendingId) },
    };
  }

  private async applyOneEffectPruned(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): Promise<ApplyOutcome> {
    const outcome = await this.applyOneEffectRaw(state, effect, context);
    if ((state.metadata.pendingEffects?.length ?? 0) > 0) return outcome;
    const pruned = pruneHeadPendingsWithoutTargets(outcome.state, this.adjacencyService);
    if (pruned === outcome.state) return outcome;
    const kept = pruned.metadata.pendingEffects?.length ?? 0;
    return {
      ...outcome,
      state: pruned,
      result: kept > 0
        ? outcome.result
        : { success: false, effectId: effect.id, targetIds: [], message: NO_VALID_TARGETS_MESSAGE },
    };
  }

  private async applyOneEffectRaw(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): Promise<ApplyOutcome> {
    const value = effect.count && (effect.type === EffectType.MOVE || effect.type === EffectType.DAMAGE) ? await this.computeCount(state, effect, context) : effect.value ?? 0;
    const ok = (
      partial: Partial<EffectResult> & { targetIds?: readonly string[] },
    ): EffectResult => ({
      success: true,
      effectId: effect.id,
      targetIds: partial.targetIds ?? [],
      valueApplied: partial.valueApplied,
      message: partial.message,
      manual: partial.manual,
    });
    // DE-016: an automatic effect without targets is skipped with a note too
    // (the client explains it with why.effect.no.targets).
    const noTargets = (): ApplyOutcome => ({
      state: withSkippedEffect(state, {
        playerId: context.playerId, effectId: effect.id, kind: effect.type, text: effect.text,
      }),
      result: { success: false, effectId: effect.id, targetIds: [], message: NO_VALID_TARGETS_MESSAGE },
    });

    switch (effect.type) {
      case EffectType.HAMLET_CYCLE: {
        const hand = state.handZones[context.playerId]?.cards ?? [];
        const count = hand.filter(card => card.id !== context.card.id).length;
        if (!count) return this.applyOneEffectRaw(state, { ...effect, type: EffectType.GAIN_ACTION, value: 1 }, context);
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = { id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE',
          playerId: context.playerId, hamletCycle: 'BOTTOM_COUNT',
          options: Array.from({ length: count + 1 }, (_, index) => ({ index, label: String(index) })),
          text: 'Сколько карт положить под колоду?' };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      case EffectType.HAMLET_RANDOM_DISCARD: {
        const opponent = this.opponentPlayerId(state, context);
        if (!opponent || !state.handZones[opponent]?.cards.length) return noTargets();
        const { discardedCard, gameState } = await this.deckManagement.discardRandomCard(state, opponent, context.playerId);
        const fighter = state.fighters.find(item => item.ownerId === context.playerId && item.type === FighterType.HERO &&
          (item.heroSlug ?? item.heroId) === 'hamlet' && !item.isDefeated && item.health > 0);
        const heal = context.wonCombat && fighter ? discardedCard.boostValue ?? 0 : 0;
        return { state: heal && fighter ? this.applyHeal(gameState, fighter.id, heal) : gameState,
          result: ok({ targetIds: [opponent], valueApplied: heal }) };
      }
      case EffectType.HAMLET_RECOVER_TOP: {
        const { playerId } = context;
        const pile = state.discardPiles[playerId] ?? [];
        const found = state.metadata.combatInfo?.spentBoostCardIds?.[playerId]?.at(-1);
        const card = pile.find(item => item.id === found);
        const hand = state.handZones[playerId];
        if (!card || !hand) return noTargets();
        return { state: { ...state, discardPiles: { ...state.discardPiles, [playerId]: pile.filter(item => item.id !== card.id) },
          handZones: { ...state.handZones, [playerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } },
        }, result: ok({ targetIds: [playerId] }) };
      }
      case EffectType.SISTERS_CAST:
        return { state: offerSistersSpell(state, context.playerId, 2), result: ok({}) };
      case EffectType.SISTERS_CAULDRON: {
        const { playerId } = context;
        const operation = effect.cauldronOperation;
        if (!operation) return noTargets();
        const queue = state.metadata.pendingEffects ?? [];
        const combat = state.metadata.combatInfo;
        const cards = operation === 'RECOVER' || operation === 'REMEDY' ? state.metadata.cauldrons?.[playerId] ?? [] : operation === 'REFILL'
          ? (state.discardPiles[playerId] ?? []).filter(card => card.id !== combat?.attackerCardId && card.id !== combat?.defenderCardId)
          : (state.decks[playerId]?.drawPile ?? []).slice(0, 1);
        if (!cards.length) return noTargets();
        const choicePlayer = operation === 'REVEAL_TOP_FOR_BOOST' ? this.opponentPlayerId(state, context) : playerId;
        if (!choicePlayer) return noTargets();
        const pending: PendingEffect = operation === 'DECK_TOP' || operation === 'REVEAL_TOP_FOR_BOOST' ? {
          id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId: choicePlayer,
          options: [{ index: 0, label: 'Взять в руку' }, { index: 1, label: 'Положить в котёл' }],
          sistersDeckTop: { cardId: cards[0].id, ownerId: playerId, combatBoost: operation === 'REVEAL_TOP_FOR_BOOST' },
          text: cards[0].nameRu ?? cards[0].name,
        } : operation === 'REMEDY' ? {
          id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId, cauldronRemedy: true,
          options: Array.from({ length: 1 + Math.min(cards.length, 3) }, (_, index) => ({ index, label: String(index) })),
          text: 'Сколько карт сбросить из котла?',
        } : {
          id: `${effect.id}-${state.sequenceNumber}`, type: 'REVEALED_CARD_CHOICE', playerId, cardOwnerId: playerId,
          value: 1,
          revealedCards: cards, cardChoice: operation === 'RECOVER' ? 'RECOVER_CAULDRON' : 'MOVE_DISCARD_TO_CAULDRON',
          text: operation === 'RECOVER' ? 'Возьмите карту из котла' : 'Переложите карту из сброса в котёл',
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      case EffectType.SHAKESPEARE_LINE_CARD: {
        const { playerId } = context;
        const line = shakespeareLine(state, playerId);
        const card = value ? line.find(item => item.id === context.card.id) : line[0];
        const hand = state.handZones[playerId];
        if (!card || !hand) return noTargets();
        if (effect.optional) {
          const queue = state.metadata.pendingEffects ?? [];
          const pending: PendingEffect = { id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId,
            options: [{ index: 0, label: `Вернуть «${card.nameRu ?? card.name}»` }],
            optionEffects: [[{ ...effect, optional: false }]], effectContext: context, optional: true };
          return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
        }
        return { state: setShakespeareLine({ ...state,
          handZones: { ...state.handZones, [playerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } },
        }, playerId, line.filter(item => item.id !== card.id)), result: ok({ targetIds: [playerId] }) };
      }
      case EffectType.RETURN_OPPOSING_COMBAT_CARD: {
        const combat = state.metadata.combatInfo;
        const playerId = this.opponentPlayerId(state, context);
        if (!playerId || !combat) return noTargets();
        const instanceId = context.playerId === combat.defenderId ? combat.attackerCardId : combat.defenderCardId;
        const pile = state.discardPiles[playerId] ?? [];
        const card = pile.find(item => item.id === instanceId);
        const hand = state.handZones[playerId];
        if (!card || !hand) return noTargets();
        return { state: { ...state, discardPiles: { ...state.discardPiles, [playerId]: pile.filter(item => item.id !== card.id) },
          handZones: { ...state.handZones, [playerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } },
        }, result: ok({ targetIds: [playerId] }) };
      }
      case EffectType.TITANIA_GLAMOUR: {
        const { playerId } = context;
        const operation = effect.glamourOperation;
        if (!operation) return noTargets();
        const glamour = state.metadata.glamours?.[playerId];
        const queue = state.metadata.pendingEffects ?? [];
        if (operation === 'RECOVER') {
          if (!glamour?.discard.length) return noTargets();
          const pending: PendingEffect = { id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId,
            glamourChoices: glamour.discard, options: glamour.discard.map((label, index) => ({ index, label })),
            text: 'Верните сброшенный гламур под колоду' };
          return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
        }
        if (!glamour?.active) return operation === 'DRAW'
          ? this.applyOneEffectRaw(state, { ...effect, type: EffectType.DRAW_CARD, value: 1 }, context) : noTargets();
        if (effect.optional !== false) {
          const pending: PendingEffect = { id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId,
            options: [{ index: 0, label: 'Сбросить гламур' }], effectContext: context,
            optionEffects: [[{ ...effect, optional: false }]], optional: true,
            declineDraw: operation === 'DRAW' ? { playerId, count: 1 } : undefined };
          return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
        }
        state = discardGlamour(state, playerId);
        if (operation === 'CANCEL') return this.applyOneEffectRaw(state, { ...effect, type: EffectType.CANCEL_EFFECTS }, context);
        if (operation === 'SET_VALUE') return { state, result: ok({ valueApplied: 5 }), setValue: 5 };
        if (operation === 'PLACE') return this.applyOneEffectRaw(state, { ...effect, type: EffectType.PLACE, target: EffectTarget.SELF }, context);
        return this.applyOneEffectRaw(state, { ...effect, type: EffectType.DRAW_CARD, value: 2 }, context);
      }

      // --- модификаторы значений (применяет вызывающая стадия) ---
      case EffectType.SET_VALUE: {
        const replacement = effect.opposingPrintedMultiplier !== undefined
          ? (context.opposingPrintedValue ?? 0) * effect.opposingPrintedMultiplier
          : effect.opposingCardValue === 'printed' ? context.opposingPrintedValue ?? 0 : value;
        return { state, result: ok({ valueApplied: replacement }), setValue: replacement };
      }

      case EffectType.CHANGE_EXPANSION_COUNTER: {
        if (!effect.expansionCounter) return noTargets();
        const next = changeExpansionCounter(state, context.playerId, effect.expansionCounter, value);
        return next ? { state: next, result: ok({ valueApplied: value }) } : noTargets();
      }

      case EffectType.BLACKBEARD_RANSOM: {
        const playerId = this.opponentPlayerId(state, context);
        if (!playerId) return noTargets();
        const treasury = 3 - expansionCounterFor(state, context.playerId, 'doubloons');
        const cost = effect.ransomCost;
        const after = effect.afterRansom ?? [];
        const pay = (amount: number): CardEffect => ({
          id: `${effect.id}:pay:${amount}`, type: EffectType.CHANGE_EXPANSION_COUNTER,
          timing: effect.timing, expansionCounter: 'doubloons', value: amount,
        });
        let options: { label: string; effects: readonly CardEffect[] }[];
        if (cost !== undefined && effect.ransomEffect) {
          if (treasury < cost && after.length === 0) {
            return this.applyOneEffectRaw(state, effect.ransomEffect, context);
          }
          options = [{ label: 'Принять эффект', effects: [effect.ransomEffect, ...after] }];
          if (treasury >= cost) options.push({ label: `Заплатить дублоны (${cost})`, effects: [pay(cost), ...after] });
        } else {
          if (treasury === 0) return noTargets();
          options = Array.from({ length: treasury + 1 }, (_, amount) => ({
            label: amount === 0 ? 'Сохранить дублоны' : `Заплатить дублоны (${amount})`,
            effects: amount === 0 ? [] : [pay(amount), {
              id: `${effect.id}:penalty:${amount}`, timing: effect.timing, type: EffectType.MODIFY_VALUE, value: -2 * amount,
            }],
          }));
        }
        const pending: PendingEffect = {
          id: `${effect.id}:ransom:${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId, effectContext: context,
          text: effect.text ?? 'Выкуп Чёрной Бороды',
          options: options.map(({ label }, index) => ({ label, index })),
          optionEffects: options.map(option => option.effects),
        };
        return { state: { ...state, metadata: { ...state.metadata,
          pendingEffects: [...(state.metadata.pendingEffects ?? []), pending] } }, result: ok({}) };
      }

      case EffectType.LOKI_TRICK: {
        const playerId = context.playerId;
        const opponentId = this.opponentPlayerId(state, context);
        const ownerId = trickOwner(state, context.card.id);
        switch (effect.trickOperation) {
          case 'SWAP_VALUES': {
            const own = context.currentCardValue ?? 0;
            const opposing = context.currentOpposingValue ?? 0;
            return { state, result: ok({ valueApplied: opposing }), setValue: opposing,
              opposingValue: { value: own - opposing, locked: false } };
          }
          case 'SINDRI_BET': {
            if (!opponentId) return noTargets();
            const delta = -Math.min(context.currentOpposingValue ?? 0, 3);
            if (!state.handZones[opponentId]?.cards.length) {
              return { state, result: ok({ valueApplied: delta }), opposingValue: { value: delta, locked: false } };
            }
            const queue = state.metadata.pendingEffects ?? [];
            const pending: PendingEffect = {
              id: `${effect.id}:discard:${state.sequenceNumber}`, type: 'DISCARD_CARDS', playerId: opponentId,
              value: 1, optional: true, declineOpposingValue: { playerId, delta },
              text: 'Сбросьте карту или уменьшите значение своей карты на 3',
            };
            return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
          }
          case 'RECOVER_OWNER_DISCARD': {
            const pile = ownerId ? state.discardPiles[ownerId] ?? [] : [];
            const card = pile.at(-1);
            const hand = ownerId && state.handZones[ownerId];
            if (!ownerId || !card || !hand) return noTargets();
            return { state: { ...state, discardPiles: { ...state.discardPiles, [ownerId]: pile.slice(0, -1) },
              handZones: { ...state.handZones, [ownerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } }
            }, result: ok({ targetIds: [ownerId] }) };
          }
          case 'HEAL_OWNER':
            return ownerId ? this.applyOneEffectRaw(state, {
              ...effect, type: EffectType.HEAL, value: 3, target: EffectTarget.OWN_HERO,
            }, { ...context, playerId: ownerId }) : noTargets();
          case 'REVEAL_HAND':
          case 'DISCARD_BORROWER': {
            const discard = effect.trickOperation === 'DISCARD_BORROWER';
            const source = discard ? playerId : opponentId;
            const chooser = discard ? ownerId : playerId;
            const cards = source ? state.handZones[source]?.cards.filter(card => card.id !== context.card.id) : [];
            if (!source || !chooser || !cards?.length) return noTargets();
            const pending: PendingEffect = {
              id: `${effect.id}:inspect:${state.sequenceNumber}`, playerId: chooser, type: 'CHOOSE_ONE',
              options: cards.map((card, index) => ({ index, label: `${isTrick(card) ? 'Трюк' : 'Карта'} ${index + 1}` })),
              lokiInspect: { ownerId: source, cards: cards.map(card => card.id), mode: discard ? 'DISCARD' : 'BOOST' },
              effectContext: context, text: 'Выберите закрытую карту',
            };
            return { state: { ...state, metadata: { ...state.metadata,
              pendingEffects: [...(state.metadata.pendingEffects ?? []), pending] } }, result: ok({}) };
          }
          default: return noTargets();
        }
      }

      case EffectType.JILL_GADGET: {
        if (effect.gadgetOperation !== 'CANCEL' &&
            (!context.combat || context.fighterId !== context.combat.attackerFighterId)) return noTargets();
        const jill = state.fighters.find(fighter => fighter.ownerId === context.playerId &&
          fighter.type === FighterType.HERO && fighter.heroSlug === 'dr-jill-trent' && fighter.health > 0);
        const gadget = jill?.effects.find(status => status.type === 'jillGadget')?.value;
        const printedAttack = context.card.attackValue ?? 0;
        const opposingPrinted = context.opposingPrintedValue ?? 0;
        if (effect.gadgetOperation === 'CANCEL' && gadget === 0) {
          return this.applyOneEffectRaw(state, { ...effect, type: EffectType.CANCEL_EFFECTS }, context);
        }
        if (effect.gadgetOperation === 'BOOST' && gadget === 0 && printedAttack < opposingPrinted) {
          const owner = this.opponentPlayerId(state, context);
          const top = owner ? state.decks[owner]?.drawPile[0] : undefined;
          const boost = top?.boostValue ?? 0;
          return { state, result: ok({ valueApplied: boost, message: top?.nameRu || top?.name }), valueDelta: boost };
        }
        if (effect.gadgetOperation === 'HEAL' && gadget === 1 && printedAttack > opposingPrinted) {
          return this.applyOneEffectRaw(state, { ...effect, type: EffectType.HEAL, value: 1,
            target: EffectTarget.NAMED_FIGHTER, fighterName: 'Jill Trent' }, context);
        }
        return { state, result: ok({ valueApplied: 0 }) };
      }

      case EffectType.BONUS_ATTACK: {
        const combat = state.metadata.combatInfo;
        if (!combat || !context.combat || !effect.bonusAttackName) return noTargets();
        const attackValue = effect.opposingCardValue === 'printed' ? context.opposingPrintedValue ?? value : value;
        return {
          state: {
            ...state,
            metadata: {
              ...state.metadata,
              combatInfo: {
                ...combat,
                followUpAttack: { name: effect.bonusAttackName, value: attackValue, boost: context.card.boostValue },
              },
            },
          },
          result: ok({ valueApplied: attackValue, message: effect.bonusAttackName }),
        };
      }

      case EffectType.SET_OPPONENT_CARD_VALUE: {
        const printed = context.opposingPrintedValue;
        if (printed === undefined || !effect.opposingCardValue) return noTargets();
        const mode = effect.opposingCardValue;
        const replacement = mode === 'boost' ? context.opposingBoostValue ?? 0 : mode === 'printed' ? printed : 0;
        return {
          state,
          result: ok({ valueApplied: replacement }),
          opposingValue: mode === 'boost' ? { value: replacement - printed, locked: false }
            : { value: replacement, locked: true },
        };
      }

      case EffectType.MODIFY_VALUE:
      case EffectType.MODIFY_ATTACK:
      case EffectType.MODIFY_DEFENSE: {
        const delta = effect.opposingCardValue === 'boost' ? context.opposingBoostValue ?? 0 : value;
        return { state, result: ok({ valueApplied: delta }), valueDelta: delta };
      }

      case EffectType.DISCARD_FOR_VALUE: {
        const hand = (state.handZones[context.playerId]?.cards ?? []).filter(card => !effect.discardBanner ||
          card.bannerName?.toLowerCase() === effect.discardBanner.toLowerCase());
        if (!context.combat || !hand.length) return noTargets();
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = { id: `${effect.id}-p${queue.length}`, playerId: context.playerId,
          type: 'DISCARD_CARDS', optional: true, discardForValue: true, value: hand.length, text: effect.text,
          discardValuePerCard: value || 1,
          ...(effect.discardBanner && { selectableCardIds: hand.map(card => card.id) }) };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      case EffectType.DISCARD_FOR_BENEFIT: {
        if ((state.handZones[context.playerId]?.cards.length ?? 0) < value || value <= 0) return noTargets();
        const queue = state.metadata.pendingEffects ?? [];
        const id = `${effect.id}-s${state.sequenceNumber}-p${queue.length}`;
        let benefit: Pick<PendingEffect, 'damageChoiceAfterDiscard' | 'gainActionsOnDiscard' | 'recoverCardAfterDiscardId'>;
        if (effect.recoverSourceAfterDiscard) {
          if (!(state.discardPiles[context.playerId] ?? []).some(card => card.id === context.card.id)) {
            return noTargets();
          }
          benefit = { recoverCardAfterDiscardId: context.card.id };
        } else if (effect.damageAdjacentAfterPlace) {
          const source = state.fighters.find(fighter => fighter.id === context.fighterId);
          if (!source) return noTargets();
          const targets: string[] = [];
          for (const fighter of state.fighters) {
            if (fighter.ownerId !== context.playerId && !fighter.isDefeated && fighter.health > 0 &&
                await this.adjacencyService.isAdjacent(state, source.position, fighter.position)) targets.push(fighter.id);
          }
          if (!targets.length) return noTargets();
          benefit = { damageChoiceAfterDiscard: { id: `${id}-damage`, type: 'TARGET_FIGHTER',
            playerId: context.playerId, targetFighterIds: targets, damage: effect.damageAdjacentAfterPlace,
            text: 'Выберите соседнего противника' } };
        } else {
          if (state.currentTurnPlayerId !== context.playerId) return noTargets();
          benefit = { gainActionsOnDiscard: 1 };
        }
        const pending: PendingEffect = {
          id, type: 'DISCARD_CARDS', playerId: context.playerId, value, optional: true, text: effect.text, ...benefit,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      case EffectType.FIX_TURN_CARD_VALUE:
        return {
          state: { ...state, metadata: { ...state.metadata,
            fixedTurnCardValue: { playerId: context.playerId, value } } },
          result: ok({ valueApplied: value }),
        };
      case EffectType.OPPONENTS_CHOOSE_DISCARD: {
        const queue = state.metadata.pendingEffects ?? [];
        const pending = state.players.flatMap((player, index): PendingEffect[] => {
          const count = Math.min(value, state.handZones[player.userId]?.cards.length ?? 0);
          if (player.userId === context.playerId || !player.isAlive || count < 1) return [];
          return [{ id: `${effect.id}-s${state.sequenceNumber}-p${queue.length + index}`,
            type: 'DISCARD_CARDS', playerId: player.userId, value: count, discardCausedBy: context.playerId, text: effect.text }];
        });
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, ...pending] } }, result: ok({}) };
      }

      case EffectType.VALUE_PER_COUNT: {
        const count = await this.computeCount(state, effect, context);
        const per = effect.count?.per ?? 1;
        const delta = count * per;
        return {
          state,
          result: ok({ valueApplied: delta, message: `+${per}×${count}` }),
          valueDelta: delta,
        };
      }

      case EffectType.BOOST: {
        // Авто-источники: блинд-буст и random-буст оппонента
        if (effect.boostSource === 'SELF_DECK_TOP') {
          return this.applyDeckTopBoost(state, effect, context);
        }
        if (effect.boostSource === 'OPPONENT_DECK_TOP') {
          return this.applyOpponentDeckTopBoost(state, effect, context);
        }
        if (effect.boostSource === 'OPPONENT_RANDOM_HAND') {
          return this.applyOpponentRandomBoost(state, effect, context);
        }
        // PLAYER_CHOICE_HAND («You may BOOST this attack/defense», Second Shot /
        // Noble Sacrifice): карта НЕ коммитится при объявлении — выбор
        // происходит ЗДЕСЬ, на стадии DURING_COMBAT после reveal и отмены
        // Feint (rulebook Battle of Legends Vol.1, p.12-13). Пауза боевой
        // цепочки через pendingEffects; резолв — resolvePendingEffect(cardIds).
        if (!context.combat) {
          return { state, result: ok({ message: 'BOOST вне боя не поддерживается' }) };
        }
        const boostsOpponent = effect.boostSource === 'OPPONENT_CHOICE_HAND';
        const playerId = boostsOpponent ? this.opponentPlayerId(state, context) : context.playerId;
        const hasOpposingCard = context.playerId === context.combat.attackerPlayerId
          ? context.combat.defenseCardId : context.combat.attackCardId;
        if (!playerId || (boostsOpponent && !hasOpposingCard)) return noTargets();
        const hand = state.handZones[playerId]?.cards ?? [];
        if (hand.length === 0) {
          // «You may …» — пустая рука = легальный no-op, выбора нет
          return { state, result: ok({ message: 'Рука пуста — BOOST недоступен' }) };
        }
        const pending: PendingEffect = {
          id: `${effect.id}-boost-${state.sequenceNumber}`,
          type: 'BOOST_CHOICE',
          playerId,
          ...(effect.rageCost && { rageCost: effect.rageCost }),
          optional: true,
          text: effect.text ?? 'You may BOOST this attack',
        };
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        };
        return {
          state: next,
          result: ok({ targetIds: [playerId], message: 'Ожидает выбора BOOST-карты (после reveal)' }),
        };
      }

      case EffectType.CANCEL_EFFECTS:
        // RULE-01: печатная неотменяемость карты или способность героя
        // соперника (Holmes, Ciri, Winter Soldier) — отмена не действует
        if (context.opposingCardUncancellable) {
          return { state, result: ok({ message: 'Эффекты карты противника нельзя отменить' }) };
        }
        return {
          state,
          result: ok({ message: 'Эффекты карты противника отменены' }),
          cancelOpposingCard: true,
        };

      // RULE-03 (Alice, «Change size.»): герой игрока — в другую стойку
      case EffectType.TRANSFORM_JEKYLL: {
        if (!context.fighterId) return noTargets();
        const form = value === 1 ? HYDE : JEKYLL;
        return { state: setJekyllForm(state, context.fighterId, form), result: ok({ targetIds: [context.fighterId], message: form }) };
      }

      case EffectType.CHANGE_SIZE: {
        const next = toggleHeroStance(state, context.playerId);
        const stance = next.metadata.heroStances?.[context.playerId];
        return {
          state: next,
          result: ok({
            targetIds: [context.playerId],
            message: next === state ? 'У героя нет стоек — размер не меняется' : `Размер: ${stance}`,
          }),
        };
      }

      case EffectType.PREVENT_DAMAGE:
        return { state, result: ok({ message: 'Урон предотвращён' }), preventDamage: true };
      case EffectType.LIMIT_COMBAT_DAMAGE:
        return { state, result: ok({ valueApplied: value }), defenderDamageLimit: value };
      case EffectType.REFLECT_COMBAT_DAMAGE:
        return { state, result: ok({ message: 'Боевой урон отражён' }), reflectDamage: true };
      case EffectType.HOUDINI_DEFEAT_RECOVERY:
        // Combat resolves this exception before the terminal-state boundary.
        return noTargets();
      case EffectType.HOUDINI_HAND_SHIELD:
        // This printed reaction is checked while the card remains in hand.
        return noTargets();
      case EffectType.SWAP_HOUDINI_COMBATANTS: {
        const combat = state.metadata.combatInfo;
        const chain = state.metadata.combatEffectContinuation;
        if (!combat || !context.combat || !context.fighterId) return noTargets();
        const allies = state.fighters.filter(fighter => fighter.ownerId === context.playerId &&
          fighter.heroSlug === 'harry-houdini' && !fighter.isDefeated && fighter.health > 0);
        const fighter = allies.find(candidate => candidate.id === context.fighterId);
        const reserve = allies.find(candidate => candidate.id !== context.fighterId);
        if (!fighter || !reserve || [fighter, reserve].some(candidate =>
          candidate.effects.some(status => status.type === 'immobilized'))) return noTargets();
        if (effect.optional) {
          const queue = state.metadata.pendingEffects ?? [];
          const pending: PendingEffect = { id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
            type: 'CHOOSE_ONE', playerId: context.playerId, card: context.card, effectContext: context,
            options: [{ index: 0, label: 'Поменять Гудини и Бесс местами' }],
            optionEffects: [[{ ...effect, optional: false }]], optional: true, text: effect.text };
          return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
        }
        if (chain?.stage !== 'ON_REVEAL') return noTargets();
        const afterSwap = combat.attackerId === fighter.id
          ? { ...combat, attackerId: reserve.id }
          : { ...combat, targetFighterId: reserve.id };
        const remaining = chain.remaining.map(item => ({ ...item, context: {
          ...item.context,
          fighterId: item.context.fighterId === fighter.id ? reserve.id : item.context.fighterId,
          opposingFighterId: item.context.opposingFighterId === fighter.id ? reserve.id : item.context.opposingFighterId,
          ...(item.context.combat && { combat: { ...item.context.combat,
            attackerFighterId: afterSwap.attackerId, targetFighterId: afterSwap.targetFighterId!,
          } }),
        } }));
        return { state: { ...state,
          fighters: state.fighters.map(candidate => candidate.id === fighter.id ? { ...candidate, position: reserve.position }
            : candidate.id === reserve.id ? { ...candidate, position: fighter.position } : candidate),
          metadata: { ...state.metadata, combatInfo: afterSwap, combatEffectContinuation: { ...chain, remaining } },
        }, result: ok({ targetIds: [fighter.id, reserve.id] }) };
      }
      case EffectType.OFFER_DISCARD_TO_KEEP_DEFENSE: {
        if (context.combat?.attackerPlayerId !== context.playerId || !context.combat.defenseCardId) return noTargets();
        const playerId = context.combat.defenderPlayerId;
        if (!(state.handZones[playerId]?.cards.length)) return { state, result: ok({}), ignoreDefense: true };
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'DISCARD_CARDS', playerId, value: 1, optional: true, ignoreDefenseOnDecline: true, text: effect.text,
          discardCausedBy: context.playerId,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }
      case EffectType.WUKONG_CLONE_SWAP: {
        const hero = state.fighters.find(fighter => fighter.id === context.fighterId && fighter.heroSlug === WUKONG_SLUG &&
          fighter.type === FighterType.HERO && !fighter.isDefeated && fighter.health > 0);
        if (!hero || hero.effects.some(status => status.type === 'immobilized')) return noTargets();
        const clone = availableClone(state, hero);
        if (!clone) return noTargets();
        const zone = hero.position;
        const allowedCells = state.boardState.cells.flatMap((row, y) => row.flatMap((cell, x) =>
          isCellPassable(cell) && isFreeEndpoint(state, clone.id, { x, y }) &&
          this.adjacencyService.isInSameZone(state, zone, { x, y }) ? [{ x, y }] : []));
        if (!allowedCells.length) return noTargets();
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'PLACE', playerId: hero.ownerId, fighterIds: [hero.id], allowedCells,
          wukongSummon: { heroId: hero.id, cloneId: clone.id, replacesHero: true }, text: effect.text,
        };
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }

      // --- изменения состояния ---
      case EffectType.MODIFY_RAGE: {
        const beowulf = playerBeowulf(state, context.playerId);
        if (!beowulf || beowulfRage(beowulf) + value < 0) return noTargets();
        return {
          state: changeRage(state, context.playerId, value),
          result: ok({ targetIds: [beowulf.id], valueApplied: Math.min(value, 3 - beowulfRage(beowulf)) }),
        };
      }
      case EffectType.RAGE_FROM_OPPONENT_DISCARD: {
        const opponentId = this.opponentPlayerId(state, context);
        const beowulf = playerBeowulf(state, context.playerId);
        if (!beowulf || !opponentId) return noTargets();
        const discard = await this.deckManagement.discardRandomCard(state, opponentId, context.playerId);
        const boost = discard.discardedCard?.boostValue ?? 0;
        return { state: changeRage(discard.gameState, context.playerId, boost),
          result: ok({ targetIds: [opponentId, beowulf.id], valueApplied: Math.min(boost, 3 - beowulfRage(beowulf)) }) };
      }
      case EffectType.DEFEAT_FIGHTER: {
        const targets = await this.resolveTargets(state, effect, context);
        if (!targets.length) return noTargets();
        const next = { ...state, fighters: state.fighters.map(fighter =>
          targets.includes(fighter.id) ? { ...fighter, health: 0 } : fighter) };
        const resolved = this.abilityRegistry ? await this.abilityRegistry.triggerNewDefeats(state, next) : next;
        return { state: resolved, result: ok({ targetIds: targets }) };
      }
      case EffectType.DAMAGE_GUARD: {
        const targets = await this.resolveTargets(state, effect, context);
        if (!targets.length) return noTargets();
        const guard = value === 1
          ? { type: 'minimumHealth', duration: 'turn' as const, value: 1 }
          : { type: 'effectDamageShield', duration: 'combat' as const };
        const fighters = state.fighters.map(fighter => targets.includes(fighter.id)
          ? { ...fighter, effects: [...fighter.effects, guard] } : fighter);
        return { state: { ...state, fighters }, result: ok({ targetIds: targets }) };
      }
      case EffectType.COMPARE_TOP_BOOSTS: {
        const own = state.decks[context.playerId]?.drawPile[0];
        const opponentId = this.opponentPlayerId(state, context);
        const other = opponentId ? state.decks[opponentId]?.drawPile[0] : undefined;
        const result = own && (!other || (own.boostValue ?? 0) > (other.boostValue ?? 0))
          ? await this.applyOneEffectRaw(state, { ...effect, type: EffectType.DAMAGE }, context)
          : { state, result: ok({ valueApplied: 0 }) };
        return { ...result, result: { ...result.result, message: [own, other].filter(Boolean)
          .map(card => `«${card!.name}» (${card!.boostValue ?? 0})`).join(' — ') } };
      }
      case EffectType.RECOVER_RANDOM_DISCARD: {
        const pile = state.discardPiles[context.playerId] ?? [];
        const shuffled = stateShuffle(state, pile.filter(card => card.id !== context.card.id));
        const [card] = shuffled.items;
        return card ? this.applyReturnToHand(shuffled.state, effect, { ...context, card }) : noTargets();
      }
      case EffectType.CARD_FROM_DECK: {
        const operation = effect.deckOperation;
        const fromBottom = operation === 'BOOST_FROM_BOTTOM' || operation === 'BOTTOM_TO_TOP';
        const ownerId = fromBottom ? context.playerId : this.opponentPlayerId(state, context);
        const deck = ownerId ? state.decks[ownerId] : undefined;
        const card = fromBottom ? deck?.drawPile.at(-1) : deck?.drawPile[0];
        if (!ownerId || !deck || !card) return noTargets();
        if (operation === 'BOTTOM_TO_TOP') {
          const drawPile = [card, ...deck.drawPile.slice(0, -1)];
          return { state: { ...state, decks: { ...state.decks, [ownerId]: { ...deck, drawPile, topCard: card } } }, result: ok({}) };
        }
        const discard = operation === 'DISCARD_TOP' || operation === 'BOOST_FROM_TOP_AND_DISCARD';
        const valueDelta = operation === 'BOOST_FROM_BOTTOM' || operation === 'BOOST_FROM_TOP_AND_DISCARD' ? card.boostValue ?? 0 : 0;
        const drawPile = deck.drawPile.slice(1);
        const next = discard ? { ...state,
          decks: { ...state.decks, [ownerId]: { ...deck, drawPile, topCard: drawPile[0] } },
          discardPiles: { ...state.discardPiles, [ownerId]: [...(state.discardPiles[ownerId] ?? []), card] },
        } : state;
        return { state: next, valueDelta, result: ok({ valueApplied: valueDelta,
          message: `«${card.name}» (BOOST ${card.boostValue ?? 0})` }) };
      }
      case EffectType.DAMAGE: {
        const top = effect.damageFromTopBoost ? state.decks[context.playerId]?.drawPile[0] : undefined;
        if (effect.damageFromTopBoost && !top) return noTargets();
        const damage = top ? top.boostValue ?? 0 : effect.opposingCardValue === 'printed' ? context.opposingPrintedValue ?? 0 : value;
        if (effect.target === EffectTarget.ANY_FIGHTER && effect.timing === EffectTiming.ON_BOOST) {
          const targets = state.fighters.filter(fighter => !fighter.isDefeated && fighter.health > 0).map(fighter => fighter.id);
          if (!targets.length) return noTargets();
          const queue = state.metadata.pendingEffects ?? [];
          const pending: PendingEffect = { id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
            type: 'TARGET_FIGHTER', playerId: context.playerId, targetFighterIds: targets, damage, text: effect.text };
          return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
        }
        if (effect.target === EffectTarget.ANY_ADJACENT_FIGHTER) {
          const anchor = effect.fighterName
            ? state.fighters.find(fighter =>
                fighter.ownerId === context.playerId &&
                !fighter.isDefeated && fighter.health > 0 &&
                this.nameMatches(fighter.name, effect.fighterName!))
            : state.fighters.find(fighter => fighter.id === context.fighterId && !fighter.isDefeated && fighter.health > 0);
          if (!anchor) return noTargets();
          const targets: string[] = [];
          for (const fighter of state.fighters) {
            if (fighter.id !== anchor.id && !fighter.isDefeated && fighter.health > 0 &&
                await this.adjacencyService.isAdjacent(state, anchor.position, fighter.position)) {
              targets.push(fighter.id);
            }
          }
          if (targets.length === 0) {
            if (!top) return noTargets();
            return { state: await this.deckManagement.drawCards(state, context.playerId, 1), result: ok({ valueApplied: 1 }) };
          }
          const queue = state.metadata.pendingEffects ?? [];
          const pending: PendingEffect = {
            id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
            type: 'TARGET_FIGHTER', playerId: context.playerId, targetFighterIds: targets, damage,
            optional: effect.optional,
            damageTargetsRemaining: effect.maxTargets,
            healAttackerOnDamageId: effect.healPerDamage ? context.fighterId : undefined,
            recoverCardOnDefeatId: effect.recoverSourceOnDefeat ? context.card.id : undefined,
            drawAfterDamage: top ? 1 : undefined,
            text: top ? `${top.nameRu ?? top.name}: выберите соседнюю цель (${damage} урона)` : effect.text,
          };
          return {
            state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } },
            result: ok({ targetIds: targets, valueApplied: damage, message: 'Ожидает выбора соседнего бойца' }),
          };
        }
        // «any one fighter in X's zone» (A Momentary Glance): цель выбирает
        // владелец из ВСЕХ живых бойцов зоны X (свои и враги) — TARGET_FIGHTER.
        if (effect.target === EffectTarget.ANY_FIGHTER_IN_ZONE) {
          const zoneTargets = this.fightersInZoneOf(state, effect.fighterName ?? '');
          if (zoneTargets.length === 0) {
            return noTargets();
          }
          const pending = {
            id: `${effect.id}-p${state.metadata.pendingEffects?.length ?? 0}`,
            type: 'TARGET_FIGHTER' as const,
            playerId: context.playerId,
            targetFighterIds: zoneTargets,
            damage,
            text: effect.text ?? `Deal ${value} damage to any one fighter in ${effect.fighterName}'s zone`,
          };
          const next: GameState = {
            ...state,
            metadata: {
              ...state.metadata,
              pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
            },
          };
          return {
            state: next,
            result: ok({ targetIds: zoneTargets, message: `Ожидает выбора цели: ${pending.text}` }),
          };
        }
        const targets = await this.resolveTargets(state, effect, context);
        if (targets.length === 0) {
          return noTargets();
        }
        if (effect.optional && !effect.chooseTarget) {
          const queue = state.metadata.pendingEffects ?? [];
          const pending: PendingEffect = { id: `${effect.id}-${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId: context.playerId,
            options: [{ index: 0, label: `Нанести ${damage} урона каждому` }], effectContext: context,
            optionEffects: [[{ ...effect, optional: false }]], optional: true };
          return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
        }
        if (effect.chooseTarget) {
          const queue = state.metadata.pendingEffects ?? [];
          const pending: PendingEffect = {
            id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
            type: 'TARGET_FIGHTER', playerId: context.playerId, targetFighterIds: targets,
            damage, optional: effect.optional, text: effect.text,
          };
          return {
            state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } },
            result: ok({ targetIds: targets, valueApplied: damage, message: 'Ожидает выбора бойца' }),
          };
        }
        let next = state;
        for (const t of targets) next = damageOrOfferArchers(next, t, damage);
        if (effect.healPerDamage && context.fighterId) {
          const dealt = targets.reduce((sum, id) => sum + Math.max(0,
            (state.fighters.find(fighter => fighter.id === id)?.health ?? 0) -
            (next.fighters.find(fighter => fighter.id === id)?.health ?? 0)), 0);
          next = this.applyHeal(next, context.fighterId, dealt);
        }
        if (this.abilityRegistry) next = await this.abilityRegistry.triggerNewDefeats(state, next);
        return { state: next, result: ok({ targetIds: targets, valueApplied: damage }) };
      }

      case EffectType.HEAL: {
        const targets = await this.resolveTargets(state, effect, context);
        if (targets.length === 0) {
          return noTargets();
        }
        let next = state;
        const amount = effect.count ? await this.computeCount(state, effect, context) : value;
        for (const t of targets) next = this.applyHeal(next, t, amount);
        return { state: next, result: ok({ targetIds: targets, valueApplied: amount }) };
      }

      case EffectType.DRAW_CARD: {
        const playerId = effect.target === EffectTarget.OPPONENT_PLAYER
          ? this.opponentPlayerId(state, context) : context.playerId;
        if (!playerId) return { state, result: ok({ valueApplied: 0 }) };
        const count = effect.count ? await this.computeCount(state, effect, context) : value || 1;
        if (count <= 0) return { state, result: ok({ valueApplied: 0 }) };
        // «You may draw N cards» (RULE-02): выбор «не добирать / добрать»
        if (effect.optional) {
          const pending = optionalDrawPending({
            id: `${effect.id}-p${state.metadata.pendingEffects?.length ?? 0}`,
            playerId: context.playerId,
            count,
            text: effect.text ?? `You may draw ${count} card(s)`,
            card: context.card,
            effectContext: context.combat ? context : undefined,
          });
          const next: GameState = {
            ...state,
            metadata: {
              ...state.metadata,
              pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
            },
          };
          return { state: next, result: ok({ message: `Ожидает выбора: ${pending.text}` }) };
        }
        const next = await this.deckManagement.drawCards(state, playerId, count);
        return { state: next, result: ok({ targetIds: [playerId], valueApplied: count }) };
      }

      case EffectType.DISCARD: {
        if (effect.target === EffectTarget.EACH_OPPONENT_PLAYER) {
          const players = state.players.filter(player => player.userId !== context.playerId && player.isAlive);
          let next = state;
          let discarded = 0;
          for (const player of players) {
            const count = Math.min(value || 1, next.handZones[player.userId]?.cards.length ?? 0);
            next = await this.discardRandomCards(next, player.userId, count, context.playerId);
            discarded += count;
          }
          return { state: next, result: ok({ targetIds: players.map(player => player.userId), valueApplied: discarded }) };
        }
        const playerId = effect.target === EffectTarget.OPPONENT_PLAYER
          ? this.opponentPlayerId(state, context) : context.playerId;
        if (!playerId) return { state, result: ok({ valueApplied: 0 }) };
        const count = Math.min(value || 1, state.handZones[playerId]?.cards.length ?? 0);
        const next = await this.discardRandomCards(state, playerId, count, context.playerId);
        return { state: next, result: ok({ targetIds: [playerId], valueApplied: count }) };
      }

      case EffectType.OPPONENT_DISCARD: {
        const opponentId = this.opponentPlayerId(state, context);
        if (!opponentId) {
          return { state, result: { success: false, effectId: effect.id, targetIds: [], message: 'No opponent' } };
        }
        // Печатный текст без слова «random» («Your opponent discards 1 card.»):
        // сбрасывающий ОППОНЕНТ выбирает карту сам (правила Unmatched — выбор
        // карт всегда за владельцем руки, если явно не сказано «random»).
        // Случайный сброс разрешается напрямую через DISCARD или BOOST.
        const hand = state.handZones[opponentId]?.cards ?? [];
        const requested = value || 1;
        const count = effect.optional ? requested : Math.min(requested, hand.length);
        const revival = effect.returnArcherOnDecline ? await this.applyOneEffect(state, {
          ...effect, type: EffectType.RETURN_DEFEATED, fighterName: 'Archer', zoneFighterName: 'Yennenga',
          optional: false, text: 'Верните лучника в зону Йенненги',
        }, context) : undefined;
        const declineChoice = revival?.state.metadata.pendingEffects?.find(choice =>
          !(state.metadata.pendingEffects ?? []).some(old => old.id === choice.id));
        if (effect.returnArcherOnDecline && !declineChoice) return noTargets();
        if (hand.length === 0) {
          if (revival) return revival;
          if (effect.moveFogOnDecline) {
            return this.applyOneEffectRaw(state, { ...effect, type: EffectType.MOVE_FOG, fogMove: { all: true }, optional: true }, context);
          }
          if (effect.drawOnDecline) {
            const next = await this.deckManagement.drawCards(state, context.playerId, effect.drawOnDecline);
            return { state: next, result: ok({ targetIds: [context.playerId], valueApplied: effect.drawOnDecline }) };
          }
          // Пустая рука — легальный no-op (сбрасывать нечего)
          return {
            state,
            result: ok({ targetIds: [opponentId], valueApplied: 0, message: 'У оппонента пустая рука — сброс не выполняется' }),
          };
        }
        const pending: PendingEffect = {
          id: `discard-choice-${effect.id}-${state.sequenceNumber}`,
          type: 'DISCARD_CARDS',
          playerId: opponentId,
          value: count,
          discardCausedBy: context.playerId,
          ...(effect.optional && { optional: true }),
          ...(effect.drawOnDecline && { declineDraw: { playerId: context.playerId, count: effect.drawOnDecline } }),
          ...(effect.moveFogOnDecline && { declineFogPlayerId: context.playerId, effectContext: context }),
          ...(declineChoice && { declineChoice }),
          text: effect.text,
        };
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        };
        // Рост pendingEffects в runCombatQueue/executeChosenEffects паузит
        // боевую цепочку (combatEffectContinuation); резолв выбора продолжит
        // её через drainAfterChoice → resumeCombatEffects.
        return {
          state: next,
          result: ok({ targetIds: [opponentId], valueApplied: count, message: `Оппонент выбирает ${count} карт(у) для сброса` }),
        };
      }

      case EffectType.GAIN_ACTION: {
        if (effect.target === EffectTarget.OPPONENT_PLAYER &&
          this.opponentPlayerId(state, context) !== state.currentTurnPlayerId) return noTargets();
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            actionsRemaining: (state.metadata.actionsRemaining ?? 0) + (value || 1),
          },
        };
        return { state: next, result: ok({ valueApplied: value || 1 }) };
      }

      case EffectType.END_TURN: {
        const next: GameState = {
          ...state,
          metadata: { ...state.metadata, actionsRemaining: 0 },
        };
        return { state: next, result: ok({ message: 'Ход завершается' }) };
      }

      case EffectType.RETURN_TO_HAND:
        return this.applyReturnToHand(state, effect, context);

      case EffectType.VANISH_FIGHTER: {
        const targetFighter = effect.fighterName
          ? state.fighters.find(fighter =>
              fighter.ownerId === context.playerId &&
              !fighter.isDefeated && fighter.health > 0 &&
              this.nameMatches(fighter.name, effect.fighterName!))
          : state.fighters.find(fighter => fighter.id === context.fighterId && !fighter.isDefeated && fighter.health > 0);
        if (!targetFighter) return noTargets();
        const vanishedReturnDraw = effect.drawAfterReturn
          ? { ...(state.metadata.vanishedReturnDraw ?? {}), [targetFighter.id]: effect.drawAfterReturn }
          : state.metadata.vanishedReturnDraw;
        const next: GameState = {
          ...state,
          fighters: state.fighters.map(fighter => fighter.id === targetFighter.id
            ? { ...fighter, position: { x: -1, y: -1 } } : fighter),
          ...(effect.drawAfterReturn ? { metadata: { ...state.metadata, vanishedReturnDraw } } : {}),
        };
        return { state: next, result: ok({ targetIds: [targetFighter.id] }) };
      }

      case EffectType.ONGOING_SCHEME: {
        const current = state.metadata.ongoingSchemes?.[context.playerId] ?? [];
        if (current.some(card => card.id === context.card.id)) {
          return { state, result: ok({ message: 'Постоянная схема уже активна' }) };
        }
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            ongoingSchemes: {
              ...(state.metadata.ongoingSchemes ?? {}),
              [context.playerId]: [...current, context.card],
            },
          },
        };
        return { state: next, result: ok({ message: `Постоянная схема «${context.card.name}» активна` }) };
      }

      case EffectType.MOVE_FOG:
      case EffectType.PLACE_ON_FOG: {
        const fighter = state.fighters.find(candidate => candidate.id === context.fighterId);
        const move = effect.fogMove;
        const opponent = move?.opponent || move?.different ? this.opponentPlayerId(state, context) : undefined;
        if (!fighter || ((move?.opponent || move?.different) && !opponent)) return noTargets();
        const queue = state.metadata.pendingEffects ?? [];
        const pending = fogPending(state, `${effect.id}-p${queue.length}`, move?.opponent ? opponent! : context.playerId, {
          mode: effect.type === EffectType.PLACE_ON_FOG ? 'teleport' : move?.fromFighter ? 'destination' : 'source',
          fighterId: fighter.id,
          ...(move?.fromFighter && { source: fighter.position }),
          distance: move?.distance, bringFighter: move?.bringFighter, all: move?.all,
          ...(move?.different && { opponentNext: opponent }),
        }, effect.optional);
        if (!pending) return noTargets();
        return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
      }

      case EffectType.TURN_ATTACK_BONUS: {
        const targets = await this.resolveTargets(state, effect, context);
        if (targets.length === 0) return noTargets();
        const next = {
          ...state,
          fighters: state.fighters.map(fighter => targets.includes(fighter.id)
            ? { ...fighter, effects: [...fighter.effects, { type: 'turnAttackBonus', duration: 'turn' as const, value, source: effect.id }] }
            : fighter),
        };
        return { state: next, result: ok({ targetIds: targets, valueApplied: value }) };
      }

      case EffectType.REVEALED_CARD_CHOICE: {
        if (effect.cardChoice === 'REPLACE_ATTACK' || effect.cardChoice === 'REPLACE_OWN_ATTACK' ||
            effect.cardChoice === 'REPLACE_OPPOSING_DEFENSE' || effect.cardChoice === 'STACK_FROM_HAND') {
          return this.openHandChoice(state, effect, context);
        }
        const pair = effect.cardChoice === 'REVEAL_MATCHING_PAIR';
        const namedDiscard = effect.cardChoice === 'SHUFFLE_NAMED_FROM_DISCARD';
        const fromDiscard = namedDiscard || effect.cardChoice === 'RECOVER_FROM_DISCARD' || effect.cardChoice === 'RECOVER_WUKONG_FORM' ||
          effect.cardChoice === 'RECOVER_COMBAT_BOOST' ||
          effect.cardChoice === 'SHUFFLE_NON_SCHEME_FROM_DISCARD' || effect.cardChoice === 'SHUFFLE_ANY_FROM_DISCARD' ||
          effect.cardChoice === 'RECOVER_ON_TOP_FROM_DISCARD';
        const ownerId = fromDiscard || pair ? context.playerId : this.opponentPlayerId(state, context);
        if (!effect.cardChoice || !ownerId) return { state, result: ok({ valueApplied: 0 }) };

        const prefix = effect.cardTitlePrefix?.toLowerCase();
        let revealed = fromDiscard
          ? (state.discardPiles[ownerId] ?? []).filter((card) => {
              // The engine stores combat cards in the pile before AFTER COMBAT.
              if (card.id === context.card.id) return false;
              if (effect.cardChoice === 'RECOVER_COMBAT_BOOST') {
                return state.metadata.combatInfo?.spentBoostCardIds?.[ownerId]?.includes(card.id) === true;
              }
              if (effect.cardChoice === 'RECOVER_WUKONG_FORM') {
                return /^(Ox|Tortoise|Phoenix) Form$/i.test(card.nameEn ?? card.name);
              }
              if (effect.cardChoice === 'SHUFFLE_NON_SCHEME_FROM_DISCARD') return card.cardType !== CardType.SCHEME;
              if (namedDiscard) return Boolean(card.bannerName && effect.fighterName &&
                bannerAllows(effect.fighterName, { name: card.bannerName }));
              return !prefix || (card.nameEn ?? card.name).toLowerCase().startsWith(`${prefix}:`);
            })
          : state.handZones[ownerId]?.cards ?? [];
        if (pair) {
          const counts = new Map<string, number>();
          for (const card of revealed) {
            const title = card.nameEn || card.name;
            if (title) counts.set(title, (counts.get(title) ?? 0) + 1);
          }
          revealed = revealed.filter(card => (counts.get(card.nameEn || card.name) ?? 0) > 1);
        }
        if (effect.recoverPlayedOrBasketTop) {
          const pile = state.discardPiles[ownerId] ?? [];
          const played = pile.find((card) => card.id === context.card.id);
          const symbol = basketSymbol(state, ownerId);
          const top = symbol === 'WOLFSBANE' || symbol === 'WILD' ? topBasketCard(state, ownerId) : undefined;
          revealed = [played, top].filter((card): card is Card => !!card && (card === played || card.id !== played?.id));
        }
        if (revealed.length === 0) {
          if (effect.cardChoice === 'BOTTOM_FROM_OPPONENT_HAND') {
            const afterDraw = await this.deckManagement.drawCards(state, context.playerId, 1);
            return { state: await this.deckManagement.drawCards(afterDraw, ownerId, 1), result: ok({ valueApplied: 0 }) };
          }
          return { state, result: ok({ targetIds: [ownerId], valueApplied: 0, message: 'Нет подходящих карт' }) };
        }

        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'REVEALED_CARD_CHOICE',
          cardChoice: effect.cardChoice,
          cardOwnerId: ownerId,
          playerId: context.playerId,
          value: effect.cardChoice === 'INSPECT_OPPONENT_HAND' ? 0 : Math.min(effect.value ?? 1, revealed.length),
          revealedCards: revealed,
          flexibleCardCount: namedDiscard,
          ...(pair && { effectContext: context }),
          optional: effect.optional,
          text: effect.text,
        };
        const shield = !fromDiscard && ownerId !== context.playerId
          ? (state.handZones[ownerId]?.cards ?? []).filter(card =>
              card.effects?.some(effect => effect.type === EffectType.HOUDINI_HAND_SHIELD))
          : [];
        const nextChoice: PendingEffect = shield.length ? {
          id: `${pending.id}-shield`, type: 'REVEALED_CARD_CHOICE', cardChoice: 'REVEAL_HAND_SHIELD',
          playerId: ownerId, cardOwnerId: ownerId, value: 1, revealedCards: shield, optional: true,
          declineChoice: pending, text: 'Раскрыть карту и отменить просмотр вашей руки',
        } : pending;
        return {
          state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, nextChoice] } },
          result: ok({ targetIds: [ownerId], message: 'Ожидает просмотра или выбора карты' }),
        };
      }

      case EffectType.CALL_OPPONENT_CARD_VALUE: {
        const opponent = this.opponentPlayerId(state, context);
        if (!opponent) return noTargets();
        const queue = state.metadata.pendingEffects ?? [];
        const pending: PendingEffect = {
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
          type: 'CHOOSE_ONE', mode: 'NUMBER', numberChoice: 'CALL_OPPONENT_CARD_VALUE',
          playerId: context.playerId, cardOwnerId: opponent, options: numberCardOptions(),
          text: 'Назовите напечатанное значение атаки или защиты',
        };
        return {
          state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } },
          result: ok({ targetIds: [opponent], message: 'Ожидает выбора значения карты' }),
        };
      }

      case EffectType.SWAP_SPACES: {
        if (effect.target === EffectTarget.ADJACENT_ALLY || effect.target === EffectTarget.ANY_ADJACENT_FIGHTER) {
          const actor = state.fighters.find(fighter => fighter.ownerId === context.playerId &&
            fighter.id === context.fighterId && (!effect.fighterName || this.nameMatches(fighter.name, effect.fighterName)));
          if (!actor || actor.isDefeated || actor.health <= 0 || actor.effects.some(active => active.type === 'immobilized')) {
            return noTargets();
          }
          const allyOnly = effect.target === EffectTarget.ADJACENT_ALLY;
          const candidates: string[] = [];
          for (const fighter of state.fighters) {
            if (fighter.id === actor.id || fighter.isDefeated || fighter.health <= 0 ||
                isOffBoard(fighter) || (allyOnly && fighter.ownerId !== context.playerId) ||
                fighter.effects.some(active => active.type === 'immobilized')) continue;
            if (await this.adjacencyService.isAdjacent(state, actor.position, fighter.position)) candidates.push(fighter.id);
          }
          if (!candidates.length) return noTargets();
          const queue = state.metadata.pendingEffects ?? [];
          const pending: PendingEffect = {
            id: `${effect.id}-s${state.sequenceNumber}-p${queue.length}`,
            type: 'TARGET_FIGHTER',
            playerId: context.playerId,
            targetFighterIds: candidates,
            swap: { fighterId: actor.id, allyOnly, redirectDefense: Boolean(effect.replaceDefenderOnSwap) },
            optional: effect.optional,
            text: effect.text,
          };
          return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
        }
        const [targetId] = await this.resolveTargets(state, effect, context);
        const target = state.fighters.find(fighter => fighter.id === targetId);
        const actor = state.fighters.find(fighter =>
          fighter.ownerId === context.playerId && (!effect.fighterName || effect.target === EffectTarget.NAMED_FIGHTER
            ? fighter.id === context.fighterId : this.nameMatches(fighter.name, effect.fighterName)));
        if (!actor || actor.isDefeated || actor.health <= 0 || !target ||
            [actor, target].some(fighter => fighter.effects.some(active => active.type === 'immobilized'))) {
          return noTargets();
        }
        const combat = state.metadata.combatInfo;
        if (effect.replaceDefenderOnSwap && combat?.targetFighterId !== actor.id) return noTargets();
        return {
          state: {
            ...state,
            ...(effect.replaceDefenderOnSwap && combat ? {
              metadata: { ...state.metadata, combatInfo: { ...combat, targetFighterId: target.id } },
            } : {}),
            fighters: state.fighters.map(fighter => fighter.id === actor.id
              ? { ...fighter, position: target.position }
              : fighter.id === target.id ? { ...fighter, position: actor.position } : fighter),
          },
          result: ok({ targetIds: [actor.id, target.id] }),
        };
      }

      case EffectType.IMMOBILIZE: {
        const targets = await this.resolveTargets(state, effect, context);
        let next = state;
        for (const t of targets) {
          next = {
            ...next,
            fighters: next.fighters.map((f) =>
              f.id === t
                ? {
                    ...f,
                    effects: [
                      ...f.effects,
                      { type: 'immobilized', duration: 'turn' as const, source: effect.id },
                    ],
                  }
                : f,
            ),
          };
        }
        return { state: next, result: ok({ targetIds: targets }) };
      }

      // --- CHOOSE_ONE: «Choose one: …» → pendingEffect с вариантами;
      //     резолвится resolvePendingEffect(optionIndex) → executeChosenEffects ---
      case EffectType.CHOOSE_ONE: {
        const beowulf = playerBeowulf(state, context.playerId);
        const options = (effect.options ?? []).filter(option =>
          (option.requiredRage === undefined || (beowulf && beowulfRage(beowulf) >= option.requiredRage)) &&
          (option.requiredCoils === undefined ||
            expansionCounterFor(state, context.playerId, 'teslaCoils') >= option.requiredCoils));
        const text = effect.text ?? 'Choose one';
        if (options.length === 0) {
          if (effect.options?.length) return noTargets();
          // нет распознанных опций — в manualEffects (как UNSUPPORTED)
          return {
            state,
            result: { success: false, effectId: effect.id, targetIds: [], manual: true, message: text },
            manual: text,
          };
        }
        const pending = {
          id: `${effect.id}-p${state.metadata.pendingEffects?.length ?? 0}`,
          type: 'CHOOSE_ONE' as const,
          playerId: context.playerId,
          chooseCount: effect.chooseCount ?? 1,
          options: options.map((o, i) => ({ index: i, label: o.label })),
          optionEffects: options.map((o) => o.effects),
          card: context.card,
          effectContext: context,
          optional: effect.optional,
          text,
        };
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        };
        // Легитимный pending (резолв optionIndex → executeChosenEffects) —
        // НЕ manual: аудит manualEffects только для неподдержанного.
        return {
          state: next,
          result: ok({ message: `Ожидает выбора: ${text}` }),
        };
      }

      // --- требуют выбора игрока → metadata.pendingEffects (C2):
      // резолвятся мутацией resolvePendingEffect, протухают в advanceTurn ---
      case EffectType.MOVE:
      case EffectType.PLACE: {
        const anchor = effect.placeAdjacentToOpponent
          ? state.fighters.find(fighter => fighter.id === context.opposingFighterId)
          : effect.placeAdjacentTo
            ? state.fighters.find(fighter => fighter.ownerId === context.playerId &&
                this.nameMatches(fighter.name, effect.placeAdjacentTo!))
            : undefined;
        if ((effect.placeAdjacentTo || effect.placeAdjacentToOpponent) &&
            (!anchor || anchor.isDefeated || anchor.health <= 0)) return noTargets();
        const opposingZone = effect.target === EffectTarget.OPPONENT_FIGHTERS_IN_ZONE;
        const fighterIds = opposingZone && anchor
          ? state.fighters.filter(fighter => fighter.ownerId !== context.playerId &&
              !fighter.isDefeated && fighter.health > 0 &&
              this.adjacencyService.isInSameZone(state, anchor.position, fighter.position)).map(fighter => fighter.id)
          : await this.resolveTargets(state, effect, context);
        // A defeated combatant cannot move or provide an old board position.
        // PLACE may explicitly return a defeated sidekick, so keep its own flow.
        if ((effect.type === EffectType.MOVE || anchor) && fighterIds.length === 0) {
          return noTargets();
        }
        const text = effect.text ?? `${effect.type} ${value || ''}`.trim();

        // «Move each of your fighters…» / «Move each Harpy…»: EACH — отдельное
        // решение на каждого живого бойца, строго последовательно (голова
        // очереди). Нулевой шаг легален — очередь не strand'ится.
        // S06 (GD-022, Command the Storms): EACH_FIGHTER — все живые бойцы
        // ОБЕИХ сторон; владелец эффекта двигает и чужих (targetsOpponent по
        // фактическому владельцу бойца; «up to» → optional, 0 шагов легален).
        const isEach =
          (effect.type === EffectType.MOVE || effect.target === EffectTarget.EACH_OWN_FIGHTER) &&
          (effect.target === EffectTarget.EACH_OWN_FIGHTER ||
            effect.target === EffectTarget.EACH_FIGHTER ||
            (effect.type === EffectType.MOVE && effect.target === EffectTarget.ALL_ENEMIES && !effect.chooseTarget) ||
            (effect.target === EffectTarget.NAMED_FIGHTER && Boolean(effect.fighterName)));
        if (isEach && fighterIds.length > 0) {
          const pendings = fighterIds.map((fid, i) => {
            const fighter = state.fighters.find((f) => f.id === fid);
            return {
              id: `${effect.id}-p${(state.metadata.pendingEffects?.length ?? 0) + i}`,
              type: effect.type === EffectType.PLACE ? 'PLACE' as const : 'MOVE' as const,
              playerId: context.playerId,
              fighterIds: [fid],
              value: value || undefined,
              fighterName: effect.target === EffectTarget.NAMED_FIGHTER ? effect.fighterName : undefined,
              targetsOpponent: fighter ? fighter.ownerId !== context.playerId : false,
              optional: effect.target === EffectTarget.EACH_FIGHTER ? true : effect.optional,
              canPassThroughEnemies: effect.canPassThroughEnemies === true,
              canPassThroughEnemySidekicks: effect.canPassThroughEnemySidekicks,
              text,
            };
          });
          const next: GameState = {
            ...state,
            metadata: {
              ...state.metadata,
              pendingEffects: [...(state.metadata.pendingEffects ?? []), ...pendings],
            },
          };
          return {
            state: next,
            result: ok({ targetIds: fighterIds, message: `Ожидает выбора: ${text} (×${pendings.length})` }),
          };
        }

        // Skirmish (GD-023): «choose one of the fighters in the combat» —
        // ОДИН pending с выбором ЛЮБОГО живого участника боя (anyOwner).
        if (effect.type === EffectType.MOVE && (effect.target === EffectTarget.COMBAT_FIGHTER || effect.target === EffectTarget.ANY_FIGHTER)) {
          const participants = effect.target === EffectTarget.ANY_FIGHTER ? fighterIds : context.combat
            ? [context.combat.attackerFighterId, context.combat.targetFighterId]
            : [];
          const living = participants.filter((id) =>
            state.fighters.some((f) => f.id === id && !f.isDefeated && f.health > 0),
          );
          if (living.length === 0) {
            return { state, result: { success: false, effectId: effect.id, targetIds: [], message: 'Нет живых участников боя' } };
          }
          const pending = {
            id: `${effect.id}-p${(state.metadata.pendingEffects?.length ?? 0)}`,
            type: 'MOVE' as const,
            playerId: context.playerId,
            fighterIds: living,
            value: value || undefined,
            anyOwner: true,
            damagePerAdjacentAlly: effect.damagePerAdjacentAlly,
            optional: effect.optional,
            text,
          };
          const next: GameState = {
            ...state,
            metadata: {
              ...state.metadata,
              pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
            },
          };
          return {
            state: next,
            result: ok({ targetIds: living, message: `Ожидает выбора: ${text}` }),
          };
        }

        const excluded = effect.excludeZonesOfFighterName ? state.fighters.filter(fighter =>
          fighter.ownerId === context.playerId && this.nameMatches(fighter.name, effect.excludeZonesOfFighterName!) &&
          !fighter.isDefeated && fighter.health > 0) : undefined;
        const allowedCells = excluded ? state.boardState.cells.flat().filter(cell =>
          isCellPassable(cell) && isFreeEndpoint(state, '', cell) && excluded.every(fighter =>
            !this.adjacencyService.isInSameZone(state, fighter.position, cell))).map(({ x, y }) => ({ x, y })) : undefined;
        if (allowedCells?.length === 0 || (effect.target === EffectTarget.COMBAT_FIGHTER && fighterIds.length === 0)) return noTargets();
        const zoneSelfFighter = effect.zoneSelf
          ? state.fighters.find(fighter => fighter.id === context.fighterId && !fighter.isDefeated && fighter.health > 0)
          : undefined;
        if (effect.zoneSelf && !zoneSelfFighter) return noTargets();
        const pending = {
          id: `${effect.id}-p${(state.metadata.pendingEffects?.length ?? 0)}`,
          type: effect.type === EffectType.MOVE ? ('MOVE' as const) : ('PLACE' as const),
          playerId: context.playerId,
          fighterIds: zoneSelfFighter
            ? [zoneSelfFighter.id]
            : (context.combat || anchor || effect.zoneFighterName || effect.chooseTarget) && fighterIds.length
              ? fighterIds : undefined,
          value: value || undefined,
          fighterName: effect.fighterName,
          zoneFighterName: zoneSelfFighter ? zoneSelfFighter.name : effect.zoneFighterName,
          zoneFighterId: zoneSelfFighter?.id,
          targetsOpponent: opposingZone || effect.target === EffectTarget.OPPOSING_FIGHTER || effect.target === EffectTarget.ALL_ENEMIES,
          anchor: anchor?.position,
          allowedCells,
          anyOwner: effect.target === EffectTarget.COMBAT_FIGHTER,
          immobilizeAfterPlace: effect.immobilizeAfterPlace,
          optional: effect.optional,
          canPassThroughEnemies: effect.canPassThroughEnemies === true,
          canPassThroughEnemySidekicks: effect.canPassThroughEnemySidekicks,
          damagePassed: effect.damagePassed,
          damageAdjacentAfterPlace: effect.damageAdjacentAfterPlace,
          text,
        };
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        };
        // Легитимный pending (резолв fighterId+x+y) — НЕ manual.
        return {
          state: next,
          result: ok({ message: `Ожидает выбора: ${text}` }),
        };
      }

      // «Then, return a defeated Harpy (if any) to any space in Medusa's zone»
      // (Winged Frenzy): побеждённые бойцы владельца с этим именем; есть —
      // optional PLACE-pending (revive, full health, зона named-бойца), нет —
      // skip («if any»).
      case EffectType.RETURN_DEFEATED: {
        const matchingSidekicks = state.fighters.filter(
          (f) =>
            f.ownerId === context.playerId &&
            (f.isDefeated === true || (effect.repositionIfAllAlive && f.type === FighterType.MINION && f.health > 0)) &&
            this.nameMatches(f.name, effect.fighterName ?? ''),
        );
        const reserves = matchingSidekicks.filter(fighter => fighter.isDefeated);
        const candidates = reserves.length > 0 ? reserves : matchingSidekicks;
        const opponent = effect.reviveAsAttacker ? state.fighters.find(fighter => fighter.id === context.opposingFighterId) : undefined;
        const allowedCells = opponent && state.boardState.cells.flat().filter(cell =>
          isCellPassable(cell) && isFreeEndpoint(state, '', cell) &&
          this.adjacencyService.isInSameZone(state, opponent.position, cell)).map(({ x, y }) => ({ x, y }));
        if (effect.reviveAsAttacker && (!candidates.length || !allowedCells?.length)) {
          return this.applyOneEffectRaw(state, { ...effect, type: EffectType.GAIN_ACTION, value: 1 }, context);
        }
        if (candidates.length === 0) {
          return { state, result: ok({ message: 'Нет поверженных бойцов для возврата' }) };
        }
        const fallbackText = reserves.length ? 'Верните поверженного помощника' : 'Переместите помощника';
        const text = effect.text ?? (effect.repositionIfAllAlive ? fallbackText : `Return a defeated ${effect.fighterName}`);
        const ids = value > 1 ? candidates.map(fighter => [fighter.id]) : [candidates.map(fighter => fighter.id)];
        const pendings: PendingEffect[] = ids.map((fighterIds, index) => ({
          id: `${effect.id}-p${(state.metadata.pendingEffects?.length ?? 0) + index}`,
          type: 'PLACE', playerId: context.playerId, fighterIds, zoneFighterName: effect.zoneFighterName,
          allowedCells, reviveAsAttacker: effect.reviveAsAttacker, restoreFullHealth: reserves.length > 0,
          optional: effect.optional ?? value <= 1, text,
        }));
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), ...pendings],
          },
        };
        // Легитимный optional revive-pending (резолв/decline как PLACE) — НЕ manual.
        return {
          state: next,
          result: ok({ message: `Ожидает выбора: ${text}` }),
        };
      }

      // The Lady of the Lake (GD-021): «Search your deck and discard pile for
      // the EXCALIBUR card. Add it to your hand. If you searched your deck,
      // shuffle it.» — выбора игрока НЕТ: авто-поиск в СВОИХ зонах. Колода
      // просматривается всегда → всегда shuffle (порядок после — неизвестен
      // даже владельцу). Excalibur единственна (count 1); детерминированный
      // порядок зон: discard, затем drawPile.
      case EffectType.SEARCH_ADD_TO_HAND: {
        const want = effect.searchCardName ?? '';
        if (!want) {
          return { state, result: { success: false, effectId: effect.id, targetIds: [], message: 'Не задано имя искомой карты' } };
        }
        const playerId = context.playerId;
        const hand = state.handZones[playerId];
        const deck = state.decks[playerId];
        if (!hand || !deck) {
          return { state, result: { success: false, effectId: effect.id, targetIds: [], message: 'Нет колоды/руки у владельца' } };
        }
        // Печатный текст капсит имя («the EXCALIBUR card») — сравнение
        // регистронезависимо, иначе карта «Excalibur» не находится.
        const matches = (c: Card): boolean =>
          (c.nameEn ?? c.name).toUpperCase() === want.toUpperCase() ||
          c.name.toUpperCase() === want.toUpperCase();
        const pile = state.discardPiles[playerId] ?? [];
        const inDiscardIdx = pile.findIndex(matches);
        let next: GameState = state;
        let foundIn: 'discard' | 'drawPile' | null = null;
        if (inDiscardIdx !== -1) {
          const card = pile[inDiscardIdx];
          next = {
            ...next,
            discardPiles: {
              ...next.discardPiles,
              [playerId]: pile.filter((_, i) => i !== inDiscardIdx),
            },
            handZones: {
              ...next.handZones,
              [playerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: true }] },
            },
          };
          foundIn = 'discard';
        } else {
          const drawIdx = deck.drawPile.findIndex(matches);
          if (drawIdx !== -1) {
            const card = deck.drawPile[drawIdx];
            const remaining = deck.drawPile.filter((_, i) => i !== drawIdx);
            next = {
              ...next,
              decks: { ...next.decks, [playerId]: { ...deck, drawPile: remaining, topCard: remaining[0] } },
              handZones: {
                ...next.handZones,
                [playerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: true }] },
              },
            };
            foundIn = 'drawPile';
          }
        }
        // Deck searched → shuffle it (order unknown to everyone afterwards).
        const { items: shuffled, state: shuffledState } = stateShuffle(next, next.decks[playerId].drawPile);
        next = {
          ...shuffledState,
          decks: {
            ...next.decks,
            [playerId]: { ...next.decks[playerId], drawPile: shuffled, topCard: shuffled[0] },
          },
        };
        const message = foundIn
          ? `«${want}» найдена в ${foundIn === 'discard' ? 'сбросе' : 'колоде'} и добавлена в руку; колода перемешана`
          : `«${want}» не найдена (колода/сброс); колода перемешана`;
        return { state: next, result: ok({ targetIds: [playerId], message }) };
      }

      // Prophecy (GD-021): «Look at the top 4 cards… Add 2… other 2 back on
      // top, in any order.» — снимаем верхние min(view, pile) карт в pending
      // (атомарно: колода уже без них), выбор 2 + порядок возврата — владелец.
      // Малый остаток: берём что есть; pickCount = min(pick, revealed).
      case EffectType.DECK_TOP_PICK: {
        const playerId = context.playerId;
        const deckOwnerId = effect.opponentDeckOrder ? this.opponentPlayerId(state, context) : playerId;
        const hand = state.handZones[playerId];
        const deck = deckOwnerId ? state.decks[deckOwnerId] : undefined;
        if (!hand || !deck || !deckOwnerId) {
          return { state, result: { success: false, effectId: effect.id, targetIds: [], message: 'Нет колоды/руки у владельца' } };
        }
        const view = Math.min(effect.viewCount ?? 4, deck.drawPile.length);
        if (view === 0) {
          // Колода пуста: смотреть нечего. Это НЕ требуемый добор — истощение
          // не применяется (R-04 касается required draws).
          return { state, result: ok({ targetIds: [playerId], valueApplied: 0, message: 'Колода пуста — смотреть нечего' }) };
        }
        const revealed = deck.drawPile.slice(0, view);
        const restPile = deck.drawPile.slice(view);
        const pending: PendingEffect = {
          id: `${effect.id}-p${state.metadata.pendingEffects?.length ?? 0}`,
          type: 'DECK_TOP_PICK',
          mode: effect.opponentDeckOrder ? 'ORDER' : 'PICK',
          playerId,
          value: effect.opponentDeckOrder ? view : Math.min(effect.pickCount ?? 2, view),
          revealedCards: revealed,
          ...(effect.opponentDeckOrder && { cardOwnerId: deckOwnerId,
            orderLastCardToBottom: effect.opponentDeckOrder === 'LAST_TO_BOTTOM' }),
          deckRemainderToBottom: effect.deckRemainderToBottom,
          text: effect.text ?? `Look at the top ${view} cards of your deck`,
        };
        const next: GameState = {
          ...state,
          decks: { ...state.decks, [deckOwnerId]: { ...deck, drawPile: restPile, topCard: restPile[0] } },
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        };
        return {
          state: next,
          result: ok({ targetIds: [playerId], message: `Ожидает выбора ${pending.value} из ${view} карт` }),
        };
      }

      // Restless Spirits (GD-022): двухстадийный выбор клетки — pending
      // CHOOSE_SPACE; урон/добор применяются на резолве stage 2 (executor).
      case EffectType.ZONE_AREA_DAMAGE: {
        const anchor = state.fighters.find((f) =>
          this.nameMatches(f.name, effect.zoneFighterName ?? ''),
        );
        if (!anchor) {
          return { state, result: { success: false, effectId: effect.id, targetIds: [], message: `Боец «${effect.zoneFighterName}» не на доске — зона не определена` } };
        }
        const pending: PendingEffect = {
          id: `${effect.id}-p${state.metadata.pendingEffects?.length ?? 0}`,
          type: 'CHOOSE_SPACE',
          stage: 1,
          playerId: context.playerId,
          zoneFighterName: effect.zoneFighterName,
          damage: value,
          drawIfDefeated: effect.drawIfDefeated,
          text: effect.text ?? `Choose any space in ${effect.zoneFighterName}'s zone`,
        };
        const next: GameState = {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        };
        return { state: next, result: ok({ targetIds: [context.playerId], message: `Ожидает выбора: ${pending.text}` }) };
      }

      // The Holy Grail (GD-022): «If King Arthur has 4 or less health but is
      // not defeated, set his health to 8.» — УСТАНОВКА, не heal: hp <= 4 →
      // ровно 8; выше порога/повержён — без изменений.
      case EffectType.SET_HEALTH: {
        const target = state.fighters.find((f) =>
          this.nameMatches(f.name, effect.fighterName ?? ''),
        );
        if (!target) {
          return { state, result: { success: false, effectId: effect.id, targetIds: [], message: `Боец «${effect.fighterName}» не найден` } };
        }
        const threshold = effect.threshold ?? 0;
        if (target.isDefeated || target.health <= 0) {
          return { state, result: ok({ targetIds: [target.id], message: `«${target.name}» повержён — здоровье не устанавливается` }) };
        }
        if (target.health > threshold) {
          return { state, result: ok({ targetIds: [target.id], valueApplied: 0, message: `HP ${target.health} > ${threshold} — без изменений` }) };
        }
        const next: GameState = {
          ...state,
          fighters: state.fighters.map((f) =>
            f.id === target.id ? { ...f, health: value } : f,
          ),
        };
        return { state: next, result: ok({ targetIds: [target.id], valueApplied: value, message: `HP установлен: ${value}` }) };
      }

      case EffectType.UNSUPPORTED:
      default: {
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
  }

  // =========================================================================
  // Условия (when) и счётчики (count)
  // =========================================================================

  private async passesWhen(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): Promise<boolean> {
    if (effect.whenStance) {
      const stances = abilityConfigOfPlayer(state, context.playerId)?.stances;
      const stance = state.metadata.heroStances?.[context.playerId] ?? stances?.find(s => s.default)?.id ?? stances?.[0]?.id;
      if (stance !== effect.whenStance) return false;
    }
    // legacy-строковое условие
    if (effect.condition && !this.evaluateLegacyCondition(state, effect.condition, context)) {
      return false;
    }
    if (!effect.when) return true;
    return this.evaluateWhen(state, effect.when, context);
  }

  private async evaluateWhen(
    state: GameState,
    when: EffectCondition,
    context: EffectContext,
  ): Promise<boolean> {
    const name = when.fighterName;
    const namedFighter = name?.trim().toLowerCase() === 'your fighter' ? undefined : name;
    const conditionFighter = () => state.fighters.find(fighter => namedFighter
      ? fighter.ownerId === context.playerId && this.nameMatches(fighter.name, namedFighter)
      : fighter.id === context.fighterId);
    switch (when.kind) {
      case 'IS_OWN_TURN':
        return state.currentTurnPlayerId === context.playerId;
      case 'OPPONENT_PLAYED_DEFENSE':
        return context.combat?.attackerPlayerId === context.playerId && !!context.combat.defenseCardId;
      case 'OPPONENT_PLAYED_TRICK': {
        const id = context.combat?.attackerPlayerId === context.playerId
          ? context.combat?.defenseCardId : context.combat?.attackCardId;
        const played = id !== undefined && trickOwner(state, id) !== undefined;
        return when.negate ? !played : played;
      }
      case 'IS_TRICK_OWNER': {
        const owner = trickOwner(state, context.card.id);
        return Boolean(owner) && (when.negate ? owner !== context.playerId : owner === context.playerId);
      }
      case 'OPPONENT_HAS_MORE_CARDS': {
        const opponent = this.opponentPlayerId(state, context);
        const size = (owner: string) => state.handZones[owner]?.cards.length ?? 0;
        return !!opponent && size(opponent) > size(context.playerId);
      }
      case 'OPPONENT_PLAYED_VERSATILE':
        return context.opposingCardType === CardType.VERSATILE || context.opposingCardType === CardType.UNIVERSAL;
      case 'OPPONENT_IS_FLANKED':
        return !!context.opposingFighterId && this.isFlanked(state, context.playerId, context.opposingFighterId);
      case 'BASKET_SYMBOL': {
        const symbol = basketSymbol(state, context.playerId);
        const matches = symbol === when.basketSymbol || (symbol === 'WILD' && when.allowWildBasket === true);
        return when.negate ? !matches : matches;
      }
      case 'FIGHTER_ALIVE': {
        const fighter = conditionFighter();
        return !!fighter && fighter.health > 0 && !fighter.isDefeated;
      }
      case 'RAGE_AT_LEAST': {
        const beowulf = playerBeowulf(state, context.playerId);
        return !!beowulf && beowulfRage(beowulf) >= (when.value ?? 0);
      }
      case 'WON_ATTACK_AGAINST_SIDEKICK':
        return context.wonCombat === true && context.combat?.attackerPlayerId === context.playerId &&
          state.fighters.some(fighter => fighter.id === context.opposingFighterId &&
            fighter.type === FighterType.MINION && fighter.health > 0 && !fighter.isDefeated);
      case 'HAMLET_DAMAGED':
        return state.fighters.some(fighter => fighter.ownerId === context.playerId && fighter.effects.some(effect => effect.type === 'hamletDamagedThisTurn'));
      case 'WON_COMBAT':
        // в during-стадии исход неизвестен → false (эффект сработает в after)
        return context.wonCombat === true;
      case 'LOST_COMBAT':
        return context.wonCombat === false;
      case 'PREDICTED_ATTACK_VALUE':
        return state.metadata.combatInfo?.predictedAttackValue !== undefined &&
          state.metadata.combatInfo.predictedAttackValue === context.opposingPrintedValue;
      case 'FIRST_ACTION':
        return context.playerId === state.currentTurnPlayerId && !state.metadata.actionsTakenThisTurn;
      case 'THIRD_ACTION':
        return context.playerId === state.currentTurnPlayerId && state.metadata.actionsTakenThisTurn === 3;
      case 'ON_FOG': {
        const fighter = conditionFighter();
        if (!fighter) return false;
        const standingOnFog = hasFog(state.boardState, fighter.position);
        return when.negate ? !standingOnFog : standingOnFog;
      }
      case 'STARTED_ON_FOG':
        return context.playerId === state.currentTurnPlayerId && state.metadata.startedOnFog === true;
      case 'LEFT_START_ZONE': {
        const fighter = conditionFighter();
        const start = fighter ? state.metadata.turnStartPositions?.[fighter.id] : undefined;
        if (!fighter || !start || (start.x === fighter.position.x && start.y === fighter.position.y)) return false;
        return !this.adjacencyService.isInSameZone(state, start, fighter.position);
      }
      case 'MATCHED_COMBAT_VALUES':
        return context.matchedCombatValues === true && context.opposingPrintedValue !== undefined;
      case 'WON_COMBAT_THIS_TURN':
        return context.playerId === state.currentTurnPlayerId && (state.metadata.wonCombatThisTurn === true || context.wonCombat === true);
      case 'COMBAT_DAMAGE_THIS_TURN_AT_LEAST':
        return context.playerId === state.currentTurnPlayerId &&
          (state.metadata.combatDamageThisTurn ?? 0) + (context.damageDealt ?? 0) >= (when.value ?? 0);
      case 'IS_ATTACKING':
        return context.combat?.attackerPlayerId === context.playerId && (!when.fighterName || conditionFighter()?.id === context.fighterId);
      case 'IS_DEFENDING':
        return context.combat?.defenderPlayerId === context.playerId && (!when.fighterName || conditionFighter()?.id === context.fighterId);
      case 'DECK_EMPTY': {
        const deck = state.decks[context.playerId];
        const empty = !deck || deck.drawPile.length === 0;
        return when.negate ? !empty : empty;
      }
      case 'HAND_COUNT_AT_MOST': {
        const hand = state.handZones[context.playerId];
        return (hand?.cards.length ?? 0) <= (when.value ?? 0);
      }
      case 'HAND_COUNT_AT_LEAST': {
        const hand = state.handZones[context.playerId];
        return (hand?.cards.length ?? 0) >= (when.value ?? 0);
      }
      case 'HEALTH_AT_MOST': {
        const fighter = conditionFighter();
        return fighter != null && fighter.health <= (when.value ?? 0);
      }
      case 'IS_FIGHTER_NAMED': {
        const fighter = state.fighters.find(item => item.id === context.fighterId);
        return Boolean(fighter && when.fighterName && this.nameMatches(fighter.name, when.fighterName));
      }
      case 'HAS_ENEMY_IN_ZONE': {
        const fighter = conditionFighter();
        return fighter != null && state.fighters.some(other => other.ownerId !== context.playerId &&
          !other.isDefeated && other.health > 0 && !isOffBoard(other) &&
          this.adjacencyService.isInSameZone(state, fighter.position, other.position));
      }
      case 'ADJACENT_TO_OPPONENT':
      case 'NOT_ADJACENT_TO_OPPONENT': {
        const self = conditionFighter();
        const opp = state.fighters.find((f) => f.id === context.opposingFighterId && !f.isDefeated && f.health > 0);
        if (!self || self.isDefeated || self.health <= 0 || !opp) return when.kind === 'NOT_ADJACENT_TO_OPPONENT';
        const adjacent = await this.adjacencyService.isAdjacent(
          state,
          self.position,
          opp.position,
        );
        return when.kind === 'ADJACENT_TO_OPPONENT' ? adjacent : !adjacent;
      }
      case 'NAMED_ALLIES_ADJACENT': {
        if (!when.allyNames) return false;
        const allies = state.fighters.filter(f => f.ownerId === context.playerId && !f.isDefeated && f.health > 0);
        const [firstName, secondName] = when.allyNames;
        const first = allies.find(f => this.nameMatches(f.name, firstName));
        const second = allies.find(f => this.nameMatches(f.name, secondName));
        return first && second && first.id !== second.id
          ? this.adjacencyService.isAdjacent(state, first.position, second.position)
          : false;
      }
      case 'SHARES_ZONE_WITH_OPPONENT':
      case 'NOT_SHARES_ZONE_WITH_OPPONENT': {
        // мультизонность (C1): пересечение зон клеток (Ms. Marvel
        // «shares no zones with the opposing fighter»)
        const self = conditionFighter();
        const opp = state.fighters.find((f) => f.id === context.opposingFighterId && !f.isDefeated && f.health > 0);
        if (!self || self.isDefeated || self.health <= 0 || !opp) return when.kind === 'NOT_SHARES_ZONE_WITH_OPPONENT';
        const shares = this.adjacencyService.isInSameZone(state, self.position, opp.position);
        return when.kind === 'SHARES_ZONE_WITH_OPPONENT' ? shares : !shares;
      }
      case 'SHARES_ZONE_WITH_ALLY': {
        const fighter = state.fighters.find(f => f.id === context.fighterId);
        const ally = conditionFighter();
        if (!ally || !fighter) return false;
        const shares = this.adjacencyService.isInSameZone(state, fighter.position, ally.position);
        return when.negate ? !shares : shares;
      }
      case 'MOVED_THIS_TURN': {
        // снапшот позиций пишет advanceTurn → metadata.turnStartPositions
        const startPositions = (state.metadata as { turnStartPositions?: Record<string, { x: number; y: number }> })
          .turnStartPositions;
        const fighter = state.fighters.find((f) => f.id === context.fighterId);
        if (!fighter) return false;
        const start = startPositions?.[fighter.id];
        const moved = start != null && (start.x !== fighter.position.x || start.y !== fighter.position.y);
        return when.negate ? !moved : moved;
      }
      case 'OPPONENT_IS_HERO': {
        const opp = state.fighters.find((f) => f.id === context.opposingFighterId && !f.isDefeated && f.health > 0);
        return opp?.type === 'HERO';
      }
      default:
        this.logger.warn(`Unknown when.kind: ${(when as { kind: string }).kind}`);
        return false;
    }
  }

  private evaluateLegacyCondition(
    state: GameState,
    condition: string,
    context: EffectContext,
  ): boolean {
    if (condition === 'low_health' && context.fighterId) {
      const fighter = state.fighters.find((f) => f.id === context.fighterId);
      return fighter ? fighter.health < fighter.maxHealth * 0.5 : false;
    }
    return true;
  }

  private async computeCount(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): Promise<number> {
    const spec = effect.count;
    if (!spec) return 0;
    switch (spec.source) {
      case 'RAGE': {
        const beowulf = playerBeowulf(state, context.playerId);
        return beowulf ? beowulfRage(beowulf) : 0;
      }
      case 'CARDS_IN_HAND':
        return state.handZones[context.playerId]?.cards.length ?? 0;
      case 'OPPONENT_HAND_SIZE': {
        const opponent = this.opponentPlayerId(state, context);
        return opponent ? state.handZones[opponent]?.cards.length ?? 0 : 0;
      }
      case 'LIVING_CLONES':
        return state.fighters.filter(fighter => fighter.ownerId === context.playerId && fighter.heroSlug === 'sun-wukong' &&
          fighter.type === FighterType.MINION && !fighter.isDefeated && fighter.health > 0).length;
      case 'ALLIES_ADJACENT_TO_OPPONENT':
      case 'FRIENDLY_ADJACENT_TO_OPPONENT': {
        const opp = state.fighters.find((f) => f.id === context.opposingFighterId && !f.isDefeated && f.health > 0);
        if (!opp) return 0;
        let count = 0;
        for (const f of state.fighters) {
          if (f.ownerId !== context.playerId || f.isDefeated || f.health <= 0) continue;
          if (spec.source === 'FRIENDLY_ADJACENT_TO_OPPONENT' && f.id === context.fighterId) continue;
          if (await this.adjacencyService.isAdjacent(state, f.position, opp.position)) count++;
        }
        return count;
      }
      case 'NAMED_ALLIES_IN_OPPONENT_ZONE': {
        const opponent = state.fighters.find(fighter => fighter.id === context.opposingFighterId);
        if (!opponent) return 0;
        return state.fighters.filter(fighter => fighter.ownerId === context.playerId && !fighter.isDefeated && fighter.health > 0 &&
          this.nameMatches(fighter.name, spec.namePrefix ?? '') &&
          this.adjacencyService.isInSameZone(state, fighter.position, opponent.position)).length;
      }
      case 'DISCARD_NAME_PREFIX': {
        const prefix = (spec.namePrefix ?? '').toLowerCase();
        if (!prefix) return 0;
        const pile = state.discardPiles[context.playerId] ?? [];
        return pile.filter(
          (c) =>
            c.id !== context.card.id &&
            (c.nameEn ?? c.name ?? '').toLowerCase().startsWith(prefix),
        ).length;
      }
      case 'DAMAGE_DEALT':
        return context.damageDealt ?? 0;
      case 'CAULDRON_INGREDIENTS': return cauldronIngredients(state, context.playerId).size;
      case 'GLAMOUR_DISCARD': return state.metadata.glamours?.[context.playerId]?.discard.length ?? 0;
      case 'PANDORA_REVEALED_MISERIES': return state.metadata.pandoraBoxes?.[context.playerId]?.revealed.length ?? 0;
      case 'TRICKS_IN_OPPONENT_HAND': {
        const opponentId = this.opponentPlayerId(state, context);
        return opponentId ? state.handZones[opponentId]?.cards.filter(isTrick).length ?? 0 : 0;
      }
      case 'HORROR_IN_LINE': return shakespeareLine(state, context.playerId).filter(card => (card.nameEn ?? card.name).toLowerCase() === 'horror').length;
      case 'FRIENDLY_ZONES': return new Set(state.fighters.filter(fighter => fighter.ownerId === context.playerId && !fighter.isDefeated && fighter.health > 0)
        .flatMap(fighter => getCellZones(state.boardState.cells[fighter.position.y]?.[fighter.position.x]))).size;
      case 'OPPONENT_ZONES': {
        const fighter = state.fighters.find(f => f.id === context.opposingFighterId);
        return fighter ? getCellZones(state.boardState.cells[fighter.position.y]?.[fighter.position.x]).length : 0;
      }
      case 'DAMAGE_TAKEN':
        return context.damageTaken ?? 0;
      default:
        return 0;
    }
  }

  // =========================================================================
  // Цели
  // =========================================================================

  private async isFlanked(state: GameState, playerId: string, fighterId: string): Promise<boolean> {
    const enemy = state.fighters.find(fighter => fighter.id === fighterId && fighter.ownerId !== playerId &&
      !fighter.isDefeated && fighter.health > 0 && !isOffBoard(fighter));
    if (!enemy) return false;
    let adjacent = 0;
    for (const fighter of state.fighters) {
      if (fighter.ownerId !== playerId || fighter.isDefeated || fighter.health <= 0 || isOffBoard(fighter)) continue;
      if (await this.adjacencyService.isAdjacent(state, enemy.position, fighter.position)) adjacent++;
      if (adjacent === 2) return true;
    }
    return false;
  }

  private async resolveTargets(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): Promise<string[]> {
    const target = effect.target ?? EffectTarget.SELF;
    const liveTarget = (id?: string): string[] =>
      state.fighters.some((f) => f.id === id && !f.isDefeated && f.health > 0) ? [id!] : [];

    switch (target) {
      case EffectTarget.SELF: {
        if (context.fighterId) return liveTarget(context.fighterId);
        const fighter = state.fighters.find(
          (f) => f.ownerId === context.playerId && !f.isDefeated && f.health > 0,
        );
        return fighter ? [fighter.id] : [];
      }

      case EffectTarget.OPPOSING_FIGHTER:
        return liveTarget(context.opposingFighterId);

      case EffectTarget.OPPONENT_HERO: {
        const ownerId = this.opponentPlayerId(state, context);
        return liveTarget(state.fighters.find(fighter => fighter.ownerId === ownerId &&
          fighter.type === FighterType.HERO && !isOffBoard(fighter))?.id);
      }
      case EffectTarget.OWN_HERO:
        return liveTarget(state.fighters.find(fighter => fighter.ownerId === context.playerId &&
          fighter.type === FighterType.HERO && !isOffBoard(fighter))?.id);
      case EffectTarget.OPPONENT_FIGHTERS_IN_ZONE: {
        const anchor = state.fighters.find(fighter => fighter.ownerId === context.playerId &&
          !fighter.isDefeated && fighter.health > 0 && (effect.zoneFighterName
            ? this.nameMatches(fighter.name, effect.zoneFighterName) : fighter.id === context.fighterId));
        return anchor ? state.fighters.filter(fighter => fighter.ownerId !== context.playerId &&
          !fighter.isDefeated && fighter.health > 0 &&
          this.adjacencyService.isInSameZone(state, anchor.position, fighter.position)).map(fighter => fighter.id) : [];
      }
      case EffectTarget.ATTACKER:
        return liveTarget(context.combat?.attackerFighterId);

      case EffectTarget.DEFENDER:
        return liveTarget(context.combat?.targetFighterId);

      case EffectTarget.FLANKED_ENEMIES: {
        const targets: string[] = [];
        for (const fighter of state.fighters) {
          if (await this.isFlanked(state, context.playerId, fighter.id)) targets.push(fighter.id);
        }
        return targets;
      }

      case EffectTarget.ENEMIES_ON_FOG:
      case EffectTarget.ALL_ENEMIES:
        return state.fighters
          .filter((f) => f.ownerId !== context.playerId && !f.isDefeated && f.health > 0 && !isOffBoard(f) &&
            (target !== EffectTarget.ENEMIES_ON_FOG || hasFog(state.boardState, f.position)))
          .map((f) => f.id);

      case EffectTarget.ALL_ALLIES:
      case EffectTarget.OTHER_ALLIES:
        return state.fighters
          .filter((f) => f.ownerId === context.playerId && !f.isDefeated && f.health > 0 &&
            (target !== EffectTarget.OTHER_ALLIES || f.id !== context.fighterId))
          .map((f) => f.id);

      case EffectTarget.SELF_AND_ADJACENT_ALLIES:
      case EffectTarget.ENEMIES_ADJACENT_TO_SELF:
      case EffectTarget.FIGHTERS_ADJACENT_TO_SELF: {
        const self = effect.fighterName
          ? state.fighters.find((f) => f.ownerId === context.playerId && !f.isDefeated && f.health > 0 &&
              this.nameMatches(f.name, effect.fighterName!))
          : state.fighters.find((f) => f.id === context.fighterId && !f.isDefeated && f.health > 0);
        if (!self) return [];
        const result: string[] = [];
        for (const f of state.fighters) {
          if (f.id === self.id || f.isDefeated || f.health <= 0 ||
              (target === EffectTarget.SELF_AND_ADJACENT_ALLIES && f.ownerId !== context.playerId) ||
              (effect.target === EffectTarget.ENEMIES_ADJACENT_TO_SELF && f.ownerId === context.playerId)) continue;
          if (await this.adjacencyService.isAdjacent(state, self.position, f.position)) {
            result.push(f.id);
          }
        }
        return target === EffectTarget.SELF_AND_ADJACENT_ALLIES && result.length ? [self.id, ...result] : result;
      }

      case EffectTarget.ADJACENT_ENEMY: {
        // несколько кандидатов → при chooseTarget отдаём все цели в TARGET_FIGHTER,
        // иначе первый валидный + warn (MVP)
        // якорь — fighterName, если задан («a fighter adjacent to Daredevil» / «adjacent to Faith»)
        const anchor = effect.fighterName
          ? state.fighters.find(
              (f) =>
                f.ownerId === context.playerId &&
                !f.isDefeated && f.health > 0 &&
                this.nameMatches(f.name, effect.fighterName!),
            )
          : state.fighters.find((f) => f.id === context.fighterId && !f.isDefeated && f.health > 0);
        if (!anchor) return [];
        const candidates: string[] = [];
        for (const f of state.fighters) {
          if (f.ownerId === context.playerId || f.isDefeated || f.health <= 0) continue;
          if (await this.adjacencyService.isAdjacent(state, anchor.position, f.position)) {
            candidates.push(f.id);
          }
        }
        if (effect.chooseTarget) {
          return candidates;
        }
        if (candidates.length > 1) {
          this.logger.warn(
            `ADJACENT_ENEMY: ${candidates.length} кандидатов, выбран первый (MVP)`,
            { effectId: effect.id },
          );
        }
        return candidates.slice(0, 1);
      }

      case EffectTarget.NAMED_FIGHTER: {
        const name = effect.fighterName ?? '';
        return state.fighters
          .filter(
            (f) =>
              f.ownerId === context.playerId &&
              !f.isDefeated &&
              f.health > 0 &&
              this.nameMatches(f.name, name),
          )
          .map((f) => f.id);
      }

      case EffectTarget.OTHERS_IN_FIGHTER_ZONE: {
        const source = state.fighters.find(fighter => fighter.id === context.fighterId);
        return source ? state.fighters.filter(fighter => fighter.id !== source.id && !fighter.isDefeated && fighter.health > 0 &&
          this.adjacencyService.isInSameZone(state, source.position, fighter.position)).map(fighter => fighter.id) : [];
      }
      case EffectTarget.EACH_OWN_FIGHTER: {
        return state.fighters
          .filter((f) => f.ownerId === context.playerId && !f.isDefeated && f.health > 0)
          .map((f) => f.id);
      }

      // Command the Storms (GD-022): ВСЕ живые бойцы, обе стороны
      case EffectTarget.ANY_FIGHTER:
      case EffectTarget.EACH_FIGHTER: {
        return state.fighters
          .filter((f) => !f.isDefeated && f.health > 0 && !isOffBoard(f))
          .map((f) => f.id);
      }

      // Skirmish (GD-023): живые участники текущего боя
      case EffectTarget.COMBAT_FIGHTER: {
        if (!context.combat) return [];
        return [context.combat.attackerFighterId, context.combat.targetFighterId]
          .filter((id) => state.fighters.some((f) => f.id === id && !f.isDefeated && f.health > 0));
      }

      case EffectTarget.OPPONENT_PLAYER: {
        const opp = this.opponentPlayerId(state, context);
        return opp ? [opp] : [];
      }

      default:
        return [];
    }
  }

  /** «Harpy 2» матчит «Harpy»; «Harpies» матчит «Harpy» (мн. число); регистронезависимо */
  private nameMatches(fighterName: string, effectName: string): boolean {
    return fighterNameMatches(fighterName, effectName);
  }

  /**
   * Живые бойцы в зоне бойца с именем fighterName (пересечение зон клеток).
   * Якорь-боец ищется по имени независимо от isDefeated — «Medusa's zone»
   * остаётся определённой, пока Медуза стоит на доске. Нет якоря → пусто.
   */
  private fightersInZoneOf(state: GameState, fighterName: string): string[] {
    const anchor = state.fighters.find((f) => this.nameMatches(f.name, fighterName));
    if (!anchor) return [];
    return state.fighters
      .filter((f) => !f.isDefeated && f.health > 0)
      .filter((f) => this.adjacencyService.isInSameZone(state, anchor.position, f.position))
      .map((f) => f.id);
  }

  private opponentPlayerId(state: GameState, context: EffectContext): string | null {
    if (context.combat) {
      return context.playerId === context.combat.attackerPlayerId
        ? context.combat.defenderPlayerId
        : context.combat.attackerPlayerId;
    }
    const other = state.players.find((p) => p.userId !== context.playerId && p.isAlive);
    return other?.userId ?? null;
  }

  // =========================================================================
  // Хелперы изменения состояния (иммутабельно, seq НЕ трогаем)
  // =========================================================================

  /** N случайных сбросов; пустая рука — не ошибка (сколько есть) */
  private async discardRandomCards(
    state: GameState,
    playerId: string,
    count: number,
    causedBy?: string,
  ): Promise<GameState> {
    let next = state;
    for (let i = 0; i < count; i++) {
      if ((next.handZones[playerId]?.cards.length ?? 0) === 0) break;
      const { gameState } = await this.deckManagement.discardRandomCard(next, playerId, causedBy);
      next = gameState;
    }
    return next;
  }

  private applyHeal(state: GameState, fighterId: string, amount: number): GameState {
    return {
      ...state,
      fighters: state.fighters.map((f) =>
        f.id === fighterId ? { ...f, health: Math.min(f.maxHealth, f.health + amount) } : f,
      ),
    };
  }

  /** Primeval guardian: сброс верха колоды ОППОНЕНТА, += его boostValue к карте оппонента */
  private applyOpponentDeckTopBoost(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): ApplyOutcome {
    const oppId = this.opponentPlayerId(state, context);
    if (!oppId) {
      return {
        state,
        result: { success: false, effectId: effect.id, targetIds: [], message: 'Оппонент не найден' },
      };
    }
    const deck = state.decks[oppId];
    const top = deck?.drawPile[0];
    if (!top) {
      return {
        state,
        result: { success: true, effectId: effect.id, targetIds: [oppId], valueApplied: 0, message: 'Колода оппонента пуста' },
      };
    }
    const boost = top.boostValue ?? 0;
    const hasOpposingCard = context.combat
      ? (context.playerId === context.combat.attackerPlayerId
          ? Boolean(context.combat.defenseCardId)
          : Boolean(context.combat.attackCardId))
      : false;
    let next: GameState = {
      ...state,
      decks: {
        ...state.decks,
        [oppId]: {
          ...deck,
          drawPile: deck.drawPile.slice(1),
          topCard: deck.drawPile[1],
        },
      },
      discardPiles: {
        ...state.discardPiles,
        [oppId]: [...(state.discardPiles[oppId] ?? []), top],
      },
    };
    if (playerUsesCauldron(next, oppId)) {
      next = addToCauldron({ ...next, discardPiles: state.discardPiles }, oppId, top);
    }
    return {
      state: next,
      result: {
        success: true,
        effectId: effect.id,
        targetIds: [oppId],
        valueApplied: hasOpposingCard ? boost : 0,
        message: `Оппонент сбросил «${top.name}» (BOOST +${boost} к его карте)`,
      },
      ...(hasOpposingCard ? { opposingValue: { value: boost, locked: false } } : {}),
    };
  }

  /** BLIND BOOST: сброс верха СВОЕЙ колоды, += его boostValue */
  private applyDeckTopBoost(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): ApplyOutcome {
    const deck = state.decks[context.playerId];
    const top = deck?.drawPile[0];
    if (!top) {
      return {
        state,
        result: { success: false, effectId: effect.id, targetIds: [], message: 'Колода пуста — BOOST невозможен' },
      };
    }
    const boost = top.boostValue ?? 0;
    const next: GameState = {
      ...state,
      decks: {
        ...state.decks,
        [context.playerId]: {
          ...deck,
          drawPile: deck.drawPile.slice(1),
          topCard: deck.drawPile[1],
        },
      },
      discardPiles: {
        ...state.discardPiles,
        [context.playerId]: [...(state.discardPiles[context.playerId] ?? []), top],
      },
    };
    const info = next.metadata.combatInfo;
    const playerId = context.playerId;
    let withSpent = info ? { ...next, metadata: { ...next.metadata, combatInfo: { ...info,
      spentBoostCardIds: { ...info.spentBoostCardIds, [playerId]: [...(info.spentBoostCardIds?.[playerId] ?? []), top.id] },
    } } } : next;
    if (playerUsesCauldron(withSpent, playerId)) {
      withSpent = addToCauldron({ ...withSpent, discardPiles: state.discardPiles }, playerId, top);
    }
    return {
      state: withSpent,
      result: {
        success: true,
        effectId: effect.id,
        targetIds: [context.playerId],
        valueApplied: boost,
        message: `BLIND BOOST: «${top.name}» (+${boost})`,
      },
      valueDelta: boost,
    };
  }

  /** «Your opponent discards 1 random card. Add its BOOST value…» */
  private async applyOpponentRandomBoost(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): Promise<ApplyOutcome> {
    const opponentId = this.opponentPlayerId(state, context);
    const hand = opponentId ? state.handZones[opponentId] : undefined;
    if (!opponentId || !hand || hand.cards.length === 0) {
      return {
        state,
        result: { success: false, effectId: effect.id, targetIds: [], message: 'У оппонента нет карт' },
      };
    }
    const { gameState, discardedCard: card } = await this.deckManagement.discardRandomCard(
      state, opponentId, context.playerId,
    );
    const boost = card.boostValue ?? 0;
    return {
      state: gameState,
      result: {
        success: true,
        effectId: effect.id,
        targetIds: [opponentId],
        valueApplied: boost,
        message: `Оппонент сбросил «${card.name}» (+${boost})`,
      },
      valueDelta: boost,
    };
  }

  private openHandChoice(state: GameState, effect: CardEffect, context: EffectContext): ApplyOutcome {
    const replacingDefense = effect.cardChoice === 'REPLACE_OPPOSING_DEFENSE';
    const replacingOwn = effect.cardChoice === 'REPLACE_OWN_ATTACK';
    const replacing = effect.cardChoice === 'REPLACE_ATTACK' || replacingOwn || replacingDefense;
    const ownerId = replacingDefense ? context.combat?.defenderPlayerId
      : replacing ? context.combat?.attackerPlayerId : context.playerId;
    const unavailable: ApplyOutcome = { state, result: { success: false, effectId: effect.id, targetIds: [], message: NO_VALID_TARGETS_MESSAGE } };
    if (!ownerId) return unavailable;
    let next = state;
    if (replacing && !replacingOwn) {
      const original = state.discardPiles[ownerId]?.find(card => card.id ===
        (replacingDefense ? context.combat?.defenseCardId : context.combat?.attackCardId));
      if (!original) return unavailable;
      next = this.applyReturnToHand(state, effect, { ...context, playerId: ownerId, card: original }).state;
    }
    const revealed = next.handZones[ownerId]?.cards ?? [];
    const fighterId = replacingDefense ? context.combat?.targetFighterId : context.combat?.attackerFighterId;
    const fighter = replacing ? state.fighters.find(item => item.id === fighterId) : undefined;
    const selectable = replacing ? revealed.filter(card => fighter &&
      (!replacingOwn || !state.metadata.combatInfo?.replacedOwnAttackIds?.includes(card.id)) &&
      [replacingDefense ? CardType.DEFENSE : CardType.ATTACK, CardType.VERSATILE, CardType.UNIVERSAL].includes(card.cardType) &&
      (!card.bannerName || /^any$/i.test(card.bannerName) || bannerAllows(card.bannerName, fighter))) : revealed;
    const count = Math.min(selectable.length, effect.value ?? 1);
    if (!count) return unavailable;
    const queue = next.metadata.pendingEffects ?? [];
    const pending: PendingEffect = {
      id: `${effect.id}-p${queue.length}`, type: 'REVEALED_CARD_CHOICE', cardChoice: effect.cardChoice,
      playerId: context.playerId, cardOwnerId: ownerId, value: count, revealedCards: revealed,
      ...(replacing && { selectableCardIds: selectable.map(card => card.id) }), optional: effect.optional, text: effect.text,
    };
    return {
      state: { ...next, metadata: { ...next.metadata, pendingEffects: [...queue, pending] } },
      result: { success: true, effectId: effect.id, targetIds: [ownerId] },
    };
  }

  rebuildAttackReveal(state: GameState, attack: Card, defense: Card | null, combat: CombatContext): GameState {
    const active = state.metadata.combatEffectContinuation;
    if (!active || active.stage !== 'ON_REVEAL') return state;
    const revealed = this.createCombatQueue(state, 'ON_REVEAL', attack, defense, combat);
    return { ...state, metadata: { ...state.metadata, combatEffectContinuation: {
      ...active, finalAttack: combat.attackValue,
      remaining: [...active.remaining.filter(item => !item.isAttacker), ...revealed.remaining.filter(item => item.isAttacker)],
    } } };
  }

  rebuildDefenseReveal(state: GameState, attack: Card, defense: Card, combat: CombatContext): GameState {
    const active = state.metadata.combatEffectContinuation;
    if (!active || active.stage !== 'ON_REVEAL') return state;
    const revealed = this.createCombatQueue(state, 'ON_REVEAL', attack, defense, combat);
    return { ...state, metadata: { ...state.metadata, combatEffectContinuation: {
      ...active, finalDefense: combat.defenseValue, defenderCardCancelled: false, defenseValueLocked: false,
      remaining: [...revealed.remaining.filter(item => !item.isAttacker), ...active.remaining.filter(item => item.isAttacker)],
    } } };
  }

  /** Return matching discard cards to hand; the hand limit applies at turn end. */
  private applyReturnToHand(
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
  ): ApplyOutcome {
    const playerId = context.playerId;
    const pile = state.discardPiles[playerId] ?? [];
    const prefix = effect.returnOtherCardsWithPrefix?.toLowerCase();
    const returned = pile.filter(card => prefix
      ? card.id !== context.card.id && (card.nameEn ?? card.name).toLowerCase().startsWith(prefix)
      : card.id === context.card.id);
    const hand = state.handZones[playerId];
    if (returned.length === 0 || !hand) {
      return {
        state,
        result: { success: false, effectId: effect.id, targetIds: [],
          message: prefix ? 'Подходящих карт в сбросе нет' : 'Карта не в сбросе' },
      };
    }
    const returnedIds = new Set(returned.map(card => card.id));
    const next: GameState = {
      ...state,
      discardPiles: {
        ...state.discardPiles,
        [playerId]: pile.filter(card => !returnedIds.has(card.id)),
      },
      handZones: {
        ...state.handZones,
        [playerId]: {
          ...hand,
          cards: [...hand.cards, ...returned.map(card => ({ ...card, isVisible: true }))],
        },
      },
    };
    return {
      state: next,
      result: {
        success: true,
        effectId: effect.id,
        targetIds: [playerId],
        message: prefix ? `В руку из сброса: ${returned.map(card => card.name).join(', ')}`
          : `«${returned[0].name}» возвращена в руку`,
      },
    };
  }

  /** Контекст стороны боя: бойцы/игроки по ролям */
  private combatSideContext(
    card: Card | null,
    combat: CombatContext,
    role: 'attacker' | 'defender',
  ): EffectContext {
    return {
      playerId: role === 'attacker' ? combat.attackerPlayerId : combat.defenderPlayerId,
      card: card as Card,
      fighterId: role === 'attacker' ? combat.attackerFighterId : combat.targetFighterId,
      opposingFighterId: role === 'attacker' ? combat.targetFighterId : combat.attackerFighterId,
      combat,
    };
  }
}
