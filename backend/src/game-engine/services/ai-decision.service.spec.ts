import { AiDecisionService } from './ai-decision.service';
import { AdjacencyService } from '../engine/adjacency.service';
import { CardType, EffectType, FighterType, GamePhase, createEmptyBoardState } from '../models';
import type { GameState, Card } from '../models';

const AI = 'ai';
const HUMAN = 'human';

// манхэттен — для ассертов «строго ближе к врагу»
const manhattan = (a: { x: number; y: number }, b: { x: number; y: number }): number =>
  Math.abs(a.x - b.x) + Math.abs(a.y - b.y);

const card = (id: string, type: CardType, extra: Partial<Card> = {}): any =>
  ({ id, cardId: id, name: id, nameEn: id, nameRu: id, cardType: type, isVisible: true, ...extra });

const fighter = (id: string, ownerId: string, x: number, y: number, extra: any = {}) => ({
  id, ownerId, heroId: `${ownerId}-h`, name: id, type: FighterType.HERO,
  health: 10, maxHealth: 12, position: { x, y }, effects: [], hasSidekick: false, ...extra,
});

const makeState = (over: Partial<GameState> = {}): GameState =>
  ({
    gameId: 'g', sequenceNumber: 1, phase: GamePhase.ACTION_MANEUVER, turnCount: 1,
    currentTurnPlayerId: AI,
    players: [
      { userId: HUMAN, heroId: 'hh', health: 10, maxHealth: 10, fighterIds: ['h1'], isAlive: true },
      { userId: AI, heroId: 'ah', health: 10, maxHealth: 10, fighterIds: ['a1'], isAlive: true },
    ],
    fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 5, 5, { attackType: 'melee' })],
    decks: {}, discardPiles: {},
    handZones: { [AI]: { cards: [], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
    boardState: createEmptyBoardState(10, 10),
    metadata: { lastActionAt: new Date(), lastActionBy: AI, version: 1, actionsRemaining: 2 },
    ...over,
  }) as GameState;

