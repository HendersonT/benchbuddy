import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, OnboardingAssignment, AssignmentDetail, ChecklistDetail } from '../api/client';

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    in_progress: 'bg-blue-100 text-blue-800',
    completed: 'bg-green-100 text-green-800',
    overdue: 'bg-red-100 text-red-800',
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${styles[status] ?? 'bg-gray-100 text-gray-800'}`}>
      {status.replace('_', ' ')}
    </span>
  );
}

function AssignmentCard({ assignment }: { assignment: OnboardingAssignment }) {
  const queryClient = useQueryClient();

  const detailQuery = useQuery({
    queryKey: ['onboarding-assignment', assignment.id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<AssignmentDetail>>(`/onboarding/assignments/${assignment.id}`);
      return res.data;
    },
  });

  const checklistQuery = useQuery({
    queryKey: ['onboarding-checklist', assignment.checklist_id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ChecklistDetail>>(`/onboarding/checklists/${assignment.checklist_id}`);
      return res.data;
    },
  });

  const completeMutation = useMutation({
    mutationFn: async (itemId: string) => {
      await api.post(`/onboarding/assignments/${assignment.id}/items/${itemId}/complete`, { notes: '' });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['onboarding-assignment', assignment.id] });
      queryClient.invalidateQueries({ queryKey: ['onboarding-assignments'] });
    },
  });

  const detail = detailQuery.data?.data;
  const checklist = checklistQuery.data?.data;
  const items = checklist?.items ?? [];
  const progress = detail?.progress ?? [];
  const completedIds = new Set(progress.filter((p) => p.completed_at).map((p) => p.item_id));
  const totalRequired = items.filter((i) => i.required).length;
  const completedRequired = items.filter((i) => i.required && completedIds.has(i.id)).length;
  const pct = totalRequired > 0 ? Math.round((completedRequired / totalRequired) * 100) : 0;

  const categoryColors: Record<string, string> = {
    safety: 'bg-red-100 text-red-800',
    equipment: 'bg-purple-100 text-purple-800',
    protocols: 'bg-blue-100 text-blue-800',
    access: 'bg-green-100 text-green-800',
    admin: 'bg-gray-100 text-gray-800',
  };

  return (
    <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
      <div className="px-4 py-3 border-b border-gray-200 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-medium text-gray-900">{checklist?.checklist.name ?? 'Loading...'}</h3>
          <p className="text-xs text-gray-500">
            {assignment.due_date ? `Due: ${new Date(assignment.due_date).toLocaleDateString()}` : 'No due date'}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <StatusBadge status={assignment.status} />
          <span className="text-xs text-gray-500">{pct}%</span>
        </div>
      </div>

      {/* Progress bar */}
      <div className="px-4 pt-2">
        <div className="w-full bg-gray-200 rounded-full h-2">
          <div className="bg-blue-600 h-2 rounded-full transition-all" style={{ width: `${pct}%` }} />
        </div>
        <p className="text-xs text-gray-500 mt-1">{completedRequired}/{totalRequired} required items complete</p>
      </div>

      {/* Items */}
      <ul className="divide-y divide-gray-100 mt-2">
        {items.map((item) => {
          const done = completedIds.has(item.id);
          return (
            <li key={item.id} className="px-4 py-2 flex items-center gap-3">
              <button
                onClick={() => !done && assignment.status !== 'completed' && completeMutation.mutate(item.id)}
                disabled={done || assignment.status === 'completed' || completeMutation.isPending}
                className={`flex-shrink-0 w-5 h-5 rounded border ${done ? 'bg-blue-600 border-blue-600' : 'border-gray-300 hover:border-blue-500'} flex items-center justify-center disabled:cursor-not-allowed`}
              >
                {done && <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" /></svg>}
              </button>
              <div className="flex-1 min-w-0">
                <span className={`text-sm ${done ? 'line-through text-gray-400' : 'text-gray-900'}`}>{item.title}</span>
                {item.required && !done && <span className="ml-1 text-xs text-red-500">*</span>}
              </div>
              <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${categoryColors[item.category] ?? 'bg-gray-100 text-gray-800'}`}>
                {item.category}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default function MyOnboarding() {
  const query = useQuery({
    queryKey: ['onboarding-assignments'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<OnboardingAssignment[]>>('/onboarding/assignments');
      return res.data;
    },
  });

  const assignments = query.data?.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">My Onboarding</h1>
        <p className="text-sm text-gray-500">Your onboarding checklists and progress</p>
      </div>

      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">Unable to fetch assignments.</p>
        </div>
      )}

      {query.isLoading && <p className="text-sm text-gray-500">Loading...</p>}

      {!query.isLoading && assignments.length === 0 && (
        <div className="rounded-lg border border-gray-200 bg-white p-8 text-center">
          <p className="text-sm text-gray-500">No onboarding assignments found.</p>
        </div>
      )}

      <div className="space-y-4">
        {assignments.map((a) => (
          <AssignmentCard key={a.id} assignment={a} />
        ))}
      </div>
    </div>
  );
}
