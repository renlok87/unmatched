import { List } from '@refinedev/antd';
import type { IResourceComponentsProps } from '@refinedev/core';
import { Alert, Table, Space, Tag, Typography, Button, Modal, message, Input, Avatar } from 'antd';
import type { TableProps } from 'antd';
import { EyeOutlined, EditOutlined, DeleteOutlined, SearchOutlined, PictureOutlined } from '@ant-design/icons';
import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { dataProvider, type AdminCardListItem } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';
import { useDebounce } from '../../hooks/useDebounce';

const { Text } = Typography;

const CardImage: React.FC<{ imageUrl?: string | null; name: string }> = ({ imageUrl, name }) => {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [imageUrl]);

  if (!imageUrl || failed) {
    return (
      <Avatar
        shape="square"
        icon={<PictureOutlined />}
        alt={name}
        style={{ width: 60, height: 84, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
      />
    );
  }

  return (
    <img
      src={imageUrl}
      alt={name}
      style={{
        width: 60,
        height: 84,
        objectFit: 'cover',
        borderRadius: 4,
        border: '1px solid #d9d9d9',
      }}
      onError={() => setFailed(true)}
    />
  );
};

export const CardList: React.FC<IResourceComponentsProps> = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cards, setCards] = useState<AdminCardListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState<string>('createdAt');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const debouncedSearch = useDebounce(search);
  const pageSize = 20;

  const fetchCards = useCallback(
    async (page: number = 1) => {
      setLoading(true);
      try {
        const res = await dataProvider.getList<AdminCardListItem>({
          resource: 'cards',
          pagination: { currentPage: page, pageSize },
          filters: debouncedSearch ? [{ field: 'search', operator: 'contains', value: debouncedSearch }] : [],
          sorters: [{ field: sortBy, order: sortOrder }],
        });
        setCards(res.data);
        setTotal(res.total);
        setCurrentPage(page);
        setError(null);
      } catch (err) {
        const msg = formatErrorMessage(err, 'Failed to load cards');
        console.error('[CardList] Error:', err);
        setError(msg);
      } finally {
        setLoading(false);
      }
    },
    [debouncedSearch, sortBy, sortOrder],
  );

  useEffect(() => {
    void fetchCards(1);
  }, [fetchCards]);

  const handlePageChange = (page: number) => {
    void fetchCards(page);
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearch(e.target.value);
    setCurrentPage(1);
  };

  const handleTableChange: TableProps<AdminCardListItem>['onChange'] = (_pagination, _filters, sorter) => {
    const activeSorter = Array.isArray(sorter) ? sorter[0] : sorter;
    if (activeSorter?.field && activeSorter?.order) {
      setSortBy(String(activeSorter.field));
      setSortOrder(activeSorter.order === 'ascend' ? 'asc' : 'desc');
    } else if (activeSorter && !activeSorter.order) {
      setSortBy('createdAt');
      setSortOrder('desc');
    }
  };

  const columnSortOrder = (field: string): 'ascend' | 'descend' | null =>
    sortBy === field ? (sortOrder === 'asc' ? 'ascend' : 'descend') : null;

  const handleDelete = (id: string, name: string) => {
    Modal.confirm({
      title: 'Delete Card',
      content: `Are you sure you want to delete "${name}"?`,
      okText: 'Delete',
      okType: 'danger',
      cancelText: 'Cancel',
      onOk: async () => {
        try {
          await dataProvider.deleteOne({ resource: 'cards', id });
          message.success('Card deleted successfully');
          await fetchCards(currentPage);
        } catch (err) {
          console.error('[CardList] Delete error:', err);
          message.error(`Failed to delete: ${formatErrorMessage(err)}`);
        }
      },
    });
  };

  return (
    <List>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        {error && (
          <Alert
            type="error"
            showIcon
            message="Failed to load cards"
            description={error}
            action={
              <Button size="small" onClick={() => void fetchCards(currentPage)}>
                Retry
              </Button>
            }
          />
        )}
        <Space>
          <Input
            placeholder="Search by name..."
            prefix={<SearchOutlined />}
            value={search}
            onChange={handleSearchChange}
            allowClear
            style={{ width: 300 }}
          />
        </Space>
        <Table<AdminCardListItem>
          loading={loading}
          dataSource={cards}
          rowKey="id"
          onChange={handleTableChange}
          pagination={{
            current: currentPage,
            pageSize,
            total,
            onChange: handlePageChange,
            showSizeChanger: false,
          }}
        >
          <Table.Column<AdminCardListItem>
            title="Image"
            dataIndex="imageUrl"
            render={(imageUrl: string | null | undefined, record) => (
              <CardImage imageUrl={imageUrl || record.imageUrlRu} name={record.name} />
            )}
          />
          <Table.Column<AdminCardListItem>
            dataIndex="name"
            title="Name"
            render={(text: string, record) => (
              <Space direction="vertical" size={0}>
                <Text strong>{text}</Text>
                <Text type="secondary" style={{ fontSize: 12 }}>
                  {record.nameEn} / {record.nameRu}
                </Text>
              </Space>
            )}
            sorter
            sortOrder={columnSortOrder('name')}
          />
          <Table.Column<AdminCardListItem>
            dataIndex="cardType"
            title="Type"
            render={(type: string) => {
              const colors: Record<string, string> = {
                ATTACK: 'red',
                DEFENSE: 'blue',
                SCHEME: 'purple',
                VERSATILE: 'gold',
                UNIVERSAL: 'cyan',
              };
              return <Tag color={colors[type] || 'default'}>{type}</Tag>;
            }}
            sorter
            sortOrder={columnSortOrder('cardType')}
          />
          <Table.Column<AdminCardListItem>
            dataIndex="subType"
            title="Sub Type"
            render={(subType: string | null | undefined) => subType || '-'}
            sorter
            sortOrder={columnSortOrder('subType')}
          />
          <Table.Column<AdminCardListItem>
            dataIndex="attackValue"
            title="Attack"
            align="center"
            render={(value: number | null | undefined) => {
              if (value === null || value === undefined) return '-';
              return <Tag color="red">{value}</Tag>;
            }}
            sorter
            sortOrder={columnSortOrder('attackValue')}
          />
          <Table.Column<AdminCardListItem>
            dataIndex="defenseValue"
            title="Defense"
            align="center"
            render={(value: number | null | undefined) => {
              if (value === null || value === undefined) return '-';
              return <Tag color="blue">{value}</Tag>;
            }}
            sorter
            sortOrder={columnSortOrder('defenseValue')}
          />
          <Table.Column<AdminCardListItem>
            dataIndex="boostValue"
            title="Boost"
            align="center"
            render={(value: number | null | undefined) => {
              if (!value) return '-';
              return <Tag color="orange">{value}</Tag>;
            }}
            sorter
            sortOrder={columnSortOrder('boostValue')}
          />
          <Table.Column<AdminCardListItem>
            dataIndex="bannerName"
            title="Banner"
            render={(bannerName: string | null | undefined) => bannerName || '-'}
          />
          <Table.Column<AdminCardListItem>
            dataIndex="count"
            title="Count"
            align="center"
            render={(count: number) => <Tag>{count}</Tag>}
            sorter
            sortOrder={columnSortOrder('count')}
          />
          <Table.Column<AdminCardListItem>
            title="Actions"
            dataIndex="actions"
            render={(_: unknown, record) => (
              <Space>
                <Button
                  size="small"
                  icon={<EyeOutlined />}
                  onClick={() => navigate(`/cards/show/${record.id}`)}
                >
                  Show
                </Button>
                <Button
                  size="small"
                  icon={<EditOutlined />}
                  onClick={() => navigate(`/cards/edit/${record.id}`)}
                >
                  Edit
                </Button>
                <Button
                  size="small"
                  danger
                  icon={<DeleteOutlined />}
                  onClick={() => handleDelete(record.id, record.name)}
                >
                  Delete
                </Button>
              </Space>
            )}
          />
        </Table>
      </Space>
    </List>
  );
};
