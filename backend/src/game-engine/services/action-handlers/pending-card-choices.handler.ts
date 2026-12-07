import type { GameState, Card, PendingEffect } from '../../models';
import { CardType, EffectType, FighterType } from '../../models';
import { bannerAllows } from '../../validators/game-rules.validator';
import { isLivingFighter } from '../../movement/traversal';
import { applyTerminalState } from '../../engine/terminal-state';
import { damageFighter } from '../../engine/fighter-damage';
import { addToCauldron, playerUsesCauldron } from '../../engine/sisters';
import { stateShuffle } from '../../engine/rng';
import {
  type ActionContext,
  type ActionExecutorDeps,
  type ActionResult,
  type TurnLifecyclePort,
  findCardAnywhere,
} from './action-handler.types';

export async function resolveRevealedCardChoice(
  pending: PendingEffect,
  cardIds: readonly string[],
  context: ActionContext,
  deps: ActionExecutorDeps,
  lifecycle: TurnLifecyclePort,
): Promise<ActionResult> {
  const { userId, currentState: state } = context;
  const choice = pending.cardChoice;
  const ownerId = pending.cardOwnerId;
  const ownerHand = ownerId ? state.handZones[ownerId] : undefined;
  const expected = pending.value ?? (choice === 'INSPECT_OPPONENT_HAND' ? 0 : 1);
  if ((pending.flexibleCardCount ? cardIds.length < 1 || cardIds.length > expected : cardIds.length !== expected) ||
    new Set(cardIds).size !== cardIds.length || cardIds.some(id =>
    !pending.revealedCards?.some(card => card.id === id) || (pending.selectableCardIds && !pending.selectableCardIds.includes(id)))) {
    return { success: false, error: `Выберите ровно ${expected} карт из показанных` };
  }
  if (!choice || !ownerId || !ownerHand) {
    return { success: false, error: 'Источник показанных карт недоступен', code: 'STATE_CHANGED' };
  }

  let next = state;
  if (choice === 'REVEAL_MATCHING_PAIR') {
    const [first, second] = cardIds.map(id => ownerHand.cards.find(card => card.id === id));
    const firstName = first?.nameEn || first?.name;
    const secondName = second?.nameEn || second?.name;
    const chain = state.metadata.combatEffectContinuation;
    const effectContext = pending.effectContext;
    const combat = effectContext?.combat;
    if (ownerId !== userId || !firstName || firstName !== secondName || !combat ||
        chain?.stage !== 'ON_REVEAL') {
      return { success: false, error: 'Выберите две карты с одинаковым названием из вашей руки' };
    }
    const attacker = combat.attackerPlayerId === userId;
    const opposingCardId = attacker ? combat.defenseCardId : combat.attackCardId;
    const continuation = opposingCardId && !effectContext.opposingCardUncancellable
      ? { ...chain, ...(attacker ? { defenderCardCancelled: true } : { attackerCardCancelled: true }) }
      : chain;
    next = {
      ...state,
      metadata: {
        ...state.metadata, combatEffectContinuation: continuation,
        lastHandShield: { playerId: userId, cardName: `${firstName} ×2`, sequenceNumber: state.sequenceNumber + 1 },
      },
    };
  } else if (choice === 'REVEAL_HAND_SHIELD') {
    const shield = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
    if (!shield || ownerId !== userId || !shield.effects?.some(effect => effect.type === EffectType.HOUDINI_HAND_SHIELD)) {
      return { success: false, error: 'Эта карта больше недоступна', code: 'STATE_CHANGED' };
    }
    next = {
      ...state,
      metadata: {
        ...state.metadata,
        lastHandShield: { playerId: userId, cardName: shield.nameEn ?? shield.name, sequenceNumber: state.sequenceNumber + 1 },
      },
    };
  } else if (choice === 'STACK_FROM_HAND' || choice === 'BOTTOM_AND_DRAW') {
    const cards = cardIds.map(id => ownerHand.cards.find(card => card.id === id));
    const deck = state.decks[ownerId];
    if (ownerId !== userId || !deck || cards.some(card => !card)) {
      return { success: false, error: 'Карты для возврата в колоду недоступны', code: 'STATE_CHANGED' };
    }
    const bottom = choice === 'BOTTOM_AND_DRAW';
    const transferred = cards.map(card => ({ ...card!, isVisible: false }));
    const drawPile = bottom ? [...deck.drawPile, ...transferred] : [...transferred, ...deck.drawPile];
    next = {
      ...state,
      decks: { ...state.decks, [ownerId]: { ...deck, drawPile, topCard: drawPile[0] } },
      handZones: { ...state.handZones, [ownerId]: { ...ownerHand, cards: ownerHand.cards.filter(card => !cardIds.includes(card.id)) } },
    };
    if (bottom) {
      next = {
        ...next,
        metadata: {
          ...next.metadata,
          pendingEffects: [pending, {
            id: `${pending.id}-draw`, type: 'CHOOSE_ONE', playerId: userId, hamletCycle: 'DRAW_COUNT',
            options: Array.from({ length: expected + 1 }, (_, index) => ({ index, label: String(index) })),
            text: 'Сколько карт добрать?',
          }, ...(next.metadata.pendingEffects ?? []).slice(1)],
        },
      };
    }
  } else if (choice === 'DISCARD_FROM_CAULDRON') {
    const cauldron = state.metadata.cauldrons?.[ownerId] ?? [];
    const discarded = cauldron.filter(card => cardIds.includes(card.id));
    if (ownerId !== userId || !playerUsesCauldron(state, userId) || discarded.length !== expected) {
      return { success: false, error: 'Карты больше недоступны', code: 'STATE_CHANGED' };
    }
    const allies = state.fighters.filter(fighter => fighter.ownerId === userId && isLivingFighter(fighter));
    const heal: PendingEffect[] = allies.length ? discarded.map((_, index) => ({
      id: `${pending.id}-heal-${index}`, type: 'TARGET_FIGHTER', playerId: userId, heal: 1,
      targetFighterIds: allies.map(fighter => fighter.id), text: 'Восстановите 1 здоровье своему бойцу',
    })) : [];
    next = {
      ...state,
      discardPiles: { ...state.discardPiles, [ownerId]: [...(state.discardPiles[ownerId] ?? []), ...discarded] },
      metadata: {
        ...state.metadata,
        cauldrons: { ...state.metadata.cauldrons, [ownerId]: cauldron.filter(card => !cardIds.includes(card.id)) },
        pendingEffects: [pending, ...heal, ...(state.metadata.pendingEffects ?? []).slice(1)],
      },
    };
  } else if (choice === 'RECOVER_CAULDRON' || choice === 'MOVE_DISCARD_TO_CAULDRON') {
    const cauldron = state.metadata.cauldrons?.[ownerId] ?? [];
    const discard = state.discardPiles[ownerId] ?? [];
    const recover = choice === 'RECOVER_CAULDRON';
    const card = (recover ? cauldron : discard).find(item => item.id === cardIds[0]);
    if (!card || ownerId !== userId || !playerUsesCauldron(state, userId)) {
      return { success: false, error: 'Карта больше недоступна', code: 'STATE_CHANGED' };
    }
    next = recover ? {
      ...state,
      handZones: { ...state.handZones, [ownerId]: { ...ownerHand, cards: [...ownerHand.cards, { ...card, isVisible: false }] } },
      metadata: { ...state.metadata, cauldrons: { ...state.metadata.cauldrons, [ownerId]: cauldron.filter(item => item.id !== card.id) } },
    } : addToCauldron({ ...state, discardPiles: { ...state.discardPiles, [ownerId]: discard.filter(item => item.id !== card.id) } }, ownerId, card);
  } else if (choice === 'REPLACE_OPPOSING_DEFENSE') {
    const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
    const info = state.metadata.combatInfo;
    const fighter = state.fighters.find(candidate => candidate.id === info?.targetFighterId);
    const attack = info && findCardAnywhere(state, info.attackerCardId);
    if (!card || !info || !fighter || !attack || ownerId === userId || fighter.ownerId !== ownerId ||
        state.metadata.combatEffectContinuation?.stage !== 'ON_REVEAL' ||
        ![CardType.DEFENSE, CardType.VERSATILE, CardType.UNIVERSAL].includes(card.cardType) ||
        !deps.rulesValidator.validateBanner(state, card, fighter).valid) {
      return { success: false, error: 'Выберите допустимую карту защиты', code: 'STATE_CHANGED' };
    }
    const defenseValue = card.defenseValue ?? 0;
    next = await deps.deckManagement.discardCard(state, ownerId, card.id, undefined, true);
    next = { ...next, metadata: { ...next.metadata, combatInfo: { ...info, defenderCardId: card.id, defenseValue } } };
    next = deps.cardEffectExecutor.rebuildDefenseReveal(next, attack, card, {
      attackerFighterId: info.attackerId, targetFighterId: fighter.id,
      attackerPlayerId: userId, defenderPlayerId: ownerId,
      attackCardId: attack.id, defenseCardId: card.id, attackValue: info.attackValue, defenseValue,
    });
  } else if (choice === 'REPLACE_ATTACK' || choice === 'REPLACE_OWN_ATTACK') {
    const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
    const info = state.metadata.combatInfo;
    const fighter = state.fighters.find(candidate => candidate.id === info?.attackerId);
    const own = choice === 'REPLACE_OWN_ATTACK';
    if (!card || !info || !fighter || (ownerId === userId) !== own || fighter.ownerId !== ownerId || !info.targetFighterId ||
        state.metadata.combatEffectContinuation?.stage !== 'ON_REVEAL') {
      return { success: false, error: 'Бой больше не ждёт новой атаки', code: 'STATE_CHANGED' };
    }
    const attackValue = card.attackValue ?? 0;
    if (own) {
      const pile = state.discardPiles[ownerId] ?? [];
      const original = pile.find(item => item.id === info.attackerCardId);
      if (!original || card.id === original.id || info.replacedOwnAttackIds?.includes(card.id) ||
          ![CardType.ATTACK, CardType.VERSATILE, CardType.UNIVERSAL].includes(card.cardType) ||
          !deps.rulesValidator.validateBanner(state, card, fighter).valid) {
        return { success: false, error: 'Выберите другую допустимую карту атаки', code: 'STATE_CHANGED' };
      }
      next = {
        ...state,
        discardPiles: { ...state.discardPiles, [ownerId]: pile.filter(item => item.id !== original.id) },
        handZones: { ...state.handZones, [ownerId]: { ...ownerHand, cards: [...ownerHand.cards, { ...original, isVisible: true }] } },
      };
    }
    next = await deps.deckManagement.discardCard(next, ownerId, card.id);
    next = {
      ...next,
      metadata: {
        ...next.metadata,
        combatInfo: {
          ...info, attackerCardId: card.id, attackValue,
          ...(own && { replacedOwnAttackIds: [...(info.replacedOwnAttackIds ?? []), info.attackerCardId] }),
        },
      },
    };
    const defense = info.defenderCardId ? findCardAnywhere(state, info.defenderCardId) : null;
    next = deps.cardEffectExecutor.rebuildAttackReveal(next, card, defense, {
      attackerFighterId: info.attackerId, targetFighterId: info.targetFighterId,
      attackerPlayerId: ownerId, defenderPlayerId: info.defenderId,
      attackCardId: card.id, defenseCardId: info.defenderCardId, attackValue, defenseValue: info.defenseValue,
    });
  } else if (choice === 'BOTTOM_FROM_OPPONENT_HAND') {
    const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
    const deck = state.decks[ownerId];
    if (ownerId === userId || !deck || !card) {
      return { success: false, error: 'Карта отсутствует в руке соперника', code: 'STATE_CHANGED' };
    }
    const drawPile = [...deck.drawPile, { ...card, isVisible: false }];
    next = {
      ...state,
      decks: { ...state.decks, [ownerId]: { ...deck, drawPile, topCard: drawPile[0] } },
      handZones: { ...state.handZones, [ownerId]: { ...ownerHand, cards: ownerHand.cards.filter(item => item.id !== card.id) } },
    };
    next = await deps.deckManagement.drawCards(next, userId, 1);
    next = await deps.deckManagement.drawCards(next, ownerId, 1);
  } else if (choice === 'RECOVER_ON_TOP_FROM_DISCARD') {
    const discard = state.discardPiles[ownerId] ?? [];
    const card = discard.find(candidate => candidate.id === cardIds[0]);
    const deck = state.decks[ownerId];
    if (!card || !deck || ownerId !== userId) {
      return { success: false, error: 'Карта отсутствует в вашем сбросе', code: 'STATE_CHANGED' };
    }
    next = {
      ...state,
      decks: { ...state.decks, [ownerId]: { ...deck, drawPile: [card, ...deck.drawPile], topCard: card } },
      discardPiles: { ...state.discardPiles, [ownerId]: discard.filter(item => item.id !== card.id) },
    };
  } else if (choice === 'RECOVER_FROM_DISCARD' || choice === 'RECOVER_WUKONG_FORM' || choice === 'RECOVER_COMBAT_BOOST') {
    const discard = state.discardPiles[ownerId] ?? [];
    const card = discard.find(candidate => candidate.id === cardIds[0]);
    if (!card || ownerId !== userId) {
      return { success: false, error: 'Карта отсутствует в вашем сбросе', code: 'STATE_CHANGED' };
    }
    next = {
      ...state,
      handZones: {
        ...state.handZones,
        [ownerId]: { ...ownerHand, cards: [...ownerHand.cards, { ...card, isVisible: true }] },
      },
      discardPiles: { ...state.discardPiles, [ownerId]: discard.filter(candidate => candidate.id !== card.id) },
    };
  } else if (choice === 'DISCARD_FROM_OPPONENT_HAND' || choice === 'CHOOSE_OPPONENT_DISCARD_OR_DAMAGE' ||
    choice === 'DISCARD_SELECTED_OR_DAMAGE') {
    const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
    if (!card || (ownerId === userId) !== (choice === 'DISCARD_SELECTED_OR_DAMAGE')) {
      return { success: false, error: 'Карта отсутствует в руке соперника', code: 'STATE_CHANGED' };
    }
    if (choice === 'CHOOSE_OPPONENT_DISCARD_OR_DAMAGE') {
      const reply: PendingEffect = {
        id: `${pending.id}-reply`, type: 'REVEALED_CARD_CHOICE', cardChoice: 'DISCARD_SELECTED_OR_DAMAGE',
        playerId: ownerId, cardOwnerId: ownerId, value: 1, revealedCards: [card], optional: true,
        text: `Сбросьте выбранную карту или ваш герой получит ${card.boostValue ?? 0} урона`,
        discardCausedBy: userId,
      };
      next = {
        ...state,
        metadata: {
          ...state.metadata, pendingEffects: [pending, reply, ...(state.metadata.pendingEffects ?? []).slice(1)],
        },
      };
    } else {
      next = await deps.deckManagement.discardCard(state, ownerId, card.id, pending.discardCausedBy ?? userId);
    }
  } else if (choice === 'DISCARD_OWN_AND_DAMAGE_HERO') {
    const card = ownerHand.cards.find(candidate => candidate.id === cardIds[0]);
    if (!card || ownerId !== userId) {
      return { success: false, error: 'Карта отсутствует в вашей руке', code: 'STATE_CHANGED' };
    }
    next = await deps.deckManagement.discardCard(state, ownerId, card.id);
    next = {
      ...next,
      fighters: next.fighters.map(fighter => fighter.ownerId === ownerId && fighter.type === FighterType.HERO
        ? damageFighter(fighter, card.boostValue ?? 0) : fighter),
    };
    next = await deps.abilityRegistry.triggerNewDefeats(state, next);
  } else if (choice === 'SHUFFLE_NON_SCHEME_FROM_DISCARD' || choice === 'SHUFFLE_ANY_FROM_DISCARD' ||
             choice === 'SHUFFLE_NAMED_FROM_DISCARD' ||
             choice === 'SHUFFLE_FROM_OPPONENT_HAND') {
    const fromDiscard = choice !== 'SHUFFLE_FROM_OPPONENT_HAND';
    const source = fromDiscard ? state.discardPiles[ownerId] ?? [] : ownerHand.cards;
    const cards = source.filter(candidate => cardIds.includes(candidate.id));
    const deck = state.decks[ownerId];
    if (cards.length !== cardIds.length || !deck || (ownerId === userId) !== fromDiscard ||
        (choice === 'SHUFFLE_NON_SCHEME_FROM_DISCARD' && cards.some(card => card.cardType === CardType.SCHEME))) {
      return { success: false, error: 'Карта недоступна для замешивания', code: 'STATE_CHANGED' };
    }
    const shuffled = stateShuffle(state, [...deck.drawPile, ...cards.map(card => ({ ...card, isVisible: false }))]);
    next = {
      ...shuffled.state,
      decks: { ...state.decks, [ownerId]: { ...deck, drawPile: shuffled.items, topCard: shuffled.items[0] } },
      discardPiles: fromDiscard
        ? { ...state.discardPiles, [ownerId]: source.filter(candidate => !cardIds.includes(candidate.id)) }
        : state.discardPiles,
      handZones: fromDiscard ? state.handZones : {
        ...state.handZones,
        [ownerId]: { ...ownerHand, cards: ownerHand.cards.filter(candidate => !cardIds.includes(candidate.id)) },
      },
    };
  }

  next = {
    ...next,
    sequenceNumber: state.sequenceNumber + 1,
    metadata: {
      ...next.metadata,
      lastActionAt: new Date(),
      lastActionBy: userId,
      pendingEffects: (next.metadata.pendingEffects ?? []).slice(1),
    },
  };
  next = await lifecycle.drainAfterChoice(applyTerminalState(next), context);
  return {
    success: true,
    gameState: next,
    metadata: {
      action: 'resolvePendingEffect',
      performedAt: new Date(),
      performedBy: userId,
      sequenceNumber: next.sequenceNumber,
      effectText: pending.text,
      appliedEffects: [{
        success: true, effectId: pending.id, targetIds: [ownerId],
        valueApplied: expected, message: expected ? 'Выбор карты применён' : 'Просмотр завершён',
      }],
    },
  };
}

