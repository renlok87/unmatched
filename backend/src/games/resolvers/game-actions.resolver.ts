/**
 * GameActionsResolver
 *
 * GraphQL Resolver для игровых мутаций в Unmatched.
 * Все мутации следуют единому паттерну:
 * 1. GqlAuthGuard → userId из JWT
 * 2. GameStatusGuard → game.status == IN_PROGRESS
 * 3. GamePlayerGuard → userId ∈ game.players
 * 4. PhaseGuard → проверка фазы игры
 * 5. DistributedLockService.withLock() → предотвращение race conditions
 * 6. executeGameCommand() → входная команда (DTO + часы) в GameActionExecutorService
 * 7. GameStateService.saveState() → состояние и команда журнала в одной транзакции (DET-2)
 * 8. GameSubscriptionService.publishUpdate() → уведомление подписчиков
 * 9. Return filtered state with metadata → возврат отфильтрованного состояния
 */

import { Resolver, Mutation, Args, Context } from '@nestjs/graphql';
import { UseGuards, Logger } from '@nestjs/common';
import { Throttle } from '@nestjs/throttler';
import { GraphQLError } from 'graphql';
import { GqlAuthGuard } from '../../auth/guards/gql-auth.guard';
import { CurrentUser } from '../../common/decorators/current-user.decorator';
import { GameStateService, GameState } from '../game-state.service';
import { GameSubscriptionService } from '../game-subscription.service';
import {
  DistributedLockService,
  LockAcquisitionError,
} from '../../common/services/distributed-lock.service';
import { CombatTimeoutService } from '../services/combat-timeout.service';
import { journalActionType } from '../models/game-action.model';
import {
  BeginManeuverDto,
  ManeuverDto,
  DiscardToLimitDto,
  MoveFighterDto,
  AttackDto,
  PlayDefenseDto,
  PlaySchemeDto,
  ResolvePendingEffectDto,
  DeclinePendingEffectDto,
  ResolveCombatDto,
  EndTurnDto,
  PassDto,
  ToggleDoorDto,
  SetStanceDto,
  GameMutationResult,
} from '../dto/gameplay.dto';
import { BadRequestException, ConflictException } from '@nestjs/common';
import {
  GqlThrottlerGuard,
  GameInProgressGuard,
  GamePlayerGuard,
  ActionPhaseGuard,
  CombatPhaseGuard,
  DefensePlayGuard,
  CombatResolveGuard,
} from '../guards';
import { GameActionExecutorService } from '../../game-engine/services/game-action-executor.service';
import { executeGameCommand, makeCommand, type GameCommandKind } from '../../game-engine/services/game-command';
import { AiTurnService } from '../services/ai-turn.service';
import { commitDecision } from '../services/commit-decision';

/* eslint-disable @typescript-eslint/no-unsafe-member-access */
/* eslint-disable @typescript-eslint/no-unsafe-assignment */

/**
 * Помощник для получения userId из контекста
 */
function getUserId(context: any): string {
  const userId = context?.req?.user?.id || context?.user?.id;
  if (!userId) {
    throw new BadRequestException('User not authenticated');
  }
  return userId;
}

/**
 * Создаёт GameMutationResult из состояния
 */
function createMutationResult(state: GameState, sequenceNumber?: number): GameMutationResult {
  return {
    state: JSON.stringify(state),
    sequenceNumber: sequenceNumber ?? state.sequenceNumber,
    timestamp: new Date(),
    phase: state.phase,
    currentTurnPlayerId: state.currentTurnPlayerId,
    turnCount: state.turnCount,
  };
}

@Resolver(() => GameMutationResult)
export class GameActionsResolver {
  private readonly logger = new Logger(GameActionsResolver.name);
  /** BUG-LIVE-02/03: benign VS_AI combat-resolve race codes logged at DEBUG instead of WARN. */
  private static readonly VS_AI_QUIET_RESOLVE_CODES = new Set([
    'COMBAT_ALREADY_RESOLVED',
    'PENDING_CHOICE_OPEN',
  ]);

  constructor(
    private readonly gameStateService: GameStateService,
    private readonly gameSubscriptionService: GameSubscriptionService,
    private readonly distributedLockService: DistributedLockService,
    private readonly combatTimeoutService: CombatTimeoutService,
    private readonly actionExecutor: GameActionExecutorService,
    private readonly aiTurnService: AiTurnService,
  ) {}

