/**
 * Gameplay Mutations DTOs
 *
 * DTOs для игровых мутаций в Unmatched
 */

import { Field, InputType, ObjectType, Int, registerEnumType } from '@nestjs/graphql';
import {
  IsNotEmpty,
  IsString,
  IsInt,
  IsArray,
  ArrayNotEmpty,
  ArrayUnique,
  ValidateNested,
  Min,
  Max,
  IsOptional,
} from 'class-validator';
import { Type } from 'class-transformer';
import { GamePhase } from './create-game.dto';
import { MAX_GRID_SIZE } from '../../game-engine/models';

/**
 * Типы игровых событий для подписок
 */
export enum GameEventType {
  ATTACK_INITIATED = 'ATTACK_INITIATED',
  DEFENSE_PLAYED = 'DEFENSE_PLAYED',
  COMBAT_RESOLVED = 'COMBAT_RESOLVED',
  TURN_CHANGED = 'TURN_CHANGED',
  PLAYER_JOINED = 'PLAYER_JOINED',
  PLAYER_LEFT = 'PLAYER_LEFT',
  GAME_ENDED = 'GAME_ENDED',
  FIGHTER_MOVED = 'FIGHTER_MOVED',
  DOOR_TOGGLED = 'DOOR_TOGGLED',
  MANEUVER = 'MANEUVER',
  TURN_ENDED = 'TURN_ENDED',
  CARD_PLAYED = 'CARD_PLAYED',
  // Покрытие Prisma-enum GameActionType для eventsSince (журнал GameAction)
  GAME_CREATED = 'GAME_CREATED',
  GAME_JOINED = 'GAME_JOINED',
  GAME_STARTED = 'GAME_STARTED',
  GAME_ABORTED = 'GAME_ABORTED',
  TURN_STARTED = 'TURN_STARTED',
  PASSED = 'PASSED',
  CARD_DISCARDED = 'CARD_DISCARDED',
  PLACED = 'PLACED',
  EFFECT_APPLIED = 'EFFECT_APPLIED',
  SPECIAL_ABILITY = 'SPECIAL_ABILITY',
}

registerEnumType(GameEventType, {
  name: 'GameEventType',
  description: 'Типы игровых событий',
});

// ============================================
// Input DTOs
// ============================================

/**
 * Позиция на доске
 */
@InputType()
export class PositionInput {
  @Field(() => Int)
  @IsInt()
  @Min(0)
  @Max(MAX_GRID_SIZE - 1)
  x: number;

  @Field(() => Int)
  @IsInt()
  @Min(0)
  @Max(MAX_GRID_SIZE - 1)
  y: number;
}

/**
 * DTO для манёвра (перемещение + розыгрыш карты)
 */
/** Ход одного бойца внутри манёвра (C3: манёвр двигает всех своих бойцов) */
@InputType()
export class ManeuverMoveInput {
  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  fighterId: string;

  @Field(() => [PositionInput])
  @IsArray()
  @ValidateNested({ each: true })
  @Type(() => PositionInput)
  path: PositionInput[];
}

@InputType()
export class BeginManeuverDto {
  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  gameId: string;

  /** Prevent a retried begin request from drawing again after completion. */
  @Field(() => Int)
  @IsInt()
  @Min(0)
  expectedSequenceNumber: number;
}

