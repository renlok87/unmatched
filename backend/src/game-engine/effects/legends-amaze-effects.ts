import { EffectTarget as Target, EffectTiming as Timing, EffectType as Kind, type CardEffect } from '../models/card.model';

type Entry = Omit<CardEffect, 'id' | 'timing'>;
type Emit = (timing: Timing, ...effects: Entry[]) => CardEffect[];

const won = { kind: 'WON_COMBAT' } as const;
const lost = { kind: 'LOST_COMBAT' } as const;

const gain = (value = 1): Entry => ({ type: Kind.GAIN_ACTION, value });
const draw = (value: number): Entry => ({ type: Kind.DRAW_CARD, value });
const heal = (fighterName: string, value: number): Entry =>
  ({ type: Kind.HEAL, target: Target.NAMED_FIGHTER, fighterName, value });
const move = (target: Target, value: number, fighterName?: string): Entry =>
  ({ type: Kind.MOVE, target, value, fighterName, optional: true });
const damage = (target: Target, value: number, zoneFighterName?: string): Entry =>
  ({ type: Kind.DAMAGE, target, value, zoneFighterName });
const set = (value: number): Entry => ({ type: Kind.SET_VALUE, value });
const coils = (value: number): Entry =>
  ({ type: Kind.CHANGE_EXPANSION_COUNTER, expansionCounter: 'teslaCoils', value });
const miseries = { source: 'PANDORA_REVEALED_MISERIES' } as const;

