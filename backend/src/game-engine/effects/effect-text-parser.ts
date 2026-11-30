/**
 * Effect Text Parser
 *
 * Текстовые поля карт (effectImmediately/During/After) → структурированные
 * CardEffect[]. Чистый модуль без Nest DI — импортируется из prisma-скрипта
 * (backfill-card-effects.ts) и тестов.
 *
 * Принципы:
 * - Тайминг задаётся полем-источником: immediately → ON_REVEAL,
 *   during → DURING_COMBAT, after → AFTER_COMBAT; boost/ongoing → UNSUPPORTED.
 * - Сначала компаунд-матчеры по полному тексту, затем разбивка на предложения
 *   и по-предложенный матчинг.
 * - Нераспознанное предложение → UNSUPPORTED с исходным текстом: игра не
 *   блокируется, текст едет в manualEffects.
 * - Каждый эффект несёт text (исходное предложение), source: 'parser',
 *   parserVersion — повторный backfill не трогает source: 'manual'.
 */

import {
  CardEffect,
  EffectCondition,
  EffectTiming,
  EffectType,
  EffectTarget,
} from '../models/card.model';

// v11 recognizes the value bonus for each matching card in the discard pile.
// v12 adds healing for two adjacent allies and returning other matching cards.
// v21 adds Alice, Bigfoot, Angel, and Ancient Leshen reserve roster card effects.
export const PARSER_VERSION = 21;

export interface CardEffectTexts {
  readonly immediately?: string | null;
  readonly during?: string | null;
  readonly after?: string | null;
  readonly boost?: string | null;
  readonly ongoing?: string | null;
  /** S05 (GD-019): ПОЛНЫЙ печатный текст SCHEME-карты (Prisma Card.text) —
   *  fallback для карт, у которых ВСЕ effect*-поля пусты, а эффект напечатан
   *  только общим текстом (A Momentary Glance, Winged Frenzy, …). Парсится
   *  с AFTER_COMBAT («после розыгрыша») — тот же тайминг, что effectAfter:
   *  executeOnPlayEffects исполняет его при playScheme. Игнорируется, если
   *  хоть один effect*-слот непуст (защита от дублей эффектов). */
  readonly fullText?: string | null;
}

export interface ParseResult {
  readonly effects: CardEffect[];
  /** Предложения, не распознанные ни одним матчером (для отчёта покрытия) */
  readonly unsupported: string[];
}

/** Опция CHOOSE_ONE на стадии драфта (effects ещё не финализированы) */
type OptionDraft = { label: string; drafts: Draft[]; requiredRage?: number };

/** Промежуточный эффект без id/text/source — их доклеивает finalize */
type Draft = Omit<CardEffect, 'id' | 'timing' | 'options'> & {
  timing?: EffectTiming;
  /** Внутреннее поле парсера: опции CHOOSE_ONE до finalize (→ options) */
  optionDrafts?: OptionDraft[];
};

// ---------------------------------------------------------------------------
// Публичный API
// ---------------------------------------------------------------------------

/**
 * S06: рантайм-апгрейд устаревших parser-эффектов из БД.
 * Зеркалит идемпотентность prisma/backfill-card-effects.ts: parser-эффекты
 * перегенерируются при росте parserVersion, source:'manual' не трогается.
 * Замена происходит ТОЛЬКО если повторный разбор ПОЛНОСТЬЮ распознан (без
 * UNSUPPORTED) — регрессия старого разбора невозможна. Используется
 * GameInitializationService.resolveCardEffects и тестами (одинаковый ingest).
 */
export function upgradeStaleParserEffects(
  existing: readonly CardEffect[],
  texts: CardEffectTexts,
  cardId: string,
): CardEffect[] {
  if (existing.length === 0) return [...existing];
  if (existing.some((e) => e.source === 'manual')) return [...existing];
  const stale = existing.every((e) => (e.parserVersion ?? 0) < PARSER_VERSION);
  if (!stale) return [...existing];
  const reparsed = parseCardEffectTexts(texts, cardId).effects;
  if (reparsed.length === 0 || reparsed.some((e) => e.type === EffectType.UNSUPPORTED)) {
    return [...existing];
  }
  return reparsed;
}

