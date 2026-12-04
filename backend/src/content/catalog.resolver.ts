import { Field, Int, ObjectType, Query, Args, Resolver } from '@nestjs/graphql';
import { UseGuards } from '@nestjs/common';
import type { Prisma } from '@prisma/client';
import { GqlAuthGuard } from '../auth/guards/gql-auth.guard';
import { PrismaService } from '../database/prisma.service';
import { RedisService } from '../redis';
import { boardCellsHaveTopology } from './mappers/content.mapper';
import { ContentDbService } from './content-db.service';
import { getBoardCatalogMeta } from '../games/default-board';
import {
  UE5_READY_HERO_NAMES,
  classifyHeroTier,
  isHeroPlayableTier,
} from './hero-tier';

@ObjectType('CatalogBoardDto')
export class CatalogBoardDto {
  @Field(() => String)
  id!: string;

  @Field(() => String)
  name!: string;

  @Field(() => String, { nullable: true })
  nameEn?: string | null;

  @Field(() => String, { nullable: true })
  nameRu?: string | null;

  @Field(() => Boolean)
  hasTopology!: boolean;

  @Field(() => String, { nullable: true })
  set?: string | null;

  @Field(() => Int, { nullable: true })
  maxPlayers?: number | null;

  @Field(() => String, { nullable: true })
  wave?: string | null;

  @Field(() => String, { nullable: true })
  trayPreset?: string | null;

  @Field(() => String, { nullable: true })
  mechanicsSummary?: string | null;

  @Field(() => Boolean, { nullable: true })
  isCoop?: boolean | null;
}

@ObjectType('CatalogBoardsPageDto')
export class CatalogBoardsPageDto {
  @Field(() => Int)
  total!: number;

  @Field(() => [CatalogBoardDto])
  items!: CatalogBoardDto[];
}

@ObjectType('CatalogHeroDto')
export class CatalogHeroDto {
  @Field(() => String)
  id!: string;

  @Field(() => String)
  name!: string;

  @Field(() => String, { nullable: true })
  nameEn?: string | null;

  @Field(() => String, { nullable: true })
  nameRu?: string | null;

  @Field(() => Int)
  health!: number;

  @Field(() => Int)
  movement!: number;

  @Field(() => String, { nullable: true })
  ability?: string | null;

  @Field(() => String, { nullable: true })
  properties?: string | null;

  @Field(() => String, { nullable: true })
  sidekicks?: string | null;

  @Field(() => Int)
  cardCount!: number;

  @Field(() => String)
  playableTier!: string;
}

@ObjectType('CatalogHeroesPageDto')
export class CatalogHeroesPageDto {
  @Field(() => Int)
  total!: number;

  @Field(() => [CatalogHeroDto])
  items!: CatalogHeroDto[];
}

@ObjectType('CatalogCardDto')
export class CatalogCardDto {
  @Field(() => String)
  id!: string;

  @Field(() => String)
  name!: string;

  @Field(() => String, { nullable: true })
  nameRu?: string | null;

  @Field(() => String)
  cardType!: string;

  @Field(() => Int, { nullable: true })
  attackValue?: number | null;

  @Field(() => Int, { nullable: true })
  defenseValue?: number | null;

  @Field(() => Int, { nullable: true })
  boostValue?: number | null;

  @Field(() => String, { nullable: true })
  bannerName?: string | null;

  @Field(() => Int)
  count!: number;
}

@ObjectType('CatalogCardsPageDto')
export class CatalogCardsPageDto {
  @Field(() => Int)
  total!: number;

  @Field(() => [CatalogCardDto])
  items!: CatalogCardDto[];
}

const CATALOG_CACHE_TTL_SEC = 3600;
const CATALOG_MAX_LIMIT = 200;

function clampCatalogLimit(limit: number | undefined, fallback: number): number {
  const n = Number.isFinite(limit) ? Math.trunc(limit as number) : fallback;
  return Math.min(CATALOG_MAX_LIMIT, Math.max(1, n));
}

function serializeOptionalJson(value: unknown): string | null {
  if (value === null || value === undefined) return null;
  if (typeof value === 'string') return value;
  return JSON.stringify(value);
}

function hasExplicitNoSidekick(properties: unknown): boolean {
  if (!properties) return false;
  let parsed: unknown = properties;
  if (typeof properties === 'string') {
    try {
      parsed = JSON.parse(properties);
    } catch {
      return false;
    }
  }
  return (
    typeof parsed === 'object' &&
    parsed !== null &&
    (parsed as { hasSidekick?: unknown }).hasSidekick === false
  );
}

/**
 * Defense-in-depth for TBUG-013: never expose stale scraped sidekick records
 * when hero `properties.hasSidekick === false`.
 */
