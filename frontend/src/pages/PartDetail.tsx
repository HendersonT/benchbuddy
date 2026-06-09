import { useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Part, StockItem, Transaction, Category } from '../api/client';
import StockItemsList from '../components/inventory/StockItemsList';
import TransactionHistory from '../components/inventory/TransactionHistory';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';
import LinkedTasksPanel from '../components/tasks/embed/LinkedTasksPanel';

// ---------------------------------------------------------------------------
// Types for price history (PO line data)
// ---------------------------------------------------------------------------

interface POLine {
  id: string;
  purchase_order_id: string;
  part_id: string;
  quantity: number;
  price: string;
  received: number;
  notes: string;
}

// ---------------------------------------------------------------------------
// Receive Stock Form
// ---------------------------------------------------------------------------

function ReceiveStockForm({
  partId,
  onClose,
}: {
  partId: string;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [quantity, setQuantity] = useState('');
  const [lotNumber, setLotNumber] = useState('');
  const [notes, setNotes] = useState('');

  const mutation = useMutation({
    mutationFn: async (body: {
      quantity: number;
      lot_number?: string;
      notes?: string;
    }) => {
      const res = await api.post(`/parts/${partId}/stock/receive`, body);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['part-stock', partId] });
      queryClient.invalidateQueries({ queryKey: ['part-transactions', partId] });
      onClose();
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const qty = parseFloat(quantity);
    if (isNaN(qty) || qty <= 0) return;
    mutation.mutate({
      quantity: qty,
      lot_number: lotNumber || undefined,
      notes: notes || undefined,
    });
  }

  return (
    <div className="rounded-lg border border-green-200 bg-green-50 p-4">
      <h3 className="mb-3 text-sm font-semibold text-gray-900">
        Receive Stock
      </h3>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Quantity *
            </label>
            <input
              type="number"
              step="any"
              min="0.01"
              required
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="e.g. 5"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Lot Number
            </label>
            <input
              type="text"
              value={lotNumber}
              onChange={(e) => setLotNumber(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Optional"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Notes
            </label>
            <input
              type="text"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Optional"
            />
          </div>
        </div>
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={mutation.isPending}
            className="rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 focus:ring-2 focus:ring-green-500 focus:ring-offset-2 focus:outline-none disabled:opacity-50"
          >
            {mutation.isPending ? 'Receiving...' : 'Receive'}
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
          >
            Cancel
          </button>
        </div>
        {mutation.error && (
          <p className="text-sm text-red-600">
            Failed to receive stock. Please try again.
          </p>
        )}
      </form>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Deduct Stock Form
// ---------------------------------------------------------------------------

function DeductStockForm({
  partId,
  stockItems,
  onClose,
}: {
  partId: string;
  stockItems: StockItem[];
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [stockItemId, setStockItemId] = useState(
    stockItems.length > 0 ? stockItems[0].id : '',
  );
  const [quantity, setQuantity] = useState('');
  const [reason, setReason] = useState('');

  const mutation = useMutation({
    mutationFn: async (body: {
      stock_item_id: string;
      quantity: number;
      reason: string;
    }) => {
      const res = await api.post(`/parts/${partId}/stock/deduct`, body);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['part-stock', partId] });
      queryClient.invalidateQueries({ queryKey: ['part-transactions', partId] });
      onClose();
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const qty = parseFloat(quantity);
    if (isNaN(qty) || qty <= 0 || !stockItemId) return;
    mutation.mutate({
      stock_item_id: stockItemId,
      quantity: qty,
      reason,
    });
  }

  const availableItems = stockItems.filter(
    (item) => item.status !== 'depleted',
  );

  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-4">
      <h3 className="mb-3 text-sm font-semibold text-gray-900">
        Deduct Stock
      </h3>
      {availableItems.length === 0 ? (
        <div>
          <p className="text-sm text-gray-500">
            No stock items available to deduct from.
          </p>
          <button
            type="button"
            onClick={onClose}
            className="mt-2 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
          >
            Cancel
          </button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="flex flex-col gap-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-gray-700">
                Stock Item *
              </label>
              <select
                required
                value={stockItemId}
                onChange={(e) => setStockItemId(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              >
                {availableItems.map((item) => (
                  <option key={item.id} value={item.id}>
                    Qty: {item.quantity}
                    {item.lot_number ? ` | Lot: ${item.lot_number}` : ''}
                    {' | '}
                    {item.status}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-gray-700">
                Quantity *
              </label>
              <input
                type="number"
                step="any"
                min="0.01"
                required
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g. 1"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-gray-700">
                Reason
              </label>
              <input
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g. Used in experiment"
              />
            </div>
          </div>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 focus:ring-2 focus:ring-red-500 focus:ring-offset-2 focus:outline-none disabled:opacity-50"
            >
              {mutation.isPending ? 'Deducting...' : 'Deduct'}
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
            >
              Cancel
            </button>
          </div>
          {mutation.error && (
            <p className="text-sm text-red-600">
              Failed to deduct stock. Please try again.
            </p>
          )}
        </form>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Price History / Supplier Info section
// ---------------------------------------------------------------------------

function PriceHistorySection({ partId }: { partId: string }) {
  const priceQuery = useQuery({
    queryKey: ['part-price-history', partId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<POLine[]>>(
        `/parts/${partId}/price-history`,
      );
      return res.data;
    },
  });

  const lines = priceQuery.data?.data ?? [];

  if (priceQuery.isLoading) {
    return (
      <div className="py-4 text-center text-sm text-gray-400">Loading...</div>
    );
  }

  if (lines.length === 0) {
    return (
      <div className="py-4 text-center text-sm text-gray-400">
        No purchase history for this part.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              PO
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Qty Ordered
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Price
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Received
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Notes
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {lines.map((line) => (
            <tr key={line.id}>
              <td className="whitespace-nowrap px-4 py-3 text-sm text-blue-600">
                {line.purchase_order_id.slice(0, 8)}...
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-900">
                {line.quantity}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-gray-900">
                ${parseFloat(line.price).toFixed(2)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                {line.received}
              </td>
              <td className="px-4 py-3 text-sm text-gray-500">
                {line.notes || '--'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main PartDetail page
// ---------------------------------------------------------------------------

export default function PartDetail() {
  const { id } = useParams<{ id: string }>();
  const partId = id!;
  const queryClient = useQueryClient();

  const [showReceiveForm, setShowReceiveForm] = useState(false);
  const [showDeductForm, setShowDeductForm] = useState(false);
  const [editingCategory, setEditingCategory] = useState(false);
  const [pendingCategoryId, setPendingCategoryId] = useState<string>('');
  const [editingNotes, setEditingNotes] = useState(false);
  const [pendingDescription, setPendingDescription] = useState('');
  const [pendingNotes, setPendingNotes] = useState('');

  const notesMutation = useMutation({
    mutationFn: async (body: { description: string; notes: string }) => {
      await api.patch(`/parts/${partId}`, body);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['part', partId] });
      queryClient.invalidateQueries({ queryKey: ['wiki-backlinks', 'part', partId] });
      setEditingNotes(false);
    },
  });

  const categoryMutation = useMutation({
    mutationFn: async (newCategoryId: string) => {
      await api.patch(`/parts/${partId}`, { category_id: newCategoryId || null });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['part', partId] });
      queryClient.invalidateQueries({ queryKey: ['categories-with-counts'] });
      setEditingCategory(false);
    },
  });

  // Fetch part details
  const partQuery = useQuery({
    queryKey: ['part', partId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Part>>(`/parts/${partId}`);
      return res.data;
    },
  });

  // Fetch stock items
  const stockQuery = useQuery({
    queryKey: ['part-stock', partId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<StockItem[]>>(
        `/parts/${partId}/stock`,
      );
      return res.data;
    },
  });

  // Fetch transactions
  const transactionsQuery = useQuery({
    queryKey: ['part-transactions', partId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Transaction[]>>(
        `/parts/${partId}/transactions`,
      );
      return res.data;
    },
  });

  // Fetch category for display name
  const categoriesQuery = useQuery({
    queryKey: ['categories'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Category[]>>('/categories');
      return res.data;
    },
  });

  const part = partQuery.data?.data;
  const stockItems = stockQuery.data?.data ?? [];
  const transactions = transactionsQuery.data?.data ?? [];
  const categories = categoriesQuery.data?.data ?? [];

  const categoryName =
    part?.category_id
      ? categories.find((c) => c.id === part.category_id)?.name ?? '--'
      : '--';

  // Loading state for whole page
  if (partQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-6 w-32 rounded bg-gray-200" />
          <div className="h-8 w-64 rounded bg-gray-200" />
          <div className="h-4 w-96 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  // Error state
  if (partQuery.error || !part) {
    return (
      <div className="space-y-4">
        <Link
          to="/inventory"
          className="text-sm font-medium text-blue-600 hover:text-blue-800"
        >
          &larr; Back to Inventory
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load part details. The part may not exist or the API may
            be unavailable.
          </p>
        </div>
      </div>
    );
  }

  // Compute total stock
  const totalStock = stockItems.reduce((sum, item) => sum + item.quantity, 0);
  const isLowStock = part.reorder_threshold > 0 && totalStock < part.reorder_threshold;

  return (
    <div className="space-y-6">
      {/* Breadcrumb / back link */}
      <Link
        to="/inventory"
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back to Inventory
      </Link>

      {/* Part header */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-3">
              {part.ipn && (
                <span className="inline-flex items-center rounded-full bg-blue-100 px-3 py-1 text-sm font-medium text-blue-800">
                  {part.ipn}
                </span>
              )}
              {part.is_archived && (
                <span className="inline-flex items-center rounded-full bg-gray-100 px-3 py-1 text-sm font-medium text-gray-600">
                  Archived
                </span>
              )}
            </div>
            <h1 className="mt-2 text-2xl font-bold text-gray-900">
              {part.name}
            </h1>
            {part.description && !editingNotes && (
              <div className="mt-1 text-sm text-gray-700">
                <MarkdownView value={part.description} />
              </div>
            )}
          </div>
          <div className="flex shrink-0 gap-2">
            <Link
              to={`/orders/new?part_id=${part.id}`}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
            >
              Request More
            </Link>
            <button
              type="button"
              onClick={() => {
                setShowReceiveForm(true);
                setShowDeductForm(false);
              }}
              className="rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 focus:ring-2 focus:ring-green-500 focus:ring-offset-2 focus:outline-none"
            >
              Receive Stock
            </button>
            <button
              type="button"
              onClick={() => {
                setShowDeductForm(true);
                setShowReceiveForm(false);
              }}
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 focus:ring-2 focus:ring-red-500 focus:ring-offset-2 focus:outline-none"
            >
              Deduct Stock
            </button>
          </div>
        </div>

        {/* Key info grid */}
        <div className="mt-4 grid grid-cols-2 gap-4 border-t border-gray-100 pt-4 sm:grid-cols-4">
          <div>
            <p className="text-xs font-medium text-gray-500">Category</p>
            {editingCategory ? (
              <div className="mt-0.5 flex flex-wrap items-center gap-1">
                <select
                  value={pendingCategoryId}
                  onChange={(e) => setPendingCategoryId(e.target.value)}
                  className="rounded border border-gray-300 px-2 py-1 text-sm"
                  disabled={categoryMutation.isPending}
                >
                  <option value="">— None —</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => categoryMutation.mutate(pendingCategoryId)}
                  disabled={categoryMutation.isPending}
                  className="rounded bg-blue-600 px-2 py-1 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {categoryMutation.isPending ? 'Saving…' : 'Save'}
                </button>
                <button
                  type="button"
                  onClick={() => setEditingCategory(false)}
                  disabled={categoryMutation.isPending}
                  className="rounded border border-gray-300 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
              </div>
            ) : (
              <div className="mt-0.5 flex items-center gap-2">
                <p className="text-sm text-gray-900">{categoryName}</p>
                <button
                  type="button"
                  onClick={() => {
                    setPendingCategoryId(part.category_id ?? '');
                    setEditingCategory(true);
                  }}
                  className="text-xs font-medium text-blue-600 hover:text-blue-800"
                >
                  Change
                </button>
              </div>
            )}
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Units</p>
            <p className="mt-0.5 text-sm text-gray-900">{part.units}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Total Stock</p>
            <p
              className={`mt-0.5 text-sm font-medium ${
                isLowStock ? 'text-red-600' : 'text-gray-900'
              }`}
            >
              {stockQuery.isLoading ? '--' : totalStock}
              {isLowStock && ' (low)'}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">
              Reorder Threshold
            </p>
            <p className="mt-0.5 text-sm text-gray-900">
              {part.reorder_threshold > 0 ? part.reorder_threshold : '--'}
            </p>
          </div>
          {part.cas_number && (
            <div>
              <p className="text-xs font-medium text-gray-500">CAS Number</p>
              <p className="mt-0.5 text-sm text-gray-900">{part.cas_number}</p>
            </div>
          )}
          {part.notes && !editingNotes && (
            <div className="col-span-2 sm:col-span-3">
              <p className="text-xs font-medium text-gray-500">Notes</p>
              <div className="mt-0.5 text-sm text-gray-900">
                <MarkdownView value={part.notes} />
              </div>
            </div>
          )}
        </div>

        {/* Edit description/notes */}
        <div className="mt-4 border-t border-gray-100 pt-4">
          {editingNotes ? (
            <div className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-gray-700">
                  Description
                </label>
                <RichMarkdownEditor
                  value={pendingDescription}
                  onChange={setPendingDescription}
                  minHeight={100}
                  placeholder="Description… type [[ to link to a lab entity"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-gray-700">
                  Notes
                </label>
                <RichMarkdownEditor
                  value={pendingNotes}
                  onChange={setPendingNotes}
                  minHeight={100}
                  placeholder="Notes… type [[ to link to a lab entity"
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    notesMutation.mutate({
                      description: pendingDescription,
                      notes: pendingNotes,
                    })
                  }
                  disabled={notesMutation.isPending}
                  className="rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {notesMutation.isPending ? 'Saving…' : 'Save'}
                </button>
                <button
                  type="button"
                  onClick={() => setEditingNotes(false)}
                  disabled={notesMutation.isPending}
                  className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => {
                setPendingDescription(part.description || '');
                setPendingNotes(part.notes || '');
                setEditingNotes(true);
              }}
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              Edit description &amp; notes
            </button>
          )}
        </div>
      </div>

      {/* Receive / Deduct inline forms */}
      {showReceiveForm && (
        <ReceiveStockForm
          partId={partId}
          onClose={() => setShowReceiveForm(false)}
        />
      )}
      {showDeductForm && (
        <DeductStockForm
          partId={partId}
          stockItems={stockItems}
          onClose={() => setShowDeductForm(false)}
        />
      )}

      {/* Stock Items */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">
          Stock Items
        </h2>
        <StockItemsList
          stockItems={stockItems}
          isLoading={stockQuery.isLoading}
        />
      </div>

      {/* Transaction History */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">
          Transaction History
        </h2>
        <TransactionHistory
          transactions={transactions}
          isLoading={transactionsQuery.isLoading}
        />
      </div>

      {/* Price History / Supplier Info */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">
          Purchase History
        </h2>
        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
          <PriceHistorySection partId={partId} />
        </div>
      </div>

      <LinkedTasksPanel entityType="part" entityId={partId} />

      <BacklinksPanel type="part" id={partId} />
    </div>
  );
}
