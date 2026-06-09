import { useState, useCallback, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Project } from '../api/client';
import { useSortableTable } from '../hooks/useSortableTable';
import SortHeader from '../components/common/SortHeader';

const PAGE_SIZE = 50;

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    active: 'bg-green-100 text-green-800',
    on_hold: 'bg-yellow-100 text-yellow-800',
    completed: 'bg-blue-100 text-blue-800',
    archived: 'bg-gray-100 text-gray-800',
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

function formatDate(iso: string | null): string {
  if (!iso) return '--';
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function Projects() {
  const navigate = useNavigate();
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [cursor, setCursor] = useState<string | null>(null);
  const [allProjects, setAllProjects] = useState<Project[]>([]);

  const query = useQuery({
    queryKey: ['projects', activeSearch, statusFilter, cursor],
    queryFn: async () => {
      const params: Record<string, string> = { limit: String(PAGE_SIZE) };
      if (activeSearch) params.search = activeSearch;
      if (statusFilter) params.status = statusFilter;
      if (cursor) params.cursor = cursor;
      const res = await api.get<ApiResponse<Project[]>>('/projects', {
        params,
      });
      return res.data;
    },
  });

  useEffect(() => {
    if (query.data?.data) {
      if (cursor) {
        setAllProjects((prev) => [...prev, ...query.data.data]);
      } else {
        setAllProjects(query.data.data);
      }
    }
  }, [query.data, cursor]);

  const hasMore = query.data?.meta.has_more ?? false;

  const handleSearch = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      setActiveSearch(searchInput.trim());
      setCursor(null);
      setAllProjects([]);
    },
    [searchInput],
  );

  const handleLoadMore = useCallback(() => {
    const nextCursor = query.data?.meta.cursor ?? null;
    if (nextCursor) setCursor(nextCursor);
  }, [query.data]);

  function resetFilters() {
    setActiveSearch('');
    setSearchInput('');
    setStatusFilter('');
    setCursor(null);
    setAllProjects([]);
  }

  const hasFilters = !!(activeSearch || statusFilter);

  const { sortedRows, sort, toggleSort } = useSortableTable<
    Project,
    'name' | 'pi' | 'status' | 'start' | 'end'
  >(allProjects, {
    name: (p) => p.name,
    pi: (p) => p.pi,
    status: (p) => p.status,
    start: (p) => (p.start_date ? new Date(p.start_date).getTime() : 0),
    end: (p) => (p.target_end_date ? new Date(p.target_end_date).getTime() : 0),
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Projects</h1>
          <p className="text-sm text-gray-500">
            Browse and manage research projects
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/projects/new"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            New Project
          </Link>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-end gap-3">
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search projects..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="rounded-lg border border-gray-300 px-4 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
          <button
            type="submit"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            Search
          </button>
        </form>
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setCursor(null);
            setAllProjects([]);
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="on_hold">On Hold</option>
          <option value="completed">Completed</option>
          <option value="archived">Archived</option>
        </select>
        {hasFilters && (
          <button
            onClick={resetFilters}
            className="text-sm font-medium text-gray-500 hover:text-gray-700"
          >
            Clear filters
          </button>
        )}
      </div>

      {/* Error */}
      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch projects.
          </p>
        </div>
      )}

      {/* Table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <SortHeader sortKey="name" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Name</SortHeader>
              <SortHeader sortKey="pi" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">PI</SortHeader>
              <SortHeader sortKey="status" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Status</SortHeader>
              <SortHeader sortKey="start" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Start Date</SortHeader>
              <SortHeader sortKey="end" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Target End Date</SortHeader>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {query.isLoading && allProjects.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-sm text-gray-500">
                  Loading projects...
                </td>
              </tr>
            )}
            {!query.isLoading && allProjects.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-sm text-gray-500">
                  No projects found.
                </td>
              </tr>
            )}
            {sortedRows.map((project) => (
              <tr
                key={project.id}
                onClick={() => navigate(`/projects/${project.id}`)}
                className="cursor-pointer hover:bg-gray-50"
              >
                <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-gray-900">
                  {project.name}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                  {project.pi || '--'}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm">
                  <StatusBadge status={project.status} />
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                  {formatDate(project.start_date)}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                  {formatDate(project.target_end_date)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Load more */}
      {hasMore && (
        <div className="flex justify-center">
          <button
            onClick={handleLoadMore}
            disabled={query.isFetching}
            className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            {query.isFetching ? 'Loading...' : 'Load More'}
          </button>
        </div>
      )}
    </div>
  );
}
