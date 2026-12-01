import {
  EffectCondition,
  EffectTarget,
  EffectTiming,
  EffectType,
} from '../../models/card.model';
import {
  Draft,
  OptionDraft,
  isBasketDefenseText,
  spendRage,
  toNumber,
} from './parser.types';
import {
  matchCobbleAndFog,
  matchJekyllAndYennenga,
  matchReserveHeroes,
} from './hero-matchers';
import { parseSentence } from './sentence-matcher';

// ---------------------------------------------------------------------------
// CHOOSE_ONE — «Choose one[ effect][:|.] - опция - опция …»
// ---------------------------------------------------------------------------

/**
 * Распознаёт карты-«Choose one» с маркированным списком альтернативных
 * эффектов (Utility Belt, Technodrome, Riposte, Shapershifter, Looking Glass).
 * Каждая опция разбирается рекурсивно через parseSentence; нераспознанная →
 * UNSUPPORTED (label сохраняется для UI/лога).
 *
 * НЕ матчит: «Choose one of the fighters …» (выбор ЦЕЛИ, не альтернатив) и
 * «… do both: …» (Shrink — оба эффекта, не выбор).
 */
export function matchChooseOne(text: string): Draft | null {
  if (/\bdo both\b/i.test(text)) return null;
  // «Choose one:» | «Choose one effect:» | «Choose 2 different effects:»
  const m =
    /^choose (?:(one|two|three|\d+) (?:different )?effects?|(one))\s*[:.]\s*(.+)$/i.exec(text);
  if (!m) return null;

  const count = m[1] ? toNumber(m[1]) : 1;
  const remainder = m[3];

  // Опции разделены буллетами «-» / «•» (после clean переносы строк → пробелы);
  // у некоторых карт перед дефисом стоит запятая (Utility Belt).
  const labels = remainder
    .split(/\s*[-•]\s*/)
    .map((s) => s.replace(/,\s*$/, '').trim())
    .filter((s) => s.length > 0);

  // Меньше двух опций — это не список выбора, отдаём на обычный разбор.
  if (labels.length < 2) return null;

  const optionDrafts: OptionDraft[] = labels.map((label) => ({
    label,
    drafts: parseSentence(label) ?? [{ type: EffectType.UNSUPPORTED }],
  }));

  return { type: EffectType.CHOOSE_ONE, chooseCount: count, optionDrafts };
}

// ---------------------------------------------------------------------------
// «Do both: - … - …» — плоская последовательность (НЕ выбор)
// ---------------------------------------------------------------------------

/**
 * Распознаёт «Do both: -опция -опция» — оба под-эффекта применяются (в отличие
 * от CHOOSE_ONE). Каждый буллет разбирается рекурсивно через parseSentence;
 * нераспознанный → UNSUPPORTED-draft (плюс в отчёт покрытия).
 *
 * Допустимы префиксы перед «do both» («Choose one effect. If …, do both: …»):
 * берём хвост после «do both:» — список под-эффектов.
 */
export function matchDoBoth(
  text: string,
): { drafts: Draft[]; unsupported: string[] } | null {
  const m = /\bdo both\s*:\s*(.+)$/i.exec(text);
  if (!m) return null;

  const labels = m[1]
    .split(/\s*[-•]\s*/)
    .map((s) => s.replace(/,\s*$/, '').trim())
    .filter((s) => s.length > 0);
  if (labels.length < 2) return null;

  const drafts: Draft[] = [];
  const unsupported: string[] = [];
  for (const label of labels) {
    const parsed = parseSentence(label);
    if (parsed) {
      drafts.push(...parsed);
    } else {
      drafts.push({ type: EffectType.UNSUPPORTED });
      unsupported.push(label);
    }
  }
  return { drafts, unsupported };
}

// ---------------------------------------------------------------------------
// Компаунд-матчеры (полный текст)
// ---------------------------------------------------------------------------

