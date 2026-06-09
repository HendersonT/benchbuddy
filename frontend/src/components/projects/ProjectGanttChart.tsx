import { useMemo, useState, lazy, Suspense, Component, type ReactNode } from 'react';
import type { Milestone } from '../../api/client';

// Lazy-load gantt-task-react to keep initial bundle small.
const Gantt = lazy(() =>
  import('gantt-task-react').then((mod) => ({ default: mod.Gantt })),
);
// CSS is loaded eagerly so the lazy-loaded chart is styled on first paint.
import 'gantt-task-react/dist/index.css';

import type { Task } from 'gantt-task-react';
import { ViewMode } from 'gantt-task-react';

const STATUS_STYLES: Record<
  string,
  { backgroundColor: string; backgroundSelectedColor: string; progressColor: string }
> = {
  pending: {
    backgroundColor: '#9ca3af',
    backgroundSelectedColor: '#6b7280',
    progressColor: '#4b5563',
  },
  in_progress: {
    backgroundColor: '#60a5fa',
    backgroundSelectedColor: '#3b82f6',
    progressColor: '#2563eb',
  },
  completed: {
    backgroundColor: '#34d399',
    backgroundSelectedColor: '#10b981',
    progressColor: '#059669',
  },
  blocked: {
    backgroundColor: '#f87171',
    backgroundSelectedColor: '#ef4444',
    progressColor: '#dc2626',
  },
};

const STATUS_PROGRESS: Record<string, number> = {
  pending: 0,
  in_progress: 50,
  blocked: 25,
  completed: 100,
};

function startOfDay(d: Date): Date {
  const copy = new Date(d);
  copy.setHours(0, 0, 0, 0);
  return copy;
}

function addDays(d: Date, days: number): Date {
  const copy = new Date(d);
  copy.setDate(copy.getDate() + days);
  return copy;
}

/**
 * Convert milestones into Gantt tasks.
 * Each milestone is rendered as a 1-day-wide bar ending on its due date.
 * Dependencies are only kept when both endpoints are visible (have due dates).
 */
function milestonesToTasks(milestones: Milestone[]): Task[] {
  const visibleIds = new Set(
    milestones.filter((m) => m.due_date).map((m) => m.id),
  );

  return milestones
    .filter((m) => m.due_date)
    .map((m) => {
      const due = startOfDay(new Date(m.due_date as string));
      const start = addDays(due, -1);
      const status = m.status || 'pending';
      return {
        id: m.id,
        name: m.title || '(untitled)',
        type: 'task' as const,
        start,
        end: due,
        progress: STATUS_PROGRESS[status] ?? 0,
        styles: STATUS_STYLES[status] ?? STATUS_STYLES.pending,
        dependencies: m.dependencies.filter((dep) => visibleIds.has(dep)),
        isDisabled: true, // read-only — editing happens via the milestone form
      };
    })
    .sort((a, b) => a.end.getTime() - b.end.getTime());
}

class GanttErrorBoundary extends Component<
  { children: ReactNode; onError?: () => void },
  { hasError: boolean; error: string }
> {
  constructor(props: { children: ReactNode; onError?: () => void }) {
    super(props);
    this.state = { hasError: false, error: '' };
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, error: error.message };
  }

  componentDidCatch() {
    this.props.onError?.();
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Gantt chart failed to render.
          </p>
          <p className="mt-1 text-xs text-amber-600">{this.state.error}</p>
        </div>
      );
    }
    return this.props.children;
  }
}

const VIEW_MODES: { label: string; value: ViewMode; columnWidth: number }[] = [
  { label: 'Day', value: ViewMode.Day, columnWidth: 60 },
  { label: 'Week', value: ViewMode.Week, columnWidth: 200 },
  { label: 'Month', value: ViewMode.Month, columnWidth: 250 },
];

function Legend() {
  const items = [
    { label: 'Pending', color: STATUS_STYLES.pending.backgroundColor },
    { label: 'In Progress', color: STATUS_STYLES.in_progress.backgroundColor },
    { label: 'Blocked', color: STATUS_STYLES.blocked.backgroundColor },
    { label: 'Completed', color: STATUS_STYLES.completed.backgroundColor },
  ];
  return (
    <div className="flex flex-wrap items-center gap-3 text-xs text-gray-600">
      {items.map((it) => (
        <span key={it.label} className="flex items-center gap-1.5">
          <span
            className="inline-block h-3 w-3 rounded-sm"
            style={{ backgroundColor: it.color }}
          />
          {it.label}
        </span>
      ))}
      <span className="ml-2 text-gray-400">
        Arrows show dependencies between milestones.
      </span>
    </div>
  );
}

interface Props {
  milestones: Milestone[];
  onMilestoneClick?: (milestoneId: string) => void;
}

export default function ProjectGanttChart({ milestones, onMilestoneClick }: Props) {
  const [viewMode, setViewMode] = useState<ViewMode>(ViewMode.Week);

  const tasks = useMemo(() => milestonesToTasks(milestones), [milestones]);

  const columnWidth = useMemo(
    () => VIEW_MODES.find((v) => v.value === viewMode)?.columnWidth ?? 200,
    [viewMode],
  );

  if (tasks.length === 0) {
    return (
      <p className="text-sm text-gray-500">
        Add milestones with due dates to see the Gantt chart.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Legend />
        <div className="inline-flex rounded-lg border border-gray-300 bg-white shadow-sm">
          {VIEW_MODES.map((v) => (
            <button
              key={v.value}
              type="button"
              onClick={() => setViewMode(v.value)}
              className={`px-3 py-1.5 text-xs font-medium first:rounded-l-lg last:rounded-r-lg ${
                viewMode === v.value
                  ? 'bg-blue-600 text-white'
                  : 'bg-white text-gray-700 hover:bg-gray-50'
              }`}
            >
              {v.label}
            </button>
          ))}
        </div>
      </div>

      <GanttErrorBoundary>
        <Suspense
          fallback={
            <div className="flex h-32 items-center justify-center text-sm text-gray-500">
              Loading Gantt chart...
            </div>
          }
        >
          <div className="overflow-x-auto">
            <Gantt
              tasks={tasks}
              viewMode={viewMode}
              columnWidth={columnWidth}
              listCellWidth="180px"
              barCornerRadius={4}
              fontSize="12"
              arrowColor="#475569"
              todayColor="rgba(59, 130, 246, 0.08)"
              onClick={(task) => onMilestoneClick?.(task.id)}
            />
          </div>
        </Suspense>
      </GanttErrorBoundary>
    </div>
  );
}
