/**
 * Целостность ростера БД, парсера скрейпа и инициализации мульти-бойцов/колод
 * (TBUG-011, TBUG-012, TBUG-013, TBUG-014, TBUG-007).
 */
import { execSync } from 'node:child_process';
import { PrismaClient } from '@prisma/client';
import { parseHeroData, parseSidekicks } from '../../../prisma/scraped-hero-parser';
import {
  auditDbAnomalies,
  computeHeroAnomalyPatch,
} from '../../../prisma/fix-tournament-db-anomalies';
import { GameInitializationService } from './game-initialization.service';
import { deserializeGameState, serializeGameState } from '../state/game-state-serialization';
import { registerHeroAbilities } from '../../game-engine/abilities/register-hero-abilities';
import { HeroAbilityRegistry, ValueModifierType } from '../../game-engine/abilities/hero-ability-registry';
import { finishPlayedTrick } from '../../game-engine/engine/loki';
import { rngFromSeed } from '../../game-engine/engine/rng';
import { CardType, FighterType, slugifyHeroName } from '../../game-engine/models';
import { GamePhase } from '../dto';

const LIVE_PG_URL =
  process.env.DATABASE_URL ?? 'postgresql://unmatched:password@localhost:5433/unmatched?schema=public';

const pgReachable = (() => {
  try {
    const { hostname, port } = new URL(LIVE_PG_URL);
    execSync('node', {
      input:
        `const n=require('net');const s=n.connect(${port || 5432},${JSON.stringify(hostname)});` +
        `s.setTimeout(1500);s.on('connect',()=>{s.destroy();process.exit(0)});` +
        `s.on('timeout',()=>{s.destroy();process.exit(1)});s.on('error',()=>process.exit(1));`,
      timeout: 4000,
      stdio: ['pipe', 'ignore', 'ignore'],
      windowsHide: true,
    });
    return true;
  } catch {
    return false;
  }
})();

function makeGridBoard() {
  const cells = [];
  for (let y = 0; y < 6; y++) {
    for (let x = 0; x < 6; x++) {
      cells.push({ x, y, zones: ['z1'] });
    }
  }
  return { id: 'board-test', name: 'Test Board', width: 6, height: 6, cells };
}

function makeCardRow(
  id: string,
  name: string,
  count: number,
  extra: Partial<{
    cardType: string;
    subType: string | null;
    bannerName: string | null;
    attackValue: number | null;
    defenseValue: number | null;
    boostValue: number | null;
    text: string;
  }> = {},
) {
  const cardType = extra.cardType ?? 'VERSATILE';
  return {
    id,
    name,
    nameEn: name,
    nameRu: name,
    cardType,
    subType: extra.subType ?? null,
    attackValue: extra.attackValue ?? (cardType === 'ATTACK' || cardType === 'VERSATILE' ? 3 : null),
    defenseValue: extra.defenseValue ?? (cardType === 'DEFENSE' || cardType === 'VERSATILE' ? 3 : null),
    boostValue: extra.boostValue ?? 2,
    bannerName: extra.bannerName ?? 'Any',
    effects: [],
    effectAfter: null,
    effectDuring: null,
    effectBoost: null,
    effectImmediately: null,
    effectOngoing: null,
    text: extra.text ?? '',
    textEn: extra.text ?? '',
    textRu: extra.text ?? '',
    count,
  };
}

function makeMockInitService(heroesById: Record<string, any>) {
  const board = makeGridBoard();
  const heroIds = Object.keys(heroesById);
  const prisma: any = {
    game: { findUnique: async () => ({ boardId: board.id }) },
    board: { findUnique: async () => board },
    gamePlayer: {
      findMany: async () =>
        heroIds.map((heroId, idx) => ({
          userId: `u${idx + 1}`,
          heroId,
          seatOrder: idx,
        })),
    },
    hero: {
      findUnique: async ({ where }: { where: { id: string } }) => heroesById[where.id] ?? null,
    },
  };
  const gameStateService: any = {
    saveState: async () => undefined,
  };
  const svc = new GameInitializationService(prisma, gameStateService);
  svc.rngSeed = () => rngFromSeed(42);
  return svc;
}

