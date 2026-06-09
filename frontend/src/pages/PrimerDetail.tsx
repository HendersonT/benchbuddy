import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Primer, Plasmid } from '../api/client';
import PrimerForm from '../components/plasmids/PrimerForm';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';

export default function PrimerDetail() {
  const { id } = useParams<{ id: string }>();
  const primerId = id!;
  const queryClient = useQueryClient();
  const [showEdit, setShowEdit] = useState(false);

  const primerQuery = useQuery({
    queryKey: ['primer', primerId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Primer>>(`/primers/${primerId}`);
      return res.data;
    },
  });

  const primer = primerQuery.data?.data;

  const plasmidQuery = useQuery({
    queryKey: ['plasmid', primer?.plasmid_id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Plasmid>>(`/plasmids/${primer!.plasmid_id}`);
      return res.data;
    },
    enabled: !!primer?.plasmid_id,
  });
  const plasmid = plasmidQuery.data?.data;

  if (primerQuery.isLoading) {
    return (
      <div className="space-y-6 p-6 animate-pulse">
        <div className="h-4 w-24 rounded bg-gray-200" />
        <div className="h-8 w-48 rounded bg-gray-200" />
      </div>
    );
  }

  if (primerQuery.error || !primer) {
    return (
      <div className="p-6 space-y-4">
        <Link to="/primers" className="text-sm font-medium text-blue-600 hover:text-blue-800">
          &larr; Back to Primers
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">Unable to load primer.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6 max-w-3xl">
      <Link to="/primers" className="text-sm font-medium text-blue-600 hover:text-blue-800">
        &larr; Back to Primers
      </Link>

      {/* Header card */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-start justify-between">
          <div>
            {primer.direction && (
              <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium mr-2 ${
                primer.direction === 'forward'
                  ? 'bg-blue-100 text-blue-800'
                  : 'bg-orange-100 text-orange-800'
              }`}>
                {primer.direction}
              </span>
            )}
            {primer.purpose && (
              <span className="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs text-gray-600">
                {primer.purpose}
              </span>
            )}
            <h1 className="mt-2 text-2xl font-bold text-gray-900">{primer.name}</h1>
            {primer.description && (
              <div className="mt-1 text-sm text-gray-700">
                <MarkdownView value={primer.description} />
              </div>
            )}
          </div>
          <button
            onClick={() => setShowEdit(true)}
            className="rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50 shrink-0 ml-4"
          >
            Edit
          </button>
        </div>

        {/* Sequence */}
        <div className="mt-4 border-t border-gray-100 pt-4">
          <p className="text-xs font-medium text-gray-500 mb-1">Sequence</p>
          {primer.sequence ? (
            <p className="font-mono text-sm text-gray-800 break-all bg-gray-50 rounded p-3 select-all">
              {primer.sequence}
            </p>
          ) : (
            <p className="text-sm text-gray-400 italic">No sequence recorded</p>
          )}
          {primer.sequence && (
            <p className="mt-1 text-xs text-gray-400">{primer.sequence.length} bp</p>
          )}
        </div>

        {/* Metadata grid */}
        <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-3">
          <div>
            <p className="text-xs font-medium text-gray-500">Melting Temp</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {primer.melting_temp != null ? `${primer.melting_temp.toFixed(1)} °C` : '\u2014'}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Direction</p>
            <p className="mt-0.5 text-sm text-gray-900 capitalize">
              {primer.direction ?? '\u2014'}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Purpose</p>
            <p className="mt-0.5 text-sm text-gray-900">{primer.purpose || '\u2014'}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Associated Plasmid</p>
            <p className="mt-0.5 text-sm">
              {primer.plasmid_id ? (
                plasmid ? (
                  <Link
                    to={`/plasmids/${primer.plasmid_id}`}
                    className="text-blue-600 hover:text-blue-800"
                  >
                    {plasmid.name}
                  </Link>
                ) : (
                  <span className="text-gray-400">Loading...</span>
                )
              ) : (
                <span className="text-gray-400">{'\u2014'}</span>
              )}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Added</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {new Date(primer.created_at).toLocaleDateString('en-US', {
                month: 'short', day: 'numeric', year: 'numeric'
              })}
            </p>
          </div>
        </div>
      </div>

      <BacklinksPanel type="primer" id={primerId} />

      {/* Edit drawer */}
      {showEdit && (
        <PrimerForm
          primer={primer}
          onClose={() => setShowEdit(false)}
          onSuccess={() => {
            setShowEdit(false);
            queryClient.invalidateQueries({ queryKey: ['primer', primerId] });
          }}
        />
      )}
    </div>
  );
}
