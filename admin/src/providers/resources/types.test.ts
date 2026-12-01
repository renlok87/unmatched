import { describe, expect, it } from 'vitest';
import { buildListVariables, resolveRecordId } from './types';

describe('dataProvider resource helpers (ROAD-04)', () => {
  it('builds search/sort list variables only when supportsSearch is enabled', () => {
    const vars = buildListVariables(
      {
        pagination: { currentPage: 2, pageSize: 50 },
        filters: [{ field: 'search', operator: 'contains', value: 'Medusa' }],
        sorters: [{ field: 'name', order: 'asc' }],
      },
      true,
    );
    expect(vars).toEqual({ page: 2, limit: 50, search: 'Medusa', sortBy: 'name', sortOrder: 'asc' });

    const auditVars = buildListVariables(
      {
        pagination: { currentPage: 3, pageSize: 25 },
        filters: [{ field: 'q', operator: 'contains', value: 'ignored' }],
        sorters: [{ field: 'timestamp', order: 'desc' }],
      },
      false,
    );
    expect(auditVars).toEqual({ page: 3, limit: 25 });
  });

  it('resolves record ID from explicit id or Refine meta fallbacks', () => {
    expect(resolveRecordId('hero-1')).toBe('hero-1');
    expect(resolveRecordId(undefined, { id: 'hero-2' })).toBe('hero-2');
    expect(resolveRecordId('', { identifier: 'hero-3' })).toBe('hero-3');
    expect(resolveRecordId(undefined, {})).toBeUndefined();
  });
});
