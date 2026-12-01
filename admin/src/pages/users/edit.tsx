import React from 'react';
import { type HttpError, type IResourceComponentsProps, useOne, useUpdate, useGo, useInvalidate } from '@refinedev/core';
import { Form, Input, Select, Divider, message, Space, Button, Popconfirm, Spin, Tag } from 'antd';
import { useParams } from 'react-router-dom';
import { client } from '../../providers/dataProvider';
import { formatErrorMessage } from '../../providers/graphqlConfig';
import { BAN_USER, UNBAN_USER } from '../../providers/resources/users';
import type { AdminUserDto, UpdateUserInput, UserRole } from '../../types/graphql';

const { Option } = Select;

const ROLES: readonly UserRole[] = ['USER', 'ADMIN', 'MODERATOR'];

interface UserEditFormValues {
  username: string;
  email: string;
  role: UserRole;
  avatar?: string;
}

export const UserEdit: React.FC<IResourceComponentsProps> = () => {
  const [form] = Form.useForm<UserEditFormValues>();
  const go = useGo();
  const invalidate = useInvalidate();

  const { id } = useParams<{ id: string }>();
  const userId = id ?? '';

  const queryResult = useOne<AdminUserDto>({
    resource: 'users',
    id: userId,
    queryOptions: { enabled: !!userId },
  });

  const { mutate } = useUpdate<AdminUserDto, HttpError, UpdateUserInput>();
  const [isUpdating, setIsUpdating] = React.useState(false);
  const [isBanning, setIsBanning] = React.useState(false);

  const user = queryResult?.result;
  const isBanned = Boolean(user?.deletedAt);

  React.useEffect(() => {
    if (user) {
      form.setFieldsValue({
        username: user.username,
        email: user.email,
        role: (user.role as UserRole) || 'USER',
        avatar: user.avatar ?? undefined,
      });
    }
  }, [user, form]);

  const onFinish = (values: UserEditFormValues) => {
    setIsUpdating(true);
    mutate(
      {
        resource: 'users',
        id: userId,
        values,
      },
      {
        onSuccess: () => {
          message.success('User updated successfully');
          invalidate({ resource: 'users', invalidates: ['list', 'detail'], id: userId });
          setIsUpdating(false);
        },
        onError: (error: unknown) => {
          message.error(`Error: ${formatErrorMessage(error, 'Failed to update user')}`);
          setIsUpdating(false);
        },
      },
    );
  };

  const handleBanToggle = async () => {
    setIsBanning(true);
    try {
      const result = isBanned
        ? await client.mutation(UNBAN_USER, { id: userId }).toPromise()
        : await client.mutation(BAN_USER, { id: userId }).toPromise();

      if (result.error) {
        throw result.error;
      }

      message.success(isBanned ? 'User unbanned successfully' : 'User banned successfully');
      invalidate({ resource: 'users', invalidates: ['list', 'detail'], id: userId });
      await queryResult?.query?.refetch();
    } catch (error: unknown) {
      message.error(`Error: ${formatErrorMessage(error, 'Failed to update ban status')}`);
    } finally {
      setIsBanning(false);
    }
  };

  if (queryResult?.query?.isLoading) {
    return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  }

  return (
    <div style={{ padding: 24 }}>
      <h1>Edit User</h1>
      <Form form={form} layout="vertical" onFinish={onFinish}>
        <Form.Item
          label="Username"
          name="username"
          rules={[{ required: true, message: 'Please input username!' }]}
        >
          <Input placeholder="Enter username" />
        </Form.Item>

        <Form.Item
          label="Email"
          name="email"
          rules={[
            { required: true, message: 'Please input email!' },
            { type: 'email', message: 'Please enter a valid email!' },
          ]}
        >
          <Input placeholder="Enter email" />
        </Form.Item>

        <Form.Item
          label="Role"
          name="role"
          rules={[{ required: true, message: 'Please select a role!' }]}
        >
          <Select placeholder="Select role">
            {ROLES.map((role) => (
              <Option key={role} value={role}>
                {role}
              </Option>
            ))}
          </Select>
        </Form.Item>

        <Form.Item label="Avatar URL" name="avatar">
          <Input placeholder="Enter avatar URL" />
        </Form.Item>

        <Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={isUpdating}>
              Save
            </Button>
            <Button onClick={() => go({ to: { resource: 'users', action: 'list' } })}>
              Cancel
            </Button>
          </Space>
        </Form.Item>
      </Form>

      <Divider />

      <Space align="center">
        <span>Status:</span>
        <Tag color={isBanned ? 'red' : 'green'}>{isBanned ? 'Banned' : 'Active'}</Tag>
        <Popconfirm
          title={isBanned ? 'Unban this user?' : 'Ban this user?'}
          description={
            isBanned
              ? 'The user will regain access to the platform.'
              : 'The user will lose access to the platform.'
          }
          onConfirm={handleBanToggle}
          okText="Yes"
          cancelText="No"
        >
          <Button danger={!isBanned} loading={isBanning}>
            {isBanned ? 'Unban' : 'Ban'}
          </Button>
        </Popconfirm>
      </Space>
    </div>
  );
};
