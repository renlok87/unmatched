import {
  BadRequestException,
  ConflictException,
  NotFoundException,
} from '@nestjs/common';
import { validateBoardGeometry } from '../../content/validators/board-geometry.validator';
import type {
  CreateHeroInput,
  UpdateHeroInput,
  CreateCardInput,
  UpdateCardInput,
  CreateBoardInput,
  UpdateBoardInput,
} from '../dto/admin.dto';
import {
  type AdminHelperDeps,
  BOARD_SORT_FIELDS,
  CARD_SORT_FIELDS,
  HERO_SORT_FIELDS,
  buildOrderBy,
  clampPagination,
  invalidateContentCache,
  serializeBoard,
  serializeCard,
  serializeHero,
} from './admin-common.helper';

export class AdminContentHelper {
  constructor(private readonly deps: AdminHelperDeps) {}

  // ============================================
  // HEROES CRUD & LIST
  // ============================================

  async getHero(id: string) {
    const hero = await this.deps.prisma.hero.findUnique({
      where: { id },
      include: { cards: true },
    });
    if (!hero) {
      throw new NotFoundException('Герой не найден');
    }
    return serializeHero(hero);
  }

  async createHero(input: CreateHeroInput) {
    try {
      const hero = await this.deps.prisma.hero.create({
        data: {
          name: input.name,
          nameEn: input.nameEn,
          nameRu: input.nameRu,
          set: input.set,
          health: input.health,
          fighterType: input.fighterType,
          movement: input.movement ?? 2,
          color: input.color,
          ability: input.ability ? JSON.parse(input.ability) : null,
          deckCards: input.deckCards ? JSON.parse(input.deckCards) : [],
          properties: input.properties ? JSON.parse(input.properties) : null,
          hasTokens: input.hasTokens ?? false,
          sidekicks: input.sidekicks ? JSON.parse(input.sidekicks) : null,
          additionalMinis: input.additionalMinis ? JSON.parse(input.additionalMinis) : null,
          imageUrl: input.imageUrl,
          avatarUrl: input.avatarUrl,
          characterCardUrl: input.characterCardUrl,
          miniModelUrl: input.miniModelUrl,
        },
      });
      await invalidateContentCache(this.deps);
      return serializeHero(hero);
    } catch (error) {
      if (error.code === 'P2002') {
        throw new ConflictException('Герой с таким именем уже существует');
      }
      throw error;
    }
  }

  async updateHero(id: string, input: UpdateHeroInput) {
    const hero = await this.deps.prisma.hero.findUnique({ where: { id } });
    if (!hero) {
      throw new NotFoundException('Герой не найден');
    }

    const updateData: any = {};
    if (input.name !== undefined) updateData.name = input.name;
    if (input.nameEn !== undefined) updateData.nameEn = input.nameEn;
    if (input.nameRu !== undefined) updateData.nameRu = input.nameRu;
    if (input.set !== undefined) updateData.set = input.set;
    if (input.health !== undefined) updateData.health = input.health;
    if (input.fighterType !== undefined) updateData.fighterType = input.fighterType;
    if (input.movement !== undefined) updateData.movement = input.movement;
    if (input.color !== undefined) updateData.color = input.color;
    if (input.ability !== undefined) updateData.ability = JSON.parse(input.ability);
    if (input.deckCards !== undefined) updateData.deckCards = JSON.parse(input.deckCards);
    if (input.properties !== undefined) updateData.properties = JSON.parse(input.properties);
    if (input.hasTokens !== undefined) updateData.hasTokens = input.hasTokens;
    if (input.sidekicks !== undefined) updateData.sidekicks = JSON.parse(input.sidekicks);
    if (input.additionalMinis !== undefined) updateData.additionalMinis = JSON.parse(input.additionalMinis);
    if (input.imageUrl !== undefined) updateData.imageUrl = input.imageUrl;
    if (input.avatarUrl !== undefined) updateData.avatarUrl = input.avatarUrl;
    if (input.characterCardUrl !== undefined) updateData.characterCardUrl = input.characterCardUrl;
    if (input.miniModelUrl !== undefined) updateData.miniModelUrl = input.miniModelUrl;

    const updated = await this.deps.prisma.hero.update({
      where: { id },
      data: updateData,
    });

    await invalidateContentCache(this.deps);
    return serializeHero(updated);
  }

