import { useState, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Plasmid } from '../api/client';
import PlasmidForm from '../components/plasmids/PlasmidForm';

const PAGE_SIZE = 50;

const STATUS_BADGES: Record<string, { label: string; className: string }> = {
  complete: { label: 'Complete', className: 'bg-green-100 text-green-800' },
  'in-progress': { label: 'In Progress', className: 'bg-yellow-100 text-yellow-800' },
  'no-build': { label: 'No Build', className: 'bg-gray-100 text-gray-600' },
  disposed: { label: 'Disposed', className: 'bg-red-100 text-red-800' },
  unknown: { label: 'Unknown', className: 'bg-gray-50 text-gray-400' },
};

type SortField = 'lab_id' | 'name' | 'status' | 'size_bp';

interface IngestResults {
  created: string[];
  updated: string[];
  unchanged: string[];
  errors: string[];
}

function IngestResultsPanel({ results }: { results: IngestResults }) {
  const total = results.created.length + results.updated.length +
    results.unchanged.length + results.errors.length;
  return (
    <div className="space-y-3">
      <p className="text-sm font-medium text-gray-700">
        Processed {total} file{total !== 1 ? 's' : ''}
      </p>
      {results.created.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-green-700 uppercase">Created ({results.created.length})</p>
          <ul className="mt-1 text-xs text-gray-600 list-disc list-inside">
            {results.created.map(n => <li key={n}>{n}</li>)}
          </ul>
        </div>
      )}
      {results.updated.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-blue-700 uppercase">Updated ({results.updated.length})</p>
          <ul className="mt-1 text-xs text-gray-600 list-disc list-inside">
            {results.updated.map(n => <li key={n}>{n}</li>)}
          </ul>
        </div>
      )}
      {results.unchanged.length > 0 && (
        <p className="text-xs text-gray-400">{results.unchanged.length} unchanged</p>
      )}
      {results.errors.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-red-700 uppercase">Errors ({results.errors.length})</p>
          <ul className="mt-1 text-xs text-red-600 list-disc list-inside">
            {results.errors.map((e, i) => <li key={i}>{e}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

export default function PlasmidRegistry() {
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState<SortField>('lab_id');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [showVerification, setShowVerification] = useState(false);
  const [showAddForm, setShowAddForm] = useState(false);
  const [showImport, setShowImport] = useState(false);
  const [importFiles, setImportFiles] = useState<File[]>([]);
  const [importResults, setImportResults] = useState<IngestResults | null>(null);
  const [importing, setImporting] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ['plasmids', activeSearch, page, sortBy, sortDir, statusFilter, showVerification],
    queryFn: async () => {
      const params: Record<string, string> = {
        page: String(page),
        page_size: String(PAGE_SIZE),
        sort_by: sortBy,
        sort_dir: sortDir,
      };
      if (activeSearch) params.search = activeSearch;
      if (statusFilter) params.status = statusFilter;
      if (!showVerification) params.exclude_tag = 'verification';
      const res = await api.get<ApiResponse<Plasmid[]>>('/plasmids', { params });
      return res.data;
    },
  });

  const plasmids = query.data?.data ?? [];
  const total = query.data?.meta.total ?? 0;
  const totalPages = Math.ceil(total / PAGE_SIZE);

  const handleSearch = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      setActiveSearch(searchInput.trim());
      setPage(1);
    },
    [searchInput],
  );

  function handleSort(field: SortField) {
    if (sortBy === field) {
      setSortDir(d => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(field);
      setSortDir('asc');
    }
    setPage(1);
  }

  function SortHeader({ field, children }: { field: SortField; children: React.ReactNode }) {
    return (
      <th
        onClick={() => handleSort(field)}
        className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500 cursor-pointer hover:text-gray-700 select-none"
      >
        <span className="inline-flex items-center gap-1">
          {children}
          {sortBy === field && (
            <span className="text-blue-600">{sortDir === 'asc' ? '↑' : '↓'}</span>
          )}
        </span>
      </th>
    );
  }

  async function handleIngest() {
    if (!importFiles.length) return;
    setImporting(true);
    try {
      const formData = new FormData();
      importFiles.forEach(f => formData.append('files', f));
      const res = await api.post<ApiResponse<IngestResults>>(
        '/plasmids/ingest',
        formData,
        { headers: { 'Content-Type': 'multipart/form-data' } },
      );
      setImportResults(res.data.data);
      queryClient.invalidateQueries({ queryKey: ['plasmids'] });
    } catch {
      setImportResults({ created: [], updated: [], unchanged: [], errors: ['Request failed'] });
    } finally {
      setImporting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Plasmid Registry</h1>
          <p className="text-sm text-gray-500">
            {total} plasmid{total !== 1 ? 's' : ''}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setShowAddForm(true)}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            + Add Plasmid
          </button>
          <button
            onClick={() => setShowImport(true)}
            className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Bulk Import
          </button>
        </div>
      </div>

      {/* Search + Status Filter */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search by name, lab ID, backbone..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="w-64 rounded-lg border border-gray-300 px-4 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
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
          onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All statuses</option>
          <option value="complete">Complete</option>
          <option value="in-progress">In Progress</option>
          <option value="no-build">No Build</option>
          <option value="disposed">Disposed</option>
          <option value="unknown">Unknown</option>
        </select>
        <label className="inline-flex items-center gap-2 text-sm text-gray-700">
          <input
            type="checkbox"
            checked={showVerification}
            onChange={(e) => { setShowVerification(e.target.checked); setPage(1); }}
            className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
          />
          Show verification runs
        </label>
      </div>

      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">Unable to fetch plasmids.</p>
        </div>
      )}

      {/* Table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <SortHeader field="lab_id">Lab ID</SortHeader>
                <SortHeader field="name">Name</SortHeader>
                <SortHeader field="status">Status</SortHeader>
                <SortHeader field="size_bp">Size (bp)</SortHeader>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                  Resistance
                </th>
                <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                  GenBank
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {query.isLoading ? (
                Array.from({ length: 5 }).map((_, i) => (
                  <tr key={i} className="animate-pulse">
                    {Array.from({ length: 6 }).map((_, j) => (
                      <td key={j} className="px-4 py-3">
                        <div className="h-4 w-20 rounded bg-gray-200" />
                      </td>
                    ))}
                  </tr>
                ))
              ) : plasmids.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-sm text-gray-400">
                    No plasmids found.
                  </td>
                </tr>
              ) : (
                plasmids.map((p) => {
                  const badge = STATUS_BADGES[p.status] ?? STATUS_BADGES.unknown;
                  return (
                    <tr key={p.id} className="hover:bg-gray-50">
                      <td className="whitespace-nowrap px-4 py-3 text-sm font-mono font-medium text-gray-900">
                        <Link to={`/plasmids/${p.id}`} className="text-blue-600 hover:text-blue-800">
                          {p.lab_id ?? '--'}
                        </Link>
                      </td>
                      <td className="px-4 py-3">
                        <Link
                          to={`/plasmids/${p.id}`}
                          className="text-sm font-medium text-blue-600 hover:text-blue-800"
                        >
                          {p.name}
                        </Link>
                        {p.description && (
                          <p className="truncate text-xs text-gray-400 max-w-xs">{p.description}</p>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${badge.className}`}>
                          {badge.label}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                        {p.size_bp?.toLocaleString() ?? '--'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                        {p.resistance || '--'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-400">
                        {p.genbank_filename ? '📄' : ''}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between border-t border-gray-200 px-4 py-3">
            <p className="text-sm text-gray-500">
              Page {page} of {totalPages} ({total} plasmids)
            </p>
            <div className="flex gap-1">
              <button
                onClick={() => setPage(1)}
                disabled={page === 1}
                className="rounded px-2 py-1 text-xs font-medium text-gray-600 hover:bg-gray-100 disabled:opacity-30"
              >
                ««
              </button>
              <button
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page === 1}
                className="rounded px-2 py-1 text-xs font-medium text-gray-600 hover:bg-gray-100 disabled:opacity-30"
              >
                ‹ Prev
              </button>
              {Array.from({ length: Math.min(totalPages, 7) }, (_, i) => {
                let pageNum: number;
                if (totalPages <= 7) {
                  pageNum = i + 1;
                } else if (page <= 4) {
                  pageNum = i + 1;
                } else if (page >= totalPages - 3) {
                  pageNum = totalPages - 6 + i;
                } else {
                  pageNum = page - 3 + i;
                }
                return (
                  <button
                    key={pageNum}
                    onClick={() => setPage(pageNum)}
                    className={`rounded px-2.5 py-1 text-xs font-medium ${
                      page === pageNum
                        ? 'bg-blue-600 text-white'
                        : 'text-gray-600 hover:bg-gray-100'
                    }`}
                  >
                    {pageNum}
                  </button>
                );
              })}
              <button
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="rounded px-2 py-1 text-xs font-medium text-gray-600 hover:bg-gray-100 disabled:opacity-30"
              >
                Next ›
              </button>
              <button
                onClick={() => setPage(totalPages)}
                disabled={page === totalPages}
                className="rounded px-2 py-1 text-xs font-medium text-gray-600 hover:bg-gray-100 disabled:opacity-30"
              >
                »»
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Add Plasmid drawer */}
      {showAddForm && (
        <PlasmidForm
          onClose={() => setShowAddForm(false)}
          onSuccess={(newPlasmid) => {
            setShowAddForm(false);
            queryClient.invalidateQueries({ queryKey: ['plasmids'] });
            navigate(`/plasmids/${newPlasmid.id}`);
          }}
        />
      )}

      {/* Import GenBank modal */}
      {showImport && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40">
          <div className="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-semibold text-gray-900 mb-4">Bulk Import GenBank Files</h2>

            {!importResults ? (
              <>
                <p className="text-sm text-gray-500 mb-4">
                  Select one or more <code>.gb</code> or <code>.gbk</code> files.
                  Plasmids are matched by name — existing plasmids are updated,
                  new ones are created.
                </p>
                <input
                  type="file"
                  multiple
                  accept=".gb,.gbk,.genbank"
                  onChange={e => setImportFiles(Array.from(e.target.files ?? []))}
                  className="block w-full text-sm text-gray-600"
                />
                {importFiles.length > 0 && (
                  <p className="mt-2 text-xs text-gray-400">
                    {importFiles.length} file{importFiles.length !== 1 ? 's' : ''} selected
                  </p>
                )}
                <div className="mt-6 flex justify-end gap-3">
                  <button onClick={() => { setShowImport(false); setImportFiles([]); }}
                    className="text-sm text-gray-600 hover:text-gray-800">Cancel</button>
                  <button
                    onClick={handleIngest}
                    disabled={importFiles.length === 0 || importing}
                    className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                  >
                    {importing ? 'Importing...' : 'Import'}
                  </button>
                </div>
              </>
            ) : (
              <>
                <IngestResultsPanel results={importResults} />
                <div className="mt-6 flex justify-end">
                  <button
                    onClick={() => {
                      setShowImport(false);
                      setImportFiles([]);
                      setImportResults(null);
                      queryClient.invalidateQueries({ queryKey: ['plasmids'] });
                    }}
                    className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
                  >
                    Done
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
