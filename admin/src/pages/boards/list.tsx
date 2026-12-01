import { List } from '@refinedev/antd';
import type { IResourceComponentsProps } from '@refinedev/core';
import { Alert, Table, Space, Tag, Image, Typography, Button, Modal, message, Input, Avatar } from 'antd';
import type { TableProps } from 'antd';
import { EyeOutlined, EditOutlined, DeleteOutlined, SearchOutlined, PictureOutlined } from '@ant-design/icons';
import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { dataProvider, type AdminBoardListItem } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';
import { useDebounce } from '../../hooks/useDebounce';

const { Text } = Typography;

export const BoardList: React.FC<IResourceComponentsProps> = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [boards, setBoards] = useState<AdminBoardListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search);
  const [sortBy, setSortBy] = useState<string>('createdAt');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const pageSize = 20;

  const fetchBoards = useCallback(
    async (page: number = 1) => {
      setLoading(true);
      try {
        const res = await dataProvider.getList<AdminBoardListItem>({
          resource: 'boards',
          pagination: { currentPage: page, pageSize },
          filters: debouncedSearch ? [{ field: 'search', operator: 'contains', value: debouncedSearch }] : [],
          sorters: [{ field: sortBy, order: sortOrder }],
        });
        setBoards(res.data);
        setTotal(res.total);
        setCurrentPage(page);
        setError(null);
      } catch (err) {
        const msg = formatErrorMessage(err, 'Failed to load boards');
        console.error('[BoardList] Error:', err);
        setError(msg);
      } finally {
        setLoading(false);
      }
    },
    [debouncedSearch, sortBy, sortOrder],
  );

  useEffect(() => {
    void fetchBoards(1);
  }, [fetchBoards]);

  const handlePageChange = (page: number) => {
    void fetchBoards(page);
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearch(e.target.value);
    setCurrentPage(1);
  };

  const handleTableChange: TableProps<AdminBoardListItem>['onChange'] = (_pagination, _filters, sorter) => {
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
      title: 'Delete Board',
      content: `Are you sure you want to delete "${name}"?`,
      okText: 'Delete',
      okType: 'danger',
      cancelText: 'Cancel',
      onOk: async () => {
        try {
          await dataProvider.deleteOne({ resource: 'boards', id });
          message.success('Board deleted successfully');
          await fetchBoards(currentPage);
        } catch (err) {
          console.error('[BoardList] Delete error:', err);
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
            message="Failed to load boards"
            description={error}
            action={
              <Button size="small" onClick={() => void fetchBoards(currentPage)}>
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
        <Table<AdminBoardListItem>
          loading={loading}
          dataSource={boards}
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
          <Table.Column<AdminBoardListItem>
            dataIndex="imageUrl"
            title="Preview"
            render={(url: string | null | undefined) =>
              url ? (
                <Image
                  src={url}
                  alt="Board"
                  width={100}
                  height={60}
                  style={{ objectFit: 'cover', borderRadius: 4 }}
                />
              ) : (
                <Avatar shape="square" size={60} icon={<PictureOutlined />} />
              )
            }
          />
          <Table.Column<AdminBoardListItem>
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
          <Table.Column<AdminBoardListItem>
            dataIndex="set"
            title="Set"
            render={(set: string) => <Tag color="blue">{set}</Tag>}
            sorter
            sortOrder={columnSortOrder('set')}
          />
          <Table.Column<AdminBoardListItem>
            dataIndex="width"
            title="Width"
            align="center"
            render={(width: number) => <Tag>{width} cells</Tag>}
            sorter
            sortOrder={columnSortOrder('width')}
          />
          <Table.Column<AdminBoardListItem>
            dataIndex="height"
            title="Height"
            align="center"
            render={(height: number) => <Tag>{height} cells</Tag>}
            sorter
            sortOrder={columnSortOrder('height')}
          />
          <Table.Column<AdminBoardListItem>
            dataIndex="createdAt"
            title="Created At"
            render={(date: string) => new Date(date).toLocaleDateString()}
            sorter
            sortOrder={columnSortOrder('createdAt')}
          />
          <Table.Column<AdminBoardListItem>
            title="Actions"
            dataIndex="actions"
            render={(_: unknown, record) => (
              <Space>
                <Button
                  size="small"
                  icon={<EyeOutlined />}
                  onClick={() => navigate(`/boards/show/${record.id}`)}
                >
                  Show
                </Button>
                <Button
                  size="small"
                  icon={<EditOutlined />}
                  onClick={() => navigate(`/boards/edit/${record.id}`)}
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
