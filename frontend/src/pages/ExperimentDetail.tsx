import { Link, useParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type {
  ApiResponse,
  Experiment,
  ExperimentMaterial,
  ExperimentResult,
} from '../api/client';
import MaterialsTable from '../components/experiments/MaterialsTable';
import ResultsPanel from '../components/experiments/ResultsPanel';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';
import LinkedTasksPanel from '../components/tasks/embed/LinkedTasksPanel';

function StatusBadge({ status }: { status: string }) {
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

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function ExperimentDetail() {
  const { id } = useParams<{ id: string }>();
  const experimentId = id!;
  const queryClient = useQueryClient();

  const expQuery = useQuery({
    queryKey: ['experiment', experimentId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Experiment>>(
        `/experiments/${experimentId}`,
      );
      return res.data;
    },
  });

  const materialsQuery = useQuery({
    queryKey: ['experiment-materials', experimentId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ExperimentMaterial[]>>(
        `/experiments/${experimentId}/materials`,
      );
      return res.data;
    },
  });

  const resultsQuery = useQuery({
    queryKey: ['experiment-results', experimentId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ExperimentResult[]>>(
        `/experiments/${experimentId}/results`,
      );
      return res.data;
    },
  });

  const completeMutation = useMutation({
    mutationFn: async () => {
      const res = await api.post(`/experiments/${experimentId}/complete`);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['experiment', experimentId],
      });
    },
  });

  const exp = expQuery.data?.data;
  const materials = materialsQuery.data?.data ?? [];
  const results = resultsQuery.data?.data ?? [];

  if (expQuery.isLoading) {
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

  if (expQuery.error || !exp) {
    return (
      <div className="space-y-4">
        <Link
          to="/experiments"
          className="text-sm font-medium text-blue-600 hover:text-blue-800"
        >
          &larr; Back to Experiments
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load experiment details.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link
        to="/experiments"
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back to Experiments
      </Link>

      {/* Header */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-3">
              <StatusBadge status={exp.status} />
              {exp.tags.map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600"
                >
                  {tag}
                </span>
              ))}
            </div>
            <h1 className="mt-2 text-2xl font-bold text-gray-900">
              {exp.title}
            </h1>
            {exp.notes && (
              <div className="mt-2 text-sm text-gray-700">
                <MarkdownView value={exp.notes} />
              </div>
            )}
          </div>
          {exp.status === 'in_progress' && (
            <button
              onClick={() => completeMutation.mutate()}
              disabled={completeMutation.isPending}
              className="shrink-0 rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
            >
              {completeMutation.isPending
                ? 'Completing...'
                : 'Mark Complete'}
            </button>
          )}
        </div>

        {/* Key info */}
        <div className="mt-4 grid grid-cols-2 gap-4 border-t border-gray-100 pt-4 sm:grid-cols-4">
          <div>
            <p className="text-xs font-medium text-gray-500">Experimenter</p>
            <p className="mt-0.5 text-sm text-gray-900">{exp.experimenter}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Date</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(exp.date)}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Protocol</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {exp.protocol_version_id
                ? exp.protocol_version_id.slice(0, 8) + '...'
                : '--'}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Created</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(exp.created_at)}
            </p>
          </div>
        </div>
      </div>

      {completeMutation.error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3">
          <p className="text-sm text-red-600">Failed to complete experiment.</p>
        </div>
      )}

      {/* Materials */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">Materials</h2>
        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
          <MaterialsTable
            materials={materials}
            isLoading={materialsQuery.isLoading}
          />
        </div>
      </div>

      {/* Results */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">Results</h2>
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <ResultsPanel
            experimentId={experimentId}
            results={results}
            isLoading={resultsQuery.isLoading}
          />
        </div>
      </div>

      <LinkedTasksPanel entityType="experiment" entityId={experimentId} />

      <BacklinksPanel type="experiment" id={experimentId} />
    </div>
  );
}
