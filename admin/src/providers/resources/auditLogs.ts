import { gql, type TypedDocumentNode } from 'urql';
import type { GetAuditLogsQuery, ListQueryVariables } from '../../types/graphql';
import { buildListVariables, runQuery, type ResourceHandler } from './types';

export const GET_AUDIT_LOGS: TypedDocumentNode<GetAuditLogsQuery, ListQueryVariables> = gql`
  query GetAuditLogs($page: Int!, $limit: Int!) {
    auditLogs(page: $page, limit: $limit) {
      items {
        id
        action
        userId
        ipAddress
        success
        timestamp
        metadata
      }
      total
    }
  }
`;

export const auditLogsResource: ResourceHandler = {
  getList: async (client, params) => {
    const vars = buildListVariables(params, false);
    const data = await runQuery(client, GET_AUDIT_LOGS, { page: vars.page, limit: vars.limit });
    return {
      items: data?.auditLogs.items ?? [],
      total: data?.auditLogs.total ?? 0,
    };
  },
};
