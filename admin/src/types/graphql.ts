/**
 * Canonical strongly-typed GraphQL schema & DTO definitions for the Unmatched Admin Panel.
 *
 * Synced against backend GraphQL DTOs:
 *   - backend/src/admin/dto/admin.dto.ts
 *   - backend/src/auth/dto/auth-response.dto.ts
 *   - backend/src/games/models/game.model.ts
 *   - backend/src/games/models/game-player.model.ts
 *   - backend/src/games/dto/gameplay.dto.ts
 *   - backend/src/game-engine/models/{game-state,fighter,card,board}.model.ts
 *
 * Verify alignment with: `npm run typecheck:graphql`
 */

import type { BaseRecord } from '@refinedev/core';

// ============================================================================
// Scalar & Enum Unions
// ============================================================================

export type IsoDateString = string;

export type UserRole = 'USER' | 'ADMIN' | 'MODERATOR';

export type SortOrder = 'asc' | 'desc';

export type FighterCategory = 'HERO' | 'SIDEKICK' | 'VILLAIN';

export type EngineFighterType = 'HERO' | 'MINION' | 'HUGE';

export type CardType = 'ATTACK' | 'DEFENSE' | 'VERSATILE' | 'SCHEME' | 'UNIVERSAL' | 'MANEUVER';

export type GameMode = 'ONE_V_ONE' | 'TWO_V_TWO' | 'FREE_FOR_ALL' | 'VS_AI';

export type GameStatus = 'PENDING' | 'LOBBY' | 'IN_PROGRESS' | 'PAUSED' | 'FINISHED' | 'ABORTED';

export type GamePhase =
  | 'SETUP'
  | 'TURN_START'
  | 'ACTION_MANEUVER'
  | 'ACTION_ATTACK'
  | 'COMBAT'
  | 'COMBAT_RESOLVE'
  | 'TURN_END'
  | 'GAME_OVER';

export type PendingEffectType =
  | 'MOVE'
  | 'PLACE'
  | 'CHOOSE_ONE'
  | 'TARGET_FIGHTER'
  | 'DISCARD_CARDS'
  | 'BOOST_CHOICE'
  | 'CHOOSE_SPACE'
  | 'DECK_TOP_PICK'
  | 'REVEALED_CARD_CHOICE';

// ============================================================================
// Admin Entity DTOs (backend/src/admin/dto/admin.dto.ts)
// ============================================================================

export interface AdminCardDto extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  cardType: string;
  subType?: string | null;
  attackValue?: number | null;
  defenseValue?: number | null;
  boostValue?: number | null;
  bannerName?: string | null;
  effects?: string | null;
  text?: string | null;
  textEn?: string | null;
  textRu?: string | null;
  effectAfter?: string | null;
  effectDuring?: string | null;
  effectBoost?: string | null;
  effectImmediately?: string | null;
  effectOngoing?: string | null;
  heroId: string;
  count: number;
  imageUrl?: string | null;
  imageUrlRu?: string | null;
  createdAt: IsoDateString;
  updatedAt?: IsoDateString;
}

export interface AdminHeroDto extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  health: number;
  fighterType: string;
  movement?: number | null;
  color?: string | null;
  ability?: string | null;
  deckCards?: string | null;
  properties?: string | null;
  hasTokens?: boolean | null;
  sidekicks?: string | null;
  additionalMinis?: string | null;
  imageUrl?: string | null;
  avatarUrl?: string | null;
  characterCardUrl?: string | null;
  miniModelUrl?: string | null;
  cards?: AdminCardDto[] | null;
  createdAt: IsoDateString;
  updatedAt?: IsoDateString;
}

export interface AdminBoardDto extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  width: number;
  height: number;
  cells?: string | null;
  features?: string | null;
  imageUrl?: string | null;
  imageUrlDark?: string | null;
  createdAt: IsoDateString;
  updatedAt?: IsoDateString;
}

// ============================================================================
// Admin Input DTOs (backend/src/admin/dto/admin.dto.ts)
// ============================================================================

