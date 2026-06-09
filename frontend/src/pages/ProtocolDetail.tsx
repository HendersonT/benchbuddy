import { useState } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type {
  ApiResponse,
  ProtocolDetail as ProtocolDetailType,
  ProtocolVersion,
} from '../api/client';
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

export default function ProtocolDetail() {
  const { id } = useParams<{ id: string }>();
  const protocolId = id!;
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [showVersions, setShowVersions] = useState(false);

  const detailQuery = useQuery({
    queryKey: ['protocol', protocolId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ProtocolDetailType>>(
        `/protocols/${protocolId}`,
      );
      return res.data;
    },
  });

  const versionsQuery = useQuery({
    queryKey: ['protocol-versions', protocolId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ProtocolVersion[]>>(
        `/protocols/${protocolId}/versions`,
      );
      return res.data;
    },
    enabled: showVersions,
  });

  const archiveMutation = useMutation({
    mutationFn: async () => {
      await api.delete(`/protocols/${protocolId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['protocol', protocolId] });
    },
  });

  const detail = detailQuery.data?.data;
  const versions = versionsQuery.data?.data ?? [];

  if (detailQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-6 w-32 rounded bg-gray-200" />
          <div className="h-8 w-64 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  if (detailQuery.error || !detail) {
    return (
      <div className="space-y-4">
        <Link
          to="/protocols"
          className="text-sm font-medium text-blue-600 hover:text-blue-800"
        >
          &larr; Back to Protocols
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load protocol details.
          </p>
        </div>
      </div>
    );
  }

  const { protocol, version, steps } = detail;

  return (
    <div className="space-y-6">
      <Link
        to="/protocols"
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back to Protocols
      </Link>

      {/* Header */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center rounded-full bg-purple-100 px-2.5 py-0.5 text-xs font-medium text-purple-800">
                {protocol.category.replace('_', ' ')}
              </span>
              <span className="text-xs text-gray-400">
                v{version.version}
              </span>
              {protocol.is_archived && (
                <span className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-500">
                  archived
                </span>
              )}
            </div>
            <h1 className="mt-2 text-2xl font-bold text-gray-900">
              {protocol.name}
            </h1>
            {protocol.description && (
              <div className="mt-1 text-sm text-gray-700">
                <MarkdownView value={protocol.description} />
              </div>
            )}
          </div>
          <div className="flex shrink-0 gap-2">
            <button
              onClick={() =>
                navigate(`/protocols/${protocolId}/edit`)
              }
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Edit
            </button>
            {!protocol.is_archived && (
              <button
                onClick={() => archiveMutation.mutate()}
                disabled={archiveMutation.isPending}
                className="rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
              >
                Archive
              </button>
            )}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-4 border-t border-gray-100 pt-4 sm:grid-cols-4">
          <div>
            <p className="text-xs font-medium text-gray-500">Author</p>
            <p className="mt-0.5 text-sm text-gray-900">{protocol.author}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Version</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {version.version}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Created</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(protocol.created_at)}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Changelog</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {version.changelog || '--'}
            </p>
          </div>
        </div>
      </div>

      {/* Steps */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">Steps</h2>
        {steps.length === 0 ? (
          <div className="rounded-lg border border-gray-200 bg-white p-8 text-center text-sm text-gray-400 shadow-sm">
            No steps defined for this protocol.
          </div>
        ) : (
          <div className="space-y-3">
            {steps
              .sort((a, b) => a.step_order - b.step_order)
              .map((step) => (
                <div
                  key={step.id}
                  className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm"
                >
                  <div className="flex items-start gap-3">
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-blue-100 text-xs font-bold text-blue-700">
                      {step.step_order}
                    </span>
                    <div className="min-w-0 flex-1">
                      <h3 className="text-sm font-semibold text-gray-900">
                        {step.title}
                      </h3>
                      {step.description && (
                        <div className="mt-1 text-sm text-gray-700">
                          <MarkdownView value={step.description} />
                        </div>
                      )}
                      <div className="mt-2 flex flex-wrap gap-3 text-xs text-gray-400">
                        {step.duration_minutes != null && (
                          <span>{step.duration_minutes} min</span>
                        )}
                        {step.expected_equipment.length > 0 && (
                          <span>
                            Equipment: {step.expected_equipment.join(', ')}
                          </span>
                        )}
                      </div>
                      {step.warnings && (
                        <div className="mt-2 rounded bg-amber-50 px-2 py-1 text-xs font-medium text-amber-700">
                          <MarkdownView value={step.warnings} />
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
          </div>
        )}
      </div>

      {/* Version History */}
      <div>
        <button
          onClick={() => setShowVersions(!showVersions)}
          className="mb-3 text-sm font-medium text-blue-600 hover:text-blue-800"
        >
          {showVersions ? 'Hide' : 'Show'} Version History
        </button>
        {showVersions && (
          <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
            {versionsQuery.isLoading ? (
              <div className="p-4 text-center text-sm text-gray-400">
                Loading...
              </div>
            ) : versions.length === 0 ? (
              <div className="p-4 text-center text-sm text-gray-400">
                No versions found.
              </div>
            ) : (
              <div className="divide-y divide-gray-100">
                {versions.map((v) => (
                  <div
                    key={v.id}
                    className="flex items-center justify-between px-4 py-3 hover:bg-gray-50"
                  >
                    <div>
                      <span className="text-sm font-medium text-gray-900">
                        Version {v.version}
                      </span>
                      <span className="ml-2 text-sm text-gray-500">
                        {v.changelog || 'No changelog'}
                      </span>
                    </div>
                    <div className="text-xs text-gray-400">
                      {v.created_by} &middot; {formatDate(v.created_at)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <LinkedTasksPanel entityType="protocol" entityId={protocolId} />

      <BacklinksPanel type="protocol" id={protocolId} />
    </div>
  );
}
