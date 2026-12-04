/**
 * Game Rules Validator
 *
 * Проверяет соответствие действий правилам игры Unmatched.
 */

import { Injectable, Logger } from '@nestjs/common';
import type { GameState, Fighter, Position } from '../models';
import { getFighterMovement, positionEqual, getActionsRemaining } from '../models';
import { AdjacencyService } from '../engine/adjacency.service';
import { isCellPassable, isFreeEndpoint, isLivingFighter, isTraversable } from '../movement/traversal';
import { computeReach, reachDistance } from '../movement/canonical-path';
import { isWithinDistance, isAdjacent as isBoardAdjacent } from '../engine/board-topology';
import { isMovementAdjacent, isOffBoard } from '../engine/invisible-man';
import { getManeuverMovement } from '../abilities/ability-rules';
import { canDefendWithBasket } from '../engine/little-red-basket';
import { applyTerminalState } from '../engine/terminal-state';
import { isTrick } from '../engine/loki';
import {
  getItemTokenMoveBonus,
  isFighterOccupyingPosition,
} from '../../games/board-mechanics';

export interface ValidationResult {
  readonly valid: boolean;
  readonly error?: string;
  readonly code?: string;
}

export interface MoveAction {
  readonly fighterId: string;
  readonly from: Position;
  readonly to: Position;
  readonly cost: number;
}

export interface AttackAction {
  readonly attackerId: string;
  readonly targetId: string;
  readonly cardId: string;
}

@Injectable()
export class GameRulesValidator {
  private readonly logger = new Logger(GameRulesValidator.name);

  constructor(private readonly adjacency: AdjacencyService) {}

  /**
   * Проверить валидность хода
   */
  validateMove(state: GameState, action: MoveAction): ValidationResult {
    const fighter = state.fighters.find((f) => f.id === action.fighterId);

    if (!fighter) {
      return { valid: false, error: 'Fighter not found', code: 'FIGHTER_NOT_FOUND' };
    }

    // Проверяем, что это ход текущего игрока
    if (fighter.ownerId !== state.currentTurnPlayerId) {
      return { valid: false, error: 'Not your turn', code: 'NOT_YOUR_TURN' };
    }

    // Проверяем фазу игры
    if (state.phase !== 'ACTION_MANEUVER') {
      return {
        valid: false,
        error: 'Can only move during maneuver phase',
        code: 'INVALID_PHASE',
      };
    }

    // Проверяем, что боец жив
    if (fighter.health <= 0) {
      return { valid: false, error: 'Fighter is dead', code: 'FIGHTER_DEAD' };
    }

    // Проверяем валидность позиции
    if (!this.isValidPosition(state, action.to)) {
      return { valid: false, error: 'Invalid target position', code: 'INVALID_POSITION' };
    }

    // Проверяем, что целевая клетка не занята живым бойцом (вкл. обе клетки Large-бойца)
    const occupied = state.fighters.some(
      (f) =>
        f.id !== action.fighterId &&
        isLivingFighter(f) &&
        isFighterOccupyingPosition(f, action.to),
    );
    if (occupied) {
      return { valid: false, error: 'Target position is occupied', code: 'POSITION_OCCUPIED' };
    }

    return { valid: true };
  }

