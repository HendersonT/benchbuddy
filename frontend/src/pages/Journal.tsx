import { useState, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Project } from '../api/client';
import { journalApi } from '../api/client';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const STATUS_BADGE: Record<string, string> = {
  draft: 'bg-yellow-100 text-yellow-700',
  published: 'bg-green-100 text-green-700',
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatDate(iso: string): string {
  return new Date(iso + 'T00:00:00').toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

function excerpt(content: string, maxLen = 150): string {
  const plain = content.replace(/[#*_`~>\[\]()-]/g, '');
  return plain.length > maxLen ? plain.slice(0, maxLen) + '…' : plain;
}

// ---------------------------------------------------------------------------
// Skeleton cards
// ---------------------------------------------------------------------------

function SkeletonCards() {
  return (
    <>
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} className="animate-pulse rounded-lg border border-gray-200 bg-white p-5">
          <div className="flex gap-4">
            <div className="h-10 w-20 rounded bg-gray-200" />
            <div className="flex-1 space-y-2">
              <div className="h-4 w-48 rounded bg-gray-200" />
              <div className="h-3 w-32 rounded bg-gray-200" />
              <div className="h-3 w-full rounded bg-gray-200" />
            </div>
          </div>
        </div>
      ))}
    </>
  );
}

// ---------------------------------------------------------------------------
// Journal list page
// ---------------------------------------------------------------------------

