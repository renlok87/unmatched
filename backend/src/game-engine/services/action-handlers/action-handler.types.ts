import type { Logger } from '@nestjs/common';
import type { MetricsService } from '../../../metrics/metrics.service';
import type {
  GameState,
  HandCard,
  Card,
  LastMovement,
  LastMovementMove,
  LastEffect,
} from '../../models';
import { FighterType } from '../../models';
import {
  HeroAbilityRegistry,
  ValueModifierType,
  type ValueModifier,
  type AfterCombatContext,
} from '../../abilities/hero-ability-registry';
import type {
  CardEffectExecutorService,
  EffectResult,
} from '../../effects/card-effect-executor.service';
import type { GameRulesValidator } from '../../validators/game-rules.validator';
import type { CombatResolverService } from '../../engine/combat-resolver.service';
import type { MovementService } from '../../engine/movement.service';
import type { ValueModifierService } from '../../engine/value-modifier.service';
import type { AdjacencyService } from '../../engine/adjacency.service';
import type { DeckManagementService } from '../deck-management.service';
import { isInvisibleMan } from '../../engine/invisible-man';
import { finishPlayedTrick } from '../../engine/loki';
import { abilityConfigOfPlayer } from '../../abilities/ability-rules';
import type { ResolveCombatDto } from '../../../games/dto/gameplay.dto';

/**
 * SEL-01 / NET-2: следующий шаг многошагового выбора (CHOOSE_SPACE stage 2,
 * остаток CHOOSE_ONE при chooseCount > 1) — НОВЫЙ вопрос с новым id `<корень>#<n>`, n ≥ 2.
 */
export function nextChoiceStepId(id: string): string {
  const match = /^(.*)#(\d+)$/.exec(id);
  return match ? `${match[1]}#${Number(match[2]) + 1}` : `${id}#2`;
}

/**
 * SEL-01: необязательный expectedSequenceNumber ответа на выбор.
 */
export function staleChoiceAnswer(expected: number | null | undefined, state: GameState): ActionResult | null {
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
  readonly code?: string;
  readonly metadata?: {
    readonly action: string;
    readonly performedAt: Date;
    readonly performedBy: string;
    readonly sequenceNumber: number;
    readonly effectText?: string;
    readonly appliedEffects?: readonly EffectResult[];
    readonly manualEffects?: readonly string[];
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
  readonly systemInitiator?: boolean;
  readonly now?: Date;
}

/** The action's clock (ActionContext.now, else the wall clock). */
export function actionNow(context: ActionContext): Date {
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

export function withLastMovement(state: GameState, trail: Omit<LastMovement, 'seq'>): GameState {
  return {
    ...state,
    metadata: { ...state.metadata, lastMovement: { seq: state.sequenceNumber, ...trail } },
  };
}

export function withLastEffect(
  state: GameState,
  prev: GameState,
  record: Omit<LastEffect, 'n' | 'seq'>,
): GameState {
  return {
    ...state,
    metadata: {
      ...state.metadata,
      lastEffect: { n: (prev.metadata.lastEffect?.n ?? 0) + 1, seq: state.sequenceNumber, ...record },
    },
  };
}

export function findHandCard(state: GameState, userId: string, cardId: string): HandCard | undefined {
  return state.handZones[userId]?.cards.find(
    (c) => c.id === cardId || c.cardId === cardId,
  );
}

export function sumAddModifiers(modifiers: readonly ValueModifier[]): number {
  return modifiers.reduce(
    (sum, m) => (m.type === ValueModifierType.ADD ? sum + m.value : sum),
    0,
  );
}

export function findCardAnywhere(state: GameState, cardId: string): Card | null {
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

export function getMaxHandSize(state: GameState, playerId: string): number {
  return abilityConfigOfPlayer(state, playerId)?.maxHandSize ?? 7;
}

export function nextActionCount(state: GameState): number | undefined {
  const tracksActions = state.fighters.some(fighter => fighter.ownerId === state.currentTurnPlayerId &&
    fighter.type === FighterType.HERO && ((fighter.heroSlug ?? fighter.heroId) === 'bloody-mary' || isInvisibleMan(fighter)));
  return tracksActions ? (state.metadata.actionsTakenThisTurn ?? 0) + 1 : undefined;
}

export function abilityBoostAllowed(
  abilityRegistry: HeroAbilityRegistry,
  fighter: { heroSlug?: string; heroId: string; type?: string } | undefined,
): boolean {
  if (!fighter) return false;
  const slug = fighter.heroSlug ?? fighter.heroId;
  const handler = abilityRegistry.getAny(slug) as
    | { allowsAttackBoost?: boolean; heroId?: string }
    | undefined;
  if (!handler?.allowsAttackBoost) return false;
  if (fighter.type !== undefined && fighter.type !== 'HERO') return false;
  return handler.heroId === slug;
}

/** Finalize the discard of an in-play card previously recorded in the pile. */
export function finishPlayedCardDiscard(state: GameState, userId: string, cardId: string): GameState {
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

export interface ActionExecutorDeps {
  readonly logger: Logger;
  readonly rulesValidator: GameRulesValidator;
  readonly combatResolver: CombatResolverService;
  readonly movementService: MovementService;
  readonly valueModifier: ValueModifierService;
  readonly adjacencyService: AdjacencyService;
  readonly metrics: MetricsService;
  readonly deckManagement: DeckManagementService;
  readonly cardEffectExecutor: CardEffectExecutorService;
  readonly abilityRegistry: HeroAbilityRegistry;
  readonly resolveCombat: (dto: ResolveCombatDto, context: ActionContext) => Promise<ActionResult>;
}

export interface TurnLifecyclePort {
  advanceTurn(state: GameState, userId: string, incrementSeq?: boolean, endEffectsApplied?: boolean): Promise<GameState>;
  consumeAction(state: GameState, userId: string): Promise<GameState>;
  drainAfterChoice(resolvedChoice: GameState, context: ActionContext): Promise<GameState>;
  resolveCompletedLines(state: GameState): Promise<GameState>;
  applyMoveReactions(stateBefore: GameState, stateAfter: GameState, trails?: LastMovementMove[]): Promise<GameState>;
  applyBoostedCard(state: GameState, card: Card, playerId: string): Promise<GameState>;
  triggerHeroAfterScheme(state: GameState, playerId: string): Promise<GameState>;
  triggerHeroAfterCombat(state: GameState, ctx: AfterCombatContext): Promise<GameState>;
  triggerHeroAfterDefense(state: GameState, ctx: AfterCombatContext): Promise<GameState>;
  checkAndApplyGameOver(state: GameState): GameState;
}
