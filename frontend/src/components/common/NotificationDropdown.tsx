import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { notificationsApi, type Notification } from '../../api/client';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function timeAgo(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime();
  const minutes = Math.floor(diff / 60_000);
  if (minutes < 1) return 'Just now';
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

function typeIcon(type: string): React.ReactNode {
  const base = 'h-4 w-4 flex-shrink-0';
  switch (type) {
    case 'order_status':
      return <span className={`${base} text-blue-500`}>📦</span>;
    case 'chore_reminder':
      return <span className={`${base} text-yellow-500`}>🧹</span>;
    case 'low_stock':
      return <span className={`${base} text-red-500`}>⚠️</span>;
    case 'experiment_milestone':
      return <span className={`${base} text-green-500`}>🔬</span>;
    default:
      return <span className={`${base} text-gray-400`}>🔔</span>;
  }
}

function entityPath(n: Notification): string | null {
  if (!n.related_entity_type || !n.related_entity_id) return null;
  switch (n.related_entity_type) {
    case 'order_request': return `/orders/${n.related_entity_id}`;
    case 'chore':         return `/chores`;
    case 'experiment':    return `/experiments/${n.related_entity_id}`;
    case 'part':          return `/inventory/${n.related_entity_id}`;
    default:              return null;
  }
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

interface Props {
  onClose: () => void;
  onCountChange: () => void;
}

export default function NotificationDropdown({ onClose, onCountChange }: Props) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['notifications', 'dropdown'],
    queryFn: () => notificationsApi.list({ limit: 10 }),
    select: (res) => res.data.data,
  });

  const markReadMutation = useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
      onCountChange();
    },
  });

  const markAllMutation = useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
      onCountChange();
    },
  });

  function handleNotificationClick(n: Notification) {
    if (!n.is_read) {
      markReadMutation.mutate(n.id);
    }
    const path = entityPath(n);
    if (path) {
      navigate(path);
      onClose();
    }
  }

  return (
    <div className="absolute right-0 top-9 z-50 w-80 rounded-lg border border-gray-200 bg-white shadow-lg">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-gray-100 px-4 py-2">
        <span className="text-sm font-semibold text-gray-700">Notifications</span>
        <button
          type="button"
          onClick={() => markAllMutation.mutate()}
          className="text-xs text-blue-600 hover:text-blue-800"
        >
          Mark all read
        </button>
      </div>

      {/* List */}
      <div className="max-h-80 overflow-y-auto">
        {isLoading && (
          <div className="px-4 py-6 text-center text-sm text-gray-400">Loading…</div>
        )}
        {!isLoading && (!data || data.length === 0) && (
          <div className="px-4 py-6 text-center text-sm text-gray-400">No notifications</div>
        )}
        {data?.map((n) => (
          <button
            key={n.id}
            type="button"
            onClick={() => handleNotificationClick(n)}
            className={`flex w-full items-start gap-3 px-4 py-3 text-left transition-colors hover:bg-gray-50 ${
              !n.is_read ? 'bg-blue-50' : ''
            }`}
          >
            <div className="mt-0.5">{typeIcon(n.type)}</div>
            <div className="min-w-0 flex-1">
              <p className={`text-xs font-medium text-gray-800 ${!n.is_read ? 'font-semibold' : ''}`}>
                {n.title}
              </p>
              <p className="mt-0.5 truncate text-xs text-gray-500">{n.message}</p>
              <p className="mt-0.5 text-[10px] text-gray-400">{timeAgo(n.created_at)}</p>
            </div>
            {!n.is_read && (
              <span className="mt-1 h-2 w-2 flex-shrink-0 rounded-full bg-blue-500" />
            )}
          </button>
        ))}
      </div>

      {/* Footer */}
      <div className="border-t border-gray-100 px-4 py-2">
        <button
          type="button"
          onClick={() => { navigate('/notifications'); onClose(); }}
          className="w-full text-center text-xs text-blue-600 hover:text-blue-800"
        >
          View all notifications
        </button>
      </div>
    </div>
  );
}
