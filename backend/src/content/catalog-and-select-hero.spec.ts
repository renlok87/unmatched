/**
 * TBUG-010 & TBUG-018 (Option A "Clean 36 Roster") + TBUG-013 defense-in-depth:
 *  1. UE5_READY_HERO_NAMES is synchronized 1-to-1 with S08HeroesV2.json (36 heroes).
 *  2. All 14 zero-card Tier-3 heroes are rejected immediately on validateHeroId,
 *     selectHero, and joinGame with BadRequestException.
 *  3. CatalogResolver exposes cardCount & playableTier (36 UE5_READY / 34 BACKEND_ONLY /
 *     14 UNPLAYABLE_STUB), supports onlyPlayable & tier filters with isolated cache keys,
 *     and strips stale sidekicks when properties.hasSidekick === false.
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { BadRequestException, NotFoundException } from '@nestjs/common';
import { CatalogResolver } from './catalog.resolver';
import { UE5_READY_HERO_NAMES, classifyHeroTier } from './hero-tier';
import { GameService } from '../games/game.service';

/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable @typescript-eslint/no-unsafe-assignment */

const ZERO_CARD_HERO_NAMES = [
  'Ant Queen',
  'Baxter Stockman',
  'Bebop & Rocksteady',
  'Blob',
  'Jersey Devil',
  'Leatherhead',
  'Martian Invader',
  'Mothman',
  'Rat King',
  'Skunk Ape',
  'Slash',
  'Tarantula',
  'The Loveland Frog',
  'Wingnut',
] as const;

const BACKEND_ONLY_HERO_NAMES = [
  'Black Panther',
  'Black Widow',
  'Buffy',
  'Bullseye',
  'Ciri',
  'Cloak Dagger',
  'Daredevil',
  'Deadpool',
  'Doctor Strange',
  'Donatello',
  'Dr. Sattler',
  'Elektra',
  'Eredin',
  'Geralt of Rivia',
  'Ghost Rider',
  'Krang',
  'Leonardo',
  'Luke Cage',
  'Michelangelo',
  'Moon Knight',
  'Ms. Marvel',
  'Philippa',
  'Raphael',
  'Raptors',
  'Robert Muldoon',
  'She Hulk',
  'Shredder',
  'Spiderman',
  'Spike',
  'Squirrel Girl',
  'T. Rex',
  'Willow',
  'Winter Soldier',
  'Yennefer & Triss',
] as const;

type HeroFixture = {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  health: number;
  movement: number;
  ability: Record<string, unknown> | null;
  properties: Record<string, unknown> | null;
  sidekicks: unknown;
  _count: { cards: number };
};

function build84HeroFixtures(): HeroFixture[] {
  const rows: HeroFixture[] = [];
  let idx = 1;
  for (const name of UE5_READY_HERO_NAMES) {
    rows.push({
      id: `hero-t1-${idx++}`,
      name,
      nameEn: name,
      nameRu: name,
      health: 15,
      movement: 2,
      ability: { name: 'Ability' },
      properties: name === 'Bloody Mary' ? { hasSidekick: false } : { hasSidekick: true },
      sidekicks:
        name === 'Bloody Mary'
          ? [{ name: 'Patroclus', health: 6, movement: 2 }]
          : [{ name: 'Ally', health: 6, movement: 2 }],
      _count: { cards: 12 },
    });
  }
  for (const name of BACKEND_ONLY_HERO_NAMES) {
    rows.push({
      id: `hero-t2-${idx++}`,
      name,
      nameEn: name,
      nameRu: name,
      health: 14,
      movement: 2,
      ability: { name: 'Ability' },
      properties: { hasSidekick: false },
      sidekicks: [{ name: 'Unknown', health: 0, movement: 0 }],
      _count: { cards: 12 },
    });
  }
  for (const name of ZERO_CARD_HERO_NAMES) {
    rows.push({
      id: `hero-t3-${idx++}`,
      name,
      nameEn: name,
      nameRu: name,
      health: 10,
      movement: 2,
      ability: null,
      properties: null,
      sidekicks: null,
      _count: { cards: 0 },
    });
  }
  return rows.sort((a, b) => a.name.localeCompare(b.name));
}

function applyHeroWhere(rows: HeroFixture[], where: any): HeroFixture[] {
  if (!where) return rows;
  return rows.filter((row) => {
    if (where.cards?.some && row._count.cards <= 0) return false;
    if (where.cards?.none && row._count.cards > 0) return false;
    if (where.name?.in && !where.name.in.includes(row.name)) return false;
    if (where.name?.notIn && where.name.notIn.includes(row.name)) return false;
    return true;
  });
}

