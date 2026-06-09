import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import api from '../../api/client';
import type { ApiResponse, Primer, Plasmid } from '../../api/client';
import { RichMarkdownEditor } from '../common/RichMarkdownEditor';

interface PrimerFormProps {
  primer?: Primer;
  defaultPlasmidId?: string;
  onClose: () => void;
  onSuccess: (primer: Primer) => void;
}

export default function PrimerForm({ primer, defaultPlasmidId, onClose, onSuccess }: PrimerFormProps) {
  const isEdit = !!primer;
  const queryClient = useQueryClient();

  const [form, setForm] = useState({
    name: primer?.name ?? '',
    sequence: primer?.sequence ?? '',
    description: primer?.description ?? '',
    melting_temp: primer?.melting_temp?.toString() ?? '',
    direction: primer?.direction ?? '',
    purpose: primer?.purpose ?? '',
  });
  const [plasmidSearch, setPlasmidSearch] = useState('');
  const [selectedPlasmidId, setSelectedPlasmidId] = useState<string>(
    primer?.plasmid_id ?? defaultPlasmidId ?? '',
  );
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const { data: plasmidsRes } = useQuery({
    queryKey: ['plasmids-picker', plasmidSearch],
    queryFn: () =>
      api.get<ApiResponse<Plasmid[]>>('/plasmids', {
        params: { search: plasmidSearch, limit: '20' },
      }).then(r => r.data),
  });

  const plasmidOptions = plasmidsRes?.data ?? [];

  function update(field: string, value: string) {
    setForm(prev => ({ ...prev, [field]: value }));
  }

  function handlePlasmidSelect(value: string) {
    setPlasmidSearch(value);
    const match = plasmidOptions.find(p => p.name === value);
    if (match) {
      setSelectedPlasmidId(match.id);
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.name.trim()) { setError('Name is required'); return; }
    setSaving(true);
    setError('');
    try {
      const payload: Record<string, unknown> = {
        name: form.name.trim(),
        sequence: form.sequence,
        description: form.description,
        melting_temp: form.melting_temp ? parseFloat(form.melting_temp) : null,
        direction: form.direction || null,
        purpose: form.purpose,
        plasmid_id: selectedPlasmidId || null,
      };
      let res;
      if (isEdit) {
        res = await api.patch<ApiResponse<Primer>>(`/primers/${primer.id}`, payload);
      } else {
        res = await api.post<ApiResponse<Primer>>('/primers', payload);
      }
      queryClient.invalidateQueries({ queryKey: ['primers'] });
      queryClient.invalidateQueries({ queryKey: ['primer', primer?.id] });
      queryClient.invalidateQueries({ queryKey: ['plasmid-primers'] });
      onSuccess(res.data.data);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { errors?: { message: string }[] } } })
        ?.response?.data?.errors?.[0]?.message ?? 'Save failed';
      setError(msg);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/40">
      <div className="w-full max-w-md bg-white shadow-xl overflow-y-auto">
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
          <h2 className="text-lg font-semibold text-gray-900">
            {isEdit ? 'Edit Primer' : 'Add Primer'}
          </h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none">&times;</button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>
          )}

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Name *</label>
            <input
              type="text"
              value={form.name}
              onChange={e => update('name', e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Sequence</label>
            <textarea
              value={form.sequence}
              onChange={e => update('sequence', e.target.value)}
              rows={3}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 font-mono text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
            <RichMarkdownEditor
              value={form.description}
              onChange={(md) => update('description', md)}
              minHeight={100}
              placeholder="Description… type [[ to link to a lab entity"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Melting Temp (°C)</label>
              <input
                type="number"
                step="0.1"
                value={form.melting_temp}
                onChange={e => update('melting_temp', e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Direction</label>
              <select
                value={form.direction}
                onChange={e => update('direction', e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              >
                <option value="">-- none --</option>
                <option value="forward">forward</option>
                <option value="reverse">reverse</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Purpose</label>
            <input
              type="text"
              value={form.purpose}
              onChange={e => update('purpose', e.target.value)}
              placeholder="e.g. sequencing, cloning, diagnostic"
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Associated Plasmid</label>
            <input
              list="plasmid-options"
              placeholder="Search plasmids..."
              value={plasmidSearch}
              onChange={e => handlePlasmidSelect(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
            <datalist id="plasmid-options">
              {plasmidOptions.map(p => (
                <option key={p.id} value={p.name} />
              ))}
            </datalist>
            {selectedPlasmidId && (
              <p className="mt-1 text-xs text-green-600">
                Linked to: {plasmidOptions.find(p => p.id === selectedPlasmidId)?.name ?? selectedPlasmidId}
                <button
                  type="button"
                  onClick={() => { setSelectedPlasmidId(''); setPlasmidSearch(''); }}
                  className="ml-2 text-red-500 hover:text-red-700"
                >
                  clear
                </button>
              </p>
            )}
          </div>

          <div className="flex justify-end gap-3 border-t border-gray-200 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {saving ? 'Saving...' : isEdit ? 'Save Changes' : 'Create Primer'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
