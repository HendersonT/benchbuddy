import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, OrderRequest } from '../api/client';
import { useSortableTable } from '../hooks/useSortableTable';
import SortHeader from '../components/common/SortHeader';

const URGENCY_RANK: Record<string, number> = { critical: 0, urgent: 1, routine: 2 };
const STATUS_RANK: Record<string, number> = {
  submitted: 0, deferred: 1, ordered: 2, received: 3, cancelled: 4,
};

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    submitted: 'bg-blue-100 text-blue-800',
    ordered: 'bg-purple-100 text-purple-800',
    received: 'bg-teal-100 text-teal-800',
    cancelled: 'bg-red-100 text-red-800',
    deferred: 'bg-amber-100 text-amber-800',
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${styles[status] ?? 'bg-gray-100 text-gray-800'}`}>
      {status}
    </span>
  );
}

function UrgencyBadge({ urgency }: { urgency: string }) {
  const styles: Record<string, string> = {
    routine: 'bg-gray-100 text-gray-700',
    urgent: 'bg-yellow-100 text-yellow-800',
    critical: 'bg-red-100 text-red-800',
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${styles[urgency] ?? 'bg-gray-100 text-gray-800'}`}>
      {urgency}
    </span>
  );
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

export default function OrderRequests() {
  const navigate = useNavigate();
  const [statusFilter, setStatusFilter] = useState('');

  const query = useQuery({
    queryKey: ['order-requests', statusFilter],
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (statusFilter) params.status = statusFilter;
      const res = await api.get<ApiResponse<OrderRequest[]>>('/ordering/requests', { params });
      return res.data;
    },
  });

  const requests = query.data?.data ?? [];

  const { sortedRows, sort, toggleSort } = useSortableTable<
    OrderRequest,
    'description' | 'quantity' | 'requester' | 'urgency' | 'status' | 'created'
  >(requests, {
    description: (r) => r.description,
    quantity: (r) => r.quantity,
    requester: (r) => r.requester_name ?? '',
    urgency: (r) => URGENCY_RANK[r.urgency] ?? 99,
    status: (r) => STATUS_RANK[r.status] ?? 99,
    created: (r) => new Date(r.created_at).getTime(),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Order Requests</h1>
          <p className="text-sm text-gray-500">Manage lab ordering workflow</p>
        </div>
        <Link
          to="/orders/new"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          New Request
        </Link>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">All statuses</option>
          <option value="submitted">Submitted</option>
          <option value="ordered">Ordered</option>
          <option value="received">Received</option>
          <option value="deferred">Deferred</option>
          <option value="cancelled">Cancelled</option>
        </select>
        {statusFilter && (
          <button onClick={() => setStatusFilter('')} className="text-sm font-medium text-gray-500 hover:text-gray-700">
            Clear filter
          </button>
        )}
      </div>

      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">Unable to fetch order requests.</p>
        </div>
      )}

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <SortHeader sortKey="description" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Description</SortHeader>
              <SortHeader sortKey="quantity" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Qty</SortHeader>
              <SortHeader sortKey="requester" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Requester</SortHeader>
              <SortHeader sortKey="urgency" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Urgency</SortHeader>
              <SortHeader sortKey="status" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Status</SortHeader>
              <SortHeader sortKey="created" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Created</SortHeader>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {query.isLoading && (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-sm text-gray-500">Loading...</td></tr>
            )}
            {!query.isLoading && requests.length === 0 && (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-sm text-gray-500">No order requests found.</td></tr>
            )}
            {sortedRows.map((r) => (
              <tr key={r.id} onClick={() => navigate(`/orders/${r.id}`)} className="cursor-pointer hover:bg-gray-50">
                <td className="px-4 py-3 text-sm font-medium text-gray-900 truncate max-w-xs">{r.description}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">{r.quantity}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">{r.requester_name ?? '—'}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm"><UrgencyBadge urgency={r.urgency} /></td>
                <td className="whitespace-nowrap px-4 py-3 text-sm"><StatusBadge status={r.status} /></td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">{formatDate(r.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