export function legendsAmazeEffects(slug: string, name: string, emit: Emit): CardEffect[] | undefined {
  function coilChoice(timing: Timing, whenSpendingOne: Entry[], whenSpendingTwo: Entry[]): CardEffect[] {
    const branch = (cost: number, entries: Entry[]) => ({
      label: cost === 1 ? 'Разрядить одну катушку' : 'Разрядить обе катушки',
      requiredCoils: cost, effects: emit(timing, coils(-cost), ...entries),
    });
    return emit(timing, { type: Kind.CHOOSE_ONE, optional: true,
      text: 'Можно разрядить катушки Теслы', options: [branch(1, whenSpendingOne), branch(2, whenSpendingTwo)] });
  }
  if (slug === 'nikola-tesla') {
    switch (name) {
      case 'fully charged': return emit(Timing.ON_PLAY, coils(2), gain());
      case 'kinetic induction': return emit(Timing.AFTER_COMBAT, { ...coils(1), when: lost }, { ...coils(2), when: won });
      case 'intense experimentation': return emit(Timing.AFTER_COMBAT, {
        type: Kind.CHOOSE_ONE, text: 'Интенсивные исследования', options: [
          { label: 'Взять одну карту', effects: emit(Timing.AFTER_COMBAT, draw(1)) },
          { label: 'Разрядить одну катушку и взять две карты', requiredCoils: 1,
            effects: emit(Timing.AFTER_COMBAT, coils(-1), draw(2)) },
          { label: 'Разрядить обе катушки, взять три карты и восстановить здоровье', requiredCoils: 2,
            effects: emit(Timing.AFTER_COMBAT, coils(-2), draw(3), heal('Tesla', 1)) },
        ],
      });
      case '7 hertz': return coilChoice(Timing.AFTER_COMBAT, [gain()], [gain(), draw(1)]);
      case 'death ray': return coilChoice(Timing.DURING_COMBAT, [set(5)], [set(7)]);
      case 'lightning storm': return coilChoice(Timing.AFTER_COMBAT,
        [damage(Target.OPPONENT_FIGHTERS_IN_ZONE, 1)], [damage(Target.OPPONENT_FIGHTERS_IN_ZONE, 2)]);
      case 'polyphase coils': return coilChoice(Timing.ON_REVEAL, [{ type: Kind.CANCEL_EFFECTS }],
        [{ type: Kind.CANCEL_EFFECTS }, { type: Kind.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'ignore' }]);
      case 'repulsion blast': return [
        ...emit(Timing.AFTER_COMBAT, move(Target.OPPOSING_FIGHTER, 2)),
        ...coilChoice(Timing.AFTER_COMBAT, [move(Target.SELF, 2)],
          [move(Target.SELF, 2), { type: Kind.DISCARD, target: Target.OPPONENT_PLAYER, value: 1 }]),
      ];
      case 'remote control': return emit(Timing.ON_PLAY, move(Target.ALL_ENEMIES, 2), gain());
      case 'the alternating current': return emit(Timing.AFTER_COMBAT, {
        type: Kind.CHOOSE_ONE, options: [
          { label: 'Зарядить обе катушки', effects: emit(Timing.AFTER_COMBAT, coils(2)) },
          { label: 'Разрядить обе катушки и восстановить 2 здоровья', requiredCoils: 2,
            effects: emit(Timing.AFTER_COMBAT, coils(-2), heal('Tesla', 2)) },
        ],
      });
      case 'x-ray radiation': return [
        ...emit(Timing.DURING_COMBAT, { type: Kind.CARD_FROM_DECK, deckOperation: 'REVEAL_TOP' }),
        ...coilChoice(Timing.DURING_COMBAT,
          [{ type: Kind.CARD_FROM_DECK, deckOperation: 'DISCARD_TOP' }],
          [{ type: Kind.CARD_FROM_DECK, deckOperation: 'BOOST_FROM_TOP_AND_DISCARD' }]),
      ];
    }
  }
  if (slug === 'dr-jill-trent') {
    switch (name) {
      case 'caught red-handed': return emit(Timing.AFTER_COMBAT,
        { type: Kind.OPPONENT_DISCARD, target: Target.OPPONENT_PLAYER, value: 1, when: lost },
        { type: Kind.OPPONENT_DISCARD, target: Target.OPPONENT_PLAYER, value: 2, when: won });
      case 'gyroscopic jetpack': return emit(Timing.AFTER_COMBAT,
        { ...move(Target.SELF, 2), canPassThroughEnemies: true });
      case 'battle of wits': return emit(Timing.AFTER_COMBAT,
        { ...damage(Target.OPPOSING_FIGHTER, 3), type: Kind.COMPARE_TOP_BOOSTS });
      case 'helpful assistant': return emit(Timing.ON_PLAY,
        { type: Kind.REVEALED_CARD_CHOICE, cardChoice: 'SHUFFLE_NAMED_FROM_DISCARD', fighterName: 'Jill Trent', value: 3,
          waitForChoice: true, optional: true }, draw(1));
      case 'insightful deduction': return emit(Timing.AFTER_COMBAT,
        { type: Kind.DECK_TOP_PICK, opponentDeckOrder: 'LAST_TO_BOTTOM', viewCount: 3,
          text: 'Укажите порядок карт сверху вниз. Последняя выбранная уйдёт под низ колоды.' });
      case 'hypnotist': return emit(Timing.ON_REVEAL, { type: Kind.JILL_GADGET, gadgetOperation: 'CANCEL' });
      case 'indestructible cloth': return emit(Timing.ON_REVEAL, { type: Kind.DAMAGE_GUARD, target: Target.SELF });
      case 'stasis diffuser': return emit(Timing.ON_REVEAL, { type: Kind.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'printed' });
      case 'sisters in arms': {
        const when = { kind: 'NAMED_ALLIES_ADJACENT', allyNames: ['Daisy', 'Jill Trent'] } as const;
        return [
          ...emit(Timing.DURING_COMBAT, { type: Kind.JILL_GADGET, gadgetOperation: 'BOOST', when, uncancellable: true }),
          ...emit(Timing.AFTER_COMBAT, { type: Kind.JILL_GADGET, gadgetOperation: 'HEAL', when, uncancellable: true }),
        ];
      }
    }
  }
  if (slug === 'annie-christmas') {
    switch (name) {
      case 'a few more pearls': return emit(Timing.ON_PLAY, damage(Target.ENEMIES_ADJACENT_TO_SELF, 2));
      case 'better together': return emit(Timing.AFTER_COMBAT, {
        type: Kind.HEAL, target: Target.SELF_AND_ADJACENT_ALLIES, value: 1,
      });
      case 'bottom dealing': return emit(Timing.DURING_COMBAT,
        { type: Kind.CARD_FROM_DECK, deckOperation: 'BOOST_FROM_BOTTOM' },
        { type: Kind.CHOOSE_ONE, when: { kind: 'DECK_EMPTY', negate: true }, text: 'Куда положить нижнюю карту?', options: [
          { label: 'На верх колоды', effects: emit(Timing.DURING_COMBAT,
            { type: Kind.CARD_FROM_DECK, deckOperation: 'BOTTOM_TO_TOP' }) },
          { label: 'Оставить внизу', effects: [] },
        ] });
      case "captain's orders": return emit(Timing.ON_PLAY,
        { type: Kind.PLACE, target: Target.SELF, zoneFighterName: 'Annie', waitForChoice: true },
        { type: Kind.PLACE, target: Target.OTHER_ALLIES, zoneFighterName: 'Annie', waitForChoice: true }, gain());
      case 'keep your hands to yourself': return emit(Timing.AFTER_COMBAT,
        move(Target.SELF, 2), move(Target.OPPOSING_FIGHTER, 2));
      case 'quite a pair': return emit(Timing.ON_REVEAL,
        { type: Kind.REVEALED_CARD_CHOICE, cardChoice: 'REVEAL_MATCHING_PAIR', value: 2, optional: true });
      case 'lagniappe': return emit(Timing.ON_REVEAL, {
        type: Kind.CHOOSE_ONE, optional: true, text: 'Нанести Энни урон и взять столько же карт',
        options: [1, 2].map(value => ({ label: `${value} урона, ${value} карт`, effects: emit(Timing.ON_REVEAL,
          { ...damage(Target.NAMED_FIGHTER, value), fighterName: 'Annie' }, draw(value)) })),
      });
      case 'mississippi queen': return emit(Timing.ON_REVEAL,
        { type: Kind.DAMAGE_GUARD, target: Target.NAMED_FIGHTER, fighterName: 'Annie', value: 1 });
      case 'slick talker': return emit(Timing.ON_REVEAL, {
        type: Kind.CHOOSE_ONE, optional: true, text: 'Поменять Энни и Чарли местами и заменить защитника',
        options: [{ label: 'Поменять бойцов', effects: emit(Timing.ON_REVEAL, ...['Annie', 'Charlie'].map(fighterName => ({
          type: Kind.SWAP_SPACES, target: Target.NAMED_FIGHTER, fighterName, replaceDefenderOnSwap: true,
          when: { kind: 'IS_FIGHTER_NAMED', fighterName: fighterName === 'Annie' ? 'Charlie' : 'Annie' },
        } satisfies Entry))) }],
      });
      case 'striking beauty': return emit(Timing.AFTER_COMBAT,
        { ...damage(Target.OPPOSING_FIGHTER, 1), when: lost },
        { ...damage(Target.OPPOSING_FIGHTER, 2), when: won });
    }
  }
  if (slug === 'golden-bat') {
    switch (name) {
      case 'alpine fortress': return emit(Timing.ON_PLAY,
        { type: Kind.REVEALED_CARD_CHOICE, cardChoice: 'SHUFFLE_ANY_FROM_DISCARD', waitForChoice: true },
        draw(2), move(Target.SELF, 4));
      case 'arrive just in time': return emit(Timing.ON_PLAY, { type: Kind.PLACE, target: Target.SELF });
      case 'insight of the ancients': return emit(Timing.AFTER_COMBAT, { type: Kind.RECOVER_RANDOM_DISCARD, when: won });
      case 'sight beyond sight': return emit(Timing.AFTER_COMBAT,
        { type: Kind.DECK_TOP_PICK, opponentDeckOrder: 'TOP', viewCount: 3,
          text: 'Верните карты на верх колоды соперника в выбранном порядке.' });
      case 'a punch to shake the earth': return emit(Timing.AFTER_COMBAT,
        { ...damage(Target.OPPONENT_FIGHTERS_IN_ZONE, 1), when: lost },
        { ...damage(Target.OPPONENT_FIGHTERS_IN_ZONE, 2), when: won });
      case 'like a flash of golden light': return [
        ...emit(Timing.DURING_COMBAT, { ...set(4), when: { kind: 'LEFT_START_ZONE' } }),
        ...emit(Timing.AFTER_COMBAT, move(Target.SELF, 5)),
      ];
      case 'terrifying roar': return emit(Timing.ON_REVEAL, { type: Kind.IMMOBILIZE, target: Target.EACH_FIGHTER });
      case 'vaporizing eyebeams': return emit(Timing.AFTER_COMBAT,
        { type: Kind.DISCARD, target: Target.OPPONENT_PLAYER, value: 1 });
    }
  }
  if (slug === 'chupacabra') {
    switch (name) {
      case 'blood in the air': return emit(Timing.DURING_COMBAT,
        { type: Kind.BOOST, optional: true, when: { kind: 'WON_COMBAT_THIS_TURN' } });
      case 'feeding': {
        const when = { kind: 'HEALTH_AT_MOST', fighterName: 'Chupacabra', value: 7 } as const;
        return emit(Timing.AFTER_COMBAT, { ...gain(), when }, { ...heal('Chupacabra', 1), when });
      }
      case 'ravenous lunge': return emit(Timing.AFTER_COMBAT,
        { ...heal('Chupacabra', 1), when: lost }, { ...heal('Chupacabra', 2), when: won });
      case 'the more they struggle': return emit(Timing.DURING_COMBAT, { type: Kind.SET_VALUE, opposingPrintedMultiplier: 2 });
      case 'tooth and tail': return emit(Timing.AFTER_COMBAT, {
        ...damage(Target.ANY_ADJACENT_FIGHTER, 1), optional: true, maxTargets: 2, healPerDamage: true,
      });
      case 'traveler of the night': return emit(Timing.ON_PLAY, { ...move(Target.SELF, 4), canPassThroughEnemies: true }, gain());
      case 'unsettle': return emit(Timing.ON_PLAY, {
        type: Kind.CHOOSE_ONE, when: { kind: 'HAS_ENEMY_IN_ZONE' }, text: 'Потревожить соперника в зоне Чупакабры',
        options: [
          { label: 'Соперник сбрасывает одну карту', effects: emit(Timing.ON_PLAY,
            { type: Kind.OPPONENT_DISCARD, value: 1 }) },
          { label: 'Получить 2 урона, соперник сбрасывает две карты', effects: emit(Timing.ON_PLAY,
            damage(Target.SELF, 2), { type: Kind.OPPONENT_DISCARD, value: 2 }) },
        ],
      });
    }
  }
  if (slug === 'blackbeard') {
    const ransom = (timing: Timing, cost: number, effect: Entry, afterRansom?: CardEffect[]): CardEffect[] =>
      emit(timing, { type: Kind.BLACKBEARD_RANSOM, ransomCost: cost,
        ransomEffect: { ...emit(timing, effect)[0], id: `${emit(timing, effect)[0].id}:effect:${effect.type}` }, afterRansom });
    switch (name) {
      case 'a brace of primed pistols': return ransom(Timing.AFTER_COMBAT, 2,
        { ...damage(Target.OPPONENT_FIGHTERS_IN_ZONE, 3, 'Blackbeard'), chooseTarget: true });
      case 'avast ye!': return [
        ...ransom(Timing.ON_REVEAL, 1, { type: Kind.DISCARD, target: Target.OPPONENT_PLAYER, value: 1 }),
        ...ransom(Timing.AFTER_COMBAT, 1, damage(Target.OPPONENT_FIGHTERS_IN_ZONE, 1, 'Blackbeard')),
      ];
      case 'fearsome and calculating': return ransom(Timing.ON_REVEAL, 1,
        { type: Kind.REVEALED_CARD_CHOICE, cardChoice: 'DISCARD_FROM_OPPONENT_HAND' });
      case 'give no quarter': return [
        ...emit(Timing.DURING_COMBAT, { ...set(5), when: { kind: 'OPPONENT_IS_FLANKED' } }),
        ...ransom(Timing.AFTER_COMBAT, 1, gain()),
      ];
      case 'parley': return ransom(Timing.ON_REVEAL, 2, { type: Kind.CANCEL_EFFECTS });
      case "queen anne's revenge": return emit(Timing.DURING_COMBAT, { type: Kind.BLACKBEARD_RANSOM });
      case 'scourge of the seven seas': {
        const [gainAction] = ransom(Timing.ON_PLAY, 1, gain());
        const [summon] = ransom(Timing.ON_PLAY, 1,
          { type: Kind.RETURN_DEFEATED, fighterName: 'Sea Dog', optional: false, repositionIfAllAlive: true },
          [{ ...gainAction, id: `${gainAction.id}:gain` }]);
        return ransom(Timing.ON_PLAY, 1, heal('Blackbeard', 2), [{ ...summon, id: `${summon.id}:summon` }]);
      }
      case 'light the fuse': return emit(Timing.AFTER_COMBAT,
        move(Target.SELF, 2), damage(Target.FIGHTERS_ADJACENT_TO_SELF, 1));
      case 'plunder': return emit(Timing.ON_PLAY, { ...move(Target.EACH_OWN_FIGHTER, 3), canPassThroughEnemies: true },
        { type: Kind.CHANGE_EXPANSION_COUNTER, expansionCounter: 'doubloons', value: 1 });
      case 'show a leg!': return emit(Timing.AFTER_COMBAT,
        { type: Kind.RETURN_DEFEATED, fighterName: 'Sea Dog', zoneFighterName: 'Blackbeard',
          optional: false, repositionIfAllAlive: true });
    }
  }
  if (slug === 'loki') {
    const ownTrick = { kind: 'IS_TRICK_OWNER' } as const;
    const borrowedTrick = { ...ownTrick, negate: true };
    const opposingTrick = { kind: 'OPPONENT_PLAYED_TRICK' } as const;
    const trick = (operation: Entry['trickOperation'], when?: Entry['when']): Entry =>
      ({ type: Kind.LOKI_TRICK, trickOperation: operation, when });
    switch (name) {
      case 'god of mischief': return emit(Timing.ON_REVEAL,
        { type: Kind.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'ignore', when: opposingTrick },
        { type: Kind.CANCEL_EFFECTS, when: { ...opposingTrick, negate: true } });
      case 'laevateinn': return emit(Timing.DURING_COMBAT, trick('REVEAL_HAND'));
      case 'looking for trouble': return emit(Timing.ON_REVEAL,
        { type: Kind.REVEALED_CARD_CHOICE, cardChoice: 'REPLACE_OPPOSING_DEFENSE' });
      case 'malicious flyting': return emit(Timing.AFTER_COMBAT,
        { ...draw(1), when: { ...opposingTrick, negate: true } }, { ...draw(2), when: opposingTrick });
      case 'ragnarök': return emit(Timing.DURING_COMBAT, {
        type: Kind.VALUE_PER_COUNT, count: { source: 'TRICKS_IN_OPPONENT_HAND' }, value: 3,
      });
      case 'shapershifter': return emit(Timing.DURING_COMBAT, {
        type: Kind.CHOOSE_ONE, options: [
          { label: 'Прибавить число карт в руке соперника', effects: emit(Timing.DURING_COMBAT, {
            type: Kind.VALUE_PER_COUNT, count: { source: 'OPPONENT_HAND_SIZE' }, value: 1,
          }) },
          { label: 'Получить действие', effects: emit(Timing.DURING_COMBAT, gain()) },
        ],
      });
      case "trick: freyja's rescue": return [
        ...emit(Timing.DURING_COMBAT, trick('SWAP_VALUES', ownTrick)),
        ...emit(Timing.AFTER_COMBAT, trick('HEAL_OWNER', borrowedTrick)),
      ];
      case "trick: sindri's bet": return [
        ...emit(Timing.DURING_COMBAT, trick('SINDRI_BET', ownTrick)),
        ...emit(Timing.AFTER_COMBAT, trick('RECOVER_OWNER_DISCARD', borrowedTrick)),
      ];
      case "trick: svadilfari's lure": return emit(Timing.ON_PLAY,
        { type: Kind.PLACE, placeAdjacentTo: 'Loki', target: Target.ALL_ENEMIES, chooseTarget: true, when: ownTrick },
        trick('DISCARD_BORROWER', borrowedTrick));
      case "trick: baldr's downfall": return emit(Timing.AFTER_COMBAT,
        { ...draw(1), when: ownTrick }, { ...damage(Target.OWN_HERO, 2), when: borrowedTrick });
      case 'underhanded': return emit(Timing.DURING_COMBAT,
        { ...set(6), when: { kind: 'OPPONENT_HAS_MORE_CARDS' } });
    }
  }
  if (slug === 'pandora') {
    switch (name) {
      case "aphrodite's beauty": return [
        ...emit(Timing.ON_REVEAL, { type: Kind.CANCEL_EFFECTS }),
        ...emit(Timing.AFTER_COMBAT, { ...heal('Pandora', 1), count: miseries }),
      ];
      case "hera's curiosity": return [
        ...emit(Timing.DURING_COMBAT, { type: Kind.VALUE_PER_COUNT, count: miseries, value: 1 }),
        ...emit(Timing.AFTER_COMBAT, { type: Kind.REVEALED_CARD_CHOICE, cardChoice: 'INSPECT_OPPONENT_HAND' }),
      ];
      case 'hindsight': return emit(Timing.AFTER_COMBAT,
        { type: Kind.REVEALED_CARD_CHOICE, cardChoice: 'RECOVER_ON_TOP_FROM_DISCARD', when: won });
      case "zeus's mischief": return emit(Timing.ON_PLAY, { ...draw(1), count: miseries },
        { ...move(Target.ALL_ENEMIES, 1), chooseTarget: true }, gain());
      case 'spite': return emit(Timing.AFTER_COMBAT, damage(Target.FIGHTERS_ADJACENT_TO_SELF, 1));
    }
  }
  return undefined;
}