@InputType()
export class ManeuverDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;

  /** Identity returned by beginManeuver; completes that already-drawn action. */
  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  maneuverId: string;

  /** @deprecated Legacy-одиночный режим: используй moves[] */
  @Field(() => String, { nullable: true })
  @IsOptional()
  @IsString()
  fighterId?: string;

  /** Ходы НЕСКОЛЬКИХ бойцов одним манёвром (правила Unmatched: манёвр =
   *  добор 1 + движение всех своих бойцов; BOOST добавляется каждому).
   *  Если не задано — legacy fighterId+path. */
  @Field(() => [ManeuverMoveInput], { nullable: true })
  @IsOptional()
  @IsArray()
  @ValidateNested({ each: true })
  @Type(() => ManeuverMoveInput)
  moves?: ManeuverMoveInput[];

  /** @deprecated Legacy: без boostCardId трактуется как boost-карта.
   *  Манёвр без карты = чистые «добор 1 + движение» (правила Unmatched). */
  @Field(() => String, { nullable: true })
  @IsOptional()
  @IsString()
  cardId?: string;

  /** Сброс карты из руки → +boostValue к очкам движения этого манёвра */
  @Field(() => String, { nullable: true })
  @IsOptional()
  @IsString()
  boostCardId?: string;

  /** @deprecated Legacy-одиночный режим: используй moves[] */
  @Field(() => [PositionInput], { nullable: true })
  @IsOptional()
  @IsArray()
  @ValidateNested({ each: true })
  @Type(() => PositionInput)
  path?: PositionInput[];
}

@InputType()
export class DiscardToLimitDto {
  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  gameId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  pendingId: string;

  /** Exact card instance IDs, never catalog card IDs. */
  @Field(() => [String])
  @IsArray()
  @ArrayNotEmpty()
  @ArrayUnique()
  @IsString({ each: true })
  @IsNotEmpty({ each: true })
  cardIds: string[];
}

/**
 * DTO для простого перемещения бойца
 */
@InputType()
export class MoveFighterDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  fighterId: string;

  @Field(() => Int)
  @IsInt()
  @Min(0)
  @Max(19)
  x: number;

  @Field(() => Int)
  @IsInt()
  @Min(0)
  @Max(19)
  y: number;
}

/**
 * DTO для атаки
 */
@InputType()
export class AttackDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  attackerId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  cardId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  targetId: string;

  /** Ability-BOOST атаки (GD-017, Arthur): ВТОРАЯ карта face-down поверх
   *  атакующей, коммитится при объявлении как напечатано (R-15). Разрешено
   *  ТОЛЬКО если ability атакующего героя даёт allowsAttackBoost (King Arthur
   *  — никогда Merlin). BOOST-эффект самой карты («You may BOOST this
   *  attack», Second Shot) сюда НЕ подаётся: выбор карты происходит после
   *  reveal через BOOST_CHOICE pending (rulebook p.12-13). */
  @Field(() => String, { nullable: true })
  @IsOptional()
  @IsString()
  abilityBoostCardId?: string;
}

/**
 * DTO для игры защиты
 * userId извлекается из JWT (GqlAuthGuard)
 */
@InputType()
export class PlayDefenseDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  cardId: string;
}

/**
 * DTO для розыгрыша scheme-карты из руки (тратит 1 действие)
 * userId извлекается из JWT (GqlAuthGuard)
 */
@InputType()
export class PlaySchemeDto {
  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  gameId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  cardId: string;
}

/**
 * DTO резолва отложенного эффекта (C2/v3):
 * - MOVE/PLACE: игрок выбирает бойца (fighterId) и клетку (x, y);
 * - CHOOSE_ONE: игрок выбирает вариант (optionIndex), fighter/клетка не нужны;
 * - DISCARD_CARDS: игрок выбирает карты своей руки (cardIds).
 * Поля fighterId/x/y/optionIndex/cardIds optional — обязательность проверяется по типу pending.
 */
@InputType()
export class ResolvePendingEffectDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  effectId: string;

  @Field(() => String, { nullable: true })
  @IsOptional()
  @IsString()
  fighterId?: string;

  @Field(() => Int, { nullable: true })
  @IsOptional()
  @IsInt()
  @Min(0)
  x?: number;

  @Field(() => Int, { nullable: true })
  @IsOptional()
  @IsInt()
  @Min(0)
  y?: number;

  /** CHOOSE_ONE: индекс выбранной опции (из pending.options) */
  @Field(() => Int, { nullable: true })
  @IsOptional()
  @IsInt()
  @Min(0)
  optionIndex?: number;

  /** DISCARD_CARDS: instance id карт из руки владельца выбора (ровно value шт.) */
  @Field(() => [String], { nullable: true })
  @IsOptional()
  @IsArray()
  @IsString({ each: true })
  cardIds?: string[];

  /**
   * SEL-01: seq состояния, на котором показан выбор. Ответ на другом seq
   * отклоняется STATE_CHANGED (устаревший вопрос). Необязателен для старых
   * клиентов, как у BeginManeuverDto.
   */
  @Field(() => Int, { nullable: true })
  @IsOptional()
  @IsInt()
  @Min(0)
  expectedSequenceNumber?: number;
}