export async function resolveDeckTopPick(
  pending: PendingEffect,
  cardIds: string[] | undefined,
  context: ActionContext,
  lifecycle: TurnLifecyclePort,
): Promise<ActionResult> {
  const { userId, currentState } = context;
  const revealed = pending.revealedCards ?? [];
  const pick = (pending.mode ?? 'PICK') === 'PICK';
  const need = pick ? (pending.value ?? 2) : revealed.length;
  if (
    !Array.isArray(cardIds) ||
    cardIds.length !== need ||
    new Set(cardIds).size !== need ||
    cardIds.some((id) => !revealed.some((c) => c.id === id))
  ) {
    return {
      success: false,
      error: pick
        ? `Выберите ровно ${need} карт(у) из открытых (instance id)`
        : `Задайте порядок ВСЕХ ${need} оставшихся карт (top→bottom)`,
    };
  }
  const hand = currentState.handZones[userId];
  const deckOwnerId = pick ? userId : pending.cardOwnerId ?? userId;
  const deck = currentState.decks[deckOwnerId];
  if (!hand || !deck) {
    return { success: false, error: 'Нет колоды/руки у владельца выбора' };
  }
  const reorderDeck = (cards: readonly Card[]) => {
    const last = pending.orderLastCardToBottom ? cards.at(-1) : undefined;
    const drawPile = last ? [...cards.slice(0, -1), ...deck.drawPile, last]
      : pending.deckRemainderToBottom ? [...deck.drawPile, ...cards] : [...cards, ...deck.drawPile];
    return { ...deck, drawPile, topCard: drawPile[0] };
  };

  if (pick) {
    const picked = cardIds.map((id) => revealed.find((c) => c.id === id)!);
    const rest = revealed.filter((c) => !cardIds.includes(c.id));
    let next: GameState;
    if (rest.length > 1) {
      const orderPending: PendingEffect = {
        ...pending,
        id: `${pending.id}-order`,
        mode: 'ORDER',
        value: rest.length,
        revealedCards: rest,
        text: `Верните ${rest.length} карты ${pending.deckRemainderToBottom ? 'под низ' : 'на верх'} колоды в любом порядке`,
      };
      next = {
        ...currentState,
        handZones: {
          ...currentState.handZones,
          [userId]: { ...hand, cards: [...hand.cards, ...picked.map((c) => ({ ...c, isVisible: true }))] },
        },
        sequenceNumber: currentState.sequenceNumber + 1,
        metadata: {
          ...currentState.metadata,
          lastActionAt: new Date(),
          lastActionBy: userId,
          pendingEffects: [
            orderPending,
            ...(currentState.metadata.pendingEffects ?? []).slice(1),
          ],
        },
      };
    } else {
      next = {
        ...currentState,
        handZones: {
          ...currentState.handZones,
          [userId]: { ...hand, cards: [...hand.cards, ...picked.map((c) => ({ ...c, isVisible: true }))] },
        },
        decks: {
          ...currentState.decks,
          [userId]: reorderDeck(rest),
        },
        sequenceNumber: currentState.sequenceNumber + 1,
        metadata: {
          ...currentState.metadata,
          lastActionAt: new Date(),
          lastActionBy: userId,
          pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
            (p) => p.id !== pending.id,
          ),
        },
      };
    }
    next = await lifecycle.drainAfterChoice(next, context);
    return {
      success: true,
      gameState: next,
      metadata: {
        action: 'resolvePendingEffect',
        performedAt: new Date(),
        performedBy: userId,
        sequenceNumber: next.sequenceNumber,
        effectText: pending.text,
        appliedEffects: [{
          success: true, effectId: pending.id, targetIds: [userId],
          valueApplied: cardIds.length,
          message: `В руку: ${picked.map((c) => c.name).join(', ')}`,
        }],
      },
    };
  }

  const ordered = cardIds.map((id) => revealed.find((c) => c.id === id)!);
  const next: GameState = {
    ...currentState,
    decks: {
      ...currentState.decks,
      [deckOwnerId]: reorderDeck(ordered),
    },
    sequenceNumber: currentState.sequenceNumber + 1,
    metadata: {
      ...currentState.metadata,
      lastActionAt: new Date(),
      lastActionBy: userId,
      pendingEffects: (currentState.metadata.pendingEffects ?? []).filter(
        (p) => p.id !== pending.id,
      ),
    },
  };
  const drained = await lifecycle.drainAfterChoice(next, context);
  return {
    success: true,
    gameState: drained,
    metadata: {
      action: 'resolvePendingEffect',
      performedAt: new Date(),
      performedBy: userId,
      sequenceNumber: drained.sequenceNumber,
      effectText: pending.text,
      appliedEffects: [{
        success: true, effectId: pending.id, targetIds: [userId],
        message: `Наверх колоды: ${ordered.map((c) => c.name).join(' → ')}`,
      }],
    },
  };
}
