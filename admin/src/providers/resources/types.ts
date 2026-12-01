import type { BaseRecord, CrudFilters, CrudSorting, Pagination } from '@refinedev/core';
import type { Client, TypedDocumentNode } from 'urql';
import type { ListQueryVariables, SortOrder } from '../../types/graphql';

export interface PaginatedResult<T extends BaseRecord = BaseRecord> {
  items: T[];
  total: number;
}

export interface ListParams {
  pagination?: Pagination;
  filters?: CrudFilters;
  sorters?: CrudSorting;
}

export interface ResourceHandler {
  getList: (client: Client, params: ListParams) => Promise<PaginatedResult>;
  getOne?: (client: Client, id: string) => Promise<BaseRecord | undefined>;
  create?: (client: Client, input: Record<string, unknown>) => Promise<BaseRecord | undefined>;
  update?: (client: Client, id: string, input: Record<string, unknown>) => Promise<BaseRecord | undefined>;
  deleteOne?: (client: Client, id: string) => Promise<void>;
}

export function buildListVariables(params: ListParams, supportsSearch: boolean): ListQueryVariables {
  const page = params.pagination?.currentPage || 1;
  const limit = params.pagination?.pageSize || 20;
  const variables: ListQueryVariables = { page, limit };

  if (supportsSearch) {
    if (params.filters) {
      for (const filter of params.filters) {
        if (
          'field' in filter &&
          (filter.field === 'q' || filter.field === 'search' || filter.operator === 'contains') &&
          filter.value !== undefined &&
          filter.value !== null &&
          filter.value !== ''
        ) {
          variables.search = String(filter.value);
          break;
        }
      }
    }

    const sorter = params.sorters?.[0];
    if (sorter) {
      variables.sortBy = sorter.field;
      variables.sortOrder = sorter.order as SortOrder;
    }
  }

  return variables;
}

export async function runQuery<TData, TVars extends Record<string, unknown>>(
  client: Client,
  query: TypedDocumentNode<TData, TVars>,
  variables: TVars,
): Promise<TData | undefined> {
  const result = await client.query<TData, TVars>(query, variables, { requestPolicy: 'network-only' }).toPromise();
  if (result.error) {
    throw result.error;
  }
  return result.data;
}

export async function runMutation<TData, TVars extends Record<string, unknown>>(
  client: Client,
  mutation: TypedDocumentNode<TData, TVars>,
  variables: TVars,
): Promise<TData | undefined> {
  const result = await client.mutation<TData, TVars>(mutation, variables).toPromise();
  if (result.error) {
    throw result.error;
  }
  return result.data;
}

export function resolveRecordId(
  id: string | number | undefined,
  meta?: Record<string, unknown>,
): string | number | undefined {
  if (id !== undefined && id !== '') return id;
  if (typeof meta?.id === 'string' || typeof meta?.id === 'number') return meta.id;
  if (typeof meta?.identifier === 'string' || typeof meta?.identifier === 'number') return meta.identifier;
  return undefined;
}