describe('TBUG-010 / TBUG-018: canonical 36 UE5_READY hero allowlist sync', () => {
  it('matches unreal/Unmatched/Config/Heroes/S08HeroesV2.json 100% (36 heroes)', () => {
    const jsonPath = resolve(
      __dirname,
      '../../..',
      'unreal/Unmatched/Config/Heroes/S08HeroesV2.json',
    );
    const parsed = JSON.parse(readFileSync(jsonPath, 'utf8')) as {
      fighters: Array<{
        fighterName: string;
        isHero?: boolean;
        gameplayAlias?: string;
        gameplayVariantOf?: string;
      }>;
    };
    const s08Heroes = parsed.fighters
      .filter((f) => f.isHero && !f.gameplayVariantOf)
      .map((f) => f.gameplayAlias ?? f.fighterName)
      .sort();

    expect(UE5_READY_HERO_NAMES).toHaveLength(36);
    expect([...UE5_READY_HERO_NAMES].sort()).toEqual(s08Heroes);
  });

  it('classifies UE5_READY, BACKEND_ONLY, and UNPLAYABLE_STUB accurately', () => {
    expect(classifyHeroTier('King Arthur', 12)).toBe('UE5_READY');
    expect(classifyHeroTier('King Arthur', 0)).toBe('UNPLAYABLE_STUB');
    expect(classifyHeroTier('Deadpool', 12)).toBe('BACKEND_ONLY');
    expect(classifyHeroTier('Ant Queen', 0)).toBe('UNPLAYABLE_STUB');
  });
});

describe('TBUG-010: zero-card heroes rejected immediately on validateHeroId, selectHero, and joinGame', () => {
  const all84 = build84HeroFixtures();
  const byId = new Map(all84.map((h) => [h.id, h]));

  function buildGameService() {
    const prisma: any = {
      hero: {
        findUnique: jest.fn(async ({ where }: any) => byId.get(where.id) ?? null),
      },
      game: {
        findUnique: jest.fn().mockResolvedValue({
          id: 'g1',
          status: 'LOBBY',
          mode: 'ONE_V_ONE',
          hostId: 'u1',
          opponentId: null,
          players: [{ id: 'p1', userId: 'u1', heroId: null, seatOrder: 0, isReady: false }],
        }),
        count: jest.fn().mockResolvedValue(0),
      },
      gamePlayer: {
        findUnique: jest.fn().mockResolvedValue({ id: 'p1', gameId: 'g1', userId: 'u1' }),
      },
      $transaction: jest.fn(),
    };
    const redis: any = {
      getJson: jest.fn().mockResolvedValue(null),
      setJsonex: jest.fn().mockResolvedValue('OK'),
      del: jest.fn().mockResolvedValue(1),
    };
    const service = new GameService(
      prisma,
      redis,
      {} as any,
      { recordAction: jest.fn() } as any,
      { publishLobbyEvent: jest.fn() } as any,
    );
    return { service, prisma };
  }

  it('rejects all 14 Tier-3 zero-card heroes on selectHero AND joinGame with BadRequestException', async () => {
    const { service, prisma } = buildGameService();
    const stubs = all84.filter((h) => h._count.cards === 0);
    expect(stubs).toHaveLength(14);

    for (const hero of stubs) {
      await expect(service.validateHeroId(hero.id)).rejects.toThrow(BadRequestException);
      await expect(service.selectHero('g1', 'u1', hero.id)).rejects.toThrow(BadRequestException);
      await expect(service.joinGame('g1', 'u2', hero.id)).rejects.toThrow(BadRequestException);
    }

    // Never enters lobby $transaction when hero has 0 cards
    expect(prisma.$transaction).not.toHaveBeenCalled();
  });

  it('throws NotFoundException when hero does not exist', async () => {
    const { service } = buildGameService();
    await expect(service.validateHeroId('missing-hero-id')).rejects.toThrow(NotFoundException);
  });

  it('accepts a hero with cards in DB', async () => {
    const { service } = buildGameService();
    const arthur = all84.find((h) => h.name === 'King Arthur')!;
    await expect(service.validateHeroId(arthur.id)).resolves.toBeUndefined();
  });
});

