import type { BoardState, Fighter, GameState, PendingEffect, Position } from '../models';
import { getCellZones, parseCellKey } from '../models/board.model';
import { isCellPassable, isLivingFighter } from '../movement/traversal';
import { isAdjacent, neighbours, posKey, type TopologyBoard } from './board-topology';
import {
  canUseSecretPassage,
  getSecretPassageTargets,
  isOneWayMoveBlocked,
} from '../../games/board-mechanics';

export interface FogChoice {
  readonly mode: 'setup' | 'source' | 'destination' | 'teleport' | 'return';
  readonly fighterId: string;
  readonly left?: number;
  readonly source?: Position;
  readonly sources?: readonly Position[];
  readonly distance?: number;
  readonly bringFighter?: boolean;
  readonly all?: boolean;
  readonly opponentNext?: string;
  readonly drawAfterReturn?: number;
}

export function isInvisibleMan(fighter: Fighter): boolean {
  return (fighter.heroSlug ?? fighter.heroId) === 'invisible-man';
}

export function isOffBoard(fighter: Fighter): boolean {
  return fighter.position.x < 0 || fighter.position.y < 0;
}

export function hasFog(board: Pick<BoardState, 'fog'> | undefined, position: Position): boolean {
  return board?.fog?.[posKey(position)] === true;
}

export function isMovementAdjacent(board: BoardState, fighter: Fighter, from: Position, to: Position): boolean {
  if (isAdjacent(board, from, to) && !isOneWayMoveBlocked(board, from, to, fighter)) {
    return true;
  }
  if (canUseSecretPassage(board, from, to, fighter)) {
    return true;
  }
  return posKey(from) !== posKey(to) && isInvisibleMan(fighter) && hasFog(board, from) && hasFog(board, to);
}

function fogPositions(board: Pick<BoardState, 'fog'>): Position[] {
  return Object.keys(board.fog ?? {}).filter(key => board.fog[key]).map(parseCellKey);
}

/** Only the movement graph changes. Attacks, damage and zones still use the board graph. */
export function movementNeighbours(
  board: (TopologyBoard & Partial<Pick<BoardState, 'fog'>>) | null | undefined,
  fighter: Fighter | undefined,
  position: Position,
): readonly Position[] {
  const rawOrdinary = neighbours(board, position);
  const ordinary = board?.mechanics?.oneWayEdges?.length
    ? rawOrdinary.filter((next) => !isOneWayMoveBlocked(board, position, next, fighter))
    : rawOrdinary;

  const secretTargets = getSecretPassageTargets(board, position, fighter);
  const fogEligible = Boolean(
    board?.fog && fighter && isInvisibleMan(fighter) && hasFog({ fog: board.fog }, position),
  );

  if (secretTargets.length === 0 && !fogEligible) {
    return ordinary;
  }

  const known = new Set([posKey(position), ...ordinary.map(posKey)]);
  const extra: Position[] = [];
  for (const target of secretTargets) {
    const k = posKey(target);
    if (!known.has(k)) {
      known.add(k);
      extra.push(target);
    }
  }
  if (fogEligible && board?.fog) {
    for (const cell of fogPositions({ fog: board.fog })) {
      const k = posKey(cell);
      if (!known.has(k)) {
        known.add(k);
        extra.push(cell);
      }
    }
  }
  return [...ordinary, ...extra];
}

/**
 * Reverse movement edges (predecessors that can legally step INTO `position` in 1 move).
 * Identical to `movementNeighbours` on undirected boards; respects directed one-way edges
 * when reconstructing canonical paths backward from destination to start.
 */
export function movementPredecessors(
  board: (TopologyBoard & Partial<Pick<BoardState, 'fog'>>) | null | undefined,
  fighter: Fighter | undefined,
  position: Position,
): readonly Position[] {
  if (!board?.mechanics?.oneWayEdges?.length) {
    return movementNeighbours(board, fighter, position);
  }
  const ordinary = neighbours(board, position).filter(
    (candidate) => !isOneWayMoveBlocked(board, candidate, position, fighter),
  );
  const secretTargets = getSecretPassageTargets(board, position, fighter);
  const fogEligible = Boolean(
    board?.fog && fighter && isInvisibleMan(fighter) && hasFog({ fog: board.fog }, position),
  );
  if (secretTargets.length === 0 && !fogEligible) return ordinary;

  const known = new Set([posKey(position), ...ordinary.map(posKey)]);
  const extra: Position[] = [];
  for (const target of secretTargets) {
    const k = posKey(target);
    if (!known.has(k)) {
      known.add(k);
      extra.push(target);
    }
  }
  if (fogEligible && board?.fog) {
    for (const cell of fogPositions({ fog: board.fog })) {
      const k = posKey(cell);
      if (!known.has(k)) {
        known.add(k);
        extra.push(cell);
      }
    }
  }
  return [...ordinary, ...extra];
}

function fogReach(board: BoardState, source: Position, distance: number): Set<string> {
  const visited = new Set([posKey(source)]);
  let previous = [source];
  for (let step = 0; step < distance && previous.length; step++) {
    const next: Position[] = [];
    for (const cell of previous) {
      for (const neighbor of neighbours(board, cell)) {
        const key = posKey(neighbor);
        if (visited.has(key) || !isCellPassable(board.cells[neighbor.y]?.[neighbor.x])) continue;
        visited.add(key);
        next.push(neighbor);
      }
    }
    previous = next;
  }
  return visited;
}

