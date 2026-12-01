/**
 * DE-016 (W-11 server spike; D-DE-11 / F-11, SD-10, SD-16): a choice without
 * a legal target is never left waiting for input.
 *
 *  - PLACE without an eligible fighter / without a free space is not opened;
 *  - MOVE whose fighters cannot reach any free space other than their own is
 *    not opened (the zero step is applied without input);
 *  - a later choice of the queue is checked when it becomes the head (the
 *    drain), so an EACH move blocked only by an earlier mover is kept;
 *  - hero hooks (Leonardo's pending move at turn start) obey the same rule;
 *  - the reason reaches the client: metadata.skippedEffects (reason
 *    NO_VALID_TARGETS → why.effect.no.targets), survives save/load (key `se`)
 *    and the opponent's projection.
 * Engine-level: production executor (s03Engine) + real serializer.
 */
import type { CardEffect, GameState, PendingEffect, SkippedEffect } from '../models';
import { CardType, EffectTarget, EffectTiming, EffectType, FighterType, GamePhase, SKIPPED_EFFECTS_KEPT } from '../models';
import { s03Engine, s03Fixture } from '../../test/fixtures/s03-engine.fixture';
import { GameStateService } from '../../games/game-state.service';
import { AdjacencyService } from '../engine/adjacency.service';
import { DeckManagementService } from '../services/deck-management.service';
import { GenericHeroAbilityHandler } from '../abilities/generic-hero-ability.handler';
import { ABILITY_CONFIGS } from '../abilities/ability-config';
import { parseCardEffectTexts } from './effect-text-parser';
import { NO_VALID_TARGETS_MESSAGE, pendingHasValidTarget, withSkippedEffect } from './pending-targets';

const { executor, registry } = s03Engine();
const zone = new AdjacencyService();
registry.registerExtended(new GenericHeroAbilityHandler(
  ABILITY_CONFIGS.find((c) => c.heroId === 'leonardo')!,
  { deck: new DeckManagementService(), zone } as never,
));

const ctx = (state: GameState, userId = 'a') =>
  ({ userId, gameId: state.gameId, currentState: state }) as never;

/**
 * s03 board 8×2: a (hero, p a) (0,0), helper (minion, p a) (0,1), b (hero, p b) (7,0).
 * `boxed` adds two more p b fighters so that neither a nor helper can reach a free space:
 * b at (1,0), b2 at (1,1) — enemies block, the ally's space is no endpoint.
 */
function base(opts: { boxed?: boolean; hand?: CardEffect[] } = {}): GameState {
  const state = s03Fixture(0, 2);
  let fighters = state.fighters;
  if (opts.boxed) {
    fighters = [
      ...fighters.map((f) => (f.id === 'b' ? { ...f, position: { x: 1, y: 0 } } : f)),
      { ...fighters.find((f) => f.id === 'b')!, id: 'b2', name: 'b2', type: FighterType.MINION,
        position: { x: 1, y: 1 } },
    ];
  }
  const card = opts.hand
    ? [{ id: 's1', cardId: 's1', name: 'Scheme', nameEn: 'Scheme', nameRu: 'Scheme',
        cardType: CardType.SCHEME, effects: opts.hand, isVisible: true }]
    : [];
  return {
    ...state,
    fighters,
    handZones: { ...state.handZones, a: { cards: card as never, maxSize: 7 } },
  };
}

const effect = (over: Partial<CardEffect>): CardEffect =>
  ({ id: 's1-e1', timing: EffectTiming.ON_PLAY, value: 1, text: 'printed text', ...over }) as CardEffect;

async function playScheme(state: GameState) {
  const r = await executor.executePlayScheme({ gameId: state.gameId, cardId: 's1' } as never, ctx(state));
  expect(r.error).toBeUndefined();
  expect(r.success).toBe(true);
  return r;
}

const notes = (s: GameState): readonly SkippedEffect[] => s.metadata.skippedEffects ?? [];

