import { List } from '@refinedev/antd';
import type { IResourceComponentsProps } from '@refinedev/core';
import { Alert, Table, Space, Tag, Avatar, Typography, Badge, Button, Input } from 'antd';
import type { TableProps } from 'antd';
import { EyeOutlined, EditOutlined, SearchOutlined } from '@ant-design/icons';
import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { dataProvider, type AdminUserListItem } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';
import { useDebounce } from '../../hooks/useDebounce';

const { Text } = Typography;

export const UserList: React.FC<IResourceComponentsProps> = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [users, setUsers] = useState<AdminUserListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState<string>('createdAt');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const pageSize = 20;

  const debouncedSearch = useDebounce(search);

  const fetchUsers = useCallback(
    async (page: number = 1) => {
      setLoading(true);
      try {
        const res = await dataProvider.getList<AdminUserListItem>({
          resource: 'users',
          pagination: { currentPage: page, pageSize },
          filters: debouncedSearch ? [{ field: 'search', operator: 'contains', value: debouncedSearch }] : [],
          sorters: [{ field: sortBy, order: sortOrder }],
        });
        setUsers(res.data);
        setTotal(res.total);
        setCurrentPage(page);
        setError(null);
      } catch (err) {
        const msg = formatErrorMessage(err, 'Failed to load users');
        console.error('[UserList] Error:', err);
        setError(msg);
      } finally {
        setLoading(false);
      }
    },
    [debouncedSearch, sortBy, sortOrder],
  );

  useEffect(() => {
    void fetchUsers(1);
  }, [fetchUsers]);

  const handlePageChange = (page: number) => {
    void fetchUsers(page);
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearch(e.target.value);
    setCurrentPage(1);
  };

  const handleTableChange: TableProps<AdminUserListItem>['onChange'] = (_pagination, _filters, sorter) => {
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

  return (
    <List>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        {error && (
          <Alert
            type="error"
            showIcon
            message="Failed to load users"
            description={error}
            action={
              <Button size="small" onClick={() => void fetchUsers(currentPage)}>
                Retry
              </Button>
            }
          />
        )}
        <Space>
          <Input
            placeholder="Search by username or email..."
            prefix={<SearchOutlined />}
            value={search}
            onChange={handleSearchChange}
            allowClear
            style={{ width: 300 }}
          />
        </Space>
        <Table<AdminUserListItem>
          loading={loading}
          dataSource={users}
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
          <Table.Column<AdminUserListItem>
            dataIndex="avatar"
            title="Avatar"
            render={(avatar: string | null | undefined, record) => (
              <Avatar src={avatar || undefined} size={40}>
                {record.username?.charAt(0).toUpperCase()}
              </Avatar>
            )}
          />
          <Table.Column<AdminUserListItem>
            dataIndex="username"
            title="Username"
            render={(text: string, record) => (
              <Space direction="vertical" size={0}>
                <Text strong>{text}</Text>
                <Text type="secondary" style={{ fontSize: 12 }}>
                  {record.email}
                </Text>
              </Space>
            )}
            sorter
            sortOrder={columnSortOrder('username')}
          />
          <Table.Column<AdminUserListItem>
            dataIndex="role"
            title="Role"
            render={(role: string) => {
              const colors: Record<string, string> = {
                USER: 'default',
                ADMIN: 'red',
                MODERATOR: 'blue',
              };
              return <Tag color={colors[role] || 'default'}>{role}</Tag>;
            }}
            sorter
            sortOrder={columnSortOrder('role')}
          />
          <Table.Column<AdminUserListItem>
            dataIndex="stats"
            title="Games Played"
            render={(stats: AdminUserListItem['stats']) => <Tag>{stats?.gamesPlayed || 0}</Tag>}
          />
          <Table.Column<AdminUserListItem>
            dataIndex="stats"
            title="ELO Rating"
            render={(stats: AdminUserListItem['stats']) => <Tag color="green">{stats?.currentElo || 1200}</Tag>}
          />
          <Table.Column<AdminUserListItem>
            dataIndex="emailVerified"
            title="Verified"
            render={(verified: AdminUserListItem['emailVerified']) => (
              <Badge status={verified ? 'success' : 'error'} text={verified ? 'Yes' : 'No'} />
            )}
          />
          <Table.Column<AdminUserListItem>
            dataIndex="createdAt"
            title="Created At"
            render={(date: string) => new Date(date).toLocaleDateString()}
            sorter
            sortOrder={columnSortOrder('createdAt')}
          />
          <Table.Column<AdminUserListItem>
            title="Actions"
            dataIndex="actions"
            render={(_: unknown, record) => (
              <Space>
                <Button
                  size="small"
                  icon={<EyeOutlined />}
                  onClick={() => navigate(`/users/show/${record.id}`)}
                >
                  Show
                </Button>
                <Button
                  size="small"
                  icon={<EditOutlined />}
                  onClick={() => navigate(`/users/edit/${record.id}`)}
                >
                  Edit
                </Button>
              </Space>
            )}
          />
        </Table>
      </Space>
    </List>
  );
};
