import { useState } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Plasmid, Primer } from '../api/client';
import PlasmidMapViewer from '../components/plasmids/PlasmidMapViewer';
import PlasmidForm from '../components/plasmids/PlasmidForm';
import PrimerForm from '../components/plasmids/PrimerForm';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';
import LinkedTasksPanel from '../components/tasks/embed/LinkedTasksPanel';

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function PlasmidDetail() {
  const { id } = useParams<{ id: string }>();
  const plasmidId = id!;
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [showEdit, setShowEdit] = useState(false);
  const [showAddPrimer, setShowAddPrimer] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');

  const plasmidQuery = useQuery({
    queryKey: ['plasmid', plasmidId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Plasmid>>(
        `/plasmids/${plasmidId}`,
      );
      return res.data;
    },
  });

  const primersQuery = useQuery({
    queryKey: ['plasmid-primers', plasmidId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Primer[]>>(
        `/plasmids/${plasmidId}/primers`,
      );
      return res.data;
    },
  });

  const plasmid = plasmidQuery.data?.data;
  const primers = primersQuery.data?.data ?? [];

  async function handleArchive() {
    if (!confirm(`Archive ${plasmid?.name}? It will be hidden from the registry but not deleted.`)) return;
    try {
      await api.delete(`/plasmids/${plasmidId}`);
      queryClient.invalidateQueries({ queryKey: ['plasmids'] });
      navigate('/plasmids');
    } catch {
      alert('Archive failed — please try again.');
    }
  }

  async function handleGenBankUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadError('');
    try {
      const content = await file.text();
      await api.post(`/plasmids/${plasmidId}/genbank`, content, {
        headers: { 'Content-Type': 'text/plain' },
      });
      queryClient.invalidateQueries({ queryKey: ['plasmid', plasmidId] });
      queryClient.invalidateQueries({ queryKey: ['plasmid-genbank', plasmidId] });
    } catch {
      setUploadError('Upload failed. Make sure this is a valid GenBank file.');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  }

  async function handleGenBankDownload() {
    try {
      const res = await api.get(`/plasmids/${plasmidId}/genbank`, {
        responseType: 'blob',
      });
      const blob = new Blob([res.data], { type: 'text/plain' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${plasmid?.name ?? plasmidId}.gb`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch {
      alert('Download failed.');
    }
  }

  if (plasmidQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-6 w-32 rounded bg-gray-200" />
          <div className="h-8 w-64 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  if (plasmidQuery.error || !plasmid) {
    return (
      <div className="space-y-4">
        <Link
          to="/plasmids"
          className="text-sm font-medium text-blue-600 hover:text-blue-800"
        >
          &larr; Back to Plasmids
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load plasmid details.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link
        to="/plasmids"
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back to Plasmids
      </Link>

      {/* Header */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-start justify-between">
          <div>
            <div className="flex items-center gap-2">
              {plasmid.resistance && (
                <span className="inline-flex items-center rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-medium text-green-800">
                  {plasmid.resistance}
                </span>
              )}
              {plasmid.is_archived && (
                <span className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-500">
                  archived
                </span>
              )}
              {plasmid.tags.map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600"
                >
                  {tag}
                </span>
              ))}
            </div>
            <h1 className="mt-2 text-2xl font-bold text-gray-900">
              {plasmid.name}
            </h1>
            {plasmid.description && (
              <div className="mt-1 text-sm text-gray-700">
                <MarkdownView value={plasmid.description} />
              </div>
            )}
          </div>
          <div className="flex gap-2 shrink-0 ml-4">
            <button
              onClick={() => setShowEdit(true)}
              className="rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Edit
            </button>
            {!plasmid.is_archived && (
              <button
                onClick={handleArchive}
                className="rounded-lg border border-red-200 bg-white px-3 py-1.5 text-sm font-medium text-red-600 hover:bg-red-50"
              >
                Archive
              </button>
            )}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-4 border-t border-gray-100 pt-4 sm:grid-cols-4">
          <div>
            <p className="text-xs font-medium text-gray-500">Backbone</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {plasmid.backbone || '--'}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Size</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {plasmid.size_bp ? `${plasmid.size_bp.toLocaleString()} bp` : '--'}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Creator</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {plasmid.creator || '--'}
            </p>
          </div>
          <div className="sm:col-span-4">
            <p className="text-xs font-medium text-gray-500">Insert</p>
            {plasmid.insert_description ? (
              <div className="mt-0.5 text-sm text-gray-900">
                <MarkdownView value={plasmid.insert_description} />
              </div>
            ) : (
              <p className="mt-0.5 text-sm text-gray-900">--</p>
            )}
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Created</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(plasmid.created_at)}
            </p>
          </div>
        </div>
      </div>

      {/* GenBank section */}
      <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-gray-700">GenBank File</h2>
          <div className="flex gap-2">
            {plasmid.genbank_filename && (
              <button
                onClick={handleGenBankDownload}
                className="text-xs font-medium text-blue-600 hover:text-blue-800"
              >
                Download
              </button>
            )}
            <label className="cursor-pointer text-xs font-medium text-blue-600 hover:text-blue-800">
              {plasmid.genbank_filename ? 'Replace' : 'Upload GenBank'}
              <input
                type="file"
                accept=".gb,.gbk,.genbank"
                className="hidden"
                onChange={handleGenBankUpload}
              />
            </label>
          </div>
        </div>
        <p className="mt-1 text-xs text-gray-400">
          {plasmid.genbank_filename ? (
            <span className="text-green-600">{plasmid.genbank_filename}</span>
          ) : (
            'No GenBank file uploaded. Upload a .gb file to enable the plasmid map viewer.'
          )}
        </p>
        {uploadError && (
          <p className="mt-1 text-xs text-red-600">{uploadError}</p>
        )}
        {uploading && (
          <p className="mt-1 text-xs text-gray-400">Uploading...</p>
        )}
      </div>

      {/* Plasmid Map */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">
          Plasmid Map
        </h2>
        <PlasmidMapViewer
          plasmidId={plasmidId}
          hasGenBank={!!plasmid.genbank_filename}
        />
      </div>

      {/* Primers */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-semibold text-gray-900">
            Primers ({primers.length})
          </h2>
          <button
            onClick={() => setShowAddPrimer(true)}
            className="rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            + Add Primer
          </button>
        </div>
        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
          {primersQuery.isLoading ? (
            <div className="p-4 text-center text-sm text-gray-400">
              Loading...
            </div>
          ) : primers.length === 0 ? (
            <div className="p-8 text-center text-sm text-gray-400">
              No primers linked to this plasmid.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                      Name
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                      Sequence
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                      Tm
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                      Direction
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                      Purpose
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {primers.map((primer) => (
                    <tr
                      key={primer.id}
                      className="hover:bg-gray-50 cursor-pointer"
                      onClick={() => navigate(`/primers/${primer.id}`)}
                    >
                      <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-blue-600 hover:text-blue-800">
                        {primer.name}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-gray-500">
                        <span className="max-w-xs truncate block">
                          {primer.sequence || '--'}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                        {primer.melting_temp != null
                          ? `${primer.melting_temp.toFixed(1)} C`
                          : '--'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                        {primer.direction ?? '--'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                        {primer.purpose || '--'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <LinkedTasksPanel entityType="plasmid" entityId={plasmidId} />

      <BacklinksPanel type="plasmid" id={plasmidId} />

      {/* Edit drawer */}
      {showEdit && plasmid && (
        <PlasmidForm
          plasmid={plasmid}
          onClose={() => setShowEdit(false)}
          onSuccess={() => {
            setShowEdit(false);
            queryClient.invalidateQueries({ queryKey: ['plasmid', plasmidId] });
          }}
        />
      )}

      {/* Add Primer drawer */}
      {showAddPrimer && (
        <PrimerForm
          defaultPlasmidId={plasmidId}
          onClose={() => setShowAddPrimer(false)}
          onSuccess={() => {
            setShowAddPrimer(false);
            queryClient.invalidateQueries({ queryKey: ['plasmid-primers', plasmidId] });
          }}
        />
      )}
    </div>
  );
}
