import { useState, useCallback, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Experiment } from '../api/client';
import ExperimentTable from '../components/experiments/ExperimentTable';

const PAGE_SIZE = 50;

export default function Experiments() {
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [experimenterFilter, setExperimenterFilter] = useState('');
  const [cursor, setCursor] = useState<string | null>(null);
  const [allExperiments, setAllExperiments] = useState<Experiment[]>([]);

  const query = useQuery({
    queryKey: [
      'experiments',
      activeSearch,
      statusFilter,
      experimenterFilter,
      cursor,
    ],
    queryFn: async () => {
      const params: Record<string, string> = { limit: String(PAGE_SIZE) };
      if (activeSearch) params.search = activeSearch;
      if (statusFilter) params.status = statusFilter;
      if (experimenterFilter) params.experimenter = experimenterFilter;
      if (cursor) params.cursor = cursor;
      const res = await api.get<ApiResponse<Experiment[]>>('/experiments', {
        params,
      });
      return res.data;
    },
  });

  useEffect(() => {
    if (query.data?.data) {
      if (cursor) {
        setAllExperiments((prev) => [...prev, ...query.data.data]);
      } else {
        setAllExperiments(query.data.data);
      }
    }
  }, [query.data, cursor]);

  const hasMore = query.data?.meta.has_more ?? false;

  const handleSearch = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      setActiveSearch(searchInput.trim());
      setCursor(null);
      setAllExperiments([]);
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
    setExperimenterFilter('');
    setCursor(null);
    setAllExperiments([]);
  }

  const hasFilters = !!(activeSearch || statusFilter || experimenterFilter);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Experiments</h1>
          <p className="text-sm text-gray-500">
            Browse and search experiment log
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/experiments/new"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            New Experiment
          </Link>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-end gap-3">
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search experiments..."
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
            setAllExperiments([]);
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All statuses</option>
          <option value="in_progress">In Progress</option>
          <option value="completed">Completed</option>
          <option value="failed">Failed</option>
          <option value="abandoned">Abandoned</option>
        </select>
        <input
          type="text"
          placeholder="Filter by experimenter"
          value={experimenterFilter}
          onChange={(e) => {
            setExperimenterFilter(e.target.value);
            setCursor(null);
            setAllExperiments([]);
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        />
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
            Unable to fetch experiments.
          </p>
        </div>
      )}

      {/* Table */}
      <ExperimentTable
        experiments={allExperiments}
        isLoading={query.isLoading}
        hasMore={hasMore}
        onLoadMore={handleLoadMore}
      />
    </div>
  );
}