export function parseCardEffectTexts(texts: CardEffectTexts, cardId: string): ParseResult {
  const effects: CardEffect[] = [];
  const unsupported: string[] = [];

  const fields: Array<[keyof CardEffectTexts, EffectTiming | null]> = [
    ['immediately', EffectTiming.ON_REVEAL],
    ['during', EffectTiming.DURING_COMBAT],
    ['after', EffectTiming.AFTER_COMBAT],
    // BOOST-значение печатается на карте, отдельный текст редок (6 карт) — отложено
    ['boost', null],
    // постоянные эффекты (7 карт) — отложено
    ['ongoing', null],
  ];

  for (const [field, timing] of fields) {
    const raw = texts[field];
    if (!raw || !raw.trim()) continue;

    const seq = effects.length;
    if (timing === null) {
      const text = clean(raw);
      if (field === 'boost') {
        const draft = boostedWith(text);
        if (draft) {
          effects.push(finalize(draft, EffectTiming.ON_BOOST, text, cardId, field, seq));
          continue;
        }
      }
      if (field === 'ongoing') {
        const draft = matchOngoing(text);
        if (draft) {
          effects.push(finalize(draft, EffectTiming.ON_PLAY, text, cardId, field, seq));
          continue;
        }
      }
      effects.push(finalize({ type: EffectType.UNSUPPORTED }, EffectTiming.AFTER_COMBAT, text, cardId, field, seq));
      unsupported.push(text);
      continue;
    }

    const parsed = parseFieldText(raw, timing);
    parsed.drafts.forEach((d, i) =>
      effects.push(finalize(d.draft, timing, d.text, cardId, field, seq + i)),
    );
    unsupported.push(...parsed.unsupported);
  }

  // S05 (GD-019): SCHEME fullText-fallback — только если ВСЕ effect*-слоты
  // пусты (или содержат лишь ON_BOOST / ONGOING_SCHEME). Тайминг AFTER_COMBAT
  // («после розыгрыша») исполняет executeOnPlayEffects при playScheme.
  // Предваряем ONGOING_SCHEME, чтобы мгновенный эффект схемы (напр. призыв Волка)
  // сработал раньше активации ongoing-маркера.
  if (
    effects.every(effect => effect.timing === EffectTiming.ON_BOOST || effect.type === EffectType.ONGOING_SCHEME) &&
    texts.fullText &&
    texts.fullText.trim()
  ) {
    const seq = effects.length;
    const parsed = parseFieldText(texts.fullText, EffectTiming.AFTER_COMBAT);
    const fullEffects = parsed.drafts.map((d, i) =>
      finalize(d.draft, EffectTiming.AFTER_COMBAT, d.text, cardId, 'fullText', seq + i),
    );
    const ongoingIndex = effects.findIndex(effect => effect.type === EffectType.ONGOING_SCHEME);
    if (ongoingIndex >= 0) {
      effects.splice(ongoingIndex, 0, ...fullEffects);
    } else {
      effects.push(...fullEffects);
    }
    unsupported.push(...parsed.unsupported);
  }

  return { effects, unsupported };
}

/**
 * RULE-01: печатная неотменяемость ВСЕЙ карты — «This card's effect(s) cannot
 * be canceled». На картах она стоит в общем тексте (Card.text), а не в полях
 * таймингов, поэтому проверяется по тексту карты (isCardUncancellable).
 */
export function isUncancellableCardText(text: string | null | undefined): boolean {
  return !!text && UNCANCELLABLE_CARD_RE.test(text);
}

const UNCANCELLABLE_CARD_RE = /\bthis card'?s effects? cannot be cancell?ed\b/i;
/** «(This effect cannot be canceled.)» — неотменяем только эффект этого поля */
const UNCANCELLABLE_EFFECT_RE = /\(\s*this effect cannot be cancell?ed\.?\s*\)/i;

export function isBasketDefenseText(text: string | null | undefined): boolean {
  return !!text && /^⚔️? You may play this card as a defense card\.?$/iu.test(clean(text));
}

/** Разобрать текст одного поля (с известным таймингом) */
export function parseFieldText(
  raw: string,
  timing: EffectTiming,
): { drafts: Array<{ draft: Draft; text: string }>; unsupported: string[] } {
  const parsed = parseFieldTextDrafts(raw, timing);
  // clean() режет скобки, поэтому частичную неотменяемость смотрим в сыром тексте
  if (!UNCANCELLABLE_EFFECT_RE.test(raw)) return parsed;
  return {
    ...parsed,
    drafts: parsed.drafts.map((d) => ({ ...d, draft: { ...d.draft, uncancellable: true } })),
  };
}

