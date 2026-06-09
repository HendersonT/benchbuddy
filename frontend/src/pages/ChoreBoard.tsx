import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate, Link } from 'react-router-dom';
import api from '../api/client';
import type { ApiResponse, Chore, ChoreDashboard, ChoreCompletion } from '../api/client';

function FrequencyBadge({ frequency }: { frequency: string }) {
  const styles: Record<string, string> = {
    daily: 'bg-red-100 text-red-800',
    weekly: 'bg-blue-100 text-blue-800',
    biweekly: 'bg-purple-100 text-purple-800',
    monthly: 'bg-green-100 text-green-800',
    custom: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[frequency] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {frequency}
    </span>
  );
}

function ChoreCard({
  chore,
  isDue,
}: {
  chore: Chore;
  isDue: boolean;
}) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [showComplete, setShowComplete] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [person, setPerson] = useState(
    chore.rotation[chore.current_assignee_index] ?? '',
  );
  const [notes, setNotes] = useState('');

  const completeMutation = useMutation({
    mutationFn: async (body: { person: string; notes: string }) => {
      const res = await api.post(`/chores/${chore.id}/complete`, body);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['chores-dashboard'] });
      queryClient.invalidateQueries({ queryKey: ['chores'] });
      queryClient.invalidateQueries({ queryKey: ['chore-completions', chore.id] });
      setShowComplete(false);
    },
  });

  const toggleActiveMutation = useMutation({
    mutationFn: async () => {
      const res = await api.patch(`/chores/${chore.id}`, {
        is_active: !chore.is_active,
      });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['chores'] });
      queryClient.invalidateQueries({ queryKey: ['chores-dashboard'] });
      queryClient.invalidateQueries({ queryKey: ['chores-inactive'] });
    },
  });

  const completionsQuery = useQuery({
    queryKey: ['chore-completions', chore.id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ChoreCompletion[]>>(
        `/chores/${chore.id}/completions?limit=10`
      );
      return res.data.data;
    },
    enabled: showHistory,  // Only fetch when the user expands history
  });

  const currentAssignee =
    chore.rotation.length > 0
      ? chore.rotation[chore.current_assignee_index % chore.rotation.length]
      : null;

  return (
    <div
      className={`rounded-lg border bg-white p-4 shadow-sm ${
        !chore.is_active
          ? 'border-gray-100 opacity-60'
          : isDue
          ? 'border-amber-300'
          : 'border-gray-200'
      }`}
    >
      {/* Header row: name + action buttons */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex-1 min-w-0">
          <h3 className="text-sm font-semibold text-gray-900 truncate">{chore.name}</h3>
          {chore.description && (
            <p className="mt-1 text-xs text-gray-500 line-clamp-2">{chore.description}</p>
          )}
        </div>
        <div className="flex items-center gap-1 flex-shrink-0">
          <FrequencyBadge frequency={chore.frequency} />
          {/* Edit button */}
          <button
            onClick={() => navigate(`/chores/${chore.id}/edit`)}
            className="p-1 text-gray-400 hover:text-blue-600 rounded"
            title="Edit chore"
          >
            ✏️
          </button>
          {/* Deactivate/Reactivate toggle */}
          <button
            onClick={() => toggleActiveMutation.mutate()}
            disabled={toggleActiveMutation.isPending}
            className="p-1 text-gray-400 hover:text-red-600 rounded disabled:opacity-50"
            title={chore.is_active ? 'Deactivate chore' : 'Reactivate chore'}
          >
            {chore.is_active ? '⏸' : '▶'}
          </button>
        </div>
      </div>

      {/* Assignee + last completion */}
      <div className="mt-3 flex items-center gap-3 text-xs text-gray-400">
        {currentAssignee && (
          <span>
            Assigned: <span className="font-medium text-gray-600">{currentAssignee}</span>
          </span>
        )}
        {chore.last_completed_at && (
          <span>
            Last:{' '}
            {new Date(chore.last_completed_at).toLocaleDateString('en-US', {
              month: 'short',
              day: 'numeric',
            })}{' '}
            by {chore.last_completed_by}
          </span>
        )}
      </div>

      {/* Complete button (only shown for active chores) */}
      {chore.is_active && (
        <>
          {!showComplete ? (
            <button
              onClick={() => setShowComplete(true)}
              className="mt-3 rounded-lg bg-green-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-green-700"
            >
              Mark Complete
            </button>
          ) : (
            <div className="mt-3 space-y-2">
              <div className="flex gap-2">
                <input
                  type="text"
                  placeholder="Completed by"
                  value={person}
                  onChange={(e) => setPerson(e.target.value)}
                  className="flex-1 rounded-lg border border-gray-300 px-2 py-1.5 text-xs focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                />
                <input
                  type="text"
                  placeholder="Notes (optional)"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="flex-1 rounded-lg border border-gray-300 px-2 py-1.5 text-xs focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                />
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => completeMutation.mutate({ person, notes })}
                  disabled={completeMutation.isPending || !person.trim()}
                  className="rounded-lg bg-green-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-green-700 disabled:opacity-50"
                >
                  {completeMutation.isPending ? 'Saving...' : 'Confirm'}
                </button>
                <button
                  onClick={() => setShowComplete(false)}
                  className="rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
              </div>
              {completeMutation.error && (
                <p className="text-xs text-red-600">Failed to complete chore.</p>
              )}
            </div>
          )}
        </>
      )}

      {/* Expandable completion history */}
      <div className="mt-3 border-t border-gray-100 pt-2">
        <button
          onClick={() => setShowHistory(!showHistory)}
          className="text-xs text-gray-400 hover:text-gray-600"
        >
          {showHistory ? '▲ Hide history' : '▼ Show history'}
        </button>
        {showHistory && (
          <div className="mt-2 space-y-1">
            {completionsQuery.isLoading && (
              <p className="text-xs text-gray-400">Loading...</p>
            )}
            {completionsQuery.data?.length === 0 && (
              <p className="text-xs text-gray-400 italic">No completions yet.</p>
            )}
            {completionsQuery.data?.map((c) => (
              <div key={c.id} className="flex items-center gap-2 text-xs text-gray-600">
                <span className="font-medium">{c.completed_by}</span>
                <span className="text-gray-400">
                  {new Date(c.completed_at).toLocaleDateString('en-US', {
                    month: 'short', day: 'numeric', year: 'numeric',
                  })}
                </span>
                {c.notes && <span className="text-gray-400 italic">— {c.notes}</span>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function DeactivatedSection({ chores }: { chores: Chore[] }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="border border-gray-200 rounded-lg">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between px-4 py-3 text-sm font-medium text-gray-500 hover:bg-gray-50 rounded-lg"
      >
        <span>Deactivated Chores ({chores.length})</span>
        <span className="text-xs">{expanded ? '▲ Hide' : '▼ Show'}</span>
      </button>
      {expanded && (
        <div className="px-4 pb-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {chores.map((chore) => (
            <ChoreCard key={chore.id} chore={chore} isDue={false} />
          ))}
        </div>
      )}
    </div>
  );
}

export default function ChoreBoard() {
  const dashboardQuery = useQuery({
    queryKey: ['chores-dashboard'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ChoreDashboard>>(
        '/chores/dashboard',
      );
      return res.data;
    },
  });

  const allChoresQuery = useQuery({
    queryKey: ['chores'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Chore[]>>('/chores');
      return res.data;
    },
  });

  const inactiveChoresQuery = useQuery({
    queryKey: ['chores-inactive'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Chore[]>>('/chores?is_active=false');
      return res.data;
    },
  });
  const inactiveChores = inactiveChoresQuery.data?.data ?? [];

  const dashboard = dashboardQuery.data?.data;
  const allChores = allChoresQuery.data?.data ?? [];
  const isLoading = dashboardQuery.isLoading;

  const dueChores = dashboard?.due ?? [];
  const upcomingChores = dashboard?.upcoming ?? [];
  const dueIds = new Set(dueChores.map((c) => c.id));
  const upcomingIds = new Set(upcomingChores.map((c) => c.id));
  const otherChores = allChores.filter(
    (c) => !dueIds.has(c.id) && !upcomingIds.has(c.id),
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Chore Board</h1>
          <p className="text-sm text-gray-500">Lab chores and tasks</p>
        </div>
        <Link
          to="/chores/new"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          + Add Chore
        </Link>
      </div>

      {dashboardQuery.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch chore data.
          </p>
        </div>
      )}

      {isLoading ? (
        <div className="py-12 text-center text-sm text-gray-400">
          Loading...
        </div>
      ) : (
        <>
          {/* Due / Overdue */}
          {dueChores.length > 0 && (
            <div>
              <h2 className="mb-3 text-lg font-semibold text-amber-700">
                Due / Overdue ({dueChores.length})
              </h2>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {dueChores.map((chore) => (
                  <ChoreCard key={chore.id} chore={chore} isDue />
                ))}
              </div>
            </div>
          )}

          {/* Upcoming */}
          {upcomingChores.length > 0 && (
            <div>
              <h2 className="mb-3 text-lg font-semibold text-gray-900">
                Upcoming ({upcomingChores.length})
              </h2>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {upcomingChores.map((chore) => (
                  <ChoreCard key={chore.id} chore={chore} isDue={false} />
                ))}
              </div>
            </div>
          )}

          {/* All other chores */}
          {otherChores.length > 0 && (
            <div>
              <h2 className="mb-3 text-lg font-semibold text-gray-900">
                All Chores ({otherChores.length})
              </h2>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {otherChores.map((chore) => (
                  <ChoreCard key={chore.id} chore={chore} isDue={false} />
                ))}
              </div>
            </div>
          )}

          {/* Deactivated chores — collapsed by default */}
          {inactiveChores.length > 0 && (
            <DeactivatedSection chores={inactiveChores} />
          )}

          {dueChores.length === 0 &&
            upcomingChores.length === 0 &&
            otherChores.length === 0 && (
              <div className="py-12 text-center text-sm text-gray-400">
                No chores configured yet.
              </div>
            )}
        </>
      )}
    </div>
  );
}