describe('TBUG-013 & TBUG-014: scraped-hero-parser & DB anomaly normalizer', () => {
  it('parseSidekicks converts string health/movement to strict positive integers', () => {
    const data = [
      null,
      { name: 2, startHealth: 3, move: 4, attack: 5, avatar: 6 },
      'Patroclus',
      '6',
      '2',
      'melee',
      'https://example.test/patroclus.webp',
    ];
    expect(parseSidekicks(data, [1])).toEqual([
      {
        name: 'Patroclus',
        health: 6,
        movement: 2,
        attackType: 'melee',
        avatarUrl: 'https://example.test/patroclus.webp',
      },
    ]);
  });

  it('parseSidekicks skips Unknown placeholders and returns [] when hasSidekicks=false', () => {
    const directData = [
      null,
      { name: 'Unknown', health: '0', movement: '0', attack: 'melee' },
      { name: 'Patroclus', health: '6', movement: '2', attack: 'melee' },
    ];
    expect(parseSidekicks(directData, [1, 2], true)).toEqual([
      { name: 'Patroclus', health: 6, movement: 2, attackType: 'melee', avatarUrl: null },
    ]);
    expect(parseSidekicks(directData, [1, 2], false)).toEqual([]);
  });

  it('parseHeroData omits sidekicks when hasSidekicks is false (solo heroes)', () => {
    const raw = {
      nodes: [
        null,
        null,
        {
          data: [
            null,
            {
              name: 2,
              attack: 3,
              startHealth: 4,
              move: 5,
              specialAbility: 6,
              key: 7,
              description: 6,
              avatar: 6,
              miniatureImage: 6,
              cardBackImage: 6,
              color: 8,
              hasSidekicks: 9,
              hasTokens: 9,
              sidekicks: 10,
              set: 11,
            },
            'Bloody Mary',
            'melee',
            16,
            3,
            '',
            'bloody-mary',
            '#880000',
            false,
            [12],
            { key: 13, title: 14 },
            { name: 'Patroclus', health: '6', movement: '2', attack: 'melee' },
            'bol2',
            'Battle of Legends, Volume Two',
          ],
        },
      ],
    };
    const parsed = parseHeroData(raw);
    expect(parsed).not.toBeNull();
    expect(parsed!.hasSidekicks).toBe(false);
    expect(parsed!.sidekicks).toEqual([]);
  });

  it('computeHeroAnomalyPatch fixes string numerics, solo stale sidekicks, Ms. Marvel, Krang, and is idempotent', () => {
    const msMarvelPatch = computeHeroAnomalyPatch({
      name: 'Ms. Marvel',
      properties: { attackType: 'melee', hasSidekick: true, sidekickCount: 2 },
      sidekicks: null,
    });
    expect(msMarvelPatch?.properties).toEqual({
      attackType: 'melee',
      hasSidekick: false,
      sidekickCount: 0,
    });
    expect(msMarvelPatch?.sidekicks).toEqual([]);
    expect(
      computeHeroAnomalyPatch({
        name: 'Ms. Marvel',
        properties: msMarvelPatch!.properties,
        sidekicks: msMarvelPatch!.sidekicks,
      }),
    ).toBeNull();

    const krangPatch = computeHeroAnomalyPatch({
      name: 'Krang',
      properties: { attackType: 'melee', hasSidekick: false, sidekickCount: 1 },
      sidekicks: [{ name: 'Unknown', health: 0, movement: 0, avatarUrl: null, attackType: 'melee' }],
    });
    expect(krangPatch?.properties).toEqual({
      attackType: 'melee',
      hasSidekick: false,
      sidekickCount: 0,
    });
    expect(krangPatch?.sidekicks).toEqual([]);
    expect(
      computeHeroAnomalyPatch({
        name: 'Krang',
        properties: krangPatch!.properties,
        sidekicks: krangPatch!.sidekicks,
      }),
    ).toBeNull();

    const achillesPatch = computeHeroAnomalyPatch({
      name: 'Achilles',
      properties: { attackType: 'melee', hasSidekick: true, sidekickCount: 1 },
      sidekicks: [{ name: 'Patroclus', health: '6', movement: '2', avatarUrl: null, attackType: 'melee' }],
    });
    expect(achillesPatch?.sidekicks).toEqual([
      { name: 'Patroclus', health: 6, movement: 2, avatarUrl: null, attackType: 'melee' },
    ]);
    expect(
      computeHeroAnomalyPatch({
        name: 'Achilles',
        properties: { attackType: 'melee', hasSidekick: true, sidekickCount: 1 },
        sidekicks: achillesPatch!.sidekicks,
      }),
    ).toBeNull();
  });
});