/**
 * DTO для отказа от OPTIONAL-выбора (GD-018, ACC-008).
 * Разрешён только голове очереди, владельцу, только optional-выборы.
 */
@InputType()
export class DeclinePendingEffectDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;

  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  effectId: string;

  /** SEL-01: как в ResolvePendingEffectDto — отказ на другом seq отклоняется STATE_CHANGED. */
  @Field(() => Int, { nullable: true })
  @IsOptional()
  @IsInt()
  @Min(0)
  expectedSequenceNumber?: number;
}

/**
 * DTO для разрешения боя
 */
@InputType()
export class ResolveCombatDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;

  /**
   * BUG-LIVE-02: optional client-known sequenceNumber when resolveCombat was requested.
   * Allows the server to distinguish a concurrent VS_AI already-resolved combat race
   * (COMBAT_ALREADY_RESOLVED) from an illegal out-of-combat call.
   */
  @Field(() => Int, { nullable: true })
  @IsOptional()
  @IsInt()
  @Min(0)
  expectedSequenceNumber?: number;
}

/**
 * DTO для конца хода
 */
@InputType()
export class EndTurnDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;
}

/**
 * DTO для пасса (сброс карты + дополнительное действие)
 */
@InputType()
export class PassDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;
}

/**
 * DTO для переключения двери
 */
@InputType()
export class ToggleDoorDto {
  @Field(() => String)
  @IsNotEmpty()
  gameId: string;

  @Field(() => Int)
  @IsInt()
  @Min(0)
  @Max(19)
  x: number;

  @Field(() => Int)
  @IsInt()
  @Min(0)
  @Max(19)
  y: number;

  /** Optional Heorot doorway id (e.g. 'door-west', 'door-north', 'door-south', 'door-east'). */
  @Field(() => String, { nullable: true })
  @IsOptional()
  @IsString()
  doorwayId?: string;

  /** Optional Heorot closed doorway id to relocate a portable door token from when pool is empty. */
  @Field(() => String, { nullable: true })
  @IsOptional()
  @IsString()
  relocateFromDoorwayId?: string;
}

/**
 * DTO для смены стойки героя (STANCE-подсистема).
 * userId извлекается из JWT (GqlAuthGuard). НЕ тратит действие (выбор стойки
 * бесплатен: размещение / начало хода / «Change size»-карты).
 */
@InputType()
export class SetStanceDto {
  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  gameId: string;

  /** id целевой стойки (из AbilityConfig.stances, напр. 'big'/'small'/'float'/'sting') */
  @Field(() => String)
  @IsNotEmpty()
  @IsString()
  stanceId: string;
}

// ============================================
// Output DTOs
// ============================================

/**
 * Одна стойка героя для клиента (STANCE-подсистема).
 *
 * Статичный per-hero справочник опций стоек, читаемый напрямую из
 * ABILITY_CONFIGS (game-engine). Возвращается query `heroStances(heroSlug)`.
 * Для героев без стоек query вернёт пустой массив (HUD ничего не рендерит).
 */
@ObjectType()
export class StanceOptionDto {
  /** id стойки (из AbilityConfig.stances, напр. 'big'/'small'/'float'/'sting') */
  @Field(() => String)
  id: string;

  /** Человекочитаемая метка для кнопки в HUD (напр. 'Big', 'Float Like a Butterfly') */
  @Field(() => String)
  label: string;

  /** Стойка по умолчанию при размещении (если ни одна не помечена — первая опция) */
  @Field(() => Boolean)
  isDefault: boolean;
}

