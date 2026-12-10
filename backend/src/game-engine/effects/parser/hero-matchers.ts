import {
  EffectCondition,
  EffectTarget,
  EffectType,
} from '../../models/card.model';
import { Draft, parseFighterRef } from './parser.types';

export function matchCobbleAndFog(text: string): Draft[] | null {
  const onFog: EffectCondition = { kind: 'ON_FOG' };
  if (/^Return a defeated Sister to any space in Dracula's zone\.?$/i.test(text)) {
    return [{ type: EffectType.RETURN_DEFEATED, fighterName: 'Sister', zoneFighterName: 'Dracula', optional: false }];
  }
  if (/^You may discard any number of cards from your hand\. This card's value is \+1 for each card you discard\.?$/i.test(text)) {
    return [{ type: EffectType.DISCARD_FOR_VALUE }];
  }
  if (/^Return your opponent's attack card to their hand\. Look at their hand and choose an attack or versatile card for them to play\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'REPLACE_ATTACK' }];
  }
  if (/^This card's value is \+1 for each Sister in the same zone as the opposing fighter\.?$/i.test(text)) {
    return [{ type: EffectType.VALUE_PER_COUNT, count: { source: 'NAMED_ALLIES_IN_OPPONENT_ZONE', namePrefix: 'Sister' } }];
  }
  if (/^Add the BOOST value from your opponent's attack card to the defense value of this card\.?$/i.test(text)) {
    return [{ type: EffectType.MODIFY_DEFENSE, opposingCardValue: 'boost' }];
  }
  if (/^Deal 1 damage to all opposing fighters adjacent to Dracula\. Dracula recovers 1 health for each damage dealt\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, value: 1, target: EffectTarget.ENEMIES_ADJACENT_TO_SELF, healPerDamage: true }];
  }
  if (/^Move any fighter up to 2 spaces\. After moving, deal 1 damage to the moved fighter for each Sister adjacent to them\.?$/i.test(text)) {
    return [{ type: EffectType.MOVE, value: 2, target: EffectTarget.ANY_FIGHTER, damagePerAdjacentAlly: 'Sister' }];
  }
  if (/^If you won the combat, place Dracula in any space adjacent to the opposing fighter\.?$/i.test(text)) {
    return [{ type: EffectType.PLACE, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Dracula',
      placeAdjacentToOpponent: true, when: { kind: 'WON_COMBAT' } }];
  }
  if (/^Draw 3 cards, then choose 2 cards from your hand and put them on top of your deck in any order\.?$/i.test(text)) {
    return [{ type: EffectType.DRAW_CARD, value: 3 }, { type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'STACK_FROM_HAND', value: 2 }];
  }
  if (/^Your opponent may choose to discard 1 card\. If they do not, you may move each fog token to any other space\.?$/i.test(text)) {
    return [{ type: EffectType.OPPONENT_DISCARD, value: 1, optional: true, moveFogOnDecline: true }];
  }
  if (/^Move 1 fog token up to 2 spaces, then your opponent moves a different fog token up to 2 spaces\.?$/i.test(text)) {
    return [{ type: EffectType.MOVE_FOG, fogMove: { distance: 2, different: true } }];
  }
  if (/^If Invisible Man is on a space with a fog token, all opposing fighters on spaces with fog tokens take 1 damage\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, value: 1, target: EffectTarget.ENEMIES_ON_FOG, when: onFog }];
  }
  if (/^If Invisible Man started this turn on a space with a fog token, this card's value is 5 instead\.?$/i.test(text)) {
    return [{ type: EffectType.SET_VALUE, value: 5, when: { kind: 'STARTED_ON_FOG' } }];
  }
  if (/^The value of your opponent's attack or defense is 0 and cannot be changed by card effects\.?$/i.test(text)) {
    return [{ type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'zero' }];
  }
  const opponentMove = /^Your opponent then moves a fog token up to ([23]) spaces\.?$/i.exec(text);
  if (opponentMove) return [{ type: EffectType.MOVE_FOG, fogMove: { distance: Number(opponentMove[1]), opponent: true } }];
  if (/^If Invisible Man is on a space with a fog token, deal 2 damage to any one opposing fighter\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, target: EffectTarget.ALL_ENEMIES, value: 2, chooseTarget: true, when: onFog }];
  }
  if (/^Move 1 fog token to a space without a fighter, then place Invisible Man on that space\.?$/i.test(text)) {
    return [{ type: EffectType.MOVE_FOG, fogMove: { bringFighter: true } }];
  }
  if (/^Deal 1 damage to one adjacent fighter\. If Invisible Man is on a space with a fog token, deal 3 damage instead\. Your opponent then moves a fog token up to 2 spaces\.?$/i.test(text)) {
    return [
      { type: EffectType.DAMAGE, target: EffectTarget.ANY_ADJACENT_FIGHTER, value: 1, when: { ...onFog, negate: true } },
      { type: EffectType.DAMAGE, target: EffectTarget.ANY_ADJACENT_FIGHTER, value: 3, when: onFog },
      { type: EffectType.MOVE_FOG, fogMove: { distance: 2, opponent: true } },
    ];
  }
  if (/^If Invisible Man is on a space with a fog token, move that fog token to another space\.?$/i.test(text)) {
    return [{ type: EffectType.MOVE_FOG, fogMove: { fromFighter: true }, when: onFog }];
  }
  if (/^Recover 1 health\. Remove Invisible Man from the board\. At the start of your next turn, place Invisible Man in any space\.?$/i.test(text)) {
    return [{ type: EffectType.HEAL, value: 1 }, { type: EffectType.VANISH_FIGHTER },
      { type: EffectType.END_TURN, when: { kind: 'FIRST_ACTION' } }];
  }
  if (/^move Invisible Man to a space with a fog token\.?$/i.test(text)) return [{ type: EffectType.PLACE_ON_FOG }];
  const fogDistance = /^move 1 fog token up to ([23]) spaces\.?$/i.exec(text);
  if (fogDistance) return [{ type: EffectType.MOVE_FOG, fogMove: { distance: Number(fogDistance[1]) } }];
  if (/^move 1 fog token to another space\.?$/i.test(text)) return [{ type: EffectType.MOVE_FOG, fogMove: {} }];
  return null;
}

