import React from 'react';
import { Button, Input, Space } from 'antd';

export interface CommandInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  disabled: boolean;
}

export const CommandInput: React.FC<CommandInputProps> = ({ value, onChange, onSubmit, disabled }) => (
  <Space.Compact style={{ width: '100%' }}>
    <Input
      placeholder="Команда (help — справка), напр.: move f0 3 4 | attack f0 f2 c1 | end"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      onPressEnter={onSubmit}
      disabled={disabled}
      style={{ fontFamily: 'Consolas, Menlo, monospace' }}
    />
    <Button type="primary" onClick={onSubmit} disabled={disabled || !value.trim()}>
      Выполнить
    </Button>
  </Space.Compact>
);