export default function Journal() {
  const navigate = useNavigate();

  // Filter state
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [selectedProject, setSelectedProject] = useState('');
  const [selectedStatus, setSelectedStatus] = useState('');
  const [selectedAuthor, setSelectedAuthor] = useState('');
  const [sortBy, setSortBy] = useState<'date-desc' | 'date-asc' | 'title-asc' | 'author-asc' | 'status-asc'>('date-desc');

  // Fetch projects for filter dropdown
  const projectsQuery = useQuery({
    queryKey: ['projects'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Project[]>>('/projects');
      return res.data;
    },
  });
  const projects = projectsQuery.data?.data ?? [];

  // Fetch journal entries — server applies filters, client sorts the result.
  // Pulled all-at-once because the dataset is small (~hundreds of entries).
  const entriesQuery = useQuery({
    queryKey: ['journal-entries', activeSearch, dateFrom, dateTo, selectedProject, selectedStatus, selectedAuthor],
    queryFn: async () => {
      const params: Parameters<typeof journalApi.list>[0] = { limit: 2000 };
      if (activeSearch) params!.search = activeSearch;
      if (dateFrom) params!.date_from = dateFrom;
      if (dateTo) params!.date_to = dateTo;
      if (selectedProject) params!.project_id = selectedProject;
      if (selectedStatus) params!.status = selectedStatus;
      if (selectedAuthor) params!.author_id = selectedAuthor;
      const res = await journalApi.list(params);
      return res.data;
    },
  });

  // Author dropdown options — derived from a separate unfiltered fetch so the
  // list of choices doesn't shrink when filters are applied.
  const authorsQuery = useQuery({
    queryKey: ['journal-authors'],
    queryFn: async () => {
      const res = await journalApi.list({ limit: 2000 });
      return res.data;
    },
  });

  const knownAuthors = (() => {
    const seen = new Map<string, string>();
    for (const e of authorsQuery.data?.data ?? []) {
      if (e.author_name) seen.set(e.author_id, e.author_name);
    }
    return Array.from(seen.entries()).sort((a, b) => a[1].localeCompare(b[1]));
  })();

  const entries = entriesQuery.data?.data ?? [];

  const sortedEntries = [...entries].sort((a, b) => {
    switch (sortBy) {
      case 'date-desc': return b.date.localeCompare(a.date);
      case 'date-asc':  return a.date.localeCompare(b.date);
      case 'title-asc': return a.title.localeCompare(b.title);
      case 'author-asc': return (a.author_name ?? '').localeCompare(b.author_name ?? '');
      case 'status-asc': return a.status.localeCompare(b.status);
    }
  });

  const handleSearch = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      setActiveSearch(searchInput.trim());
    },
    [searchInput],
  );

  const clearFilters = useCallback(() => {
    setSearchInput('');
    setActiveSearch('');
    setDateFrom('');
    setDateTo('');
    setSelectedProject('');
    setSelectedStatus('');
    setSelectedAuthor('');
  }, []);

  const hasActiveFilters = activeSearch || dateFrom || dateTo || selectedProject || selectedStatus || selectedAuthor;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Lab Journal</h1>
          <p className="text-sm text-gray-500">Daily lab notes and observations</p>
        </div>
        <Link
          to="/journal/new"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
        >
          New Entry
        </Link>
      </div>

      {/* Filters */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:flex-wrap">
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search entries..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="rounded-lg border border-gray-300 px-4 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
          <button
            type="submit"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
          >
            Search
          </button>
        </form>

        <div className="flex gap-2 items-end flex-wrap">
          <div>
            <label className="block text-xs text-gray-500 mb-1">From</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => { setDateFrom(e.target.value); }}
              className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs text-gray-500 mb-1">To</label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => { setDateTo(e.target.value); }}
              className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
          </div>

          <select
            value={selectedProject}
            onChange={(e) => { setSelectedProject(e.target.value); }}
            className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          >
            <option value="">All Projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>

          <select
            value={selectedStatus}
            onChange={(e) => { setSelectedStatus(e.target.value); }}
            className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="draft">Draft</option>
            <option value="published">Published</option>
          </select>

          <select
            value={selectedAuthor}
            onChange={(e) => { setSelectedAuthor(e.target.value); }}
            className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          >
            <option value="">All Authors</option>
            {knownAuthors.map(([id, name]) => (
              <option key={id} value={id}>{name}</option>
            ))}
          </select>

          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
            className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          >
            <option value="date-desc">Sort: Newest first</option>
            <option value="date-asc">Sort: Oldest first</option>
            <option value="title-asc">Sort: Title (A→Z)</option>
            <option value="author-asc">Sort: Author</option>
            <option value="status-asc">Sort: Status</option>
          </select>
        </div>
      </div>

      {/* Active filter chips */}
      {hasActiveFilters && (
        <div className="flex flex-wrap items-center gap-2">
          {activeSearch && (
            <span className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-3 py-1 text-xs font-medium text-blue-700">
              Search: {activeSearch}
              <button onClick={() => { setSearchInput(''); setActiveSearch(''); }} className="ml-1 hover:text-blue-900">×</button>
            </span>
          )}
          {dateFrom && (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              From: {dateFrom}
              <button onClick={() => setDateFrom('')} className="ml-1 hover:text-gray-900">×</button>
            </span>
          )}
          {dateTo && (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              To: {dateTo}
              <button onClick={() => setDateTo('')} className="ml-1 hover:text-gray-900">×</button>
            </span>
          )}
          {selectedProject && (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              Project: {projects.find((p) => p.id === selectedProject)?.name ?? '...'}
              <button onClick={() => setSelectedProject('')} className="ml-1 hover:text-gray-900">×</button>
            </span>
          )}
          {selectedStatus && (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              Status: {selectedStatus}
              <button onClick={() => setSelectedStatus('')} className="ml-1 hover:text-gray-900">×</button>
            </span>
          )}
          {selectedAuthor && (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              Author: {knownAuthors.find(([id]) => id === selectedAuthor)?.[1] ?? '...'}
              <button onClick={() => setSelectedAuthor('')} className="ml-1 hover:text-gray-900">×</button>
            </span>
          )}
          <button onClick={clearFilters} className="text-xs text-gray-500 hover:text-gray-700 underline">
            Clear all
          </button>
        </div>
      )}

      {/* Error banner */}
      {entriesQuery.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch journal entries. Make sure the API is running and you are authenticated.
          </p>
        </div>
      )}

      {/* Entry cards */}
      <div className="space-y-3">
        {entriesQuery.isLoading ? (
          <SkeletonCards />
        ) : entries.length === 0 ? (
          <div className="rounded-lg border border-gray-200 bg-white flex flex-col items-center justify-center py-16 text-center">
            <p className="text-sm text-gray-500">No journal entries found.</p>
            <p className="mt-1 text-xs text-gray-400">
              {hasActiveFilters ? 'Try adjusting your filters.' : 'Create your first entry to get started.'}
            </p>
          </div>
        ) : (
          sortedEntries.map((entry) => (
            <div
              key={entry.id}
              onClick={() => navigate(`/journal/${entry.id}`)}
              className="cursor-pointer rounded-lg border border-gray-200 bg-white p-5 shadow-sm transition-colors hover:bg-gray-50"
            >
              <div className="flex gap-4">
                {/* Date column */}
                <div className="shrink-0 text-center">
                  <p className="text-sm font-semibold text-blue-600">
                    {formatDate(entry.date)}
                  </p>
                </div>

                {/* Content column */}
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="text-sm font-semibold text-gray-900 truncate">
                      {entry.title}
                    </h3>
                    <span
                      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium capitalize ${
                        STATUS_BADGE[entry.status] ?? 'bg-gray-100 text-gray-600'
                      }`}
                    >
                      {entry.status}
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-gray-500">{entry.author_name}</p>
                  <p className="mt-1 text-sm text-gray-600 line-clamp-2">
                    {excerpt(entry.content)}
                  </p>

                  {/* Tags + meta row */}
                  <div className="mt-2 flex items-center gap-2 flex-wrap">
                    {entry.tags.slice(0, 5).map((tag) => (
                      <span
                        key={tag}
                        className="inline-flex items-center rounded-full bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700"
                      >
                        {tag}
                      </span>
                    ))}
                    {entry.tags.length > 5 && (
                      <span className="text-xs text-gray-400">+{entry.tags.length - 5}</span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Summary */}
      {!entriesQuery.isLoading && (
        <p className="text-xs text-gray-400">
          {entries.length} entr{entries.length !== 1 ? 'ies' : 'y'}
          {hasActiveFilters ? ' matching' : ' shown'}
        </p>
      )}
    </div>
  );
}
