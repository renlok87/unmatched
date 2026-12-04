/**
 * Board Model
 *
 * Типы для состояния доски
 */

import { Position } from './fighter.model';
import type {
  BoardMechanicsConfig,
  BoardMechanicsRuntimeState,
} from '../../games/board-mechanics';

/** Единая верхняя граница координат сетки доски (используется и в DTO, и при инициализации). */
export const MAX_GRID_SIZE = 50;

/**
 * Source map image frame of a topology board (mirrors UE5 FS08BoardModel::LayoutFrame):
 * exact pixel dimensions, tabletop scale (uuPerPx) and space circle radius so live rooms
 * and non-1337x866 boards (1337x742 compact / 1637x1131 large co-op) align 1:1 with UE5.
 */
export interface BoardLayoutFrame {
  readonly srcSize: readonly [number, number];
  readonly uuPerPx: number;
  readonly spaceRadiusPx: number;
}

/**
 * Состояние доски
 */
export interface BoardState {
  readonly width: number;
  readonly height: number;
  readonly cells: readonly (readonly Cell[])[];
  readonly doors: Readonly<Record<string, boolean>>; // ID двери -> открыта/закрыта
  readonly fog: Readonly<Record<string, boolean>>; // ID клетки -> туман/нет
  readonly tokens: Readonly<Record<string, any>>; // ID клетки -> жетоны
  /** Optional map image frame metadata for topology boards (omitted on grid boards). */
  readonly layoutFrame?: BoardLayoutFrame;
  /** Optional board-specific special mechanics config (present only on special-mechanics maps). */
  readonly mechanics?: BoardMechanicsConfig;
  /** Optional runtime state for special mechanics (doors pool, item tokens, alien fields, bridges, coop threat). */
  readonly mechanicsState?: BoardMechanicsRuntimeState;
}

/**
 * Клетка доски
 */
export interface Cell {
  readonly type: 'normal' | 'wall' | 'obstacle' | 'door' | 'zone-line';
  readonly x: number;
  readonly y: number;
  /** @deprecated Первая зона — legacy-сейвы; полный список в zones */
  readonly zone?: string;
  /** Все зоны клетки (в Unmatched клетка может быть в 1–2 зонах;
   *  ranged-атаки и зонные эффекты работают по ПЕРЕСЕЧЕНИЮ зон) */
  readonly zones?: readonly string[];
  readonly isOpen?: boolean; // Для дверей
  readonly isHighGround?: boolean;
  /**
   * Топология оригинальной карты (граф клеток со связями). Доска «имеет
   * топологию», если хотя бы одна её клетка несёт массив links; тогда соседи
   * клетки — РОВНО её links (симметрично), а не ортогональная сетка.
   * Единственная точка чтения — engine/board-topology.ts.
   */
  readonly links?: readonly Position[];
  /** Центр пространства в пикселях иллюстрации карты (1337x866) — для клиента */
  readonly layout?: { readonly x: number; readonly y: number };
  /** Номер стартового пространства (1..4) оригинальной карты */
  readonly start?: number;
  /** Id пространства оригинальной карты (M01..M31, S01..S38) */
  readonly spaceId?: string;
}

/**
 * Все зоны клетки: zones, либо legacy-zone, либо пусто.
 * Единственная точка чтения зон — мультизонность через неё.
 */
export function getCellZones(cell: Cell | undefined): readonly string[] {
  if (!cell) return [];
  if (cell.zones && cell.zones.length > 0) return cell.zones;
  return cell.zone != null ? [cell.zone] : [];
}

/**
 * Характеристики клетки доски
 */
export interface CellFeature {
  readonly type: CellType;
  readonly zone?: string;
  readonly connections?: readonly string[]; // ID соединённых клеток
  readonly isHighGround?: boolean;
  readonly hasSecretPassage?: boolean;
  readonly doorId?: string;
}

/**
 * Тип клетки
 */
export enum CellType {
  NORMAL = 'NORMAL',
  OBSTACLE = 'OBSTACLE',
  ZONE_LINE = 'ZONE_LINE',
  STARTING_ZONE = 'STARTING_ZONE',
}

/**
 * Дверь на доске
 */
export interface Door {
  readonly id: string;
  readonly isOpen: boolean;
  readonly position: Position;
  readonly connects: readonly string[]; // ID клеток
}

/**
 * Создаёт пустое состояние доски заданного размера (размер обязателен: пустая сетка 20×20
 * больше не подставляется вместо доски игры, НД-2). Нужна тестам и легаси-чтению старых сейвов.
 */
export function createEmptyBoardState(width: number, height: number): BoardState {
  // Создаём сетку клеток
  const cells: Cell[][] = [];
  for (let y = 0; y < height; y++) {
    const row: Cell[] = [];
    for (let x = 0; x < width; x++) {
      row.push({
        type: 'normal',
        x,
        y,
      });
    }
    cells.push(row);
  }

  return {
    width,
    height,
    cells,
    doors: {},
    fog: {},
    tokens: {},
  };
}

/**
 * Создаёт ключ для клетки
 */
export function cellKey(x: number, y: number): string {
  return `${x}:${y}`;
}

/**
 * Парсит ключ клетки
 */
export function parseCellKey(key: string): Position {
  const [x, y] = key.split(':').map(Number);
  return { x, y };
}
