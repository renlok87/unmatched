import { Test, TestingModule } from '@nestjs/testing';
import { BadRequestException, ForbiddenException } from '@nestjs/common';
import { GameService } from './game.service';
import { GameMode, GameStatus } from './dto';
import { PrismaService } from '../database/prisma.service';
import { RedisService } from '../redis/redis.service';
import { GameInitializationService } from './services/game-initialization.service';
import { GameActionService } from './services/game-action.service';
import { GameSubscriptionService } from './game-subscription.service';
import type { GameResponse } from './models';

const MARMOREAL = 'c121b47f8d6eb28daccb76d05';
const SARPEDON = 'c7fa64a26c29a0835f2383e63';

describe('GameService VS_AI selectAiHero & lobby UX', () => {
  let service: GameService;
  let prisma: any;

  beforeEach(async () => {
    const p: any = {
      game: {
        count: jest.fn().mockResolvedValue(0),
        findUnique: jest.fn(),
        update: jest.fn().mockResolvedValue({}),
      },
      user: {
        findUnique: jest.fn().mockResolvedValue({ id: 'ai-user' }),
      },
      hero: {
        findUnique: jest.fn().mockResolvedValue({ id: 'hero-medusa', name: 'Medusa' }),
        findMany: jest.fn().mockResolvedValue([
          { id: 'hero-arthur', name: 'King Arthur' },
          { id: 'hero-medusa', name: 'Medusa' },
          { id: 'hero-alice', name: 'Alice' },
          { id: 'hero-not-ue5', name: 'Prototype Hero' },
        ]),
      },
      board: { findUnique: jest.fn().mockResolvedValue({ id: SARPEDON }) },
      gamePlayer: {
        findFirst: jest.fn().mockResolvedValue(null),
        findUnique: jest.fn(),
        findMany: jest.fn().mockResolvedValue([]),
        create: jest.fn().mockResolvedValue({}),
        update: jest.fn().mockResolvedValue({}),
        updateMany: jest.fn().mockResolvedValue({ count: 1 }),
      },
      $queryRaw: jest.fn().mockResolvedValue([]),
    };
    p.$transaction = jest.fn(async (fnOrOps: any) =>
      typeof fnOrOps === 'function' ? fnOrOps(p) : Promise.all(fnOrOps),
    );

    const module: TestingModule = await Test.createTestingModule({
      providers: [
        GameService,
        { provide: PrismaService, useValue: p },
        { provide: RedisService, useValue: { getJson: jest.fn(), setJsonex: jest.fn(), del: jest.fn() } },
        { provide: GameInitializationService, useValue: {} },
        { provide: GameActionService, useValue: { recordAction: jest.fn() } },
        { provide: GameSubscriptionService, useValue: { publishLobbyEvent: jest.fn() } },
      ],
    }).compile();

    service = module.get(GameService);
    prisma = module.get(PrismaService);
    jest.spyOn(service, 'getGame').mockResolvedValue({ id: 'g1' } as GameResponse);
    jest.spyOn(service as any, 'invalidateGameCache').mockResolvedValue(undefined);
  });

  const vsAiGame = (overrides: Record<string, unknown> = {}) => ({
    id: 'g1',
    status: GameStatus.LOBBY,
    mode: GameMode.VS_AI,
    hostId: 'host',
    opponentId: null,
    boardId: MARMOREAL,
    players: [{ id: 'gp-host', userId: 'host', heroId: 'hero-arthur', isReady: false }],
    ...overrides,
  });

  it('selectAiHero seats the AI player with an explicit hero and marks AI ready', async () => {
    prisma.game.findUnique.mockResolvedValue(vsAiGame());

    await service.selectAiHero('g1', 'host', 'hero-medusa');

    expect(prisma.game.update).toHaveBeenCalledWith({ where: { id: 'g1' }, data: { opponentId: 'ai-user' } });
    expect(prisma.gamePlayer.create).toHaveBeenCalledWith({
      data: { gameId: 'g1', userId: 'ai-user', heroId: 'hero-medusa', seatOrder: 1, isReady: true },
    });
  });

  it('selectAiHero("random") picks a distinct UE5_READY hero avoiding host hero and current AI hero', async () => {
    prisma.game.findUnique.mockResolvedValue(
      vsAiGame({
        opponentId: 'ai-user',
        players: [
          { id: 'gp-host', userId: 'host', heroId: 'hero-arthur', isReady: false },
          { id: 'gp-ai', userId: 'ai-user', heroId: 'hero-medusa', isReady: true },
        ],
      }),
    );
    prisma.gamePlayer.findFirst.mockResolvedValue({ id: 'gp-ai', userId: 'ai-user', heroId: 'hero-medusa' });

    await service.selectAiHero('g1', 'host', 'random');

    expect(prisma.gamePlayer.update).toHaveBeenCalledWith({
      where: { id: 'gp-ai' },
      data: { heroId: 'hero-alice', isReady: true },
    });
  });

  it('selectAiHero rejects duplicate host hero, non-VS_AI mode, and non-host caller', async () => {
    prisma.game.findUnique.mockResolvedValue(vsAiGame());
    prisma.hero.findUnique.mockResolvedValue({ id: 'hero-arthur', name: 'King Arthur' });
    await expect(service.selectAiHero('g1', 'host', 'hero-arthur')).rejects.toBeInstanceOf(BadRequestException);

    prisma.game.findUnique.mockResolvedValue(vsAiGame({ mode: GameMode.ONE_V_ONE }));
    await expect(service.selectAiHero('g1', 'host', 'hero-medusa')).rejects.toBeInstanceOf(BadRequestException);

    prisma.game.findUnique.mockResolvedValue(vsAiGame());
    await expect(service.selectAiHero('g1', 'guest', 'hero-medusa')).rejects.toBeInstanceOf(ForbiddenException);
  });

  it('selectBoard in VS_AI does NOT un-ready the AI opponent', async () => {
    prisma.game.findUnique.mockResolvedValue(vsAiGame({ opponentId: 'ai-user' }));

    await service.selectBoard('g1', 'host', SARPEDON);

    expect(prisma.game.update).toHaveBeenCalledWith({ where: { id: 'g1' }, data: { boardId: SARPEDON } });
    expect(prisma.gamePlayer.updateMany).not.toHaveBeenCalled();
  });

  it('selectHero in VS_AI clears AI hero instead of failing when host picks AI hero', async () => {
    prisma.game.findUnique.mockResolvedValue(vsAiGame({ opponentId: 'ai-user' }));
    prisma.gamePlayer.findUnique.mockResolvedValue({ id: 'gp-host', userId: 'host', heroId: 'hero-arthur' });
    prisma.gamePlayer.findMany.mockResolvedValue([
      { id: 'gp-host', userId: 'host', heroId: 'hero-arthur' },
      { id: 'gp-ai', userId: 'ai-user', heroId: 'hero-medusa' },
    ]);

    await service.selectHero('g1', 'host', 'hero-medusa');

    expect(prisma.gamePlayer.update).toHaveBeenNthCalledWith(1, {
      where: { id: 'gp-ai' },
      data: { heroId: null },
    });
    expect(prisma.gamePlayer.update).toHaveBeenNthCalledWith(2, {
      where: { id: 'gp-host' },
      data: { heroId: 'hero-medusa' },
    });
  });
});
