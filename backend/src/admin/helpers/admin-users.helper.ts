import { NotFoundException } from '@nestjs/common';
import type { UpdateUserInput } from '../dto/admin.dto';
import {
  type AdminHelperDeps,
  USER_SORT_FIELDS,
  buildOrderBy,
  clampPagination,
} from './admin-common.helper';

export class AdminUsersHelper {
  constructor(private readonly deps: AdminHelperDeps) {}

  async getUser(id: string) {
    const user = await this.deps.prisma.user.findUnique({
      where: { id },
      select: {
        id: true,
        email: true,
        username: true,
        avatar: true,
        role: true,
        createdAt: true,
        updatedAt: true,
        deletedAt: true,
        emailVerified: true,
        stats: {
          select: {
            gamesPlayed: true,
            gamesWon: true,
            currentElo: true,
          },
        },
      },
    });

    if (!user) {
      throw new NotFoundException('Пользователь не найден');
    }

    return user;
  }

  async getUsers(
    rawPage: number = 1,
    rawLimit: number = 20,
    search?: string,
    sortBy?: string,
    sortOrder?: 'asc' | 'desc',
  ) {
    const { page, limit } = clampPagination(rawPage, rawLimit);
    const where = search
      ? {
          OR: [
            { email: { contains: search, mode: 'insensitive' as const } },
            { username: { contains: search, mode: 'insensitive' as const } },
          ],
        }
      : {};

    const orderBy = buildOrderBy(sortBy, sortOrder, USER_SORT_FIELDS);

    const [users, total] = await Promise.all([
      this.deps.prisma.user.findMany({
        where,
        skip: (page - 1) * limit,
        take: limit,
        orderBy,
        select: {
          id: true,
          email: true,
          username: true,
          avatar: true,
          role: true,
          createdAt: true,
          updatedAt: true,
          deletedAt: true,
          emailVerified: true,
          stats: {
            select: {
              gamesPlayed: true,
              gamesWon: true,
              currentElo: true,
            },
          },
        },
      }),
      this.deps.prisma.user.count({ where }),
    ]);

    return {
      users,
      total,
      page,
      limit,
      totalPages: Math.ceil(total / limit),
    };
  }

  async updateUser(id: string, input: UpdateUserInput) {
    const user = await this.deps.prisma.user.findUnique({ where: { id } });
    if (!user) {
      throw new NotFoundException('Пользователь не найден');
    }

    const updateData: any = {};
    if (input.username !== undefined) updateData.username = input.username;
    if (input.avatar !== undefined) updateData.avatar = input.avatar;
    if (input.email !== undefined) updateData.email = input.email;
    if (input.role !== undefined) updateData.role = input.role;

    return await this.deps.prisma.user.update({
      where: { id },
      data: updateData,
      select: {
        id: true,
        email: true,
        username: true,
        avatar: true,
        role: true,
        createdAt: true,
        updatedAt: true,
        deletedAt: true,
        emailVerified: true,
      },
    });
  }

  async banUser(id: string): Promise<boolean> {
    const user = await this.deps.prisma.user.findUnique({ where: { id } });
    if (!user) {
      throw new NotFoundException('Пользователь не найден');
    }

    const bannedAt = new Date();

    await this.deps.prisma.$transaction(async (tx) => {
      await tx.user.update({
        where: { id },
        data: { deletedAt: bannedAt },
      });

      await tx.refreshToken.updateMany({
        where: { userId: id, revokedAt: null },
        data: { revokedAt: bannedAt },
      });
    });

    if (this.deps.redis) {
      await this.deps.redis.invalidateUserCache(id);
      if (typeof this.deps.redis.setUserBanned === 'function') {
        await this.deps.redis.setUserBanned(id, bannedAt.getTime());
      }
    }

    return true;
  }

  async unbanUser(id: string): Promise<boolean> {
    const user = await this.deps.prisma.user.findUnique({ where: { id } });
    if (!user) {
      throw new NotFoundException('Пользователь не найден');
    }

    await this.deps.prisma.user.update({
      where: { id },
      data: { deletedAt: null },
    });

    if (this.deps.redis) {
      if (typeof this.deps.redis.clearUserBanned === 'function') {
        await this.deps.redis.clearUserBanned(id);
      }
      await this.deps.redis.invalidateUserCache(id);
    }

    return true;
  }
}
