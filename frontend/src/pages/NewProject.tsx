import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import api from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';

export default function NewProject() {
  const navigate = useNavigate();

  const [name, setName] = useState('');
  const [pi, setPi] = useState('');
  const [description, setDescription] = useState('');
  const [startDate, setStartDate] = useState('');
  const [targetEndDate, setTargetEndDate] = useState('');
  const [notes, setNotes] = useState('');

  const mutation = useMutation({
    mutationFn: async (body: {
      name: string;
      pi: string;
      description: string;
      start_date: string | null;
      target_end_date: string | null;
      notes: string;
    }) => {
      const res = await api.post('/projects', body);
      return res.data;
    },
    onSuccess: (data) => {
      const id = data.data?.id;
      if (id) {
        navigate(`/projects/${id}`);
      } else {
        navigate('/projects');
      }
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;

    mutation.mutate({
      name: name.trim(),
      pi: pi.trim(),
      description: description.trim(),
      start_date: startDate || null,
      target_end_date: targetEndDate || null,
      notes: notes.trim(),
    });
  }

  return (
    <div className="space-y-6">
      <Link
        to="/projects"
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back to Projects
      </Link>

      <div>
        <h1 className="text-2xl font-bold text-gray-900">New Project</h1>
        <p className="text-sm text-gray-500">Create a new research project</p>
      </div>

      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">
                Name *
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g. CD22 Constructs"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">
                PI
              </label>
              <input
                type="text"
                value={pi}
                onChange={(e) => setPi(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="Principal investigator"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">
              Description
            </label>
            <RichMarkdownEditor
              value={description}
              onChange={setDescription}
              minHeight={120}
              placeholder="Project description… type [[ to link to a lab entity"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">
                Start Date
              </label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">
                Target End Date
              </label>
              <input
                type="date"
                value={targetEndDate}
                onChange={(e) => setTargetEndDate(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">
              Notes
            </label>
            <RichMarkdownEditor
              value={notes}
              onChange={setNotes}
              minHeight={120}
              placeholder="Additional notes… type [[ to link to a lab entity"
            />
          </div>

          <div className="flex gap-2 pt-2">
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {mutation.isPending ? 'Creating...' : 'Create Project'}
            </button>
            <Link
              to="/projects"
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </Link>
          </div>
          {mutation.error && (
            <p className="text-sm text-red-600">
              Failed to create project. Please try again.
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