describe('DE-016: PLACE without a legal target', () => {
  it('does not open a PLACE for a fighter that is not in play and notes the skip', async () => {
    const state = base({ hand: [effect({ type: EffectType.PLACE, fighterName: 'Ghost', text: 'Place Ghost' })] });
    const r = await playScheme(state);
    const after = r.gameState!;
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(after)).toEqual([{
      n: 1, seq: 10, reason: 'NO_VALID_TARGETS', playerId: 'a', effectId: 's1-e1-p0', kind: 'PLACE',
      text: 'Place Ghost',
    }]);
    expect(r.metadata?.appliedEffects).toEqual([
      expect.objectContaining({ success: false, effectId: 's1-e1', message: NO_VALID_TARGETS_MESSAGE }),
    ]);
    // The action is spent and the turn goes on: nothing waits for input.
    expect(after.sequenceNumber).toBe(11);
    expect(after.metadata.actionsRemaining).toBe(1);
  });

  it('does not open a PLACE for a defeated named fighter', async () => {
    const state = base({ hand: [effect({ type: EffectType.PLACE, fighterName: 'helper' })] });
    const defeated = { ...state, fighters: state.fighters.map((f) =>
      (f.id === 'helper' ? { ...f, health: 0, isDefeated: true } : f)) };
    const after = (await playScheme(defeated)).gameState!;
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(after).map((n) => n.kind)).toEqual(['PLACE']);
  });

  it('keeps a PLACE that has an eligible fighter and a free space', async () => {
    const after = (await playScheme(base({ hand: [effect({ type: EffectType.PLACE, fighterName: 'helper' })] })))
      .gameState!;
    expect(after.metadata.pendingEffects).toEqual([expect.objectContaining({ type: 'PLACE', fighterName: 'helper' })]);
    expect(after.metadata.skippedEffects).toBeUndefined();
  });

  it('checks the zone of a revive PLACE (no free space in the zone → skipped)', () => {
    const state = base();
    const zoned: GameState = {
      ...state,
      boardState: {
        ...state.boardState,
        cells: state.boardState.cells.map((row) => row.map((c) => ({ ...c, zones: c.x <= 1 ? ['z1'] : ['z2'] }))),
      },
      fighters: [
        ...state.fighters,
        { ...state.fighters.find((f) => f.id === 'helper')!, id: 'harpy', name: 'Harpy 2', health: 0,
          isDefeated: true, position: { x: 5, y: 1 } },
        { ...state.fighters.find((f) => f.id === 'b')!, id: 'b2', position: { x: 1, y: 0 } },
        { ...state.fighters.find((f) => f.id === 'b')!, id: 'b3', position: { x: 1, y: 1 } },
      ],
    };
    const revive: PendingEffect = { id: 'r1', type: 'PLACE', playerId: 'a', fighterIds: ['harpy'],
      zoneFighterName: 'a', restoreFullHealth: true, optional: true };
    // z1 = x 0..1: a, helper, b2, b3 fill all four spaces
    expect(pendingHasValidTarget(zoned, revive, zone)).toBe(false);
    const freed = { ...zoned, fighters: zoned.fighters.filter((f) => f.id !== 'b3') };
    expect(pendingHasValidTarget(freed, revive, zone)).toBe(true);
  });
});

