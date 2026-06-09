import { useMemo, useState, type FormEvent } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import FullCalendar from '@fullcalendar/react';
import dayGridPlugin from '@fullcalendar/daygrid';
import type { EventClickArg } from '@fullcalendar/core';
import api, { calendarApi } from '../api/client';
import MyTasksPanel from '../components/tasks/embed/MyTasksPanel';
import type {
  ApiResponse,
  DashboardSummary,
  ChoreDashboard,
  Experiment,
  Equipment,
  ReorderSuggestion,
  Project,
  CalendarOccurrence,
  CalendarSource,
} from '../api/client';

// ---------------------------------------------------------------------------
// Data fetching hooks
// ---------------------------------------------------------------------------

function useDashboardSummary() {
  return useQuery({
    queryKey: ['dashboard', 'summary'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<DashboardSummary>>(
        '/dashboard/summary',
      );
      return res.data;
    },
  });
}

function useChoreDashboard() {
  return useQuery({
    queryKey: ['chores-dashboard'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ChoreDashboard>>(
        '/chores/dashboard',
      );
      return res.data;
    },
  });
}

function useRecentExperiments() {
  return useQuery({
    queryKey: ['dashboard', 'recent-experiments'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Experiment[]>>('/experiments', {
        params: { limit: '5' },
      });
      return res.data;
    },
  });
}

function useEquipmentAlerts() {
  return useQuery({
    queryKey: ['dashboard', 'equipment-alerts'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Equipment[]>>(
        '/equipment/alerts',
      );
      return res.data;
    },
  });
}

function useReorderSuggestions() {
  return useQuery({
    queryKey: ['dashboard', 'reorder-suggestions'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ReorderSuggestion[]>>(
        '/reorder-suggestions',
      );
      return res.data;
    },
  });
}

function useUpcomingEvents() {
  return useQuery({
    queryKey: ['dashboard', 'upcoming-events'],
    queryFn: async () => {
      const now = new Date();
      const end = new Date(now.getTime() + 7 * 24 * 60 * 60 * 1000);
      const res = await calendarApi.listOccurrences({
        start: now.toISOString(),
        end: end.toISOString(),
      });
      return res.data;
    },
  });
}

function useActiveProjects() {
  return useQuery({
    queryKey: ['dashboard', 'active-projects'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Project[]>>('/projects', {
        params: { status: 'active', limit: '5' },
      });
      return res.data;
    },
  });
}

// Occurrences for the current calendar month (compact dashboard calendar).
function useMonthOccurrences() {
  const { start, end } = useMemo(() => {
    const now = new Date();
    const first = new Date(now.getFullYear(), now.getMonth(), 1);
    const next = new Date(now.getFullYear(), now.getMonth() + 1, 1);
    return { start: first.toISOString(), end: next.toISOString() };
  }, []);
  return useQuery({
    queryKey: ['dashboard', 'month-occurrences', start, end],
    queryFn: async () => {
      const res = await calendarApi.listOccurrences({ start, end });
      return res.data;
    },
  });
}

// ---------------------------------------------------------------------------
// Helper components
// ---------------------------------------------------------------------------

function StatCard({
  label,
  value,
  isLoading,
}: {
  label: string;
  value: number | string;
  isLoading: boolean;
}) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-gray-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-gray-900">
        {isLoading ? '--' : value}
      </p>
    </div>
  );
}

function formatDateTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

function TransactionTypeBadge({ type }: { type: string }) {
  const styles: Record<string, string> = {
    received: 'bg-green-100 text-green-800',
    consumed: 'bg-red-100 text-red-800',
    adjusted: 'bg-blue-100 text-blue-800',
    moved: 'bg-purple-100 text-purple-800',
    expired: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[type] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {type}
    </span>
  );
}

function ExperimentStatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    in_progress: 'bg-blue-100 text-blue-800',
    completed: 'bg-green-100 text-green-800',
    failed: 'bg-red-100 text-red-800',
    abandoned: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[status] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {status.replace('_', ' ')}
    </span>
  );
}