  /**
   * Проверить валидность атаки
   */
  validateAttack(state: GameState, action: AttackAction): ValidationResult {
    const attacker = state.fighters.find((f) => f.id === action.attackerId);
    const target = state.fighters.find((f) => f.id === action.targetId);

    if (!attacker) {
      return { valid: false, error: 'Attacker not found', code: 'ATTACKER_NOT_FOUND' };
    }

    if (!target) {
      return { valid: false, error: 'Target not found', code: 'TARGET_NOT_FOUND' };
    }
    if (target.id === attacker.id || target.ownerId === attacker.ownerId) {
      return { valid: false, error: 'Cannot attack your own fighter', code: 'FRIENDLY_FIRE' };
    }
    if (isOffBoard(attacker) || isOffBoard(target)) {
      return { valid: false, error: 'Fighter is off the board', code: 'OUT_OF_RANGE' };
    }

    // Проверяем фазу игры
    if (state.phase !== 'ACTION_ATTACK') {
      return {
        valid: false,
        error: 'Can only attack during attack phase',
        code: 'INVALID_PHASE',
      };
    }

    // Проверяем, что атакующий жив
    if (attacker.health <= 0) {
      return { valid: false, error: 'Attacker is dead', code: 'ATTACKER_DEAD' };
    }

    // Проверяем, что цель жива
    if (target.health <= 0) {
      return { valid: false, error: 'Target is dead', code: 'TARGET_DEAD' };
    }

    // Проверяем, что цель в радиусе атаки (≤ 1 пространства: сетка —
    // манхэттен, топологическая доска — связь линией; board-topology)
    if (!isWithinDistance(state.boardState, attacker.position, target.position, 1)) {
      return { valid: false, error: 'Target out of range', code: 'OUT_OF_RANGE' };
    }

    // Проверяем, что карта есть в руке
    // TODO: Добавить проверку карты

    return { valid: true };
  }

  /**
   * Проверить валидность атаки (с параметрами по отдельности)
   */
  validateAttackWithParams(
    state: GameState,
    attackerId: string,
    targetId: string,
    cardId: string,
    userId: string,
  ): ValidationResult {
    // Проверяем, что это ход игрока
    const canAct = this.canPlayerAct(state, userId);
    if (!canAct.valid) {
      return canAct;
    }

    const attacker = state.fighters.find((f) => f.id === attackerId);
    const target = state.fighters.find((f) => f.id === targetId);

    if (!attacker) {
      return { valid: false, error: 'Attacker not found', code: 'ATTACKER_NOT_FOUND' };
    }

    if (!target) {
      return { valid: false, error: 'Target not found', code: 'TARGET_NOT_FOUND' };
    }

    if (attacker.ownerId !== userId) {
      return { valid: false, error: 'Not your attacker', code: 'NOT_YOUR_FIGHTER' };
    }
    if (target.id === attacker.id || target.ownerId === userId) {
      return { valid: false, error: 'Cannot attack your own fighter', code: 'FRIENDLY_FIRE' };
    }
    if (isOffBoard(attacker) || isOffBoard(target)) {
      return { valid: false, error: 'Fighter is off the board', code: 'OUT_OF_RANGE' };
    }

    // Проверяем фазу игры: атака разрешена из любой action-фазы
    // (экономика «2 действия за ход» — атака может быть первым действием;
    // ACTION_ATTACK — валидная legacy-фаза старых сейвов)
    if (state.phase !== 'ACTION_MANEUVER' && state.phase !== 'ACTION_ATTACK') {
      return {
        valid: false,
        error: 'Can only attack during action phase',
        code: 'INVALID_PHASE',
      };
    }

    // Проверяем, что атакующий жив
    if (attacker.health <= 0) {
      return { valid: false, error: 'Attacker is dead', code: 'ATTACKER_DEAD' };
    }

    // Проверяем, что цель жива
    if (target.health <= 0) {
      return { valid: false, error: 'Target is dead', code: 'TARGET_DEAD' };
    }

    // Проверяем, что карта в руке
    const hand = state.handZones[userId];
    if (!hand) {
      return { valid: false, error: 'Hand not found', code: 'HAND_NOT_FOUND' };
    }

    const card = hand.cards.find((c) => c.id === cardId || c.cardId === cardId);
    if (!card) {
      return { valid: false, error: 'Card not in hand', code: 'CARD_NOT_IN_HAND' };
    }

    // Атаковать можно только ATTACK/VERSATILE (UNIVERSAL — легаси-синоним)
    if (
      card.cardType !== 'ATTACK' &&
      card.cardType !== 'VERSATILE' &&
      card.cardType !== 'UNIVERSAL'
    ) {
      return {
        valid: false,
        error: `Картой типа ${card.cardType} нельзя атаковать`,
        code: 'INVALID_CARD_TYPE',
      };
    }

    // bannerName: именная карта играется только СВОИМ бойцом
    // ('Clutching Claws' с банером Harpy — только гарпией)
    const bannerCheck = this.validateBanner(state, card, attacker);
    if (!bannerCheck.valid) return bannerCheck;

    return { valid: true };
  }