export interface CreateHeroInput {
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  health: number;
  fighterType: string;
  movement?: number | null;
  color?: string | null;
  ability?: string | null;
  deckCards?: string | null;
  properties?: string | null;
  hasTokens?: boolean | null;
  sidekicks?: string | null;
  additionalMinis?: string | null;
  imageUrl?: string | null;
  avatarUrl?: string | null;
  characterCardUrl?: string | null;
  miniModelUrl?: string | null;
}

export interface UpdateHeroInput {
  name?: string | null;
  nameEn?: string | null;
  nameRu?: string | null;
  set?: string | null;
  health?: number | null;
  fighterType?: string | null;
  movement?: number | null;
  color?: string | null;
  ability?: string | null;
  deckCards?: string | null;
  properties?: string | null;
  hasTokens?: boolean | null;
  sidekicks?: string | null;
  additionalMinis?: string | null;
  imageUrl?: string | null;
  avatarUrl?: string | null;
  characterCardUrl?: string | null;
  miniModelUrl?: string | null;
}

export interface CreateCardInput {
  name: string;
  nameEn: string;
  nameRu: string;
  heroId: string;
  cardType: string;
  subType?: string | null;
  attackValue?: number | null;
  defenseValue?: number | null;
  boostValue?: number | null;
  bannerName?: string | null;
  effects?: string | null;
  text?: string | null;
  textEn?: string | null;
  textRu?: string | null;
  effectAfter?: string | null;
  effectDuring?: string | null;
  effectBoost?: string | null;
  effectImmediately?: string | null;
  effectOngoing?: string | null;
  count?: number | null;
  imageUrl?: string | null;
  imageUrlRu?: string | null;
}

export interface UpdateCardInput {
  heroId?: string | null;
  name?: string | null;
  nameEn?: string | null;
  nameRu?: string | null;
  cardType?: string | null;
  subType?: string | null;
  attackValue?: number | null;
  defenseValue?: number | null;
  boostValue?: number | null;
  bannerName?: string | null;
  effects?: string | null;
  text?: string | null;
  textEn?: string | null;
  textRu?: string | null;
  effectAfter?: string | null;
  effectDuring?: string | null;
  effectBoost?: string | null;
  effectImmediately?: string | null;
  effectOngoing?: string | null;
  count?: number | null;
  imageUrl?: string | null;
  imageUrlRu?: string | null;
}

export interface CreateBoardInput {
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  width: number;
  height: number;
  cells: string;
  features?: string | null;
  imageUrl?: string | null;
  imageUrlDark?: string | null;
}

export interface UpdateBoardInput {
  name?: string | null;
  nameEn?: string | null;
  nameRu?: string | null;
  set?: string | null;
  width?: number | null;
  height?: number | null;
  cells?: string | null;
  features?: string | null;
  imageUrl?: string | null;
  imageUrlDark?: string | null;
}

export interface UpdateUserInput {
  username?: string | null;
  avatar?: string | null;
  email?: string | null;
  role?: UserRole | string | null;
}

export interface CleanupGamesInput {
  finishedOlderThanDays?: number | null;
  abortStuckInProgress?: boolean | null;
  stuckMinutes?: number | null;
}

// ============================================================================
// Stats, Import, Users, Games, Audit Logs, Matchmaking DTOs
// ============================================================================

export interface AdminStatsDto {
  totalUsers: number;
  totalHeroes: number;
  totalCards: number;
  totalBoards: number;
  totalGames: number;
}

export interface ImportResultDto {
  success: boolean;
  heroesCreated: number;
  heroesUpdated: number;
  errors: string;
}

export interface UserStatsDto {
  gamesPlayed?: number | null;
  gamesWon?: number | null;
  currentElo?: number | null;
}

export interface UserDto extends BaseRecord {
  id: string;
  username: string;
  email: string;
  avatar?: string | null;
  role: string;
  createdAt: IsoDateString;
  updatedAt?: IsoDateString;
  deletedAt?: IsoDateString | null;
  emailVerified?: IsoDateString | boolean | null;
  stats?: UserStatsDto | null;
}

export type AdminUserDto = UserDto;

export interface UserListItemDto extends BaseRecord {
  id: string;
  username: string;
  email: string;
  avatar?: string | null;
  role: string;
  createdAt: IsoDateString;
  updatedAt?: IsoDateString;
  deletedAt?: IsoDateString | null;
  emailVerified?: IsoDateString | boolean | null;
  stats?: UserStatsDto | null;
}

