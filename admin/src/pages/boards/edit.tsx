import React from 'react';
import { type IResourceComponentsProps, useGo, useInvalidate } from '@refinedev/core';
import { AutoComplete, Form, Input, InputNumber, Divider, message, Typography, Space, Button, Spin, Tabs, Alert } from 'antd';
import { useParams } from 'react-router-dom';
import { dataProvider, type AdminBoardDetail } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';
import { JsonEditor } from '../../components/common/JsonEditor';

const SUGGESTED_SETS = [
  'Battle of Legends, Volume One',
  'Battle of Legends, Volume Two',
  'Cobble & Fog',
  'Robin Hood vs. Bigfoot',
  'Redemption Row',
  'Битва легенд. Том первый',
  'Битва легенд. Том второй',
  'Битва легенд. Том третий',
  'Спецвыпуск',
];

interface BoardEditFormValues {
  name: string;
  nameEn: string;
  nameRu: string;
  set: string;
  width: number;
  height: number;
  imageUrl?: string | null;
  imageUrlDark?: string | null;
}

// JSON-поля приходят с бэкенда сериализованными строками — парсим и
// форматируем для редактора; null/невалидное значение -> fallback.
const toPretty = (value: unknown, fallback: string): string => {
  if (value === null || value === undefined) return fallback;
  try {
    const parsed = typeof value === 'string' ? JSON.parse(value) : value;
    return JSON.stringify(parsed, null, 2);
  } catch {
    return typeof value === 'string' ? value : fallback;
  }
};

/**
 * ENV-MAPS: доска с топологией оригинальной карты (хотя бы одна клетка несёт
 * массив links — граф пространств, по которому играет движок). Её клетки
 * генерируются tools/art/board_topology.py и сидятся
 * backend/prisma/seed-env-map-boards.ts; ручная правка в этом редакторе
 * (шаблон, width/height, JSON) рвёт граф — такая доска только для чтения.
 */
const boardHasTopology = (cells: unknown): boolean => {
  let value: unknown = cells;
  for (let i = 0; i < 2 && typeof value === 'string'; i++) {
    try {
      value = JSON.parse(value);
    } catch {
      return false;
    }
  }
  return (
    Array.isArray(value) &&
    value.some((cell) => cell !== null && typeof cell === 'object' && Array.isArray((cell as { links?: unknown }).links))
  );
};