describe('DE-016: MOVE without a reachable space', () => {
  it('does not open a MOVE when no own fighter can reach a free space', async () => {
    const after = (await playScheme(base({ boxed: true,
      hand: [effect({ type: EffectType.MOVE, value: 2, text: 'Move up to 2 spaces' })] }))).gameState!;
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(after)).toEqual([expect.objectContaining({ kind: 'MOVE', reason: 'NO_VALID_TARGETS', n: 1 })]);
    // The zero step: nobody moved, no trail of an effect move.
    expect(after.fighters.find((f) => f.id === 'a')!.position).toEqual({ x: 0, y: 0 });
    expect(after.metadata.lastMovement).toBeUndefined();
  });

  it('keeps the MOVE when one eligible fighter can move', async () => {
    const boxed = base({ boxed: true, hand: [effect({ type: EffectType.MOVE, value: 2 })] });
    const loose = { ...boxed, fighters: boxed.fighters.filter((f) => f.id !== 'b2') };
    const after = (await playScheme(loose)).gameState!;
    expect(after.metadata.pendingEffects).toEqual([expect.objectContaining({ type: 'MOVE', value: 2 })]);
  });

  it('checks a later EACH move when it becomes the head, after the earlier mover', async () => {
    // a (0,0) can step to (1,0); helper (0,1) is blocked by enemy b2 (1,1) and
    // can only reach a's space — legal once a has moved away.
    const state0 = base({ hand: [effect({ type: EffectType.MOVE, target: EffectTarget.EACH_OWN_FIGHTER, value: 1 })] });
    const state = { ...state0, fighters: [...state0.fighters,
      { ...state0.fighters.find((f) => f.id === 'b')!, id: 'b2', position: { x: 1, y: 1 } }] };
    const played = (await playScheme(state)).gameState!;
    const queue = played.metadata.pendingEffects!;
    expect(queue.map((p) => p.fighterIds)).toEqual([['a'], ['helper']]);

    const moved = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: queue[0].id, fighterId: 'a', x: 1, y: 0 }, ctx(played));
    expect(moved.success).toBe(true);
    expect(moved.gameState!.metadata.pendingEffects!.map((p) => p.id)).toEqual([queue[1].id]);
    expect(moved.gameState!.metadata.skippedEffects).toBeUndefined();

    // a stays (zero step): helper has nowhere to go → dropped by the drain.
    const stayed = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: queue[0].id, fighterId: 'a', x: 0, y: 0 }, ctx(played));
    expect(stayed.success).toBe(true);
    expect(stayed.gameState!.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(stayed.gameState!)).toEqual([expect.objectContaining({
      effectId: queue[1].id, kind: 'MOVE', playerId: 'a', seq: played.sequenceNumber + 1,
    })]);
  });

  it('the drain drops a dead head and resumes the deferred turn transfer exactly once', async () => {
    const state = s03Fixture(0, 0);
    const ok: PendingEffect = { id: 'pe1', type: 'MOVE', playerId: 'a', fighterIds: ['a'], value: 1, text: 'Move 1' };
    const dead: PendingEffect = { id: 'pe2', type: 'PLACE', playerId: 'a', fighterName: 'Ghost', text: 'Place Ghost' };
    const queued: GameState = { ...state, metadata: { ...state.metadata,
      pendingEffects: [ok, dead], pendingTurnEnd: { playerId: 'a', endEffectsApplied: true } } };
    const r = await executor.executeResolvePendingEffect(
      { gameId: state.gameId, effectId: 'pe1', fighterId: 'a', x: 1, y: 0 }, ctx(queued));
    expect(r.success).toBe(true);
    const after = r.gameState!;
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(after.metadata.pendingTurnEnd).toBeUndefined();
    expect(after.currentTurnPlayerId).toBe('b');
    expect(after.sequenceNumber).toBe(11);
    expect(notes(after).map((n) => [n.effectId, n.kind])).toEqual([['pe2', 'PLACE']]);
  });
});

describe('DE-016: hero hooks and automatic effects', () => {
  function leonardoTurn(boxed: boolean): GameState {
    const state = s03Fixture(0, 0);
    const fighters = state.fighters.map((f) => {
      if (f.id === 'b') return { ...f, heroSlug: 'leonardo' };
      if (boxed && f.id === 'a') return { ...f, position: { x: 6, y: 0 } };
      if (boxed && f.id === 'helper') return { ...f, position: { x: 7, y: 1 } };
      return f;
    });
    return { ...state, fighters };
  }

  it('drops Leonardo\'s turn-start move when his fighter is boxed in', async () => {
    const r = await executor.executeEndTurn({ gameId: 's03' } as never, ctx(leonardoTurn(true)));
    expect(r.error).toBeUndefined();
    const after = r.gameState!;
    expect(after.currentTurnPlayerId).toBe('b');
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(after)).toEqual([expect.objectContaining({ playerId: 'b', kind: 'MOVE', reason: 'NO_VALID_TARGETS' })]);
  });

  it('keeps Leonardo\'s turn-start move when his fighter can step', async () => {
    const r = await executor.executeEndTurn({ gameId: 's03' } as never, ctx(leonardoTurn(false)));
    expect(r.gameState!.metadata.pendingEffects).toEqual([expect.objectContaining({ type: 'MOVE', playerId: 'b' })]);
    expect(r.gameState!.metadata.skippedEffects).toBeUndefined();
  });

  it('notes an automatic effect without targets (damage to adjacent enemies, none adjacent)', async () => {
    const after = (await playScheme(base({ hand: [effect({ type: EffectType.DAMAGE,
      target: EffectTarget.ENEMIES_ADJACENT_TO_SELF, value: 2, text: 'Deal 2 damage' })] }))).gameState!;
    expect(notes(after)).toEqual([expect.objectContaining({ effectId: 's1-e1', kind: 'DAMAGE', text: 'Deal 2 damage' })]);
    expect(after.fighters.every((f) => f.health === 10)).toBe(true);
  });
});