describe('TBUG-010 / TBUG-018 / TBUG-013: CatalogResolver tiers, filters, cache keys & sidekick hygiene', () => {
  const all84 = build84HeroFixtures();

  function buildResolver(cacheEnabled = true) {
    const cache = new Map<string, unknown>();
    const prisma: any = {
      hero: {
        findMany: jest.fn(async ({ where, take }: any = {}) =>
          applyHeroWhere(all84, where).slice(0, take ?? 200),
        ),
        count: jest.fn(async ({ where }: any = {}) => applyHeroWhere(all84, where).length),
        findUnique: jest.fn(async ({ where }: any) => all84.find((h) => h.id === where.id) ?? null),
      },
    };
    const redis: any = {
      getJson: jest.fn(async (key: string) => cache.get(key) ?? null),
      setJsonex: jest.fn(async (key: string, _ttl: number, value: unknown) => {
        cache.set(key, value);
        return 'OK';
      }),
    };
    const contentDb: any = {
      isCacheDisabled: jest.fn().mockReturnValue(!cacheEnabled),
      getCatalogCacheEpoch: jest.fn().mockResolvedValue(1),
    };
    return { resolver: new CatalogResolver(prisma, redis, contentDb), prisma, redis, cache };
  }

  it('classifies all 84 heroes as 36 UE5_READY, 34 BACKEND_ONLY, 14 UNPLAYABLE_STUB', async () => {
    const { resolver } = buildResolver(false);

    const all = await resolver.catalogHeroes(200);
    expect(all.total).toBe(84);
    expect(all.items).toHaveLength(84);

    const counts = { UE5_READY: 0, BACKEND_ONLY: 0, UNPLAYABLE_STUB: 0 };
    for (const hero of all.items) {
      counts[hero.playableTier as keyof typeof counts] += 1;
      if (hero.playableTier === 'UNPLAYABLE_STUB') {
        expect(hero.cardCount).toBe(0);
      } else {
        expect(hero.cardCount).toBeGreaterThan(0);
      }
    }
    expect(counts).toEqual({
      UE5_READY: 36,
      BACKEND_ONLY: 34,
      UNPLAYABLE_STUB: 14,
    });
  });

  it('filters by onlyPlayable and tier cleanly and isolates Redis cache keys', async () => {
    const { resolver, cache } = buildResolver(true);

    const all = await resolver.catalogHeroes(200);
    const playable = await resolver.catalogHeroes(200, true);
    const ue5 = await resolver.catalogHeroes(200, false, 'UE5_READY');
    const backendOnly = await resolver.catalogHeroes(200, false, 'BACKEND_ONLY');
    const stubs = await resolver.catalogHeroes(200, false, 'UNPLAYABLE_STUB');
    const contradictory = await resolver.catalogHeroes(200, true, 'UNPLAYABLE_STUB');
    const unknownTier = await resolver.catalogHeroes(200, false, 'NON_EXISTENT');

    expect(all.total).toBe(84);
    expect(playable.total).toBe(70);
    expect(playable.items.every((h) => h.playableTier !== 'UNPLAYABLE_STUB')).toBe(true);

    expect(ue5.total).toBe(36);
    expect(ue5.items).toHaveLength(36);
    expect(ue5.items.every((h) => h.playableTier === 'UE5_READY')).toBe(true);

    expect(backendOnly.total).toBe(34);
    expect(backendOnly.items.every((h) => h.playableTier === 'BACKEND_ONLY')).toBe(true);

    expect(stubs.total).toBe(14);
    expect(stubs.items.every((h) => h.playableTier === 'UNPLAYABLE_STUB' && h.cardCount === 0)).toBe(
      true,
    );

    expect(contradictory).toEqual({ total: 0, items: [] });
    expect(unknownTier).toEqual({ total: 0, items: [] });

    // Distinct cache keys were populated for every filter variant
    expect(cache.size).toBe(7);
  });

  it('strips stale sidekicks when properties.hasSidekick === false (TBUG-013 defense-in-depth)', async () => {
    const { resolver } = buildResolver(false);

    const bloodyMaryFixture = all84.find((h) => h.name === 'Bloody Mary')!;
    const medusaFixture = all84.find((h) => h.name === 'Medusa')!;

    const page = await resolver.catalogHeroes(200, false, 'UE5_READY');
    const bloodyMaryInList = page.items.find((h) => h.name === 'Bloody Mary')!;
    const medusaInList = page.items.find((h) => h.name === 'Medusa')!;

    expect(bloodyMaryInList.sidekicks).toBeNull();
    expect(medusaInList.sidekicks).toBe(JSON.stringify([{ name: 'Ally', health: 6, movement: 2 }]));

    const bloodyMarySingle = await resolver.catalogHero(bloodyMaryFixture.id);
    const medusaSingle = await resolver.catalogHero(medusaFixture.id);

    expect(bloodyMarySingle?.sidekicks).toBeNull();
    expect(bloodyMarySingle?.playableTier).toBe('UE5_READY');
    expect(bloodyMarySingle?.cardCount).toBe(12);
    expect(medusaSingle?.sidekicks).toBe(JSON.stringify([{ name: 'Ally', health: 6, movement: 2 }]));
  });
});
