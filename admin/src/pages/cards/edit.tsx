import React from 'react';
import { type IResourceComponentsProps, useOne, useUpdate, useGo } from '@refinedev/core';
import { useParams } from 'react-router-dom';
import { Alert, Form, Input, InputNumber, Select, Divider, message, Typography, Space, Button, Spin } from 'antd';
import { JsonEditor } from '../../components/common/JsonEditor';
import { dataProvider, type AdminCardListItem, type AdminHeroListItem } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';

const { Option } = Select;
const { TextArea } = Input;

// Contract 2.2: canonical backend CardType enum (no invalid 'MANEUVER')
const CARD_TYPES = ['ATTACK', 'DEFENSE', 'VERSATILE', 'SCHEME', 'UNIVERSAL'] as const;

interface CardDetail extends AdminCardListItem {
  effects?: string | Record<string, unknown> | unknown[] | null;
  text?: string | null;
  textEn?: string | null;
  textRu?: string | null;
  effectAfter?: string | null;
  effectDuring?: string | null;
  effectBoost?: string | null;
  effectImmediately?: string | null;
  effectOngoing?: string | null;
}

interface CardEditFormValues {
  name: string;
  nameEn: string;
  nameRu: string;
  heroId: string;
  cardType: string;
  subType?: string | null;
  bannerName?: string | null;
  attackValue?: number | null;
  defenseValue?: number | null;
  boostValue?: number | null;
  count: number;
  imageUrl?: string | null;
  imageUrlRu?: string | null;
  effectImmediately?: string | null;
  effectDuring?: string | null;
  effectAfter?: string | null;
  effectOngoing?: string | null;
  effectBoost?: string | null;
  text?: string | null;
  textEn?: string | null;
  textRu?: string | null;
}