  /**
   * Проверить, может ли игрок совершить действие
   */
  canPlayerAct(state: GameState, playerId: string): ValidationResult {
    if (state.currentTurnPlayerId !== playerId) {
      return { valid: false, error: 'Not your turn', code: 'NOT_YOUR_TURN' };
    }

    const player = state.players.find((p) => p.userId === playerId);
    if (!player || !player.isAlive) {
      return { valid: false, error: 'Player is not in game', code: 'PLAYER_NOT_IN_GAME' };
    }

    return { valid: true };
  }

  /**
   * Проверить валидность позиции
   */
  private isValidPosition(state: GameState, pos: Position): boolean {
    if (pos.x < 0 || pos.x >= state.boardState.width) {
      return false;
    }
    if (pos.y < 0 || pos.y >= state.boardState.height) {
      return false;
    }

    const cell = state.boardState.cells[pos.y]?.[pos.x];
    return isCellPassable(cell);
  }

  /**
   * Проверить, может ли игра закончиться (единый источник правил — applyTerminalState)
   */
  checkGameEnd(state: GameState): { ended: boolean; winnerId?: string } {
    const resolved = applyTerminalState(state);
    if (resolved.phase === 'GAME_OVER') {
      return {
        ended: true,
        winnerId: resolved.metadata.winnerId,
      };
    }
    return { ended: false };
  }

  /**
   * Проверить валидность манёвра (перемещение + карта)
   */
  validateManeuver(
    state: GameState,
    fighterId: string,
    boostCardId: string | undefined,
    path: readonly Position[],
    userId: string,
  ): ValidationResult {
    const fighter = state.fighters.find((f) => f.id === fighterId);

    if (!fighter) {
      return { valid: false, error: 'Fighter not found', code: 'FIGHTER_NOT_FOUND' };
    }

    if (fighter.ownerId !== userId) {
      return { valid: false, error: 'Not your fighter', code: 'NOT_YOUR_FIGHTER' };
    }

    if (fighter.health <= 0) {
      return { valid: false, error: 'Fighter is defeated', code: 'FIGHTER_DEFEATED' };
    }

    // IMMOBILIZE («cannot leave their space this turn»)
    if (fighter.effects.some((e) => e.type === 'immobilized')) {
      return {
        valid: false,
        error: 'Боец обездвижен до конца хода (эффект карты)',
        code: 'FIGHTER_IMMOBILIZED',
      };
    }

    // Проверяем фазу: манёвр разрешён из любой action-фазы (экономика
    // «2 действия за ход»; ACTION_ATTACK — валидная legacy-фаза старых сейвов)
    if (state.phase !== 'ACTION_MANEUVER' && state.phase !== 'ACTION_ATTACK') {
      return {
        valid: false,
        error: 'Can only maneuver during action phase',
        code: 'INVALID_PHASE',
      };
    }

    // BOOST-карта (опционально): обязана быть в руке, даёт +boostValue к ходам.
    // Манёвр БЕЗ карты — валиден (правила Unmatched: добор 1 + движение).
    const hand = state.handZones[userId];
    let boostValue = 0;
    if (boostCardId) {
      if (!hand) {
        return { valid: false, error: 'Hand not found', code: 'HAND_NOT_FOUND' };
      }
      const card = hand.cards.find((c) => c.id === boostCardId || c.cardId === boostCardId);
      if (!card) {
        return { valid: false, error: 'Boost card not in hand', code: 'CARD_NOT_IN_HAND' };
      }
      if (
        isTrick(card) ||
        typeof card.boostValue !== 'number' ||
        !Number.isFinite(card.boostValue) ||
        card.boostValue < 0
      ) {
        return {
          valid: false,
          error: 'У карты нет значения усиления (BOOST)',
          code: 'BOOST_NO_VALUE',
        };
      }
      boostValue = card.boostValue;
    }

    // Проверяем путь
    if (!path || path.length === 0) {
      return { valid: false, error: 'Path is empty', code: 'EMPTY_PATH' };
    }

    for (const pos of path) {
      if (!this.isValidPosition(state, pos)) {
        return { valid: false, error: 'Invalid position in path', code: 'INVALID_POSITION' };
      }
    }

    const bridgeMoveBonus = fighter.effects.reduce(
      (sum, e) => (e.type === 'bridgeMoveBonus' ? sum + (e.value ?? 0) : sum),
      0,
    );
    const allowance = getManeuverMovement(state, fighter) + boostValue + getItemTokenMoveBonus(fighter) + bridgeMoveBonus;
    if (path.length > allowance) {
      return {
        valid: false,
        error: `Путь длиной ${path.length} превышает очки движения бойца (${allowance})`,
        code: 'NOT_ENOUGH_MOVEMENT',
      };
    }

    // Пошаговая смежность: каждый шаг — на соседнюю клетку (board-topology
    // isAdjacent: связь линией на топологической доске, manhattan === 1 на
    // сетке — та же метрика, что isAdjacent в adjacency.service); заодно
    // исключает дубли позиции
    let prev = fighter.position;
    for (const pos of path) {
      if (!isMovementAdjacent(state.boardState, fighter, prev, pos)) {
        return {
          valid: false,
          error: `Шаг (${prev.x},${prev.y})→(${pos.x},${pos.y}) не является ходом на соседнюю клетку`,
          code: 'INVALID_STEP',
        };
      }
      prev = pos;
    }

    // Занятость пути (GD-015): живой враг на промежуточной клетке блокирует
    // проход (союзник — нет), конечная клетка не может содержать никакого
    // другого живого бойца; побеждённые бойцы никого не блокируют
    for (const pos of path) {
      if (pos.x === fighter.position.x && pos.y === fighter.position.y) {
        continue;
      }
      if (!isTraversable(state, fighterId, pos)) {
        return {
          valid: false,
          error: `Путь проходит через живого противника на клетке (${pos.x}, ${pos.y})`,
          code: 'PATH_BLOCKED_BY_ENEMY',
        };
      }
    }
    const dest = path[path.length - 1];
    if (dest.x !== fighter.position.x || dest.y !== fighter.position.y) {
      if (!isFreeEndpoint(state, fighterId, dest)) {
        return {
          valid: false,
          error: 'Target position is occupied',
          code: 'POSITION_OCCUPIED',
        };
      }
    }

    return { valid: true };
  }