function sanitizeCatalogSidekicks(sidekicks: unknown, properties: unknown): string | null {
  if (hasExplicitNoSidekick(properties)) {
    return null;
  }
  return serializeOptionalJson(sidekicks);
}

interface CatalogHeroRow {
  id: string;
  name: string;
  nameEn: string | null;
  nameRu: string | null;
  health: number;
  movement: number | null;
  ability: unknown;
  properties: unknown;
  sidekicks: unknown;
  _count?: { cards: number };
}

function mapCatalogHero(h: CatalogHeroRow): CatalogHeroDto {
  const cardCount = h._count?.cards ?? 0;
  return {
    id: h.id,
    name: h.name,
    nameEn: h.nameEn ?? null,
    nameRu: h.nameRu ?? null,
    health: h.health,
    movement: h.movement ?? 2,
    ability: serializeOptionalJson(h.ability),
    properties: serializeOptionalJson(h.properties),
    sidekicks: sanitizeCatalogSidekicks(h.sidekicks, h.properties),
    cardCount,
    playableTier: classifyHeroTier(h.name, cardCount),
  };
}

function buildCatalogHeroesFilter(
  onlyPlayable: boolean,
  normalizedTier?: string,
): { empty: boolean; where?: Prisma.HeroWhereInput } {
  if (normalizedTier) {
    if (!isHeroPlayableTier(normalizedTier)) {
      return { empty: true };
    }
    if (normalizedTier === 'UNPLAYABLE_STUB') {
      if (onlyPlayable) {
        return { empty: true };
      }
      return { empty: false, where: { cards: { none: {} } } };
    }
    if (normalizedTier === 'UE5_READY') {
      return {
        empty: false,
        where: {
          name: { in: [...UE5_READY_HERO_NAMES] },
          cards: { some: {} },
        },
      };
    }
    return {
      empty: false,
      where: {
        name: { notIn: [...UE5_READY_HERO_NAMES] },
        cards: { some: {} },
      },
    };
  }

  if (onlyPlayable) {
    return { empty: false, where: { cards: { some: {} } } };
  }

  return { empty: false };
}

/**
 * Read-only game catalog for authenticated players (UE & Web).
 * Exposes real Prisma CUIDs and topological boards without requiring admin roles
 * and without exposing any PII, games, or invite codes (Contract 2.1).
 */
@Resolver()
@UseGuards(GqlAuthGuard)
export class CatalogResolver {
  constructor(
    private readonly prisma: PrismaService,
    private readonly redis: RedisService,
    private readonly contentDb: ContentDbService,
  ) {}

  private async readCache<T>(key: string): Promise<T | null> {
    if (this.contentDb.isCacheDisabled()) return null;
    try {
      const epoch = await this.contentDb.getCatalogCacheEpoch();
      return await this.redis.getJson<T>(`catalog:v${epoch}:${key}`);
    } catch {
      return null;
    }
  }

  private async writeCache<T>(key: string, value: T): Promise<void> {
    if (this.contentDb.isCacheDisabled()) return;
    try {
      const epoch = await this.contentDb.getCatalogCacheEpoch();
      await this.redis.setJsonex(`catalog:v${epoch}:${key}`, CATALOG_CACHE_TTL_SEC, value);
    } catch {
      // Cache errors are non-fatal
    }
  }

  @Query(() => CatalogBoardsPageDto, { name: 'catalogBoards' })
  async catalogBoards(
    @Args('limit', { type: () => Int, nullable: true, defaultValue: 100 }) limit?: number,
  ): Promise<CatalogBoardsPageDto> {
    const take = clampCatalogLimit(limit, 100);
    const cacheKey = `boards:${take}`;
    const cached = await this.readCache<CatalogBoardsPageDto>(cacheKey);
    if (cached) return cached;

    const [boards, total] = await Promise.all([
      this.prisma.board.findMany({
        take,
        orderBy: { name: 'asc' },
        select: {
          id: true,
          name: true,
          nameEn: true,
          nameRu: true,
          set: true,
          cells: true,
          features: true,
        },
      }),
      this.prisma.board.count(),
    ]);

    const result: CatalogBoardsPageDto = {
      total,
      items: boards.map((b) => {
        const feat = (b.features && typeof b.features === 'object'
          ? b.features
          : {}) as Record<string, unknown>;
        const meta = getBoardCatalogMeta(b.id);
        return {
          id: b.id,
          name: b.name,
          nameEn: b.nameEn ?? null,
          nameRu: b.nameRu ?? null,
          hasTopology: boardCellsHaveTopology(b.cells),
          set: b.set ?? meta?.set ?? null,
          maxPlayers: typeof feat.maxPlayers === 'number' ? feat.maxPlayers : (meta?.maxPlayers ?? null),
          wave: typeof feat.wave === 'string' ? feat.wave : (meta?.wave ?? null),
          trayPreset: typeof feat.trayPreset === 'string' ? feat.trayPreset : (meta?.trayPreset ?? null),
          mechanicsSummary:
            typeof feat.mechanicsSummary === 'string'
              ? feat.mechanicsSummary
              : (meta?.mechanicsSummary ?? null),
          isCoop: typeof feat.isCoop === 'boolean' ? feat.isCoop : (meta?.isCoop ?? null),
        };
      }),
    };

    await this.writeCache(cacheKey, result);
    return result;
  }

