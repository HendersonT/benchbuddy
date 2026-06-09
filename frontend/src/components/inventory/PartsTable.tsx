import { useNavigate } from 'react-router-dom';
import type { Part, Category } from '../../api/client';
import { useSortableTable } from '../../hooks/useSortableTable';
import SortHeader from '../common/SortHeader';

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface PartsTableProps {
  parts: Part[];
  categories: Category[];
  isLoading: boolean;
  hasMore: boolean;
  onLoadMore: () => void;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function categoryName(
  categoryId: string | null,
  categories: Category[],
): string {
  if (!categoryId) return '--';
  const cat = categories.find((c) => c.id === categoryId);
  return cat?.name ?? '--';
}

// ---------------------------------------------------------------------------
// Loading skeleton rows
// ---------------------------------------------------------------------------

function SkeletonRows() {
  return (
    <>
      {Array.from({ length: 8 }).map((_, i) => (
        <tr key={i} className="animate-pulse">
          <td className="px-4 py-3">
            <div className="h-4 w-20 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-40 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-24 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-10 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-12 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-16 rounded bg-gray-200" />
          </td>
        </tr>
      ))}
    </>
  );
}

// ---------------------------------------------------------------------------
// PartsTable component
// ---------------------------------------------------------------------------

type PartSortKey = 'ipn' | 'name' | 'category' | 'units';

export default function PartsTable({
  parts,
  categories,
  isLoading,
  hasMore,
  onLoadMore,
}: PartsTableProps) {
  const navigate = useNavigate();

  const { sortedRows, sort, toggleSort } = useSortableTable<Part, PartSortKey>(
    parts,
    {
      ipn: (p) => p.ipn,
      name: (p) => p.name,
      category: (p) => categoryName(p.category_id, categories),
      units: (p) => p.units,
    },
  );

  if (!isLoading && parts.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-lg border border-gray-200 bg-white py-16 text-center">
        <p className="text-sm text-gray-500">No parts found.</p>
        <p className="mt-1 text-xs text-gray-400">
          Try adjusting your search or category filter.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <SortHeader sortKey="ipn" sort={sort} onToggle={toggleSort}>IPN</SortHeader>
              <SortHeader sortKey="name" sort={sort} onToggle={toggleSort}>Name</SortHeader>
              <SortHeader sortKey="category" sort={sort} onToggle={toggleSort}>Category</SortHeader>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Stock
              </th>
              <SortHeader sortKey="units" sort={sort} onToggle={toggleSort}>Units</SortHeader>
              <th className="px-4 py-3 text-right text-xs font-semibold uppercase tracking-wider text-gray-500">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading ? (
              <SkeletonRows />
            ) : (
              sortedRows.map((part) => (
                <tr
                  key={part.id}
                  onClick={() => navigate(`/inventory/${part.id}`)}
                  className="cursor-pointer transition-colors hover:bg-gray-50"
                >
                  <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-blue-600">
                    {part.ipn || '--'}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-900">
                    {part.name}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-500">
                    {categoryName(part.category_id, categories)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-400">
                    --
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                    {part.units}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right text-sm">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        navigate(`/orders/new?part_id=${part.id}`);
                      }}
                      className="rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 shadow-sm hover:bg-gray-50 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
                    >
                      Request
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Load More */}
      {hasMore && !isLoading && (
        <div className="border-t border-gray-200 px-4 py-3 text-center">
          <button
            onClick={onLoadMore}
            className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 shadow-sm hover:bg-gray-50 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
          >
            Load More
          </button>
        </div>
      )}
    </div>
  );
}
