import React, { useState, useEffect, useCallback } from 'react';
import { List } from '@refinedev/antd';
import { Alert, Table, Badge, Space, Button, Input, Select, Tag, Modal, message } from 'antd';
import type { BadgeProps, TableProps } from 'antd';
import { EyeOutlined, SearchOutlined, DeleteOutlined } from '@ant-design/icons';
import { useGo } from '@refinedev/core';
import { client, dataProvider, gql, type AdminGameListItem } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';
import { useDebounce } from '../../hooks/useDebounce';

const CLEANUP_GAMES = gql`
  mutation CleanupGames($input: CleanupGamesInput) {
    cleanupGames(input: $input) {
      deleted
      aborted
    }
  }
`;

// Реальный enum GameStatus из backend/prisma/schema.prisma
const GAME_STATUSES = ['PENDING', 'LOBBY', 'IN_PROGRESS', 'PAUSED', 'FINISHED', 'ABORTED'] as const;

export const GamesList: React.FC = () => {
  const go = useGo();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [games, setGames] = useState<AdminGameListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [serverTotal, setServerTotal] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState<string>('createdAt');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const pageSize = 20;

  const debouncedSearch = useDebounce(search);

  const fetchGames = useCallback(
    async (page: number = 1) => {
      setLoading(true);
      try {
        // When a client-side statusFilter is active, request up to 100 items and synchronize `total`
        // to the filtered count so pagination never displays mismatched page counts (AUD-P1-13).
        const requestLimit = statusFilter ? 100 : pageSize;
        const requestPage = statusFilter ? 1 : page;
        const res = await dataProvider.getList<AdminGameListItem>({
          resource: 'games',
          pagination: { currentPage: requestPage, pageSize: requestLimit },
          filters: debouncedSearch ? [{ field: 'search', operator: 'contains', value: debouncedSearch }] : [],
          sorters: [{ field: sortBy, order: sortOrder }],
        });

        const filtered = statusFilter ? res.data.filter((game) => game.status === statusFilter) : res.data;
        setGames(filtered);
        setServerTotal(res.total);
        setTotal(statusFilter ? filtered.length : res.total);
        setCurrentPage(page);
        setError(null);
      } catch (err) {
        const msg = formatErrorMessage(err, 'Failed to load games');
        console.error('[GamesList] Error:', err);
        setError(msg);
      } finally {
        setLoading(false);
      }
    },
    [debouncedSearch, sortBy, sortOrder, statusFilter],
  );

  useEffect(() => {
    void fetchGames(1);
  }, [fetchGames]);

  const handlePageChange = (page: number) => {
    if (statusFilter) {
      setCurrentPage(page);
      return;
    }
    void fetchGames(page);
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearch(e.target.value);
    setCurrentPage(1);
  };

  const handleTableChange: TableProps<AdminGameListItem>['onChange'] = (_pagination, _filters, sorter) => {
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

  const getStatusColor = (status: string): BadgeProps['status'] => {
    const colors: Record<string, BadgeProps['status']> = {
      PENDING: 'default',
      LOBBY: 'warning',
      IN_PROGRESS: 'processing',
      PAUSED: 'warning',
      FINISHED: 'success',
      ABORTED: 'error',
    };
    return colors[status] ?? 'default';
  };

  const handleView = (id: string) => {
    go({ to: { resource: 'games', action: 'show', id } });
  };

  const [cleaning, setCleaning] = useState(false);

  const handleCleanup = () => {
    Modal.confirm({
      title: 'Cleanup old games',
      content:
        'Delete FINISHED/ABORTED games older than 7 days and abort stuck IN_PROGRESS/PAUSED games (no activity > 60 min). PENDING/LOBBY games are never touched.',
      okText: 'Cleanup',
      okType: 'danger',
      cancelText: 'Cancel',
      onOk: async () => {
        setCleaning(true);
        try {
          const result = await client
            .mutation<{ cleanupGames: { deleted: number; aborted: number } }>(CLEANUP_GAMES, {
              input: { finishedOlderThanDays: 7, abortStuckInProgress: true, stuckMinutes: 60 },
            })
            .toPromise();

          if (result.error) {
            console.error('[GamesList] Cleanup error:', result.error);
            message.error(`Failed to cleanup: ${result.error.message}`);
          } else {
            const { deleted, aborted } = result.data?.cleanupGames ?? { deleted: 0, aborted: 0 };
            message.success(`Cleanup done: ${deleted} deleted, ${aborted} aborted`);
            await fetchGames(1);
          }
        } catch (err) {
          console.error('[GamesList] Cleanup error:', err);
          message.error(`Failed to cleanup: ${formatErrorMessage(err)}`);
        } finally {
          setCleaning(false);
        }
      },
    });
  };

  const columns: TableProps<AdminGameListItem>['columns'] = [
    {
      title: 'Game',
      dataIndex: 'code',
      key: 'code',
      width: 120,
      sorter: true,
      sortOrder: columnSortOrder('code'),
      render: (code: string | null | undefined, record: AdminGameListItem) => (
        <code>{code || record.id.slice(0, 8)}</code>
      ),
    },
    {
      title: 'Mode',
      dataIndex: 'mode',
      key: 'mode',
      width: 130,
      sorter: true,
      sortOrder: columnSortOrder('mode'),
      render: (mode: string) => <Tag color="geekblue">{mode}</Tag>,
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      width: 120,
      sorter: true,
      sortOrder: columnSortOrder('status'),
      render: (status: string) => <Badge status={getStatusColor(status)} text={status} />,
    },
    {
      title: 'Board',
      dataIndex: 'boardName',
      key: 'board',
      width: 150,
    },
    {
      title: 'Players',
      key: 'players',
      width: 200,
      render: (_: unknown, record: AdminGameListItem) => (
        <Space direction="vertical" size="small">
          {record.gamePlayers?.map((player, index: number) => (
            <Space key={index} size="small">
              <span style={{ fontWeight: 'bold' }}>P{index + 1}:</span>
              <span>{player.username}</span>
            </Space>
          ))}
        </Space>
      ),
    },
    {
      title: 'Created',
      dataIndex: 'createdAt',
      key: 'createdAt',
      width: 180,
      sorter: true,
      sortOrder: columnSortOrder('createdAt'),
      render: (date: string) => new Date(date).toLocaleString(),
    },
    {
      title: 'Actions',
      key: 'actions',
      width: 100,
      fixed: 'right',
      render: (_: unknown, record: AdminGameListItem) => (
        <Button type="link" icon={<EyeOutlined />} onClick={() => handleView(record.id)}>
          View
        </Button>
      ),
    },
  ];

  return (
    <List>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        {error && (
          <Alert
            type="error"
            showIcon
            message="Failed to load games"
            description={error}
            action={
              <Button size="small" onClick={() => void fetchGames(currentPage)}>
                Retry
              </Button>
            }
          />
        )}
        <Space wrap>
          <Input
            placeholder="Search by game code..."
            prefix={<SearchOutlined />}
            value={search}
            onChange={handleSearchChange}
            allowClear
            style={{ width: 300 }}
          />
          <Select
            placeholder="Status"
            value={statusFilter || undefined}
            onChange={(val) => setStatusFilter(val ?? '')}
            allowClear
            style={{ width: 160 }}
          >
            {GAME_STATUSES.map((status) => (
              <Select.Option key={status} value={status}>
                {status}
              </Select.Option>
            ))}
          </Select>
          <Button danger icon={<DeleteOutlined />} loading={cleaning} onClick={handleCleanup}>
            Cleanup old games
          </Button>
        </Space>
        <Table<AdminGameListItem>
          loading={loading}
          dataSource={games}
          rowKey="id"
          columns={columns}
          onChange={handleTableChange}
          scroll={{ x: 1100 }}
          pagination={{
            current: currentPage,
            pageSize,
            total,
            onChange: handlePageChange,
            showSizeChanger: false,
            showTotal: (shown) =>
              statusFilter
                ? `${shown} matching games (filtered from latest ${Math.min(serverTotal, 100)} of ${serverTotal})`
                : `Total ${shown} games`,
          }}
        />
      </Space>
    </List>
  );
};