  private async isVsAiGame(gameId: string): Promise<boolean> {
    if (typeof this.aiTurnService?.isVsAiGame !== 'function') {
      return false;
    }
    try {
      return await this.aiTurnService.isVsAiGame(gameId);
    } catch {
      return false;
    }
  }

  /**
   * Обработка ошибок выполнения действия с логированием.
   * MS-T-06 (move-selection 04 §4.2): a rejection with a rule code becomes a
   * GraphQLError with extensions { code: 'BAD_USER_INPUT', ruleCode } -
   * formatGraphqlError passes ruleCode through in development AND production;
   * the message text is unchanged for old clients and the web. A rejection
   * without a code keeps the previous BadRequestException.
   */
  private handleActionResult(
    result: { success: boolean; error?: string; code?: string },
    actionName: string,
    quietDebug = false,
  ): void {
    if (!result.success) {
      const logLine = `${actionName} failed: ${result.error}${result.code ? ` [${result.code}]` : ''}`;
      if (quietDebug) {
        this.logger.debug(logLine);
      } else {
        this.logger.warn(logLine);
      }
      const message = result.error || `${actionName} failed`;
      if (result.code) {
        throw new GraphQLError(message, { extensions: { code: 'BAD_USER_INPUT', ruleCode: result.code } });
      }
      throw new BadRequestException(message);
    }
  }

  /**
   * Общая логика выполнения мутации. Мутация — входная команда (DET-2):
   * тот же executeGameCommand исполняет её при реплее, а журнал GameAction
   * пишется в транзакции saveState вместе с состоянием.
   */
  private async executeMutation<T extends { gameId: string }>(
    dto: T,
    userId: string,
    actionName: GameCommandKind,
    eventType: string,
  ): Promise<GameMutationResult> {
    let mutationResult: GameMutationResult;
    try {
      mutationResult = await this.distributedLockService.withLockOptions(
        `game:${dto.gameId}`,
        async () => {
          try {
            // Загружаем состояние
            const state = await this.gameStateService.loadState(dto.gameId);

            // Команда: DTO как plain JSON и часы действия (ActionContext.now)
            const command = makeCommand(actionName, userId, dto, new Date());
            const result = await executeGameCommand(this.actionExecutor, command, state);

            if (!result.success) {
              const quietDebug =
                actionName === 'resolveCombat' &&
                Boolean(result.code && GameActionsResolver.VS_AI_QUIET_RESOLVE_CODES.has(result.code)) &&
                (await this.isVsAiGame(dto.gameId));
              this.handleActionResult(result, actionName, quietDebug);
            }

            // SEL-07: сохранить → дедлайн боя → разослать. Отказ saveState —
            // отказ команды; всё после коммита best-effort, иначе уже применённая
            // мутация вернулась бы клиенту errors[] и UE дал бы повторить ответ.
            // DET-2: строка журнала (eventsSince-часть — action и input, плюс
            // команда реплея) пишется в транзакции saveState; GAME_ENDED того же
            // seq добавит saveState.
            await commitDecision(
              {
                stateService: this.gameStateService,
                subscription: this.gameSubscriptionService,
                combatTimeout: this.combatTimeoutService,
                logger: this.logger,
              },
              {
                gameId: dto.gameId,
                state: result.gameState!,
                eventType,
                journal: [{
                  type: journalActionType(eventType),
                  playerId: userId,
                  payload: { action: actionName, input: command.input },
                  command,
                }],
              },
            );

            // Фильтруем приватные данные
            const filteredState = this.gameStateService.filterPrivateData(result.gameState!, userId);

            this.logger.debug(`${actionName} succeeded for game ${dto.gameId} by user ${userId}`);

            return createMutationResult(filteredState);
          } catch (error) {
            if (
              error instanceof BadRequestException ||
              error instanceof ConflictException ||
              error instanceof GraphQLError
            ) {
              throw error;
            }
            this.logger.error(`Unexpected error in ${actionName}: ${error}`);
            throw new BadRequestException(`Unexpected error during ${actionName}`);
          }
        },
        { ttl: 10000, retryCount: 5, retryDelay: 120 },
      );
    } catch (error) {
      if (error instanceof LockAcquisitionError) {
        this.logger.warn(`${actionName} lock contention for game ${dto.gameId}: ${error.message}`);
        throw new GraphQLError('Игра обрабатывает другое действие — повторите запрос', {
          extensions: { code: 'CONFLICT', ruleCode: 'STATE_CHANGED' },
        });
      }
      throw error;
    }

    // VS_AI: после хода человека дать боту отыграть свои действия (fire-and-forget;
    // realtime-апдейты доходят через подписку). No-op для не-VS_AI и когда боту
    // нечего делать.
    void this.aiTurnService
      .maybeRunAiTurns(dto.gameId)
      .catch((e) => this.logger.warn(`AI turn error (${dto.gameId}): ${e}`));

    return mutationResult;
  }

