import { Field, Int, ObjectType, Query, Args, Resolver } from '@nestjs/graphql';
import { UseGuards } from '@nestjs/common';
import { GqlAuthGuard } from '../auth/guards/gql-auth.guard';
import { PrismaService } from '../database/prisma.service';
import { RedisService } from '../redis';
import { boardCellsHaveTopology } from './mappers/content.mapper';
import { ContentDbService } from './content-db.service';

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
          cells: true,
        },
      }),
      this.prisma.board.count(),
    ]);

    const result: CatalogBoardsPageDto = {
      total,
      items: boards.map((b) => ({
        id: b.id,
        name: b.name,
        nameEn: b.nameEn ?? null,
        nameRu: b.nameRu ?? null,
        hasTopology: boardCellsHaveTopology(b.cells),
      })),
    };

    await this.writeCache(cacheKey, result);
    return result;
  }

  @Query(() => CatalogHeroesPageDto, { name: 'catalogHeroes' })
  async catalogHeroes(
    @Args('limit', { type: () => Int, nullable: true, defaultValue: 200 }) limit?: number,
  ): Promise<CatalogHeroesPageDto> {
    const take = clampCatalogLimit(limit, 200);
    const cacheKey = `heroes:${take}`;
    const cached = await this.readCache<CatalogHeroesPageDto>(cacheKey);
    if (cached) return cached;

    const [heroes, total] = await Promise.all([
      this.prisma.hero.findMany({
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
        },
      }),
      this.prisma.hero.count(),
    ]);

    const result: CatalogHeroesPageDto = {
      total,
      items: heroes.map((h) => ({
        id: h.id,
        name: h.name,
        nameEn: h.nameEn ?? null,
        nameRu: h.nameRu ?? null,
        health: h.health,
        movement: h.movement ?? 2,
        ability: serializeOptionalJson(h.ability),
        properties: serializeOptionalJson(h.properties),
        sidekicks: serializeOptionalJson(h.sidekicks),
      })),
    };

    await this.writeCache(cacheKey, result);
    return result;
  }

  @Query(() => CatalogHeroDto, { name: 'catalogHero', nullable: true })
  async catalogHero(@Args('id', { type: () => String }) id: string): Promise<CatalogHeroDto | null> {
    const cacheKey = `hero:${id}`;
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
      },
    });

    if (!hero) return null;

    const result: CatalogHeroDto = {
      id: hero.id,
      name: hero.name,
      nameEn: hero.nameEn ?? null,
      nameRu: hero.nameRu ?? null,
      health: hero.health,
      movement: hero.movement ?? 2,
      ability: serializeOptionalJson(hero.ability),
      properties: serializeOptionalJson(hero.properties),
      sidekicks: serializeOptionalJson(hero.sidekicks),
    };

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
