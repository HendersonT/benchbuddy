import { useMemo, useState } from 'react';

export type SortDirection = 'asc' | 'desc';

export interface SortState<K extends string = string> {
  key: K | null;
  direction: SortDirection;
}

export type Accessor<T> = (row: T) => unknown;

/**
 * useSortableTable — client-side sort for a list of rows.
 *
 * Pass in a map of column key → accessor function. Toggle column on header
 * click; first click sorts ascending, second toggles to descending, third
 * clears. Strings are case-insensitive; null/undefined sort last regardless
 * of direction (stable for "missing data should fall to the bottom").
 */
export function useSortableTable<T, K extends string>(
  rows: T[],
  accessors: Record<K, Accessor<T>>,
  initial: SortState<K> = { key: null, direction: 'asc' },
) {
  const [sort, setSort] = useState<SortState<K>>(initial);

  const sortedRows = useMemo(() => {
    if (!sort.key) return rows;
    const accessor = accessors[sort.key];
    if (!accessor) return rows;
    const dir = sort.direction === 'asc' ? 1 : -1;
    return [...rows].sort((a, b) => {
      const av = accessor(a);
      const bv = accessor(b);
      const aMissing = av === null || av === undefined || av === '';
      const bMissing = bv === null || bv === undefined || bv === '';
      if (aMissing && bMissing) return 0;
      if (aMissing) return 1;
      if (bMissing) return -1;
      if (typeof av === 'number' && typeof bv === 'number') {
        return (av - bv) * dir;
      }
      const as = typeof av === 'string' ? av.toLowerCase() : String(av);
      const bs = typeof bv === 'string' ? bv.toLowerCase() : String(bv);
      if (as < bs) return -1 * dir;
      if (as > bs) return 1 * dir;
      return 0;
    });
  }, [rows, sort, accessors]);

  const toggleSort = (key: K) => {
    setSort((prev) => {
      if (prev.key !== key) return { key, direction: 'asc' };
      if (prev.direction === 'asc') return { key, direction: 'desc' };
      return { key: null, direction: 'asc' };
    });
  };

  return { sortedRows, sort, toggleSort };
}