export function matchCompound(text: string): Draft[] | null {
  if (/^your fighter may swap spaces with an adjacent friendly fighter\.\s*if they do, the other fighter is now the defender\.?$/i.test(text)) {
    return [{ type: EffectType.SWAP_SPACES, target: EffectTarget.ADJACENT_ALLY, optional: true, replaceDefenderOnSwap: true }];
  }
  const moveThroughSidekicks = /^move ([\w.' ]+?) up to (\d+) spaces?\.\s*she may move through sidekicks\.\s*then,\s*(choose one:.+)$/i.exec(text);
  if (moveThroughSidekicks) {
    const choice = matchChooseOne(moveThroughSidekicks[3]);
    if (choice) {
      return [{
        type: EffectType.MOVE, target: EffectTarget.NAMED_FIGHTER, fighterName: moveThroughSidekicks[1],
        value: Number(moveThroughSidekicks[2]), optional: true, canPassThroughEnemySidekicks: true,
      }, choice];
    }
  }
  if (/^Draw 3 cards\. Then, put a card in your hand on top of your deck\.?$/i.test(text)) {
    return [{ type: EffectType.DRAW_CARD, value: 3 }, { type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'STACK_FROM_HAND' }];
  }
  if (/^Houdini and Bess may swap spaces\. If they do, your other fighter is now in the combat\.?$/i.test(text)) {
    return [{ type: EffectType.SWAP_HOUDINI_COMBATANTS, optional: true }];
  }
  if (/^If your fighter was defeated, set their health to 4 instead and place them in any space\.?$/i.test(text)) {
    return [{ type: EffectType.HOUDINI_DEFEAT_RECOVERY, value: 4, uncancellable: true }];
  }
  if (/^You may return this card to your hand and choose a different card to play\. Resolve all effects on that card as normal\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'REPLACE_OWN_ATTACK', optional: true }];
  }
  if (/^You may BOOST this card twice\.?$/i.test(text)) {
    return Array.from({ length: 2 }, () => ({ type: EffectType.BOOST, boostSource: 'PLAYER_CHOICE_HAND', optional: true }));
  }
  if (/^Return one card you boosted with to your hand\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'RECOVER_COMBAT_BOOST' }];
  }
  if (/^Look at your opponent's hand and choose a card for them to discard\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'DISCARD_FROM_OPPONENT_HAND' }];
  }
  if (/^The value of your opponent's card is equal to its BOOST value\.?$/i.test(text)) {
    return [{ type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'boost' }];
  }
  if (/^You may deal 1 damage to an adjacent fighter\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, target: EffectTarget.ANY_ADJACENT_FIGHTER, value: 1, optional: true }];
  }
  if (/^Draw cards equal to the amount of combat damage you took\.?$/i.test(text)) {
    return [{ type: EffectType.DRAW_CARD, count: { source: 'DAMAGE_TAKEN' } }];
  }
  if (/^Choose one of the fighters in the combat and move them up to 3 spaces\. They may move through their opposing fighters\.?$/i.test(text)) {
    return [{ type: EffectType.MOVE, target: EffectTarget.COMBAT_FIGHTER, value: 3, canPassThroughEnemies: true }];
  }
  if (/^If you won the combat, you may discard 2 cards to gain 1 action\.?$/i.test(text)) {
    return [{ type: EffectType.DISCARD_FOR_BENEFIT, value: 2, when: { kind: 'WON_COMBAT' } }];
  }
  if (/^You may discard 2 cards to deal 2 damage to an adjacent opposing fighter\.?$/i.test(text)) {
    return [{ type: EffectType.DISCARD_FOR_BENEFIT, value: 2, damageAdjacentAfterPlace: 2 }];
  }
  if (/^Place the Genie in any empty space\. Then, deal 1 damage to each adjacent fighter\.?$/i.test(text)) {
    return [{ type: EffectType.PLACE, target: EffectTarget.SELF, damageAdjacentAfterPlace: 1 }];
  }
  if (/^Gain 1 action and choose one effect:.*draw 5 cards.*your cards' values are 4 and cannot be changed.*each opponent discards 2 cards\.?$/i.test(text)) {
    return [
      { type: EffectType.GAIN_ACTION, value: 1 },
      { type: EffectType.CHOOSE_ONE, optionDrafts: [
        { label: 'Draw 5 cards', drafts: [{ type: EffectType.DRAW_CARD, value: 5 }] },
        { label: 'Your cards’ combat values are 4 this turn', drafts: [{ type: EffectType.FIX_TURN_CARD_VALUE, value: 4 }] },
        { label: 'Each opponent discards 2 cards', drafts: [{ type: EffectType.OPPONENTS_CHOOSE_DISCARD, value: 2 }] },
      ] },
    ];
  }
  if (/^If Sun Wukong played this card, summon a Clone in Sun Wukong's space, then place Sun Wukong in a space in his zone\.?$/i.test(text)) {
    return [{ type: EffectType.WUKONG_CLONE_SWAP }];
  }
  if (/^If your opponent played a defense card, TRICKED YOU\. TRICKED YOU: 4 ATK\.?$/i.test(text)) {
    return [{ type: EffectType.BONUS_ATTACK, value: 4, bonusAttackName: 'Tricked You',
      when: { kind: 'OPPONENT_PLAYED_DEFENSE' } }];
  }
  if (/^Any combat damage you would take is dealt to the opposing fighter instead\.?$/i.test(text)) {
    return [{ type: EffectType.REFLECT_COMBAT_DAMAGE }];
  }
  if (/^Your opponent may discard 1 card from their hand\. If they don't, ignore their card's value\.?$/i.test(text)) {
    return [{ type: EffectType.OFFER_DISCARD_TO_KEEP_DEFENSE }];
  }
  if (/^(?:If your opponent played a card, they may BOOST it|Your opponent may BOOST their (?:attack|card))\.?$/i.test(text)) {
    return [{ type: EffectType.BOOST, boostSource: 'OPPONENT_CHOICE_HAND', optional: true }];
  }
  if (/^Sun Wukong recovers 1 health for each Clone on the board\.?$/i.test(text)) {
    return [{ type: EffectType.HEAL, target: EffectTarget.SELF, count: { source: 'LIVING_CLONES' } }];
  }
  if (/^Take an OX FORM, TORTOISE FORM, or PHOENIX FORM from your discard pile and return it to your hand\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'RECOVER_WUKONG_FORM' }];
  }
  if (/^For each other friendly fighter adjacent to the opposing fighter, increase the value of this card by \+1\.?$/i.test(text)) {
    return [{ type: EffectType.VALUE_PER_COUNT, count: { source: 'FRIENDLY_ADJACENT_TO_OPPONENT' } }];
  }
  if (/^Look at an opponent's hand and choose a card\. Put that card on the bottom of their deck\. You each draw 1 card\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'BOTTOM_FROM_OPPONENT_HAND' }];
  }
  const cobbleAndFog = matchCobbleAndFog(text);
  if (cobbleAndFog) return cobbleAndFog;
  const roster = matchJekyllAndYennenga(text);
  if (roster) return roster;
  const reserve = matchReserveHeroes(text);
  if (reserve) return reserve;
  const third: EffectCondition = { kind: 'THIRD_ACTION' };
  if (/^BLOODY REPRISE: 0 ATK\s*\|\s*If your opponent played a card against BLOODY REQUIEM, this attack's value is that card's printed value\.?$/i.test(text)) {
    return [{ type: EffectType.BONUS_ATTACK, value: 0, opposingCardValue: 'printed', bonusAttackName: 'Bloody Reprise' }];
  }
  if (/^You may increase or decrease the value of this card by 1\.?$/i.test(text)) {
    return [{ type: EffectType.CHOOSE_ONE, optional: true, optionDrafts: [
      { label: 'Увеличить значение на 1', drafts: [{ type: EffectType.MODIFY_VALUE, value: 1 }] },
      { label: 'Уменьшить значение на 1', drafts: [{ type: EffectType.MODIFY_VALUE, value: -1 }] },
    ] }];
  }
  if (/^If the value of this card matches your opponent's card, draw 1 card and the opposing fighter takes 2 damage\.?$/i.test(text)) {
    const when: EffectCondition = { kind: 'MATCHED_COMBAT_VALUES' };
    return [
      { type: EffectType.DRAW_CARD, value: 1, when },
      { type: EffectType.DAMAGE, target: EffectTarget.OPPOSING_FIGHTER, value: 2, when },
    ];
  }
  if (/^If this is your third action(?: this turn)?, recover 3 health\.?$/i.test(text)) {
    return [{ type: EffectType.HEAL, value: 3, target: EffectTarget.SELF, when: third }];
  }
  if (/^If this is your third action(?: this turn)?, draw 1 card\.?$/i.test(text)) {
    return [{ type: EffectType.DRAW_CARD, value: 1, when: third }];
  }
  if (/^If this is your third action this turn, this card's value is 7 instead\.?$/i.test(text)) {
    return [{ type: EffectType.SET_VALUE, value: 7, when: third }];
  }
  if (/^If Bloody Mary shares no zones with the space she started in this turn, this card's value is 6 instead\.?$/i.test(text)) {
    return [{ type: EffectType.SET_VALUE, value: 6, when: { kind: 'LEFT_START_ZONE', fighterName: 'Bloody Mary' } }];
  }
  if (/^The value of this card is equal to the printed value of your opponent's card\.?$/i.test(text)) {
    return [{ type: EffectType.SET_VALUE, opposingCardValue: 'printed' }];
  }
  if (/^You may place Bloody Mary in any empty space adjacent to the opposing fighter\.?$/i.test(text)) {
    return [{ type: EffectType.PLACE, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Bloody Mary',
      placeAdjacentToOpponent: true, optional: true }];
  }
  if (/^Look at an opponent's hand and choose a card\. Your opponent may discard it\. If they don't, their hero takes damage equal to its BOOST value\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'CHOOSE_OPPONENT_DISCARD_OR_DAMAGE' }];
  }
  if (/^Draw 1 card, then choose an opponent\. They may choose to discard 1 card\. If they do not, draw 1 more card\.?$/i.test(text)) {
    return [{ type: EffectType.DRAW_CARD, value: 1 }, { type: EffectType.OPPONENT_DISCARD, value: 1,
      optional: true, drawOnDecline: 1 }];
  }
  const returnOutlaw = /^(Draw 1 card\. )?Return a defeated Outlaw(?: \(if any\))? to any space in Robin Hood's zone\.?$/i.exec(text);
  if (returnOutlaw) {
    return [
      ...(returnOutlaw[1] ? [{ type: EffectType.DRAW_CARD, value: 1 }] : []),
      { type: EffectType.RETURN_DEFEATED, fighterName: 'Outlaws', zoneFighterName: 'Robin Hood', optional: false },
    ];
  }
  if (/^Draw a number of cards equal to the amount of damage dealt to the opposing fighter\.?$/i.test(text)) {
    return [{ type: EffectType.DRAW_CARD, count: { source: 'DAMAGE_DEALT' } }];
  }
  if (/^Cancel all effects on your opponent's card and ignore its defense value\.?$/i.test(text)) {
    return [{ type: EffectType.CANCEL_EFFECTS }, { type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'ignore' }];
  }
  if (/^Your opponent discards 1 random card\. Add its BOOST value to this card's attack value\.?$/i.test(text)) {
    return [{ type: EffectType.BOOST, boostSource: 'OPPONENT_RANDOM_HAND' }];
  }
  const pelt: EffectCondition = { kind: 'BASKET_SYMBOL', basketSymbol: 'PELT', allowWildBasket: true };
  const wolfsbane: EffectCondition = { ...pelt, basketSymbol: 'WOLFSBANE' };
  const knife: EffectCondition = { ...pelt, basketSymbol: 'KNIFE' };
  if (/^Little Red recovers 2 health\. 🐺 Little Red recovers 4 health instead\.?$/iu.test(text)) {
    const recover: Draft = { type: EffectType.HEAL, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Little Red' };
    return [{ ...recover, value: 4, when: pelt }, { ...recover, value: 2, when: { ...pelt, negate: true } }];
  }
  if (/^🐺 Place Little Red in any space\. Gain 1 action\. ⚔️? Deal 2 damage to each opposing fighter in Little Red's zone\. 🌹 Draw 3 cards\.?$/iu.test(text)) {
    const branches: Array<{ label: string; when: EffectCondition; drafts: Draft[] }> = [
      { label: 'Шкура — переместить Красную Шапочку и получить действие', when: pelt, drafts: [
        { type: EffectType.PLACE, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Little Red' },
        { type: EffectType.GAIN_ACTION, value: 1 },
      ] },
      { label: 'Нож — нанести 2 урона врагам в зоне', when: knife, drafts: [
        { type: EffectType.DAMAGE, target: EffectTarget.OPPONENT_FIGHTERS_IN_ZONE,
          zoneFighterName: 'Little Red', value: 2 },
      ] },
      { label: 'Аконит — взять 3 карты', when: wolfsbane, drafts: [
        { type: EffectType.DRAW_CARD, value: 3 },
      ] },
    ];
    return [
      ...branches.flatMap(({ when, drafts }) => drafts.map((draft) =>
        ({ ...draft, when: { ...when, allowWildBasket: false } }))),
      { type: EffectType.CHOOSE_ONE, when: { kind: 'BASKET_SYMBOL', basketSymbol: 'WILD' },
        optionDrafts: branches.map(({ label, drafts }) => ({ label, drafts })) },
    ];
  }
  if (/^⚔️? Deal 3 damage to the opposing fighter\.?$/iu.test(text)) {
    return [{ type: EffectType.DAMAGE, target: EffectTarget.OPPOSING_FIGHTER, value: 3, when: knife }];
  }
  if (/^⚔️? Your opponent discards 1 random card\. Add its BOOST value to this card's value\.?$/iu.test(text)) {
    return [{ type: EffectType.BOOST, boostSource: 'OPPONENT_RANDOM_HAND', when: knife }];
  }
  if (/^🐺 Draw 2 cards\.?$/iu.test(text)) {
    return [{ type: EffectType.DRAW_CARD, value: 2, when: pelt }];
  }
  if (/^Cancel all effects on your opponent's card\. 🌹 Also ignore the value of your opponent's card\.?$/iu.test(text)) {
    return [{ type: EffectType.CANCEL_EFFECTS },
      { type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'ignore', when: wolfsbane }];
  }
  if (isBasketDefenseText(text)) {
    return [{ type: EffectType.ALLOW_BASKET_DEFENSE, timing: EffectTiming.ON_PLAY }];
  }
  if (/^You may return this card to your hand\. 🌹 Instead, you may return the top card of your discard pile to your hand\.?$/iu.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'RECOVER_FROM_DISCARD',
      optional: true, recoverPlayedOrBasketTop: true }];
  }
  if (/^🐺 Deal damage to the opposing fighter equal to the printed value of their card\.?$/iu.test(text)) {
    return [{ type: EffectType.DAMAGE, target: EffectTarget.OPPOSING_FIGHTER, opposingCardValue: 'printed', when: pelt }];
  }
  if (/^RELENTLESS ASSAULT: 3 ATK$/i.test(text)) {
    return [{ type: EffectType.BONUS_ATTACK, value: 3, bonusAttackName: 'Relentless Assault' }];
  }
  if (/^if you lost the combat, your opponent gains 1 action\.?$/i.test(text)) {
    return [{ type: EffectType.GAIN_ACTION, value: 1, target: EffectTarget.OPPONENT_PLAYER,
      when: { kind: 'LOST_COMBAT' } }];
  }
  if (/^deal 2 damage to both fighters in the combat\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, value: 2, target: EffectTarget.COMBAT_FIGHTER }];
  }
  if (/^choose a card in your discard pile and return it to your hand\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'RECOVER_FROM_DISCARD' }];
  }
  if (/^move each of your fighters up to 3 spaces\.\s*they may move through opposing fighters\.?$/i.test(text)) {
    return [{ type: EffectType.MOVE, target: EffectTarget.EACH_OWN_FIGHTER, value: 3,
      optional: true, canPassThroughEnemies: true }];
  }
  if (/^if Patroclus is not defeated, gain 1 action\.?$/i.test(text)) {
    return [{ type: EffectType.GAIN_ACTION, value: 1, when: { kind: 'FIGHTER_ALIVE', fighterName: 'Patroclus' } }];
  }
  if (/^deal 2 damage to an opposing fighter in Achilles's? zone\.?$/i.test(text)) {
    return [{ type: EffectType.DAMAGE, value: 2, target: EffectTarget.OPPONENT_FIGHTERS_IN_ZONE,
      zoneFighterName: 'Achilles', chooseTarget: true }];
  }
  if (/^you may deal 2 damage to Patroclus\.\s*if you do, the value of this attack is 5 instead\.?$/i.test(text)) {
    return [{
      type: EffectType.CHOOSE_ONE, optional: true,
      when: { kind: 'FIGHTER_ALIVE', fighterName: 'Patroclus' },
      optionDrafts: [{
        label: 'Нанести Патроклу 2 урона и повысить значение атаки до 5',
        drafts: [
          { type: EffectType.DAMAGE, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Patroclus', value: 2 },
          { type: EffectType.SET_VALUE, value: 5 },
        ],
      }],
    }];
  }
  if (/^if Patroclus is not defeated, Achilles may swap spaces with him\.\s*if he does, Patroclus is now the defender\.?$/i.test(text)) {
    return [{
      type: EffectType.CHOOSE_ONE, optional: true,
      when: { kind: 'FIGHTER_ALIVE', fighterName: 'Patroclus' },
      optionDrafts: [{
        label: 'Поменять Ахиллеса и Патрокла местами',
        drafts: [{ type: EffectType.SWAP_SPACES, target: EffectTarget.NAMED_FIGHTER,
          fighterName: 'Patroclus', replaceDefenderOnSwap: true }],
      }],
    }];
  }
  if (/^gain 1 rage\.?$/i.test(text)) {
    return [{ type: EffectType.MODIFY_RAGE, value: 1 }];
  }
  if (/^this card's value is \+1 for each rage you have\.?$/i.test(text)) {
    return [{ type: EffectType.VALUE_PER_COUNT, count: { source: 'RAGE', per: 1 } }];
  }
  if (/^spend any amount of rage\.\s*this card's value is \+2 for each rage spent\.?$/i.test(text)) {
    return [{
      type: EffectType.CHOOSE_ONE, optional: true,
      optionDrafts: [1, 2, 3].map(cost => spendRage(cost, `Ярость −${cost}, значение карты +${2 * cost}`, [
        { type: EffectType.MODIFY_VALUE, value: 2 * cost },
      ])),
    }];
  }
  if (/^you may spend 2 rage to make this card's value 5 instead\.\s*you may spend 1 rage to BOOST this card\.?$/i.test(text)) {
    return [
      { type: EffectType.CHOOSE_ONE, optional: true, optionDrafts: [
        spendRage(2, 'Ярость −2, значение карты 5', [{ type: EffectType.SET_VALUE, value: 5 }]),
      ] },
      { type: EffectType.BOOST, boostSource: 'PLAYER_CHOICE_HAND', rageCost: 1,
        when: { kind: 'RAGE_AT_LEAST', value: 1 } },
    ];
  }
  if (/^spend any amount of rage\.\s*choose a different effect for each rage spent:/i.test(text) &&
      /draw 2 cards - move Beowulf up to 4 spaces - Beowulf recovers 2 health\.?$/i.test(text)) {
    const effects = [
      spendRage(1, 'Добрать 2 карты', [{ type: EffectType.DRAW_CARD, value: 2 }]),
      spendRage(1, 'Переместить Беовульфа до 4 клеток', [{
        type: EffectType.MOVE, value: 4, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Beowulf', optional: true,
      }]),
      spendRage(1, 'Восстановить Беовульфу 2 HP', [{
        type: EffectType.HEAL, value: 2, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Beowulf',
      }]),
    ];
    return [{
      type: EffectType.CHOOSE_ONE, optional: true,
      optionDrafts: [1, 2, 3].map(count => ({
        label: `Выбрать эффектов: ${count}`, requiredRage: count,
        drafts: [{ type: EffectType.CHOOSE_ONE, chooseCount: count, optionDrafts: effects }],
      })),
    }];
  }
  if (/^you may spend 2 rage to deal damage to the opposing fighter equal to the printed value of their card\.?$/i.test(text)) {
    return [{ type: EffectType.CHOOSE_ONE, optional: true, optionDrafts: [
      spendRage(2, 'Ярость −2, нанести урон по напечатанному значению', [{
        type: EffectType.DAMAGE, target: EffectTarget.OPPOSING_FIGHTER, opposingCardValue: 'printed',
      }]),
    ] }];
  }
  if (/^if you attacked a sidekick and won the combat, you may spend 3 rage to defeat that sidekick\.?$/i.test(text)) {
    return [{ type: EffectType.CHOOSE_ONE, optional: true, when: { kind: 'WON_ATTACK_AGAINST_SIDEKICK' },
      optionDrafts: [spendRage(3, 'Ярость −3, победить помощника', [
        { type: EffectType.DEFEAT_FIGHTER, target: EffectTarget.OPPOSING_FIGHTER },
      ])],
    }];
  }
  if (/^wiglaf deals 1 damage to each adjacent fighter\.\s*if beowulf was dealt damage this way, gain 1 action\.?$/i.test(text)) {
    return [
      { type: EffectType.DAMAGE, value: 1, target: EffectTarget.FIGHTERS_ADJACENT_TO_SELF },
      { type: EffectType.GAIN_ACTION, value: 1, when: { kind: 'NAMED_ALLIES_ADJACENT', allyNames: ['Wiglaf', 'Beowulf'] } },
    ];
  }
  if (/^wiglaf may swap spaces with beowulf\.?$/i.test(text)) {
    return [{ type: EffectType.CHOOSE_ONE, optional: true,
      when: { kind: 'FIGHTER_ALIVE', fighterName: 'Beowulf' },
      optionDrafts: [{
        label: 'Поменять Виглафа и Беовульфа местами',
        drafts: [{ type: EffectType.SWAP_SPACES, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Beowulf' }],
      }],
    }];
  }
  if (/^choose an opponent\.\s*they discard 1 random card\.\s*gain rage equal to its BOOST value\.?$/i.test(text)) {
    return [{ type: EffectType.RAGE_FROM_OPPONENT_DISCARD }];
  }
  if (/^choose an opponent and name a value\.\s*your opponent must choose and discard one card matching that attack or defense value\.\s*their hero takes damage equal to the BOOST value of the discarded card\.\s*if they do not have a card of the named value, they must reveal their hand instead\.?$/i.test(text)) {
    return [{ type: EffectType.CALL_OPPONENT_CARD_VALUE }];
  }
  const bringAdjacent = /^choose an opposing fighter in ([\w.' ]+?)'s zone\.\s*place them in any space adjacent to \1\.\s*gain (\d+) actions?\.?$/i.exec(text);
  if (bringAdjacent) {
    return [
      { type: EffectType.PLACE, target: EffectTarget.OPPONENT_FIGHTERS_IN_ZONE, placeAdjacentTo: bringAdjacent[1] },
      { type: EffectType.GAIN_ACTION, value: Number(bringAdjacent[2]) },
    ];
  }
  if (/^(?:choose an opponent\.\s*)?look at their hand and choose 1 card for them to discard\.?$/i.test(text)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'DISCARD_FROM_OPPONENT_HAND' }];
  }
  if (/^look at your opponent's hand\.\s*if you won the combat, shuffle one of their cards into their deck\.?$/i.test(text)) {
    return [
      { type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'SHUFFLE_FROM_OPPONENT_HAND', when: { kind: 'WON_COMBAT' } },
      { type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'INSPECT_OPPONENT_HAND', when: { kind: 'LOST_COMBAT' } },
    ];
  }
  const swapHero = /^choose an opponent\.\s*([\w.' ]+?) swaps spaces with their hero\.\s*deal (\d+) damage to that hero\.?$/i.exec(text);
  if (swapHero) {
    return [
      { type: EffectType.SWAP_SPACES, target: EffectTarget.OPPONENT_HERO, fighterName: swapHero[1] },
      { type: EffectType.DAMAGE, target: EffectTarget.OPPONENT_HERO, value: Number(swapHero[2]) },
    ];
  }
  const damageAndRecover =
    /^deal (\d+) damage to an adjacent fighter\.\s*if this defeats that fighter, return this card to your hand instead of discarding it\.?$/i.exec(text);
  if (damageAndRecover) {
    return [{
      type: EffectType.DAMAGE, target: EffectTarget.ANY_ADJACENT_FIGHTER,
      value: Number(damageAndRecover[1]), recoverSourceOnDefeat: true,
    }];
  }

  // «Draw 1 card. If you won the combat, draw 2 cards instead.»
  if (/^draw 1 card\.\s*if you won the combat,? draw 2 cards instead\.?$/i.test(text)) {
    return [
      { type: EffectType.DRAW_CARD, value: 1, when: { kind: 'LOST_COMBAT' } },
      { type: EffectType.DRAW_CARD, value: 2, when: { kind: 'WON_COMBAT' } },
    ];
  }

  // Winged Frenzy (S05)
  const frenzy =
    /^move each of your fighters up to (\d+) spaces?\.\s*you may move them through spaces containing opposing fighters\.\s*then, return a defeated ([\w.' ]+?) to any space in ([\w.' ]+?)'s zone\.?$/i.exec(
      text,
    );
  if (frenzy) {
    return [
      {
        type: EffectType.MOVE,
        value: Number(frenzy[1]),
        target: EffectTarget.EACH_OWN_FIGHTER,
        canPassThroughEnemies: true,
      },
      {
        type: EffectType.RETURN_DEFEATED,
        fighterName: frenzy[2].trim(),
        zoneFighterName: frenzy[3].trim(),
        optional: true,
      },
    ];
  }

  // «Discard the top card of your deck. Add its BOOST value to this card's value.»
  if (
    /^discard the top card of your deck\.\s*add its BOOST value to this card'?s(?: attack)? value\.?$/i.test(
      text,
    )
  ) {
    return [{ type: EffectType.BOOST, boostSource: 'SELF_DECK_TOP' }];
  }

  // «Your opponent discards 1 random card. Add its BOOST value to this card's value.»
  if (
    /^your opponent discards 1 random card\.\s*add its BOOST value to this card'?s value\.?$/i.test(
      text,
    )
  ) {
    return [{ type: EffectType.BOOST, boostSource: 'OPPONENT_RANDOM_HAND' }];
  }

  // The Lady of the Lake (S06 GD-021)
  const search =
    /^search your deck and discard pile for the ([\w' ]+?) card\.\s*add it to your hand\.\s*if you searched your deck, shuffle it\.?$/i.exec(
      text,
    );
  if (search) {
    return [
      {
        type: EffectType.SEARCH_ADD_TO_HAND,
        searchCardName: search[1].trim(),
        value: 1,
      },
    ];
  }

  // Prophecy (S06 GD-021)
  const prophecy =
    /^look at the top (\d+) cards? of your deck\.\s*add (\d+) of them to your hand and put the other (\d+) back on top of your deck,? in any order\.?$/i.exec(
      text,
    );
  if (prophecy && Number(prophecy[1]) - Number(prophecy[2]) === Number(prophecy[3])) {
    return [
      {
        type: EffectType.DECK_TOP_PICK,
        viewCount: Number(prophecy[1]),
        pickCount: Number(prophecy[2]),
      },
    ];
  }

  // Restless Spirits (S06 GD-022)
  const restless =
    /^choose any space in ([\w.' ]+?)'s zone\.\s*deal (\d+) damage to each opposing fighter in that space and in one adjacent space\.\s*if at least one fighter is defeated this way, draw (\d+) cards?\.?$/i.exec(
      text,
    );
  if (restless) {
    return [
      {
        type: EffectType.ZONE_AREA_DAMAGE,
        zoneFighterName: restless[1].trim(),
        value: Number(restless[2]),
        drawIfDefeated: Number(restless[3]),
      },
    ];
  }

  // «...value of this card is equal to the number of cards in your hand...»
  if (/value of this card is equal to the number of cards in your hand/i.test(text)) {
    return [
      { type: EffectType.SET_VALUE, value: 0 },
      { type: EffectType.VALUE_PER_COUNT, count: { source: 'CARDS_IN_HAND', per: 1 } },
    ];
  }

  return null;
}
