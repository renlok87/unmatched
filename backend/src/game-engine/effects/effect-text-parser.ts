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
  EffectTiming,
  EffectType,
} from '../models/card.model';
import {
  CardEffectTexts,
  Draft,
  PARSER_VERSION,
  ParseResult,
  UNCANCELLABLE_CARD_RE,
  UNCANCELLABLE_EFFECT_RE,
  clean,
  finalize,
  isBasketDefenseText,
  splitSentences,
  toNumber,
} from './parser/parser.types';
import { boostedWith, matchOngoing } from './parser/hero-matchers';
import { matchChooseOne, matchCompound, matchDoBoth } from './parser/compound-matcher';
import { parseSentence } from './parser/sentence-matcher';

export { PARSER_VERSION, CardEffectTexts, ParseResult, isBasketDefenseText };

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
    ['boost', null],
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
  // пусты (или содержат лишь ON_BOOST / ONGOING_SCHEME).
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
 * be canceled».
 */
export function isUncancellableCardText(text: string | null | undefined): boolean {
  return !!text && UNCANCELLABLE_CARD_RE.test(text);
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
  _timing: EffectTiming,
): { drafts: Array<{ draft: Draft; text: string }>; unsupported: string[] } {
  const text = clean(raw);
  const drafts: Array<{ draft: Draft; text: string }> = [];
  const unsupported: string[] = [];

  // --- Lurking-форма: «Draw N cards and choose 1 effect: - … - …» ---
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
  }

  // --- CHOOSE_ONE: «Choose one: …» ---
  const choose = matchChooseOne(text);
  if (choose) {
    drafts.push({ draft: choose, text });
    for (const opt of choose.optionDrafts ?? []) {
      if (opt.drafts.some((d) => d.type === EffectType.UNSUPPORTED)) unsupported.push(opt.label);
    }
    return { drafts, unsupported };
  }

  // --- «Do both: - … - …» ---
  const both = matchDoBoth(text);
  if (both) {
    both.drafts.forEach((draft) => drafts.push({ draft, text }));
    unsupported.push(...both.unsupported);
    return { drafts, unsupported };
  }

  // --- Компаунд-матчеры по полному тексту ---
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