describe('TBUG-012: multi-fighter & canonical sidekick initialization', () => {
  it('Raptors spawns 3 HERO fighters (7 HP, mv 3, melee) and triggers Pack Tactics (+1 / +2)', async () => {
    const raptorsHero = {
      id: 'h-raptors',
      name: 'Raptors',
      health: 7,
      movement: 3,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: false, sidekickCount: 0 },
      sidekicks: [],
      cards: [makeCardRow('c-rap', 'Clever Girl', 30, { cardType: 'ATTACK', attackValue: 3 })],
    };
    const oppHero = {
      id: 'h-opp',
      name: 'Medusa',
      health: 16,
      movement: 3,
      fighterType: 'HERO',
      properties: { attackType: 'range', hasSidekick: false, sidekickCount: 0 },
      sidekicks: [],
      cards: [makeCardRow('c-med', 'Feint', 30)],
    };

    const svc = makeMockInitService({ [raptorsHero.id]: raptorsHero, [oppHero.id]: oppHero });
    const state = await svc.initializeGameState('g-raptors');

    const raptors = state.fighters.filter((f) => f.ownerId === 'u1');
    expect(raptors).toHaveLength(3);
    expect(raptors.map((f) => f.name)).toEqual(['Raptor 1', 'Raptor 2', 'Raptor 3']);
    for (const r of raptors) {
      expect(r.type).toBe(FighterType.HERO);
      expect(r.health).toBe(7);
      expect(r.maxHealth).toBe(7);
      expect(r.movement).toBe(3);
      expect(r.attackType).toBe('melee');
      expect(r.heroSlug).toBe('raptors');
      expect(r.hasSidekick).toBe(false);
    }

    // Verify Pack Tactics (ability-config.ts) activates with +1 (1 ally adjacent) and +2 (2 allies adjacent)
    const registry = new HeroAbilityRegistry();
    registerHeroAbilities(registry, {
      deck: { drawCards: async (s) => s },
      zone: {
        isInSameZone: () => true,
        manhattanDistance: (a, b) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y),
      },
    });
    const handler = registry.getExtended('raptors')!;
    const opp = state.fighters.find((f) => f.ownerId === 'u2')!;
    const [r1, r2, r3] = raptors;
    const combat = { attackerId: r1.id, defenderId: 'u2', targetFighterId: opp.id };

    const stateOneAdj = {
      ...state,
      fighters: [
        { ...r1, position: { x: 2, y: 2 } },
        { ...r2, position: { x: 3, y: 3 } },
        { ...r3, position: { x: 0, y: 0 } },
        { ...opp, position: { x: 2, y: 3 } },
      ],
    };
    const mods1 = handler.getStatefulCombatModifiers!(
      stateOneAdj,
      combat,
      stateOneAdj.fighters[0],
      'attacker',
    );
    expect(mods1).toHaveLength(1);
    expect(mods1[0]).toMatchObject({ type: ValueModifierType.ADD, value: 1 });

    const stateTwoAdj = {
      ...state,
      fighters: [
        { ...r1, position: { x: 2, y: 2 } },
        { ...r2, position: { x: 3, y: 3 } },
        { ...r3, position: { x: 1, y: 3 } },
        { ...opp, position: { x: 2, y: 3 } },
      ],
    };
    const mods2 = handler.getStatefulCombatModifiers!(
      stateTwoAdj,
      combat,
      stateTwoAdj.fighters[0],
      'attacker',
    );
    expect(mods2).toHaveLength(1);
    expect(mods2[0]).toMatchObject({ type: ValueModifierType.ADD, value: 2 });
  });

  it('Cloak Dagger spawns 2 HERO fighters (Cloak 8 HP + Dagger 8 HP, mv 2, melee)', async () => {
    const cloakHero = {
      id: 'h-cd',
      name: 'Cloak Dagger',
      health: 8,
      movement: 2,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: false, sidekickCount: 0 },
      sidekicks: [],
      cards: [makeCardRow('c-cd', 'Feint', 30)],
    };
    const oppHero = {
      id: 'h-opp',
      name: 'Bruce Lee',
      health: 14,
      movement: 3,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: false, sidekickCount: 0 },
      sidekicks: [],
      cards: [makeCardRow('c-bl', 'Feint', 30)],
    };

    const svc = makeMockInitService({ [cloakHero.id]: cloakHero, [oppHero.id]: oppHero });
    const state = await svc.initializeGameState('g-cloak-dagger');

    const cdFighters = state.fighters.filter((f) => f.ownerId === 'u1');
    expect(cdFighters).toHaveLength(2);
    expect(cdFighters.map((f) => f.name)).toEqual(['Cloak', 'Dagger']);
    for (const f of cdFighters) {
      expect(f.type).toBe(FighterType.HERO);
      expect(f.health).toBe(8);
      expect(f.maxHealth).toBe(8);
      expect(f.movement).toBe(2);
      expect(f.attackType).toBe('melee');
      expect(f.heroSlug).toBe('cloak-dagger');
    }
  });

  it('Yennefer & Triss spawns 1 HERO (Yennefer 14 HP ranged) + 1 MINION (Triss 6 HP ranged), never 3 fighters', async () => {
    const yenTrissHero = {
      id: 'h-yt',
      name: 'Yennefer & Triss',
      health: 14,
      movement: 2,
      fighterType: 'HERO',
      properties: { attackType: 'range', hasSidekick: true, sidekickCount: 2 },
      sidekicks: [
        { name: 'Triss', health: 6, movement: 2, attackType: 'range' },
        { name: 'Yennefer', health: 6, movement: 2, attackType: 'range' },
      ],
      cards: [makeCardRow('c-yt', 'Ball lightning', 30)],
    };
    const oppHero = {
      id: 'h-opp',
      name: 'Bruce Lee',
      health: 14,
      movement: 3,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: false, sidekickCount: 0 },
      sidekicks: [],
      cards: [makeCardRow('c-bl', 'Feint', 30)],
    };

    const svc = makeMockInitService({ [yenTrissHero.id]: yenTrissHero, [oppHero.id]: oppHero });
    const state = await svc.initializeGameState('g-yen-triss');

    const ytFighters = state.fighters.filter((f) => f.ownerId === 'u1');
    expect(ytFighters).toHaveLength(2);
    expect(ytFighters[0]).toMatchObject({
      name: 'Yennefer',
      type: FighterType.HERO,
      health: 14,
      maxHealth: 14,
      attackType: 'ranged',
      heroSlug: 'yennefer-triss',
      hasSidekick: true,
    });
    expect(ytFighters[1]).toMatchObject({
      name: 'Triss',
      type: FighterType.MINION,
      health: 6,
      maxHealth: 6,
      attackType: 'ranged',
      heroSlug: 'yennefer-triss',
    });
  });

  it('Buffy spawns 1 HERO (Buffy 14 HP) + 1 MINION (Giles 6 HP) and excludes Xander cards (35 -> 30)', async () => {
    const buffyHero = {
      id: 'h-buffy',
      name: 'Buffy',
      health: 14,
      movement: 3,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: true, sidekickCount: 2 },
      sidekicks: [
        { name: 'Giles', health: 6, movement: 3, attackType: 'melee' },
        { name: 'Xander', health: 6, movement: 3, attackType: 'melee' },
      ],
      cards: [
        makeCardRow('c-buffy-base', 'Skirmish', 25, { bannerName: 'Any' }),
        makeCardRow('c-giles-1', 'Insight', 3, { cardType: 'SCHEME', bannerName: 'Giles' }),
        makeCardRow('c-giles-2', 'Training', 2, { cardType: 'SCHEME', bannerName: 'Giles' }),
        makeCardRow('c-xander-1', 'Military Knowledge', 3, { cardType: 'ATTACK', bannerName: 'Xander' }),
        makeCardRow('c-xander-2', 'Right-hand Man', 2, { cardType: 'VERSATILE', bannerName: 'Xander' }),
      ],
    };
    const oppHero = {
      id: 'h-opp',
      name: 'Bruce Lee',
      health: 14,
      movement: 3,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: false, sidekickCount: 0 },
      sidekicks: [],
      cards: [makeCardRow('c-bl', 'Feint', 30)],
    };

    const svc = makeMockInitService({ [buffyHero.id]: buffyHero, [oppHero.id]: oppHero });
    const state = await svc.initializeGameState('g-buffy');

    const buffyFighters = state.fighters.filter((f) => f.ownerId === 'u1');
    expect(buffyFighters).toHaveLength(2);
    expect(buffyFighters.map((f) => [f.name, f.type, f.health])).toEqual([
      ['Buffy', FighterType.HERO, 14],
      ['Giles', FighterType.MINION, 6],
    ]);
    expect(state.decks.u1.cards).toHaveLength(30);
    expect(state.decks.u1.drawPile.length + state.handZones.u1.cards.length).toBe(30);
    expect(state.decks.u1.cards.some((c) => c.bannerName === 'Xander')).toBe(false);
    expect(state.decks.u1.cards.filter((c) => c.bannerName === 'Giles')).toHaveLength(5);
  });
});