export const BoardEdit: React.FC<IResourceComponentsProps> = () => {
  const [form] = Form.useForm<BoardEditFormValues>();
  const go = useGo();
  const invalidate = useInvalidate();
  const { id } = useParams<{ id: string }>();
  const [boardData, setBoardData] = React.useState<AdminBoardDetail | null>(null);
  const [isLoading, setIsLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const [isUpdating, setIsUpdating] = React.useState(false);

  const [cellsValue, setCellsValue] = React.useState('[]');
  const [featuresValue, setFeaturesValue] = React.useState('{}');
  const topologyLocked = boardHasTopology(boardData?.cells);

  React.useEffect(() => {
    if (!id) return;
    let cancelled = false;
    setIsLoading(true);
    setError(null);

    dataProvider
      .getOne<AdminBoardDetail>({ resource: 'boards', id })
      .then(({ data: board }) => {
        if (cancelled) return;
        if (!board) {
          setError('No board data returned');
          return;
        }
        setBoardData(board);
        form.setFieldsValue({
          name: board.name,
          nameEn: board.nameEn,
          nameRu: board.nameRu,
          set: board.set,
          width: board.width,
          height: board.height,
          imageUrl: board.imageUrl ?? undefined,
          imageUrlDark: board.imageUrlDark ?? undefined,
        });
        setCellsValue(toPretty(board.cells, '[]'));
        setFeaturesValue(toPretty(board.features, '{}'));
      })
      .catch((err) => {
        if (cancelled) return;
        console.error('[BoardEdit] Fetch error:', err);
        setError(formatErrorMessage(err, 'Failed to fetch board'));
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [id, form]);

  const handleCellsChange = (value: string | undefined) => {
    setCellsValue(value || '[]');
  };

  const handleFeaturesChange = (value: string | undefined) => {
    setFeaturesValue(value || '{}');
  };

  const onFinish = (values: BoardEditFormValues) => {
    if (!id) {
      message.error('No board ID provided');
      return;
    }
    if (topologyLocked) {
      message.error('Original-map topology board is read-only');
      return;
    }

    let cells: string;
    let features: string;
    try {
      cells = JSON.stringify(JSON.parse(cellsValue));
    } catch {
      message.error('Invalid JSON in Cells field');
      return;
    }
    try {
      features = JSON.stringify(JSON.parse(featuresValue));
    } catch {
      message.error('Invalid JSON in Features field');
      return;
    }

    setIsUpdating(true);

    dataProvider
      .update({
        resource: 'boards',
        id,
        variables: {
          ...values,
          cells,
          features,
        },
      })
      .then(() => {
        message.success('Board updated successfully');
        invalidate({ resource: 'boards', invalidates: ['list', 'detail'] });
      })
      .catch((err) => {
        console.error('[BoardEdit] Update error:', err);
        message.error(`Error: ${formatErrorMessage(err)}`);
      })
      .finally(() => {
        setIsUpdating(false);
      });
  };

  const cellsTemplate = {
    cells: [
      {
        x: 0,
        y: 0,
        type: 'normal',
        zone: 'p1-start',
        connections: ['right', 'down'],
      },
    ],
    features: {
      secretPassages: [],
      doors: [],
      highGround: [],
    },
  };

  const loadTemplate = () => {
    setCellsValue(JSON.stringify(cellsTemplate.cells, null, 2));
    setFeaturesValue(JSON.stringify(cellsTemplate.features, null, 2));
  };

  if (isLoading) {
    return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  }

  if (error && !boardData) {
    return (
      <div style={{ padding: 24, textAlign: 'center' }}>
        <h3>Error loading board</h3>
        <p>{error}</p>
        <Button onClick={() => go({ to: { resource: 'boards', action: 'list' } })}>
          Back to List
        </Button>
      </div>
    );
  }

  return (
    <div style={{ padding: 24 }}>
      <h1>Edit Board</h1>
      {topologyLocked && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message="Original-map topology board — read-only"
          description="Cells carry links (the graph of spaces the game engine plays on). Editing here would break the graph: regenerate the fixture with tools/art/board_topology.py and reseed with backend/prisma/seed-env-map-boards.ts."
        />
      )}
      <Form form={form} layout="vertical" onFinish={onFinish} disabled={topologyLocked}>
        <Form.Item
          label="Name"
          name="name"
          rules={[{ required: true, message: 'Please input board name!' }]}
        >
          <Input placeholder="Enter board name" />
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
          rules={[{ required: true, message: 'Please enter or select a set!' }]}
        >
          <AutoComplete
            options={SUGGESTED_SETS.map((value) => ({ value }))}
            placeholder="Select or type set name"
            filterOption={(input, option) =>
              (option?.value ?? '').toLowerCase().includes(input.toLowerCase())
            }
          />
        </Form.Item>

        <Form.Item
          label="Width"
          name="width"
          rules={[{ required: true, message: 'Please input board width!' }]}
        >
          <InputNumber min={3} max={50} style={{ width: '100%' }} placeholder="Enter width (3-50)" />
        </Form.Item>

        <Form.Item
          label="Height"
          name="height"
          rules={[{ required: true, message: 'Please input board height!' }]}
        >
          <InputNumber min={3} max={50} style={{ width: '100%' }} placeholder="Enter height (3-50)" />
        </Form.Item>

        <Divider />

        <Tabs
          defaultActiveKey="json"
          items={[
            {
              key: 'json',
              label: 'JSON Editor',
              children: (
                <>
                  <Space direction="vertical" style={{ width: '100%' }} size="middle">
                    <div>
                      <Typography.Text strong>Cells (JSON Array)</Typography.Text>
                      <div style={{ marginTop: 8 }}>
                        <button type="button" onClick={loadTemplate} disabled={topologyLocked}>
                          Load Template
                        </button>
                      </div>
                      <JsonEditor
                        value={cellsValue}
                        onChange={handleCellsChange}
                        height="400px"
                        readOnly={topologyLocked}
                      />
                    </div>

                    <div>
                      <Typography.Text strong>Features (JSON)</Typography.Text>
                      <div style={{ marginTop: 8 }}>
                        <JsonEditor
                          value={featuresValue}
                          onChange={handleFeaturesChange}
                          height="300px"
                          readOnly={topologyLocked}
                        />
                      </div>
                    </div>
                  </Space>
                </>
              ),
            },
          ]}
        />

        <Divider />

        <Form.Item label="Image URL" name="imageUrl">
          <Input placeholder="Enter image URL" />
        </Form.Item>

        <Form.Item label="Image URL (Dark Mode)" name="imageUrlDark">
          <Input placeholder="Enter image URL for dark mode" />
        </Form.Item>

        <Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={isUpdating} disabled={topologyLocked}>
              Save
            </Button>
            <Button disabled={false} onClick={() => go({ to: { resource: 'boards', action: 'list' } })}>
              Cancel
            </Button>
          </Space>
        </Form.Item>
      </Form>
    </div>
  );
};
