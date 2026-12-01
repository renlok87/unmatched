/**
 * Game Tester — текстовая консоль для тестирования игровой логики через реальное API.
 *
 * P1 — текущий админ (токен из localStorage), P2 — тестовый пользователь,
 * который логинится/регистрируется прямо отсюда. Все действия выполняются
 * настоящими GraphQL-мутациями, результат пишется в читаемый лог.
 */
import React from 'react';
import { Space, Typography } from 'antd';
import { ActionToolbar } from './components/ActionToolbar';
import { CommandInput } from './components/CommandInput';
import { ConsoleLog } from './components/ConsoleLog';
import { PlayerSetupBar } from './components/PlayerSetupBar';
import { useGameTesterSession } from './useGameTesterSession';

const { Title, Text } = Typography;

export const GameTester: React.FC = () => {
  const session = useGameTesterSession();

  return (
    <div>
      <Title level={3}>Game Tester</Title>
      <Text type="secondary">
        Текстовое тестирование игровой логики через реальное API. P1 — админ, P2 — тестовый юзер.
      </Text>

      <Space direction="vertical" size="middle" style={{ width: '100%', marginTop: 16 }}>
        <PlayerSetupBar
          p2Email={session.p2Email}
          p2Username={session.p2Username}
          p2Password={session.p2Password}
          onP2EmailChange={session.setP2Email}
          onP2UsernameChange={session.setP2Username}
          onP2PasswordChange={session.setP2Password}
          onLoginP2={session.loginP2}
          heroes={session.heroes}
          boards={session.boards}
          heroP1={session.heroP1}
          heroP2={session.heroP2}
          boardId={session.boardId}
          onHeroP1Change={session.setHeroP1}
          onHeroP2Change={session.setHeroP2}
          onBoardChange={session.setBoardId}
          onSetupGame={() => void session.setupGame()}
          busy={session.busy}
        />

        <ActionToolbar
          game={session.game}
          state={session.state}
          p1={session.p1}
          p2={session.p2}
          actor={session.actor}
          onActorChange={session.setActor}
          busy={session.busy}
          logCount={session.log.length}
          onExecCommand={(c) => void session.execCommand(c)}
          onShowHelp={session.showHelp}
          onCopyLog={() => void session.copyLog()}
          onClearLog={session.clearLog}
        />

        <ConsoleLog entries={session.log} />

        <CommandInput
          value={session.cmd}
          onChange={session.setCmd}
          onSubmit={session.onCmdSubmit}
          disabled={session.busy}
        />
      </Space>
    </div>
  );
};
