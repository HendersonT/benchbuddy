import { useState, useCallback, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Part, Category } from '../api/client';
import CategorySidebar from '../components/inventory/CategorySidebar';
import PartsTable from '../components/inventory/PartsTable';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const PAGE_SIZE = 50;

// ---------------------------------------------------------------------------
// InventoryBrowser page
// ---------------------------------------------------------------------------

export default function InventoryBrowser() {
  const [searchParams, setSearchParams] = useSearchParams();

  // Read initial search from URL query param (e.g. /inventory?search=FBS)
  const urlSearch = searchParams.get('search') ?? '';

  const [searchInput, setSearchInput] = useState(urlSearch);
  const [activeSearch, setActiveSearch] = useState(urlSearch);
  const [selectedCategoryId, setSelectedCategoryId] = useState<string | null>(
    null,
  );
  const [cursor, setCursor] = useState<string | null>(null);
  const [allParts, setAllParts] = useState<Part[]>([]);

  // Sync if URL search param changes externally (e.g. browser back/forward)
  useEffect(() => {
    const s = searchParams.get('search') ?? '';
    setSearchInput(s);
    setActiveSearch(s);
  }, [searchParams]);

  // Fetch parts
  const partsQuery = useQuery({
    queryKey: ['parts', activeSearch, selectedCategoryId, cursor],
    queryFn: async () => {
      const params: Record<string, string> = { limit: String(PAGE_SIZE) };
      if (activeSearch) params.search = activeSearch;
      if (selectedCategoryId) params.category_id = selectedCategoryId;
      if (cursor) params.cursor = cursor;
      const res = await api.get<ApiResponse<Part[]>>('/parts', { params });
      return res.data;
    },
  });

  // Fetch categories (for the table's category name display)
  const categoriesQuery = useQuery({
    queryKey: ['categories'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Category[]>>('/categories');
      return res.data;
    },
  });

  // Accumulate parts across pages
  useEffect(() => {
    if (partsQuery.data?.data) {
      if (cursor) {
        // Appending next page
        setAllParts((prev) => [...prev, ...partsQuery.data.data]);
      } else {
        // Fresh search / filter change
        setAllParts(partsQuery.data.data);
      }
    }
  }, [partsQuery.data, cursor]);

  const hasMore = partsQuery.data?.meta.has_more ?? false;
  const categories = categoriesQuery.data?.data ?? [];

  // Handlers
  const handleSearch = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      const trimmed = searchInput.trim();
      setActiveSearch(trimmed);
      setCursor(null);
      setAllParts([]);
      // Update URL so the search is bookmarkable
      if (trimmed) {
        setSearchParams({ search: trimmed });
      } else {
        setSearchParams({});
      }
    },
    [searchInput, setSearchParams],
  );

  const handleCategoryChange = useCallback((categoryId: string | null) => {
    setSelectedCategoryId(categoryId);
    setCursor(null);
    setAllParts([]);
  }, []);

  const handleLoadMore = useCallback(() => {
    const nextCursor = partsQuery.data?.meta.cursor ?? null;
    if (nextCursor) {
      setCursor(nextCursor);
    }
  }, [partsQuery.data]);

  return (
    <div className="flex items-start gap-6">
      {/* Category sidebar (sticky so it stays visible while the page scrolls) */}
      <div className="sticky top-0">
        <CategorySidebar
          selectedCategoryId={selectedCategoryId}
          onSelectCategory={handleCategoryChange}
        />
      </div>

      {/* Main content — flows naturally; <main> in Layout handles scroll */}
      <div className="flex min-w-0 flex-1 flex-col gap-4">
        {/* Header + Search */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Inventory</h1>
            <p className="text-sm text-gray-500">
              Browse and search parts catalog
            </p>
          </div>
          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="text"
              placeholder="Search parts..."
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
        </div>

        {/* Active filters */}
        {(activeSearch || selectedCategoryId) && (
          <div className="flex flex-wrap items-center gap-2">
            {activeSearch && (
              <span className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-3 py-1 text-xs font-medium text-blue-700">
                Search: {activeSearch}
                <button
                  onClick={() => {
                    setSearchInput('');
                    setActiveSearch('');
                    setCursor(null);
                    setAllParts([]);
                    setSearchParams({});
                  }}
                  className="ml-1 hover:text-blue-900"
                >
                  x
                </button>
              </span>
            )}
            {selectedCategoryId && (
              <span className="inline-flex items-center gap-1 rounded-full bg-gray-100 px-3 py-1 text-xs font-medium text-gray-700">
                Category:{' '}
                {categories.find((c) => c.id === selectedCategoryId)?.name ??
                  '...'}
                <button
                  onClick={() => handleCategoryChange(null)}
                  className="ml-1 hover:text-gray-900"
                >
                  x
                </button>
              </span>
            )}
          </div>
        )}

        {/* Error banner */}
        {partsQuery.error && (
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
            <p className="text-sm font-medium text-amber-800">
              Unable to fetch parts. Make sure the API is running and you are
              authenticated.
            </p>
          </div>
        )}

        {/* Parts table */}
        <PartsTable
          parts={allParts}
          categories={categories}
          isLoading={partsQuery.isLoading}
          hasMore={hasMore}
          onLoadMore={handleLoadMore}
        />
      </div>
    </div>
  );
}
