import type { GameState, PendingEffect } from '../../models';
import { EffectType } from '../../models/card.model';
import { numberCardOptions } from '../card-value-choice';
import { addToCauldron, playerUsesCauldron } from '../../engine/sisters';
import {
  type ApplyOutcome,
  type EffectRunContext,
  opponentPlayerId,
} from './effect-handler.types';
import { computeCount, resolveTargets } from './effect-conditions.helper';

export async function handleCombatModifierEffect(ctx: EffectRunContext): Promise<ApplyOutcome | null> {
  const { state, effect, context, value, ok, noTargets, deps, applySubEffect } = ctx;

  switch (effect.type) {
    case EffectType.SET_VALUE: {
      const replacement = effect.opposingPrintedMultiplier !== undefined
        ? (context.opposingPrintedValue ?? 0) * effect.opposingPrintedMultiplier
        : effect.opposingCardValue === 'printed' ? context.opposingPrintedValue ?? 0 : value;
      return { state, result: ok({ valueApplied: replacement }), setValue: replacement };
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
      const pending: PendingEffect = {
        id: `${effect.id}-p${queue.length}`, playerId: context.playerId,
        type: 'DISCARD_CARDS', optional: true, discardForValue: true, value: hand.length, text: effect.text,
        discardValuePerCard: value || 1,
        ...(effect.discardBanner && { selectableCardIds: hand.map(card => card.id) }),
      };
      return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
    }

    case EffectType.FIX_TURN_CARD_VALUE:
      return {
        state: {
          ...state,
          metadata: {
            ...state.metadata,
            fixedTurnCardValue: { playerId: context.playerId, value },
          },
        },
        result: ok({ valueApplied: value }),
      };

    case EffectType.VALUE_PER_COUNT: {
      const count = await computeCount(state, effect, context, deps);
      const per = effect.count?.per ?? 1;
      const delta = count * per;
      return {
        state,
        result: ok({ valueApplied: delta, message: `+${per}×${count}` }),
        valueDelta: delta,
      };
    }

    case EffectType.BOOST: {
      if (effect.boostSource === 'SELF_DECK_TOP') {
        return applyDeckTopBoost(state, effect, context);
      }
      if (effect.boostSource === 'OPPONENT_DECK_TOP') {
        return applyOpponentDeckTopBoost(state, effect, context);
      }
      if (effect.boostSource === 'OPPONENT_RANDOM_HAND') {
        return applyOpponentRandomBoost(state, effect, context, deps);
      }
      if (!context.combat) {
        return { state, result: ok({ message: 'BOOST вне боя не поддерживается' }) };
      }
      const boostsOpponent = effect.boostSource === 'OPPONENT_CHOICE_HAND';
      const playerId = boostsOpponent ? opponentPlayerId(state, context) : context.playerId;
      const hasOpposingCard = context.playerId === context.combat.attackerPlayerId
        ? context.combat.defenseCardId : context.combat.attackCardId;
      if (!playerId || (boostsOpponent && !hasOpposingCard)) return noTargets();
      const hand = state.handZones[playerId]?.cards ?? [];
      if (hand.length === 0) {
        return { state, result: ok({ message: 'Рука пуста — BOOST недоступен' }) };
      }
      const pending: PendingEffect = {
        id: `${effect.id}-boost-${state.sequenceNumber}`,
        type: 'BOOST_CHOICE',
        playerId,
        ...(effect.rageCost && { rageCost: effect.rageCost }),
        optional: true,
        text: effect.text ?? 'Можете УСИЛИТЬ эту атаку',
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
      if (context.opposingCardUncancellable) {
        return { state, result: ok({ message: 'Эффекты карты противника нельзя отменить' }) };
      }
      return {
        state,
        result: ok({ message: 'Эффекты карты противника отменены' }),
        cancelOpposingCard: true,
      };

    case EffectType.PREVENT_DAMAGE:
      return { state, result: ok({ message: 'Урон предотвращён' }), preventDamage: true };
    case EffectType.LIMIT_COMBAT_DAMAGE:
      return { state, result: ok({ valueApplied: value }), defenderDamageLimit: value };
    case EffectType.REFLECT_COMBAT_DAMAGE:
      return { state, result: ok({ message: 'Боевой урон отражён' }), reflectDamage: true };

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

    case EffectType.DAMAGE_GUARD: {
      const targets = await resolveTargets(state, effect, context, deps);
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
      const opponentId = opponentPlayerId(state, context);
      const other = opponentId ? state.decks[opponentId]?.drawPile[0] : undefined;
      const result = own && (!other || (own.boostValue ?? 0) > (other.boostValue ?? 0))
        ? await applySubEffect(state, { ...effect, type: EffectType.DAMAGE }, context)
        : { state, result: ok({ valueApplied: 0 }) };
      return {
        ...result,
        result: {
          ...result.result,
          message: [own, other].filter(Boolean)
            .map(card => `«${card!.name}» (${card!.boostValue ?? 0})`).join(' — '),
        },
      };
    }

    case EffectType.TURN_ATTACK_BONUS: {
      const targets = await resolveTargets(state, effect, context, deps);
      if (targets.length === 0) return noTargets();
      const next = {
        ...state,
        fighters: state.fighters.map(fighter => targets.includes(fighter.id)
          ? { ...fighter, effects: [...fighter.effects, { type: 'turnAttackBonus', duration: 'turn' as const, value, source: effect.id }] }
          : fighter),
      };
      return { state: next, result: ok({ targetIds: targets, valueApplied: value }) };
    }

    case EffectType.CALL_OPPONENT_CARD_VALUE: {
      const opponent = opponentPlayerId(state, context);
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

    default:
      return null;
  }
}

/** Primeval guardian: сброс верха колоды ОППОНЕНТА, += его boostValue к карте оппонента */
function applyOpponentDeckTopBoost(
  state: GameState,
  effect: EffectRunContext['effect'],
  context: EffectRunContext['context'],
): ApplyOutcome {
  const oppId = opponentPlayerId(state, context);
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
function applyDeckTopBoost(
  state: GameState,
  effect: EffectRunContext['effect'],
  context: EffectRunContext['context'],
): ApplyOutcome {
  const deck = state.decks[context.playerId];
  const top = deck?.drawPile[0];
  if (!top) {
    return {
      state,
      result: { success: true, effectId: effect.id, targetIds: [context.playerId], valueApplied: 0, message: 'Колода пуста — BOOST +0' },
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
  let withSpent = info ? {
    ...next,
    metadata: {
      ...next.metadata,
      combatInfo: {
        ...info,
        spentBoostCardIds: { ...info.spentBoostCardIds, [playerId]: [...(info.spentBoostCardIds?.[playerId] ?? []), top.id] },
      },
    },
  } : next;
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
async function applyOpponentRandomBoost(
  state: GameState,
  effect: EffectRunContext['effect'],
  context: EffectRunContext['context'],
  deps: EffectRunContext['deps'],
): Promise<ApplyOutcome> {
  const opponentId = opponentPlayerId(state, context);
  const hand = opponentId ? state.handZones[opponentId] : undefined;
  if (!opponentId || !hand || hand.cards.length === 0) {
    return {
      state,
      result: { success: true, effectId: effect.id, targetIds: opponentId ? [opponentId] : [], valueApplied: 0, message: 'У оппонента нет карт — BOOST +0' },
    };
  }
  const { gameState, discardedCard: card } = await deps.deckManagement.discardRandomCard(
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
