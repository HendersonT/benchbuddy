import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, OnboardingChecklist } from '../api/client';
import { useSortableTable } from '../hooks/useSortableTable';
import SortHeader from '../components/common/SortHeader';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';

export default function OnboardingTemplates() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState('');
  const [role, setRole] = useState('research_associate');
  const [description, setDescription] = useState('');

  const query = useQuery({
    queryKey: ['onboarding-checklists'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<OnboardingChecklist[]>>('/onboarding/checklists');
      return res.data;
    },
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const res = await api.post('/onboarding/checklists', {
        name,
        role,
        description,
        items: [],
      });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['onboarding-checklists'] });
      setShowCreate(false);
      setName('');
      setRole('research_associate');
      setDescription('');
    },
  });

  const checklists = query.data?.data ?? [];

  const { sortedRows, sort, toggleSort } = useSortableTable<
    OnboardingChecklist,
    'name' | 'role' | 'description' | 'created'
  >(checklists, {
    name: (c) => c.name,
    role: (c) => c.role,
    description: (c) => c.description,
    created: (c) => new Date(c.created_at).getTime(),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Onboarding Templates</h1>
          <p className="text-sm text-gray-500">Manage onboarding checklists for new lab members</p>
        </div>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          New Template
        </button>
      </div>

      {showCreate && (
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm space-y-3">
          <h3 className="text-sm font-medium text-gray-900">Create Checklist Template</h3>
          <input
            type="text"
            placeholder="Checklist name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          >
            <option value="research_associate">Research Associate</option>
            <option value="postdoc">Postdoc</option>
            <option value="med_student">Med Student</option>
            <option value="graduate_student">Graduate Student</option>
            <option value="undergraduate">Undergraduate</option>
          </select>
          <RichMarkdownEditor
            placeholder="Description… type [[ to link to a lab entity"
            value={description}
            onChange={setDescription}
            minHeight={80}
          />
          <div className="flex gap-2">
            <button
              onClick={() => createMutation.mutate()}
              disabled={!name || createMutation.isPending}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {createMutation.isPending ? 'Creating...' : 'Create'}
            </button>
            <button
              onClick={() => setShowCreate(false)}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">Unable to fetch checklists.</p>
        </div>
      )}

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <SortHeader sortKey="name" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Name</SortHeader>
              <SortHeader sortKey="role" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Role</SortHeader>
              <SortHeader sortKey="description" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Description</SortHeader>
              <SortHeader sortKey="created" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Created</SortHeader>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {query.isLoading && (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-sm text-gray-500">Loading...</td></tr>
            )}
            {!query.isLoading && checklists.length === 0 && (
              <tr><td colSpan={4} className="px-4 py-8 text-center text-sm text-gray-500">No templates found.</td></tr>
            )}
            {sortedRows.map((c) => (
              <tr key={c.id} onClick={() => navigate(`/onboarding/${c.id}`)} className="cursor-pointer hover:bg-gray-50">
                <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-gray-900">{c.name}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">{c.role.replace('_', ' ')}</td>
                <td className="px-4 py-3 text-sm text-gray-600 truncate max-w-xs">{c.description || '--'}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                  {new Date(c.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
