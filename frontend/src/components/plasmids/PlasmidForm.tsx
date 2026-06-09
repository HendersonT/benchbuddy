import { useState, useCallback } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import api from '../../api/client';
import type { ApiResponse, Plasmid, Location } from '../../api/client';
import { RichMarkdownEditor } from '../common/RichMarkdownEditor';

interface PlasmidFormProps {
  plasmid?: Plasmid;
  onClose: () => void;
  onSuccess: (plasmid: Plasmid) => void;
}

interface ParsedFeature {
  name: string;
  type: string;
  start: number;
  end: number;
}

export default function PlasmidForm({ plasmid, onClose, onSuccess }: PlasmidFormProps) {
  const isEdit = !!plasmid;
  const queryClient = useQueryClient();

  const [form, setForm] = useState({
    name: plasmid?.name ?? '',
    description: plasmid?.description ?? '',
    backbone: plasmid?.backbone ?? '',
    resistance: plasmid?.resistance ?? '',
    insert_description: plasmid?.insert_description ?? '',
    creator: plasmid?.creator ?? '',
    size_bp: plasmid?.size_bp?.toString() ?? '',
    tags: plasmid?.tags.join(', ') ?? '',
    location_id: plasmid?.location_id ?? '',
  });
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  // GenBank upload state (create mode only)
  const [genbankContent, setGenbankContent] = useState<string | null>(null);
  const [genbankFilename, setGenbankFilename] = useState<string>('');
  const [parsedFeatures, setParsedFeatures] = useState<ParsedFeature[]>([]);
  const [parsing, setParsing] = useState(false);
  const [parseError, setParseError] = useState('');
  const [showManual, setShowManual] = useState(isEdit);

  const { data: locationsRes } = useQuery({
    queryKey: ['locations'],
    queryFn: () => api.get<ApiResponse<Location[]>>('/locations').then(r => r.data),
  });

  function update(field: string, value: string) {
    setForm(prev => ({ ...prev, [field]: value }));
  }

  const handleGenbankFile = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setParsing(true);
    setParseError('');
    try {
      const content = await file.text();
      // Parse GenBank inline (no external dependency)
      const lines = content.split('\n');
      let gbName = '';
      let seq = '';
      let inOrigin = false;
      const features: ParsedFeature[] = [];

      // Parse LOCUS line for name
      const locusLine = lines.find(l => l.startsWith('LOCUS'));
      if (locusLine) {
        const parts = locusLine.trim().split(/\s+/);
        if (parts.length >= 2) gbName = parts[1];
      }

      // Parse FEATURES
      let inFeatures = false;
      let curType = '';
      let curLoc = '';
      const curQuals: Record<string, string> = {};

      function flushFeat() {
        if (!curType) return;
        const m = curLoc.match(/(complement\()?(\d+)\.\.(\d+)/);
        if (m) {
          const name = curQuals.label || curQuals.gene || curQuals.product || curType;
          features.push({ name, type: curType, start: parseInt(m[2], 10), end: parseInt(m[3], 10) });
        }
        curType = ''; curLoc = '';
        Object.keys(curQuals).forEach(k => delete curQuals[k]);
      }

      for (const line of lines) {
        if (line.startsWith('FEATURES')) { inFeatures = true; continue; }
        if (line.startsWith('ORIGIN')) { flushFeat(); inFeatures = false; inOrigin = true; continue; }
        if (line.startsWith('//')) { inOrigin = false; continue; }
        if (inFeatures && line.length > 5 && line[5] !== ' ' && line.substring(0, 5).trim() === '') {
          flushFeat();
          const fm = line.trim().match(/^(\S+)\s+(.*)/);
          if (fm) { curType = fm[1]; curLoc = fm[2]; }
        } else if (inFeatures && line.includes('/')) {
          const qm = line.trim().match(/^\/(\w+)="?([^"]*)"?$/);
          if (qm) curQuals[qm[1]] = qm[2];
        }
        if (inOrigin) {
          const sm = line.match(/^\s*\d+\s+([a-zA-Z\s]+)$/);
          if (sm) seq += sm[1].replace(/\s/g, '');
        }
      }

      if (!seq && !gbName) {
        setParseError('Could not parse GenBank file. Check the file format.');
        setParsing(false);
        return;
      }

      setGenbankContent(content);
      setGenbankFilename(file.name);
      setParsedFeatures(features);

      // Auto-fill form from parsed data
      setForm(prev => ({
        ...prev,
        name: prev.name || gbName || file.name.replace(/\.(gb|gbk|genbank)$/i, ''),
        size_bp: prev.size_bp || (seq.length > 0 ? String(seq.length) : ''),
        description: prev.description || '',
      }));

      // Try to extract resistance from features
      if (!form.resistance) {
        const resistanceFeature = features.find(
          (f: ParsedFeature) =>
            f.type === 'CDS' &&
            /resistance|kanr|ampr|cmr|hygr|puror|neor|zeor|blar|tetr/i.test(f.name)
        );
        if (resistanceFeature) {
          setForm(prev => ({
            ...prev,
            resistance: prev.resistance || resistanceFeature.name,
          }));
        }
      }

      setShowManual(true); // Show the form for review
    } catch {
      setParseError('Failed to parse GenBank file.');
    } finally {
      setParsing(false);
      e.target.value = '';
    }
  }, [form.resistance]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.name.trim()) { setError('Name is required'); return; }
    setSaving(true);
    setError('');
    try {
      const tags = form.tags.split(',').map(t => t.trim()).filter(Boolean);
      const payload: Record<string, unknown> = {
        name: form.name.trim(),
        description: form.description,
        backbone: form.backbone,
        resistance: form.resistance,
        insert_description: form.insert_description,
        size_bp: form.size_bp ? parseInt(form.size_bp) : null,
        location_id: form.location_id || null,
        tags,
      };
      if (!isEdit) {
        payload.creator = form.creator;
      }

      let savedPlasmid: Plasmid;
      if (isEdit) {
        const res = await api.patch<ApiResponse<Plasmid>>(`/plasmids/${plasmid.id}`, payload);
        savedPlasmid = res.data.data;
      } else {
        const res = await api.post<ApiResponse<Plasmid>>('/plasmids', payload);
        savedPlasmid = res.data.data;
      }

      // Upload GenBank file if we have one (create mode)
      if (!isEdit && genbankContent) {
        try {
          await api.post(`/plasmids/${savedPlasmid.id}/genbank`, genbankContent, {
            headers: { 'Content-Type': 'text/plain' },
          });
        } catch {
          // Plasmid was created but GenBank upload failed — not fatal
          console.warn('GenBank upload failed after plasmid creation');
        }
      }

      queryClient.invalidateQueries({ queryKey: ['plasmids'] });
      queryClient.invalidateQueries({ queryKey: ['plasmid', plasmid?.id] });
      onSuccess(savedPlasmid);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { errors?: { message: string }[] } } })
        ?.response?.data?.errors?.[0]?.message ?? 'Save failed';
      setError(msg);
    } finally {
      setSaving(false);
    }
  }

  const locations = locationsRes?.data ?? [];

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/40">
      <div className="w-full max-w-md bg-white shadow-xl overflow-y-auto">
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4">
          <h2 className="text-lg font-semibold text-gray-900">
            {isEdit ? 'Edit Plasmid' : 'Add Plasmid'}
          </h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none">&times;</button>
        </div>

        <div className="p-6 space-y-4">
          {error && (
            <div className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</div>
          )}

          {/* GenBank upload section (create mode only) */}
          {!isEdit && (
            <div className="rounded-lg border-2 border-dashed border-blue-300 bg-blue-50 p-5 text-center">
              <div className="mb-2">
                <svg className="mx-auto h-8 w-8 text-blue-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m6.75 12l-3-3m0 0l-3 3m3-3v6m-1.5-15H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z" />
                </svg>
              </div>
              <p className="text-sm font-medium text-blue-700 mb-1">
                Upload GenBank File
              </p>
              <p className="text-xs text-blue-500 mb-3">
                Upload a .gb file to auto-fill name, sequence, size, and features
              </p>
              <label className="inline-flex cursor-pointer items-center rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 transition-colors">
                {parsing ? 'Parsing...' : 'Choose .gb file'}
                <input
                  type="file"
                  accept=".gb,.gbk,.genbank"
                  className="hidden"
                  onChange={handleGenbankFile}
                  disabled={parsing}
                />
              </label>

              {genbankFilename && (
                <div className="mt-3 flex items-center justify-center gap-2 text-xs text-green-700">
                  <span>✓</span>
                  <span className="font-medium">{genbankFilename}</span>
                  <span className="text-green-500">
                    ({parsedFeatures.length} features parsed)
                  </span>
                </div>
              )}

              {parseError && (
                <p className="mt-2 text-xs text-red-600">{parseError}</p>
              )}

              {!showManual && !genbankContent && (
                <button
                  type="button"
                  onClick={() => setShowManual(true)}
                  className="mt-3 text-xs text-gray-500 hover:text-gray-700 underline"
                >
                  or fill in manually
                </button>
              )}
            </div>
          )}

          {/* Parsed features preview */}
          {!isEdit && parsedFeatures.length > 0 && (
            <div className="rounded-lg border border-gray-200 bg-gray-50 p-3">
              <p className="text-xs font-semibold text-gray-600 uppercase mb-2">
                Detected Features ({parsedFeatures.length})
              </p>
              <div className="max-h-28 overflow-y-auto space-y-1">
                {parsedFeatures.slice(0, 15).map((f, i) => (
                  <div key={i} className="flex items-center gap-2 text-xs">
                    <span className="inline-flex items-center rounded bg-gray-200 px-1.5 py-0.5 font-mono text-gray-600">
                      {f.type}
                    </span>
                    <span className="text-gray-700">{f.name}</span>
                    <span className="text-gray-400">
                      {f.start}..{f.end}
                    </span>
                  </div>
                ))}
                {parsedFeatures.length > 15 && (
                  <p className="text-xs text-gray-400">
                    +{parsedFeatures.length - 15} more
                  </p>
                )}
              </div>
            </div>
          )}

          {/* Manual form fields */}
          {showManual && (
            <form onSubmit={handleSubmit} className="space-y-4">
              {genbankContent && !isEdit && (
                <p className="text-xs text-green-600 font-medium">
                  ✓ Fields pre-filled from GenBank — review and save
                </p>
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
                  <label className="block text-sm font-medium text-gray-700 mb-1">Backbone</label>
                  <input
                    type="text"
                    value={form.backbone}
                    onChange={e => update('backbone', e.target.value)}
                    placeholder="e.g. pHR, pLKO"
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Resistance</label>
                  <input
                    type="text"
                    value={form.resistance}
                    onChange={e => update('resistance', e.target.value)}
                    placeholder="e.g. AmpR, KanR"
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Insert Description</label>
                <RichMarkdownEditor
                  value={form.insert_description}
                  onChange={(md) => update('insert_description', md)}
                  minHeight={100}
                  placeholder="Insert description… type [[ to link to a lab entity"
                />
              </div>

              {!isEdit && (
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Creator</label>
                  <input
                    type="text"
                    value={form.creator}
                    onChange={e => update('creator', e.target.value)}
                    className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                  />
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Size (bp)</label>
                <input
                  type="number"
                  value={form.size_bp}
                  onChange={e => update('size_bp', e.target.value)}
                  min={1}
                  className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Tags</label>
                <input
                  type="text"
                  value={form.tags}
                  onChange={e => update('tags', e.target.value)}
                  placeholder="comma-separated, e.g. CAR, scFv, lentiviral"
                  className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="inline-flex items-center gap-2 text-sm text-gray-700">
                  <input
                    type="checkbox"
                    checked={form.tags
                      .split(',')
                      .map(t => t.trim().toLowerCase())
                      .includes('verification')}
                    onChange={(e) => {
                      const existing = form.tags
                        .split(',')
                        .map(t => t.trim())
                        .filter(Boolean);
                      const without = existing.filter(t => t.toLowerCase() !== 'verification');
                      const next = e.target.checked ? [...without, 'verification'] : without;
                      update('tags', next.join(', '));
                    }}
                    className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                  />
                  This is a verification run (hidden from registry by default)
                </label>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Location</label>
                <select
                  value={form.location_id}
                  onChange={e => update('location_id', e.target.value)}
                  className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                >
                  <option value="">-- none --</option>
                  {locations.map(loc => (
                    <option key={loc.id} value={loc.id}>
                      {loc.name} ({loc.location_type}){loc.temperature ? ` - ${loc.temperature}` : ''}
                    </option>
                  ))}
                </select>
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
                  {saving ? 'Saving...' : isEdit ? 'Save Changes' : genbankContent ? 'Create from GenBank' : 'Create Plasmid'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
