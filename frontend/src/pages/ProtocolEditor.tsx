import { useState } from 'react';
import { useNavigate, useParams, Link } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, ProtocolDetail } from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';

interface StepInput {
  title: string;
  description: string;
  step_order: number;
  duration_minutes: number | null;
  warnings: string;
  expected_materials: Record<string, unknown>[];
  expected_equipment: string[];
}

function emptyStep(order: number): StepInput {
  return {
    title: '',
    description: '',
    step_order: order,
    duration_minutes: null,
    warnings: '',
    expected_materials: [],
    expected_equipment: [],
  };
}

export default function ProtocolEditor() {
  const { id } = useParams<{ id: string }>();
  const isEditing = !!id;
  const navigate = useNavigate();

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('general');
  const [changelog, setChangelog] = useState('');
  const [steps, setSteps] = useState<StepInput[]>([emptyStep(1)]);
  const [loaded, setLoaded] = useState(false);

  // Load existing protocol for edit mode
  useQuery({
    queryKey: ['protocol', id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ProtocolDetail>>(
        `/protocols/${id}`,
      );
      return res.data;
    },
    enabled: isEditing && !loaded,
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    select: (data: any) => {
      if (!loaded && data?.data) {
        const d = data.data;
        setName(d.protocol.name);
        setDescription(d.protocol.description);
        setCategory(d.protocol.category);
        setSteps(
          d.steps.length > 0
            ? d.steps
                .sort(
                  (a: StepInput, b: StepInput) => a.step_order - b.step_order,
                )
                .map((s: StepInput) => ({
                  title: s.title,
                  description: s.description,
                  step_order: s.step_order,
                  duration_minutes: s.duration_minutes,
                  warnings: s.warnings,
                  expected_materials: s.expected_materials,
                  expected_equipment: s.expected_equipment,
                }))
            : [emptyStep(1)],
        );
        setLoaded(true);
      }
      return data;
    },
  });

  const createMutation = useMutation({
    mutationFn: async (body: {
      name: string;
      description: string;
      category: string;
      steps: StepInput[];
    }) => {
      const res = await api.post('/protocols', body);
      return res.data;
    },
    onSuccess: () => navigate('/protocols'),
  });

  const updateMutation = useMutation({
    mutationFn: async (body: {
      changelog: string;
      steps: StepInput[];
    }) => {
      const res = await api.put(`/protocols/${id}`, body);
      return res.data;
    },
    onSuccess: () => navigate(`/protocols/${id}`),
  });

  const mutation = isEditing ? updateMutation : createMutation;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;

    if (isEditing) {
      updateMutation.mutate({
        changelog: changelog.trim(),
        steps: steps.filter((s) => s.title.trim()),
      });
    } else {
      createMutation.mutate({
        name: name.trim(),
        description: description.trim(),
        category,
        steps: steps.filter((s) => s.title.trim()),
      });
    }
  }

  function addStep() {
    setSteps([...steps, emptyStep(steps.length + 1)]);
  }

  function removeStep(index: number) {
    const updated = steps.filter((_, i) => i !== index);
    setSteps(updated.map((s, i) => ({ ...s, step_order: i + 1 })));
  }

  function updateStep(index: number, field: keyof StepInput, value: string | number | null) {
    setSteps(
      steps.map((s, i) => (i === index ? { ...s, [field]: value } : s)),
    );
  }

  return (
    <div className="space-y-6">
      <Link
        to={isEditing ? `/protocols/${id}` : '/protocols'}
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back
      </Link>

      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          {isEditing ? 'Update Protocol' : 'New Protocol'}
        </h1>
        <p className="text-sm text-gray-500">
          {isEditing
            ? 'Edit steps to create a new version'
            : 'Create a new protocol with steps'}
        </p>
      </div>

      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Protocol metadata */}
          {!isEditing && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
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
                  placeholder="e.g. PEI Transfection"
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-gray-700">
                  Category
                </label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                >
                  <option value="general">General</option>
                  <option value="molecular_biology">Molecular Biology</option>
                  <option value="cell_culture">Cell Culture</option>
                  <option value="assay">Assay</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-gray-700">
                  Description
                </label>
                <RichMarkdownEditor
                  value={description}
                  onChange={setDescription}
                  minHeight={100}
                  placeholder="Optional — type [[ to link to a lab entity"
                />
              </div>
            </div>
          )}

          {isEditing && (
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">
                Changelog
              </label>
              <input
                type="text"
                value={changelog}
                onChange={(e) => setChangelog(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="What changed in this version?"
              />
            </div>
          )}

          {/* Steps */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-gray-900">Steps</h3>
              <button
                type="button"
                onClick={addStep}
                className="rounded-lg bg-gray-100 px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-200"
              >
                + Add Step
              </button>
            </div>

            {steps.map((step, i) => (
              <div
                key={i}
                className="rounded-lg border border-gray-200 bg-gray-50 p-4"
              >
                <div className="mb-3 flex items-center justify-between">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-blue-100 text-xs font-bold text-blue-700">
                    {step.step_order}
                  </span>
                  {steps.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeStep(i)}
                      className="text-xs text-red-500 hover:text-red-700"
                    >
                      Remove
                    </button>
                  )}
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-gray-700">
                      Title *
                    </label>
                    <input
                      type="text"
                      value={step.title}
                      onChange={(e) => updateStep(i, 'title', e.target.value)}
                      className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                      placeholder="Step title"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-gray-700">
                      Duration (min)
                    </label>
                    <input
                      type="number"
                      min="0"
                      value={step.duration_minutes ?? ''}
                      onChange={(e) =>
                        updateStep(
                          i,
                          'duration_minutes',
                          e.target.value ? parseInt(e.target.value) : null,
                        )
                      }
                      className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                      placeholder="Optional"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="mb-1 block text-xs font-medium text-gray-700">
                      Description
                    </label>
                    <RichMarkdownEditor
                      value={step.description}
                      onChange={(v) => updateStep(i, 'description', v)}
                      minHeight={120}
                      placeholder="Step instructions — type [[ to link other entities"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="mb-1 block text-xs font-medium text-gray-700">
                      Warnings
                    </label>
                    <RichMarkdownEditor
                      value={step.warnings}
                      onChange={(v) => updateStep(i, 'warnings', v)}
                      minHeight={80}
                      placeholder="Safety warnings or critical notes — type [[ to link"
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Submit */}
          <div className="flex gap-2 pt-2">
            <button
              type="submit"
              disabled={mutation.isPending}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {mutation.isPending
                ? 'Saving...'
                : isEditing
                  ? 'Save New Version'
                  : 'Create Protocol'}
            </button>
            <Link
              to={isEditing ? `/protocols/${id}` : '/protocols'}
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </Link>
          </div>
          {mutation.error && (
            <p className="text-sm text-red-600">
              Failed to save protocol. Please try again.
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