  async deleteHero(id: string): Promise<boolean> {
    const hero = await this.deps.prisma.hero.findUnique({
      where: { id },
      include: { cards: true },
    });
    if (!hero) {
      throw new NotFoundException('Герой не найден');
    }

    await this.deps.prisma.$transaction(async (tx) => {
      await tx.card.deleteMany({ where: { heroId: id } });
      await tx.hero.delete({ where: { id } });
    });

    await invalidateContentCache(this.deps);
    return true;
  }

  async getAllHeroes(
    rawPage: number = 1,
    rawLimit: number = 20,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    const { page, limit } = clampPagination(rawPage, rawLimit, 200);
    const where: any = {};
    if (search) {
      where.OR = [
        { name: { contains: search, mode: 'insensitive' as const } },
        { nameEn: { contains: search, mode: 'insensitive' as const } },
        { nameRu: { contains: search, mode: 'insensitive' as const } },
        { set: { contains: search, mode: 'insensitive' as const } },
      ];
    }

    const orderBy = buildOrderBy(sortBy, sortOrder, HERO_SORT_FIELDS);

    const [heroes, total] = await Promise.all([
      this.deps.prisma.hero.findMany({
        where,
        skip: (page - 1) * limit,
        take: limit,
        orderBy,
        select: {
          id: true,
          name: true,
          nameEn: true,
          nameRu: true,
          set: true,
          health: true,
          fighterType: true,
          ability: true,
          imageUrl: true,
          avatarUrl: true,
          createdAt: true,
        },
      }),
      this.deps.prisma.hero.count({ where }),
    ]);

    return {
      items: heroes.map((hero) => serializeHero(hero)),
      total,
      page,
      limit,
      totalPages: Math.ceil(total / limit),
    };
  }

  // ============================================
  // CARDS CRUD & LIST
  // ============================================

  async getCard(id: string) {
    const card = await this.deps.prisma.card.findUnique({ where: { id } });
    if (!card) {
      throw new NotFoundException('Карта не найдена');
    }
    return serializeCard(card);
  }

  async createCard(input: CreateCardInput) {
    const hero = await this.deps.prisma.hero.findUnique({ where: { id: input.heroId } });
    if (!hero) {
      throw new NotFoundException('Герой не найден');
    }

    const card = await this.deps.prisma.card.create({
      data: {
        name: input.name,
        nameEn: input.nameEn,
        nameRu: input.nameRu,
        heroId: input.heroId,
        cardType: input.cardType,
        subType: input.subType,
        attackValue: input.attackValue,
        defenseValue: input.defenseValue,
        boostValue: input.boostValue,
        bannerName: input.bannerName,
        effects: input.effects ? JSON.parse(input.effects) : [],
        text: input.text,
        textEn: input.textEn,
        textRu: input.textRu,
        effectAfter: input.effectAfter,
        effectDuring: input.effectDuring,
        effectBoost: input.effectBoost,
        effectImmediately: input.effectImmediately,
        effectOngoing: input.effectOngoing,
        imageUrl: input.imageUrl,
        imageUrlRu: input.imageUrlRu,
        count: input.count ?? 1,
      },
    });

    await invalidateContentCache(this.deps);
    return serializeCard(card);
  }

