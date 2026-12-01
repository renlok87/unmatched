import {
  CardEffect,
  EffectCondition,
  EffectTarget,
  EffectTiming,
  EffectType,
} from '../../models/card.model';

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
export type OptionDraft = { label: string; drafts: Draft[]; requiredRage?: number };

/** Промежуточный эффект без id/text/source — их доклеивает finalize */
export type Draft = Omit<CardEffect, 'id' | 'timing' | 'options'> & {
  timing?: EffectTiming;
  /** Внутреннее поле парсера: опции CHOOSE_ONE до finalize (→ options) */
  optionDrafts?: OptionDraft[];
};

export const UNCANCELLABLE_CARD_RE = /\bthis card'?s effects? cannot be cancell?ed\b/i;
/** «(This effect cannot be canceled.)» — неотменяем только эффект этого поля */
export const UNCANCELLABLE_EFFECT_RE = /\(\s*this effect cannot be cancell?ed\.?\s*\)/i;

export function spendRage(cost: number, label: string, drafts: Draft[]): OptionDraft {
  return { label, requiredRage: cost, drafts: [{ type: EffectType.MODIFY_RAGE, value: -cost }, ...drafts] };
}

export function isBasketDefenseText(text: string | null | undefined): boolean {
  return !!text && /^⚔️? You may play this card as a defense card\.?$/iu.test(clean(text));
}

export function parseDamageTarget(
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
export function parseFighterRef(phrase: string): Pick<Draft, 'target' | 'fighterName'> {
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

export function parseInlineCondition(cond: string): EffectCondition | null {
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

/** Скобочные пояснения «(This is in addition…)» режем, пробелы схлопываем */
export function clean(raw: string): string {
  return raw
    .replace(/\([^)]*\)/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Разбивка на предложения с защитой аббревиатур (Dr. Watson) */
export function splitSentences(text: string): string[] {
  const protectedText = text.replace(/\b(Dr|Mr|Mrs|Ms|St)\./g, '$1§');
  return protectedText
    .split(/(?<=\.)\s+/)
    .map((s) => s.replace(/§/g, '.').trim())
    .filter((s) => s.length > 0);
}

export function toNumber(word: string): number {
  const map: Record<string, number> = { one: 1, two: 2, three: 3 };
  return map[word.toLowerCase()] ?? Number(word);
}

export function finalize(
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