  /**
   * Проверить валидность простого перемещения
   */
  validateMovement(
    state: GameState,
    fighterId: string,
    target: Position,
    userId: string,
  ): ValidationResult {
    const fighter = state.fighters.find((f) => f.id === fighterId);

    if (!fighter) {
      return { valid: false, error: 'Fighter not found', code: 'FIGHTER_NOT_FOUND' };
    }

    if (fighter.ownerId !== userId) {
      return { valid: false, error: 'Not your fighter', code: 'NOT_YOUR_FIGHTER' };
    }

    if (fighter.health <= 0) {
      return { valid: false, error: 'Fighter is defeated', code: 'FIGHTER_DEFEATED' };
    }

    // IMMOBILIZE («cannot leave their space this turn») — снимается в advanceTurn
    if (fighter.effects.some((e) => e.type === 'immobilized')) {
      return {
        valid: false,
        error: 'Боец обездвижен до конца хода (эффект карты)',
        code: 'FIGHTER_IMMOBILIZED',
      };
    }

    if (!this.isValidPosition(state, target)) {
      return { valid: false, error: 'Invalid target position', code: 'INVALID_POSITION' };
    }

    // Перемещение в свою же клетку — no-op (дистанция 0), очки движения не тратятся
    if (positionEqual(target, fighter.position)) {
      return { valid: true };
    }

    // Конечная клетка не может содержать никакого другого живого бойца
    if (!isFreeEndpoint(state, fighterId, target)) {
      return { valid: false, error: 'Target position is occupied', code: 'POSITION_OCCUPIED' };
    }

    // Проверка очков движения: цель должна быть достижима BFS по проходимым
    // клеткам (соседи board-topology, как isAdjacent); живые ВРАГИ блокируют прохождение,
    // живые союзники проходимы насквозь (GD-015), побеждённые не блокируют.
    // MS-T-02: каноническая достижимость movement/canonical-path.
    const allowance = getFighterMovement(fighter);
    const reach = computeReach(state, fighterId, allowance);
    if (reachDistance(reach, target) === undefined) {
      return {
        valid: false,
        error: `Недостаточно очков движения: до клетки (${target.x}, ${target.y}) не добраться за ${allowance} шаг(ов) по проходимым клеткам`,
        code: 'NOT_ENOUGH_MOVEMENT',
      };
    }

    return { valid: true };
  }