function parseFieldTextDrafts(
  raw: string,
  timing: EffectTiming,
): { drafts: Array<{ draft: Draft; text: string }>; unsupported: string[] } {
  const text = clean(raw);
  const drafts: Array<{ draft: Draft; text: string }> = [];
  const unsupported: string[] = [];

  // --- Lurking-форма: заголовок CHOOSE_ONE НЕ в начале —
  //     «Draw N cards and choose 1 effect: - … - …». Отщепляем DRAW,
  //     остаток («choose …») отдаём matchChooseOne. ---
  const lurking = /^draw (\d+|one|two|three) cards? and (choose .+)$/i.exec(text);
  if (lurking) {
    const chooseTail = matchChooseOne(lurking[2]);
    if (chooseTail) {
      drafts.push({ draft: { type: EffectType.DRAW_CARD, value: toNumber(lurking[1]) }, text });
      drafts.push({ draft: chooseTail, text });
      for (const opt of chooseTail.optionDrafts ?? []) {
        if (opt.drafts.some((d) => d.type === EffectType.UNSUPPORTED)) unsupported.push(opt.label);
      }
      return { drafts, unsupported };
    }
    // choose не распознан — продолжаем обычным путём
  }

  // --- CHOOSE_ONE: «Choose one: …» со списком альтернатив (раньше compound,
  //     т.к. опции пересекают границы предложений) ---
  const choose = matchChooseOne(text);
  if (choose) {
    drafts.push({ draft: choose, text });
    // нераспознанные опции — в отчёт покрытия (помогает докручивать под-матчеры)
    for (const opt of choose.optionDrafts ?? []) {
      if (opt.drafts.some((d) => d.type === EffectType.UNSUPPORTED)) unsupported.push(opt.label);
    }
    return { drafts, unsupported };
  }

  // --- «Do both: - … - …» — плоская последовательность под-эффектов (НЕ выбор).
  //     Список буллетов пересекает границы предложений → раньше splitSentences. ---
  const both = matchDoBoth(text);
  if (both) {
    both.drafts.forEach((draft) => drafts.push({ draft, text }));
    unsupported.push(...both.unsupported);
    return { drafts, unsupported };
  }

  // --- Компаунд-матчеры по полному тексту (несколько предложений = один смысл) ---
  const compound = matchCompound(text);
  if (compound) {
    compound.forEach((draft) => drafts.push({ draft, text }));
    return { drafts, unsupported };
  }

  // --- По предложениям ---
  for (const sentence of splitSentences(text)) {
    const parsed = parseSentence(sentence);
    if (parsed) {
      parsed.forEach((draft) => drafts.push({ draft, text: sentence }));
    } else {
      drafts.push({ draft: { type: EffectType.UNSUPPORTED }, text: sentence });
      unsupported.push(sentence);
    }
  }

  return { drafts, unsupported };
}

// ---------------------------------------------------------------------------
// Компаунд-матчеры (полный текст)
// ---------------------------------------------------------------------------

function spendRage(cost: number, label: string, drafts: Draft[]): OptionDraft {
  return { label, requiredRage: cost, drafts: [{ type: EffectType.MODIFY_RAGE, value: -cost }, ...drafts] };
}