  // ============================================
  // MANEUVER - Обязательный добор, затем выбор BOOST и движения
  // ============================================

  /**
   * Начать манёвр: добрать карту и зарезервировать одно действие.
   * Возвращённый pendingManeuver.id нужен для завершения после выбора движения.
   */
  @Mutation(() => GameMutationResult, { name: 'beginManeuver', description: 'Начать манёвр: добрать карту и потратить одно действие' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async beginManeuver(
    @Args('input') dto: BeginManeuverDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(dto, userId, 'beginManeuver', 'MANEUVER');
  }

  /** Завершить начатый манёвр; moves: [] оставляет всех бойцов на месте. */
  @Mutation(() => GameMutationResult, { name: 'maneuver', description: 'Завершить начатый манёвр: необязательные BOOST и перемещения без повторного добора' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async maneuver(
    @Args('input') dto: ManeuverDto,
    @Context() context: any,
    @CurrentUser() user: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'maneuver',
      'MANEUVER',
    );
  }

  /** TURN_END belongs to the ending player until the exact excess is discarded. */
  @Mutation(() => GameMutationResult, { name: 'discardToLimit', description: 'Выбрать лишние карты для сброса в конце хода' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async discardToLimit(
    @Args('input') dto: DiscardToLimitDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(dto, userId, 'discardToLimit', 'CARD_DISCARDED');
  }

  // ============================================
  // MOVE FIGHTER - Простое перемещение
  // ============================================

  /**
   * Совместимый endpoint отклоняет перемещение, обходящее обязательный добор.
   * Движение выполняется при завершении начатого манёвра.
   */
  @Mutation(() => GameMutationResult, { name: 'moveFighter', description: 'Прямое перемещение без манёвра запрещено', deprecationReason: 'Используйте beginManeuver, затем maneuver' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async moveFighter(
    @Args('input') dto: MoveFighterDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'moveFighter',
      'FIGHTER_MOVED',
    );
  }

  // ============================================
  // ATTACK - Объявление атаки
  // ============================================

  /**
   * Объявить атаку на соседнего бойца с указанной картой
   * Доступно в любой action-фазе текущему игроку — атака может быть и первым
   * действием, и дважды за ход (экономика «2 действия за ход»)
   * После атаки запускается 30-секундный таймер auto-resolve
   */
  @Mutation(() => GameMutationResult, { name: 'attack', description: 'Объявить атаку на соседнего бойца (тратит 1 действие)' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 20, ttl: 60000 } })
  async attack(
    @Args('input') dto: AttackDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'attack',
      'ATTACK_INITIATED',
    );
  }

  // ============================================
  // PLAY DEFENSE - Игра защиты
  // ============================================

  /**
   * Сыграть карту защиты в ответ на атаку
   * Доступно только защищающемуся игроку в фазе COMBAT
   * Отменяет auto-resolve таймер
   */
  @Mutation(() => GameMutationResult, { name: 'playDefense', description: 'Сыграть карту защиты в ответ на атаку' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, DefensePlayGuard)
  @Throttle({ default: { limit: 20, ttl: 60000 } })
  async playDefense(
    @Args('input') dto: PlayDefenseDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'playDefense',
      'DEFENSE_PLAYED',
    );
  }

  // ============================================
  // PLAY SCHEME - Розыгрыш scheme-карты
  // ============================================

  /**
   * Разыграть scheme-карту из руки текущего игрока
   * Доступно в любой action-фазе текущему игроку (экономика «2 действия за ход»)
   * Авто-эффекты применяются best-effort, карта всегда уходит в сброс
   */
  @Mutation(() => GameMutationResult, { name: 'playScheme', description: 'Разыграть scheme-карту из руки (тратит 1 действие)' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 20, ttl: 60000 } })
  async playScheme(
    @Args('input') dto: PlaySchemeDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'playScheme',
      'CARD_PLAYED',
    );
  }

  /**
   * Резолв отложенного эффекта карты (C2): выбор бойца/клетки для
   * MOVE/PLACE из metadata.pendingEffects. Действие не тратится.
   */
  @Mutation(() => GameMutationResult, {
    name: 'resolvePendingEffect',
    description: 'Выбор бойца/клетки для отложенного эффекта карты (MOVE/PLACE)',
  })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async resolvePendingEffect(
    @Args('input') dto: ResolvePendingEffectDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'resolvePendingEffect',
      'CARD_PLAYED',
    );
  }

  /**
   * GD-018 (ACC-008): отказ от OPTIONAL-выбора («You may …»). Только голова
   * очереди, только владелец, только optional — mandatory отклонить нельзя.
   */
  @Mutation(() => GameMutationResult, {
    name: 'declinePendingEffect',
    description: 'Отказаться от optional-выбора (только «You may …», только голова очереди)',
  })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async declinePendingEffect(
    @Args('input') dto: DeclinePendingEffectDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'declinePendingEffect',
      'CARD_PLAYED',
    );
  }