describe('TBUG-011 & TBUG-007: deck filtering (Black Widow, Geralt) & sourceHeroSlug stamping', () => {
  it('Black Widow excludes The Moscow Protocol (31 -> 30) and Geralt picks 3 canonical Gear cards (36 -> 30)', async () => {
    const blackWidow = {
      id: 'h-bw',
      name: 'Black Widow',
      health: 13,
      movement: 2,
      fighterType: 'HERO',
      properties: { attackType: 'range', hasSidekick: true, sidekickCount: 1 },
      sidekicks: [{ name: 'Maria Hill', health: 6, movement: 2, attackType: 'range' }],
      cards: [
        makeCardRow('c-bw-base', "Widow's Bite", 26, { bannerName: 'Black Widow' }),
        makeCardRow('c-bw-m1', 'The Budapest Gambit', 1, { cardType: 'SCHEME', bannerName: 'Black Widow' }),
        makeCardRow('c-bw-m2', 'The Firenze Agenda', 1, { cardType: 'SCHEME', bannerName: 'Black Widow' }),
        makeCardRow('c-bw-m3', 'The Kinshasa Directive', 1, { cardType: 'SCHEME', bannerName: 'Black Widow' }),
        makeCardRow('c-bw-m4', 'The Madripoor Sanction', 1, { cardType: 'SCHEME', bannerName: 'Black Widow' }),
        makeCardRow('c-bw-moscow', 'The Moscow Protocol', 1, {
          cardType: 'SCHEME',
          subType: 'STARTING_MISSION',
          bannerName: 'Black Widow',
        }),
      ],
    };
    const geralt = {
      id: 'h-geralt',
      name: 'Geralt of Rivia',
      health: 16,
      movement: 2,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: true, sidekickCount: 1 },
      sidekicks: [{ name: 'Dandelion', health: 5, movement: 2, attackType: 'range' }],
      cards: [
        makeCardRow('c-ger-base', 'Rend', 24, { bannerName: 'Geralt' }),
        makeCardRow('c-ger-s1', 'Gear: Sword of silver', 2, { cardType: 'ATTACK', bannerName: 'Geralt' }),
        makeCardRow('c-ger-s2', 'Gear: Sword of steel', 2, { cardType: 'ATTACK', bannerName: 'Geralt' }),
        makeCardRow('c-ger-a1', 'Gear: Wolf Medallion', 2, { cardType: 'DEFENSE', bannerName: 'Geralt' }),
        makeCardRow('c-ger-a2', 'Gear: Armor of the Forgotten Wolf', 2, { cardType: 'DEFENSE', bannerName: 'Geralt' }),
        makeCardRow('c-ger-p1', 'Gear: Tawny Owl', 2, { cardType: 'SCHEME', bannerName: 'Geralt' }),
        makeCardRow('c-ger-p2', 'Gear: Blizzard', 2, { cardType: 'SCHEME', bannerName: 'Geralt' }),
      ],
    };

    const svc = makeMockInitService({ [blackWidow.id]: blackWidow, [geralt.id]: geralt });
    const state = await svc.initializeGameState('g-bw-geralt');

    expect(state.decks.u1.cards).toHaveLength(30);
    expect(state.decks.u1.drawPile.length + state.handZones.u1.cards.length).toBe(30);
    expect(state.decks.u1.cards.some((c) => c.name === 'The Moscow Protocol')).toBe(false);

    expect(state.decks.u2.cards).toHaveLength(30);
    expect(state.decks.u2.drawPile.length + state.handZones.u2.cards.length).toBe(30);
    const geraltGearNames = new Set(
      state.decks.u2.cards.filter((c) => c.name.startsWith('Gear:')).map((c) => c.name),
    );
    expect(geraltGearNames).toEqual(
      new Set(['Gear: Sword of silver', 'Gear: Wolf Medallion', 'Gear: Tawny Owl']),
    );
  });

  it('stamps sourceHeroSlug on dealt cards and preserves loki across Trick transfer and JSON serialization', async () => {
    const loki = {
      id: 'h-loki',
      name: 'Loki',
      health: 16,
      movement: 2,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: false, sidekickCount: 0 },
      sidekicks: [],
      cards: [
        makeCardRow('c-trick', "Trick: Freyja's Rescue", 4, { cardType: 'SCHEME', bannerName: 'Loki' }),
        makeCardRow('c-loki', 'Feint', 26, { bannerName: 'Loki' }),
      ],
    };
    const wukong = {
      id: 'h-wukong',
      name: 'Sun Wukong',
      health: 17,
      movement: 2,
      fighterType: 'HERO',
      properties: { attackType: 'melee', hasSidekick: true, sidekickCount: 3 },
      sidekicks: [
        { name: 'Clones', health: 1, movement: 2, attackType: 'melee' },
        { name: 'Clones', health: 1, movement: 2, attackType: 'melee' },
        { name: 'Clones', health: 1, movement: 2, attackType: 'melee' },
      ],
      cards: [makeCardRow('c-wk', '72 Transformations', 30, { bannerName: 'Sun Wukong' })],
    };

    const svc = makeMockInitService({ [loki.id]: loki, [wukong.id]: wukong });
    const state = await svc.initializeGameState('g-loki-trick');

    expect(state.decks.u1.cards.every((c) => c.sourceHeroSlug === 'loki')).toBe(true);
    expect(state.handZones.u1.cards.every((c) => c.sourceHeroSlug === 'loki')).toBe(true);
    expect(state.decks.u2.cards.every((c) => c.sourceHeroSlug === 'sun-wukong')).toBe(true);

    // Move a Trick card from Loki's discard into Sun Wukong's hand via finishPlayedTrick
    const trickCard = state.decks.u1.cards.find((c) => c.name.startsWith('Trick:'))!;
    const withTrickInDiscard = {
      ...state,
      phase: GamePhase.ACTION_MANEUVER,
      discardPiles: { ...state.discardPiles, u1: [trickCard] },
    };
    const transferred = finishPlayedTrick(withTrickInDiscard, 'u1', trickCard.id);
    expect(transferred).not.toBeNull();

    const roundTripped = deserializeGameState(
      JSON.parse(JSON.stringify(serializeGameState(transferred!))),
    );
    const trickInOpponentHand = roundTripped.handZones.u2.cards.find((c) => c.id === trickCard.id);
    expect(trickInOpponentHand).toBeDefined();
    expect(trickInOpponentHand!.cardType).toBe(CardType.SCHEME);
    expect(trickInOpponentHand!.sourceHeroSlug).toBe('loki');
  });
});

