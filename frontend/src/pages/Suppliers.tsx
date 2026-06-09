import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Supplier, SupplierPart } from '../api/client';
import { useSortableTable } from '../hooks/useSortableTable';
import SortHeader from '../components/common/SortHeader';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';

// ---------------------------------------------------------------------------
// Supplier detail (linked parts) — loaded on expand
// ---------------------------------------------------------------------------

function SupplierPartsPanel({ supplier }: { supplier: Supplier }) {
  const queryClient = useQueryClient();
  const supplierId = supplier.id;
  const [editingDescription, setEditingDescription] = useState(false);
  const [pendingDescription, setPendingDescription] = useState('');

  const descMutation = useMutation({
    mutationFn: async (body: { description: string }) => {
      await api.patch(`/suppliers/${supplierId}`, body);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suppliers'] });
      queryClient.invalidateQueries({ queryKey: ['supplier-detail', supplierId] });
      queryClient.invalidateQueries({
        queryKey: ['wiki-backlinks', 'supplier', supplierId],
      });
      setEditingDescription(false);
    },
  });

  const partsQuery = useQuery({
    queryKey: ['supplier-detail', supplierId],
    queryFn: async () => {
      const res = await api.get<
        ApiResponse<{ supplier: Supplier; supplier_parts: SupplierPart[] }>
      >(`/suppliers/${supplierId}`);
      return res.data;
    },
  });

  const parts = partsQuery.data?.data?.supplier_parts ?? [];
  const detailSupplier = partsQuery.data?.data?.supplier ?? supplier;

  return (
    <div className="px-6 py-4 space-y-4">
      {/* Description */}
      <div>
        <div className="flex items-center justify-between">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-500">
            Description
          </h4>
          {!editingDescription && (
            <button
              type="button"
              onClick={() => {
                setPendingDescription(detailSupplier.description || '');
                setEditingDescription(true);
              }}
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              Edit
            </button>
          )}
        </div>
        {editingDescription ? (
          <div className="mt-2 space-y-2">
            <RichMarkdownEditor
              value={pendingDescription}
              onChange={setPendingDescription}
              minHeight={100}
              placeholder="Description… type [[ to link to a lab entity"
            />
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() =>
                  descMutation.mutate({ description: pendingDescription })
                }
                disabled={descMutation.isPending}
                className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {descMutation.isPending ? 'Saving…' : 'Save'}
              </button>
              <button
                type="button"
                onClick={() => setEditingDescription(false)}
                disabled={descMutation.isPending}
                className="rounded-lg border border-gray-300 px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50"
              >
                Cancel
              </button>
            </div>
          </div>
        ) : detailSupplier.description ? (
          <div className="mt-1 text-sm text-gray-700">
            <MarkdownView value={detailSupplier.description} />
          </div>
        ) : (
          <p className="mt-1 text-sm text-gray-400 italic">No description.</p>
        )}
      </div>

      {/* Linked Parts */}
      <div>
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-500">
          Linked Parts ({parts.length})
        </h4>
        {partsQuery.isLoading ? (
          <p className="text-sm text-gray-400">Loading linked parts...</p>
        ) : partsQuery.error ? (
          <p className="text-sm text-red-600">Failed to load supplier details.</p>
        ) : parts.length === 0 ? (
          <p className="text-sm text-gray-400">No linked parts for this supplier.</p>
        ) : (
          <SupplierPartsTable parts={parts} />
        )}
      </div>

      {/* Backlinks */}
      <BacklinksPanel type="supplier" id={supplierId} />
    </div>
  );
}

