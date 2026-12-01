import { Show } from '@refinedev/antd';
import { type IResourceComponentsProps, useShow } from '@refinedev/core';
import { Typography, Space, Tag, Image, Descriptions, Divider, Card as AntCard, Row, Col } from 'antd';
import type {
  AdminCardDto,
  AdminHeroDto,
  HeroAbilityJson,
  HeroAdditionalMiniJson,
  HeroSidekickJson,
} from '../../types/graphql';
import { HeroArtHubPanel } from './artHub';

const { Title, Text, Paragraph } = Typography;

const parseJson = (value: unknown): unknown => {
  if (value == null) return null;
  if (typeof value !== 'string') return value;
  try {
    return JSON.parse(value) as unknown;
  } catch {
    return value;
  }
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const asAbility = (value: unknown): HeroAbilityJson | null =>
  isRecord(value) ? (value as HeroAbilityJson) : null;

const asSidekicks = (value: unknown): HeroSidekickJson[] =>
  Array.isArray(value) ? value.filter(isRecord).map((item) => item as HeroSidekickJson) : [];

const asAdditionalMinis = (value: unknown): HeroAdditionalMiniJson[] =>
  Array.isArray(value) ? value.filter(isRecord).map((item) => item as HeroAdditionalMiniJson) : [];

const cardTypeColor = (type?: string) =>
  type === 'ATTACK'
    ? 'red'
    : type === 'DEFENSE'
      ? 'blue'
      : type === 'VERSATILE'
        ? 'purple'
        : type === 'SCHEME'
          ? 'green'
          : 'orange';

export const HeroShow: React.FC<IResourceComponentsProps> = () => {
  const { query, result } = useShow<AdminHeroDto>();
  const data = result;

  const rawAbility = parseJson(data?.ability);
  const abilityObj = asAbility(rawAbility);
  const sidekicks = asSidekicks(parseJson(data?.sidekicks));
  const additionalMinis = asAdditionalMinis(parseJson(data?.additionalMinis));
  const deckCards = parseJson(data?.deckCards);
  const properties = parseJson(data?.properties);
  const cards: AdminCardDto[] = data?.cards ?? [];

  return (
    <Show isLoading={query.isLoading}>
      <Space direction="vertical" style={{ width: '100%' }} size="large">
        <div>
          <Title level={3} style={{ marginBottom: 0 }}>{data?.name || 'Hero'}</Title>
          <Text type="secondary">
            {data?.nameEn} / {data?.nameRu}
          </Text>
        </div>

        <Space size="large" align="start" wrap>
          {data?.imageUrl && (
            <div>
              <Text type="secondary">Image</Text>
              <br />
              <Image src={data.imageUrl} alt={data.name} style={{ maxWidth: 300, borderRadius: 8 }} />
            </div>
          )}
          {data?.characterCardUrl && (
            <div>
              <Text type="secondary">Character Card</Text>
              <br />
              <Image src={data.characterCardUrl} alt={`${data.name} character card`} style={{ maxWidth: 300, borderRadius: 8 }} />
            </div>
          )}
          {data?.avatarUrl && (
            <div>
              <Text type="secondary">Avatar</Text>
              <br />
              <Image src={data.avatarUrl} alt={`${data.name} avatar`} width={100} style={{ borderRadius: 50 }} />
            </div>
          )}
        </Space>

        <Descriptions bordered column={1} size="small">
          <Descriptions.Item label="ID">{data?.id || '-'}</Descriptions.Item>
          <Descriptions.Item label="Set">
            <Tag color="blue">{data?.set || '-'}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="Health">
            <Tag color={(data?.health ?? 0) > 20 ? 'green' : (data?.health ?? 0) > 10 ? 'orange' : 'red'}>
              {data?.health ?? '-'} HP
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="Movement">{data?.movement ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="Fighter Type">
            <Tag color={data?.fighterType === 'HERO' ? 'purple' : data?.fighterType === 'MINION' ? 'blue' : 'orange'}>
              {data?.fighterType || '-'}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="Color">
            {data?.color ? (
              <Space>
                <span
                  style={{
                    display: 'inline-block',
                    width: 16,
                    height: 16,
                    borderRadius: 4,
                    background: data.color,
                    border: '1px solid #d9d9d9',
                    verticalAlign: 'middle',
                  }}
                />
                <Text code>{data.color}</Text>
              </Space>
            ) : (
              '-'
            )}
          </Descriptions.Item>
          <Descriptions.Item label="Has Tokens">
            <Tag color={data?.hasTokens ? 'green' : 'default'}>{data?.hasTokens ? 'Yes' : 'No'}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="Mini Model (3D)">
            {data?.miniModelUrl ? (
              <a href={data.miniModelUrl} target="_blank" rel="noreferrer">
                {data.miniModelUrl}
              </a>
            ) : (
              '-'
            )}
          </Descriptions.Item>
          <Descriptions.Item label="Created At">
            {data?.createdAt ? new Date(data.createdAt).toLocaleString() : '-'}
          </Descriptions.Item>
          <Descriptions.Item label="Updated At">
            {data?.updatedAt ? new Date(data.updatedAt).toLocaleString() : '-'}
          </Descriptions.Item>
        </Descriptions>

        <HeroArtHubPanel heroName={data?.name} />

        {rawAbility != null && rawAbility !== '' && (
          <>
            <Divider />
            <div>
              <Title level={4}>Ability</Title>
              {abilityObj ? (
                <AntCard size="small">
                  <Space direction="vertical" size="small" style={{ width: '100%' }}>
                    {abilityObj.name && <Text strong>{abilityObj.name}</Text>}
                    <Space size="small" wrap>
                      {abilityObj.type && <Tag color="purple">{abilityObj.type}</Tag>}
                      {abilityObj.timing && <Tag color="cyan">{abilityObj.timing}</Tag>}
                    </Space>
                    {(abilityObj.description || abilityObj.text) && (
                      <Paragraph style={{ marginBottom: 0 }}>{abilityObj.description || abilityObj.text}</Paragraph>
                    )}
                    {abilityObj.effect &&
                      typeof abilityObj.effect === 'string' &&
                      abilityObj.effect !== (abilityObj.description || abilityObj.text) && (
                        <Text type="secondary">{abilityObj.effect}</Text>
                      )}
                    <details>
                      <summary style={{ cursor: 'pointer', color: '#888' }}>Raw JSON</summary>
                      <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 6, overflow: 'auto' }}>
                        {JSON.stringify(abilityObj, null, 2)}
                      </pre>
                    </details>
                  </Space>
                </AntCard>
              ) : (
                <Paragraph>{String(rawAbility)}</Paragraph>
              )}
            </div>
          </>
        )}

        {sidekicks.length > 0 && (
          <>
            <Divider />
            <div>
              <Title level={4}>Sidekicks ({sidekicks.length})</Title>
              <Row gutter={[12, 12]}>
                {sidekicks.map((sk, i) => (
                  <Col key={i} xs={24} sm={12} md={8}>
                    <AntCard size="small">
                      <Space align="start">
                        {sk.avatarUrl && (
                          <Image src={sk.avatarUrl} alt={sk.name ?? `Sidekick ${i + 1}`} width={48} style={{ borderRadius: 24 }} />
                        )}
                        <Space direction="vertical" size={2}>
                          <Text strong>{sk.name || `Sidekick ${i + 1}`}</Text>
                          <Space size="small" wrap>
                            {sk.health != null && <Tag color="red">{sk.health} HP</Tag>}
                            {sk.movement != null && <Tag color="blue">Move {sk.movement}</Tag>}
                            {sk.attackType && <Tag color="orange">{sk.attackType}</Tag>}
                            {sk.count != null && <Tag>x{sk.count}</Tag>}
                          </Space>
                        </Space>
                      </Space>
                    </AntCard>
                  </Col>
                ))}
              </Row>
            </div>
          </>
        )}

        {additionalMinis.length > 0 && (
          <>
            <Divider />
            <div>
              <Title level={4}>Additional Minis ({additionalMinis.length})</Title>
              <Space size="middle" wrap>
                {additionalMinis.map((mini, i) => (
                  <Space key={i} direction="vertical" size={2}>
                    {mini.imageUrl && (
                      <Image src={mini.imageUrl} alt={`Mini ${i + 1}`} width={100} style={{ borderRadius: 8 }} />
                    )}
                    {mini.modelUrl && (
                      <a href={mini.modelUrl} target="_blank" rel="noreferrer">
                        3D model
                      </a>
                    )}
                  </Space>
                ))}
              </Space>
            </div>
          </>
        )}

        {cards.length > 0 && (
          <>
            <Divider />
            <div>
              <Title level={4}>
                Cards ({cards.length} unique, {cards.reduce((sum, c) => sum + (c.count || 0), 0)} total)
              </Title>
              <Row gutter={[12, 12]}>
                {cards.map((card) => (
                  <Col key={card.id} xs={24} md={12}>
                    <AntCard
                      size="small"
                      style={{ height: '100%', cursor: 'pointer' }}
                      onClick={() => window.open(`/cards/show/${card.id}`, '_blank')}
                    >
                      <Space align="start" style={{ width: '100%' }}>
                        {(card.imageUrlRu || card.imageUrl) && (
                          <span onClick={(e) => e.stopPropagation()}>
                            <Image
                              src={card.imageUrlRu || card.imageUrl || undefined}
                              alt={card.name}
                              width={70}
                              style={{ borderRadius: 4 }}
                            />
                          </span>
                        )}
                        <Space direction="vertical" size={2} style={{ flex: 1 }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                            <Text strong>{card.name}</Text>
                            <Tag color={cardTypeColor(card.cardType)}>
                              {card.cardType} x{card.count}
                            </Tag>
                          </div>
                          {card.bannerName && <Text type="secondary">{card.bannerName}</Text>}
                          {(card.attackValue != null || card.defenseValue != null || card.boostValue != null) && (
                            <Text type="secondary">
                              {card.attackValue != null && `⚔️ ${card.attackValue} `}
                              {card.defenseValue != null && `🛡️ ${card.defenseValue} `}
                              {card.boostValue != null && `⬆️ ${card.boostValue}`}
                            </Text>
                          )}
                          {(card.textRu || card.text || card.textEn) && (
                            <Text type="secondary" style={{ display: 'block', marginTop: 4 }}>
                              {card.textRu || card.text || card.textEn}
                            </Text>
                          )}
                        </Space>
                      </Space>
                    </AntCard>
                  </Col>
                ))}
              </Row>
            </div>
          </>
        )}

        {deckCards != null && deckCards !== '' && (
          <>
            <Divider />
            <div>
              <Title level={4}>Deck Cards (raw)</Title>
              <pre style={{ background: '#f5f5f5', padding: 16, borderRadius: 6, overflow: 'auto' }}>
                {typeof deckCards === 'string' ? deckCards : JSON.stringify(deckCards, null, 2)}
              </pre>
            </div>
          </>
        )}

        {properties != null && properties !== '' && (
          <>
            <Divider />
            <div>
              <Title level={4}>Properties</Title>
              <pre style={{ background: '#f5f5f5', padding: 16, borderRadius: 6, overflow: 'auto' }}>
                {typeof properties === 'string' ? properties : JSON.stringify(properties, null, 2)}
              </pre>
            </div>
          </>
        )}
      </Space>
    </Show>
  );
};
