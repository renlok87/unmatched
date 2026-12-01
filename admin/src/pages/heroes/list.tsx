import { List } from '@refinedev/antd';
import type { IResourceComponentsProps } from '@refinedev/core';
import { Alert, Table, Space, Tag, Avatar, Typography, Button, Modal, message, Input } from 'antd';
import type { TableProps } from 'antd';
import { EyeOutlined, EditOutlined, DeleteOutlined, SearchOutlined, PictureOutlined } from '@ant-design/icons';
import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { dataProvider, type AdminHeroListItem } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';
import { useDebounce } from '../../hooks/useDebounce';
import { HeroArtTags, useHeroArtLinks } from './artHub';

const { Text } = Typography;

export const HeroList: React.FC<IResourceComponentsProps> = () => {
  const navigate = useNavigate();
  const artLinks = useHeroArtLinks();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [heroes, setHeroes] = useState<AdminHeroListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search);
  const [sortBy, setSortBy] = useState<string>('createdAt');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const pageSize = 20;

  const fetchHeroes = useCallback(
    async (page: number = 1) => {
      setLoading(true);
      try {
        const res = await dataProvider.getList<AdminHeroListItem>({
          resource: 'heroes',
          pagination: { currentPage: page, pageSize },
          filters: debouncedSearch ? [{ field: 'search', operator: 'contains', value: debouncedSearch }] : [],
          sorters: [{ field: sortBy, order: sortOrder }],
        });
        setHeroes(res.data);
        setTotal(res.total);
        setCurrentPage(page);
        setError(null);
      } catch (err) {
        const msg = formatErrorMessage(err, 'Failed to load heroes');
        console.error('[HeroList] Error:', err);
        setError(msg);
      } finally {
        setLoading(false);
      }
    },
    [debouncedSearch, sortBy, sortOrder],
  );

  useEffect(() => {
    void fetchHeroes(1);
  }, [fetchHeroes]);

  const handlePageChange = (page: number) => {
    void fetchHeroes(page);
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearch(e.target.value);
    setCurrentPage(1);
  };

  const handleTableChange: TableProps<AdminHeroListItem>['onChange'] = (_pagination, _filters, sorter) => {
    const activeSorter = Array.isArray(sorter) ? sorter[0] : sorter;
    if (activeSorter?.field && activeSorter?.order) {
      setSortBy(String(activeSorter.field));
      setSortOrder(activeSorter.order === 'ascend' ? 'asc' : 'desc');
    } else {
      setSortBy('createdAt');
      setSortOrder('desc');
    }
  };

  const columnSortOrder = (field: string): 'ascend' | 'descend' | null =>
    sortBy === field ? (sortOrder === 'asc' ? 'ascend' : 'descend') : null;

  const handleDelete = (id: string, name: string) => {
    Modal.confirm({
      title: 'Delete Hero',
      content: `Are you sure you want to delete "${name}"?`,
      okText: 'Delete',
      okType: 'danger',
      cancelText: 'Cancel',
      onOk: async () => {
        try {
          await dataProvider.deleteOne({ resource: 'heroes', id });
          message.success('Hero deleted successfully');
          await fetchHeroes(currentPage);
        } catch (err) {
          console.error('[HeroList] Delete error:', err);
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
            message="Failed to load heroes"
            description={error}
            action={
              <Button size="small" onClick={() => void fetchHeroes(currentPage)}>
                Retry
              </Button>
            }
          />
        )}
        <Space>
          <Input
            placeholder="Search by name or set..."
            prefix={<SearchOutlined />}
            value={search}
            onChange={handleSearchChange}
            allowClear
            style={{ width: 300 }}
          />
        </Space>
        <Table<AdminHeroListItem>
          loading={loading}
          dataSource={heroes}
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
          <Table.Column<AdminHeroListItem>
            dataIndex="imageUrl"
            title="Avatar"
            render={(url: string | null | undefined) => (
              <Avatar
                shape="square"
                size={50}
                src={url || undefined}
                icon={<PictureOutlined />}
                style={{ borderRadius: 6 }}
              />
            )}
          />
          <Table.Column<AdminHeroListItem>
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
          <Table.Column<AdminHeroListItem>
            key="art"
            title="Арт-хаб"
            render={(_: unknown, record) => <HeroArtTags figures={artLinks[String(record.name).toLowerCase()]} />}
          />
          <Table.Column<AdminHeroListItem>
            dataIndex="set"
            title="Set"
            render={(set: string) => <Tag color="blue">{set}</Tag>}
            sorter
            sortOrder={columnSortOrder('set')}
          />
          <Table.Column<AdminHeroListItem>
            dataIndex="health"
            title="Health"
            align="center"
            render={(health: number) => (
              <Tag color={health > 20 ? 'green' : health > 10 ? 'orange' : 'red'}>
                {health} HP
              </Tag>
            )}
            sorter
            sortOrder={columnSortOrder('health')}
          />
          <Table.Column<AdminHeroListItem>
            dataIndex="fighterType"
            title="Type"
            render={(type: string) => {
              const colors: Record<string, string> = {
                HERO: 'purple',
                SIDEKICK: 'cyan',
                MINION: 'blue',
                VILLAIN: 'red',
                HUGE: 'orange',
              };
              return <Tag color={colors[type] || 'default'}>{type}</Tag>;
            }}
            sorter
            sortOrder={columnSortOrder('fighterType')}
          />
          <Table.Column<AdminHeroListItem>
            dataIndex="createdAt"
            title="Created At"
            render={(date: string) => new Date(date).toLocaleDateString()}
            sorter
            sortOrder={columnSortOrder('createdAt')}
          />
          <Table.Column<AdminHeroListItem>
            title="Actions"
            dataIndex="actions"
            render={(_: unknown, record) => (
              <Space>
                <Button
                  size="small"
                  icon={<EyeOutlined />}
                  onClick={() => navigate(`/heroes/show/${record.id}`)}
                >
                  Show
                </Button>
                <Button
                  size="small"
                  icon={<EditOutlined />}
                  onClick={() => navigate(`/heroes/edit/${record.id}`)}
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