export interface PaginatedUsersDto {
  users: UserListItemDto[];
  total: number;
  page?: number;
  limit?: number;
  totalPages?: number;
}

export interface CardListItemDto extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  cardType: string;
  subType?: string | null;
  attackValue?: number | null;
  defenseValue?: number | null;
  boostValue?: number | null;
  bannerName?: string | null;
  count: number;
  heroId?: string;
  imageUrl?: string | null;
  imageUrlRu?: string | null;
  createdAt?: IsoDateString;
}

export interface CardsPaginatedDto {
  items: CardListItemDto[];
  total: number;
  page?: number;
  limit?: number;
  totalPages?: number;
}

export interface HeroListItemDto extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  health: number;
  fighterType: string;
  ability?: string | null;
  imageUrl?: string | null;
  avatarUrl?: string | null;
  createdAt: IsoDateString;
}

export interface HeroesPaginatedDto {
  items: HeroListItemDto[];
  total: number;
  page?: number;
  limit?: number;
  totalPages?: number;
}

export interface BoardListItemDto extends BaseRecord {
  id: string;
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  width: number;
  height: number;
  imageUrl?: string | null;
  imageUrlDark?: string | null;
  createdAt: IsoDateString;
}

export interface BoardsPaginatedDto {
  items: BoardListItemDto[];
  total: number;
  page?: number;
  limit?: number;
  totalPages?: number;
}

export interface GamePlayerInfoDto {
  id?: string;
  playerId?: string;
  heroId?: string | null;
  status?: string;
  username?: string | null;
  avatar?: string | null;
}

export interface GameListItemDto extends BaseRecord {
  id: string;
  code?: string | null;
  mode: string;
  status: string;
  createdAt: IsoDateString;
  boardId?: string | null;
  boardName?: string | null;
  gamePlayers: GamePlayerInfoDto[];
}

export interface AdminGameDto extends BaseRecord {
  id: string;
  code?: string | null;
  mode: string;
  status: string;
  createdAt: IsoDateString;
  startedAt?: IsoDateString | null;
  finishedAt?: IsoDateString | null;
  boardId: string;
  boardName?: string | null;
  gamePlayers: GamePlayerInfoDto[];
}

export interface GamesPaginatedDto {
  items: GameListItemDto[];
  total: number;
  page?: number;
  limit?: number;
  totalPages?: number;
}

export interface CleanupGamesResultDto {
  deleted: number;
  aborted: number;
}

export interface AuditLogDto extends BaseRecord {
  id: string;
  action: string;
  userId?: string | null;
  ipAddress?: string | null;
  userAgent?: string | null;
  success: boolean;
  errorMessage?: string | null;
  timestamp: IsoDateString;
  metadata?: string | Record<string, unknown> | null;
}

export interface AuditLogsPaginatedDto {
  items: AuditLogDto[];
  total: number;
}

export interface QueuePlayerDto extends BaseRecord {
  id: string;
  userId: string;
  username: string;
  avatar?: string | null;
  mode: string;
  elo: number;
  joinedAt: IsoDateString;
  position: number;
}

export interface MatchmakingQueueDto {
  items: QueuePlayerDto[];
  total: number;
  activeQueues: number;
}

export type MatchmakingQueue = MatchmakingQueueDto;

// Backward-compatible aliases previously exported from providers/dataProvider.ts
export type AdminHeroListItem = HeroListItemDto;
export type AdminHeroDetail = AdminHeroDto;
export type AdminCardListItem = CardListItemDto;
export type AdminBoardListItem = BoardListItemDto;
export type AdminBoardDetail = AdminBoardDto;
export type AdminUserListItem = UserListItemDto;
export type AdminGameListItem = GameListItemDto;
export type MatchmakingQueueItem = QueuePlayerDto;
export type AuditLogItem = AuditLogDto;

// ============================================================================
// Parsed JSON Sub-Structures for Hero Detail Views
// ============================================================================

export interface HeroAbilityJson {
  name?: string;
  type?: string;
  timing?: string;
  description?: string;
  text?: string;
  effect?: string;
  [key: string]: unknown;
}

export interface HeroSidekickJson {
  name?: string;
  health?: number | null;
  movement?: number | null;
  attackType?: string;
  count?: number | null;
  avatarUrl?: string;
}