  // ============================================
  // RESOLVE COMBAT - Разрешение боя
  // ============================================

  /**
   * Разрешить бой и нанести урон
   * Доступно в фазах COMBAT и COMBAT_RESOLVE участникам боя
   * Отменяет auto-resolve таймер
   */
  @Mutation(() => GameMutationResult, { name: 'resolveCombat', description: 'Разрешить бой и нанести урон' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, CombatResolveGuard)
  @Throttle({ default: { limit: 20, ttl: 60000 } })
  async resolveCombat(
    @Args('input') dto: ResolveCombatDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'resolveCombat',
      'COMBAT_RESOLVED',
    );
  }

  // ============================================
  // END TURN - Конец хода
  // ============================================

  /**
   * Завершить текущий ход и передать управление следующему игроку
   * Доступно в фазах ACTION_MANEUVER и ACTION_ATTACK только текущему игроку
   * (можно завершить ход после манёвра, не объявляя атаку)
   */
  @Mutation(() => GameMutationResult, { name: 'endTurn', description: 'Завершить текущий ход' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async endTurn(
    @Args('input') dto: EndTurnDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'endTurn',
      'TURN_ENDED',
    );
  }

  // ============================================
  // PASS - Сброс карты + дополнительное действие
  // ============================================

  /**
   * Сбросить верхнюю карту колоды и выполнить дополнительное действие
   * Доступно в фазах ACTION_MANEUVER и ACTION_ATTACK только текущему игроку
   */
  @Mutation(() => GameMutationResult, { name: 'pass', description: 'Свободный пропуск действия запрещён правилами', deprecationReason: 'Выполните maneuver, attack или playScheme' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 20, ttl: 60000 } })
  async pass(@Args('input') dto: PassDto, @Context() context: any): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'pass',
      'CARD_PLAYED',
    );
  }

  // ============================================
  // TOGGLE DOOR - Открыть/закрыть дверь
  // ============================================

  /**
   * Открыть или закрыть дверь на указанной клетке
   * Доступно в фазах ACTION_MANEUVER и ACTION_ATTACK только текущему игроку
   * Специальная способность героя (например, Bjorn)
   */
  @Mutation(() => GameMutationResult, { name: 'toggleDoor', description: 'Открыть или закрыть дверь' })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async toggleDoor(
    @Args('input') dto: ToggleDoorDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'toggleDoor',
      'DOOR_TOGGLED',
    );
  }

  // ============================================
  // SET STANCE - Сменить стойку героя (STANCE)
  // ============================================

  /**
   * Сменить стойку героя (Alice big/small, Muhammad Ali float/sting и т.п.).
   * Доступно в action-фазах текущему игроку (выбор при размещении / начале хода
   * / «Change size»-карты). НЕ тратит действие (выбор стойки бесплатен).
   */
  @Mutation(() => GameMutationResult, {
    name: 'setStance',
    description: 'Сменить стойку героя (STANCE: Alice big/small, Muhammad Ali float/sting)',
  })
  @UseGuards(GqlAuthGuard, GqlThrottlerGuard, GameInProgressGuard, GamePlayerGuard, ActionPhaseGuard)
  @Throttle({ default: { limit: 30, ttl: 60000 } })
  async setStance(
    @Args('input') dto: SetStanceDto,
    @Context() context: any,
  ): Promise<GameMutationResult> {
    const userId = getUserId(context);
    return this.executeMutation(
      dto,
      userId,
      'setStance',
      'SPECIAL_ABILITY',
    );
  }
}