export const CardEdit: React.FC<IResourceComponentsProps> = () => {
  const [form] = Form.useForm<CardEditFormValues>();
  const go = useGo();
  const { id } = useParams<{ id: string }>();
  const {
    result: cardData,
    query: { isLoading: cardLoading, isError: cardIsError, error: cardError },
  } = useOne<CardDetail>({
    resource: 'cards',
    id: id ?? '',
    queryOptions: { enabled: Boolean(id) },
  });
  const { mutate } = useUpdate();
  const [isMutating, setIsMutating] = React.useState(false);

  const [cardType, setCardType] = React.useState<string>('ATTACK');
  const [effectsValue, setEffectsValue] = React.useState('[]');
  const [heroOptions, setHeroOptions] = React.useState<{ value: string; label: string }[]>([]);
  const [heroesLoading, setHeroesLoading] = React.useState(false);

  React.useEffect(() => {
    let cancelled = false;
    const fetchHeroes = async () => {
      setHeroesLoading(true);
      try {
        const res = await dataProvider.getList<AdminHeroListItem>({
          resource: 'heroes',
          pagination: { currentPage: 1, pageSize: 200 },
          sorters: [{ field: 'name', order: 'asc' }],
        });

        if (!cancelled) {
          setHeroOptions(
            res.data.map((hero) => ({
              value: hero.id,
              label: hero.name,
            })),
          );
        }
      } catch (error) {
        console.error('[CardEdit] Error fetching heroes:', error);
        if (!cancelled) {
          message.error(`Failed to load heroes: ${formatErrorMessage(error)}`);
        }
      } finally {
        if (!cancelled) {
          setHeroesLoading(false);
        }
      }
    };
    void fetchHeroes();
    return () => {
      cancelled = true;
    };
  }, []);

  React.useEffect(() => {
    if (cardData) {
      form.setFieldsValue(cardData);
      setCardType(cardData.cardType || 'ATTACK');
      if (cardData.effects) {
        if (typeof cardData.effects === 'string') {
          try {
            const parsed: unknown = JSON.parse(cardData.effects);
            setEffectsValue(JSON.stringify(parsed, null, 2));
          } catch {
            setEffectsValue(cardData.effects);
          }
        } else {
          setEffectsValue(JSON.stringify(cardData.effects, null, 2));
        }
      } else {
        setEffectsValue('[]');
      }
    }
  }, [cardData, form]);

  const handleCardTypeChange = (value: string) => {
    setCardType(value);
  };

  const handleEffectsChange = (value: string | undefined) => {
    setEffectsValue(value || '[]');
  };

  const supportsAttack = cardType === 'ATTACK' || cardType === 'VERSATILE' || cardType === 'UNIVERSAL';
  const supportsDefense = cardType === 'DEFENSE' || cardType === 'VERSATILE' || cardType === 'UNIVERSAL';

  const onFinish = (values: CardEditFormValues) => {
    if (!id) {
      message.error('Card ID is missing');
      return;
    }

    try {
      const effectsParsed: unknown = JSON.parse(effectsValue);
      const effectsString = JSON.stringify(effectsParsed);

      setIsMutating(true);
      mutate(
        {
          resource: 'cards',
          id,
          values: {
            ...values,
            // Explicitly clear unmounted combat values when switching cardType (e.g. VERSATILE -> SCHEME; AUD-P1-13)
            attackValue: supportsAttack ? values.attackValue ?? null : null,
            defenseValue: supportsDefense ? values.defenseValue ?? null : null,
            effects: effectsString,
          },
        },
        {
          onSuccess: () => {
            message.success('Card updated successfully');
            setIsMutating(false);
          },
          onError: (error) => {
            setIsMutating(false);
            message.error(`Error: ${formatErrorMessage(error)}`);
          },
        },
      );
    } catch {
      message.error('Invalid JSON in effects field');
    }
  };

  if (cardLoading && !cardData) {
    return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  }

  if (cardIsError && !cardData) {
    return (
      <div style={{ padding: 24 }}>
        <Alert
          type="error"
          showIcon
          message="Failed to load card"
          description={formatErrorMessage(cardError)}
          style={{ marginBottom: 16 }}
        />
        <Button onClick={() => go({ to: { resource: 'cards', action: 'list' } })}>Back to List</Button>
      </div>
    );
  }

  return (
    <div style={{ padding: 24 }}>
      <h1>Edit Card</h1>
      <Form form={form} layout="vertical" onFinish={onFinish}>
        <Form.Item
          label="Name"
          name="name"
          rules={[{ required: true, message: 'Please input card name!' }]}
        >
          <Input placeholder="Enter card name" />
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
          label="Hero"
          name="heroId"
          rules={[{ required: true, message: 'Please select a hero!' }]}
        >
          <Select
            placeholder="Select hero"
            showSearch
            loading={heroesLoading}
            options={heroOptions}
            filterOption={(input, option) =>
              (option?.label ?? '').toLowerCase().includes(input.toLowerCase())
            }
          />
        </Form.Item>

        <Form.Item
          label="Card Type"
          name="cardType"
          rules={[{ required: true, message: 'Please select card type!' }]}
        >
          <Select placeholder="Select card type" onChange={handleCardTypeChange}>
            {CARD_TYPES.map((type) => (
              <Option key={type} value={type}>
                {type}
              </Option>
            ))}
          </Select>
        </Form.Item>

        <Form.Item label="Sub Type" name="subType">
          <Input placeholder="Enter sub type (optional)" />
        </Form.Item>

        <Form.Item label="Banner Name" name="bannerName">
          <Input placeholder="Enter banner name (e.g., Daredevil, Any, Actor)" />
        </Form.Item>

        {supportsAttack && (
          <Form.Item
            label="Attack Value"
            name="attackValue"
            rules={[{ required: cardType !== 'UNIVERSAL', message: 'Please input attack value!' }]}
          >
            <InputNumber min={0} max={20} style={{ width: '100%' }} placeholder="Enter attack value" />
          </Form.Item>
        )}

        {supportsDefense && (
          <Form.Item
            label="Defense Value"
            name="defenseValue"
            rules={[{ required: cardType !== 'UNIVERSAL', message: 'Please input defense value!' }]}
          >
            <InputNumber min={0} max={20} style={{ width: '100%' }} placeholder="Enter defense value" />
          </Form.Item>
        )}

        <Form.Item label="Boost Value" name="boostValue">
          <InputNumber min={0} max={10} style={{ width: '100%' }} placeholder="Enter boost value (optional)" />
        </Form.Item>

        <Form.Item
          label="Count"
          name="count"
          rules={[{ required: true, message: 'Please input card count!' }]}
        >
          <InputNumber min={1} max={10} style={{ width: '100%' }} placeholder="Enter card count in deck" />
        </Form.Item>

        <Divider />

        <Form.Item label="Image URL (EN)" name="imageUrl">
          <Input placeholder="Enter English image URL" />
        </Form.Item>

        <Form.Item label="Image URL (RU)" name="imageUrlRu">
          <Input placeholder="Enter Russian image URL" />
        </Form.Item>

        <Divider />

        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <Typography.Text strong>Effects (JSON Array)</Typography.Text>
          <JsonEditor value={effectsValue} onChange={handleEffectsChange} height="300px" />
        </Space>

        <Divider />

        <Space direction="vertical" style={{ width: '100%' }} size="middle">
          <Typography.Text strong>Detailed Effects (Optional)</Typography.Text>

          <Form.Item label="Effect Immediately" name="effectImmediately">
            <TextArea rows={2} placeholder="Enter immediate effect text" />
          </Form.Item>

          <Form.Item label="Effect During Combat" name="effectDuring">
            <TextArea rows={2} placeholder="Enter during combat effect text" />
          </Form.Item>

          <Form.Item label="Effect After Attack/Defense" name="effectAfter">
            <TextArea rows={2} placeholder="Enter after attack/defense effect text" />
          </Form.Item>

          <Form.Item label="Effect Ongoing" name="effectOngoing">
            <TextArea rows={2} placeholder="Enter ongoing effect text" />
          </Form.Item>

          <Form.Item label="Effect Boost" name="effectBoost">
            <TextArea rows={2} placeholder="Enter boost effect text" />
          </Form.Item>
        </Space>

        <Divider />

        <Form.Item label="Description" name="text">
          <TextArea rows={4} placeholder="Enter card description" />
        </Form.Item>

        <Form.Item label="Description (English)" name="textEn">
          <TextArea rows={4} placeholder="Enter card description in English" />
        </Form.Item>

        <Form.Item label="Description (Russian)" name="textRu">
          <TextArea rows={4} placeholder="Enter card description in Russian" />
        </Form.Item>

        <Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={isMutating}>
              Save
            </Button>
            <Button onClick={() => go({ to: { resource: 'cards', action: 'list' } })}>
              Cancel
            </Button>
          </Space>
        </Form.Item>
      </Form>
    </div>
  );
};