function matchCobbleAndFog(text: string): Draft[] | null {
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

function matchCompound(text: string): Draft[] | null {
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
  // Семантика: выиграл → 2, иначе → 1 (ничья — победа защитника)
  if (/^draw 1 card\.\s*if you won the combat,? draw 2 cards instead\.?$/i.test(text)) {
    return [
      { type: EffectType.DRAW_CARD, value: 1, when: { kind: 'LOST_COMBAT' } },
      { type: EffectType.DRAW_CARD, value: 2, when: { kind: 'WON_COMBAT' } },
    ];
  }

  // Winged Frenzy (S05): «Move each of your fighters up to 3 spaces. You may
  // move them through spaces containing opposing fighters. Then, return a
  // defeated Harpy (if any) to any space in Medusa's zone.»
  // (скобочные пояснения — включая «(if any)» — уже вырезаны clean())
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

  // The Lady of the Lake (S06 GD-021): «Search your deck and discard pile for
  // the EXCALIBUR card. Add it to your hand. If you searched your deck,
  // shuffle it.» — авто-эффект без выбора игрока; колода мешается всегда
  // (она просматривается независимо от того, где найдена карта).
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

  // Prophecy (S06 GD-021): «Look at the top 4 cards of your deck. Add 2 of
  // them to your hand and put the other 2 back on top of your deck, in any
  // order.» — «the other N» выводим из view-pick (печатные числа согласованы).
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

  // Restless Spirits (S06 GD-022): «Choose any space in Merlin's zone. Deal 2
  // damage to each opposing fighter in that space and in one adjacent space.
  // If at least one fighter is defeated this way, draw 1 card.»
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

function matchOngoing(text: string): Draft | undefined {
  if (
    /^At the start of your turn, the Leshen recovers 1 health\.\s*Discard this card at the end of your turn if there are no Wolves in the Leshen's zone\.?$/i.test(
      text,
    )
  ) {
    return { type: EffectType.ONGOING_SCHEME, ongoingKind: 'LESHEN_STRENGTH_OF_THE_PACK' };
  }
  return undefined;
}

function matchReserveHeroes(text: string): Draft[] | null {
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
    return [{
      type: EffectType.DAMAGE,
      target: EffectTarget.ADJACENT_ENEMY,
      fighterName: adjOneEnemy[2].trim(),
      value: Number(adjOneEnemy[1]),
      chooseTarget: true,
    }];
  }
  // Angel: The Rogue Slayer
  const adjEachEnemy = /^Deal (\d+) damage to each opposing fighter adjacent to ([\w.' ]+?)\.?$/i.exec(text);
  if (adjEachEnemy) {
    return [{
      type: EffectType.DAMAGE,
      target: EffectTarget.ENEMIES_ADJACENT_TO_SELF,
      fighterName: adjEachEnemy[2].trim(),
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

function boostedWith(text: string): Draft | undefined {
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
}

function matchJekyllAndYennenga(text: string): Draft[] | null {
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
function matchChooseOne(text: string): Draft | null {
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
function matchDoBoth(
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
// По-предложенные матчеры
// ---------------------------------------------------------------------------

/** null — не распознано */
function parseSentence(sentence: string): Draft[] | null {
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
  // предложении («draw 1 card and gain 1 action»). Дробим по ПЕРВОМУ « and »;
  // принимаем ТОЛЬКО если ОБА куска распознаны как самостоятельные эффекты,
  // иначе откатываемся к одиночным матчерам (не ломаем «… up to N spaces»,
  // «… and choose …» и пр., где вторая половина не парсится сама по себе).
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
  // (Skirmish ~20 копий, Into Darkness, Leap Away, Infinity Mirror) — выбор
  // ЦЕЛИ + перемещение, не буллет-список → matchChooseOne его не ловит.
  // S06 (GD-023): COMBAT_FIGHTER — владелец выбирает ЛЮБОГО живого участника
  // боя (своего или чужого), не только своего бойца. Опц. префикс «if you won
  // the combat» → when WON_COMBAT.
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
  // быстрый выход: нет « and » — нечего дробить
  if (!/\band\b/i.test(s)) return null;
  const parts = s.split(/\s+and\s+/i);
  if (parts.length < 2) return null;

  // перебираем точки разреза: левая = первые k частей, правая = остаток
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

function parseDamageTarget(
  phrase: string,
): Pick<Draft, 'target' | 'fighterName'> | null {
  const p = phrase.trim();
  if (/^the opposing fighter$/i.test(p)) return { target: EffectTarget.OPPOSING_FIGHTER };
  if (/^an adjacent fighter$/i.test(p)) return { target: EffectTarget.ANY_ADJACENT_FIGHTER };
  if (/^an adjacent opposing fighter$/i.test(p)) return { target: EffectTarget.ADJACENT_ENEMY };
  if (/^each opposing fighter adjacent to your fighter$/i.test(p)) {
    return { target: EffectTarget.ENEMIES_ADJACENT_TO_SELF };
  }
  // A Momentary Glance (S05): «any one fighter in Medusa's zone» — все живые
  // бойцы (включая своих) в зоне именованного бойца; цель выбирает владелец.
  const inZone = /^any one fighter in ([\w.' ]+?)'s zone$/i.exec(p);
  if (inZone) {
    return { target: EffectTarget.ANY_FIGHTER_IN_ZONE, fighterName: inZone[1].trim() };
  }
  // «a fighter adjacent to Daredevil» — смежный с именованным бойцом;
  // MVP: трактуем как ADJACENT_ENEMY (выбор цели — manualEffects/warn)
  const adjNamed = /^an? fighter adjacent to ([A-Z][\w.' ]*)$/i.exec(p);
  if (adjNamed) {
    return { target: EffectTarget.ADJACENT_ENEMY, fighterName: adjNamed[1].trim() };
  }
  return null;
}

/** «your fighter» / «Daredevil» / «each Harpy» / «one of your fighters» */
function parseFighterRef(phrase: string): Pick<Draft, 'target' | 'fighterName'> {
  const p = phrase.trim();
  if (/^(your fighter|one of your fighters|this fighter)$/i.test(p)) {
    return { target: EffectTarget.SELF };
  }
  if (/^the opposing fighter$/i.test(p)) return { target: EffectTarget.OPPOSING_FIGHTER };
  // «each of your fighters» (Winged Frenzy) — не NAMED_FIGHTER-мусор
  if (/^each of your fighters$/i.test(p)) return { target: EffectTarget.EACH_OWN_FIGHTER };
  // «each fighter» (Command the Storms, GD-022) — ВСЕ живые бойцы, включая
  // чужих; НЕ NAMED_FIGHTER 'fighter' (не матчит никого)
  if (/^each fighter$/i.test(p)) return { target: EffectTarget.EACH_FIGHTER };
  const each = /^each ([A-Z][\w.' ]*)$/i.exec(p);
  if (each) return { target: EffectTarget.NAMED_FIGHTER, fighterName: each[1].trim() };
  return { target: EffectTarget.NAMED_FIGHTER, fighterName: p };
}

function parseInlineCondition(cond: string): EffectCondition | null {
  const c = cond.trim().toLowerCase();
  if (/started this turn in a different space/.test(c)) return { kind: 'MOVED_THIS_TURN' };
  if (/no cards? in your deck/.test(c)) return { kind: 'DECK_EMPTY' };
  if (/opposing fighter is a hero/.test(c)) return { kind: 'OPPONENT_IS_HERO' };
  if (/you are attacking/.test(c)) return { kind: 'IS_ATTACKING' };
  if (/you are defending/.test(c)) return { kind: 'IS_DEFENDING' };
  const handAtMost = /you have (\d+) or fewer cards? in (?:your )?hand/.exec(c);
  if (handAtMost) return { kind: 'HAND_COUNT_AT_MOST', value: Number(handAtMost[1]) };
  if (c === 'your hand is empty') return { kind: 'HAND_COUNT_AT_MOST', value: 0 };
  // «is not adjacent» без зонной семантики
  if (/is not adjacent/.test(c)) return { kind: 'NOT_ADJACENT_TO_OPPONENT' };
  return null;
}

// ---------------------------------------------------------------------------
// Утилиты
// ---------------------------------------------------------------------------

/** Скобочные пояснения «(This is in addition…)» режем, пробелы схлопываем */
function clean(raw: string): string {
  return raw
    .replace(/\([^)]*\)/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Разбивка на предложения с защитой аббревиатур (Dr. Watson) */
function splitSentences(text: string): string[] {
  const protectedText = text.replace(/\b(Dr|Mr|Mrs|Ms|St)\./g, '$1§');
  return protectedText
    .split(/(?<=\.)\s+/)
    .map((s) => s.replace(/§/g, '.').trim())
    .filter((s) => s.length > 0);
}

function toNumber(word: string): number {
  const map: Record<string, number> = { one: 1, two: 2, three: 3 };
  return map[word.toLowerCase()] ?? Number(word);
}

function finalize(
  draft: Draft,
  timing: EffectTiming,
  text: string,
  cardId: string,
  field: string,
  index: number,
): CardEffect {
  const { optionDrafts, ...rest } = draft;
  const resolvedTiming = draft.timing ?? timing;
  const base: CardEffect = {
    ...rest,
    id: `${cardId}-${field}-${index}`,
    timing: resolvedTiming,
    text,
    source: 'parser',
    parserVersion: PARSER_VERSION,
  };

  // CHOOSE_ONE: финализируем опции (наследуют тайминг родителя)
  if (optionDrafts) {
    return {
      ...base,
      options: optionDrafts.map((opt, o) => ({
        label: opt.label,
        ...(opt.requiredRage !== undefined && { requiredRage: opt.requiredRage }),
        effects: opt.drafts.map((d, i) =>
          finalize(d, resolvedTiming, opt.label, cardId, `${field}-${index}-opt${o}`, i),
        ),
      })),
    };
  }

  return base;
}
