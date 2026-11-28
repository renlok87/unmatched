import { Card, EffectType, FighterType, GameState } from '../models';
import type { BasketSymbol } from '../models/card.model';
import { isBasketDefenseText } from '../effects/effect-text-parser';

export function isLittleRed(
  fighter: Pick<GameState['fighters'][number], 'type' | 'heroSlug'>,
): boolean {
  return fighter.type === FighterType.HERO && fighter.heroSlug === 'little-red';
}

export function topBasketCard(state: GameState, playerId: string): Card | undefined {
  const combat = state.metadata.combatInfo;
  const resolvingScheme =
    (state.metadata.pendingEffects?.length ?? 0) > 0
      ? state.metadata.pendingSchemeCardId
      : undefined;
  // The engine records committed cards in the discard immediately. Printed
  // effects see the pile before those cards are added at the end of combat.
  const pile = state.discardPiles[playerId] ?? [];
  for (let index = pile.length - 1; index >= 0; index--) {
    const card = pile[index];
    if (
      card.id !== combat?.attackerCardId &&
      card.id !== combat?.defenderCardId &&
      card.id !== resolvingScheme
    ) {
      return card;
    }
  }
}

export function basketSymbol(state: GameState, playerId: string): BasketSymbol | undefined {
  if (!state.fighters.some((fighter) => fighter.ownerId === playerId && isLittleRed(fighter)))
    return;
  const card = topBasketCard(state, playerId);
  // Little Red's starting basket is a permanent bottom marker, with no
  // playable card instance for recovery, shuffle, or BOOST.
  if (!card) return 'WILD';
  const title = card.nameEn || card.name;
  // The catalog title for Into the Woods carries all three Unicode markers,
  // but its printed banner has only the pelt.
  if (/^Into the Woods\b/i.test(title)) return 'PELT';
  if (title.includes('🌟')) return 'WILD';
  if (title.includes('🐺')) return 'PELT';
  if (title.includes('🌹')) return 'WOLFSBANE';
  if (title.includes('⚔')) return 'KNIFE';
}

export function isBasketDefenseCard(card: Card): boolean {
  return (
    card.effects?.some((effect) => effect.type === EffectType.ALLOW_BASKET_DEFENSE) === true ||
    isBasketDefenseText(card.text)
  );
}

export function canDefendWithBasket(state: GameState, playerId: string, card: Card): boolean {
  if (!isBasketDefenseCard(card)) return false;
  const symbol = basketSymbol(state, playerId);
  return symbol === 'KNIFE' || symbol === 'WILD';
}
