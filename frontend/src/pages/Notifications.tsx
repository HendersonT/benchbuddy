import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { notificationsApi, type Notification } from '../api/client';

const NOTIFICATION_TYPES = [
  { value: '', label: 'All types' },
  { value: 'order_status', label: 'Order status' },
  { value: 'chore_reminder', label: 'Chore reminder' },
  { value: 'experiment_milestone', label: 'Experiment milestone' },
  { value: 'low_stock', label: 'Low stock' },
  { value: 'system', label: 'System' },
];

function typeIcon(type: string) {
  switch (type) {
    case 'order_status': return '📦';
    case 'chore_reminder': return '🧹';
    case 'low_stock': return '⚠️';
    case 'experiment_milestone': return '🔬';
    default: return '🔔';
  }
}

function entityPath(n: Notification): string | null {
  if (!n.related_entity_type || !n.related_entity_id) return null;
  switch (n.related_entity_type) {
    case 'order_request': return `/orders/${n.related_entity_id}`;
    case 'chore': return `/chores`;
    case 'experiment': return `/experiments/${n.related_entity_id}`;
    case 'part': return `/inventory/${n.related_entity_id}`;
    default: return null;
  }
}

function timeAgo(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const minutes = Math.floor(diff / 60_000);
  if (minutes < 1) return 'Just now';
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return new Date(dateStr).toLocaleDateString();
}

export default function Notifications() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [typeFilter, setTypeFilter] = useState('');
  const [cursor, setCursor] = useState<string | undefined>(undefined);

  const { data, isLoading } = useQuery({
    queryKey: ['notifications', 'list', unreadOnly, typeFilter, cursor],
    queryFn: () =>
      notificationsApi.list({
        unread_only: unreadOnly,
        type: typeFilter || undefined,
        limit: 25,
        cursor,
      }),
    select: (res) => res.data,
  });

  const markReadMutation = useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const markAllMutation = useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  function handleClick(n: Notification) {
    if (!n.is_read) markReadMutation.mutate(n.id);
    const path = entityPath(n);
    if (path) navigate(path);
  }

  const notifications = data?.data ?? [];
  const hasMore = data?.meta?.has_more ?? false;
  const nextCursor = data?.meta?.cursor ?? undefined;

  return (
    <div className="max-w-3xl mx-auto">
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Notifications</h1>
        <button
          type="button"
          onClick={() => markAllMutation.mutate()}
          className="text-sm text-blue-600 hover:text-blue-800"
        >
          Mark all as read
        </button>
      </div>

      {/* Filters */}
      <div className="mb-4 flex items-center gap-4">
        <label className="flex items-center gap-2 text-sm text-gray-600">
          <input
            type="checkbox"
            checked={unreadOnly}
            onChange={(e) => { setUnreadOnly(e.target.checked); setCursor(undefined); }}
            className="rounded border-gray-300"
          />
          Unread only
        </label>
        <select
          value={typeFilter}
          onChange={(e) => { setTypeFilter(e.target.value); setCursor(undefined); }}
          className="rounded border-gray-300 text-sm"
        >
          {NOTIFICATION_TYPES.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </select>
      </div>

      {/* List */}
      <div className="rounded-lg border border-gray-200 bg-white divide-y divide-gray-100">
        {isLoading && (
          <div className="px-4 py-8 text-center text-sm text-gray-400">Loading…</div>
        )}
        {!isLoading && notifications.length === 0 && (
          <div className="px-4 py-8 text-center text-sm text-gray-400">
            {unreadOnly ? 'No unread notifications.' : 'No notifications yet.'}
          </div>
        )}
        {notifications.map((n) => (
          <button
            key={n.id}
            type="button"
            onClick={() => handleClick(n)}
            className={`flex w-full items-start gap-4 px-4 py-3 text-left transition-colors hover:bg-gray-50 ${
              !n.is_read ? 'bg-blue-50' : ''
            }`}
          >
            <span className="mt-0.5 text-lg">{typeIcon(n.type)}</span>
            <div className="min-w-0 flex-1">
              <div className="flex items-baseline justify-between gap-2">
                <p className={`text-sm text-gray-800 ${!n.is_read ? 'font-semibold' : 'font-medium'}`}>
                  {n.title}
                </p>
                <span className="flex-shrink-0 text-xs text-gray-400">{timeAgo(n.created_at)}</span>
              </div>
              <p className="mt-0.5 text-xs text-gray-500">{n.message}</p>
            </div>
            {!n.is_read && (
              <span className="mt-1.5 h-2 w-2 flex-shrink-0 rounded-full bg-blue-500" />
            )}
          </button>
        ))}
      </div>

      {/* Pagination */}
      {hasMore && (
        <div className="mt-4 text-center">
          <button
            type="button"
            onClick={() => setCursor(nextCursor)}
            className="text-sm text-blue-600 hover:text-blue-800"
          >
            Load more
          </button>
        </div>
      )}
    </div>
  );
}
