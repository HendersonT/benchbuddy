import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type {
  ApiResponse,
  Project,
  Milestone,
  Experiment,
} from '../api/client';
import ProjectGanttChart from '../components/projects/ProjectGanttChart';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';
import LinkedTasksPanel from '../components/tasks/embed/LinkedTasksPanel';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    active: 'bg-green-100 text-green-800',
    on_hold: 'bg-yellow-100 text-yellow-800',
    completed: 'bg-blue-100 text-blue-800',
    archived: 'bg-gray-100 text-gray-800',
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

function MilestoneStatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    pending: 'bg-gray-100 text-gray-800',
    in_progress: 'bg-blue-100 text-blue-800',
    completed: 'bg-green-100 text-green-800',
    blocked: 'bg-red-100 text-red-800',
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

function formatDate(iso: string | null): string {
  if (!iso) return '--';
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

// ---------------------------------------------------------------------------
// Add Milestone form
// ---------------------------------------------------------------------------

function AddMilestoneForm({
  projectId,
  existingMilestones,
  onClose,
}: {
  projectId: string;
  existingMilestones: Milestone[];
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [assignedTo, setAssignedTo] = useState('');
  const [dueDate, setDueDate] = useState('');
  const [status, setStatus] = useState('pending');
  const [deps, setDeps] = useState<string[]>([]);

  const mutation = useMutation({
    mutationFn: async (body: {
      title: string;
      description: string;
      assigned_to: string;
      due_date: string | null;
      status: string;
      dependencies: string[];
    }) => {
      const res = await api.post(
        `/projects/${projectId}/milestones`,
        body,
      );
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['project-milestones', projectId],
      });
      onClose();
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    mutation.mutate({
      title: title.trim(),
      description: description.trim(),
      assigned_to: assignedTo.trim(),
      due_date: dueDate || null,
      status,
      dependencies: deps,
    });
  }

  function toggleDep(milestoneId: string) {
    setDeps((prev) =>
      prev.includes(milestoneId)
        ? prev.filter((d) => d !== milestoneId)
        : [...prev, milestoneId],
    );
  }

  return (
    <div className="rounded-lg border border-blue-200 bg-blue-50 p-4">
      <h4 className="mb-3 text-sm font-semibold text-gray-900">
        Add Milestone
      </h4>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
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
              placeholder="Milestone title"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Assigned To
            </label>
            <input
              type="text"
              value={assignedTo}
              onChange={(e) => setAssignedTo(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Person name"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Due Date
            </label>
            <input
              type="date"
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Status
            </label>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            >
              <option value="pending">Pending</option>
              <option value="in_progress">In Progress</option>
              <option value="blocked">Blocked</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Description
            </label>
            <RichMarkdownEditor
              value={description}
              onChange={setDescription}
              minHeight={100}
              placeholder="Optional description — type [[ to link"
            />
          </div>
        </div>

        {/* Dependencies */}
        {existingMilestones.length > 0 && (
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Dependencies
            </label>
            <div className="flex flex-wrap gap-2">
              {existingMilestones.map((m) => (
                <label
                  key={m.id}
                  className="flex items-center gap-1.5 text-xs text-gray-700"
                >
                  <input
                    type="checkbox"
                    checked={deps.includes(m.id)}
                    onChange={() => toggleDep(m.id)}
                    className="rounded border-gray-300"
                  />
                  {m.title}
                </label>
              ))}
            </div>
          </div>
        )}

        <div className="flex gap-2">
          <button
            type="submit"
            disabled={mutation.isPending}
            className="rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {mutation.isPending ? 'Adding...' : 'Add Milestone'}
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Cancel
          </button>
        </div>
        {mutation.error && (
          <p className="text-sm text-red-600">
            Failed to add milestone. Please try again.
          </p>
        )}
      </form>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function ProjectDetail() {
  const { id } = useParams<{ id: string }>();
  const projectId = id!;
  const queryClient = useQueryClient();
  const [showAddMilestone, setShowAddMilestone] = useState(false);
  const [editingNotes, setEditingNotes] = useState(false);
  const [pendingDescription, setPendingDescription] = useState('');
  const [pendingNotes, setPendingNotes] = useState('');

  const notesMutation = useMutation({
    mutationFn: async (body: { description: string; notes: string }) => {
      await api.patch(`/projects/${projectId}`, body);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project', projectId] });
      queryClient.invalidateQueries({
        queryKey: ['wiki-backlinks', 'project', projectId],
      });
      setEditingNotes(false);
    },
  });

  // Fetch project (API returns { project: {...}, milestones: [...] })
  const projectQuery = useQuery({
    queryKey: ['project', projectId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<{ project: Project; milestones: Milestone[] }>>(
        `/projects/${projectId}`,
      );
      return res.data;
    },
  });

  // Fetch milestones separately for mutations to invalidate
  const milestonesQuery = useQuery({
    queryKey: ['project-milestones', projectId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Milestone[]>>(
        `/projects/${projectId}/milestones`,
      );
      return res.data;
    },
  });

  // Fetch linked experiments
  const experimentsQuery = useQuery({
    queryKey: ['project-experiments', projectId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Experiment[]>>(
        `/projects/${projectId}/experiments`,
      );
      return res.data;
    },
  });

  // Complete milestone mutation
  const completeMilestoneMutation = useMutation({
    mutationFn: async (milestoneId: string) => {
      const res = await api.post(
        `/projects/${projectId}/milestones/${milestoneId}/complete`,
      );
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['project-milestones', projectId],
      });
    },
  });

  const projectData = projectQuery.data?.data;
  const project = projectData?.project ?? projectData as unknown as Project;
  const milestones = milestonesQuery.data?.data ?? projectData?.milestones ?? [];
  const experiments = experimentsQuery.data?.data ?? [];

  // Loading state
  if (projectQuery.isLoading) {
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

  // Error state
  if (projectQuery.error || !project) {
    return (
      <div className="space-y-4">
        <Link
          to="/projects"
          className="text-sm font-medium text-blue-600 hover:text-blue-800"
        >
          &larr; Back to Projects
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load project details.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link
        to="/projects"
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back to Projects
      </Link>

      {/* Project header */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-3">
              <StatusBadge status={project.status} />
            </div>
            <h1 className="mt-2 text-2xl font-bold text-gray-900">
              {project.name}
            </h1>
            {project.description && !editingNotes && (
              <div className="mt-1 text-sm text-gray-700">
                <MarkdownView value={project.description} />
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => {
              setPendingDescription(project.description || '');
              setPendingNotes(project.notes || '');
              setEditingNotes(true);
            }}
            className="shrink-0 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Edit Project
          </button>
        </div>

        {/* Key info */}
        <div className="mt-4 grid grid-cols-2 gap-4 border-t border-gray-100 pt-4 sm:grid-cols-4">
          <div>
            <p className="text-xs font-medium text-gray-500">PI</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {project.pi || '--'}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Start Date</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(project.start_date)}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">
              Target End Date
            </p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(project.target_end_date)}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Created</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(project.created_at)}
            </p>
          </div>
        </div>

        {project.notes && !editingNotes && (
          <div className="mt-4 border-t border-gray-100 pt-4">
            <p className="text-xs font-medium text-gray-500">Notes</p>
            <div className="mt-0.5 text-sm text-gray-700">
              <MarkdownView value={project.notes} />
            </div>
          </div>
        )}

        {editingNotes && (
          <div className="mt-4 space-y-3 border-t border-gray-100 pt-4">
            <div>
              <label className="mb-1 block text-xs font-medium text-gray-700">
                Description
              </label>
              <RichMarkdownEditor
                value={pendingDescription}
                onChange={setPendingDescription}
                minHeight={120}
                placeholder="Project description… type [[ to link to a lab entity"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-gray-700">
                Notes
              </label>
              <RichMarkdownEditor
                value={pendingNotes}
                onChange={setPendingNotes}
                minHeight={120}
                placeholder="Additional notes… type [[ to link to a lab entity"
              />
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() =>
                  notesMutation.mutate({
                    description: pendingDescription,
                    notes: pendingNotes,
                  })
                }
                disabled={notesMutation.isPending}
                className="rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {notesMutation.isPending ? 'Saving…' : 'Save'}
              </button>
              <button
                type="button"
                onClick={() => setEditingNotes(false)}
                disabled={notesMutation.isPending}
                className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Gantt chart */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">
          Gantt Chart
        </h2>
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <ProjectGanttChart milestones={milestones} />
        </div>
      </div>

      {/* Milestones */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-900">Milestones</h2>
          <button
            onClick={() => setShowAddMilestone(!showAddMilestone)}
            className="rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            {showAddMilestone ? 'Cancel' : 'Add Milestone'}
          </button>
        </div>

        {showAddMilestone && (
          <div className="mb-4">
            <AddMilestoneForm
              projectId={projectId}
              existingMilestones={milestones}
              onClose={() => setShowAddMilestone(false)}
            />
          </div>
        )}

        {completeMilestoneMutation.error && (
          <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3">
            <p className="text-sm text-red-600">
              Failed to complete milestone.
            </p>
          </div>
        )}

        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Title
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Assigned To
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Due Date
                </th>
                <th className="px-4 py-3 text-right text-xs font-medium uppercase tracking-wider text-gray-500">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {milestonesQuery.isLoading && (
                <tr>
                  <td
                    colSpan={5}
                    className="px-4 py-8 text-center text-sm text-gray-500"
                  >
                    Loading milestones...
                  </td>
                </tr>
              )}
              {!milestonesQuery.isLoading && milestones.length === 0 && (
                <tr>
                  <td
                    colSpan={5}
                    className="px-4 py-8 text-center text-sm text-gray-500"
                  >
                    No milestones yet. Add one to get started.
                  </td>
                </tr>
              )}
              {milestones.map((m) => (
                <tr key={m.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 text-sm font-medium text-gray-900">
                    {m.title}
                    {m.description && (
                      <p className="mt-0.5 text-xs text-gray-500">
                        {m.description}
                      </p>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                    {m.assigned_to || '--'}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm">
                    <MilestoneStatusBadge status={m.status} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                    {formatDate(m.due_date)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right text-sm">
                    {m.status !== 'completed' && (
                      <button
                        onClick={() =>
                          completeMilestoneMutation.mutate(m.id)
                        }
                        disabled={completeMilestoneMutation.isPending}
                        className="rounded bg-green-100 px-2.5 py-1 text-xs font-medium text-green-700 hover:bg-green-200 disabled:opacity-50"
                      >
                        Complete
                      </button>
                    )}
                    {m.status === 'completed' && (
                      <span className="text-xs text-gray-400">
                        {formatDate(m.completed_date)}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <LinkedTasksPanel entityType="project" entityId={projectId} />

      <BacklinksPanel type="project" id={projectId} />

      {/* Linked experiments */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">
          Linked Experiments
        </h2>
        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Title
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Experimenter
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Date
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {experimentsQuery.isLoading && (
                <tr>
                  <td
                    colSpan={4}
                    className="px-4 py-8 text-center text-sm text-gray-500"
                  >
                    Loading experiments...
                  </td>
                </tr>
              )}
              {!experimentsQuery.isLoading && experiments.length === 0 && (
                <tr>
                  <td
                    colSpan={4}
                    className="px-4 py-8 text-center text-sm text-gray-500"
                  >
                    No experiments linked to this project.
                  </td>
                </tr>
              )}
              {experiments.map((exp) => (
                <tr key={exp.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 text-sm font-medium text-gray-900">
                    <Link
                      to={`/experiments/${exp.id}`}
                      className="text-blue-600 hover:text-blue-800"
                    >
                      {exp.title}
                    </Link>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                    {exp.experimenter}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm">
                    <span
                      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
                        exp.status === 'completed'
                          ? 'bg-green-100 text-green-800'
                          : exp.status === 'in_progress'
                            ? 'bg-blue-100 text-blue-800'
                            : exp.status === 'failed'
                              ? 'bg-red-100 text-red-800'
                              : 'bg-gray-100 text-gray-800'
                      }`}
                    >
                      {exp.status.replace('_', ' ')}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                    {formatDate(exp.date)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
