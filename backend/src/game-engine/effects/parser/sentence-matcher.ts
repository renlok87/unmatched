import {
  EffectCondition,
  EffectTarget,
  EffectType,
} from '../../models/card.model';
import {
  Draft,
  UNCANCELLABLE_CARD_RE,
  parseDamageTarget,
  parseFighterRef,
  parseInlineCondition,
  toNumber,
} from './parser.types';
import {
  matchCobbleAndFog,
  matchJekyllAndYennenga,
  matchReserveHeroes,
} from './hero-matchers';

// ---------------------------------------------------------------------------
// По-предложенные матчеры
// ---------------------------------------------------------------------------

/** null — не распознано */
export function parseSentence(sentence: string): Draft[] | null {
  if (/^If an effect would let an opponent look at your hand, you may reveal this card and cancel that effect\.?$/i.test(sentence)) {
    return [{ type: EffectType.HOUDINI_HAND_SHIELD }];
  }
  const roster = matchJekyllAndYennenga(sentence);
  if (roster) return roster;
  const cobbleAndFog = matchCobbleAndFog(sentence);
  if (cobbleAndFog) return cobbleAndFog;
  const reserve = matchReserveHeroes(sentence);
  if (reserve) return reserve;
  const s = sentence.trim().replace(/\.+$/, '');

  const flank = /^if the opposing fighter is flanked,\s*(.+)$/i.exec(s);
  if (flank) return wrapWhen(flank[1], { kind: 'OPPONENT_IS_FLANKED' });
  const adjacentOpponent = /^if the opposing fighter is adjacent,\s*(.+)$/i.exec(s);
  if (adjacentOpponent) {
    return wrapWhen(adjacentOpponent[1].replace(/\bto them$/i, 'to the opposing fighter'), { kind: 'ADJACENT_TO_OPPONENT' });
  }
  const heroOpponent = /^if the opposing fighter is a hero,\s*(.+)$/i.exec(s);
  if (heroOpponent) return wrapWhen(heroOpponent[1], { kind: 'OPPONENT_IS_HERO' });
  const versatileOpponent = /^if your opponent played a versatile card,\s*(.+)$/i.exec(s);
  if (versatileOpponent) {
    const when: EffectCondition = { kind: 'OPPONENT_PLAYED_VERSATILE' };
    if (/^ignore its value$/i.test(versatileOpponent[1])) {
      return [{ type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'ignore', when }];
    }
    return wrapWhen(versatileOpponent[1], when);
  }
  const adjacentPlace = /^(?:then,\s*)?if they are a hero, place ([\w.' ]+?) in a space adjacent to them$/i.exec(s);
  if (adjacentPlace) {
    return [{
      type: EffectType.PLACE, target: EffectTarget.NAMED_FIGHTER, fighterName: adjacentPlace[1],
      placeAdjacentToOpponent: true, when: { kind: 'OPPONENT_IS_HERO' },
    }];
  }
  const lookAndDiscard = /^(?:then,\s*)?if you lost the combat, look at your opponent's hand and choose 1 card for them to discard$/i.test(s);
  if (lookAndDiscard) {
    return [{
      type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'DISCARD_FROM_OPPONENT_HAND', when: { kind: 'LOST_COMBAT' },
    }];
  }
  if (/^draw a number of cards equal to the amount of combat damage dealt to the opposing fighter$/i.test(s)) {
    return [{ type: EffectType.DRAW_CARD, count: { source: 'DAMAGE_DEALT' } }];
  }
  const flankedDamage = /^deal (\d+) damage to each opposing flanked fighter$/i.exec(s);
  if (flankedDamage) return [{ type: EffectType.DAMAGE, value: Number(flankedDamage[1]), target: EffectTarget.FLANKED_ENEMIES }];
  const moveOwn = /^(?:then,\s*)?move each of your fighters up to (\d+) spaces?$/i.exec(s);
  if (moveOwn) return [{ type: EffectType.MOVE, value: Number(moveOwn[1]), target: EffectTarget.EACH_OWN_FIGHTER, optional: true }];

  const stance = /^\[(butterfly|bee)\]\s+(.+)$/i.exec(s);
  if (stance) {
    const whenStance = stance[1].toLowerCase() === 'butterfly' ? 'float' : 'sting';
    return parseSentence(stance[2])?.map(draft => ({ ...draft, whenStance })) ?? null;
  }

  // «… unless 🪙[ 🪙]» (Blackbeard): эффект происходит, ЕСЛИ оппонент НЕ платит
  // дублоны. Платёжной механики нет → базовый эффект как optional (оппонент
  // может негировать). Отщепляем хвост «unless …», базу разбираем рекурсивно.
  const unless = /^(.+?)\s+unless\b.*$/i.exec(s);
  if (unless) {
    const base = parseSentence(unless[1]);
    if (!base || base.some(d => d.type === EffectType.DISCARD && d.target === EffectTarget.OPPONENT_PLAYER)) {
      return null;
    }
    return base.map((d) => ({ ...d, optional: true }));
  }

  const healAdjacentAllies = /^if ([\w.' ]+?) is adjacent to ([\w.' ]+?), they each recover (\d+) health$/i.exec(s);
  if (healAdjacentAllies) {
    const [, first, second, amount] = healAdjacentAllies;
    const when: EffectCondition = { kind: 'NAMED_ALLIES_ADJACENT', allyNames: [first, second] };
    return [first, second].map(fighterName => ({
      type: EffectType.HEAL,
      target: EffectTarget.NAMED_FIGHTER,
      value: Number(amount),
      fighterName,
      when,
    }));
  }

  // Именованный боец смежен с врагом → лечение: «If <Name> is adjacent to an
  // opposing fighter, <he|she|they> recovers N health.» / «… your fighter …».
  const adjHeal =
    /^if ([\w.' ]+?) is adjacent to an opposing fighter,?\s*(?:he|she|they|it|your fighter)?\s*recovers? (\d+) health$/i.exec(
      s,
    );
  if (adjHeal) {
    const who = adjHeal[1].trim();
    const when: EffectCondition = { kind: 'ADJACENT_TO_OPPONENT' };
    if (/^your fighter$/i.test(who)) {
      return [{ type: EffectType.HEAL, value: Number(adjHeal[2]), target: EffectTarget.SELF, when }];
    }
    return [
      {
        type: EffectType.HEAL,
        value: Number(adjHeal[2]),
        target: EffectTarget.NAMED_FIGHTER,
        fighterName: who,
        when,
      },
    ];
  }

  // Обёртки-условия: рекурсивный разбор остатка
  const won = /^if you won the combat,?\s*(.+)$/i.exec(s);
  if (won) return wrapWhen(won[1], { kind: 'WON_COMBAT' });

  const lost = /^if you lost (?:the |a )?combat,?\s*(.+)$/i.exec(s);
  if (lost) return wrapWhen(lost[1], { kind: 'LOST_COMBAT' });
  const wonThisTurn = /^if you won a combat this turn,\s*(.+)$/i.exec(s);
  if (wonThisTurn) return wrapWhen(wonThisTurn[1], { kind: 'WON_COMBAT_THIS_TURN' });
  const combatDamage = /^if you dealt (\d+) or more combat damage this turn,\s*(.+)$/i.exec(s);
  if (combatDamage) {
    return wrapWhen(combatDamage[2], { kind: 'COMBAT_DAMAGE_THIS_TURN_AT_LEAST', value: Number(combatDamage[1]) });
  }

  const lowHealth = /^if ([\w.' ]+?) has (\d+) or less health,\s*(.+)$/i.exec(s);
  if (lowHealth) {
    return wrapWhen(lowHealth[3], { kind: 'HEALTH_AT_MOST', fighterName: lowHealth[1], value: Number(lowHealth[2]) });
  }
  const namedAdjacent = /^if ([\w.' ]+?) is adjacent to the opposing fighter,\s*(.+)$/i.exec(s);
  if (namedAdjacent) {
    const instruction = namedAdjacent[2].replace(/\bto that fighter$/i, 'to the opposing fighter');
    return wrapWhen(instruction, { kind: 'ADJACENT_TO_OPPONENT', fighterName: namedAdjacent[1] });
  }

  // Зонные условия (C1, мультизонность): «If Ms. Marvel's space shares no
  // zones with the opposing fighter, draw 2 cards.»
  const noZones =
    /^if (?:your fighter'?s? space|([\w.' ]+?)(?:'s space)?) shares no zones? with the opposing fighter,?\s*(.+)$/i.exec(s);
  if (noZones) return wrapWhen(noZones[2], { kind: 'NOT_SHARES_ZONE_WITH_OPPONENT', ...(noZones[1] && { fighterName: noZones[1] }) });

  const sharesZone =
    /^if (?:[\w.' ]+?'s space|your fighter'?s? space) shares (?:a|any) zones? with the opposing fighter,?\s*(.+)$/i.exec(s);
  if (sharesZone) return wrapWhen(sharesZone[1], { kind: 'SHARES_ZONE_WITH_OPPONENT' });

  // «X and Y» — плоская последовательность двух под-эффектов в одном
  // предложении («draw 1 card and gain 1 action»).
  const andSeq = parseAndSequence(s);
  if (andSeq) return andSeq;

  // CANCEL_EFFECTS
  if (/^cancel all effects on your opponent'?s card$/i.test(s)) {
    return [{ type: EffectType.CANCEL_EFFECTS }];
  }
  if (/^if you predicted the correct value, cancel all effects on your opponent's card and ignore its attack value$/i.test(s)) {
    const when: EffectCondition = { kind: 'PREDICTED_ATTACK_VALUE' };
    return [
      { type: EffectType.CANCEL_EFFECTS, when },
      { type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'zero', when },
    ];
  }
  if (/^ignore the value of your opponent's card$/i.test(s)) {
    return [{ type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'ignore' }];
  }
  if (/^ignore the value of the opponent's card$/i.test(s)) {
    return [{ type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'zero' }];
  }
  if (/^the value of your opponent's card becomes its printed value and cannot change$/i.test(s)) {
    return [{ type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'printed' }];
  }
  if (/^you may change the printed value of the opponent's card to its BOOST value$/i.test(s)) {
    return [{
      type: EffectType.CHOOSE_ONE, optional: true,
      optionDrafts: [{
        label: s,
        drafts: [{ type: EffectType.SET_OPPONENT_CARD_VALUE, opposingCardValue: 'boost' }],
      }],
    }];
  }

  // «This card's effects cannot be canceled» — свойство карты целиком
  // (isUncancellableCardText), отдельного эффекта нет
  if (UNCANCELLABLE_CARD_RE.test(s)) return [];

  // «Change size» (Alice) — смена стойки BIG ↔ SMALL
  if (/^change size$/i.test(s)) return [{ type: EffectType.CHANGE_SIZE }];

  // DRAW; «You may draw …» — необязательный добор (выбор «не добирать / добрать»)
  const draw = /^(?:you (may )?)?draw (\d+|one|two|three) cards?$/i.exec(s);
  if (draw) {
    return [{
      type: EffectType.DRAW_CARD,
      value: toNumber(draw[2]),
      ...(draw[1] ? { optional: true } : {}),
    }];
  }
  const opponentDraw = /^your opponent draws (\d+|one|two|three) cards?$/i.exec(s);
  if (opponentDraw) {
    return [{ type: EffectType.DRAW_CARD, target: EffectTarget.OPPONENT_PLAYER, value: toNumber(opponentDraw[1]) }];
  }

  // DAMAGE
  const dmg = /^deal (\d+) damage to (.+)$/i.exec(s);
  if (dmg) {
    const target = parseDamageTarget(dmg[2]);
    if (!target) return null;
    return [{ type: EffectType.DAMAGE, value: Number(dmg[1]), ...target }];
  }

  // MOVE → pendingEffects (выбор игрока резолвится resolvePendingEffect)
  const moveCombatFighter = /^move a fighter in the combat up to (\d+) spaces?$/i.exec(s);
  if (moveCombatFighter) {
    return [{ type: EffectType.MOVE, target: EffectTarget.COMBAT_FIGHTER, value: Number(moveCombatFighter[1]), optional: true }];
  }
  const move = /^(you may )?move (.+?) up to (\d+) spaces?\b.*$/i.exec(s);
  if (move) {
    return [
      {
        type: EffectType.MOVE,
        value: Number(move[3]),
        optional: true,
        ...parseFighterRef(move[2]),
      },
    ];
  }

  // MOVE без «up to» — точное число клеток («Move Jill Trent 1 space»).
  // ВАЖНО: проверяется ПОСЛЕ «up to»-матчера, иначе «up to 3 spaces»
  // ложно срабатывает здесь как «3 spaces».
  const moveExact = /^(you may )?move (.+?) (\d+) spaces?\b.*$/i.exec(s);
  if (moveExact) {
    return [
      {
        type: EffectType.MOVE,
        value: Number(moveExact[3]),
        optional: Boolean(moveExact[1]),
        ...parseFighterRef(moveExact[2]),
      },
    ];
  }

  // «Choose one of the fighters in the combat and move them up to N spaces»
  const chooseFighterMove =
    /^(if you won the combat,?\s*)?choose one of the fighters in the combat and move (?:them|it) up to (\d+) spaces?$/i.exec(
      s,
    );
  if (chooseFighterMove) {
    const draft: Draft = {
      type: EffectType.MOVE,
      value: Number(chooseFighterMove[2]),
      optional: false,
      target: EffectTarget.COMBAT_FIGHTER,
      ...(chooseFighterMove[1] ? { when: { kind: 'WON_COMBAT' } as EffectCondition } : {}),
    };
    return [draft];
  }

  // The Holy Grail (S06 GD-022): «If King Arthur has 4 or less health but is
  // not defeated, set his health to 8.» — точная УСТАНОВКА значения (не heal).
  const setHealth =
    /^if ([\w.' ]+?) has (\d+) or less health but is not defeated, set (?:his|her|their|its) health to (\d+)\.?$/i.exec(
      s,
    );
  if (setHealth) {
    return [
      {
        type: EffectType.SET_HEALTH,
        fighterName: setHealth[1].trim(),
        threshold: Number(setHealth[2]),
        value: Number(setHealth[3]),
      },
    ];
  }

  // PLACE → pendingEffects — «in any space» и «in any other space» (Looking Glass)
  const place = /^(you may )?place (.+?) in any( other)? spaces?\b.*$/i.exec(s);
  if (place) {
    return [{ type: EffectType.PLACE, optional: Boolean(place[1]), ...parseFighterRef(place[2]) }];
  }

  const placeAdjacent = /^place ([\w.' ]+?) (?:in (?:any|a) space )?adjacent to ([\w.' ]+?)$/i.exec(s);
  if (placeAdjacent) {
    return [{
      type: EffectType.PLACE, ...parseFighterRef(placeAdjacent[1]),
      ...(/^the opposing fighter$/i.test(placeAdjacent[2])
        ? { placeAdjacentToOpponent: true } : { placeAdjacentTo: placeAdjacent[2] }),
    }];
  }

  // SET_VALUE (+ опциональное условие в префиксе)
  const setVal =
    /^(?:if (.+?),\s*)?(?:the value of this card|this card'?s value) is (?:a )?(\d+)(?: instead)?$/i.exec(
      s,
    );
  if (setVal) {
    const draft: Draft = { type: EffectType.SET_VALUE, value: Number(setVal[2]) };
    if (setVal[1]) {
      const when = parseInlineCondition(setVal[1]);
      if (!when) return null; // незнакомое условие — UNSUPPORTED целиком
      return [{ ...draft, when }];
    }
    return [draft];
  }

  // VALUE_PER_COUNT
  const perCount = /^(?:add \+?(\d+) to this card'?s value|this card'?s value is \+(\d+)) for each (.+)$/i.exec(s);
  if (perCount) {
    const per = Number(perCount[1] ?? perCount[2]);
    const what = perCount[3];
    if (/^other friendly fighter adjacent to the opposing fighter$/i.test(what)) {
      return [
        {
          type: EffectType.VALUE_PER_COUNT,
          count: { source: 'FRIENDLY_ADJACENT_TO_OPPONENT', per },
        },
      ];
    }
    const discardPrefix = /^other ([\w-]+) cards? in your discard pile$/i.exec(what);
    if (discardPrefix) {
      return [
        {
          type: EffectType.VALUE_PER_COUNT,
          count: { source: 'DISCARD_NAME_PREFIX', namePrefix: discardPrefix[1], per },
        },
      ];
    }
    return null;
  }

  // BOOST / BLIND BOOST
  if (/^you may BLIND BOOST this (?:attack|card|defense)$/i.test(s) || /^BLIND BOOST this card$/i.test(s)) {
    return [{ type: EffectType.BOOST, boostSource: 'SELF_DECK_TOP', blind: true, optional: true }];
  }
  if (/^you may BOOST this (?:attack|card|defense)(?: up to (\d+) times)?$/i.test(s)) {
    return [{ type: EffectType.BOOST, boostSource: 'PLAYER_CHOICE_HAND', optional: true }];
  }

  const oppRandomDiscard = /^your opponent discards (\d+) random cards?$/i.exec(s);
  if (oppRandomDiscard) {
    return [{ type: EffectType.DISCARD, target: EffectTarget.OPPONENT_PLAYER, value: Number(oppRandomDiscard[1]) }];
  }
  const allRandomDiscard = /^each opponent discards (\d+) random cards?$/i.exec(s);
  if (allRandomDiscard) {
    return [{ type: EffectType.DISCARD, target: EffectTarget.EACH_OPPONENT_PLAYER, value: Number(allRandomDiscard[1]) }];
  }

  if (/^look at your opponent's hand$/i.test(s)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'INSPECT_OPPONENT_HAND' }];
  }

  // OPPONENT_DISCARD: выбор карты принадлежит её владельцу.
  const oppDiscard = /^your opponent discards (\d+) cards?$/i.exec(s);
  if (oppDiscard) {
    return [
      {
        type: EffectType.OPPONENT_DISCARD,
        value: Number(oppDiscard[1]),
        target: EffectTarget.OPPONENT_PLAYER,
      },
    ];
  }

  // HEAL: «Recover 2 health» (self) / «Daredevil recovers 2 health» (named)
  const heal = /^(?:([A-Z][\w.' ]*?) )?recovers? (\d+) health$/i.exec(s);
  if (heal) {
    if (heal[1] && !/^you$/i.test(heal[1])) {
      return [
        {
          type: EffectType.HEAL,
          value: Number(heal[2]),
          target: EffectTarget.NAMED_FIGHTER,
          fighterName: heal[1].trim(),
        },
      ];
    }
    return [{ type: EffectType.HEAL, value: Number(heal[2]), target: EffectTarget.SELF }];
  }

  const turnAttack = /^all of ([\w.' ]+?)'s attacks this turn are \+(\d+) value$/i.exec(s);
  if (turnAttack) {
    return [{
      type: EffectType.TURN_ATTACK_BONUS, target: EffectTarget.NAMED_FIGHTER,
      fighterName: turnAttack[1], value: Number(turnAttack[2]),
    }];
  }

  // GAIN_ACTION
  const gain = /^gain (\d+) actions?$/i.exec(s);
  if (gain) return [{ type: EffectType.GAIN_ACTION, value: Number(gain[1]) }];

  // RETURN_TO_HAND
  if (/^return this card to your hand$/i.test(s)) {
    return [{ type: EffectType.RETURN_TO_HAND }];
  }
  const returnOthers = /^take all other ([\w-]+) cards from your discard pile and add them to your hand$/i.exec(s);
  if (returnOthers) {
    return [{ type: EffectType.RETURN_TO_HAND, returnOtherCardsWithPrefix: returnOthers[1] }];
  }
  const recover = /^choose a ([\w-]+(?: [\w-]+)*) card in your discard pile and add it to your hand$/i.exec(s);
  if (recover) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'RECOVER_FROM_DISCARD', cardTitlePrefix: recover[1] }];
  }
  if (/^shuffle a non-scheme card from your discard pile into your deck$/i.test(s)) {
    return [{ type: EffectType.REVEALED_CARD_CHOICE, cardChoice: 'SHUFFLE_NON_SCHEME_FROM_DISCARD' }];
  }
  const swap = /^([\w.' ]+?) may swap spaces with the opposing fighter$/i.exec(s);
  if (swap) {
    return [{
      type: EffectType.CHOOSE_ONE,
      optional: true,
      optionDrafts: [{
        label: s,
        drafts: [{ type: EffectType.SWAP_SPACES, target: EffectTarget.OPPOSING_FIGHTER, fighterName: swap[1] }],
      }],
    }];
  }
  const swapAdjacent = /^([\w.' ]+?) may swap spaces with an adjacent fighter$/i.exec(s);
  if (swapAdjacent) {
    return [{ type: EffectType.SWAP_SPACES, target: EffectTarget.ANY_ADJACENT_FIGHTER, fighterName: swapAdjacent[1], optional: true }];
  }
  if (/^you may discard a card to put this card back into your hand$/i.test(s)) {
    return [{ type: EffectType.DISCARD_FOR_BENEFIT, value: 1, recoverSourceAfterDiscard: true }];
  }

  // IMMOBILIZE
  if (/^neither fighter can leave their space this turn$/i.test(s)) {
    return [{ type: EffectType.IMMOBILIZE, target: EffectTarget.COMBAT_FIGHTER }];
  }
  if (/^the opposing fighter cannot leave (?:their|her|his|its) space (?:this turn|for the rest of the turn)$/i.test(s)) {
    return [{ type: EffectType.IMMOBILIZE, target: EffectTarget.OPPOSING_FIGHTER }];
  }
  const immobilizeNamed = /^([\w.' ]+?) cannot leave (?:their|her|his|its) space (?:this turn|for the rest of the turn)$/i.exec(s);
  if (immobilizeNamed) {
    return [{ type: EffectType.IMMOBILIZE, target: EffectTarget.NAMED_FIGHTER, fighterName: immobilizeNamed[1] }];
  }
  const damageLimit = /^([\w.' ]+?) cannot take more than (\d+) combat damage this combat$/i.exec(s);
  if (damageLimit) {
    return [{ type: EffectType.LIMIT_COMBAT_DAMAGE, value: Number(damageLimit[2]), when: { kind: 'IS_DEFENDING', fighterName: damageLimit[1] } }];
  }

  // PREVENT_DAMAGE
  if (/^prevent all damage$/i.test(s)) {
    return [{ type: EffectType.PREVENT_DAMAGE }];
  }

  // END_TURN
  if (/^end the turn$/i.test(s)) {
    return [{ type: EffectType.END_TURN }];
  }

  return null;
}

/**
 * «X and Y» → [X-эффекты, Y-эффекты] при условии, что ОБА куска парсятся.
 * Перебираем все позиции « and » (слева направо), берём первую, где обе
 * половины распознаны. Это «do both»-семантика внутри одного предложения.
 * Без « and » или если ни одно разбиение не даёт двух валидных частей → null.
 */
function parseAndSequence(s: string): Draft[] | null {
  if (!/\band\b/i.test(s)) return null;
  const parts = s.split(/\s+and\s+/i);
  if (parts.length < 2) return null;

  for (let k = 1; k < parts.length; k++) {
    const left = parts.slice(0, k).join(' and ');
    const right = parts.slice(k).join(' and ');
    const l = parseSentence(left);
    if (!l) continue;
    const r = parseSentence(right);
    if (!r) continue;
    return [...l, ...r];
  }
  return null;
}

/** Рекурсивная обёртка условия на все эффекты остатка предложения */
function wrapWhen(rest: string, when: EffectCondition): Draft[] | null {
  const inner = parseSentence(rest);
  if (!inner) return null;
  return inner.map((d) => ({ ...d, when }));
}
