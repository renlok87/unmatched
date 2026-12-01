import React from 'react';
import { type IResourceComponentsProps, useCreate, useGo } from '@refinedev/core';
import { Form, Input, InputNumber, Select, Switch, Divider, message, Typography, Space, Button } from 'antd';
import { JsonEditor } from '../../components/common/JsonEditor';
import { formatErrorMessage } from '../../providers/graphqlConfig';

const { Option } = Select;

const FIGHTER_TYPES = ['HERO', 'SIDEKICK', 'VILLAIN', 'MINION', 'HUGE'] as const;

interface HeroFormValues {
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  health: number;
  fighterType: string;
  movement?: number;
  color?: string;
  hasTokens?: boolean;
  imageUrl?: string;
  avatarUrl?: string;
  characterCardUrl?: string;
  miniModelUrl?: string;
}

export const HeroCreate: React.FC<IResourceComponentsProps> = () => {
  const [form] = Form.useForm<HeroFormValues>();
  const {
    mutate,
    mutation: { isPending },
  } = useCreate();
  const go = useGo();

  const [abilityValue, setAbilityValue] = React.useState('{}');
  const [deckCardsValue, setDeckCardsValue] = React.useState('[]');
  const [propertiesValue, setPropertiesValue] = React.useState('{}');
  const [sidekicksValue, setSidekicksValue] = React.useState('[]');
  const [additionalMinisValue, setAdditionalMinisValue] = React.useState('[]');

  const onFinish = (values: HeroFormValues) => {
    const jsonFields: Array<[string, string]> = [
      ['Ability', abilityValue],
      ['Deck Cards', deckCardsValue],
      ['Properties', propertiesValue],
      ['Sidekicks', sidekicksValue],
      ['Additional Minis', additionalMinisValue],
    ];
    for (const [label, value] of jsonFields) {
      try {
        JSON.parse(value);
      } catch {
        message.error(`Invalid JSON in "${label}" field`);
        return;
      }
    }

    mutate(
      {
        resource: 'heroes',
        values: {
          ...values,
          ability: JSON.stringify(JSON.parse(abilityValue)),
          deckCards: JSON.stringify(JSON.parse(deckCardsValue)),
          properties: JSON.stringify(JSON.parse(propertiesValue)),
          sidekicks: JSON.stringify(JSON.parse(sidekicksValue)),
          additionalMinis: JSON.stringify(JSON.parse(additionalMinisValue)),
        },
      },
      {
        onSuccess: () => {
          message.success('Hero created successfully');
          go({ to: { resource: 'heroes', action: 'list' } });
        },
        onError: (error) => {
          message.error(`Error: ${formatErrorMessage(error)}`);
        },
      },
    );
  };

  return (
    <div style={{ padding: 24 }}>
      <h1>Create Hero</h1>
      <Form<HeroFormValues> form={form} layout="vertical" onFinish={onFinish} initialValues={{ hasTokens: false }}>
        <Form.Item
          label="Name"
          name="name"
          rules={[{ required: true, message: 'Please input hero name!' }]}
        >
          <Input placeholder="Enter hero name" />
        </Form.Item>

        <Form.Item
          label="Name (English)"
          name="nameEn"
          rules={[{ required: true, message: 'Please input English name!' }]}
        >
          <Input placeholder="Enter English name" />
        </Form.Item>

        <Form.Item
          label="Name (Russian)"
          name="nameRu"
          rules={[{ required: true, message: 'Please input Russian name!' }]}
        >
          <Input placeholder="Enter Russian name" />
        </Form.Item>

        <Form.Item
          label="Set"
          name="set"
          rules={[{ required: true, message: 'Please input a set!' }]}
        >
          <Input placeholder="Enter set name" />
        </Form.Item>

        <Form.Item
          label="Health"
          name="health"
          rules={[{ required: true, message: 'Please input health!' }]}
        >
          <InputNumber min={1} max={30} style={{ width: '100%' }} placeholder="Enter health points" />
        </Form.Item>

        <Form.Item label="Movement" name="movement">
          <InputNumber min={1} max={6} style={{ width: '100%' }} placeholder="Enter movement value (e.g., 2)" />
        </Form.Item>

        <Form.Item label="Color" name="color">
          <Input placeholder="Enter hex color (e.g., #4a7c59)" />
        </Form.Item>

        <Form.Item
          label="Fighter Type"
          name="fighterType"
          rules={[{ required: true, message: 'Please select fighter type!' }]}
        >
          <Select placeholder="Select fighter type">
            {FIGHTER_TYPES.map((type) => (
              <Option key={type} value={type}>
                {type}
              </Option>
            ))}
          </Select>
        </Form.Item>

        <Form.Item label="Has Tokens" name="hasTokens" valuePropName="checked">
          <Switch />
        </Form.Item>

        <Divider />

        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <div>
            <Typography.Text strong>Ability (JSON)</Typography.Text>
            <div style={{ marginTop: 8 }}>
              <JsonEditor value={abilityValue} onChange={(v) => setAbilityValue(v || '{}')} height="300px" />
            </div>
          </div>

          <div>
            <Typography.Text strong>Deck Cards (JSON Array)</Typography.Text>
            <div style={{ marginTop: 8 }}>
              <JsonEditor value={deckCardsValue} onChange={(v) => setDeckCardsValue(v || '[]')} height="300px" />
            </div>
          </div>

          <div>
            <Typography.Text strong>Properties (JSON)</Typography.Text>
            <div style={{ marginTop: 8 }}>
              <JsonEditor value={propertiesValue} onChange={(v) => setPropertiesValue(v || '{}')} height="300px" />
            </div>
          </div>

          <div>
            <Typography.Text strong>Sidekicks (JSON Array)</Typography.Text>
            <div style={{ marginTop: 8 }}>
              <JsonEditor value={sidekicksValue} onChange={(v) => setSidekicksValue(v || '[]')} height="220px" />
            </div>
          </div>

          <div>
            <Typography.Text strong>Additional Minis (JSON Array)</Typography.Text>
            <div style={{ marginTop: 8 }}>
              <JsonEditor value={additionalMinisValue} onChange={(v) => setAdditionalMinisValue(v || '[]')} height="180px" />
            </div>
          </div>
        </Space>

        <Divider />

        <Form.Item label="Card Back URL" name="imageUrl">
          <Input placeholder="Enter card back image URL" />
        </Form.Item>

        <Form.Item label="Avatar URL" name="avatarUrl">
          <Input placeholder="Enter avatar URL" />
        </Form.Item>

        <Form.Item label="Character Card URL" name="characterCardUrl">
          <Input placeholder="Enter character card image URL" />
        </Form.Item>

        <Form.Item label="Mini Model URL" name="miniModelUrl">
          <Input placeholder="Enter mini model URL" />
        </Form.Item>

        <Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={isPending}>
              Save
            </Button>
            <Button onClick={() => go({ to: { resource: 'heroes', action: 'list' } })}>
              Cancel
            </Button>
          </Space>
        </Form.Item>
      </Form>
    </div>
  );
};
