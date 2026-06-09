import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Protocol } from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';

export default function NewExperiment() {
  const navigate = useNavigate();

  const [title, setTitle] = useState('');
  const [experimenter, setExperimenter] = useState('');
  const [protocolVersionId, setProtocolVersionId] = useState('');
  const [notes, setNotes] = useState('');
  const [tagsInput, setTagsInput] = useState('');

  const protocolsQuery = useQuery({
    queryKey: ['protocols-list'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Protocol[]>>('/protocols', {
        params: { limit: '200' },
      });
      return res.data;
    },
  });

  const protocols = protocolsQuery.data?.data ?? [];

  const mutation = useMutation({
    mutationFn: async (body: {
      title: string;
      experimenter: string;
      protocol_version_id?: string;
      notes: string;
      tags: string[];
    }) => {
      const res = await api.post('/experiments', body);
      return res.data;
    },
    onSuccess: (data) => {
      const id = data.data?.id;
      if (id) {
        navigate(`/experiments/${id}`);
      } else {
        navigate('/experiments');
      }
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || !experimenter.trim()) return;

    const tags = tagsInput
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);

    mutation.mutate({
      title: title.trim(),
      experimenter: experimenter.trim(),
      protocol_version_id: protocolVersionId || undefined,
      notes: notes.trim(),
      tags,
    });
  }

  return (
    <div className="space-y-6">
      <Link
        to="/experiments"
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back to Experiments
      </Link>

      <div>
        <h1 className="text-2xl font-bold text-gray-900">New Experiment</h1>
        <p className="text-sm text-gray-500">Log a new experiment</p>
      </div>

      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">
                Title *
              </label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g. PEI Transfection p109"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">
                Experimenter *
              </label>
              <input
                type="text"
                required
                value={experimenter}
                onChange={(e) => setExperimenter(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g. grace"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">
              Protocol
            </label>
            <select
              value={protocolVersionId}
              onChange={(e) => setProtocolVersionId(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            >
              <option value="">None</option>
              {protocols.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} (v{p.current_version})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">
              Notes
            </label>
            <RichMarkdownEditor
              value={notes}
              onChange={setNotes}
              minHeight={160}
              placeholder="Experiment notes — type [[ to link plasmids, parts, protocols, people…"
            />
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">
              Tags
            </label>
            <input
              type="text"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Comma separated, e.g. transfection, CD22"
            />
          </div>

          <div className="flex gap-2 pt-2">
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {mutation.isPending ? 'Creating...' : 'Create Experiment'}
            </button>
            <Link
              to="/experiments"
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </Link>
          </div>
          {mutation.error && (
            <p className="text-sm text-red-600">
              Failed to create experiment. Please try again.
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
