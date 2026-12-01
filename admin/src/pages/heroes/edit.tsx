import React from 'react';
import { type IResourceComponentsProps, useGo, useInvalidate } from '@refinedev/core';
import { Alert, Form, Input, InputNumber, Select, Switch, Divider, message, Typography, Space, Button, Spin } from 'antd';
import { useParams } from 'react-router-dom';
import { dataProvider, type AdminHeroDetail } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';
import { JsonEditor } from '../../components/common/JsonEditor';

const { Option } = Select;

const FIGHTER_TYPES = ['HERO', 'SIDEKICK', 'VILLAIN', 'MINION', 'HUGE'] as const;

const toPrettyJson = (value: unknown, fallback: string): string => {
  try {
    const parsed = typeof value === 'string' ? JSON.parse(value) : value;
    if (parsed === null || parsed === undefined) return fallback;
    return JSON.stringify(parsed, null, 2);
  } catch {
    return typeof value === 'string' ? value : fallback;
  }
};

interface HeroEditFormValues {
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  health: number;
  fighterType: string;
  movement?: number | null;
  color?: string | null;
  hasTokens?: boolean;
  imageUrl?: string | null;
  avatarUrl?: string | null;
  characterCardUrl?: string | null;
  miniModelUrl?: string | null;
}

export const HeroEdit: React.FC<IResourceComponentsProps> = () => {
  const [form] = Form.useForm<HeroEditFormValues>();
  const go = useGo();
  const invalidate = useInvalidate();
  const { id } = useParams<{ id: string }>();
  const [heroData, setHeroData] = React.useState<AdminHeroDetail | null>(null);
  const [isLoading, setIsLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [isUpdating, setIsUpdating] = React.useState(false);

  const [abilityValue, setAbilityValue] = React.useState('{}');
  const [deckCardsValue, setDeckCardsValue] = React.useState('[]');
  const [propertiesValue, setPropertiesValue] = React.useState('{}');
  const [sidekicksValue, setSidekicksValue] = React.useState('[]');
  const [additionalMinisValue, setAdditionalMinisValue] = React.useState('[]');

  React.useEffect(() => {
    if (!id) return;
    let cancelled = false;
    setIsLoading(true);
    setError(null);

    dataProvider
      .getOne<AdminHeroDetail>({ resource: 'heroes', id })
      .then(({ data: hero }) => {
        if (cancelled) return;
        if (!hero) {
          setError('No hero data returned');
          return;
        }
        setHeroData(hero);
        form.setFieldsValue({
          name: hero.name,
          nameEn: hero.nameEn,
          nameRu: hero.nameRu,
          set: hero.set,
          health: hero.health,
          fighterType: hero.fighterType,
          movement: hero.movement ?? undefined,
          color: hero.color ?? undefined,
          hasTokens: Boolean(hero.hasTokens),
          imageUrl: hero.imageUrl ?? undefined,
          avatarUrl: hero.avatarUrl ?? undefined,
          characterCardUrl: hero.characterCardUrl ?? undefined,
          miniModelUrl: hero.miniModelUrl ?? undefined,
        });
        setAbilityValue(toPrettyJson(hero.ability, '{}'));
        setDeckCardsValue(toPrettyJson(hero.deckCards, '[]'));
        setPropertiesValue(toPrettyJson(hero.properties, '{}'));
        setSidekicksValue(toPrettyJson(hero.sidekicks, '[]'));
        setAdditionalMinisValue(toPrettyJson(hero.additionalMinis, '[]'));
      })
      .catch((err) => {
        if (cancelled) return;
        console.error('[HeroEdit] Fetch error:', err);
        setError(formatErrorMessage(err, 'Failed to fetch hero'));
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [id, form]);

  const toCompactJson = (value: string, label: string): string | null => {
    try {
      return JSON.stringify(JSON.parse(value));
    } catch {
      message.error(`Invalid JSON in "${label}" field`);
      return null;
    }
  };

  const onFinish = (values: HeroEditFormValues) => {
    if (!id) {
      message.error('No hero ID provided');
      return;
    }

    const ability = toCompactJson(abilityValue, 'Ability');
    if (ability === null) return;
    const deckCards = toCompactJson(deckCardsValue, 'Deck Cards');
    if (deckCards === null) return;
    const properties = toCompactJson(propertiesValue, 'Properties');
    if (properties === null) return;
    const sidekicks = toCompactJson(sidekicksValue, 'Sidekicks');
    if (sidekicks === null) return;
    const additionalMinis = toCompactJson(additionalMinisValue, 'Additional Minis');
    if (additionalMinis === null) return;

    setIsUpdating(true);

    dataProvider
      .update({
        resource: 'heroes',
        id,
        variables: {
          ...values,
          ability,
          deckCards,
          properties,
          sidekicks,
          additionalMinis,
        },
      })
      .then(() => {
        message.success('Hero updated successfully');
        invalidate({ resource: 'heroes', invalidates: ['list', 'detail'] });
      })
      .catch((err) => {
        console.error('[HeroEdit] Update error:', err);
        message.error(`Error: ${formatErrorMessage(err)}`);
      })
      .finally(() => {
        setIsUpdating(false);
      });
  };

  if (isLoading) {
    return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  }

  if (error && !heroData) {
    return (
      <div style={{ padding: 24 }}>
        <Alert
          type="error"
          showIcon
          message="Error loading hero"
          description={error}
          style={{ marginBottom: 16 }}
        />
        <Button onClick={() => go({ to: { resource: 'heroes', action: 'list' } })}>
          Back to List
        </Button>
      </div>
    );
  }

  return (
    <div style={{ padding: 24 }}>
      <h1>Edit Hero</h1>
      <Form<HeroEditFormValues> form={form} layout="vertical" onFinish={onFinish}>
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
          <InputNumber min={1} max={6} style={{ width: '100%' }} placeholder="Enter movement value" />
        </Form.Item>

        <Form.Item label="Color" name="color">
          <Input placeholder="Enter hex color" />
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
            <Button type="primary" htmlType="submit" loading={isUpdating}>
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
