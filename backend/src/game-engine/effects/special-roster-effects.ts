import { EffectTarget as Target, EffectTiming as Timing, EffectType as Kind, type CardEffect } from '../models/card.model';
import { legendsAmazeEffects } from './legends-amaze-effects';

interface PrintedCard {
  readonly id: string;
  readonly name: string;
  readonly nameEn?: string | null;
}

export function specialRosterEffects(slug: string, card: PrintedCard, base: CardEffect[]): CardEffect[] {
  if (base.some(effect => effect.source === 'manual')) return base;
  const name = (card.nameEn || card.name).toLowerCase();
  const effects = (timing: Timing, ...items: Omit<CardEffect, 'id' | 'timing'>[]): CardEffect[] =>
    items.map((item, index) => ({ ...item, id: `${card.id}:${timing}:${index}`, timing }));
  if (slug === 'hamlet') {
    if (name === 'method in the madness') return effects(Timing.ON_PLAY, { type: Kind.HAMLET_CYCLE });
    if (name === "the play's the thing") return effects(Timing.AFTER_COMBAT, { type: Kind.HAMLET_RANDOM_DISCARD });
    if (name === 'the readiness is all') return effects(Timing.AFTER_COMBAT,
      { type: Kind.PLACE, target: Target.COMBAT_FIGHTER, immobilizeAfterPlace: true });
    if (name === 'to sleep, perchance to dream') return effects(Timing.AFTER_COMBAT,
      { type: Kind.MOVE, target: Target.OPPOSING_FIGHTER, count: { source: 'DAMAGE_DEALT' }, optional: true, when: { kind: 'WON_COMBAT' } },
      { type: Kind.HEAL, target: Target.NAMED_FIGHTER, fighterName: 'Hamlet', value: 1, when: { kind: 'LOST_COMBAT' } });
    if (name === 'blood will have blood') return effects(Timing.AFTER_COMBAT,
      { type: Kind.DAMAGE, target: Target.OPPOSING_FIGHTER, value: 1, when: { kind: 'HAMLET_DAMAGED' } });
    if (name === 'outrageous fortune') return [...base.filter(effect => effect.type === Kind.BOOST),
      ...effects(Timing.AFTER_COMBAT, { type: Kind.HAMLET_RECOVER_TOP, when: { kind: 'LOST_COMBAT' } })];
  }
  if (slug === 'the-wayward-sisters') {
    if (name === 'something wicked this way comes') return effects(Timing.ON_PLAY, { type: Kind.SISTERS_CAST });
    if (name === 'curious familiar') return effects(Timing.AFTER_COMBAT, { type: Kind.SISTERS_CAULDRON, cauldronOperation: 'RECOVER' });
    if (name === 'fire burn and cauldron bubble' || name === 'all-seeing familiar') return [
      ...effects(Timing.ON_REVEAL, { type: Kind.SISTERS_CAULDRON, cauldronOperation: 'REFILL' }),
      ...(name === 'all-seeing familiar' ? effects(Timing.AFTER_COMBAT,
        { type: Kind.SISTERS_CAULDRON, cauldronOperation: 'DECK_TOP', when: { kind: 'WON_COMBAT' } }) : []),
    ];
    if (name === 'pricking of my thumbs') return effects(Timing.AFTER_COMBAT,
      { type: Kind.DAMAGE, target: Target.OPPOSING_FIGHTER, count: { source: 'DAMAGE_TAKEN' } });
    if (name === 'toil and trouble' || name === 'double, double') return effects(Timing.DURING_COMBAT,
      { type: Kind.VALUE_PER_COUNT, count: { source: 'CAULDRON_INGREDIENTS' }, value: 1 });
    if (name === 'unnatural remedy') return effects(Timing.ON_REVEAL, { type: Kind.SISTERS_CAULDRON, cauldronOperation: 'REMEDY' });
    if (name === 'hurly-burly') return effects(Timing.DURING_COMBAT, { type: Kind.SISTERS_CAULDRON, cauldronOperation: 'REVEAL_TOP_FOR_BOOST' });
    if (name === 'the stars align') return effects(Timing.DURING_COMBAT, { type: Kind.SET_VALUE },
      { type: Kind.VALUE_PER_COUNT, count: { source: 'FRIENDLY_ZONES' }, value: 1 });
  }
  if (slug === 'shakespeare') {
    if (name === 'horror') return effects(Timing.DURING_COMBAT,
      { type: Kind.VALUE_PER_COUNT, count: { source: 'HORROR_IN_LINE' }, value: 1 });
    if (name === 'revise') return [
      ...effects(Timing.AFTER_COMBAT, { type: Kind.DRAW_CARD, value: 1, when: { kind: 'LOST_COMBAT' } },
        { type: Kind.DRAW_CARD, value: 2, when: { kind: 'WON_COMBAT' } }),
      ...base.filter(effect => effect.timing === Timing.LINE_COMPLETION),
    ];
    if (name === 'again') return [
      ...effects(Timing.AFTER_COMBAT, { type: Kind.SHAKESPEARE_LINE_CARD, optional: true }),
      ...base.filter(effect => effect.timing === Timing.LINE_COMPLETION),
    ];
    if (name === 'deceive') return [
      ...base.filter(effect => effect.timing !== Timing.LINE_COMPLETION),
      ...effects(Timing.LINE_COMPLETION, { type: Kind.SHAKESPEARE_LINE_CARD, value: 1 }),
    ];
    if (name === 'et tu, brute?') return [
      ...effects(Timing.DURING_COMBAT, { type: Kind.VALUE_PER_COUNT, count: { source: 'ALLIES_ADJACENT_TO_OPPONENT' }, value: 1 }),
      ...effects(Timing.LINE_COMPLETION, { type: Kind.PLACE, target: Target.EACH_OWN_FIGHTER }),
    ];
    if (name === 'the ides of march') return effects(Timing.LINE_COMPLETION,
      { type: Kind.DAMAGE, target: Target.ALL_ENEMIES, chooseTarget: true, value: 2 });
    if (name === 'places, places!') return [
      ...base.filter(effect => effect.timing !== Timing.LINE_COMPLETION),
      ...effects(Timing.LINE_COMPLETION,
        { type: Kind.PLACE, target: Target.NAMED_FIGHTER, fighterName: 'Shakespeare', excludeZonesOfFighterName: 'Actor' }),
    ];
    if (name === 'all are punished') return [
      ...effects(Timing.AFTER_COMBAT, { type: Kind.DAMAGE, target: Target.OTHERS_IN_FIGHTER_ZONE, value: 1 }),
      ...base.filter(effect => effect.timing === Timing.LINE_COMPLETION),
    ];
    if (name === 'once more unto the breach') return [
      ...effects(Timing.AFTER_COMBAT, { type: Kind.RETURN_DEFEATED, fighterName: 'Actor', zoneFighterName: 'Shakespeare' }),
      ...effects(Timing.LINE_COMPLETION, { type: Kind.RETURN_DEFEATED, fighterName: 'Actor', zoneFighterName: 'Shakespeare', value: 3 }),
    ];
  }
  if (slug === 'titania') {
    if (name === 'but a dream') return [
      ...effects(Timing.ON_REVEAL, { type: Kind.CANCEL_EFFECTS },
        { type: Kind.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'ignore' }, { type: Kind.RETURN_OPPOSING_COMBAT_CARD }),
      ...effects(Timing.AFTER_COMBAT, { type: Kind.DRAW_CARD, value: 1 }),
    ];
    if (name === 'the moon looks down') return effects(Timing.AFTER_COMBAT, { type: Kind.TITANIA_GLAMOUR, glamourOperation: 'RECOVER' });
    if (name === 'a momentary glance') return effects(Timing.ON_PLAY,
      { type: Kind.DAMAGE, target: Target.ANY_FIGHTER_IN_ZONE, fighterName: 'Titania', value: 2 });
    if (name === 'as wise as beautiful') return effects(Timing.AFTER_COMBAT, { type: Kind.TITANIA_GLAMOUR, glamourOperation: 'DRAW' });
    if (name === 'what fools these mortals be') return effects(Timing.ON_PLAY,
      { type: Kind.REVEALED_CARD_CHOICE, cardChoice: 'SHUFFLE_FROM_OPPONENT_HAND', target: Target.OPPONENT_PLAYER });
    if (name === 'parting gift') return effects(Timing.AFTER_COMBAT,
      { type: Kind.DAMAGE, target: Target.COMBAT_FIGHTER, value: 2, optional: true });
    if (name === 'protection of the fairy woods') return effects(Timing.ON_REVEAL, { type: Kind.TITANIA_GLAMOUR, glamourOperation: 'CANCEL' });
    if (name === 'fairy song') return effects(Timing.DURING_COMBAT, { type: Kind.TITANIA_GLAMOUR, glamourOperation: 'SET_VALUE' });
    if (name === 'queen of the fairies') return effects(Timing.DURING_COMBAT,
      { type: Kind.VALUE_PER_COUNT, count: { source: 'GLAMOUR_DISCARD' }, value: 1 });
    if (name === 'whisked away') return [...base.filter(effect => effect.type === Kind.MOVE),
      ...effects(Timing.AFTER_COMBAT, { type: Kind.TITANIA_GLAMOUR, glamourOperation: 'PLACE' })];
  }
  return legendsAmazeEffects(slug, name, effects) ?? base;
}
