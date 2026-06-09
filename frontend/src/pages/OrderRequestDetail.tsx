import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, OrderRequest, OrderComment } from '../api/client';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';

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

const STATUS_ACTIONS: Record<string, { label: string; next: string; style: string }[]> = {
  submitted: [
    { label: 'Mark Ordered', next: 'ordered', style: 'bg-purple-600 hover:bg-purple-700 text-white' },
    { label: 'Defer', next: 'deferred', style: 'bg-amber-600 hover:bg-amber-700 text-white' },
    { label: 'Cancel', next: 'cancelled', style: 'bg-red-600 hover:bg-red-700 text-white' },
  ],
  ordered: [{ label: 'Mark Received', next: 'received', style: 'bg-teal-600 hover:bg-teal-700 text-white' }],
  deferred: [
    { label: 'Mark Ordered', next: 'ordered', style: 'bg-purple-600 hover:bg-purple-700 text-white' },
    { label: 'Resubmit', next: 'submitted', style: 'bg-blue-600 hover:bg-blue-700 text-white' },
    { label: 'Cancel', next: 'cancelled', style: 'bg-red-600 hover:bg-red-700 text-white' },
  ],
};

export default function OrderRequestDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [comment, setComment] = useState('');

  const requestQuery = useQuery({
    queryKey: ['order-request', id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<OrderRequest>>(`/ordering/requests/${id}`);
      return res.data;
    },
    enabled: !!id,
  });

  const commentsQuery = useQuery({
    queryKey: ['order-request-comments', id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<OrderComment[]>>(`/ordering/requests/${id}/comments`);
      return res.data;
    },
    enabled: !!id,
  });

  const statusMutation = useMutation({
    mutationFn: async (newStatus: string) => {
      await api.patch(`/ordering/requests/${id}`, { status: newStatus });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['order-request', id] });
    },
  });

  const commentMutation = useMutation({
    mutationFn: async () => {
      await api.post(`/ordering/requests/${id}/comments`, { comment });
    },
    onSuccess: () => {
      setComment('');
      queryClient.invalidateQueries({ queryKey: ['order-request-comments', id] });
    },
  });

  const request = requestQuery.data?.data;
  const comments = commentsQuery.data?.data ?? [];

  if (requestQuery.isLoading) {
    return <div className="flex items-center justify-center py-12"><p className="text-sm text-gray-500">Loading...</p></div>;
  }

  if (!request) {
    return (
      <div className="space-y-4">
        <button onClick={() => navigate('/orders')} className="text-sm text-blue-600 hover:underline">Back to Orders</button>
        <p className="text-sm text-gray-500">Order request not found.</p>
      </div>
    );
  }

  const actions = STATUS_ACTIONS[request.status] ?? [];

  return (
    <div className="space-y-6 max-w-3xl">
      <button onClick={() => navigate('/orders')} className="text-sm text-blue-600 hover:underline">Back to Orders</button>

      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">{request.description}</h1>
          <p className="text-sm text-gray-500 mt-1">
            Requested by {request.requester_name ?? 'Unknown'} · Quantity: {request.quantity} · Created: {new Date(request.created_at).toLocaleDateString()}
          </p>
        </div>
        <StatusBadge status={request.status} />
      </div>

      {/* Details */}
      <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm space-y-3">
        {request.justification && (
          <div>
            <h3 className="text-xs font-medium text-gray-500 uppercase">Justification</h3>
            <div className="text-sm text-gray-900 mt-0.5">
              <MarkdownView value={request.justification} />
            </div>
          </div>
        )}
        {request.urgency && request.urgency !== 'routine' && (
          <div>
            <h3 className="text-xs font-medium text-gray-500 uppercase">Urgency</h3>
            <p className="text-sm text-gray-900 mt-0.5 capitalize">{request.urgency}</p>
          </div>
        )}
        {request.purchase_order_id && (
          <div>
            <h3 className="text-xs font-medium text-gray-500 uppercase">Purchase Order</h3>
            <p className="text-sm text-blue-600 mt-0.5">{request.purchase_order_id}</p>
          </div>
        )}
      </div>

      <BacklinksPanel type="order" id={request.id} />

      {/* Actions */}
      {actions.length > 0 && (
        <div className="flex gap-2">
          {actions.map((action) => (
            <button
              key={action.next}
              onClick={() => statusMutation.mutate(action.next)}
              disabled={statusMutation.isPending}
              className={`rounded-lg px-4 py-2 text-sm font-medium ${action.style} disabled:opacity-50`}
            >
              {statusMutation.isPending ? 'Updating...' : action.label}
            </button>
          ))}
        </div>
      )}

      {/* Comments */}
      <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="px-4 py-3 bg-gray-50 border-b border-gray-200">
          <h3 className="text-sm font-medium text-gray-900">Comments</h3>
        </div>
        <div className="divide-y divide-gray-100">
          {comments.length === 0 && (
            <div className="px-4 py-4 text-center text-sm text-gray-500">No comments yet.</div>
          )}
          {comments.map((c) => (
            <div key={c.id} className="px-4 py-3">
              <p className="text-sm text-gray-900">{c.comment}</p>
              <p className="text-xs text-gray-500 mt-1">{new Date(c.created_at).toLocaleString()}</p>
            </div>
          ))}
        </div>
        <div className="px-4 py-3 border-t border-gray-200 flex gap-2">
          <input
            type="text"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Add a comment..."
            className="flex-1 rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
          <button
            onClick={() => commentMutation.mutate()}
            disabled={!comment.trim() || commentMutation.isPending}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            Post
          </button>
        </div>
      </div>
    </div>
  );
}