  /**
   * Проверить валидность защиты
   */
  validateDefense(state: GameState, cardId: string, userId: string): ValidationResult {
    const hand = state.handZones[userId];
    if (!hand) {
      return { valid: false, error: 'Hand not found', code: 'HAND_NOT_FOUND' };
    }

    const card = hand.cards.find((c) => c.id === cardId || c.cardId === cardId);
    if (!card) {
      return { valid: false, error: 'Card not in hand', code: 'CARD_NOT_IN_HAND' };
    }

    // VERSATILE — реальный тип из БД, играется и как атака, и как защита
    // (UNIVERSAL — легаси-синоним, в текущих данных не встречается)
    if (
      card.cardType !== 'DEFENSE' &&
      card.cardType !== 'UNIVERSAL' &&
      card.cardType !== 'VERSATILE' &&
      !canDefendWithBasket(state, userId, card)
    ) {
      return {
        valid: false,
        error: 'Card must be DEFENSE, VERSATILE or UNIVERSAL',
        code: 'INVALID_CARD_TYPE',
      };
    }

    return { valid: true };
  }

  /**
   * Проверить валидность конца хода
   */
  validateEndTurn(state: GameState, userId: string): ValidationResult {
    const canAct = this.canPlayerAct(state, userId);
    if (!canAct.valid) {
      return canAct;
    }

    // Можно закончить ход из любой action фазы
    if (
      state.phase !== 'ACTION_MANEUVER' &&
      state.phase !== 'ACTION_ATTACK' &&
      state.phase !== 'TURN_END'
    ) {
      return {
        valid: false,
        error: 'Cannot end turn in current phase',
        code: 'INVALID_PHASE',
      };
    }

    if (getActionsRemaining(state) > 0 || state.metadata.pendingManeuver || state.metadata.pendingHandDiscard) {
      return { valid: false, error: 'Complete the mandatory actions and choices first', code: 'ACTIONS_REMAINING' };
    }

    return { valid: true };
  }

  /**
   * Проверить валидность пасса
   */
  validatePass(_state: GameState, _userId: string): ValidationResult {
    return { valid: false, error: 'Passing is not a legal action', code: 'PASS_NOT_ALLOWED' };
  }

  validateToggleDoor(
    state: GameState,
    x: number,
    y: number,
    userId: string,
  ): ValidationResult {
    const canAct = this.canPlayerAct(state, userId);
    if (!canAct.valid) {
      return canAct;
    }

    if (
      state.phase !== 'ACTION_MANEUVER' &&
      state.phase !== 'ACTION_ATTACK'
    ) {
      return {
        valid: false,
        error: 'Cannot toggle door in current phase',
        code: 'INVALID_PHASE',
      };
    }

    if (getActionsRemaining(state) <= 0) {
      return {
        valid: false,
        error: 'No actions remaining to toggle door',
        code: 'NO_ACTIONS_REMAINING',
      };
    }

    const doorKey = `${x}:${y}`;
    const doors = (state.boardState as any).doors || {};
    if (!(doorKey in doors)) {
      return {
        valid: false,
        error: `No door at (${x}, ${y})`,
        code: 'DOOR_NOT_FOUND',
      };
    }

    const doorPos: Position = { x, y };
    const hasAdjacentFighter = state.fighters.some(
      (f) =>
        f.ownerId === userId &&
        isLivingFighter(f) &&
        !isOffBoard(f) &&
        (positionEqual(f.position, doorPos) || isBoardAdjacent(state.boardState, f.position, doorPos)),
    );
    if (!hasAdjacentFighter) {
      return {
        valid: false,
        error: 'Need a living fighter adjacent to the door to toggle it',
        code: 'OUT_OF_RANGE',
      };
    }

    return { valid: true };
  }