export function fogChoiceCells(state: GameState, choice: FogChoice): Position[] {
  const board = state.boardState;
  const fighter = state.fighters.find(candidate => candidate.id === choice.fighterId);
  if (!fighter || !isLivingFighter(fighter)) return [];
  const tokens = fogPositions(board);
  if (choice.mode === 'source') {
    return (choice.sources ?? tokens).filter(cell => hasFog(board, cell) &&
      fogChoiceCells(state, { ...choice, mode: 'destination', source: cell }).length > 0);
  }
  const occupied = new Set(state.fighters.filter(isLivingFighter).map(candidate => posKey(candidate.position)));
  const start = board.cells[fighter.position.y]?.[fighter.position.x];
  const zones = getCellZones(start);
  const source = choice.source ? posKey(choice.source) : undefined;
  const reached = choice.source && choice.distance !== undefined ? fogReach(board, choice.source, choice.distance) : undefined;
  return board.cells.flat().filter(cell => {
    if (!isCellPassable(cell)) return false;
    const key = posKey(cell);
    const token = hasFog(board, cell);
    switch (choice.mode) {
      case 'setup':
        return !token && !occupied.has(key) && getCellZones(cell).some(zone => zones.includes(zone));
      case 'teleport':
        return token && !occupied.has(key);
      case 'return':
        return !occupied.has(key);
      case 'destination':
        return !!source && (!token || (reached !== undefined && key === source)) &&
          (!reached || reached.has(key)) && (!choice.bringFighter || !occupied.has(key));
    }
  }).map(({ x, y }) => ({ x, y }));
}

export function fogPending(state: GameState, id: string, playerId: string, choice: FogChoice, optional = false): PendingEffect | undefined {
  const allowedCells = fogChoiceCells(state, choice);
  if (!allowedCells.length) return undefined;
  const fighter = state.fighters.find(candidate => candidate.id === choice.fighterId);
  const ruReturnName = (f: typeof fighter): string | null => {
    if (!f || isInvisibleMan(f)) return 'Человека-невидимку';
    const slug = (f.heroSlug ?? f.heroId ?? '').toLowerCase();
    if (slug === 'ancient-leshen' || /ancient\s+leshen/i.test(f.name)) return 'Древнего лешего';
    if (slug === 'harry-houdini' || /houdini/i.test(f.name)) return 'Гарри Гудини';
    return /[А-Яа-яЁё]/.test(f.name) ? f.name : 'бойца';
  };
  const returnText = `Верните ${ruReturnName(fighter)} на свободную клетку`;
  const text = {
    setup: `Поставьте жетон тумана (${choice.left ?? 1} ост.)`,
    source: 'Выберите жетон тумана',
    destination: 'Выберите клетку для жетона тумана',
    teleport: 'Выберите свободную клетку с туманом',
    return: returnText,
  }[choice.mode];
  return { id, type: 'CHOOSE_SPACE', playerId, fogChoice: choice, allowedCells, optional, text };
}

export function resolveFogSelection(state: GameState, pending: PendingEffect, target: Position): GameState | undefined {
  const choice = pending.fogChoice;
  const key = posKey(target);
  if (!choice || !fogChoiceCells(state, choice).some(cell => posKey(cell) === key)) return undefined;
  let next = state;
  let follow: FogChoice | undefined;
  let chooser = pending.playerId;
  const id = `${pending.id}:${state.sequenceNumber + 1}`;
  if (choice.mode === 'setup' || choice.mode === 'destination') {
    const fog = { ...state.boardState.fog, [key]: true };
    if (choice.source && posKey(choice.source) !== key) delete fog[posKey(choice.source)];
    next = { ...state, boardState: { ...state.boardState, fog } };
  }
  if (choice.mode === 'teleport' || choice.mode === 'return' || (choice.mode === 'destination' && choice.bringFighter)) {
    const returning = next.fighters.find(fighter => fighter.id === choice.fighterId);
    next = { ...next, fighters: next.fighters.map(fighter => fighter.id === choice.fighterId ? { ...fighter, position: target } : fighter) };
    if (choice.mode === 'return' && returning && isInvisibleMan(returning)) {
      next = { ...next, metadata: { ...next.metadata, startedOnFog: hasFog(next.boardState, target) } };
    }
  }
  if (choice.mode === 'setup' && (choice.left ?? 1) > 1) {
    follow = { ...choice, left: choice.left! - 1 };
  } else if (choice.mode === 'source') {
    follow = { ...choice, mode: 'destination', source: target,
      sources: choice.all ? (choice.sources ?? fogPositions(state.boardState)).filter(cell => posKey(cell) !== key) : undefined };
  } else if (choice.mode === 'destination' && choice.all && choice.sources?.length) {
    follow = { ...choice, mode: 'source', source: undefined };
  } else if (choice.mode === 'destination' && choice.opponentNext) {
    follow = { mode: 'source', fighterId: choice.fighterId, distance: choice.distance,
      sources: fogPositions(next.boardState).filter(cell => posKey(cell) !== key) };
    chooser = choice.opponentNext;
  }
  const continuation = follow ? fogPending(next, id, chooser, follow, pending.optional) : undefined;
  const tail = (next.metadata.pendingEffects ?? []).slice(1);
  if (!continuation) {
    while (tail[0]?.fogChoice) {
      const head = tail.shift()!;
      const refreshed = fogPending(next, head.id, head.playerId, head.fogChoice!, head.optional);
      if (!refreshed) continue;
      tail.unshift(refreshed);
      break;
    }
  }
  return { ...next, metadata: { ...next.metadata, pendingEffects: continuation ? [continuation, ...tail] : tail } };
}
