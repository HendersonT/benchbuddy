import { Link } from 'react-router-dom';
import type { Experiment } from '../../api/client';
import { useSortableTable } from '../../hooks/useSortableTable';
import SortHeader from '../common/SortHeader';

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    in_progress: 'bg-blue-100 text-blue-800',
    completed: 'bg-green-100 text-green-800',
    failed: 'bg-red-100 text-red-800',
    abandoned: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[status] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {status.replace('_', ' ')}
    </span>
  );
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function ExperimentTable({
  experiments,
  isLoading,
  hasMore,
  onLoadMore,
}: {
  experiments: Experiment[];
  isLoading: boolean;
  hasMore: boolean;
  onLoadMore: () => void;
}) {
  const { sortedRows, sort, toggleSort } = useSortableTable<
    Experiment,
    'title' | 'experimenter' | 'date' | 'status' | 'tags'
  >(experiments, {
    title: (e) => e.title,
    experimenter: (e) => e.experimenter,
    date: (e) => new Date(e.date).getTime(),
    status: (e) => e.status,
    tags: (e) => e.tags.join(', '),
  });

  return (
    <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <SortHeader sortKey="title" sort={sort} onToggle={toggleSort}>Title</SortHeader>
              <SortHeader sortKey="experimenter" sort={sort} onToggle={toggleSort}>Experimenter</SortHeader>
              <SortHeader sortKey="date" sort={sort} onToggle={toggleSort}>Date</SortHeader>
              <SortHeader sortKey="status" sort={sort} onToggle={toggleSort}>Status</SortHeader>
              <SortHeader sortKey="tags" sort={sort} onToggle={toggleSort}>Tags</SortHeader>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading ? (
              Array.from({ length: 5 }).map((_, i) => (
                <tr key={i} className="animate-pulse">
                  <td className="px-4 py-3">
                    <div className="h-4 w-48 rounded bg-gray-200" />
                  </td>
                  <td className="px-4 py-3">
                    <div className="h-4 w-24 rounded bg-gray-200" />
                  </td>
                  <td className="px-4 py-3">
                    <div className="h-4 w-28 rounded bg-gray-200" />
                  </td>
                  <td className="px-4 py-3">
                    <div className="h-4 w-20 rounded bg-gray-200" />
                  </td>
                  <td className="px-4 py-3">
                    <div className="h-4 w-16 rounded bg-gray-200" />
                  </td>
                </tr>
              ))
            ) : experiments.length === 0 ? (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-8 text-center text-sm text-gray-400"
                >
                  No experiments found.
                </td>
              </tr>
            ) : (
              sortedRows.map((exp) => (
                <tr key={exp.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3">
                    <Link
                      to={`/experiments/${exp.id}`}
                      className="text-sm font-medium text-blue-600 hover:text-blue-800"
                    >
                      {exp.title}
                    </Link>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-700">
                    {exp.experimenter}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                    {formatDate(exp.date)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <StatusBadge status={exp.status} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {exp.tags.map((tag) => (
                        <span
                          key={tag}
                          className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      {hasMore && (
        <div className="border-t border-gray-200 px-4 py-3 text-center">
          <button
            onClick={onLoadMore}
            className="text-sm font-medium text-blue-600 hover:text-blue-800"
          >
            Load more...
          </button>
        </div>
      )}
    </div>
  );
}
