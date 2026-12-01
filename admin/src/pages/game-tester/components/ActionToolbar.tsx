import React from 'react';
import { Button, Select, Space, Tag } from 'antd';
import type { GameState } from '../../../types/graphql';
import type { ActorMode, GameRef, PlayerSlot } from '../types';

export interface ActionToolbarProps {
  game: GameRef | null;
  state: GameState | null;
  p1: PlayerSlot | null;
  p2: PlayerSlot | null;
  actor: ActorMode;
  onActorChange: (value: ActorMode) => void;
  busy: boolean;
  logCount: number;
  onExecCommand: (cmd: string) => void;
  onShowHelp: () => void;
  onCopyLog: () => void;
  onClearLog: () => void;
}

export const ActionToolbar: React.FC<ActionToolbarProps> = ({
  game,
  state,
  p1,
  p2,
  actor,
  onActorChange,
  busy,
  logCount,
  onExecCommand,
  onShowHelp,
  onCopyLog,
  onClearLog,
}) => {
  const phase = state?.phase ?? '';
  const metadata = state?.metadata;
  const noPending =
    !metadata?.pendingManeuver &&
    !metadata?.pendingHandDiscard &&
    !(metadata?.pendingEffects?.length ?? 0);

  const canBeginManeuver =
    ['ACTION_MANEUVER', 'ACTION_ATTACK'].includes(phase) &&
    noPending &&
    (metadata?.actionsRemaining ?? 0) > 0;

  const canEndTurn =
    ['ACTION_MANEUVER', 'ACTION_ATTACK', 'TURN_END'].includes(phase) &&
    metadata?.actionsRemaining === 0 &&
    noPending;

  return (
    <Space wrap>
      {game && (
        <>
          <Tag color="blue">game: {game.code || game.id.slice(0, 8)}</Tag>
          <Tag color={game.status === 'IN_PROGRESS' ? 'green' : 'orange'}>{game.status}</Tag>
        </>
      )}
      <Select
        value={actor}
        onChange={onActorChange}
        style={{ width: 160 }}
        options={[
          { value: 'auto', label: 'Актор: auto' },
          { value: 'P1', label: `Актор: P1${p1 ? ` (${p1.username})` : ''}` },
          { value: 'P2', label: `Актор: P2${p2 ? ` (${p2.username})` : ''}` },
        ]}
      />
      <Button onClick={() => onExecCommand('state')} disabled={busy || !game}>
        Состояние
      </Button>
      <Button onClick={() => onExecCommand('hand')} disabled={busy || !game}>
        Руки
      </Button>
      {canBeginManeuver && (
        <Button onClick={() => onExecCommand('maneuver')} disabled={busy || !game}>
          Начать манёвр
        </Button>
      )}
      {metadata?.pendingManeuver && (
        <Button onClick={() => onExecCommand('maneuver done -')} disabled={busy || !game}>
          Завершить без движения
        </Button>
      )}
      {canEndTurn && (
        <Button onClick={() => onExecCommand('end')} disabled={busy || !game}>
          End Turn
        </Button>
      )}
      <Button onClick={() => onExecCommand('resolve')} disabled={busy || !game}>
        Resolve
      </Button>
      <Button danger onClick={() => onExecCommand('abort')} disabled={busy || !game}>
        Abort
      </Button>
      <Button onClick={onShowHelp}>Help</Button>
      <Button onClick={onCopyLog} disabled={logCount === 0}>
        Копировать лог
      </Button>
      <Button onClick={onClearLog} disabled={logCount === 0}>
        Очистить
      </Button>
    </Space>
  );
};