export interface HeroAdditionalMiniJson {
  imageUrl?: string;
  modelUrl?: string;
}

// ============================================================================
// Auth DTOs (backend/src/auth/dto/auth-response.dto.ts)
// ============================================================================

export interface AuthUserResponse {
  id: string;
  email: string;
  username: string;
  avatar?: string | null;
  role?: string;
  createdAt?: IsoDateString;
  emailVerified?: IsoDateString | null;
}

export interface AuthResponseDto {
  accessToken: string;
  refreshToken?: string;
  user: AuthUserResponse;
}

export interface TokensPair {
  accessToken: string;
  refreshToken: string;
}

// ============================================================================
// Live Gameplay & Game-Engine DTOs
// ============================================================================

export interface GamePlayerResponse {
  id: string;
  userId: string;
  username: string;
  avatar?: string | null;
  heroId?: string | null;
  isReady: boolean;
  hasPassed?: boolean;
  seatOrder: number;
}

export interface GameResponse {
  id: string;
  code: string | null;
  status: string;
  mode: string;
  hostId: string;
  boardId: string;
  phase: string | null;
  currentTurn: number | null;
  players: GamePlayerResponse[];
}

export interface GameStateResponse {
  id?: string;
  gameId?: string;
  state: string;
  sequenceNumber: number;
  currentTurnPlayerId: string | null;
  phase: string;
  turnCount: number;
  updatedAt?: IsoDateString;
}

export interface GameMutationResult {
  state: string;
  sequenceNumber: number;
  timestamp: IsoDateString;
  phase: string;
  currentTurnPlayerId: string | null;
  turnCount: number;
}

export interface Position {
  x: number;
  y: number;
}

export interface FighterEffect {
  type: string;
  value?: number;
  duration?: 'permanent' | 'turn' | 'round' | 'combat';
  expiresAt?: number;
  source?: string;
}

export interface FighterState {
  id: string;
  ownerId: string;
  heroId: string;
  name: string;
  type: EngineFighterType | string;
  health: number;
  maxHealth: number;
  position: Position | string;
  effects?: Array<FighterEffect | string>;
  hasSidekick?: boolean;
  sidekickIds?: string[];
  isDefeated?: boolean;
  movement?: number;
  attackType?: 'melee' | 'ranged' | string;
  heroSlug?: string;
}

export interface GameCard {
  id: string;
  cardId?: string;
  name?: string;
  nameEn?: string;
  nameRu?: string;
  cardType?: CardType | string;
  type?: string;
  attackValue?: number | null;
  defenseValue?: number | null;
  boostValue?: number | null;
  text?: string | null;
  textRu?: string | null;
  bannerName?: string | null;
  isVisible?: boolean;
}

export interface HandZoneState {
  cards: GameCard[] | string;
  maxSize?: number;
}

export interface DeckState {
  cards?: GameCard[];
  drawPile?: GameCard[];
  topCard?: GameCard;
}

export interface BoardCell {
  type: string;
  x: number;
  y: number;
  zone?: string;
  zones?: string[];
  isOpen?: boolean;
  isHighGround?: boolean;
  links?: Position[];
  layout?: Position;
  start?: number;
  spaceId?: string;
}

export interface BoardState {
  width: number;
  height: number;
  cells: BoardCell[][];
  doors: Record<string, boolean>;
  fog: Record<string, boolean>;
  tokens: Record<string, unknown>;
}

export interface CombatInfo {
  attackerId: string;
  defenderId: string;
  targetFighterId?: string;
  attackerCardId: string;
  defenderCardId?: string;
  attackValue?: number | null;
  boostValue?: number | null;
  cardBoostCardId?: string;
  abilityBoostCardId?: string;
  defenseValue?: number | null;
  predictedAttackValue?: number;
  defenseFaceUp?: boolean;
  startedAt?: IsoDateString;
  timeoutAt?: IsoDateString;
}

export interface PendingManeuverState {
  id: string;
  playerId: string;
}

export interface PendingHandDiscardState {
  id: string;
  playerId: string;
  count: number;
}

export interface PendingEffectOption {
  index: number;
  label: string;
}

