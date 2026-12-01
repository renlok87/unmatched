import { Resolver, Mutation, Query, Args, Subscription, Int } from '@nestjs/graphql';
import { ForbiddenException, UseGuards } from '@nestjs/common';
import { GqlAuthGuard } from '../auth/guards/gql-auth.guard';
import { CurrentUser } from '../common/decorators/current-user.decorator';
import { PresenceService } from './presence.service';
import { HeartbeatResponse, OnlineUsersResponse, Presence } from './dto/presence.dto';
import { HeartbeatInput } from './dto/heartbeat.dto';
import { PresenceStatus } from './models/presence.model';

interface UserPayload {
  id: string;
  userId?: string;
  email: string;
  username: string;
}

@Resolver()
export class PresenceResolver {
  constructor(private readonly presenceService: PresenceService) {}

  @Mutation(() => HeartbeatResponse)
  @UseGuards(GqlAuthGuard)
  async heartbeat(
    @CurrentUser() user: UserPayload,
    @Args('input') input: HeartbeatInput,
  ): Promise<HeartbeatResponse> {
    const userId = user?.id ?? user?.userId;
    if (!userId) {
      throw new ForbiddenException('Not authenticated');
    }
    const status = input.status ?? PresenceStatus.ONLINE;
    const presence = await this.presenceService.updatePresence(userId, status, input.currentGameId);

    return {
      presence: {
        userId: presence.userId,
        status: presence.status,
        currentGameId: presence.currentGameId,
        lastSeenAt: presence.lastSeenAt,
      },
      ttl: 300,
    };
  }

  @Query(() => Presence, { nullable: true })
  @UseGuards(GqlAuthGuard)
  async getPresence(@Args('userId', { type: () => String }) userId: string): Promise<Presence | null> {
    const presence = await this.presenceService.getPresence(userId);

    if (!presence) {
      return null;
    }

    return {
      userId: presence.userId,
      status: presence.status,
      currentGameId: presence.currentGameId,
      lastSeenAt: presence.lastSeenAt,
    };
  }

  @Query(() => OnlineUsersResponse)
  @UseGuards(GqlAuthGuard)
  async getOnlineUsers(): Promise<OnlineUsersResponse> {
    const userIds = await this.presenceService.getOnlineUserIds();

    return {
      userIds,
      count: userIds.length,
    };
  }

  @Query(() => Int)
  @UseGuards(GqlAuthGuard)
  async getOnlineCount(): Promise<number> {
    return this.presenceService.getOnlineCount();
  }

  @Subscription(() => Presence, {
    filter: (payload: any, variables: any) => {
      if (!variables?.userIds || variables.userIds.length === 0) {
        return true;
      }
      return variables.userIds.includes(payload?.presenceUpdated?.userId);
    },
  })
  @UseGuards(GqlAuthGuard)
  presenceUpdated(
    @Args('userIds', { nullable: true, type: () => [String] })
    _userIds?: string[],
  ): AsyncIterableIterator<{ presenceUpdated: Presence }> {
    return this.presenceService.asyncIteratorForPresence();
  }
}