/**
 * Типы событий для turn changed
 */
@ObjectType()
export class TurnState {
  @Field(() => String)
  playerId: string;

  @Field(() => Int)
  turnCount: number;

  @Field(() => GamePhase)
  phase: GamePhase;
}

/**
 * Игровое событие для подписок
 */
@ObjectType()
export class GameEvent {
  @Field(() => GameEventType)
  type: GameEventType;

  @Field(() => String)
  gameId: string;

  @Field(() => Int)
  sequenceNumber: number;

  @Field(() => Date)
  timestamp: Date;

  @Field(() => String, { nullable: true })
  payload: string | null;
}

/**
 * Состояние боя
 */
@ObjectType()
export class CombatState {
  @Field(() => String)
  attackerId: string;

  @Field(() => String)
  targetId: string;

  @Field(() => String, { nullable: true })
  attackCardId: string | null;

  @Field(() => String, { nullable: true })
  defenseCardId: string | null;

  @Field(() => Date)
  timeoutAt: Date;
}

/**
 * Результат мутации с метаданными для оптимизации клиента
 */
@ObjectType()
export class GameMutationResult {
  @Field(() => String, { nullable: true })
  state: string | null;

  @Field(() => Int)
  sequenceNumber: number;

  @Field(() => Date)
  timestamp: Date;

  @Field(() => GamePhase)
  phase: GamePhase;

  @Field(() => String, { nullable: true })
  currentTurnPlayerId: string | null;

  @Field(() => Int)
  turnCount: number;
}

/**
 * GameState для GraphQL (упрощённая версия)
 */
@ObjectType()
export class GameState {
  @Field(() => String)
  gameId: string;

  @Field(() => Int)
  sequenceNumber: number;

  @Field(() => GamePhase)
  phase: GamePhase;

  @Field(() => Int)
  turnCount: number;

  @Field(() => String)
  currentTurnPlayerId: string;

  @Field(() => String, { nullable: true })
  players: string | null;

  @Field(() => String, { nullable: true })
  fighters: string | null;

  @Field(() => String, { nullable: true })
  handZones: string | null;

  /** S05: reveal-личины committed-карт боя — discardPiles (JSON), per-player отфильтрован */
  @Field(() => String, { nullable: true })
  discardPiles: string | null;

  @Field(() => String, { nullable: true })
  boardState: string | null;

  @Field(() => String, { nullable: true })
  metadata: string | null;
}

/**
 * GameStatePlayer для GraphQL
 */
@ObjectType()
export class GameStatePlayer {
  @Field(() => String)
  userId: string;

  @Field(() => String)
  heroId: string;

  @Field(() => Int)
  health: number;

  @Field(() => Int)
  maxHealth: number;

  @Field(() => [String])
  fighterIds: string[];

  @Field()
  isAlive: boolean;
}

/**
 * Fighter для GraphQL
 */
@ObjectType()
export class Fighter {
  @Field(() => String)
  id: string;

  @Field(() => String)
  ownerId: string;

  @Field(() => String)
  heroId: string;

  @Field(() => String)
  name: string;

  @Field(() => String)
  type: string;

  @Field(() => Int)
  health: number;

  @Field(() => Int)
  maxHealth: number;

  @Field(() => String, { nullable: true })
  position: string | null;

  @Field(() => [String], { nullable: true })
  effects: string[] | null;

  @Field()
  hasSidekick: boolean;
}

/**
 * HandZone для GraphQL
 */
@ObjectType()
export class HandZone {
  @Field(() => String, { nullable: true })
  cards: string | null;

  @Field(() => Int)
  maxSize: number;
}

/**
 * EventsSinceResponse для catch-up пропущенных событий при реконнекте
 */
@ObjectType()
export class EventsSinceResponse {
  @Field(() => String)
  gameId!: string;

  @Field(() => [GameEvent])
  events!: GameEvent[];

  @Field(() => Int)
  lastSequence!: number;

  @Field()
  hasMore!: boolean;
}