  async updateCard(id: string, input: UpdateCardInput) {
    const card = await this.deps.prisma.card.findUnique({ where: { id } });
    if (!card) {
      throw new NotFoundException('Карта не найдена');
    }

    const updateData: any = {};
    if (input.heroId !== undefined) {
      const hero = await this.deps.prisma.hero.findUnique({ where: { id: input.heroId } });
      if (!hero) {
        throw new NotFoundException('Герой не найден');
      }
      updateData.heroId = input.heroId;
    }

    if (input.name !== undefined) updateData.name = input.name;
    if (input.nameEn !== undefined) updateData.nameEn = input.nameEn;
    if (input.nameRu !== undefined) updateData.nameRu = input.nameRu;
    if (input.cardType !== undefined) updateData.cardType = input.cardType;
    if (input.subType !== undefined) updateData.subType = input.subType;
    if (input.attackValue !== undefined) updateData.attackValue = input.attackValue;
    if (input.defenseValue !== undefined) updateData.defenseValue = input.defenseValue;
    if (input.boostValue !== undefined) updateData.boostValue = input.boostValue;
    if (input.bannerName !== undefined) updateData.bannerName = input.bannerName;
    if (input.effects !== undefined) updateData.effects = JSON.parse(input.effects);
    if (input.text !== undefined) updateData.text = input.text;
    if (input.textEn !== undefined) updateData.textEn = input.textEn;
    if (input.textRu !== undefined) updateData.textRu = input.textRu;
    if (input.effectAfter !== undefined) updateData.effectAfter = input.effectAfter;
    if (input.effectDuring !== undefined) updateData.effectDuring = input.effectDuring;
    if (input.effectBoost !== undefined) updateData.effectBoost = input.effectBoost;
    if (input.effectImmediately !== undefined) updateData.effectImmediately = input.effectImmediately;
    if (input.effectOngoing !== undefined) updateData.effectOngoing = input.effectOngoing;
    if (input.count !== undefined) updateData.count = input.count;
    if (input.imageUrl !== undefined) updateData.imageUrl = input.imageUrl;
    if (input.imageUrlRu !== undefined) updateData.imageUrlRu = input.imageUrlRu;

    const updated = await this.deps.prisma.card.update({
      where: { id },
      data: updateData,
    });

    await invalidateContentCache(this.deps);
    return serializeCard(updated);
  }

  async deleteCard(id: string): Promise<boolean> {
    const card = await this.deps.prisma.card.findUnique({ where: { id } });
    if (!card) {
      throw new NotFoundException('Карта не найдена');
    }
    await this.deps.prisma.card.delete({ where: { id } });
    await invalidateContentCache(this.deps);
    return true;
  }

  async getAllCards(
    rawPage: number = 1,
    rawLimit: number = 20,
    heroId?: string,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    const { page, limit } = clampPagination(rawPage, rawLimit);
    const where: any = {};
    if (heroId) where.heroId = heroId;
    if (search) {
      where.OR = [
        { name: { contains: search, mode: 'insensitive' as const } },
        { nameEn: { contains: search, mode: 'insensitive' as const } },
        { nameRu: { contains: search, mode: 'insensitive' as const } },
      ];
    }

    const orderBy = buildOrderBy(sortBy, sortOrder, CARD_SORT_FIELDS);

    const [cards, total] = await Promise.all([
      this.deps.prisma.card.findMany({
        where,
        skip: (page - 1) * limit,
        take: limit,
        orderBy,
        select: {
          id: true,
          name: true,
          nameEn: true,
          nameRu: true,
          cardType: true,
          subType: true,
          attackValue: true,
          defenseValue: true,
          boostValue: true,
          bannerName: true,
          count: true,
          heroId: true,
          imageUrl: true,
          imageUrlRu: true,
          createdAt: true,
        },
      }),
      this.deps.prisma.card.count({ where }),
    ]);

    return {
      items: cards.map((card) => serializeCard(card)),
      total,
      page,
      limit,
      totalPages: Math.ceil(total / limit),
    };
  }

  // ============================================
  // BOARDS CRUD & LIST
  // ============================================

  async getBoard(id: string) {
    const board = await this.deps.prisma.board.findUnique({ where: { id } });
    if (!board) {
      throw new NotFoundException('Доска не найдена');
    }
    return serializeBoard(board);
  }

  private parseBoardJson(raw: string, field: 'cells' | 'features'): any {
    try {
      return JSON.parse(raw);
    } catch {
      throw new BadRequestException(`Поле доски "${field}" содержит невалидный JSON.`);
    }
  }

  private assertBoardGeometry(geometry: {
    width: number;
    height: number;
    cells: unknown;
    features?: unknown;
  }): void {
    const result = validateBoardGeometry(geometry as any);
    if (!result.valid) {
      const hard = result.errors.filter((e) => !e.startsWith('warn:'));
      throw new BadRequestException(`Геометрия доски невалидна: ${hard.join('; ')}`);
    }
  }

