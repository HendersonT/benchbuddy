import { useState, useCallback } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Reference, Collection } from '../api/client';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const REFERENCE_TYPES = ['paper', 'grant', 'thesis', 'protocol_ref', 'other'];

const TYPE_BADGE_COLORS: Record<string, string> = {
  paper: 'bg-blue-100 text-blue-700',
  grant: 'bg-green-100 text-green-700',
  thesis: 'bg-purple-100 text-purple-700',
  protocol_ref: 'bg-amber-100 text-amber-700',
  other: 'bg-gray-100 text-gray-600',
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function typeBadge(refType: string) {
  const colors = TYPE_BADGE_COLORS[refType] ?? TYPE_BADGE_COLORS.other;
  const label = refType === 'protocol_ref' ? 'protocol' : refType;
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${colors}`}
    >
      {label}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Skeleton rows
// ---------------------------------------------------------------------------

function SkeletonRows() {
  return (
    <>
      {Array.from({ length: 6 }).map((_, i) => (
        <tr key={i} className="animate-pulse">
          <td className="px-4 py-3"><div className="h-4 w-48 rounded bg-gray-200" /></td>
          <td className="px-4 py-3"><div className="h-4 w-32 rounded bg-gray-200" /></td>
          <td className="px-4 py-3"><div className="h-4 w-10 rounded bg-gray-200" /></td>
          <td className="px-4 py-3"><div className="h-4 w-24 rounded bg-gray-200" /></td>
          <td className="px-4 py-3"><div className="h-4 w-16 rounded bg-gray-200" /></td>
          <td className="px-4 py-3"><div className="h-4 w-20 rounded bg-gray-200" /></td>
        </tr>
      ))}
    </>
  );
}

// ---------------------------------------------------------------------------
// References page
// ---------------------------------------------------------------------------

export default function References() {
  const navigate = useNavigate();

  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');
  const [selectedType, setSelectedType] = useState('');
  const [selectedTag, setSelectedTag] = useState('');
  const [selectedCollectionId, setSelectedCollectionId] = useState('');

  // Fetch references
  const refsQuery = useQuery({
    queryKey: ['references', activeSearch, selectedType, selectedTag, selectedCollectionId],
    queryFn: async () => {
      const params: Record<string, string> = { limit: '100' };
      if (activeSearch) params.search = activeSearch;
      if (selectedType) params.reference_type = selectedType;
      if (selectedTag) params.tag = selectedTag;
      if (selectedCollectionId) params.collection_id = selectedCollectionId;
      const res = await api.get<ApiResponse<Reference[]>>('/references', { params });
      return res.data;
    },
  });

  // Fetch tags for filter
  const tagsQuery = useQuery({
    queryKey: ['reference-tags'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<string[]>>('/references/tags');
      return res.data;
    },
  });

  // Fetch collections for filter
  const collectionsQuery = useQuery({
    queryKey: ['collections'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Collection[]>>('/collections');
      return res.data;
    },
  });

  const references = refsQuery.data?.data ?? [];
  const tags = tagsQuery.data?.data ?? [];
  const collections = collectionsQuery.data?.data ?? [];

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
    setSelectedType('');
    setSelectedTag('');
    setSelectedCollectionId('');
  }, []);

  const hasActiveFilters = activeSearch || selectedType || selectedTag || selectedCollectionId;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">References</h1>
          <p className="text-sm text-gray-500">
            Literature, papers, grants, and other references
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/collections"
            className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
          >
            Collections
          </Link>
          <Link
            to="/references/new"
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
          >
            Add Reference
          </Link>
        </div>
      </div>

      {/* Search + Filters */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search references..."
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

        <select
          value={selectedType}
          onChange={(e) => setSelectedType(e.target.value)}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All Types</option>
          {REFERENCE_TYPES.map((t) => (
            <option key={t} value={t}>
              {t === 'protocol_ref' ? 'Protocol' : t.charAt(0).toUpperCase() + t.slice(1)}
            </option>
          ))}
        </select>

        <select
          value={selectedTag}
          onChange={(e) => setSelectedTag(e.target.value)}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All Tags</option>
          {tags.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>

        <select
          value={selectedCollectionId}
          onChange={(e) => setSelectedCollectionId(e.target.value)}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All Collections</option>
          {collections.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </div>

      {/* Active filters */}
      {hasActiveFilters && (
        <div className="flex flex-wrap items-center gap-2">
          {activeSearch && (
            <span className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-3 py-1 text-xs font-medium text-blue-700">
              Search: {activeSearch}
              <button onClick={() => { setSearchInput(''); setActiveSearch(''); }} className="ml-1 hover:text-blue-900">×</button>
            </span>
          )}
          {selectedType && (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              Type: {selectedType}
              <button onClick={() => setSelectedType('')} className="ml-1 hover:text-gray-900">×</button>
            </span>
          )}
          {selectedTag && (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              Tag: {selectedTag}
              <button onClick={() => setSelectedTag('')} className="ml-1 hover:text-gray-900">×</button>
            </span>
          )}
          {selectedCollectionId && (
            <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
              Collection: {collections.find((c) => c.id === selectedCollectionId)?.name ?? '...'}
              <button onClick={() => setSelectedCollectionId('')} className="ml-1 hover:text-gray-900">×</button>
            </span>
          )}
          <button onClick={clearFilters} className="text-xs text-gray-500 hover:text-gray-700 underline">
            Clear all
          </button>
        </div>
      )}

      {/* Error banner */}
      {refsQuery.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch references. Make sure the API is running and you are authenticated.
          </p>
        </div>
      )}

      {/* References table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        {!refsQuery.isLoading && references.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-center">
            <p className="text-sm text-gray-500">No references found.</p>
            <p className="mt-1 text-xs text-gray-400">
              {hasActiveFilters ? 'Try adjusting your filters.' : 'Add your first reference to get started.'}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Title</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Authors</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Year</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Journal</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Type</th>
                  <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Tags</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {refsQuery.isLoading ? (
                  <SkeletonRows />
                ) : (
                  references.map((ref) => (
                    <tr
                      key={ref.id}
                      onClick={() => navigate(`/references/${ref.id}`)}
                      className="cursor-pointer transition-colors hover:bg-gray-50"
                    >
                      <td className="px-4 py-3 text-sm font-medium text-gray-900 max-w-xs">
                        <span className="line-clamp-2">{ref.title}</span>
                      </td>
                      <td className="px-4 py-3 text-sm text-gray-500 max-w-[200px]">
                        <span className="line-clamp-1">{ref.authors || '--'}</span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                        {ref.year ?? '--'}
                      </td>
                      <td className="px-4 py-3 text-sm text-gray-500 max-w-[180px]">
                        <span className="line-clamp-1">{ref.journal || '--'}</span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-sm">
                        {typeBadge(ref.reference_type)}
                      </td>
                      <td className="px-4 py-3 text-sm">
                        <div className="flex flex-wrap gap-1">
                          {ref.tags.slice(0, 3).map((tag) => (
                            <span
                              key={tag}
                              className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600"
                            >
                              {tag}
                            </span>
                          ))}
                          {ref.tags.length > 3 && (
                            <span className="text-xs text-gray-400">+{ref.tags.length - 3}</span>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Summary */}
      {!refsQuery.isLoading && (
        <p className="text-xs text-gray-400">
          {references.length} reference{references.length !== 1 ? 's' : ''}
          {hasActiveFilters ? ' matching' : ' total'}
        </p>
      )}
    </div>
  );
}