describe('AiDecisionService', () => {
  const svc = new AiDecisionService(new AdjacencyService());

  it('ход бота, враг смежно + атак-карта → attack', () => {
    const st = makeState({
      fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 1, 0, { attackType: 'melee' })],
      handZones: { [AI]: { cards: [card('atk', CardType.ATTACK, { attackValue: 4 })], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
    });
    const d = svc.decide(st, AI);
    expect(d).toEqual({ kind: 'attack', attackerId: 'a1', targetId: 'h1', cardId: 'atk' });
  });

  it('ход бота, выбирает атаку с бо́льшим attackValue', () => {
    const st = makeState({
      fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 1, 0, { attackType: 'melee' })],
      handZones: { [AI]: { cards: [card('w', CardType.ATTACK, { attackValue: 2 }), card('s', CardType.VERSATILE, { attackValue: 5 })], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
    });
    expect(svc.decide(st, AI)).toMatchObject({ kind: 'attack', cardId: 's' });
  });

  it('атака: равный attackValue (ATTACK vs VERSATILE) → выбран ATTACK (не тратим VERSATILE)', () => {
    const st = makeState({
      fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 1, 0, { attackType: 'melee' })],
      handZones: {
        [AI]: {
          cards: [
            card('vers', CardType.VERSATILE, { attackValue: 4 }),
            card('atk', CardType.ATTACK, { attackValue: 4 }),
          ],
          maxSize: 7,
        },
        [HUMAN]: { cards: [], maxSize: 7 },
      },
    });
    expect(svc.decide(st, AI)).toMatchObject({ kind: 'attack', cardId: 'atk' });
  });

  it('begins maneuver before choosing movement from the post-draw hand', () => {
    expect(svc.decide(makeState(), AI)).toEqual({ kind: 'beginManeuver', expectedSequenceNumber: 1 });
  });

  it('completes a pending maneuver with a contiguous path even after spending the last action', () => {
    const st = makeState({ metadata: { actionsRemaining: 0, pendingManeuver: { id: 'm1', playerId: AI } } as any });
    const d = svc.decide(st, AI);
    expect(d?.kind).toBe('maneuver');
    if (d?.kind === 'maneuver') {
      expect(d.maneuverId).toBe('m1');
      expect(d.moves[0].fighterId).toBe('a1');
      const start = { x: 5, y: 5 };
      const enemy = { x: 0, y: 0 };
      const path = d.moves[0].path;
      const cell = path[path.length - 1];
      // клетка СТРОГО ближе к врагу, чем старт…
      expect(manhattan(cell, enemy)).toBeLessThan(manhattan(start, enemy));
      // …и в пределах movement (дефолт 2): BFS-стоимость от старта ≤ 2
      expect(manhattan(cell, start)).toBeGreaterThanOrEqual(1);
      expect(manhattan(cell, start)).toBeLessThanOrEqual(2);
      let previous = start;
      for (const next of path) {
        expect(manhattan(previous, next)).toBe(1);
        previous = next;
      }
    }
  });

  it('finishes pending maneuver before attacking with the newly drawn card', () => {
    const st = makeState({
      fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 1, 0)],
      handZones: { [AI]: { cards: [card('drawn', CardType.ATTACK, { attackValue: 5 })], maxSize: 7 } },
      metadata: { actionsRemaining: 1, pendingManeuver: { id: 'm1', playerId: AI } } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'maneuver', maneuverId: 'm1', moves: [] });
  });

  it('uses draw-only maneuver when immobilized instead of forbidden early endTurn', () => {
    const st = makeState({
      fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 5, 5, { effects: [{ type: 'immobilized' }] })],
      metadata: { actionsRemaining: 1, pendingManeuver: { id: 'm1', playerId: AI } } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'maneuver', maneuverId: 'm1', moves: [] });
  });

  it('discards the requested number of distinct owned instances before ending the turn', () => {
    const cards = Array.from({ length: 9 }, (_, i) => card(`copy-${i + 1}`, CardType.ATTACK, { cardId: 'shared' }));
    const st = makeState({
      phase: GamePhase.TURN_END,
      handZones: { [AI]: { cards, maxSize: 7 }, [HUMAN]: { cards: [card('foreign', CardType.ATTACK)], maxSize: 7 } },
      metadata: { actionsRemaining: 0, pendingHandDiscard: { id: 'd1', playerId: AI, count: 2 } } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'discardToLimit', pendingId: 'd1', cardIds: ['copy-1', 'copy-2'] });
    expect(st.handZones[AI].cards).toEqual(cards);
  });

  it.each(['pendingManeuver', 'pendingHandDiscard'])('waits while the human owns %s', (field) => {
    const st = makeState({ metadata: { actionsRemaining: 2, [field]: { id: 'choice', playerId: HUMAN, count: 1 } } as any });
    expect(svc.decide(st, AI)).toBeNull();
  });

  it('actionsRemaining 0 → endTurn', () => {
    const st = makeState({ metadata: { actionsRemaining: 0 } as any });
    expect(svc.decide(st, AI)).toEqual({ kind: 'endTurn' });
  });

  it('не ход бота → null', () => {
    expect(svc.decide(makeState({ currentTurnPlayerId: HUMAN }), AI)).toBeNull();
  });

  it('GAME_OVER → null', () => {
    expect(svc.decide(makeState({ phase: GamePhase.GAME_OVER }), AI)).toBeNull();
  });

  it('бой, бот-защитник без сыгранной защиты + есть DEFENSE → defense', () => {
    const st = makeState({
      phase: GamePhase.COMBAT,
      handZones: { [AI]: { cards: [card('def', CardType.DEFENSE, { defenseValue: 3 })], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
      metadata: { combatInfo: { attackerId: 'h1', defenderId: AI }, actionsRemaining: 2 } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'defense', cardId: 'def' });
  });

  it('бой, защита: равный defenseValue (DEFENSE vs VERSATILE) → выбран DEFENSE', () => {
    const st = makeState({
      phase: GamePhase.COMBAT,
      handZones: {
        [AI]: {
          cards: [
            card('vers', CardType.VERSATILE, { defenseValue: 3 }),
            card('def', CardType.DEFENSE, { defenseValue: 3 }),
          ],
          maxSize: 7,
        },
        [HUMAN]: { cards: [], maxSize: 7 },
      },
      metadata: { combatInfo: { attackerId: 'h1', defenderId: AI }, actionsRemaining: 2 } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'defense', cardId: 'def' });
  });

  it('бой, бот-защитник уже сыграл защиту → resolveCombat', () => {
    const st = makeState({
      phase: GamePhase.COMBAT,
      metadata: { combatInfo: { attackerId: 'h1', defenderId: AI, defenderCardId: 'def' }, actionsRemaining: 2 } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveCombat' });
  });

  // GD-039: баннер защиты проверяется по АТАКОВАННОМУ бойцу
  // (combatInfo.targetFighterId), а не по герою бота.
  const medusaFighters = () => [
    fighter('h1', HUMAN, 1, 0),
    fighter('medusa', AI, 0, 0, { name: 'Medusa' }),
    fighter('harpies', AI, 0, 1, { name: 'Harpies', type: FighterType.MINION, movement: 2 }),
  ];

  it('GD-039: атака по Harpy-сайдкику → защита с баннером Medusa НЕ легальна, играет Harpy-карту', () => {
    const st = makeState({
      phase: GamePhase.COMBAT,
      fighters: medusaFighters(),
      handZones: {
        [AI]: { cards: [
          card('medusa-high', CardType.DEFENSE, { bannerName: 'Medusa', defenseValue: 3 }),
          card('harpy-low', CardType.VERSATILE, { bannerName: 'Harpy', defenseValue: 2 }),
        ], maxSize: 7 },
        [HUMAN]: { cards: [], maxSize: 7 },
      },
      metadata: {
        combatInfo: { attackerId: 'h1', defenderId: AI, targetFighterId: 'harpies' },
        actionsRemaining: 2,
      } as any,
    });
    // текущий код берёт баннер героя бота (Medusa) → выбирает medusa-high,
    // executor его отвергнет (BANNER_MISMATCH) и матч зависнет
    expect(svc.decide(st, AI)).toEqual({ kind: 'defense', cardId: 'harpy-low' });
  });

  it('GD-039: атака по Harpy — легальна Any-карта, когда Medusa-only карт нет', () => {
    const st = makeState({
      phase: GamePhase.COMBAT,
      fighters: medusaFighters(),
      handZones: {
        [AI]: { cards: [
          card('medusa-high', CardType.DEFENSE, { bannerName: 'Medusa', defenseValue: 3 }),
          card('any-low', CardType.DEFENSE, { bannerName: 'Any', defenseValue: 2 }),
        ], maxSize: 7 },
        [HUMAN]: { cards: [], maxSize: 7 },
      },
      metadata: {
        combatInfo: { attackerId: 'h1', defenderId: AI, targetFighterId: 'harpies' },
        actionsRemaining: 2,
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'defense', cardId: 'any-low' });
  });

  it('GD-039: атака по самому Medusa → Medusa-баннер по-прежнему легален', () => {
    const st = makeState({
      phase: GamePhase.COMBAT,
      fighters: medusaFighters(),
      handZones: {
        [AI]: { cards: [
          card('medusa-high', CardType.DEFENSE, { bannerName: 'Medusa', defenseValue: 3 }),
          card('harpy-low', CardType.VERSATILE, { bannerName: 'Harpy', defenseValue: 2 }),
        ], maxSize: 7 },
        [HUMAN]: { cards: [], maxSize: 7 },
      },
      metadata: {
        combatInfo: { attackerId: 'h1', defenderId: AI, targetFighterId: 'medusa' },
        actionsRemaining: 2,
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'defense', cardId: 'medusa-high' });
  });

  it('бой, бот-защитник без карт защиты → resolveCombat (без защиты)', () => {
    const st = makeState({
      phase: GamePhase.COMBAT,
      metadata: { combatInfo: { attackerId: 'h1', defenderId: AI }, actionsRemaining: 2 } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveCombat' });
  });

  it('бой, бот — атакующий (защищается человек) → null (ждём)', () => {
    const st = makeState({
      phase: GamePhase.COMBAT,
      metadata: { combatInfo: { attackerId: 'a1', defenderId: HUMAN }, actionsRemaining: 1 } as any,
    });
    expect(svc.decide(st, AI)).toBeNull();
  });

  it('CHOOSE_ONE pending бота → resolveChoose выгодной опции (HEAL > DRAW)', () => {
    const st = makeState({
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [
          {
            id: 'pe1', type: 'CHOOSE_ONE', playerId: AI, chooseCount: 1,
            options: [{ index: 0, label: 'Draw 1 card' }, { index: 1, label: 'Recover 2 health' }],
            optionEffects: [[{ type: 'DRAW_CARD' }], [{ type: 'HEAL' }]],
          },
        ],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveChoose', effectId: 'pe1', optionIndex: 1 });
  });

  // RULE-02: «you may draw» — отказ (опция 0) лучше истощения на короткой колоде
  describe('optional draw (CHOOSE_ONE «не добирать / добрать»)', () => {
    const drawChoice = (deckCards: number) => makeState({
      decks: { [AI]: { cards: [], drawPile: Array.from({ length: deckCards }, (_, i) => card(`d${i}`, CardType.ATTACK)) } } as any,
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{
          id: 'pd', type: 'CHOOSE_ONE', playerId: AI, chooseCount: 1, optional: true,
          options: [{ index: 0, label: 'Do not draw' }, { index: 1, label: 'Draw 1 card' }],
          optionEffects: [[], [{ type: 'DRAW_CARD', value: 1 }]],
        }],
      } as any,
    });

    it('колода есть → добирает', () => {
      expect(svc.decide(drawChoice(3), AI)).toEqual({ kind: 'resolveChoose', effectId: 'pd', optionIndex: 1 });
    });

    it('колода пуста → отказ, без истощения', () => {
      expect(svc.decide(drawChoice(0), AI)).toEqual({ kind: 'resolveChoose', effectId: 'pd', optionIndex: 0 });
    });
  });

  describe('Dracula: optional TARGET_FIGHTER среди любых смежных бойцов', () => {
    const bite = (targets: string[], deckCards = 3) => makeState({
      fighters: [
        fighter('h1', HUMAN, 0, 0, { health: 6 }),
        fighter('a1', AI, 1, 0),
        fighter('sister', AI, 0, 1, { type: FighterType.MINION, health: 2 }),
      ],
      decks: { [AI]: { cards: [], drawPile: Array.from({ length: deckCards }, (_, i) => card(`d${i}`, CardType.ATTACK)) } } as any,
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pb', type: 'TARGET_FIGHTER', playerId: AI, optional: true,
          targetFighterIds: targets, damage: 1, drawAfterDamage: 1 }],
      } as any,
    });

    it('бьёт врага, а не свою Sister (хотя у неё меньше HP)', () => {
      expect(svc.decide(bite(['h1', 'sister']), AI)).toEqual({ kind: 'resolveTarget', effectId: 'pb', fighterId: 'h1' });
    });

    it('рядом только свои → отказ', () => {
      expect(svc.decide(bite(['sister']), AI)).toEqual({ kind: 'declinePending', effectId: 'pb' });
    });

    it('колода пуста (добор после урона = истощение) → отказ', () => {
      expect(svc.decide(bite(['h1', 'sister'], 0), AI)).toEqual({ kind: 'declinePending', effectId: 'pb' });
    });
  });

  // DATA-01/02: ИИ проверяет банер тем же правилом, что человек (bannerVerdict)
  describe('банеры карт бота', () => {
    const attackWith = (heroName: string, bannerName: string) => makeState({
      fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 1, 0, { name: heroName, attackType: 'melee' })],
      handZones: {
        [AI]: { cards: [card('atk', CardType.ATTACK, { attackValue: 4, bannerName })], maxSize: 7 },
        [HUMAN]: { cards: [], maxSize: 7 },
      },
    });

    it('T. Rex играет карты с банером «T-Rex», Spiderman — «Spider Man»', () => {
      expect(svc.decide(attackWith('T. Rex', 'T-Rex'), AI)).toMatchObject({ kind: 'attack', cardId: 'atk' });
      expect(svc.decide(attackWith('Spiderman', 'Spider Man'), AI)).toMatchObject({ kind: 'attack', cardId: 'atk' });
    });

    it('неизвестный банер (опечатка данных) не отнимает у бота карту — как у человека', () => {
      expect(svc.decide(attackWith('Alice', 'Allice'), AI)).toMatchObject({ kind: 'attack', cardId: 'atk' });
    });

    it('банер другого бойца игры — карту не играет', () => {
      const st = attackWith('Alice', 'h1');
      expect(svc.decide(st, AI)).not.toMatchObject({ kind: 'attack' });
    });
  });

  it('MOVE pending бота → resolveMove клеткой ближе к врагу (в пределах value)', () => {
    const st = makeState({
      fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 5, 5)],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe2', type: 'MOVE', playerId: AI, value: 3 }],
      } as any,
    });
    const d = svc.decide(st, AI);
    expect(d?.kind).toBe('resolveMove');
    if (d?.kind === 'resolveMove') {
      expect(d.fighterId).toBe('a1');
      const start = { x: 5, y: 5 };
      const enemy = { x: 0, y: 0 };
      const cell = { x: d.x, y: d.y };
      // клетка СТРОГО ближе к врагу, чем старт…
      expect(manhattan(cell, enemy)).toBeLessThan(manhattan(start, enemy));
      // …и не дальше pending.value (3) от старта
      expect(manhattan(cell, start)).toBeGreaterThanOrEqual(1);
      expect(manhattan(cell, start)).toBeLessThanOrEqual(3);
    }
  });

  it('S05 TARGET_FIGHTER pending бота → resolveTarget слабейшей живой цели', () => {
    const st = makeState({
      fighters: [
        fighter('h1', HUMAN, 0, 0),
        fighter('h2', HUMAN, 1, 0, { type: FighterType.MINION, health: 2 }),
        fighter('a1', AI, 5, 5),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe3', type: 'TARGET_FIGHTER', playerId: AI,
          targetFighterIds: ['h1', 'h2', 'h3dead'], damage: 2 }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveTarget', effectId: 'pe3', fighterId: 'h2' });
  });

  it('S05 DISCARD_CARDS pending бота → resolveDiscard наименее ценной карты (min boostValue)', () => {
    const st = makeState({
      handZones: {
        [AI]: { cards: [
          card('good', CardType.VERSATILE, { boostValue: 5 }),
          card('worst', CardType.VERSATILE, { boostValue: 1 }),
          card('mid', CardType.ATTACK, { boostValue: 3 }),
        ], maxSize: 7 },
        [HUMAN]: { cards: [card('foreign', CardType.ATTACK, { boostValue: 0 })], maxSize: 7 },
      },
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe5', type: 'DISCARD_CARDS', playerId: AI, value: 1 }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveDiscard', effectId: 'pe5', cardIds: ['worst'] });
  });

  it('uses only eligible Dr. Jekyll cards to increase Forever Hyde’s value', () => {
    const hyde = card('hyde', CardType.ATTACK, { boostValue: 1 });
    const jekyll = card('jekyll', CardType.SCHEME, { boostValue: 2 });
    const state = makeState({
      handZones: { [AI]: { cards: [hyde, jekyll], maxSize: 7 } },
      metadata: {
        ...makeState().metadata,
        pendingEffects: [{
          id: 'forever-hyde', type: 'DISCARD_CARDS', playerId: AI, optional: true, value: 1,
          discardForValue: true, selectableCardIds: [jekyll.id],
        }],
      },
    });
    expect(svc.decide(state, AI)).toEqual({ kind: 'resolveDiscard', effectId: 'forever-hyde', cardIds: [jekyll.id] });
  });

  it('S05 DISCARD_CARDS: чужой выбор (человек сбрасывает) → бот ждёт (null)', () => {
    const st = makeState({
      handZones: {
        [AI]: { cards: [card('a', CardType.ATTACK)], maxSize: 7 },
        [HUMAN]: { cards: [card('h', CardType.ATTACK)], maxSize: 7 },
      },
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe6', type: 'DISCARD_CARDS', playerId: HUMAN, value: 1 }],
      } as any,
    });
    expect(svc.decide(st, AI)).toBeNull();
  });

  it('S05 BOOST_CHOICE: атака бота проигрывает → бустит МИНИмальной достаточной картой', () => {
    const st = makeState({
      handZones: {
        [AI]: { cards: [
          card('big', CardType.VERSATILE, { boostValue: 6 }),
          card('exact', CardType.VERSATILE, { boostValue: 4 }),
          card('small', CardType.VERSATILE, { boostValue: 1 }),
        ], maxSize: 7 },
        [HUMAN]: { cards: [], maxSize: 7 },
      },
      metadata: {
        actionsRemaining: 2,
        combatInfo: { attackerId: 'a1', defenderId: HUMAN, attackerCardId: 'atk',
          attackValue: 2, defenseValue: 5 } as any,
        pendingEffects: [{ id: 'pe7', type: 'BOOST_CHOICE', playerId: AI, optional: true }],
      } as any,
    });
    // нужно ≥ 4: выбирает ровно 4, не 6
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveBoost', effectId: 'pe7', cardIds: ['exact'] });
  });

  it('S05 BOOST_CHOICE: исход уже благоприятен → declinePending (карту не тратим)', () => {
    const st = makeState({
      handZones: { [AI]: { cards: [card('big', CardType.VERSATILE, { boostValue: 6 })], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
      metadata: {
        actionsRemaining: 2,
        combatInfo: { attackerId: 'a1', defenderId: HUMAN, attackerCardId: 'atk',
          attackValue: 3, defenseValue: 0 } as any,
        pendingEffects: [{ id: 'pe8', type: 'BOOST_CHOICE', playerId: AI, optional: true }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'declinePending', effectId: 'pe8' });
  });

  it('S05 BOOST_CHOICE: ни одна карта не меняет исход → declinePending', () => {
    const st = makeState({
      handZones: { [AI]: { cards: [card('small', CardType.VERSATILE, { boostValue: 1 })], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
      metadata: {
        actionsRemaining: 2,
        combatInfo: { attackerId: 'a1', defenderId: HUMAN, attackerCardId: 'atk',
          attackValue: 2, defenseValue: 6 } as any,
        pendingEffects: [{ id: 'pe9', type: 'BOOST_CHOICE', playerId: AI, optional: true }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'declinePending', effectId: 'pe9' });
  });

  it('S05 TARGET_FIGHTER: все цели мертвы → null → decline (очередь не виснет)', () => {
    const st = makeState({
      fighters: [
        fighter('h1', HUMAN, 0, 0, { health: 0, isDefeated: true }),
        fighter('a1', AI, 5, 5),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe4', type: 'TARGET_FIGHTER', playerId: AI,
          targetFighterIds: ['h1'], damage: 2, optional: true }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'declinePending', effectId: 'pe4' });
  });

  it('S05 revive-PLACE: бот возвращает поверженную Harpy в зону Medusa на свободную клетку', () => {
    const cells = Array.from({ length: 4 }, (_, y) =>
      Array.from({ length: 8 }, (_, x) => ({ x, y, type: 'normal', zones: x <= 3 ? ['west'] : ['east'] })));
    const st = makeState({
      boardState: { width: 8, height: 4, cells, doors: {}, fog: {}, tokens: {} } as any,
      fighters: [
        fighter('medusa', AI, 2, 0, { name: 'Medusa' }),
        fighter('harpy2', AI, 1, 0, { name: 'Harpies 2', type: FighterType.MINION, health: 0, isDefeated: true, position: { x: -1, y: -1 } }),
        fighter('h1', HUMAN, 6, 0),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe5', type: 'PLACE', playerId: AI, fighterIds: ['harpy2'],
          zoneFighterName: 'Medusa', restoreFullHealth: true }],
      } as any,
    });
    const d = svc.decide(st, AI);
    expect(d?.kind).toBe('resolveMove');
    if (d?.kind === 'resolveMove') {
      expect(d.fighterId).toBe('harpy2');
      // клетка в зоне Medusa (west: x ≤ 3), свободна от живых бойцов
      expect(d.x).toBeLessThanOrEqual(3);
      const occupied = new Set(st.fighters.filter((f) => f.health > 0).map((f) => `${f.position.x},${f.position.y}`));
      expect(occupied.has(`${d.x},${d.y}`)).toBe(false);
    }
  });

  it('S06 CHOOSE_SPACE stage 1: клетка в зоне named-бойца с максимумом врагов', () => {
    const cells = Array.from({ length: 4 }, (_, y) =>
      Array.from({ length: 8 }, (_, x) => ({ x, y, type: 'normal', zones: x <= 3 ? ['west'] : ['east'] })));
    const st = makeState({
      boardState: { width: 8, height: 4, cells, doors: {}, fog: {}, tokens: {} } as any,
      fighters: [
        fighter('merlin', AI, 2, 1, { name: 'Merlin' }),
        fighter('h1', HUMAN, 0, 1, { type: FighterType.MINION }),
        fighter('h2', HUMAN, 0, 1, { type: FighterType.MINION }),
        fighter('h3', HUMAN, 2, 0),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe10', type: 'CHOOSE_SPACE', stage: 1, playerId: AI,
          zoneFighterName: 'Merlin', damage: 2 }],
      } as any,
    });
    // west (x ≤ 3): (0,1) держит ДВУХ врагов — максимум; (2,0) одного; пустые 0
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveSpace', effectId: 'pe10', x: 0, y: 1 });
  });

  it('S06 CHOOSE_SPACE stage 2: смежная anchor клетка с максимумом целей (+anchor-бонус)', () => {
    const cells = Array.from({ length: 4 }, (_, y) =>
      Array.from({ length: 8 }, (_, x) => ({ x, y, type: 'normal', zones: x <= 3 ? ['west'] : ['east'] })));
    const st = makeState({
      boardState: { width: 8, height: 4, cells, doors: {}, fog: {}, tokens: {} } as any,
      fighters: [
        fighter('a1', AI, 5, 5),
        fighter('h1', HUMAN, 4, 1),
        fighter('h2', HUMAN, 3, 1),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe11', type: 'CHOOSE_SPACE', stage: 2, playerId: AI,
          anchor: { x: 3, y: 1 }, damage: 2 }],
      } as any,
    });
    // смежные к anchor (3,1): (2,1),(4,1),(3,0),(3,2).
    // enemies(anchor)=1 (h2) → база 1 у всех; (4,1) добавляет h1 → максимум 2
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveSpace', effectId: 'pe11', x: 4, y: 1 });
  });

  it('S06 CHOOSE_SPACE stage 1: wall/obstacle/closed door непроходимы — выбирается легальная клетка, а не максимум на блокере', () => {
    const cells = Array.from({ length: 4 }, (_, y) =>
      Array.from({ length: 8 }, (_, x) => ({ x, y, type: 'normal', zones: x <= 3 ? ['west'] : ['east'] })));
    // блокеры с врагами: стена (2 врага — глобальный максимум), препятствие и
    // закрытая дверь (по 1); легальный максимум — (2,0) с h3
    cells[1][0] = { x: 0, y: 1, type: 'wall', zones: ['west'] } as any;
    cells[0][1] = { x: 1, y: 0, type: 'obstacle', zones: ['west'] } as any;
    cells[2][3] = { x: 3, y: 2, type: 'door', isOpen: false, zones: ['west'] } as any;
    const st = makeState({
      boardState: { width: 8, height: 4, cells, doors: {}, fog: {}, tokens: {} } as any,
      fighters: [
        fighter('merlin', AI, 2, 1, { name: 'Merlin' }),
        fighter('h1', HUMAN, 0, 1, { type: FighterType.MINION }),
        fighter('h2', HUMAN, 0, 1, { type: FighterType.MINION }),
        fighter('h4', HUMAN, 1, 0, { type: FighterType.MINION }),
        fighter('h5', HUMAN, 3, 2, { type: FighterType.MINION }),
        fighter('h3', HUMAN, 2, 0),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe15', type: 'CHOOSE_SPACE', stage: 1, playerId: AI,
          zoneFighterName: 'Merlin', damage: 2 }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveSpace', effectId: 'pe15', x: 2, y: 0 });
  });

  it('S06 CHOOSE_SPACE stage 1: в зоне нет ни одной проходимой клетки → null (нет resolveSpace в блокер)', () => {
    const cells = Array.from({ length: 4 }, (_, y) =>
      Array.from({ length: 8 }, (_, x) =>
        ({ x, y, type: x <= 3 ? 'wall' : 'normal', zones: x <= 3 ? ['west'] : ['east'] })));
    const st = makeState({
      boardState: { width: 8, height: 4, cells, doors: {}, fog: {}, tokens: {} } as any,
      fighters: [
        fighter('merlin', AI, 2, 1, { name: 'Merlin' }),
        fighter('h1', HUMAN, 0, 1, { type: FighterType.MINION }),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe16', type: 'CHOOSE_SPACE', stage: 1, playerId: AI,
          zoneFighterName: 'Merlin', damage: 2 }],
      } as any,
    });
    expect(svc.decide(st, AI)).toBeNull();
  });

  it('S06 CHOOSE_SPACE stage 2: смежный блокер (закрытая дверь) пропускается — берётся легальная альтернатива', () => {
    const cells = Array.from({ length: 4 }, (_, y) =>
      Array.from({ length: 8 }, (_, x) => ({ x, y, type: 'normal', zones: x <= 3 ? ['west'] : ['east'] })));
    cells[1][4] = { x: 4, y: 1, type: 'door', isOpen: false, zones: ['east'] } as any;
    const st = makeState({
      boardState: { width: 8, height: 4, cells, doors: {}, fog: {}, tokens: {} } as any,
      fighters: [
        fighter('a1', AI, 5, 5),
        fighter('h1', HUMAN, 4, 1),
        fighter('h2', HUMAN, 3, 1),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe17', type: 'CHOOSE_SPACE', stage: 2, playerId: AI,
          anchor: { x: 3, y: 1 }, damage: 2 }],
      } as any,
    });
    // (4,1) — закрытая дверь с h1, пропускается; остаются (3,0),(3,2),(2,1)
    // с базой 1 (h2 на anchor); первый по порядку обхода — (3,0)
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveSpace', effectId: 'pe17', x: 3, y: 0 });
  });

  it('S06 CHOOSE_SPACE stage 2: все смежные клетки блокированы → null', () => {
    const cells = Array.from({ length: 4 }, (_, y) =>
      Array.from({ length: 8 }, (_, x) => ({ x, y, type: 'normal', zones: x <= 3 ? ['west'] : ['east'] })));
    cells[0][3] = { x: 3, y: 0, type: 'wall', zones: ['west'] } as any;
    cells[2][3] = { x: 3, y: 2, type: 'obstacle', zones: ['west'] } as any;
    cells[1][4] = { x: 4, y: 1, type: 'door', isOpen: false, zones: ['east'] } as any;
    cells[1][2] = { x: 2, y: 1, type: 'wall', zones: ['west'] } as any;
    const st = makeState({
      boardState: { width: 8, height: 4, cells, doors: {}, fog: {}, tokens: {} } as any,
      fighters: [
        fighter('a1', AI, 5, 5),
        fighter('h1', HUMAN, 0, 0),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe18', type: 'CHOOSE_SPACE', stage: 2, playerId: AI,
          anchor: { x: 3, y: 1 }, damage: 2 }],
      } as any,
    });
    expect(svc.decide(st, AI)).toBeNull();
  });

  it('S06 DECK_TOP_PICK (PICK): первые value открытых карт, детерминированно', () => {
    const st = makeState({
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe12', type: 'DECK_TOP_PICK', mode: 'PICK', playerId: AI,
          value: 2, revealedCards: [card('p1', CardType.SCHEME), card('p2', CardType.SCHEME),
            card('p3', CardType.SCHEME), card('p4', CardType.SCHEME)] }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveDeckPick', effectId: 'pe12', cardIds: ['p1', 'p2'] });
  });

  it('S06 DECK_TOP_PICK (ORDER): полный порядок возврата как есть', () => {
    const st = makeState({
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe13', type: 'DECK_TOP_PICK', mode: 'ORDER', playerId: AI,
          value: 2, revealedCards: [card('p4', CardType.SCHEME), card('p2', CardType.SCHEME)] }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'resolveDeckPick', effectId: 'pe13', cardIds: ['p4', 'p2'] });
  });

  it('S06 DECK_TOP_PICK: пусто раскрыто → declinePending (очередь не виснет)', () => {
    const st = makeState({
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe14', type: 'DECK_TOP_PICK', mode: 'PICK', playerId: AI,
          value: 2, revealedCards: [], optional: true }],
      } as any,
    });
    expect(svc.decide(st, AI)).toEqual({ kind: 'declinePending', effectId: 'pe14' });
  });

  it.each(['interleaved', 'stale', 'unselectable'] as const)(
    'resolves Quite a Pair with two legal copies from the hand (%s)', (scenario) => {
      const first = card('a1', CardType.ATTACK, { name: 'Lagniappe', nameEn: '' });
      const second = card('a2', CardType.ATTACK, { name: 'Lagniappe', nameEn: '' });
      const other = card('b1', CardType.ATTACK, { nameEn: 'Long Shot' });
      const otherCopy = card('b2', CardType.ATTACK, { nameEn: 'Long Shot' });
      const revealedCards = scenario === 'interleaved'
        ? [first, other, second, otherCopy] : [other, otherCopy, first, second];
      const handCards = scenario === 'stale' ? [other, first, second] : revealedCards;
      const state = makeState({
        handZones: { [AI]: { cards: handCards, maxSize: 7 } },
        metadata: {
          ...makeState().metadata,
          pendingEffects: [{
            id: 'pair', type: 'REVEALED_CARD_CHOICE', cardChoice: 'REVEAL_MATCHING_PAIR',
            playerId: AI, cardOwnerId: AI, value: 2, optional: true, revealedCards,
            ...(scenario === 'unselectable' ? { selectableCardIds: [other.id, first.id, second.id] } : {}),
          }],
        },
      });
      expect(svc.decide(state, AI)).toEqual({ kind: 'resolveDeckPick', effectId: 'pair', cardIds: [first.id, second.id] });
    },
  );

  it('declines a restored Quite a Pair choice when a duplicate is no longer in the hand', () => {
    const first = card('a1', CardType.ATTACK, { nameEn: 'Lagniappe' });
    const second = card('a2', CardType.ATTACK, { nameEn: 'Lagniappe' });
    const state = makeState({
      handZones: { [AI]: { cards: [first], maxSize: 7 } },
      metadata: {
        ...makeState().metadata,
        pendingEffects: [{
          id: 'pair', type: 'REVEALED_CARD_CHOICE', cardChoice: 'REVEAL_MATCHING_PAIR',
          playerId: AI, cardOwnerId: AI, value: 2, optional: true, revealedCards: [first, second],
        }],
      },
    });
    expect(svc.decide(state, AI)).toEqual({ kind: 'declinePending', effectId: 'pair' });
  });

  it('selects an eligible defense for Loki instead of the first card in the revealed hand', () => {
    const attack = card('attack', CardType.ATTACK);
    const defense = card('defense', CardType.DEFENSE);
    const state = makeState({
      metadata: {
        ...makeState().metadata,
        pendingEffects: [{
          id: 'looking-for-trouble', type: 'REVEALED_CARD_CHOICE', cardChoice: 'REPLACE_OPPOSING_DEFENSE',
          playerId: AI, cardOwnerId: HUMAN, value: 1, revealedCards: [attack, defense],
          selectableCardIds: [defense.id],
        }],
      },
    });
    expect(svc.decide(state, AI)).toEqual({
      kind: 'resolveDeckPick', effectId: 'looking-for-trouble', cardIds: [defense.id],
    });
  });

  describe('GD-039: fighter-selection pending (fighterIds / fighterName / anyOwner / targetsOpponent)', () => {
    // Боец для резолва обязан проходить валидацию executor'а
    // (fighterIds, ownership, fighterName) — иначе mandatory-MOVE strand'ит
    // очередь и матч виснет.

    it('MOVE anyOwner (Skirmish): fighterIds не содержит aiHero → выбран свой боец ИЗ списка', () => {
      const st = makeState({
        fighters: [
          fighter('h1', HUMAN, 0, 0),
          fighter('a1', AI, 9, 9),
          fighter('a2', AI, 4, 4, { type: FighterType.MINION, movement: 2 }),
        ],
        metadata: {
          actionsRemaining: 2,
          pendingEffects: [{ id: 'skirmish', type: 'MOVE', playerId: AI, anyOwner: true,
            fighterIds: ['h1', 'a2'], value: 2 }],
        } as any,
      });
      const d = svc.decide(st, AI);
      expect(d?.kind).toBe('resolveMove');
      if (d?.kind === 'resolveMove') {
        expect(['h1', 'a2']).toContain(d.fighterId);
        expect(d.fighterId).not.toBe('a1'); // aiHero не входит в fighterIds
        expect(d.fighterId).toBe('a2'); // предпочитаем своего бойца
        expect(manhattan({ x: d.x, y: d.y }, { x: 0, y: 0 })).toBeLessThan(manhattan({ x: 4, y: 4 }, { x: 0, y: 0 }));
      }
    });

    it('MOVE targetsOpponent: fighterIds называет НЕ ближайшего врага → двигается он', () => {
      const st = makeState({
        fighters: [
          fighter('h1', HUMAN, 1, 1),
          fighter('h2', HUMAN, 5, 5),
          fighter('a1', AI, 0, 0),
        ],
        metadata: {
          actionsRemaining: 2,
          pendingEffects: [{ id: 'push', type: 'MOVE', playerId: AI, targetsOpponent: true,
            fighterIds: ['h2'], value: 2 }],
        } as any,
      });
      const d = svc.decide(st, AI);
      expect(d?.kind).toBe('resolveMove');
      if (d?.kind === 'resolveMove') {
        expect(d.fighterId).toBe('h2'); // не h1 (ближайший, но вне fighterIds)
        // нейтральный резолв: враг остаётся на месте
        expect(d.x).toBe(5);
        expect(d.y).toBe(5);
      }
    });

    it('MOVE с fighterName-ограничением: выбран боец, чьё имя матчится', () => {
      const st = makeState({
        fighters: [
          fighter('h1', HUMAN, 0, 0),
          fighter('a1', AI, 3, 3, { name: 'Medusa' }),
          fighter('a2', AI, 4, 4, { name: 'Daredevil 1', type: FighterType.MINION, movement: 2 }),
        ],
        metadata: {
          actionsRemaining: 2,
          pendingEffects: [{ id: 'named', type: 'MOVE', playerId: AI,
            fighterIds: ['a1', 'a2'], fighterName: 'Daredevil', value: 2 }],
        } as any,
      });
      const d = svc.decide(st, AI);
      expect(d?.kind).toBe('resolveMove');
      if (d?.kind === 'resolveMove') {
        expect(d.fighterId).toBe('a2');
        expect(manhattan({ x: d.x, y: d.y }, { x: 0, y: 0 })).toBeLessThan(manhattan({ x: 4, y: 4 }, { x: 0, y: 0 }));
      }
    });
  });

  it('S05 revive-PLACE: зона полностью занята живыми → null → decline (не зависает)', () => {
    const cells = Array.from({ length: 1 }, (_, y) =>
      Array.from({ length: 2 }, (_, x) => ({ x, y, type: 'normal', zones: x === 0 ? ['west'] : ['east'] })));
    const st = makeState({
      boardState: { width: 2, height: 1, cells, doors: {}, fog: {}, tokens: {} } as any,
      fighters: [
        fighter('medusa', AI, 0, 0, { name: 'Medusa' }),
        fighter('harpy2', AI, 0, 0, { name: 'Harpies 2', type: FighterType.MINION, health: 0, isDefeated: true }),
        fighter('h1', HUMAN, 1, 0),
      ],
      metadata: {
        actionsRemaining: 2,
        pendingEffects: [{ id: 'pe6', type: 'PLACE', playerId: AI, fighterIds: ['harpy2'],
          zoneFighterName: 'Medusa', restoreFullHealth: true }],
      } as any,
    });
    expect(svc.decide(st, AI)).toBeNull();
  });

  describe('Tactical AI upgrade (schemes, ranged kiting, boosts, smart hand & combat valuation)', () => {
    it('plays a direct-damage SCHEME card when out of melee attack range', () => {
      const cells = Array.from({ length: 4 }, (_, y) =>
        Array.from({ length: 6 }, (_, x) => ({ x, y, type: 'normal', zones: ['arena'] })));
      const gaze = card('gaze', CardType.SCHEME, {
        bannerName: 'Medusa',
        effects: [{ id: 'e1', type: EffectType.DAMAGE, value: 2, text: 'Deal 2 damage to any fighter in your zone' } as any],
      });
      const st = makeState({
        boardState: { width: 6, height: 4, cells, doors: {}, fog: {}, tokens: {} } as any,
        fighters: [
          fighter('h1', HUMAN, 5, 0, { health: 6 }),
          fighter('medusa', AI, 0, 0, { name: 'Medusa', attackType: 'ranged' }),
        ],
        handZones: { [AI]: { cards: [gaze], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
      });
      expect(svc.decide(st, AI)).toEqual({ kind: 'scheme', cardId: 'gaze' });
    });

    it('plays a HEAL scheme when hero is injured, and skips it at full HP', () => {
      const healScheme = card('elixir', CardType.SCHEME, {
        effects: [{ id: 'e1', type: EffectType.HEAL, value: 3 } as any],
      });
      const injured = makeState({
        fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 5, 5, { health: 6, maxHealth: 14 })],
        handZones: { [AI]: { cards: [healScheme], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
      });
      expect(svc.decide(injured, AI)).toEqual({ kind: 'scheme', cardId: 'elixir' });

      const healthy = makeState({
        fighters: [fighter('h1', HUMAN, 0, 0), fighter('a1', AI, 5, 5, { health: 14, maxHealth: 14 })],
        handZones: { [AI]: { cards: [healScheme], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
      });
      expect(svc.decide(healthy, AI)).toEqual({ kind: 'beginManeuver', expectedSequenceNumber: 1 });
    });

    it('refuses a DRAW scheme that would cause deck exhaustion fatigue', () => {
      const drawScheme = card('prophecy', CardType.SCHEME, {
        effects: [{ id: 'e1', type: EffectType.DRAW_CARD, value: 2 } as any],
      });
      const st = makeState({
        decks: { [AI]: { cards: [], drawPile: [card('last', CardType.ATTACK)] } } as any,
        handZones: { [AI]: { cards: [drawScheme], maxSize: 7 }, [HUMAN]: { cards: [], maxSize: 7 } },
      });
      expect(svc.decide(st, AI)).toEqual({ kind: 'beginManeuver', expectedSequenceNumber: 1 });
    });

    it('kites with a ranged hero away from an adjacent melee enemy while staying in the same zone', () => {
      const cells = Array.from({ length: 1 }, (_, y) =>
        Array.from({ length: 6 }, (_, x) => ({ x, y, type: 'normal', zones: ['hall'] })));
      const st = makeState({
        boardState: { width: 6, height: 1, cells, doors: {}, fog: {}, tokens: {} } as any,
        fighters: [
          fighter('arthur', HUMAN, 0, 0, { attackType: 'melee' }),
          fighter('medusa', AI, 1, 0, { name: 'Medusa', attackType: 'ranged', movement: 2 }),
        ],
        metadata: { actionsRemaining: 1, pendingManeuver: { id: 'm-kite', playerId: AI } } as any,
      });
      const d = svc.decide(st, AI);
      expect(d?.kind).toBe('maneuver');
      if (d?.kind === 'maneuver') {
        expect(d.moves.length).toBe(1);
        const end = d.moves[0].path[d.moves[0].path.length - 1];
        expect(end.x).toBeGreaterThanOrEqual(2); // stepped out of melee adjacency while staying in zone 'hall'
      }
    });

    it('boosts a maneuver when a boost card bridges the exact gap into melee attack range', () => {
      const st = makeState({
        fighters: [
          fighter('h1', HUMAN, 0, 0, { health: 6 }),
          fighter('a1', AI, 4, 0, { attackType: 'melee', movement: 2 }),
        ],
        handZones: {
          [AI]: {
            cards: [
              card('heavy', CardType.ATTACK, { attackValue: 5, boostValue: 2 }),
              card('fodder', CardType.SCHEME, { boostValue: 2 }),
              card('def', CardType.DEFENSE, { defenseValue: 3, boostValue: 1 }),
            ],
            maxSize: 7,
          },
          [HUMAN]: { cards: [], maxSize: 7 },
        },
        metadata: { actionsRemaining: 1, pendingManeuver: { id: 'm-boost', playerId: AI } } as any,
      });
      const d = svc.decide(st, AI);
      expect(d?.kind).toBe('maneuver');
      if (d?.kind === 'maneuver') {
        expect(d.boostCardId).toBe('fodder');
        const end = d.moves[0].path[d.moves[0].path.length - 1];
        expect(manhattan(end, { x: 0, y: 0 })).toBe(1);
      }
    });

    it('attaches a face-down abilityBoostCardId when King Arthur attacks the enemy hero with a full hand', () => {
      const st = makeState({
        fighters: [
          fighter('h1', HUMAN, 0, 0, { health: 10 }),
          fighter('arthur', AI, 1, 0, { name: 'King Arthur', heroSlug: 'king-arthur', attackType: 'melee' }),
        ],
        handZones: {
          [AI]: {
            cards: [
              card('excal', CardType.ATTACK, { attackValue: 6, boostValue: 3 }),
              card('boost1', CardType.SCHEME, { boostValue: 3 }),
              card('def1', CardType.DEFENSE, { defenseValue: 3, boostValue: 1 }),
              card('atk2', CardType.ATTACK, { attackValue: 3, boostValue: 2 }),
            ],
            maxSize: 7,
          },
          [HUMAN]: { cards: [], maxSize: 7 },
        },
      });
      const d = svc.decide(st, AI);
      expect(d).toEqual({
        kind: 'attack',
        attackerId: 'arthur',
        targetId: 'h1',
        cardId: 'excal',
        abilityBoostCardId: 'boost1',
      });
    });

    it('preserves Feint for defense instead of wasting it on attack when another solid attack exists', () => {
      const st = makeState({
        fighters: [fighter('h1', HUMAN, 0, 0, { health: 10 }), fighter('a1', AI, 1, 0, { attackType: 'melee' })],
        handZones: {
          [AI]: {
            cards: [
              card('feint', CardType.VERSATILE, {
                attackValue: 2, defenseValue: 2,
                effects: [{ id: 'e1', type: EffectType.CANCEL_EFFECTS } as any],
              }),
              card('strike', CardType.ATTACK, { attackValue: 2 }),
            ],
            maxSize: 7,
          },
          [HUMAN]: { cards: [], maxSize: 7 },
        },
      });
      expect(svc.decide(st, AI)).toMatchObject({ kind: 'attack', cardId: 'strike' });
    });

    it('discards lowest-value / dead-banner cards first on discardToLimit instead of slicing index 0', () => {
      const st = makeState({
        phase: GamePhase.TURN_END,
        fighters: [
          fighter('h1', HUMAN, 0, 0),
          fighter('arthur', AI, 1, 0, { name: 'King Arthur' }),
          fighter('merlin', AI, -1, -1, { name: 'Merlin', health: 0, isDefeated: true, type: FighterType.MINION }),
        ],
        handZones: {
          [AI]: {
            cards: [
              card('excalibur', CardType.ATTACK, { attackValue: 6, boostValue: 3, bannerName: 'King Arthur' }),
              card('feint', CardType.VERSATILE, { attackValue: 2, defenseValue: 2, effects: [{ id: 'c', type: EffectType.CANCEL_EFFECTS } as any] }),
              card('dead-merlin', CardType.ATTACK, { attackValue: 3, boostValue: 1, bannerName: 'Merlin' }),
              card('weak-scheme', CardType.SCHEME, { boostValue: 1 }),
            ],
            maxSize: 2,
          },
          [HUMAN]: { cards: [], maxSize: 7 },
        },
        metadata: { actionsRemaining: 0, pendingHandDiscard: { id: 'd-smart', playerId: AI, count: 2 } } as any,
      });
      expect(svc.decide(st, AI)).toEqual({
        kind: 'discardToLimit',
        pendingId: 'd-smart',
        cardIds: ['dead-merlin', 'weak-scheme'],
      });
    });

    it('pushes an adjacent melee enemy away from a ranged AI hero on targetsOpponent MOVE', () => {
      const st = makeState({
        fighters: [
          fighter('h1', HUMAN, 1, 0, { attackType: 'melee' }),
          fighter('medusa', AI, 0, 0, { name: 'Medusa', attackType: 'ranged' }),
        ],
        metadata: {
          actionsRemaining: 2,
          pendingEffects: [{ id: 'push-away', type: 'MOVE', playerId: AI, targetsOpponent: true, fighterIds: ['h1'], value: 2 }],
        } as any,
      });
      const d = svc.decide(st, AI);
      expect(d?.kind).toBe('resolveMove');
      if (d?.kind === 'resolveMove') {
        expect(d.fighterId).toBe('h1');
        expect(manhattan({ x: d.x, y: d.y }, { x: 0, y: 0 })).toBeGreaterThan(1);
      }
    });
  });
});
