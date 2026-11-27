/**
 * Default board of a new game (decision НД-1,
 * docs/game-design/decisions/2026-10-04-real-boards-only.md): Marmoreal · original map.
 *
 * The id is the deterministic topology id of backend/prisma/fixtures/boards/marmoreal.topology.json,
 * written to the Board table by prisma/seed-env-map-boards.ts. default-board.spec.ts keeps the two equal.
 * The default used to be the oldest Board row (the synthetic Cobble City), with a literal 'default' fallback.
 */
export const DEFAULT_BOARD_ID = 'c121b47f8d6eb28daccb76d05';
export const DEFAULT_BOARD_NAME = 'Marmoreal · original map';

/**
 * The real game maps a room may switch to (selectBoard, docs/game-design/select-screens/02-DESIGN.md §2): the
 * boards with verified gameplay topology, keyed separately from imported admin entries.
 */
export const SARPEDON_BOARD_ID = 'c7fa64a26c29a0835f2383e63';
export const AUTHORED_BOARD_IDS: readonly string[] = ['c925f5c36344a7239262d4c44', 'c21e8cafc978d16d3f55accd4'];
export const REAL_BOARD_IDS: readonly string[] = [DEFAULT_BOARD_ID, SARPEDON_BOARD_ID, ...AUTHORED_BOARD_IDS];

export const SOHO_TEST_BOARD_ID = 'cc92745cc858c94223a24c9be';

/** The opt-in is valid only in the dedicated Soho test database. */
export function isSohoTestBoardEnabled(env = process.env): boolean {
  if (env.S08_SOHO_TEST_BOARD !== '1' || env.NODE_ENV === 'production') return false;
  try {
    const db = new URL(env.DATABASE_URL ?? '');
    if (db.protocol !== 'postgresql:' || db.pathname !== '/unmatched_soho_test') return false;
    return (
      (db.hostname === 'soho-postgres' && db.port === '5432') ||
      ((db.hostname === '127.0.0.1' || db.hostname === 'localhost') && db.port === '55389')
    );
  } catch {
    return false;
  }
}

export function isSohoTestBoardDisabled(boardId: string): boolean {
  return boardId === SOHO_TEST_BOARD_ID && !isSohoTestBoardEnabled();
}

/** A row for one of the authored maps can predate approval of its topology. */
export function hasApprovedBoardTopology(boardId: string, features: unknown): boolean {
  return (
    !AUTHORED_BOARD_IDS.includes(boardId) ||
    (features !== null &&
      typeof features === 'object' &&
      'status' in features &&
      features.status === 'authored' &&
      'topology' in features &&
      features.topology === true)
  );
}
