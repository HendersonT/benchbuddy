import { useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Equipment } from '../api/client';
import { useSortableTable } from '../hooks/useSortableTable';
import SortHeader from '../components/common/SortHeader';

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    operational: 'bg-green-100 text-green-800',
    needs_maintenance: 'bg-amber-100 text-amber-800',
    out_of_service: 'bg-red-100 text-red-800',
    decommissioned: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[status] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {status.replace(/_/g, ' ')}
    </span>
  );
}

export default function EquipmentRegistry() {
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const query = useQuery({
    queryKey: ['equipment', activeSearch, statusFilter],
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (activeSearch) params.search = activeSearch;
      if (statusFilter) params.status = statusFilter;
      const res = await api.get<ApiResponse<Equipment[]>>('/equipment', {
        params,
      });
      return res.data;
    },
  });

  const equipment = query.data?.data ?? [];

  const { sortedRows, sort, toggleSort } = useSortableTable<
    Equipment,
    'name' | 'model' | 'manufacturer' | 'status' | 'cert'
  >(equipment, {
    name: (e) => e.name,
    model: (e) => e.model,
    manufacturer: (e) => e.manufacturer,
    status: (e) => e.status,
    cert: (e) => (e.certification_expiry ? new Date(e.certification_expiry).getTime() : 0),
  });

  const handleSearch = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      setActiveSearch(searchInput.trim());
    },
    [searchInput],
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Equipment</h1>
          <p className="text-sm text-gray-500">
            Lab equipment registry and maintenance
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-end gap-3">
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search equipment..."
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
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All statuses</option>
          <option value="operational">Operational</option>
          <option value="needs_maintenance">Needs Maintenance</option>
          <option value="out_of_service">Out of Service</option>
          <option value="decommissioned">Decommissioned</option>
        </select>
      </div>

      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch equipment.
          </p>
        </div>
      )}

      {/* Table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <SortHeader sortKey="name" sort={sort} onToggle={toggleSort}>Name</SortHeader>
                <SortHeader sortKey="model" sort={sort} onToggle={toggleSort}>Model</SortHeader>
                <SortHeader sortKey="manufacturer" sort={sort} onToggle={toggleSort}>Manufacturer</SortHeader>
                <SortHeader sortKey="status" sort={sort} onToggle={toggleSort}>Status</SortHeader>
                <SortHeader sortKey="cert" sort={sort} onToggle={toggleSort}>Cert. Expiry</SortHeader>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {query.isLoading ? (
                Array.from({ length: 5 }).map((_, i) => (
                  <tr key={i} className="animate-pulse">
                    <td className="px-4 py-3">
                      <div className="h-4 w-40 rounded bg-gray-200" />
                    </td>
                    <td className="px-4 py-3">
                      <div className="h-4 w-32 rounded bg-gray-200" />
                    </td>
                    <td className="px-4 py-3">
                      <div className="h-4 w-28 rounded bg-gray-200" />
                    </td>
                    <td className="px-4 py-3">
                      <div className="h-4 w-24 rounded bg-gray-200" />
                    </td>
                    <td className="px-4 py-3">
                      <div className="h-4 w-20 rounded bg-gray-200" />
                    </td>
                  </tr>
                ))
              ) : equipment.length === 0 ? (
                <tr>
                  <td
                    colSpan={5}
                    className="px-4 py-8 text-center text-sm text-gray-400"
                  >
                    No equipment found.
                  </td>
                </tr>
              ) : (
                sortedRows.map((eq) => (
                  <tr key={eq.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3">
                      <Link
                        to={`/equipment/${eq.id}`}
                        className="text-sm font-medium text-blue-600 hover:text-blue-800"
                      >
                        {eq.name}
                      </Link>
                      {eq.serial_number && (
                        <p className="text-xs text-gray-400">
                          S/N: {eq.serial_number}
                        </p>
                      )}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-700">
                      {eq.model}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                      {eq.manufacturer}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <StatusBadge status={eq.status} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                      {eq.certification_expiry
                        ? new Date(eq.certification_expiry).toLocaleDateString(
                            'en-US',
                            { month: 'short', day: 'numeric', year: 'numeric' },
                          )
                        : '--'}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