function SupplierPartsTable({ parts }: { parts: SupplierPart[] }) {
  return (
    <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                SKU
              </th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Manufacturer
              </th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                MPN
              </th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Pack Size
              </th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Price
              </th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Note
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {parts.map((sp) => (
              <tr key={sp.id}>
                <td className="whitespace-nowrap px-4 py-2 text-sm text-gray-600">
                  {sp.sku || '--'}
                </td>
                <td className="whitespace-nowrap px-4 py-2 text-sm text-gray-900">
                  {sp.manufacturer || '--'}
                </td>
                <td className="whitespace-nowrap px-4 py-2 text-sm text-gray-600">
                  {sp.mpn || '--'}
                </td>
                <td className="whitespace-nowrap px-4 py-2 text-sm text-gray-600">
                  {sp.pack_size || '--'}
                </td>
                <td className="whitespace-nowrap px-4 py-2 text-sm font-medium text-gray-900">
                  ${Number(sp.price).toFixed(2)}
                </td>
                <td className="px-4 py-2 text-sm text-gray-500">
                  {sp.note || '--'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Suppliers page
// ---------------------------------------------------------------------------

export default function Suppliers() {
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');

  const suppliersQuery = useQuery({
    queryKey: ['suppliers'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Supplier[]>>('/suppliers');
      return res.data;
    },
  });

  const suppliers = suppliersQuery.data?.data ?? [];

  // Client-side filtering
  const filteredSuppliers = activeSearch
    ? suppliers.filter(
        (s) =>
          s.name.toLowerCase().includes(activeSearch.toLowerCase()) ||
          s.description.toLowerCase().includes(activeSearch.toLowerCase()),
      )
    : suppliers;

  const { sortedRows, sort, toggleSort } = useSortableTable<
    Supplier,
    'name' | 'website' | 'phone' | 'description'
  >(filteredSuppliers, {
    name: (s) => s.name,
    website: (s) => s.website,
    phone: (s) => s.phone,
    description: (s) => s.description,
  });

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setActiveSearch(searchInput.trim());
  }

  function toggleExpand(id: string) {
    setExpandedId((prev) => (prev === id ? null : id));
  }

  return (
    <div className="space-y-6">
      {/* Header + Search */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Suppliers</h1>
          <p className="text-sm text-gray-500">
            Manage suppliers and view linked parts
          </p>
        </div>
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search suppliers..."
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

      {/* Active search filter */}
      {activeSearch && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-3 py-1 text-xs font-medium text-blue-700">
            Search: {activeSearch}
            <button
              onClick={() => {
                setSearchInput('');
                setActiveSearch('');
              }}
              className="ml-1 hover:text-blue-900"
            >
              x
            </button>
          </span>
        </div>
      )}

      {/* Error banner */}
      {suppliersQuery.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch suppliers. Make sure the API is running and you are
            authenticated.
          </p>
        </div>
      )}

      {/* Suppliers table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        {suppliersQuery.isLoading ? (
          <div className="px-5 py-12 text-center text-sm text-gray-400">
            Loading suppliers...
          </div>
        ) : filteredSuppliers.length === 0 ? (
          <div className="px-5 py-12 text-center text-sm text-gray-400">
            {activeSearch
              ? 'No suppliers match your search.'
              : 'No suppliers found.'}
          </div>
        ) : (
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <SortHeader sortKey="name" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Name</SortHeader>
                <SortHeader sortKey="website" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Website</SortHeader>
                <SortHeader sortKey="phone" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Phone</SortHeader>
                <SortHeader sortKey="description" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Description</SortHeader>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {sortedRows.map((supplier) => (
                <SupplierRow
                  key={supplier.id}
                  supplier={supplier}
                  isExpanded={expandedId === supplier.id}
                  onToggle={() => toggleExpand(supplier.id)}
                />
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Summary */}
      {!suppliersQuery.isLoading && (
        <p className="text-xs text-gray-400">
          {filteredSuppliers.length} supplier
          {filteredSuppliers.length !== 1 ? 's' : ''}
          {activeSearch ? ' matching' : ' total'}
        </p>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Supplier table row with expandable detail
// ---------------------------------------------------------------------------

function SupplierRow({
  supplier,
  isExpanded,
  onToggle,
}: {
  supplier: Supplier;
  isExpanded: boolean;
  onToggle: () => void;
}) {
  return (
    <>
      <tr
        className="cursor-pointer hover:bg-gray-50"
        onClick={onToggle}
      >
        <td className="whitespace-nowrap px-6 py-4 text-sm font-medium text-gray-900">
          <div className="flex items-center gap-2">
            <span
              className={`inline-block text-xs text-gray-400 transition-transform ${
                isExpanded ? 'rotate-90' : ''
              }`}
            >
              &#9654;
            </span>
            {supplier.name}
          </div>
        </td>
        <td className="whitespace-nowrap px-6 py-4 text-sm text-blue-600">
          {supplier.website ? (
            <a
              href={
                supplier.website.startsWith('http')
                  ? supplier.website
                  : `https://${supplier.website}`
              }
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="hover:underline"
            >
              {supplier.website}
            </a>
          ) : (
            <span className="text-gray-400">--</span>
          )}
        </td>
        <td className="whitespace-nowrap px-6 py-4 text-sm text-gray-600">
          {supplier.phone || '--'}
        </td>
        <td className="max-w-xs truncate px-6 py-4 text-sm text-gray-500">
          {supplier.description || '--'}
        </td>
      </tr>
      {isExpanded && (
        <tr>
          <td colSpan={4} className="border-t border-gray-100 bg-gray-50">
            <SupplierPartsPanel supplier={supplier} />
          </td>
        </tr>
      )}
    </>
  );
}
