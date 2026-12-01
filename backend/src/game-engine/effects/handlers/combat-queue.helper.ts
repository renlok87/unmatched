import type {
  GameState,
  Card,
  CombatContext,
  EffectContext,
  CombatEffectContinuation,
} from '../../models';
import { FighterType, GamePhase } from '../../models';
import { applyTerminalState } from '../../engine/terminal-state';
import { CardEffect, EffectTiming, EffectType } from '../../models/card.model';
import { isCardUncancellable } from '../../abilities/ability-rules';
import {
  type ApplyOutcome,
  type CombatStageResumeResult,
  type EffectExecutorDeps,
  type EffectResult,
} from './effect-handler.types';
import { passesWhen } from './effect-conditions.helper';

/** Контекст стороны боя: бойцы/игроки по ролям */
export function combatSideContext(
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

export function createCombatQueue(
  state: GameState,
  stage: CombatEffectContinuation['stage'],
  attackerCard: Card | null,
  defenderCard: Card | null,
  combat: CombatContext,
  cancelled = { attacker: false, defender: false },
  outcome?: { attackerWon: boolean; attackerDamage: number; defenderDamage: number; matchedCombatValues?: boolean },
): CombatEffectContinuation {
  const remaining: CombatEffectContinuation['remaining'][number][] = [];
  for (const role of ['defender', 'attacker'] as const) {
    const card = role === 'attacker' ? attackerCard : defenderCard;
    if (!card) continue;
    const isAttacker = role === 'attacker';
    const opposingCard = isAttacker ? defenderCard : attackerCard;
    const opposingFighterId = isAttacker ? combat.targetFighterId : combat.attackerFighterId;
    const effects = (card.effects ?? []).filter(e => e.timing === stage);
    const attacker = state.fighters.find(fighter => fighter.id === combat.attackerFighterId);
    if (isAttacker && attacker?.type === FighterType.HERO && attacker.heroSlug === 'dr-jill-trent' &&
        (stage === 'DURING_COMBAT' || stage === 'AFTER_COMBAT')) {
      const timing = stage === 'DURING_COMBAT' ? EffectTiming.DURING_COMBAT : EffectTiming.AFTER_COMBAT;
      effects.push({
        id: `${card.id}:gadget:${stage}`, type: EffectType.JILL_GADGET, timing,
        gadgetOperation: stage === 'DURING_COMBAT' ? 'BOOST' : 'HEAL', uncancellable: true,
      });
    }
    const context: EffectContext = {
      ...combatSideContext(card, combat, role),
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
  return {
    stage, remaining, attackerCardCancelled: cancelled.attacker,
    defenderCardCancelled: cancelled.defender, finalAttack: combat.attackValue,
    finalDefense: combat.defenseValue, preventDamageToAttacker: false, preventDamageToDefender: false,
  };
}

export function updateCombatProgress(
  queue: CombatEffectContinuation,
  outcome: ApplyOutcome,
  isAttacker: boolean,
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

export async function runCombatQueue(
  state: GameState,
  queue: CombatEffectContinuation,
  deps: EffectExecutorDeps,
  applyOneEffect: (
    state: GameState,
    effect: CardEffect,
    context: EffectContext,
    fromPendingId?: string,
  ) => Promise<ApplyOutcome>,
): Promise<CombatStageResumeResult> {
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
      ? {
          ...savedContext, combat: { ...savedContext.combat, targetFighterId },
          ...(isAttacker ? { opposingFighterId: targetFighterId } : { fighterId: targetFighterId }),
        }
      : savedContext;
    const context = {
      ...sideContext,
      currentCardValue: isAttacker ? progress.finalAttack : progress.finalDefense,
      currentOpposingValue: isAttacker ? progress.finalDefense : progress.finalAttack,
    };
    if ((isAttacker ? progress.attackerCardCancelled : progress.defenderCardCancelled) &&
        !effect.uncancellable) continue;
    if (!(await passesWhen(currentState, effect, context, deps))) continue;
    const pendingBefore = currentState.metadata.pendingEffects?.length ?? 0;
    const outcome = await applyOneEffect(currentState, effect, context);
    currentState = applyTerminalState(outcome.state);
    appliedEffects.push(outcome.result);
    if (outcome.manual) manualEffects.push(outcome.manual);
    progress = { ...updateCombatProgress(progress, outcome, isAttacker), remaining: progress.remaining };
    if (currentState.phase !== GamePhase.GAME_OVER &&
        (currentState.metadata.pendingEffects?.length ?? 0) > pendingBefore) {
      progress = { ...progress, remaining: queue.remaining.slice(index + 1) };
      currentState = {
        ...currentState,
        metadata: { ...currentState.metadata, combatEffectContinuation: progress },
      };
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

export function rebuildAttackRevealState(
  state: GameState,
  attack: Card,
  defense: Card | null,
  combat: CombatContext,
): GameState {
  const active = state.metadata.combatEffectContinuation;
  if (!active || active.stage !== 'ON_REVEAL') return state;
  const revealed = createCombatQueue(state, 'ON_REVEAL', attack, defense, combat);
  return {
    ...state,
    metadata: {
      ...state.metadata,
      combatEffectContinuation: {
        ...active,
        finalAttack: combat.attackValue,
        remaining: [...active.remaining.filter(item => !item.isAttacker), ...revealed.remaining.filter(item => item.isAttacker)],
      },
    },
  };
}

export function rebuildDefenseRevealState(
  state: GameState,
  attack: Card,
  defense: Card,
  combat: CombatContext,
): GameState {
  const active = state.metadata.combatEffectContinuation;
  if (!active || active.stage !== 'ON_REVEAL') return state;
  const revealed = createCombatQueue(state, 'ON_REVEAL', attack, defense, combat);
  return {
    ...state,
    metadata: {
      ...state.metadata,
      combatEffectContinuation: {
        ...active,
        finalDefense: combat.defenseValue,
        defenderCardCancelled: false,
        defenseValueLocked: false,
        remaining: [...revealed.remaining.filter(item => !item.isAttacker), ...active.remaining.filter(item => item.isAttacker)],
      },
    },
  };
}