const describeLiveDb = pgReachable ? describe : describe.skip;
describeLiveDb('Live PostgreSQL Roster Integrity (84 heroes, 70 decked initializations)', () => {
  let prisma: PrismaClient;

  beforeAll(() => {
    prisma = new PrismaClient({ datasources: { db: { url: LIVE_PG_URL } } });
  });

  afterAll(async () => {
    await prisma.$disconnect();
  });

  it('has 0 string numerics, 0 stale solo sidekicks, clean Ms. Marvel & Krang, and canonical Elektra=20', async () => {
    const summary = await auditDbAnomalies(prisma);
    expect(summary.totalHeroes).toBe(84);
    expect(summary.stringHealthCount).toBe(0);
    expect(summary.stringMovementCount).toBe(0);
    expect(summary.staleSoloSidekickHeroes).toBe(0);
    expect(summary.unknownOrInvalidSidekickEntries).toBe(0);
    expect(summary.msMarvelClean).toBe(true);
    expect(summary.krangClean).toBe(true);
    expect(summary.elektraCopies).toBe(20);
    expect(summary.blackWidowStartingMissionTagged).toBe(true);
  });

  it('initializes all 70 decked DB heroes with canonical deck sizes {Daredevil:22, Elektra:20, others:30} and clean spawns', async () => {
    const allHeroes = await prisma.hero.findMany({
      include: { cards: true },
      orderBy: { name: 'asc' },
    });
    const decked = allHeroes.filter((h) => h.cards.length > 0);
    expect(decked).toHaveLength(70);

    const canonicalDeckSize: Record<string, number> = {
      Daredevil: 22,
      Elektra: 20,
    };

    const board = makeGridBoard();
    const gameStateService: any = { saveState: async () => undefined };

    for (let i = 0; i < decked.length; i += 2) {
      const h1 = decked[i];
      const h2 = decked[i + 1] ?? decked[0];
      const heroMap: Record<string, any> = { [h1.id]: h1, [h2.id]: h2 };
      const mockPrisma: any = {
        game: { findUnique: async () => ({ boardId: board.id }) },
        board: { findUnique: async () => board },
        gamePlayer: {
          findMany: async () => [
            { userId: 'p1', heroId: h1.id, seatOrder: 0 },
            { userId: 'p2', heroId: h2.id, seatOrder: 1 },
          ],
        },
        hero: {
          findUnique: async ({ where }: { where: { id: string } }) => heroMap[where.id] ?? null,
        },
      };
      const initSvc = new GameInitializationService(mockPrisma, gameStateService);
      initSvc.rngSeed = () => rngFromSeed(100 + i);
      const state = await initSvc.initializeGameState(`live-check-${i}`);

      for (const [uid, hero] of [
        ['p1', h1],
        ['p2', h2],
      ] as const) {
        const expectedSize = canonicalDeckSize[hero.name] ?? 30;
        const deck = state.decks[uid];
        const hand = state.handZones[uid];
        const slug = slugifyHeroName(hero.name);
        expect({ hero: hero.name, deckLen: deck.cards.length }).toEqual({
          hero: hero.name,
          deckLen: expectedSize,
        });
        expect(deck.drawPile.length + hand.cards.length).toBe(expectedSize);
        expect(deck.cards.every((c) => c.sourceHeroSlug === slug)).toBe(true);
        expect(hand.cards.every((c) => c.sourceHeroSlug === slug)).toBe(true);

        const ownFighters = state.fighters.filter((f) => f.ownerId === uid);
        expect(ownFighters.some((f) => f.name === 'Unknown')).toBe(false);

        if (hero.name === 'Raptors') {
          expect(ownFighters.map((f) => [f.name, f.type, f.health, f.movement])).toEqual([
            ['Raptor 1', FighterType.HERO, 7, 3],
            ['Raptor 2', FighterType.HERO, 7, 3],
            ['Raptor 3', FighterType.HERO, 7, 3],
          ]);
        } else if (hero.name === 'Cloak Dagger') {
          expect(ownFighters.map((f) => [f.name, f.type, f.health, f.movement])).toEqual([
            ['Cloak', FighterType.HERO, 8, 2],
            ['Dagger', FighterType.HERO, 8, 2],
          ]);
        } else if (hero.name === 'Yennefer & Triss') {
          expect(ownFighters.map((f) => [f.name, f.type, f.health, f.attackType])).toEqual([
            ['Yennefer', FighterType.HERO, 14, 'ranged'],
            ['Triss', FighterType.MINION, 6, 'ranged'],
          ]);
        } else if (hero.name === 'Buffy') {
          expect(ownFighters.map((f) => [f.name, f.type, f.health])).toEqual([
            ['Buffy', FighterType.HERO, 14],
            ['Giles', FighterType.MINION, 6],
          ]);
        } else if (hero.name === 'Ms. Marvel' || hero.name === 'Krang') {
          expect(ownFighters).toHaveLength(1);
          expect(ownFighters[0].hasSidekick).toBe(false);
        }
      }
    }
  });
});
