import { Injectable, OnModuleInit, OnModuleDestroy, Logger } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';

@Injectable()
export class PrismaService extends PrismaClient implements OnModuleInit, OnModuleDestroy {
  private readonly logger = new Logger(PrismaService.name);

  constructor() {
    super({
      log: [
        { level: 'query', emit: 'event' },
        { level: 'error', emit: 'stdout' },
        { level: 'warn', emit: 'stdout' },
      ],
    });
  }

  async onModuleInit() {
    let retries = 0;
    const maxRetries = 5;

    while (retries < maxRetries) {
      try {
        await this.$connect();
        this.logger.log('Database connected successfully');
        return;
      } catch (error) {
        retries++;
        this.logger.error(
          `Failed to connect to database (attempt ${retries}/${maxRetries})`,
          error,
        );

        if (retries >= maxRetries) {
          throw error;
        }

        // Wait 5 seconds before retrying
        await new Promise((resolve) => setTimeout(resolve, 5000));
      }
    }
  }

  async onModuleDestroy() {
    await this.$disconnect();
    this.logger.log('Database disconnected');
  }

  async cleanDatabase() {
    if (process.env.NODE_ENV === 'production') {
      throw new Error('Cannot clean database in production!');
    }

    // Sequential FK-safe deletion order inside a single transaction.
    return this.$transaction(async (tx) => {
      await tx.gameAction.deleteMany();
      await tx.gameStateHistory.deleteMany();
      await tx.gameStateSnapshot.deleteMany();
      await tx.gameReplay.deleteMany();
      await tx.gameState.deleteMany();
      await tx.gamePlayer.deleteMany();
      await tx.game.deleteMany();
      await tx.leaderboardEntry.deleteMany();
      await tx.matchmakingQueueEntry.deleteMany();
      await tx.refreshToken.deleteMany();
      await tx.session.deleteMany();
      await tx.authAuditLog.deleteMany();
      await tx.card.deleteMany();
      await tx.hero.deleteMany();
      await tx.board.deleteMany();
      await tx.userStats.deleteMany();
      await tx.userSettings.deleteMany();
      await tx.presence.deleteMany();
      await tx.user.deleteMany();
    });
  }
}
