import type { Card } from '../models/card.model';
import type { GameState, PendingEffect } from '../models/game-state.model';

// Keep the original indices so a recovery already open in a saved game still works.
export const LOKI_TRICK_RECOVERY_OPTIONS = [
  { index: 1, label: 'В руку' },
  { index: 2, label: 'Наверх колоды' },
] as const;

export function isTrick(card: { name: string; nameEn?: string | null } | null | undefined): boolean {
  return /^trick\s*:/i.test(card?.nameEn || card?.name || '');
}

export function trickOwner(state: GameState, cardId: string): string | undefined {
  return Object.keys(state.decks).find(ownerId => state.decks[ownerId].cards.some(card => card.id === cardId && isTrick(card)));
}

function changeTrickLocation(
  state: GameState, pileOwner: string, card: Card, newOwner: string, destination: 'hand' | 'discard' | 'deck',
): GameState | null {
  const hand = state.handZones[newOwner];
  const deck = state.decks[newOwner];
  if (destination === 'hand' && !hand || destination === 'deck' && !deck) return null;
  const piles = { ...state.discardPiles, [pileOwner]: (state.discardPiles[pileOwner] ?? []).filter(item => item.id !== card.id) };
  if (destination === 'discard') {
    return { ...state, discardPiles: { ...piles, [newOwner]: [...(piles[newOwner] ?? []), card] } };
  }
  if (destination === 'hand') {
    return { ...state, discardPiles: piles, handZones: { ...state.handZones,
      [newOwner]: { ...hand, cards: [...hand.cards, { ...card, isVisible: false }] } } };
  }
  return { ...state, discardPiles: piles, decks: { ...state.decks,
    [newOwner]: { ...deck, drawPile: [card, ...deck.drawPile], topCard: card } } };
}

/** Take the card from the played-card pile after its effects are complete. */
export function finishPlayedTrick(state: GameState, playerId: string, cardId: string): GameState | null {
  const card = (state.discardPiles[playerId] ?? []).find(item => item.id === cardId && isTrick(item));
  const owner = card && trickOwner(state, card.id);
  if (!card || !owner) return null;
  if (owner !== playerId) return changeTrickLocation(state, playerId, card, owner, 'discard');
  const recipient = state.players.find(player => player.userId !== owner && player.isAlive)?.userId;
  return recipient ? changeTrickLocation(state, playerId, card, recipient, 'hand') : null;
}

/** A borrowed Trick discarded from a hand (including the hand limit) goes back to its original owner. */
export function offerTrickRecovery(state: GameState, discardedBy: string, card: Card): GameState | null {
  if (!isTrick(card)) return null;
  const owner = trickOwner(state, card.id);
  if (!owner || owner === discardedBy) return null;
  const restored = changeTrickLocation(state, discardedBy, card, owner, 'discard');
  if (!restored || !state.players.some(player => player.userId === owner && player.isAlive)) return restored;
  const pending: PendingEffect = {
    id: `loki-return:${card.id}:${state.sequenceNumber}`, type: 'CHOOSE_ONE', playerId: owner,
    lokiRecoveryCardId: card.id, text: `Куда вернуть «${card.nameRu || card.name}»?`,
    options: LOKI_TRICK_RECOVERY_OPTIONS,
  };
  return { ...restored, metadata: { ...restored.metadata, pendingEffects: [...(restored.metadata.pendingEffects ?? []), pending] } };
}

export function resolveTrickRecovery(state: GameState, owner: string, cardId: string, index: number): GameState | null {
  const card = (state.discardPiles[owner] ?? []).find(item => item.id === cardId && isTrick(item));
  if (!card || trickOwner(state, cardId) !== owner) return null;
  if (index !== 1 && index !== 2) return null;
  return changeTrickLocation(state, owner, card, owner, index === 1 ? 'hand' : 'deck');
}