  @Query(() => CatalogHeroesPageDto, { name: 'catalogHeroes' })
  async catalogHeroes(
    @Args('limit', { type: () => Int, nullable: true, defaultValue: 200 }) limit?: number,
    @Args('onlyPlayable', { type: () => Boolean, nullable: true, defaultValue: false })
    onlyPlayable?: boolean,
    @Args('tier', { type: () => String, nullable: true }) tier?: string,
  ): Promise<CatalogHeroesPageDto> {
    const take = clampCatalogLimit(limit, 200);
    const onlyPlayableFlag = Boolean(onlyPlayable);
    const normalizedTier = tier?.trim() ? tier.trim().toUpperCase() : undefined;
    const cacheKey = `heroes:${take}:${onlyPlayableFlag ? 'playable' : 'all'}:${normalizedTier ?? 'all'}`;
    const cached = await this.readCache<CatalogHeroesPageDto>(cacheKey);
    if (cached) return cached;

    const filter = buildCatalogHeroesFilter(onlyPlayableFlag, normalizedTier);
    if (filter.empty) {
      const emptyResult: CatalogHeroesPageDto = { total: 0, items: [] };
      await this.writeCache(cacheKey, emptyResult);
      return emptyResult;
    }

    const { where } = filter;
    const [heroes, total] = await Promise.all([
      this.prisma.hero.findMany({
        ...(where ? { where } : {}),
        take,
        orderBy: { name: 'asc' },
        select: {
          id: true,
          name: true,
          nameEn: true,
          nameRu: true,
          health: true,
          movement: true,
          ability: true,
          properties: true,
          sidekicks: true,
          _count: { select: { cards: true } },
        },
      }),
      where ? this.prisma.hero.count({ where }) : this.prisma.hero.count(),
    ]);

    const result: CatalogHeroesPageDto = {
      total,
      items: heroes.map((h) => mapCatalogHero(h)),
    };

    await this.writeCache(cacheKey, result);
    return result;
  }

  @Query(() => CatalogHeroDto, { name: 'catalogHero', nullable: true })
  async catalogHero(@Args('id', { type: () => String }) id: string): Promise<CatalogHeroDto | null> {
    const cacheKey = `hero:v2:${id}`;
    const cached = await this.readCache<CatalogHeroDto>(cacheKey);
    if (cached) return cached;

    const hero = await this.prisma.hero.findUnique({
      where: { id },
      select: {
        id: true,
        name: true,
        nameEn: true,
        nameRu: true,
        health: true,
        movement: true,
        ability: true,
        properties: true,
        sidekicks: true,
        _count: { select: { cards: true } },
      },
    });

    if (!hero) return null;

    const result = mapCatalogHero(hero);

    await this.writeCache(cacheKey, result);
    return result;
  }

  @Query(() => CatalogCardsPageDto, { name: 'catalogCards' })
  async catalogCards(
    @Args('heroId', { type: () => String }) heroId: string,
    @Args('limit', { type: () => Int, nullable: true, defaultValue: 100 }) limit?: number,
  ): Promise<CatalogCardsPageDto> {
    const take = clampCatalogLimit(limit, 100);
    const cacheKey = `cards:${heroId}:${take}`;
    const cached = await this.readCache<CatalogCardsPageDto>(cacheKey);
    if (cached) return cached;

    const where = { heroId };
    const [cards, total] = await Promise.all([
      this.prisma.card.findMany({
        where,
        take,
        orderBy: { name: 'asc' },
        select: {
          id: true,
          name: true,
          nameRu: true,
          cardType: true,
          attackValue: true,
          defenseValue: true,
          boostValue: true,
          bannerName: true,
          count: true,
        },
      }),
      this.prisma.card.count({ where }),
    ]);

    const result: CatalogCardsPageDto = {
      total,
      items: cards.map((c) => ({
        id: c.id,
        name: c.name,
        nameRu: c.nameRu ?? null,
        cardType: c.cardType,
        attackValue: c.attackValue ?? null,
        defenseValue: c.defenseValue ?? null,
        boostValue: c.boostValue ?? null,
        bannerName: c.bannerName ?? null,
        count: c.count,
      })),
    };

    await this.writeCache(cacheKey, result);
    return result;
  }
}