export function matchOngoing(text: string): Draft | undefined {
  if (
    /^At the start of your turn, the Leshen recovers 1 health\.\s*Discard this card at the end of your turn if there are no Wolves in the Leshen's zone\.?$/i.test(
      text,
    )
  ) {
    return { type: EffectType.ONGOING_SCHEME, ongoingKind: 'LESHEN_STRENGTH_OF_THE_PACK' };
  }
  return undefined;
}

export function matchReserveHeroes(text: string): Draft[] | null {
  // Alice: Jaws That Bite
  const adjAnyNamed = /^Deal (\d+) damage to any one fighter adjacent to ([\w.' ]+?)\.?$/i.exec(text);
  if (adjAnyNamed) {
    return [{
      type: EffectType.DAMAGE,
      target: EffectTarget.ANY_ADJACENT_FIGHTER,
      fighterName: adjAnyNamed[2].trim(),
      value: Number(adjAnyNamed[1]),
    }];
  }
  // Alice: Snicker-Snack
  if (/^If you won the combat, look at your opponent's hand and choose 1 card for them to discard\.?$/i.test(text)) {
    return [{
      type: EffectType.REVEALED_CARD_CHOICE,
      cardChoice: 'DISCARD_FROM_OPPONENT_HAND',
      when: { kind: 'WON_COMBAT' },
    }];
  }
  // Bigfoot & Angel: Disengage
  if (/^Choose an empty space in this fighter's zone\.\s*Place this fighter in that space\.?$/i.test(text)) {
    return [{ type: EffectType.PLACE, target: EffectTarget.SELF, zoneSelf: true }];
  }
  // Bigfoot (Crash Through the Trees, Hoax, Jackalope Horns) & Angel (Five by Five):
  // Move + pass through opposing fighters (+ optional Jackalope Horns follow-up damage)
  const moveThroughOpponents =
    /^Move ([\w.' ]+?) up to (\d+) spaces?\.\s*(?:You may move [\w.' ]+?|He may move|She may move|They may move) through (?:spaces containing )?opposing fighters\.(?:\s*Then,?\s*deal (\d+) damage to any one fighter adjacent to ([\w.' ]+?)\.)?$/i.exec(
      text,
    );
  if (moveThroughOpponents) {
    const moveDraft: Draft = {
      type: EffectType.MOVE,
      value: Number(moveThroughOpponents[2]),
      optional: true,
      canPassThroughEnemies: true,
      ...parseFighterRef(moveThroughOpponents[1]),
      ...(moveThroughOpponents[3] ? { waitForChoice: true } : {}),
    };
    if (moveThroughOpponents[3] && moveThroughOpponents[4]) {
      return [
        moveDraft,
        {
          type: EffectType.DAMAGE,
          target: EffectTarget.ANY_ADJACENT_FIGHTER,
          fighterName: moveThroughOpponents[4].trim(),
          value: Number(moveThroughOpponents[3]),
        },
      ];
    }
    return [moveDraft];
  }
  // Bigfoot: Savagery
  const wonAdjAll = /^If you won the combat, deal (\d+) damage to each fighter adjacent to ([\w.' ]+?)\.?$/i.exec(text);
  if (wonAdjAll) {
    return [{
      type: EffectType.DAMAGE,
      target: EffectTarget.FIGHTERS_ADJACENT_TO_SELF,
      fighterName: wonAdjAll[2].trim(),
      value: Number(wonAdjAll[1]),
      when: { kind: 'WON_COMBAT' },
    }];
  }
  // Angel: Brooding
  const lostOppTakes = /^If you lost the combat, the opposing fighter takes (\d+) damage\.?$/i.exec(text);
  if (lostOppTakes) {
    return [{
      type: EffectType.DAMAGE,
      target: EffectTarget.OPPOSING_FIGHTER,
      value: Number(lostOppTakes[1]),
      when: { kind: 'LOST_COMBAT' },
    }];
  }
  // Angel: Killer of the Dead
  const adjOneEnemy = /^Deal (\d+) damage to one opposing fighter adjacent to ([\w.' ]+?)\.?$/i.exec(text);
  if (adjOneEnemy) {
    const who = adjOneEnemy[2].trim();
    return [{
      type: EffectType.DAMAGE,
      target: EffectTarget.ADJACENT_ENEMY,
      ...(!/^your fighter$/i.test(who) ? { fighterName: who } : {}),
      value: Number(adjOneEnemy[1]),
      chooseTarget: true,
    }];
  }
  // Angel: The Rogue Slayer (and generic "adjacent to your fighter" e.g. Wily Fighting)
  const adjEachEnemy = /^Deal (\d+) damage to each opposing fighter adjacent to ([\w.' ]+?)\.?$/i.exec(text);
  if (adjEachEnemy) {
    const who = adjEachEnemy[2].trim();
    return [{
      type: EffectType.DAMAGE,
      target: EffectTarget.ENEMIES_ADJACENT_TO_SELF,
      ...(!/^your fighter$/i.test(who) ? { fighterName: who } : {}),
      value: Number(adjEachEnemy[1]),
    }];
  }
  // Ancient Leshen: Harrying strike
  const perOwnAdj = /^Add \+?(\d+) to this card's value for each of your fighters adjacent to the opposing fighter\.?$/i.exec(text);
  if (perOwnAdj) {
    return [{
      type: EffectType.VALUE_PER_COUNT,
      count: { source: 'ALLIES_ADJACENT_TO_OPPONENT', per: Number(perOwnAdj[1]) },
    }];
  }
  // Ancient Leshen: Nature abounds
  const drawPerOwnAdj = /^Draw (\d+) cards? for each of your fighters adjacent to the opposing fighter\.?$/i.exec(text);
  if (drawPerOwnAdj) {
    return [{
      type: EffectType.DRAW_CARD,
      count: { source: 'ALLIES_ADJACENT_TO_OPPONENT', per: Number(drawPerOwnAdj[1]) },
    }];
  }
  // Ancient Leshen: Planted feet
  if (/^If your fighter hasn't left their space this turn, draw 1 card\.?$/i.test(text)) {
    return [{
      type: EffectType.DRAW_CARD,
      value: 1,
      when: { kind: 'MOVED_THIS_TURN', negate: true },
    }];
  }
  // Ancient Leshen: Primeval guardian
  if (/^Your opponent discards the top card of their deck\.\s*Add its BOOST value to their card's value\.?$/i.test(text)) {
    return [{ type: EffectType.BOOST, boostSource: 'OPPONENT_DECK_TOP' }];
  }
  // Ancient Leshen: Primeval slam
  if (/^Summon a Wolf in the Leshen's zone\.\s*Then,?\s*move each Wolf up to (\d+) spaces?\.?$/i.test(text)) {
    const m = /up to (\d+) spaces?/i.exec(text)!;
    return [
      { type: EffectType.RETURN_DEFEATED, fighterName: 'Wolf', zoneFighterName: 'Ancient Leshen', optional: false },
      { type: EffectType.MOVE, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Wolf', value: Number(m[1]), optional: true },
    ];
  }
  // Ancient Leshen: Strength of the pack immediate text
  if (/^Summon a Wolf in the Leshen's zone\.?$/i.test(text)) {
    return [{ type: EffectType.RETURN_DEFEATED, fighterName: 'Wolf', zoneFighterName: 'Ancient Leshen', optional: false }];
  }
  // Ancient Leshen: Vanish into murder
  if (
    /^Deal 1 damage to each opposing fighter in the Leshen's zone\.\s*Remove the Leshen from the board\.\s*At the start of your next turn, place the Leshen in any space\.\s*Then,?\s*draw 1 card\.?$/i.test(
      text,
    )
  ) {
    return [
      { type: EffectType.DAMAGE, target: EffectTarget.OPPONENT_FIGHTERS_IN_ZONE, zoneFighterName: 'Ancient Leshen', value: 1 },
      { type: EffectType.VANISH_FIGHTER, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Ancient Leshen', drawAfterReturn: 1 },
    ];
  }
  return null;
}

export function boostedWith(text: string): Draft | undefined {
  if (/^BOOSTED WITH: If it's your turn, gain 1 action\.?$/i.test(text)) {
    return { type: EffectType.GAIN_ACTION, value: 1, when: { kind: 'IS_OWN_TURN' } };
  }
  if (/^BOOSTED WITH: Look at an opponent's hand and choose a card for them to discard\.?$/i.test(text)) {
    return { type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'DISCARD_FROM_OPPONENT_HAND' };
  }
  if (/^BOOSTED WITH: Houdini recovers 2 health\.?$/i.test(text)) {
    return { type: EffectType.HEAL, value: 2, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Houdini' };
  }
  if (/^BOOSTED WITH: Deal 2 damage to any fighter\.?$/i.test(text)) {
    return { type: EffectType.DAMAGE, value: 2, target: EffectTarget.ANY_FIGHTER };
  }
  if (/^BOOSTED WITH: Draw 1 card\.?$/i.test(text)) {
    return { type: EffectType.DRAW_CARD, value: 1 };
  }
  return undefined;
}

export function matchJekyllAndYennenga(text: string): Draft[] | null {
  const form = /^(?:Transform (?:to|into)) (Dr\. Jekyll|Mr\. Hyde)\.?$/i.exec(text);
  if (form) return [{ type: EffectType.TRANSFORM_JEKYLL, value: /^Mr/i.test(form[1]) ? 1 : 0 }];
  const duality = /^If you are (Dr\. Jekyll|Mr\. Hyde) and playing this card to (defend|attack), this card's value is (\d+) instead\.?$/i.exec(text);
  if (duality) return [{ type: EffectType.SET_VALUE, value: Number(duality[3]), when: {
    kind: duality[2].toLowerCase() === 'attack' ? 'IS_ATTACKING' : 'IS_DEFENDING', fighterName: duality[1],
  } }];
  if (/^You may discard Dr\. Jekyll cards\. Add 2 to this card's value for each card discarded\.?$/i.test(text)) {
    return [{ type: EffectType.DISCARD_FOR_VALUE, discardBanner: 'Dr. Jekyll', value: 2 }];
  }
  if (/^Place Mr\. Hyde in any space in his zone\. Mr\. Hyde deals 2 damage to all adjacent fighters\.?$/i.test(text)) {
    return [{ type: EffectType.PLACE, target: EffectTarget.SELF, zoneFighterName: 'Mr. Hyde', damageAdjacentAfterPlace: 2 }];
  }
  if (/^Place Mr\. Hyde in any space in his zone\.?$/i.test(text)) {
    return [{ type: EffectType.PLACE, target: EffectTarget.SELF, fighterName: 'Mr. Hyde', zoneFighterName: 'Mr. Hyde' }];
  }
  if (/^Mr\. Hyde deals 2 damage to all adjacent fighters\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, target: EffectTarget.FIGHTERS_ADJACENT_TO_SELF, value: 2 }];
  }
  if (/^Draw a number of cards equal to the damage you were dealt\.?$/i.test(text)) {
    return [{ type: EffectType.DRAW_CARD, count: { source: 'DAMAGE_TAKEN' } }];
  }
  if (/^If your fighter is not in Yennenga's zone, the value of this card is a 4 instead\.?$/i.test(text)) {
    return [{ type: EffectType.SET_VALUE, value: 4, when: { kind: 'SHARES_ZONE_WITH_ALLY', fighterName: 'Yennenga', negate: true } }];
  }
  if (/^For each zone the opposing fighter is in, increase the value of this card by \+1\.?$/i.test(text)) {
    return [{ type: EffectType.VALUE_PER_COUNT, count: { source: 'OPPONENT_ZONES' } }];
  }
  if (/^If the opposing fighter is adjacent to Yennenga, deal them 2 damage\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, value: 2, target: EffectTarget.OPPOSING_FIGHTER,
      when: { kind: 'ADJACENT_TO_OPPONENT', fighterName: 'Yennenga' } }];
  }
  if (/^Each of your fighters recovers 1 health\.?$/i.test(text)) {
    return [{ type: EffectType.HEAL, value: 1, target: EffectTarget.ALL_ALLIES }];
  }
  if (/^VOLLEY: 3 ATK\.?$/i.test(text)) return [{ type: EffectType.BONUS_ATTACK, value: 3, bonusAttackName: 'Volley' }];
  if (/^Move Yennenga up to 5 spaces\. She may move through opposing fighters\. Then, deal 1 damage to each opposing fighter she moved through\.?$/i.test(text)) {
    return [{ type: EffectType.MOVE, target: EffectTarget.SELF, value: 5, optional: true, canPassThroughEnemies: true, damagePassed: 1 }];
  }
  if (/^Recover 2 health\. Draw up to 3 cards\. Keep one and put any others on the bottom of your deck in any order\.?$/i.test(text)) {
    return [{ type: EffectType.HEAL, value: 2 }, { type: EffectType.CHOOSE_ONE, optional: true, optionDrafts: [1, 2, 3].map(count => ({
      label: `Посмотреть карт: ${count}`, drafts: [{ type: EffectType.DECK_TOP_PICK, viewCount: count, pickCount: 1, deckRemainderToBottom: true }],
    })) }];
  }
  if (/^Reveal the top card of your deck\. Deal damage equal to its BOOST value to one adjacent fighter\. Put the card in your hand\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, target: EffectTarget.ANY_ADJACENT_FIGHTER, damageFromTopBoost: true }];
  }
  if (/^Your opponent may discard a card\. If they don't, return a defeated Archer to a space in Yennenga's zone\.?$/i.test(text)) {
    return [{ type: EffectType.OPPONENT_DISCARD, value: 1, optional: true, returnArcherOnDecline: true }];
  }
  if (/^You may return a defeated Archer to a space in the opposing fighter's zone\. If you do, that Archer is now the attacker\. If not, gain 1 action\.?$/i.test(text)) {
    return [{ type: EffectType.RETURN_DEFEATED, fighterName: 'Archer', optional: true, reviveAsAttacker: true }];
  }
  return null;
}
