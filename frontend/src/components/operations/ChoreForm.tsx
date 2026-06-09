import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import api from '../../api/client';
import type { ApiResponse, Chore } from '../../api/client';
import { RichMarkdownEditor } from '../common/RichMarkdownEditor';

const LAB_MEMBERS = ['Member 1', 'Member 2', 'Member 3', 'Member 4', 'Member 5'];

const CATEGORIES = ['cleaning', 'maintenance', 'safety', 'admin'];
const FREQUENCIES = ['daily', 'weekly', 'biweekly', 'monthly', 'custom'];

interface ChoreFormProps {
  /** Existing chore for edit mode; undefined for create mode */
  initialValues?: Chore;
}

export default function ChoreForm({ initialValues }: ChoreFormProps) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const isEdit = !!initialValues;

  // Form state
  const [name, setName] = useState(initialValues?.name ?? '');
  const [description, setDescription] = useState(initialValues?.description ?? '');
  const [category, setCategory] = useState(initialValues?.category ?? 'cleaning');
  const [frequency, setFrequency] = useState(initialValues?.frequency ?? 'weekly');
  const [customIntervalDays, setCustomIntervalDays] = useState<string>(
    initialValues?.custom_interval_days?.toString() ?? ''
  );
  const [rotation, setRotation] = useState<string[]>(
    initialValues?.rotation ?? []
  );
  const [isActive, setIsActive] = useState(initialValues?.is_active ?? true);

  // Rotation management helpers
  const addMember = (name: string) => {
    if (!rotation.includes(name)) setRotation([...rotation, name]);
  };
  const removeMember = (name: string) => {
    setRotation(rotation.filter((m) => m !== name));
  };
  const moveMember = (index: number, direction: 'up' | 'down') => {
    const newRotation = [...rotation];
    const swap = direction === 'up' ? index - 1 : index + 1;
    if (swap < 0 || swap >= newRotation.length) return;
    [newRotation[index], newRotation[swap]] = [newRotation[swap], newRotation[index]];
    setRotation(newRotation);
  };

  // Submit mutation
  const mutation = useMutation({
    mutationFn: async () => {
      const payload: Record<string, unknown> = {
        name: name.trim(),
        description: description.trim(),
        category,
        frequency,
        custom_interval_days: frequency === 'custom' ? parseInt(customIntervalDays, 10) : null,
        rotation,
      };
      if (isEdit) {
        payload.is_active = isActive;
      }
      if (isEdit) {
        const res = await api.patch<ApiResponse<Chore>>(
          `/chores/${initialValues!.id}`, payload
        );
        return res.data.data;
      } else {
        const res = await api.post<ApiResponse<Chore>>('/chores', payload);
        return res.data.data;
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['chores'] });
      queryClient.invalidateQueries({ queryKey: ['chores-dashboard'] });
      navigate('/chores');
    },
  });

  const canSubmit = name.trim().length > 0 && rotation.length > 0 &&
    (frequency !== 'custom' || (customIntervalDays.trim() !== '' && parseInt(customIntervalDays, 10) > 0));

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (canSubmit) mutation.mutate(); }}
      className="space-y-6 max-w-xl"
    >
      {/* Name */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Name <span className="text-red-500">*</span>
        </label>
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
          placeholder="e.g. Autoclave waste run"
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        />
      </div>

      {/* Description */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Description
        </label>
        <RichMarkdownEditor
          value={description}
          onChange={setDescription}
          minHeight={120}
          placeholder="Optional details about this chore — type [[ to link to a lab entity"
        />
      </div>

      {/* Category */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Category <span className="text-red-500">*</span>
        </label>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>

      {/* Frequency */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Frequency <span className="text-red-500">*</span>
        </label>
        <select
          value={frequency}
          onChange={(e) => setFrequency(e.target.value)}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          {FREQUENCIES.map((f) => (
            <option key={f} value={f}>{f}</option>
          ))}
        </select>
      </div>

      {/* Custom interval (conditional) */}
      {frequency === 'custom' && (
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            Custom Interval (days) <span className="text-red-500">*</span>
          </label>
          <input
            type="number"
            min={1}
            value={customIntervalDays}
            onChange={(e) => setCustomIntervalDays(e.target.value)}
            placeholder="e.g. 10"
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
        </div>
      )}

      {/* Rotation */}
      <div>
        <label className="block text-sm font-medium text-gray-700 mb-1">
          Rotation <span className="text-red-500">*</span>
          <span className="ml-2 text-xs font-normal text-gray-400">
            (ordered list — chores cycle through in sequence)
          </span>
        </label>

        {/* Quick-add buttons for lab members */}
        <div className="flex flex-wrap gap-2 mb-3">
          {LAB_MEMBERS.map((member) => (
            <button
              key={member}
              type="button"
              onClick={() => addMember(member)}
              disabled={rotation.includes(member)}
              className={`rounded-full px-3 py-1 text-xs font-medium border transition-colors ${
                rotation.includes(member)
                  ? 'border-blue-300 bg-blue-50 text-blue-600 cursor-not-allowed'
                  : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'
              }`}
            >
              {rotation.includes(member) ? `✓ ${member}` : `+ ${member}`}
            </button>
          ))}
        </div>

        {/* Ordered list with reorder + remove controls */}
        {rotation.length === 0 ? (
          <p className="text-xs text-gray-400 italic">No members added yet. Click names above.</p>
        ) : (
          <ul className="rounded-lg border border-gray-200 divide-y divide-gray-100">
            {rotation.map((member, index) => (
              <li key={member} className="flex items-center gap-2 px-3 py-2">
                <span className="text-xs text-gray-400 w-5 text-right">{index + 1}.</span>
                <span className="flex-1 text-sm font-medium text-gray-800">{member}</span>
                <div className="flex gap-1">
                  <button
                    type="button"
                    onClick={() => moveMember(index, 'up')}
                    disabled={index === 0}
                    className="text-gray-400 hover:text-gray-600 disabled:opacity-30 text-xs px-1"
                    title="Move up"
                  >↑</button>
                  <button
                    type="button"
                    onClick={() => moveMember(index, 'down')}
                    disabled={index === rotation.length - 1}
                    className="text-gray-400 hover:text-gray-600 disabled:opacity-30 text-xs px-1"
                    title="Move down"
                  >↓</button>
                  <button
                    type="button"
                    onClick={() => removeMember(member)}
                    className="text-red-400 hover:text-red-600 text-xs px-1 ml-1"
                    title="Remove"
                  >✕</button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Active toggle (edit mode only) */}
      {isEdit && (
        <div className="flex items-center justify-between rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
          <div>
            <p className="text-sm font-medium text-gray-700">Active</p>
            <p className="text-xs text-gray-500">
              Inactive chores are hidden from the board and won't generate reminders.
            </p>
          </div>
          <button
            type="button"
            onClick={() => setIsActive(!isActive)}
            className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 ${
              isActive ? 'bg-blue-600' : 'bg-gray-300'
            }`}
            role="switch"
            aria-checked={isActive}
          >
            <span
              className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
                isActive ? 'translate-x-5' : 'translate-x-0'
              }`}
            />
          </button>
        </div>
      )}

      {/* Error */}
      {mutation.error && (
        <p className="text-sm text-red-600">
          Failed to {isEdit ? 'update' : 'create'} chore. Please try again.
        </p>
      )}

      {/* Submit + Cancel */}
      <div className="flex gap-3">
        <button
          type="submit"
          disabled={!canSubmit || mutation.isPending}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {mutation.isPending
            ? (isEdit ? 'Saving...' : 'Creating...')
            : (isEdit ? 'Save Changes' : 'Create Chore')}
        </button>
        <button
          type="button"
          onClick={() => navigate('/chores')}
          className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