// Per-source colour for the compact calendar tiles (mirrors Calendar.tsx).
const SOURCE_COLOURS: Record<CalendarSource, { bg: string; border: string }> = {
  native: { bg: '#2563eb', border: '#1d4ed8' },
  chore: { bg: '#a16207', border: '#854d0e' },
  milestone: { bg: '#059669', border: '#047857' },
  experiment: { bg: '#7c3aed', border: '#6d28d9' },
  equipment_cert: { bg: '#dc2626', border: '#b91c1c' },
  equipment_warranty: { bg: '#ea580c', border: '#c2410c' },
};

function DashboardCalendar() {
  const navigate = useNavigate();
  const occurrencesQuery = useMonthOccurrences();

  const fcEvents = useMemo(() => {
    const list: CalendarOccurrence[] = occurrencesQuery.data?.data ?? [];
    return list.map((o) => {
      const colour = SOURCE_COLOURS[o.source];
      return {
        id: o.id,
        title: o.title,
        start: o.start_at,
        end: o.end_at ?? undefined,
        allDay: o.all_day,
        backgroundColor: colour.bg,
        borderColor: colour.border,
      };
    });
  }, [occurrencesQuery.data]);

  function handleEventClick(arg: EventClickArg) {
    navigate(`/calendar?event=${arg.event.id}`);
  }

  return (
    <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
        <div>
          <h2 className="text-lg font-semibold text-gray-900">Calendar</h2>
          <p className="text-sm text-gray-500">This month at a glance</p>
        </div>
        <Link
          to="/calendar"
          className="text-xs font-medium text-blue-600 hover:text-blue-800"
        >
          Open calendar
        </Link>
      </div>
      <div className="dashboard-calendar p-3" style={{ height: 360 }}>
        <FullCalendar
          plugins={[dayGridPlugin]}
          initialView="dayGridMonth"
          headerToolbar={{ left: 'prev,next today', center: 'title', right: '' }}
          height="100%"
          events={fcEvents}
          eventClick={handleEventClick}
          dayMaxEvents={2}
        />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Dashboard component
// ---------------------------------------------------------------------------

export default function Dashboard() {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');

  const summaryQuery = useDashboardSummary();
  const choreQuery = useChoreDashboard();
  const experimentsQuery = useRecentExperiments();
  const alertsQuery = useEquipmentAlerts();
  const reorderQuery = useReorderSuggestions();
  const projectsQuery = useActiveProjects();

  const reorderSuggestions = reorderQuery.data?.data ?? [];
  const activeProjects = projectsQuery.data?.data ?? [];
  const upcomingQuery = useUpcomingEvents();
  const upcomingEvents = (upcomingQuery.data?.data ?? []).slice(0, 8);

  const isLoading = summaryQuery.isLoading;
  const hasError = summaryQuery.error;
  const summary = summaryQuery.data?.data;

  const dueChores = choreQuery.data?.data?.due ?? [];
  const recentExperiments = experimentsQuery.data?.data ?? [];
  const equipmentAlerts = alertsQuery.data?.data ?? [];

  // Handle search submission
  function handleSearch(e: FormEvent) {
    e.preventDefault();
    const trimmed = searchQuery.trim();
    if (trimmed) {
      navigate(`/inventory?search=${encodeURIComponent(trimmed)}`);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header + Search */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-sm text-gray-500">
            Lab inventory overview and alerts
          </p>
        </div>
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            placeholder="Search parts..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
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

      {/* Auth error banner */}
      {hasError && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch data. Make sure an API key is set in localStorage
            (key: &quot;api_key&quot;) or you are logged in.
          </p>
        </div>
      )}

      {/* Top row: compact month calendar (left ~2/3) + My Tasks (right ~1/3) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DashboardCalendar />
        </div>
        <div className="lg:col-span-1">
          <MyTasksPanel />
        </div>
      </div>

      {/* Summary Stats */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          label="Total Parts"
          value={summary?.total_parts ?? 0}
          isLoading={isLoading}
        />
        <StatCard
          label="Total Stock Items"
          value={summary?.total_stock_items ?? 0}
          isLoading={isLoading}
        />
        <StatCard
          label="Pending POs"
          value={summary?.pending_po_count ?? 0}
          isLoading={isLoading}
        />
      </div>

      {/* Two-column layout: Alerts + Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Low Stock Alerts */}
        <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="border-b border-gray-200 px-5 py-4">
            <h2 className="text-lg font-semibold text-gray-900">
              Low Stock Alerts
            </h2>
            <p className="text-sm text-gray-500">
              Parts below reorder threshold
            </p>
          </div>
          <div className="divide-y divide-gray-100">
            {isLoading ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : !summary?.low_stock_parts.length ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                No parts are below their reorder threshold.
              </div>
            ) : (
              summary.low_stock_parts.map((part) => (
                <div
                  key={part.id}
                  className="flex items-center justify-between px-5 py-3 hover:bg-gray-50"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-gray-900">
                      {part.name}
                    </p>
                    <p className="text-xs text-gray-500">{part.ipn}</p>
                  </div>
                  <div className="ml-3 text-right">
                    <span className="inline-flex items-center rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-medium text-red-800">
                      {part.current_stock} / {part.reorder_threshold}{' '}
                      {part.units}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Recent Activity */}
        <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="border-b border-gray-200 px-5 py-4">
            <h2 className="text-lg font-semibold text-gray-900">
              Recent Activity
            </h2>
            <p className="text-sm text-gray-500">
              Recent stock transactions
            </p>
          </div>
          <div className="divide-y divide-gray-100">
            {isLoading ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : !summary?.recent_transactions.length ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                No recent transactions.
              </div>
            ) : (
              summary.recent_transactions.map((txn) => (
                <div
                  key={txn.id}
                  className="flex items-center justify-between px-5 py-3 hover:bg-gray-50"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-gray-900">
                      {txn.part_name}
                    </p>
                    <p className="text-xs text-gray-500">
                      {txn.part_ipn}
                      {txn.reason ? ` \u00B7 ${txn.reason}` : ''}
                    </p>
                  </div>
                  <div className="ml-3 flex flex-col items-end gap-1">
                    <TransactionTypeBadge type={txn.transaction_type} />
                    <span className="text-xs text-gray-400">
                      {txn.quantity > 0 ? '+' : ''}
                      {txn.quantity} &middot; {formatDateTime(txn.created_at)}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Phase 2 sections: Chores, Experiments, Equipment */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Due Chores */}
        <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
            <div>
              <h2 className="text-lg font-semibold text-gray-900">
                Due Chores
              </h2>
              <p className="text-sm text-gray-500">Tasks needing attention</p>
            </div>
            <Link
              to="/chores"
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              View all
            </Link>
          </div>
          <div className="divide-y divide-gray-100">
            {choreQuery.isLoading ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : dueChores.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                No chores are due.
              </div>
            ) : (
              dueChores.slice(0, 5).map((chore) => (
                <div
                  key={chore.id}
                  className="px-5 py-3 hover:bg-gray-50"
                >
                  <p className="text-sm font-medium text-gray-900">
                    {chore.name}
                  </p>
                  <p className="text-xs text-gray-500">
                    {chore.frequency}
                    {chore.rotation.length > 0 &&
                      ` \u00B7 ${chore.rotation[chore.current_assignee_index % chore.rotation.length]}`}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Recent Experiments */}
        <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
            <div>
              <h2 className="text-lg font-semibold text-gray-900">
                Recent Experiments
              </h2>
              <p className="text-sm text-gray-500">Latest lab entries</p>
            </div>
            <Link
              to="/experiments"
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              View all
            </Link>
          </div>
          <div className="divide-y divide-gray-100">
            {experimentsQuery.isLoading ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : recentExperiments.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                No experiments logged yet.
              </div>
            ) : (
              recentExperiments.map((exp) => (
                <Link
                  key={exp.id}
                  to={`/experiments/${exp.id}`}
                  className="block px-5 py-3 hover:bg-gray-50"
                >
                  <div className="flex items-center justify-between">
                    <p className="truncate text-sm font-medium text-gray-900">
                      {exp.title}
                    </p>
                    <ExperimentStatusBadge status={exp.status} />
                  </div>
                  <p className="text-xs text-gray-500">
                    {exp.experimenter} &middot;{' '}
                    {new Date(exp.date).toLocaleDateString('en-US', {
                      month: 'short',
                      day: 'numeric',
                    })}
                  </p>
                </Link>
              ))
            )}
          </div>
        </div>

        {/* Equipment Alerts */}
        <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
            <div>
              <h2 className="text-lg font-semibold text-gray-900">
                Equipment Alerts
              </h2>
              <p className="text-sm text-gray-500">Expiring certifications</p>
            </div>
            <Link
              to="/equipment"
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              View all
            </Link>
          </div>
          <div className="divide-y divide-gray-100">
            {alertsQuery.isLoading ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : equipmentAlerts.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                No equipment alerts.
              </div>
            ) : (
              equipmentAlerts.slice(0, 5).map((eq) => (
                <Link
                  key={eq.id}
                  to={`/equipment/${eq.id}`}
                  className="block px-5 py-3 hover:bg-gray-50"
                >
                  <p className="text-sm font-medium text-gray-900">
                    {eq.name}
                  </p>
                  <p className="text-xs text-gray-500">
                    Cert. expires:{' '}
                    {eq.certification_expiry
                      ? new Date(eq.certification_expiry).toLocaleDateString(
                          'en-US',
                          { month: 'short', day: 'numeric', year: 'numeric' },
                        )
                      : '--'}
                  </p>
                </Link>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Phase 3 sections: Reorder Suggestions + Active Projects */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Reorder Suggestions */}
        <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
            <div>
              <h2 className="text-lg font-semibold text-gray-900">
                Reorder Suggestions
              </h2>
              <p className="text-sm text-gray-500">
                Parts with burn rate analysis
              </p>
            </div>
            <Link
              to="/spending"
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              Spending
            </Link>
          </div>
          <div className="divide-y divide-gray-100">
            {reorderQuery.isLoading ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : reorderSuggestions.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                No reorder suggestions.
              </div>
            ) : (
              reorderSuggestions.slice(0, 5).map((s) => (
                <Link
                  key={s.part_id}
                  to={`/inventory/${s.part_id}`}
                  className="block px-5 py-3 hover:bg-gray-50"
                >
                  <div className="flex items-center justify-between">
                    <p className="truncate text-sm font-medium text-gray-900">
                      {s.name}
                    </p>
                    <span className="inline-flex items-center rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                      {s.current_stock} {s.units}
                    </span>
                  </div>
                  <p className="text-xs text-gray-500">
                    Burn: {s.burn_rate_per_day.toFixed(2)}/day
                    {s.projected_stockout_date &&
                      ` \u00B7 Stockout: ${new Date(s.projected_stockout_date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}`}
                  </p>
                </Link>
              ))
            )}
          </div>
        </div>

        {/* Upcoming Events */}
        <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
            <div>
              <h2 className="text-lg font-semibold text-gray-900">
                Upcoming Events
              </h2>
              <p className="text-sm text-gray-500">Next 7 days</p>
            </div>
            <Link
              to="/calendar"
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              Open calendar
            </Link>
          </div>
          <div className="divide-y divide-gray-100">
            {upcomingQuery.isLoading ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : upcomingEvents.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Nothing scheduled in the next week.
              </div>
            ) : (
              upcomingEvents.map((occ) => (
                <Link
                  key={occ.id}
                  to={`/calendar?event=${occ.id}`}
                  className="block px-5 py-3 hover:bg-gray-50"
                >
                  <p className="text-sm font-medium text-gray-900">{occ.title}</p>
                  <p className="text-xs text-gray-500">
                    {formatDateTime(occ.start_at)}
                    {occ.owner && ` · ${occ.owner}`}
                    {' · '}
                    <span className="capitalize">
                      {occ.source.replace('_', ' ')}
                    </span>
                  </p>
                </Link>
              ))
            )}
          </div>
        </div>

        {/* Active Projects */}
        <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-gray-200 px-5 py-4">
            <div>
              <h2 className="text-lg font-semibold text-gray-900">
                Active Projects
              </h2>
              <p className="text-sm text-gray-500">Current research projects</p>
            </div>
            <Link
              to="/projects"
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              View all
            </Link>
          </div>
          <div className="divide-y divide-gray-100">
            {projectsQuery.isLoading ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : activeProjects.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-gray-400">
                No active projects.
              </div>
            ) : (
              activeProjects.map((proj) => (
                <Link
                  key={proj.id}
                  to={`/projects/${proj.id}`}
                  className="block px-5 py-3 hover:bg-gray-50"
                >
                  <p className="text-sm font-medium text-gray-900">
                    {proj.name}
                  </p>
                  <p className="text-xs text-gray-500">
                    PI: {proj.pi || '--'}
                    {proj.target_end_date &&
                      ` \u00B7 Target: ${new Date(proj.target_end_date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}`}
                  </p>
                </Link>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