describe('DE-016: the reason reaches the client', () => {
  it('numbers notes monotonically and keeps the last SKIPPED_EFFECTS_KEPT', () => {
    let state = s03Fixture();
    for (let i = 0; i < SKIPPED_EFFECTS_KEPT + 3; i++) {
      state = withSkippedEffect(state, { playerId: 'a', effectId: `e${i}`, kind: 'MOVE' });
    }
    const kept = notes(state);
    expect(kept).toHaveLength(SKIPPED_EFFECTS_KEPT);
    expect(kept[0].n).toBe(4);
    expect(kept[kept.length - 1]).toMatchObject({ n: SKIPPED_EFFECTS_KEPT + 3, effectId: `e${SKIPPED_EFFECTS_KEPT + 2}` });
  });

  it('survives save/load (key `se`) and the opponent\'s projection; old saves read as none', async () => {
    const after = (await playScheme(base({ hand: [effect({ type: EffectType.PLACE, fighterName: 'Ghost' })] })))
      .gameState!;
    const serializer = new GameStateService({} as never, {} as never);
    const wire = JSON.parse(JSON.stringify(serializer.serialize(after)));
    expect(wire.m.se).toHaveLength(1);
    const loaded = serializer.deserialize(wire);
    expect(loaded.metadata.skippedEffects).toEqual(after.metadata.skippedEffects);
    expect(serializer.filterPrivateData(loaded, 'b').metadata.skippedEffects).toEqual(after.metadata.skippedEffects);
    delete wire.m.se;
    expect(serializer.deserialize(wire).metadata.skippedEffects).toBeUndefined();
  });
});

