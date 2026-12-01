import { Injectable, Optional } from '@nestjs/common';
import { PrismaService } from '../database/prisma.service';
import { RedisService } from '../redis';
import { ContentDbService } from '../content/content-db.service';
import { QueueManagerService } from '../matchmaking/services/queue-manager.service';
import {
  CreateHeroInput,
  UpdateHeroInput,
  CreateCardInput,
  UpdateCardInput,
  CreateBoardInput,
  UpdateBoardInput,
  UpdateUserInput,
  AdminStatsDto,
} from './dto/admin.dto';
import type { AdminHelperDeps } from './helpers/admin-common.helper';
import { AdminContentHelper } from './helpers/admin-content.helper';
import { AdminUsersHelper } from './helpers/admin-users.helper';
import { AdminOperationsHelper } from './helpers/admin-operations.helper';

/**
 * Admin Service
 * Handles CRUD operations for admin panel via domain helpers under `./helpers/`.
 */
@Injectable()
export class AdminService {
  constructor(
    private readonly prisma: PrismaService,
    private readonly queueManager: QueueManagerService,
    @Optional() private readonly redis?: RedisService,
    @Optional() private readonly contentDb?: ContentDbService,
  ) {}

  private get deps(): AdminHelperDeps {
    return {
      prisma: this.prisma,
      queueManager: this.queueManager,
      redis: this.redis,
      contentDb: this.contentDb,
    };
  }

  private get content(): AdminContentHelper {
    return new AdminContentHelper(this.deps);
  }

  private get users(): AdminUsersHelper {
    return new AdminUsersHelper(this.deps);
  }

  private get operations(): AdminOperationsHelper {
    return new AdminOperationsHelper(this.deps);
  }

  getStats(): Promise<AdminStatsDto> {
    return this.operations.getStats();
  }

  getHero(id: string) {
    return this.content.getHero(id);
  }

  createHero(input: CreateHeroInput) {
    return this.content.createHero(input);
  }

  updateHero(id: string, input: UpdateHeroInput) {
    return this.content.updateHero(id, input);
  }

  deleteHero(id: string): Promise<boolean> {
    return this.content.deleteHero(id);
  }

  getCard(id: string) {
    return this.content.getCard(id);
  }

  createCard(input: CreateCardInput) {
    return this.content.createCard(input);
  }

  updateCard(id: string, input: UpdateCardInput) {
    return this.content.updateCard(id, input);
  }

  deleteCard(id: string): Promise<boolean> {
    return this.content.deleteCard(id);
  }

  getBoard(id: string) {
    return this.content.getBoard(id);
  }

  createBoard(input: CreateBoardInput) {
    return this.content.createBoard(input);
  }

  updateBoard(id: string, input: UpdateBoardInput) {
    return this.content.updateBoard(id, input);
  }

  deleteBoard(id: string): Promise<boolean> {
    return this.content.deleteBoard(id);
  }

  getUser(id: string) {
    return this.users.getUser(id);
  }

  getUsers(
    rawPage: number = 1,
    rawLimit: number = 20,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    return this.users.getUsers(rawPage, rawLimit, search, sortBy, sortOrder);
  }

  updateUser(id: string, input: UpdateUserInput) {
    return this.users.updateUser(id, input);
  }

  banUser(id: string): Promise<boolean> {
    return this.users.banUser(id);
  }

  unbanUser(id: string): Promise<boolean> {
    return this.users.unbanUser(id);
  }

  getAllCards(
    rawPage: number = 1,
    rawLimit: number = 20,
    heroId?: string,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    return this.content.getAllCards(rawPage, rawLimit, heroId, search, sortBy, sortOrder);
  }

  getAllGames(
    rawPage: number = 1,
    rawLimit: number = 20,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    return this.operations.getAllGames(rawPage, rawLimit, search, sortBy, sortOrder);
  }

  getGameById(id: string) {
    return this.operations.getGameById(id);
  }

  cleanupGames(input: {
    finishedOlderThanDays?: number;
    abortStuckInProgress?: boolean;
    stuckMinutes?: number;
  }): Promise<{ deleted: number; aborted: number }> {
    return this.operations.cleanupGames(input);
  }

  getAllHeroes(
    rawPage: number = 1,
    rawLimit: number = 20,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    return this.content.getAllHeroes(rawPage, rawLimit, search, sortBy, sortOrder);
  }

  getAllBoards(
    rawPage: number = 1,
    rawLimit: number = 20,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    return this.content.getAllBoards(rawPage, rawLimit, search, sortBy, sortOrder);
  }

  getMatchmakingQueue() {
    return this.operations.getMatchmakingQueue();
  }
}
