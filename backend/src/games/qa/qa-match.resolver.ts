import { Args, Field, Mutation, ObjectType, Query, Resolver } from '@nestjs/graphql';
import { UseGuards } from '@nestjs/common';
import { GqlAuthGuard } from '../../auth/guards/gql-auth.guard';
import { Public } from '../../common/decorators';
import { CurrentUser } from '../../common/decorators/current-user.decorator';
import { QaEnabledGuard } from './qa-enabled.guard';
import { QaMatchService } from './qa-match.service';

@ObjectType('QaCapabilitiesDto')
export class QaCapabilitiesDto {
  @Field(() => Boolean)
  enabled!: boolean;

  @Field(() => [String])
  policies!: string[];

  @Field(() => [String])
  modes!: string[];
}

@Resolver('QaMatch')
export class QaMatchResolver {
  constructor(private readonly qaMatchService: QaMatchService) {}

  /** Safe capability probe so dev UE5 UI knows whether QA Match Lab is active. */
  @Query(() => QaCapabilitiesDto, { name: 'qaCapabilities' })
  @Public()
  qaCapabilities(): QaCapabilitiesDto {
    return this.qaMatchService.getCapabilities();
  }

  @Query(() => String, { name: 'qaInspectMatch' })
  @UseGuards(GqlAuthGuard, QaEnabledGuard)
  async qaInspectMatch(
    @Args('gameId', { type: () => String }) gameId: string,
    @CurrentUser() user: { id: string },
  ): Promise<string> {
    return this.qaMatchService.inspectMatchQa(gameId, user.id);
  }

  @Mutation(() => String, { name: 'qaConfigureMatch' })
  @UseGuards(GqlAuthGuard, QaEnabledGuard)
  async qaConfigureMatch(
    @Args('gameId', { type: () => String }) gameId: string,
    @Args('configJson', { type: () => String }) configJson: string,
    @CurrentUser() user: { id: string },
  ): Promise<string> {
    return this.qaMatchService.configureMatch(gameId, user.id, configJson);
  }

  @Mutation(() => String, { name: 'qaSetHand' })
  @UseGuards(GqlAuthGuard, QaEnabledGuard)
  async qaSetHand(
    @Args('gameId', { type: () => String }) gameId: string,
    @Args('cardIds', { type: () => [String] }) cardIds: string[],
    @CurrentUser() user: { id: string },
    @Args('targetUserId', { type: () => String, nullable: true }) targetUserId?: string,
  ): Promise<string> {
    return this.qaMatchService.setPlayerHand(gameId, user.id, targetUserId ?? user.id, cardIds);
  }

  @Mutation(() => String, { name: 'qaApplyPreset' })
  @UseGuards(GqlAuthGuard, QaEnabledGuard)
  async qaApplyPreset(
    @Args('gameId', { type: () => String }) gameId: string,
    @Args('presetJson', { type: () => String }) presetJson: string,
    @CurrentUser() user: { id: string },
  ): Promise<string> {
    return this.qaMatchService.applyLivePreset(gameId, user.id, presetJson);
  }
}
