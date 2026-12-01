import type { GameState, Card, PendingEffect } from '../../models';
import { CardType } from '../../models';
import { EffectTarget, EffectType } from '../../models/card.model';
import { basketSymbol, topBasketCard } from '../../engine/little-red-basket';
import { stateShuffle } from '../../engine/rng';
import { bannerAllows } from '../../validators/game-rules.validator';
import { optionalDrawPending } from '../optional-draw';
import {
  type ApplyOutcome,
  type EffectRunContext,
  applyReturnToHand,
  discardRandomCards,
  openHandChoice,
  opponentPlayerId,
} from './effect-handler.types';
import { computeCount } from './effect-conditions.helper';

export async function handleCardDeckEffect(ctx: EffectRunContext): Promise<ApplyOutcome | null> {
  const { state, effect, context, value, ok, noTargets, deps, applySubEffect, applySubEffectPruned } = ctx;

  switch (effect.type) {
    case EffectType.RETURN_OPPOSING_COMBAT_CARD: {
      const combat = state.metadata.combatInfo;
      const playerId = opponentPlayerId(state, context);
      if (!playerId || !combat) return noTargets();
      const instanceId = context.playerId === combat.defenderId ? combat.attackerCardId : combat.defenderCardId;
      const pile = state.discardPiles[playerId] ?? [];
      const card = pile.find(item => item.id === instanceId);
      const hand = state.handZones[playerId];
      if (!card || !hand) return noTargets();
      return {
        state: {
          ...state,
          discardPiles: { ...state.discardPiles, [playerId]: pile.filter(item => item.id !== card.id) },
          handZones: { ...state.handZones, [playerId]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } },
        },
        result: ok({ targetIds: [playerId] }),
      };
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
              await deps.adjacencyService.isAdjacent(state, source.position, fighter.position)) targets.push(fighter.id);
        }
        if (!targets.length) return noTargets();
        benefit = {
          damageChoiceAfterDiscard: {
            id: `${id}-damage`, type: 'TARGET_FIGHTER',
            playerId: context.playerId, targetFighterIds: targets, damage: effect.damageAdjacentAfterPlace,
            text: 'Выберите соседнего противника',
          },
        };
      } else {
        if (state.currentTurnPlayerId !== context.playerId) return noTargets();
        benefit = { gainActionsOnDiscard: 1 };
      }
      const pending: PendingEffect = {
        id, type: 'DISCARD_CARDS', playerId: context.playerId, value, optional: true, text: effect.text, ...benefit,
      };
      return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, pending] } }, result: ok({}) };
    }

    case EffectType.OPPONENTS_CHOOSE_DISCARD: {
      const queue = state.metadata.pendingEffects ?? [];
      const pending = state.players.flatMap((player, index): PendingEffect[] => {
        const count = Math.min(value, state.handZones[player.userId]?.cards.length ?? 0);
        if (player.userId === context.playerId || !player.isAlive || count < 1) return [];
        return [{
          id: `${effect.id}-s${state.sequenceNumber}-p${queue.length + index}`,
          type: 'DISCARD_CARDS', playerId: player.userId, value: count, discardCausedBy: context.playerId, text: effect.text,
        }];
      });
      return { state: { ...state, metadata: { ...state.metadata, pendingEffects: [...queue, ...pending] } }, result: ok({}) };
    }

    case EffectType.RECOVER_RANDOM_DISCARD: {
      const pile = state.discardPiles[context.playerId] ?? [];
      const shuffled = stateShuffle(state, pile.filter(card => card.id !== context.card.id));
      const [card] = shuffled.items;
      return card ? applyReturnToHand(shuffled.state, effect, { ...context, card }) : noTargets();
    }

    case EffectType.CARD_FROM_DECK: {
      const operation = effect.deckOperation;
      const fromBottom = operation === 'BOOST_FROM_BOTTOM' || operation === 'BOTTOM_TO_TOP';
      const ownerId = fromBottom ? context.playerId : opponentPlayerId(state, context);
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
      const next = discard ? {
        ...state,
        decks: { ...state.decks, [ownerId]: { ...deck, drawPile, topCard: drawPile[0] } },
        discardPiles: { ...state.discardPiles, [ownerId]: [...(state.discardPiles[ownerId] ?? []), card] },
      } : state;
      return {
        state: next, valueDelta,
        result: ok({ valueApplied: valueDelta, message: `«${card.name}» (BOOST ${card.boostValue ?? 0})` }),
      };
    }

    case EffectType.DRAW_CARD: {
      const playerId = effect.target === EffectTarget.OPPONENT_PLAYER
        ? opponentPlayerId(state, context) : context.playerId;
      if (!playerId) return { state, result: ok({ valueApplied: 0 }) };
      const count = effect.count ? await computeCount(state, effect, context, deps) : value || 1;
      if (count <= 0) return { state, result: ok({ valueApplied: 0 }) };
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
      const next = await deps.deckManagement.drawCards(state, playerId, count);
      return { state: next, result: ok({ targetIds: [playerId], valueApplied: count }) };
    }

    case EffectType.DISCARD: {
      if (effect.target === EffectTarget.EACH_OPPONENT_PLAYER) {
        const players = state.players.filter(player => player.userId !== context.playerId && player.isAlive);
        let next = state;
        let discarded = 0;
        for (const player of players) {
          const count = Math.min(value || 1, next.handZones[player.userId]?.cards.length ?? 0);
          next = await discardRandomCards(next, player.userId, count, deps.deckManagement, context.playerId);
          discarded += count;
        }
        return { state: next, result: ok({ targetIds: players.map(player => player.userId), valueApplied: discarded }) };
      }
      const playerId = effect.target === EffectTarget.OPPONENT_PLAYER
        ? opponentPlayerId(state, context) : context.playerId;
      if (!playerId) return { state, result: ok({ valueApplied: 0 }) };
      const count = Math.min(value || 1, state.handZones[playerId]?.cards.length ?? 0);
      const next = await discardRandomCards(state, playerId, count, deps.deckManagement, context.playerId);
      return { state: next, result: ok({ targetIds: [playerId], valueApplied: count }) };
    }

    case EffectType.OPPONENT_DISCARD: {
      const opponentId = opponentPlayerId(state, context);
      if (!opponentId) {
        return { state, result: { success: false, effectId: effect.id, targetIds: [], message: 'No opponent' } };
      }
      const hand = state.handZones[opponentId]?.cards ?? [];
      const requested = value || 1;
      const count = effect.optional ? requested : Math.min(requested, hand.length);
      const revival = effect.returnArcherOnDecline ? await applySubEffectPruned(state, {
        ...effect, type: EffectType.RETURN_DEFEATED, fighterName: 'Archer', zoneFighterName: 'Yennenga',
        optional: false, text: 'Верните лучника в зону Йенненги',
      }, context) : undefined;
      const declineChoice = revival?.state.metadata.pendingEffects?.find(choice =>
        !(state.metadata.pendingEffects ?? []).some(old => old.id === choice.id));
      if (effect.returnArcherOnDecline && !declineChoice) return noTargets();
      if (hand.length === 0) {
        if (revival) return revival;
        if (effect.moveFogOnDecline) {
          return applySubEffect(state, { ...effect, type: EffectType.MOVE_FOG, fogMove: { all: true }, optional: true }, context);
        }
        if (effect.drawOnDecline) {
          const next = await deps.deckManagement.drawCards(state, context.playerId, effect.drawOnDecline);
          return { state: next, result: ok({ targetIds: [context.playerId], valueApplied: effect.drawOnDecline }) };
        }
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
      return {
        state: next,
        result: ok({ targetIds: [opponentId], valueApplied: count, message: `Оппонент выбирает ${count} карт(у) для сброса` }),
      };
    }

    case EffectType.RETURN_TO_HAND:
      return applyReturnToHand(state, effect, context);

    case EffectType.REVEALED_CARD_CHOICE: {
      if (effect.cardChoice === 'REPLACE_ATTACK' || effect.cardChoice === 'REPLACE_OWN_ATTACK' ||
          effect.cardChoice === 'REPLACE_OPPOSING_DEFENSE' || effect.cardChoice === 'STACK_FROM_HAND') {
        return openHandChoice(state, effect, context);
      }
      const pair = effect.cardChoice === 'REVEAL_MATCHING_PAIR';
      const namedDiscard = effect.cardChoice === 'SHUFFLE_NAMED_FROM_DISCARD';
      const fromDiscard = namedDiscard || effect.cardChoice === 'RECOVER_FROM_DISCARD' || effect.cardChoice === 'RECOVER_WUKONG_FORM' ||
        effect.cardChoice === 'RECOVER_COMBAT_BOOST' ||
        effect.cardChoice === 'SHUFFLE_NON_SCHEME_FROM_DISCARD' || effect.cardChoice === 'SHUFFLE_ANY_FROM_DISCARD' ||
        effect.cardChoice === 'RECOVER_ON_TOP_FROM_DISCARD';
      const ownerId = fromDiscard || pair ? context.playerId : opponentPlayerId(state, context);
      if (!effect.cardChoice || !ownerId) return { state, result: ok({ valueApplied: 0 }) };

      const prefix = effect.cardTitlePrefix?.toLowerCase();
      let revealed = fromDiscard
        ? (state.discardPiles[ownerId] ?? []).filter((card) => {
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
          const afterDraw = await deps.deckManagement.drawCards(state, context.playerId, 1);
          return { state: await deps.deckManagement.drawCards(afterDraw, ownerId, 1), result: ok({ valueApplied: 0 }) };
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
            card.effects?.some(e => e.type === EffectType.HOUDINI_HAND_SHIELD))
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

    case EffectType.DECK_TOP_PICK: {
      const playerId = context.playerId;
      const deckOwnerId = effect.opponentDeckOrder ? opponentPlayerId(state, context) : playerId;
      const hand = state.handZones[playerId];
      const deck = deckOwnerId ? state.decks[deckOwnerId] : undefined;
      if (!hand || !deck || !deckOwnerId) {
        return { state, result: { success: false, effectId: effect.id, targetIds: [], message: 'Нет колоды/руки у владельца' } };
      }
      const view = Math.min(effect.viewCount ?? 4, deck.drawPile.length);
      if (view === 0) {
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
        ...(effect.opponentDeckOrder && {
          cardOwnerId: deckOwnerId,
          orderLastCardToBottom: effect.opponentDeckOrder === 'LAST_TO_BOTTOM',
        }),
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

    default:
      return null;
  }
}
