import { useState, useRef, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api, { purchaseOrdersApi } from '../api/client';
import type {
  ApiResponse,
  PurchaseOrder,
  Supplier,
  POLine,
} from '../api/client';
import { useSortableTable } from '../hooks/useSortableTable';
import SortHeader from '../components/common/SortHeader';

// ---------------------------------------------------------------------------
// Status badge with color coding
// ---------------------------------------------------------------------------

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    pending: 'bg-yellow-100 text-yellow-800',
    placed: 'bg-blue-100 text-blue-800',
    received: 'bg-green-100 text-green-800',
    complete: 'bg-green-100 text-green-800',
    cancelled: 'bg-gray-100 text-gray-500',
  };
  const cls = styles[status.toLowerCase()] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${cls}`}
    >
      {status}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Format date helper
// ---------------------------------------------------------------------------

function formatDate(iso: string | null): string {
  if (!iso) return '--';
  const d = new Date(iso);
  return d.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

// ---------------------------------------------------------------------------
// Format currency helper
// ---------------------------------------------------------------------------

function formatCurrency(value: string | number | null): string {
  if (value === null || value === '') return '--';
  const n = Number(value);
  if (!Number.isFinite(n)) return '--';
  return n.toLocaleString('en-US', {
    style: 'currency',
    currency: 'USD',
  });
}

// ---------------------------------------------------------------------------
// PO lines detail panel — loaded on expand
// ---------------------------------------------------------------------------

function POLinesPanel({ orderId }: { orderId: string }) {
  const detailQuery = useQuery({
    queryKey: ['purchase-order-detail', orderId],
    queryFn: async () => {
      const res = await api.get<
        ApiResponse<{ purchase_order: PurchaseOrder; lines: POLine[] }>
      >(`/purchase-orders/${orderId}`);
      return res.data;
    },
  });

  const lines = detailQuery.data?.data?.lines ?? [];

  if (detailQuery.isLoading) {
    return (
      <div className="px-6 py-4 text-sm text-gray-400">
        Loading PO lines...
      </div>
    );
  }

  if (detailQuery.error) {
    return (
      <div className="px-6 py-4 text-sm text-red-600">
        Failed to load PO details.
      </div>
    );
  }

  if (lines.length === 0) {
    return (
      <div className="px-6 py-4 text-sm text-gray-400">
        No line items for this purchase order.
      </div>
    );
  }

  return (
    <div className="px-6 py-4">
      <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-500">
        Line Items ({lines.length})
      </h4>
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Part
              </th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                SKU
              </th>
              <th className="px-4 py-2 text-right text-xs font-semibold uppercase tracking-wider text-gray-500">
                Qty Ordered
              </th>
              <th className="px-4 py-2 text-right text-xs font-semibold uppercase tracking-wider text-gray-500">
                Price
              </th>
              <th className="px-4 py-2 text-right text-xs font-semibold uppercase tracking-wider text-gray-500">
                Received
              </th>
              <th className="px-4 py-2 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Notes
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {lines.map((line) => (
              <tr key={line.id}>
                <td className="whitespace-nowrap px-4 py-2 text-sm text-gray-900">
                  <Link
                    to={`/inventory/${line.part_id}`}
                    className="font-medium text-blue-600 hover:text-blue-800 hover:underline"
                  >
                    {line.part_name || line.part_id.slice(0, 8)}
                  </Link>
                </td>
                <td className="whitespace-nowrap px-4 py-2 text-sm text-gray-600">
                  {line.part_ipn || '--'}
                </td>
                <td className="whitespace-nowrap px-4 py-2 text-right text-sm text-gray-900">
                  {line.quantity}
                </td>
                <td className="whitespace-nowrap px-4 py-2 text-right text-sm font-medium text-gray-900">
                  ${Number(line.price).toFixed(2)}
                </td>
                <td className="whitespace-nowrap px-4 py-2 text-right text-sm text-gray-600">
                  {line.received}
                </td>
                <td className="px-4 py-2 text-sm text-gray-500">
                  {line.notes || '--'}
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot className="bg-gray-50">
            <tr>
              <td
                colSpan={3}
                className="px-4 py-2 text-right text-xs font-semibold uppercase text-gray-500"
              >
                Total
              </td>
              <td className="whitespace-nowrap px-4 py-2 text-right text-sm font-bold text-gray-900">
                $
                {lines
                  .reduce((sum, l) => sum + Number(l.price) * l.quantity, 0)
                  .toFixed(2)}
              </td>
              <td colSpan={2} />
            </tr>
          </tfoot>
        </table>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// CSV Import Button
// ---------------------------------------------------------------------------

function CsvImportButton() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [message, setMessage] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const importMutation = useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append('file', file);
      const res = await api.post('/purchase-orders/import', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      return res.data;
    },
    onSuccess: (response) => {
      const d = response?.data ?? {};
      const parts: string[] = [];
      if (d.format === 'po_csv') {
        if (d.purchase_orders_created)
          parts.push(`${d.purchase_orders_created} new POs`);
        if (d.po_lines_created)
          parts.push(`${d.po_lines_created} lines`);
        if (d.parts_created)
          parts.push(`${d.parts_created} new parts`);
        if (d.suppliers_created)
          parts.push(`${d.suppliers_created} new suppliers`);
        if (d.purchase_orders_skipped)
          parts.push(`${d.purchase_orders_skipped} skipped (already imported)`);
      } else {
        if (d.imported) parts.push(`${d.imported} imported`);
        if (d.skipped) parts.push(`${d.skipped} skipped`);
      }
      const summary = parts.length ? parts.join(', ') : 'no changes';
      setMessage({ type: 'success', text: `Imported: ${summary}.` });
      queryClient.invalidateQueries({ queryKey: ['purchase-orders'] });
      queryClient.invalidateQueries({ queryKey: ['suppliers'] });
      setTimeout(() => setMessage(null), 10000);
    },
    onError: (err: unknown) => {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail ?? 'Check the file format and try again.';
      setMessage({
        type: 'error',
        text: `Failed to import CSV: ${detail}`,
      });
      setTimeout(() => setMessage(null), 10000);
    },
  });

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) {
      importMutation.mutate(file);
      // Reset the input so the same file can be re-selected
      e.target.value = '';
    }
  }

  return (
    <div className="flex items-center gap-3">
      <input
        ref={fileInputRef}
        type="file"
        accept=".csv"
        className="hidden"
        onChange={handleFileChange}
      />
      <button
        type="button"
        onClick={() => fileInputRef.current?.click()}
        disabled={importMutation.isPending}
        className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none disabled:opacity-50"
      >
        {importMutation.isPending ? 'Importing...' : 'Import purchasing CSV'}
      </button>
      {message && (
        <span
          className={`text-sm font-medium ${
            message.type === 'success' ? 'text-green-600' : 'text-red-600'
          }`}
        >
          {message.text}
        </span>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// PurchaseOrders page
// ---------------------------------------------------------------------------

export default function PurchaseOrders() {
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');

  // Debounce the search box: route the term to the server (~300ms idle).
  useEffect(() => {
    const handle = setTimeout(() => {
      setActiveSearch(searchInput.trim());
    }, 300);
    return () => clearTimeout(handle);
  }, [searchInput]);

  // Fetch purchase orders — server-side search so item-name matches work.
  const posQuery = useQuery({
    queryKey: ['purchase-orders', activeSearch],
    queryFn: async () => {
      const res = await purchaseOrdersApi.list({
        search: activeSearch || undefined,
        limit: 200,
      });
      return res.data;
    },
  });

  // Fetch suppliers for name resolution
  const suppliersQuery = useQuery({
    queryKey: ['suppliers'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Supplier[]>>('/suppliers');
      return res.data;
    },
  });

  const purchaseOrders = posQuery.data?.data ?? [];
  const suppliers = suppliersQuery.data?.data ?? [];

  // Build supplier lookup map
  const supplierMap = new Map<string, string>();
  for (const s of suppliers) {
    supplierMap.set(s.id, s.name);
  }

  // Search is applied server-side; the fetched list is already filtered.
  const filteredOrders = purchaseOrders;

  const { sortedRows, sort, toggleSort } = useSortableTable<
    PurchaseOrder,
    'reference' | 'supplier' | 'date' | 'status' | 'total' | 'notes'
  >(filteredOrders, {
    reference: (po) => po.reference,
    supplier: (po) => supplierMap.get(po.supplier_id) ?? '',
    date: (po) => (po.order_date ? new Date(po.order_date).getTime() : 0),
    status: (po) => po.status,
    total: (po) => (po.total !== null ? Number(po.total) : 0),
    notes: (po) => po.notes,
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
      {/* Header + Search + Import */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">
            Purchase Orders
          </h1>
          <p className="text-sm text-gray-500">
            Browse purchase orders and import purchasing system CSV data
          </p>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <CsvImportButton />
          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="text"
              placeholder="Search POs..."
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
      {posQuery.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch purchase orders. Make sure the API is running and
            you are authenticated.
          </p>
        </div>
      )}

      {/* PO table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        {posQuery.isLoading ? (
          <div className="px-5 py-12 text-center text-sm text-gray-400">
            Loading purchase orders...
          </div>
        ) : filteredOrders.length === 0 ? (
          <div className="px-5 py-12 text-center text-sm text-gray-400">
            {activeSearch
              ? 'No purchase orders match your search.'
              : 'No purchase orders found.'}
          </div>
        ) : (
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <SortHeader sortKey="reference" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Reference</SortHeader>
                <SortHeader sortKey="supplier" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Supplier</SortHeader>
                <SortHeader sortKey="date" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Date</SortHeader>
                <SortHeader sortKey="status" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Status</SortHeader>
                <SortHeader sortKey="total" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-right text-xs font-semibold uppercase tracking-wider text-gray-500">Total</SortHeader>
                <SortHeader sortKey="notes" sort={sort} onToggle={toggleSort} className="px-6 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Notes</SortHeader>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {sortedRows.map((po) => (
                <PORow
                  key={po.id}
                  order={po}
                  supplierName={supplierMap.get(po.supplier_id) ?? '--'}
                  isExpanded={expandedId === po.id}
                  onToggle={() => toggleExpand(po.id)}
                />
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Summary */}
      {!posQuery.isLoading && (
        <p className="text-xs text-gray-400">
          {filteredOrders.length} order
          {filteredOrders.length !== 1 ? 's' : ''}
          {activeSearch ? ' matching' : ' total'}
        </p>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// PO table row with expandable detail
// ---------------------------------------------------------------------------

function PORow({
  order,
  supplierName,
  isExpanded,
  onToggle,
}: {
  order: PurchaseOrder;
  supplierName: string;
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
            {order.reference || order.id.slice(0, 8)}
          </div>
        </td>
        <td className="whitespace-nowrap px-6 py-4 text-sm text-gray-600">
          {supplierName}
        </td>
        <td className="whitespace-nowrap px-6 py-4 text-sm text-gray-600">
          {formatDate(order.order_date)}
        </td>
        <td className="whitespace-nowrap px-6 py-4">
          <StatusBadge status={order.status} />
        </td>
        <td className="whitespace-nowrap px-6 py-4 text-right text-sm font-medium text-gray-900">
          {formatCurrency(order.total)}
          {order.line_count !== null && (
            <span className="ml-1 text-xs font-normal text-gray-400">
              ({order.line_count} line{order.line_count !== 1 ? 's' : ''})
            </span>
          )}
        </td>
        <td className="max-w-xs truncate px-6 py-4 text-sm text-gray-500">
          {order.notes || '--'}
        </td>
      </tr>
      {isExpanded && (
        <tr>
          <td colSpan={6} className="border-t border-gray-100 bg-gray-50">
            <POLinesPanel orderId={order.id} />
          </td>
        </tr>
      )}
    </>
  );
}