describe('TBUG-001: pruning head pending invalidated by subsequent sub-effect or exhaustion', () => {
  const fullEngine = s03Engine({ abilities: true });

  it('Sherlock Holmes — Administer Aid: empty-deck exhaustion kills Dr. Watson and prunes queued PLACE without deadlock', async () => {
    const parsed = parseCardEffectTexts(
      { fullText: 'Place Dr. Watson in a space adjacent to Holmes. Holmes recovers 1 health. Draw 1 card.' },
      'administer-aid',
    );
    expect(parsed.unsupported).toEqual([]);
    const state0 = s03Fixture(0, 2);
    const adminAid = {
      id: 'administer-aid::0',
      cardId: 'administer-aid',
      name: 'Administer Aid',
      nameEn: 'Administer Aid',
      nameRu: 'Оказать помощь',
      cardType: CardType.SCHEME,
      bannerName: 'Dr. Watson',
      effects: parsed.effects,
      isVisible: true,
    };
    const state: GameState = {
      ...state0,
      fighters: state0.fighters.map((f) => {
        if (f.id === 'a') {
          return {
            ...f,
            heroId: 'sherlock-holmes',
            heroSlug: 'sherlock-holmes',
            name: 'Sherlock Holmes',
            health: 8,
            maxHealth: 16,
            position: { x: 2, y: 0 },
          };
        }
        if (f.id === 'helper') {
          return {
            ...f,
            heroId: 'sherlock-holmes',
            heroSlug: 'sherlock-holmes',
            name: 'Dr. Watson',
            type: FighterType.MINION,
            health: 2,
            maxHealth: 8,
            position: { x: 0, y: 1 },
          };
        }
        return f;
      }),
      decks: { ...state0.decks, a: { cards: [adminAid as never], drawPile: [] } },
      handZones: { ...state0.handZones, a: { cards: [adminAid as never], maxSize: 7 } },
    };

    const res = await fullEngine.executor.executePlayScheme(
      { gameId: state.gameId, cardId: adminAid.id } as never,
      ctx(state),
    );
    expect(res.success).toBe(true);
    const after = res.gameState!;
    // Dr. Watson died from 2 exhaustion damage; Holmes healed 8 -> 9 then took 2 exhaustion -> 7.
    expect(after.fighters.find((f) => f.id === 'helper')).toMatchObject({ health: 0, isDefeated: true });
    expect(after.fighters.find((f) => f.id === 'a')?.health).toBe(7);
    expect(after.fighters.find((f) => f.id === 'a')?.isDefeated).toBeFalsy();
    // Mandatory PLACE Dr. Watson was pruned instead of deadlocking the match.
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(after)).toEqual([
      expect.objectContaining({ reason: 'NO_VALID_TARGETS', playerId: 'a', kind: 'PLACE' }),
    ]);
    // The DRAW_CARD sub-effect keeps its own success result (only newly added invalid pendings report NO_VALID_TARGETS).
    expect(res.metadata?.appliedEffects?.at(-1)).toMatchObject({ success: true, valueApplied: 1 });
    // Turn continues cleanly: another command can be executed immediately.
    expect(after.phase).toBe(GamePhase.ACTION_MANEUVER);
    expect(after.metadata.actionsRemaining).toBe(1);
    const nextAction = await fullEngine.executor.executeBeginManeuver(
      { gameId: after.gameId, expectedSequenceNumber: after.sequenceNumber } as never,
      ctx(after),
    );
    expect(nextAction.success).toBe(true);
  });

  it('Little Red — Never Leave the Path at empty deck and HP <= 2 resolves cleanly without dangling pending', async () => {
    const parsed = parseCardEffectTexts(
      {
        fullText:
          "🐺 Place Little Red in any space. Gain 1 action. ⚔️ Deal 2 damage to each opposing fighter in Little Red's zone. 🌹 Draw 3 cards.",
      },
      'never-leave',
    );
    expect(parsed.unsupported).toEqual([]);
    const state0 = s03Fixture(0, 2);
    const pathCard = {
      id: 'never-leave::0',
      cardId: 'never-leave',
      name: 'Never Leave the Path 🐺',
      nameEn: 'Never Leave the Path 🐺',
      nameRu: 'Never Leave the Path 🐺',
      cardType: CardType.SCHEME,
      bannerName: 'Little Red',
      effects: parsed.effects,
      isVisible: true,
    };
    const rose = {
      id: 'rose::0',
      cardId: 'rose',
      name: 'Once Upon a Time 🌹',
      nameEn: 'Once Upon a Time 🌹',
      nameRu: 'Once Upon a Time 🌹',
      cardType: CardType.VERSATILE,
      effects: [],
    };
    const state: GameState = {
      ...state0,
      fighters: state0.fighters.map((f) =>
        f.id === 'a'
          ? { ...f, heroId: 'little-red', heroSlug: 'little-red', name: 'Little Red', health: 2, maxHealth: 14 }
          : f.id === 'helper'
            ? { ...f, heroId: 'little-red', heroSlug: 'little-red', name: 'Huntsman', health: 2, maxHealth: 9 }
            : f,
      ),
      decks: { ...state0.decks, a: { cards: [pathCard as never, rose as never], drawPile: [] } },
      handZones: { ...state0.handZones, a: { cards: [pathCard as never], maxSize: 7 } },
      discardPiles: { a: [rose as never], b: [] },
    };

    const res = await fullEngine.executor.executePlayScheme(
      { gameId: state.gameId, cardId: pathCard.id } as never,
      ctx(state),
    );
    expect(res.success).toBe(true);
    expect(res.gameState!.phase).toBe(GamePhase.GAME_OVER);
    expect(res.gameState!.metadata.pendingEffects ?? []).toHaveLength(0);

    // Also verify executeChosenEffects prunes a mandatory PLACE when a follow-up exhaustion kills the sidekick.
    const survivingState: GameState = {
      ...state,
      fighters: state.fighters.map((f) => (f.id === 'a' ? { ...f, health: 10 } : f)),
    };
    const chosen = await fullEngine.effects.executeChosenEffects(
      survivingState,
      [
        effect({ id: 'ch-place', type: EffectType.PLACE, target: EffectTarget.NAMED_FIGHTER, fighterName: 'Huntsman' }),
        effect({ id: 'ch-draw', type: EffectType.DRAW_CARD, value: 1 }),
      ],
      'a',
    );
    expect(chosen.state.fighters.find((f) => f.id === 'helper')).toMatchObject({ health: 0, isDefeated: true });
    expect(chosen.state.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(chosen.state)).toEqual([
      expect.objectContaining({ reason: 'NO_VALID_TARGETS', playerId: 'a', kind: 'PLACE' }),
    ]);
  });

  it('Michelangelo after-scheme exhaustion kills sidekick in queued PLACE and prunes it before turn advance', async () => {
    const state0 = s03Fixture(0, 1);
    const scheme = {
      id: 'mikey-scheme::0',
      cardId: 'mikey-scheme',
      name: 'Cowabunga Plan',
      nameEn: 'Cowabunga Plan',
      nameRu: 'Cowabunga Plan',
      cardType: CardType.SCHEME,
      effects: [
        effect({
          id: 'mikey-place',
          type: EffectType.PLACE,
          target: EffectTarget.NAMED_FIGHTER,
          fighterName: 'helper',
          optional: false,
          text: 'Place helper in any space',
        }),
      ],
      isVisible: true,
    };
    const state: GameState = {
      ...state0,
      fighters: state0.fighters.map((f) => {
        if (f.id === 'a') {
          return { ...f, heroId: 'michelangelo', heroSlug: 'michelangelo', name: 'Michelangelo', health: 10, maxHealth: 15 };
        }
        if (f.id === 'helper') {
          return { ...f, heroId: 'michelangelo', heroSlug: 'michelangelo', health: 2, maxHealth: 6 };
        }
        return f;
      }),
      decks: { ...state0.decks, a: { cards: [scheme as never], drawPile: [] } },
      handZones: { ...state0.handZones, a: { cards: [scheme as never], maxSize: 3 } },
    };

    const res = await fullEngine.executor.executePlayScheme(
      { gameId: state.gameId, cardId: scheme.id } as never,
      ctx(state),
    );
    expect(res.success).toBe(true);
    const after = res.gameState!;
    expect(after.fighters.find((f) => f.id === 'helper')).toMatchObject({ health: 0, isDefeated: true });
    expect(after.fighters.find((f) => f.id === 'a')?.health).toBe(8);
    expect(after.fighters.find((f) => f.id === 'a')?.isDefeated).toBeFalsy();
    // After-scheme draw killed helper → PLACE pruned → turn advanced cleanly to player b!
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(after)).toEqual([
      expect.objectContaining({ reason: 'NO_VALID_TARGETS', playerId: 'a', kind: 'PLACE' }),
    ]);
    expect(after.currentTurnPlayerId).toBe('b');
  });

  it('executeTurnEndEffects prunes a head pending invalidated by a subsequent hand-timing exhaustion', async () => {
    const state0 = s03Fixture(0, 2);
    const hand = [
      {
        id: 'te-1',
        cardId: 'te-1',
        name: 'Place Helper',
        cardType: CardType.SCHEME,
        effects: [
          effect({
            id: 'te-place',
            timing: EffectTiming.TURN_END,
            type: EffectType.PLACE,
            target: EffectTarget.NAMED_FIGHTER,
            fighterName: 'helper',
            optional: false,
          }),
        ],
        isVisible: true,
      },
      {
        id: 'te-2',
        cardId: 'te-2',
        name: 'Exhaust Draw',
        cardType: CardType.SCHEME,
        effects: [
          effect({ id: 'te-draw', timing: EffectTiming.TURN_END, type: EffectType.DRAW_CARD, value: 1 }),
        ],
        isVisible: true,
      },
    ];
    const state: GameState = {
      ...state0,
      fighters: state0.fighters.map((f) => (f.id === 'helper' ? { ...f, health: 2 } : f)),
      decks: { ...state0.decks, a: { cards: [], drawPile: [] } },
      handZones: { ...state0.handZones, a: { cards: hand as never, maxSize: 7 } },
    };

    const after = await fullEngine.effects.executeTurnEndEffects(state, 'a');
    expect(after.fighters.find((f) => f.id === 'helper')).toMatchObject({ health: 0, isDefeated: true });
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(after)).toEqual([
      expect.objectContaining({ reason: 'NO_VALID_TARGETS', playerId: 'a', kind: 'PLACE' }),
    ]);
  });

  it('pruneOpenedChoice prunes an after-defense pending invalidated by an after-attack exhaustion hook', async () => {
    const combatEngine = s03Engine({ abilities: true });
    combatEngine.registry.registerExtended({
      heroId: 'test-after-defense-target',
      abilityName: 'Counter Mark',
      abilityDescription: 'Opens mandatory TARGET_FIGHTER on attacker sidekick after defending',
      async onAfterCombat(state, combatCtx) {
        if (combatCtx.trigger !== 'after-defense') return state;
        const pending: PendingEffect = {
          id: 'after-def-mark',
          type: 'TARGET_FIGHTER',
          playerId: combatCtx.defenderPlayerId ?? 'b',
          targetFighterIds: ['helper'],
          damage: 1,
          optional: false,
          text: 'Deal 1 damage to helper',
        };
        return {
          ...state,
          metadata: {
            ...state.metadata,
            pendingEffects: [...(state.metadata.pendingEffects ?? []), pending],
          },
        };
      },
    });

    const state0 = s03Fixture(0, 2);
    const atkCard = {
      id: 'atk::0',
      cardId: 'atk',
      name: 'Jab',
      cardType: CardType.ATTACK,
      attackValue: 1,
      effects: [],
      isVisible: true,
    };
    const defCard = {
      id: 'def::0',
      cardId: 'def',
      name: 'Guard',
      cardType: CardType.DEFENSE,
      defenseValue: 2,
      effects: [],
      isVisible: true,
    };
    const start: GameState = {
      ...state0,
      fighters: state0.fighters.map((f) => {
        if (f.id === 'a') {
          return { ...f, heroId: 'michelangelo', heroSlug: 'michelangelo', name: 'Michelangelo', health: 10, maxHealth: 15 };
        }
        if (f.id === 'helper') {
          return { ...f, heroId: 'michelangelo', heroSlug: 'michelangelo', health: 2, maxHealth: 6 };
        }
        if (f.id === 'b') {
          return { ...f, heroId: 'test-after-defense-target', heroSlug: 'test-after-defense-target', position: { x: 1, y: 0 } };
        }
        return f;
      }),
      decks: {
        a: { cards: [atkCard as never], drawPile: [] },
        b: { cards: [defCard as never], drawPile: [] },
      },
      handZones: {
        a: { cards: [atkCard as never], maxSize: 3 },
        b: { cards: [defCard as never], maxSize: 7 },
      },
    };

    const attacked = await combatEngine.executor.executeAttack(
      { gameId: start.gameId, attackerId: 'a', targetId: 'b', cardId: atkCard.id } as never,
      ctx(start, 'a'),
    );
    expect(attacked.success).toBe(true);
    const defended = await combatEngine.executor.executePlayDefense(
      { gameId: start.gameId, cardId: defCard.id } as never,
      ctx(attacked.gameState!, 'b'),
    );
    expect(defended.success).toBe(true);
    const resolved = await combatEngine.executor.executeResolveCombat(
      { gameId: start.gameId } as never,
      ctx(defended.gameState!, 'a'),
    );
    expect(resolved.success).toBe(true);
    const after = resolved.gameState!;
    // After-defense queued TARGET_FIGHTER on helper; Michelangelo's after-attack draw exhaustion killed helper;
    // pruneOpenedChoice pruned the dead head TARGET_FIGHTER so no deadlock remains.
    expect(after.fighters.find((f) => f.id === 'helper')).toMatchObject({ health: 0, isDefeated: true });
    expect(after.fighters.find((f) => f.id === 'a')?.health).toBe(8);
    expect(after.metadata.pendingEffects ?? []).toHaveLength(0);
    expect(notes(after)).toEqual([
      expect.objectContaining({
        effectId: 'after-def-mark',
        reason: 'NO_VALID_TARGETS',
        playerId: 'b',
        kind: 'TARGET_FIGHTER',
      }),
    ]);
  });
});