  async createBoard(input: CreateBoardInput) {
    const cells = this.parseBoardJson(input.cells, 'cells');
    const features = input.features ? this.parseBoardJson(input.features, 'features') : null;
    this.assertBoardGeometry({
      width: input.width,
      height: input.height,
      cells,
      features,
    });

    try {
      const board = await this.deps.prisma.board.create({
        data: {
          name: input.name,
          nameEn: input.nameEn,
          nameRu: input.nameRu,
          set: input.set,
          width: input.width,
          height: input.height,
          cells,
          features,
          imageUrl: input.imageUrl,
          imageUrlDark: input.imageUrlDark,
        },
      });
      await invalidateContentCache(this.deps);
      return serializeBoard(board);
    } catch (error) {
      if (error.code === 'P2002') {
        throw new ConflictException('Доска с таким именем уже существует');
      }
      throw error;
    }
  }

  async updateBoard(id: string, input: UpdateBoardInput) {
    const board = await this.deps.prisma.board.findUnique({ where: { id } });
    if (!board) {
      throw new NotFoundException('Доска не найдена');
    }

    const updateData: any = {};
    if (input.name !== undefined) updateData.name = input.name;
    if (input.nameEn !== undefined) updateData.nameEn = input.nameEn;
    if (input.nameRu !== undefined) updateData.nameRu = input.nameRu;
    if (input.set !== undefined) updateData.set = input.set;
    if (input.width !== undefined) updateData.width = input.width;
    if (input.height !== undefined) updateData.height = input.height;
    if (input.cells !== undefined) updateData.cells = this.parseBoardJson(input.cells, 'cells');
    if (input.features !== undefined) {
      updateData.features = input.features ? this.parseBoardJson(input.features, 'features') : null;
    }
    if (input.imageUrl !== undefined) updateData.imageUrl = input.imageUrl;
    if (input.imageUrlDark !== undefined) updateData.imageUrlDark = input.imageUrlDark;

    this.assertBoardGeometry({
      width: updateData.width ?? board.width,
      height: updateData.height ?? board.height,
      cells: (updateData.cells ?? board.cells) as unknown[],
      features: (updateData.features ?? board.features) as Record<string, unknown> | null | undefined,
    });

    const updated = await this.deps.prisma.board.update({
      where: { id },
      data: updateData,
    });

    await invalidateContentCache(this.deps);
    return serializeBoard(updated);
  }

  async deleteBoard(id: string): Promise<boolean> {
    const board = await this.deps.prisma.board.findUnique({ where: { id } });
    if (!board) {
      throw new NotFoundException('Доска не найдена');
    }
    await this.deps.prisma.board.delete({ where: { id } });
    await invalidateContentCache(this.deps);
    return true;
  }

  async getAllBoards(
    rawPage: number = 1,
    rawLimit: number = 20,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    const { page, limit } = clampPagination(rawPage, rawLimit, 200);
    const where: any = {};
    if (search) {
      where.OR = [
        { name: { contains: search, mode: 'insensitive' as const } },
        { nameEn: { contains: search, mode: 'insensitive' as const } },
        { nameRu: { contains: search, mode: 'insensitive' as const } },
        { set: { contains: search, mode: 'insensitive' as const } },
      ];
    }

    const orderBy = buildOrderBy(sortBy, sortOrder, BOARD_SORT_FIELDS);

    const [boards, total] = await Promise.all([
      this.deps.prisma.board.findMany({
        where,
        skip: (page - 1) * limit,
        take: limit,
        orderBy,
        select: {
          id: true,
          name: true,
          nameEn: true,
          nameRu: true,
          set: true,
          width: true,
          height: true,
          imageUrl: true,
          imageUrlDark: true,
          createdAt: true,
        },
      }),
      this.deps.prisma.board.count({ where }),
    ]);

    return {
      items: boards.map((board) => serializeBoard(board)),
      total,
      page,
      limit,
      totalPages: Math.ceil(total / limit),
    };
  }
}
