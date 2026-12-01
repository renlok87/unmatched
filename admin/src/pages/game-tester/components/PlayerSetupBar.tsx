import React from 'react';
import { Button, Input, Select, Space } from 'antd';
import type { BoardOptionItem, HeroOptionItem } from '../types';

export interface PlayerSetupBarProps {
  p2Email: string;
  p2Username: string;
  p2Password: string;
  onP2EmailChange: (value: string) => void;
  onP2UsernameChange: (value: string) => void;
  onP2PasswordChange: (value: string) => void;
  onLoginP2: () => void;
  heroes: HeroOptionItem[];
  boards: BoardOptionItem[];
  heroP1?: string;
  heroP2?: string;
  boardId?: string;
  onHeroP1Change: (value: string) => void;
  onHeroP2Change: (value: string) => void;
  onBoardChange: (value: string) => void;
  onSetupGame: () => void;
  busy: boolean;
}

export const PlayerSetupBar: React.FC<PlayerSetupBarProps> = ({
  p2Email,
  p2Username,
  p2Password,
  onP2EmailChange,
  onP2UsernameChange,
  onP2PasswordChange,
  onLoginP2,
  heroes,
  boards,
  heroP1,
  heroP2,
  boardId,
  onHeroP1Change,
  onHeroP2Change,
  onBoardChange,
  onSetupGame,
  busy,
}) => {
  const heroOptions = heroes.map((h) => ({ value: h.id, label: `${h.name} (${h.health} HP)` }));
  const boardOptions = boards.map((b) => ({ value: b.id, label: `${b.name} (${b.width}×${b.height})` }));

  return (
    <>
      <Space wrap>
        <Input
          addonBefore="P2 email"
          value={p2Email}
          onChange={(e) => onP2EmailChange(e.target.value)}
          style={{ width: 280 }}
        />
        <Input
          addonBefore="username"
          value={p2Username}
          onChange={(e) => onP2UsernameChange(e.target.value)}
          style={{ width: 200 }}
        />
        <Input.Password
          addonBefore="password"
          value={p2Password}
          onChange={(e) => onP2PasswordChange(e.target.value)}
          style={{ width: 220 }}
        />
        <Button onClick={onLoginP2} disabled={busy}>
          Логин P2
        </Button>
      </Space>

      <Space wrap>
        <Select
          placeholder="Герой P1"
          options={heroOptions}
          value={heroP1}
          onChange={onHeroP1Change}
          style={{ width: 240 }}
          showSearch
          optionFilterProp="label"
        />
        <Select
          placeholder="Герой P2"
          options={heroOptions}
          value={heroP2}
          onChange={onHeroP2Change}
          style={{ width: 240 }}
          showSearch
          optionFilterProp="label"
        />
        <Select
          placeholder="Доска"
          options={boardOptions}
          value={boardId}
          onChange={onBoardChange}
          style={{ width: 260 }}
          showSearch
          optionFilterProp="label"
        />
        <Button type="primary" onClick={onSetupGame} disabled={busy || !heroP1 || !heroP2}>
          ▶ Сетап игры
        </Button>
      </Space>
    </>
  );
};
