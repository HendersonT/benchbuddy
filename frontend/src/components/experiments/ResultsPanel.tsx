import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../../api/client';
import type { ExperimentResult } from '../../api/client';

function ResultTypeBadge({ type }: { type: string }) {
  const styles: Record<string, string> = {
    gel_image: 'bg-purple-100 text-purple-800',
    flow_plot: 'bg-indigo-100 text-indigo-800',
    measurement: 'bg-blue-100 text-blue-800',
    text_note: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[type] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {type.replace('_', ' ')}
    </span>
  );
}

function AddResultForm({
  experimentId,
  onClose,
}: {
  experimentId: string;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [resultType, setResultType] = useState('text_note');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');

  const mutation = useMutation({
    mutationFn: async (body: {
      result_type: string;
      title: string;
      description: string;
    }) => {
      const res = await api.post(
        `/experiments/${experimentId}/results`,
        body,
      );
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['experiment-results', experimentId],
      });
      onClose();
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    mutation.mutate({
      result_type: resultType,
      title: title.trim(),
      description: description.trim(),
    });
  }

  return (
    <div className="rounded-lg border border-blue-200 bg-blue-50 p-4">
      <h4 className="mb-3 text-sm font-semibold text-gray-900">Add Result</h4>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Type
            </label>
            <select
              value={resultType}
              onChange={(e) => setResultType(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            >
              <option value="text_note">Text Note</option>
              <option value="measurement">Measurement</option>
              <option value="gel_image">Gel Image</option>
              <option value="flow_plot">Flow Plot</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Title *
            </label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="e.g. Western blot result"
            />
          </div>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-gray-700">
            Description
          </label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={3}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            placeholder="Optional notes or observations"
          />
        </div>
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={mutation.isPending}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {mutation.isPending ? 'Adding...' : 'Add Result'}
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Cancel
          </button>
        </div>
        {mutation.error && (
          <p className="text-sm text-red-600">Failed to add result.</p>
        )}
      </form>
    </div>
  );
}

export default function ResultsPanel({
  experimentId,
  results,
  isLoading,
}: {
  experimentId: string;
  results: ExperimentResult[];
  isLoading: boolean;
}) {
  const [showAddForm, setShowAddForm] = useState(false);
  const queryClient = useQueryClient();

  const deleteMutation = useMutation({
    mutationFn: async (resultId: string) => {
      await api.delete(`/experiments/${experimentId}/results/${resultId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['experiment-results', experimentId],
      });
    },
  });

  if (isLoading) {
    return (
      <div className="py-4 text-center text-sm text-gray-400">Loading...</div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-sm text-gray-500">
          {results.length} result{results.length !== 1 ? 's' : ''}
        </span>
        {!showAddForm && (
          <button
            onClick={() => setShowAddForm(true)}
            className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
          >
            Add Result
          </button>
        )}
      </div>

      {showAddForm && (
        <AddResultForm
          experimentId={experimentId}
          onClose={() => setShowAddForm(false)}
        />
      )}

      {results.length === 0 ? (
        <div className="py-4 text-center text-sm text-gray-400">
          No results recorded yet.
        </div>
      ) : (
        <div className="divide-y divide-gray-100">
          {results.map((result) => (
            <div key={result.id} className="flex items-start gap-3 py-3">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <ResultTypeBadge type={result.result_type} />
                  <span className="text-sm font-medium text-gray-900">
                    {result.title}
                  </span>
                </div>
                {result.description && (
                  <p className="mt-1 text-sm text-gray-500">
                    {result.description}
                  </p>
                )}
                <p className="mt-1 text-xs text-gray-400">
                  {new Date(result.created_at).toLocaleString('en-US', {
                    month: 'short',
                    day: 'numeric',
                    hour: 'numeric',
                    minute: '2-digit',
                  })}
                </p>
              </div>
              <button
                onClick={() => deleteMutation.mutate(result.id)}
                disabled={deleteMutation.isPending}
                className="shrink-0 text-xs text-red-500 hover:text-red-700 disabled:opacity-50"
              >
                Remove
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