export interface PendingEffect {
  id: string;
  type: PendingEffectType | string;
  playerId?: string;
  value?: number;
  fighterName?: string;
  targetsOpponent?: boolean;
  targetFighterIds?: string[];
  fighterIds?: string[];
  zoneFighterName?: string;
  zoneFighterId?: string;
  revealedCards?: GameCard[];
  revealedCount?: number;
  mode?: 'PICK' | 'ORDER' | 'NUMBER' | string;
  text?: string;
  options?: PendingEffectOption[];
  chooseCount?: number;
  optional?: boolean;
}

export interface GameStateMetadata {
  pendingManeuver?: PendingManeuverState;
  pendingHandDiscard?: PendingHandDiscardState;
  combatInfo?: CombatInfo;
  actionsRemaining?: number;
  actionsTakenThisTurn?: number;
  pendingEffects?: PendingEffect[];
  heroStances?: Record<string, string>;
  winnerId?: string;
  passCount?: number;
  firstPlayerId?: string;
  version?: number;
  lastActionAt?: IsoDateString;
  lastActionBy?: string;
}

export interface GameStatePlayer {
  userId: string;
  heroId: string;
  health: number;
  maxHealth: number;
  fighterIds: string[];
  isAlive: boolean;
}

export interface GameState {
  gameId: string;
  sequenceNumber: number;
  phase: GamePhase | string;
  turnCount: number;
  currentTurnPlayerId: string;
  players: GameStatePlayer[];
  fighters: FighterState[];
  decks?: Record<string, DeckState>;
  discardPiles?: Record<string, GameCard[]>;
  handZones?: Record<string, HandZoneState>;
  boardState?: BoardState;
  metadata?: GameStateMetadata;
}

// ============================================================================
// Common GraphQL Operation Envelopes & Variable Contracts
// ============================================================================

export interface ListQueryVariables {
  page?: number;
  limit?: number;
  search?: string;
  sortBy?: string;
  sortOrder?: SortOrder;
}

export interface IdVariables {
  id: string;
}

export interface CreateVariables<TInput> {
  input: TInput;
}

export interface UpdateVariables<TInput> {
  id: string;
  input: TInput;
}

export interface GetHeroesListQuery {
  heroList: HeroesPaginatedDto;
}

export interface GetHeroQuery {
  adminHero: AdminHeroDto;
}

export interface CreateHeroMutation {
  createHero: AdminHeroDto;
}

export interface UpdateHeroMutation {
  updateHero: AdminHeroDto;
}

export interface DeleteHeroMutation {
  deleteHero: boolean;
}

export interface GetCardsListQuery {
  cardList: CardsPaginatedDto;
}

export interface GetCardQuery {
  adminCard: AdminCardDto;
}

export interface CreateCardMutation {
  createCard: AdminCardDto;
}

export interface UpdateCardMutation {
  updateCard: AdminCardDto;
}

export interface DeleteCardMutation {
  deleteCard: boolean;
}

export interface GetBoardsListQuery {
  boardList: BoardsPaginatedDto;
}

export interface GetBoardQuery {
  adminBoard: AdminBoardDto;
}

export interface CreateBoardMutation {
  createBoard: AdminBoardDto;
}

export interface UpdateBoardMutation {
  updateBoard: AdminBoardDto;
}

export interface DeleteBoardMutation {
  deleteBoard: boolean;
}

export interface GetUsersListQuery {
  userList: PaginatedUsersDto;
}

export interface GetUserQuery {
  adminUser: AdminUserDto;
}

export interface UpdateUserMutation {
  updateUser: AdminUserDto;
}

export interface BanUserMutation {
  banUser: boolean;
}

export interface UnbanUserMutation {
  unbanUser: boolean;
}

export interface GetGamesListQuery {
  gameList: GamesPaginatedDto;
}

export interface GetGameQuery {
  adminGame: AdminGameDto;
}

export interface CleanupGamesMutation {
  cleanupGames: CleanupGamesResultDto;
}

export interface GetAuditLogsQuery {
  auditLogs: AuditLogsPaginatedDto;
}

export interface GetMatchmakingQueueQuery {
  matchmakingQueue: MatchmakingQueueDto;
}

export interface GetAdminStatsQuery {
  adminStats: AdminStatsDto;
}
