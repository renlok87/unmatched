import type { Logger } from '@nestjs/common';
import type { MetricsService } from '../../../metrics/metrics.service';
import type {
  GameState,
  Card,
  CombatContext,
  EffectContext,
  CombatEffectContinuation,
  PendingEffect,
} from '../../models';
import { CardType } from '../../models';
import { CardEffect, EffectType } from '../../models/card.model';
import type { ValueModifierService } from '../../engine/value-modifier.service';
import type { AdjacencyService } from '../../engine/adjacency.service';
import type { DeckManagementService } from '../../services/deck-management.service';
import type { HeroAbilityRegistry } from '../../abilities/hero-ability-registry';
import { fighterNameMatches } from '../fighter-name';
import { NO_VALID_TARGETS_MESSAGE, withSkippedEffect } from '../pending-targets';
import type { EffectSource } from '../combat-effect-log';
import { bannerAllows } from '../../validators/game-rules.validator';
import { isOffBoard } from '../../engine/invisible-man';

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
export interface ApplyOutcome {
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

export interface EffectExecutorDeps {
  readonly logger: Logger;
  readonly valueModifierService: ValueModifierService;
  readonly metrics: MetricsService;
  readonly adjacencyService: AdjacencyService;
  readonly deckManagement: DeckManagementService;
  readonly abilityRegistry?: HeroAbilityRegistry;
}

export interface EffectRunContext {
  readonly deps: EffectExecutorDeps;
  readonly state: GameState;
  readonly effect: CardEffect;
  readonly context: EffectContext;
  readonly value: number;
  readonly ok: (partial: Partial<EffectResult> & { targetIds?: readonly string[] }) => EffectResult;
  readonly noTargets: () => ApplyOutcome;
  readonly applySubEffect: (state: GameState, effect: CardEffect, context: EffectContext) => Promise<ApplyOutcome>;
  readonly applySubEffectPruned: (state: GameState, effect: CardEffect, context: EffectContext) => Promise<ApplyOutcome>;
}

export function createOutcomeHelpers(
  state: GameState,
  effect: CardEffect,
  context: EffectContext,
): {
  ok: (partial: Partial<EffectResult> & { targetIds?: readonly string[] }) => EffectResult;
  noTargets: () => ApplyOutcome;
} {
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
  const noTargets = (): ApplyOutcome => ({
    state: withSkippedEffect(state, {
      playerId: context.playerId,
      effectId: effect.id,
      kind: effect.type,
      text: effect.text,
    }),
    result: { success: false, effectId: effect.id, targetIds: [], message: NO_VALID_TARGETS_MESSAGE },
  });
  return { ok, noTargets };
}

export function opponentPlayerId(state: GameState, context: EffectContext): string | null {
  if (context.combat) {
    return context.playerId === context.combat.attackerPlayerId
      ? context.combat.defenderPlayerId
      : context.combat.attackerPlayerId;
  }
  const other = state.players.find((p) => p.userId !== context.playerId && p.isAlive);
  return other?.userId ?? null;
}

export function applyHeal(state: GameState, fighterId: string, amount: number): GameState {
  return {
    ...state,
    fighters: state.fighters.map((f) =>
      f.id === fighterId ? { ...f, health: Math.min(f.maxHealth, f.health + amount) } : f,
    ),
  };
}

/**
 * Живые бойцы в зоне бойца с именем fighterName (пересечение зон клеток).
 * Якорь-боец ищется по имени независимо от isDefeated — «Medusa's zone»
 * остаётся определённой, пока Медуза стоит на доске. Нет якоря → пусто.
 */
export function fightersInZoneOf(
  state: GameState,
  fighterName: string,
  adjacencyService: AdjacencyService,
): string[] {
  const anchor = state.fighters.find((f) => fighterNameMatches(f.name, fighterName));
  if (!anchor) return [];
  return state.fighters
    .filter((f) => !f.isDefeated && f.health > 0)
    .filter((f) => adjacencyService.isInSameZone(state, anchor.position, f.position))
    .map((f) => f.id);
}

export async function isFlanked(
  state: GameState,
  playerId: string,
  fighterId: string,
  adjacencyService: AdjacencyService,
): Promise<boolean> {
  const enemy = state.fighters.find(fighter => fighter.id === fighterId && fighter.ownerId !== playerId &&
    !fighter.isDefeated && fighter.health > 0 && !isOffBoard(fighter));
  if (!enemy) return false;
  let adjacent = 0;
  for (const fighter of state.fighters) {
    if (fighter.ownerId !== playerId || fighter.isDefeated || fighter.health <= 0 || isOffBoard(fighter)) continue;
    if (await adjacencyService.isAdjacent(state, enemy.position, fighter.position)) adjacent++;
    if (adjacent === 2) return true;
  }
  return false;
}

/** N случайных сбросов; пустая рука — не ошибка (сколько есть) */
export async function discardRandomCards(
  state: GameState,
  playerId: string,
  count: number,
  deckManagement: DeckManagementService,
  causedBy?: string,
): Promise<GameState> {
  let next = state;
  for (let i = 0; i < count; i++) {
    if ((next.handZones[playerId]?.cards.length ?? 0) === 0) break;
    const { gameState } = await deckManagement.discardRandomCard(next, playerId, causedBy);
    next = gameState;
  }
  return next;
}

/** Return matching discard cards to hand; the hand limit applies at turn end. */
export function applyReturnToHand(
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
      state: withSkippedEffect(state, {
        playerId: context.playerId,
        effectId: effect.id,
        kind: effect.type,
        text: effect.text,
      }),
      result: {
        success: false,
        effectId: effect.id,
        targetIds: [],
        message: NO_VALID_TARGETS_MESSAGE,
      },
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

export function openHandChoice(state: GameState, effect: CardEffect, context: EffectContext): ApplyOutcome {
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
    next = applyReturnToHand(state, effect, { ...context, playerId: ownerId, card: original }).state;
  }
  const excludePlayedCard =
    effect.cardChoice === 'STACK_FROM_HAND' || effect.cardChoice === 'BOTTOM_AND_DRAW';
  const handCards = next.handZones[ownerId]?.cards ?? [];
  const revealed = excludePlayedCard
    ? handCards.filter(card => card.id !== context.card?.id)
    : handCards;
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
