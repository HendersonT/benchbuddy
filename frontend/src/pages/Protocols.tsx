import { useState, useCallback, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Protocol } from '../api/client';

const PAGE_SIZE = 50;

function CategoryBadge({ category }: { category: string }) {
  const styles: Record<string, string> = {
    molecular_biology: 'bg-purple-100 text-purple-800',
    cell_culture: 'bg-green-100 text-green-800',
    assay: 'bg-blue-100 text-blue-800',
    general: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[category] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {category.replace('_', ' ')}
    </span>
  );
}

type ProtoSort = 'name-asc' | 'name-desc' | 'author-asc' | 'category-asc' | 'version-desc';

function sortProtocols(list: Protocol[], by: ProtoSort): Protocol[] {
  const arr = [...list];
  switch (by) {
    case 'name-asc':
      return arr.sort((a, b) => a.name.localeCompare(b.name));
    case 'name-desc':
      return arr.sort((a, b) => b.name.localeCompare(a.name));
    case 'author-asc':
      return arr.sort((a, b) => a.author.localeCompare(b.author));
    case 'category-asc':
      return arr.sort((a, b) => a.category.localeCompare(b.category));
    case 'version-desc':
      return arr.sort((a, b) => b.current_version - a.current_version);
  }
}

export default function Protocols() {
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [authorFilter, setAuthorFilter] = useState('');
  const [sortBy, setSortBy] = useState<ProtoSort>('name-asc');
  const [cursor, setCursor] = useState<string | null>(null);
  const [allProtocols, setAllProtocols] = useState<Protocol[]>([]);

  const query = useQuery({
    queryKey: ['protocols', activeSearch, categoryFilter, authorFilter, cursor],
    queryFn: async () => {
      const params: Record<string, string> = { limit: String(PAGE_SIZE) };
      if (activeSearch) params.search = activeSearch;
      if (categoryFilter) params.category = categoryFilter;
      if (authorFilter) params.author = authorFilter;
      if (cursor) params.cursor = cursor;
      const res = await api.get<ApiResponse<Protocol[]>>('/protocols', {
        params,
      });
      return res.data;
    },
  });

  // Author dropdown options — derived from a wide unfiltered fetch.
  const authorsQuery = useQuery({
    queryKey: ['protocol-authors'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Protocol[]>>('/protocols', {
        params: { limit: 200 },
      });
      return res.data;
    },
  });
  const knownAuthors = Array.from(
    new Set((authorsQuery.data?.data ?? []).map(p => p.author).filter(Boolean)),
  ).sort();

  useEffect(() => {
    if (query.data?.data) {
      if (cursor) {
        setAllProtocols((prev) => [...prev, ...query.data.data]);
      } else {
        setAllProtocols(query.data.data);
      }
    }
  }, [query.data, cursor]);

  const hasMore = query.data?.meta.has_more ?? false;

  const handleSearch = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      setActiveSearch(searchInput.trim());
      setCursor(null);
      setAllProtocols([]);
    },
    [searchInput],
  );

  const handleLoadMore = useCallback(() => {
    const nextCursor = query.data?.meta.cursor ?? null;
    if (nextCursor) setCursor(nextCursor);
  }, [query.data]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Protocols</h1>
          <p className="text-sm text-gray-500">
            Browse and manage lab protocols
          </p>
        </div>
        <Link
          to="/protocols/new"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          New Protocol
        </Link>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-end gap-3">
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search protocols..."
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
          value={categoryFilter}
          onChange={(e) => {
            setCategoryFilter(e.target.value);
            setCursor(null);
            setAllProtocols([]);
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All categories</option>
          <option value="molecular_biology">Molecular Biology</option>
          <option value="cell_culture">Cell Culture</option>
          <option value="assay">Assay</option>
          <option value="general">General</option>
        </select>
        <select
          value={authorFilter}
          onChange={(e) => {
            setAuthorFilter(e.target.value);
            setCursor(null);
            setAllProtocols([]);
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All authors</option>
          {knownAuthors.map((a) => (
            <option key={a} value={a}>{a}</option>
          ))}
        </select>
        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value as ProtoSort)}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="name-asc">Sort: Name (A→Z)</option>
          <option value="name-desc">Sort: Name (Z→A)</option>
          <option value="author-asc">Sort: Author</option>
          <option value="category-asc">Sort: Category</option>
          <option value="version-desc">Sort: Latest version</option>
        </select>
      </div>

      {/* Error */}
      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch protocols.
          </p>
        </div>
      )}

      {/* Protocol cards */}
      {query.isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className="animate-pulse rounded-lg border border-gray-200 bg-white p-5 shadow-sm"
            >
              <div className="h-4 w-24 rounded bg-gray-200" />
              <div className="mt-2 h-5 w-48 rounded bg-gray-200" />
              <div className="mt-2 h-3 w-32 rounded bg-gray-200" />
            </div>
          ))}
        </div>
      ) : allProtocols.length === 0 ? (
        <div className="py-12 text-center text-sm text-gray-400">
          No protocols found.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {sortProtocols(allProtocols, sortBy).map((proto) => (
            <Link
              key={proto.id}
              to={`/protocols/${proto.id}`}
              className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm transition-colors hover:border-blue-300"
            >
              <div className="flex items-center gap-2">
                <CategoryBadge category={proto.category} />
                <span className="text-xs text-gray-400">
                  v{proto.current_version}
                </span>
                {proto.is_archived && (
                  <span className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-500">
                    archived
                  </span>
                )}
              </div>
              <h3 className="mt-2 text-sm font-semibold text-gray-900">
                {proto.name}
              </h3>
              {proto.description && (
                <p className="mt-1 line-clamp-2 text-xs text-gray-500">
                  {proto.description}
                </p>
              )}
              <p className="mt-2 text-xs text-gray-400">
                by {proto.author}
              </p>
            </Link>
          ))}
        </div>
      )}

      {hasMore && (
        <div className="text-center">
          <button
            onClick={handleLoadMore}
            className="text-sm font-medium text-blue-600 hover:text-blue-800"
          >
            Load more...
          </button>
        </div>
      )}
    </div>
  );
}