  /**
   * bannerName-валидация: именная карта играется только своим бойцом.
   * Неизвестный банер (не матчит ни одного бойца игры — грязные данные)
   * НЕ блокирует: warn + разрешить.
   */
  validateBanner(
    state: GameState,
    card: { bannerName?: string; name?: string },
    fighter: Fighter,
  ): ValidationResult {
    const verdict = bannerVerdict(state.fighters, card.bannerName, fighter);
    if (verdict === 'unknown') {
      this.logger.warn(
        `bannerName «${card.bannerName}» не матчит ни одного бойца игры — карта разрешена (грязные данные?)`,
        { card: card.name },
      );
    }
    if (verdict !== 'denied') return { valid: true };

    const banner = card.bannerName!.trim();
    return {
      valid: false,
      error: `Карту с банером «${banner}» может играть только этот боец (играет ${fighter.name})`,
      code: 'BANNER_MISMATCH',
    };
  }
}

/** Регистр, пунктуация и пробелы → слова через один пробел («T. Rex» → «t rex»). */
export function normalizeBannerWords(name: string): string {
  return name.trim().toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}

/**
 * Матчит ли банер карты бойца. Регистронезависимо, без учёта пунктуации:
 *  - «Harpy» = «Harpy 2» (срез числового суффикса);
 *  - «Harpy» = «Harpies» (банеры в единственном, сайдкики в БД — во множественном);
 *  - «Arthur» = «King Arthur», «Jill Trent» = «Dr. Jill Trent» (банер — подряд
 *    идущие слова полного имени);
 *  - «T-Rex» = «T. Rex», «Spider Man» = «Spiderman», «Sea dog» = «Seadog»
 *    (сравнение без пробелов);
 *  - сохранения со старым именем «Jekyll & Hyde» начинают как Dr. Jekyll.
 */
export function bannerAllows(banner: string, fighter: { name: string }): boolean {
  // нормализация множественного числа: harpies → harpy, wolves → wolf, dogs → dog
  const sing = (w: string) =>
    w.replace(/ies$/, 'y').replace(/ves$/, 'f').replace(/([^s])s$/, '$1');
  const words = (s: string) => s.split(' ').filter(Boolean).map(sing);
  const bannerWords = words(normalizeBannerWords(banner));
  if (bannerWords.length === 0) return false;
  const full = normalizeBannerWords(fighter.name);
  const base = full.replace(/\s+\d+$/, '');
  const nameWords = words(base);
  const compact = bannerWords.join('');
  if (compact === nameWords.join('') || compact === words(full).join('')) return true;
  // банер — подряд идущие целые слова имени ('arthur' в 'king arthur')
  for (let i = 0; i + bannerWords.length <= nameWords.length; i++) {
    if (bannerWords.every((w, j) => nameWords[i + j] === w)) return true;
  }
  return base === 'jekyll hyde' && normalizeBannerWords(banner) === 'dr jekyll';
}

/**
 * Общее правило банера для человека (validateBanner) и ИИ:
 *  - 'allowed' — 'Any'/пусто или банер матчит этого бойца;
 *  - 'unknown' — банер не матчит НИ ОДНОГО бойца игры (грязные данные): карту
 *    разрешаем, чтобы опечатка в БД не блокировала колоду;
 *  - 'denied'  — банер принадлежит другому бойцу игры.
 */
export function bannerVerdict(
  fighters: readonly { name: string }[],
  bannerName: string | undefined,
  fighter: { name: string },
): 'allowed' | 'unknown' | 'denied' {
  const banner = bannerName?.trim();
  if (!banner || banner.toLowerCase() === 'any') return 'allowed';
  if (bannerAllows(banner, fighter)) return 'allowed';
  const form = normalizeBannerWords(banner);
  if ((form === 'dr jekyll' || form === 'mr hyde') && fighters.some(f =>
    ['jekyll hyde', 'dr jekyll', 'mr hyde'].includes(normalizeBannerWords(f.name)))) return 'denied';
  return fighters.some((f) => bannerAllows(banner, f)) ? 'denied' : 'unknown';
}
