import { Prisma } from '@prisma/client';
import { GamePhase, GameEvent, GameEventType } from '../dto';
import type { GameState } from '../../game-engine/models';
import type { GameCommand } from '../../game-engine/services/game-command';
import { GameActionType } from '../models/game-action.model';
import { canonicalStateHash, type CommandJournalPayload } from '../replay/replay-format';
import type { SerializedGameState } from './game-state-serialization';

export interface JournalEntry {
  readonly type: GameActionType;
  readonly playerId: string | null;
  readonly payload: Readonly<Record<string, unknown>>;
  readonly command?: GameCommand;
}

export interface SaveStateOptions {
  readonly journal?: readonly JournalEntry[];
  readonly startSnapshot?: boolean;
}

export const JOURNAL_PAGE_SIZE = 100;

export function buildJournalRows(
  gameId: string,
  state: GameState,
  serialized: SerializedGameState,
  entries: readonly JournalEntry[],
): Prisma.GameActionCreateManyInput[] {
  if (entries.length === 0) return [];
  const hash = entries.some((e) => e.command) ? canonicalStateHash(serialized) : undefined;
  const rows = entries.map((entry) => {
    const payload = entry.command
      ? ({ ...entry.payload, cmd: entry.command, hash } as unknown as CommandJournalPayload)
      : entry.payload;
    return {
      gameId,
      sequenceNumber: state.sequenceNumber,
      type: entry.type,
      playerId: entry.playerId,
      payload: payload as Prisma.InputJsonValue,
    };
  });
  const terminal = state.phase === GamePhase.GAME_OVER &&
    !entries.some((e) => e.type === GameActionType.GAME_ENDED);
  if (terminal) {
    const audit: Record<string, unknown> = { ...entries[0].payload };
    delete audit.input;
    rows.push({
      gameId,
      sequenceNumber: state.sequenceNumber,
      type: GameActionType.GAME_ENDED,
      playerId: entries[0].playerId,
      payload: { ...audit, winnerId: state.metadata.winnerId ?? null } as Prisma.InputJsonValue,
    });
  }
  return rows;
}

export function compareJournalRows(
  a: { sequenceNumber: number; timestamp: Date; id: string; type: string },
  b: { sequenceNumber: number; timestamp: Date; id: string; type: string },
): number {
  if (a.sequenceNumber !== b.sequenceNumber) {
    return a.sequenceNumber - b.sequenceNumber;
  }
  const terminalRank = (type: string) => (type === 'GAME_ENDED' ? 1 : 0);
  const rankDiff = terminalRank(a.type) - terminalRank(b.type);
  if (rankDiff !== 0) return rankDiff;
  const tsDiff = a.timestamp.getTime() - b.timestamp.getTime();
  if (tsDiff !== 0) return tsDiff;
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

export function mapJournalActionsToEvents(
  actions: Array<{
    sequenceNumber: number;
    type: string;
    gameId: string;
    playerId: string | null;
    payload: unknown;
    timestamp: Date;
  }>,
  viewerId?: string,
): (GameEvent & { playerId: string | null })[] {
  return actions.map((action) => {
    const stored = (action.payload ?? {}) as Record<string, unknown>;
    const safePayload: Record<string, unknown> = { action: stored.action };
    if (viewerId && action.playerId === viewerId && stored.input != null) {
      safePayload.input = stored.input;
    }
    return {
      sequenceNumber: action.sequenceNumber,
      type: action.type as GameEventType,
      gameId: action.gameId,
      playerId: action.playerId,
      payload: JSON.stringify(safePayload),
      timestamp: action.timestamp,
    };
  });
}
