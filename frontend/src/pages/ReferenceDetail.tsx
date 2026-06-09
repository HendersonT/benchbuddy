import { useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Reference, Collection } from '../api/client';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';
import LinkedTasksPanel from '../components/tasks/embed/LinkedTasksPanel';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const TYPE_BADGE_COLORS: Record<string, string> = {
  paper: 'bg-blue-100 text-blue-700',
  grant: 'bg-green-100 text-green-700',
  thesis: 'bg-purple-100 text-purple-700',
  protocol_ref: 'bg-amber-100 text-amber-700',
  other: 'bg-gray-100 text-gray-600',
};

// ---------------------------------------------------------------------------
// Add to Collection modal
// ---------------------------------------------------------------------------

function AddToCollectionModal({
  referenceId,
  currentCollectionIds,
  onClose,
}: {
  referenceId: string;
  currentCollectionIds: string[];
  onClose: () => void;
}) {
  const queryClient = useQueryClient();

  const collectionsQuery = useQuery({
    queryKey: ['collections'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Collection[]>>('/collections');
      return res.data;
    },
  });

  const addMutation = useMutation({
    mutationFn: async (collectionId: string) => {
      await api.post(`/collections/${collectionId}/references`, {
        reference_id: referenceId,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reference-collections', referenceId] });
      onClose();
    },
  });

  const collections = collectionsQuery.data?.data ?? [];
  const available = collections.filter((c) => !currentCollectionIds.includes(c.id));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30">
      <div className="w-full max-w-md rounded-lg border border-gray-200 bg-white p-6 shadow-lg">
        <h3 className="mb-4 text-lg font-semibold text-gray-900">Add to Collection</h3>
        {collectionsQuery.isLoading ? (
          <p className="text-sm text-gray-400">Loading collections...</p>
        ) : available.length === 0 ? (
          <p className="text-sm text-gray-500">
            {collections.length === 0
              ? 'No collections exist yet. Create one first.'
              : 'This reference is already in all collections.'}
          </p>
        ) : (
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {available.map((col) => (
              <button
                key={col.id}
                onClick={() => addMutation.mutate(col.id)}
                disabled={addMutation.isPending}
                className="w-full rounded-lg border border-gray-200 px-4 py-3 text-left text-sm hover:bg-gray-50 transition-colors disabled:opacity-50"
              >
                <span className="font-medium text-gray-900">{col.name}</span>
                {col.description && (
                  <span className="ml-2 text-gray-500">{col.description}</span>
                )}
              </button>
            ))}
          </div>
        )}
        {addMutation.error && (
          <p className="mt-2 text-sm text-red-600">Failed to add to collection.</p>
        )}
        <div className="mt-4 flex justify-end">
          <button
            onClick={onClose}
            className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// ReferenceDetail page
// ---------------------------------------------------------------------------

export default function ReferenceDetail() {
  const { id } = useParams<{ id: string }>();
  const referenceId = id!;
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [showCollectionModal, setShowCollectionModal] = useState(false);

  // Fetch reference
  const refQuery = useQuery({
    queryKey: ['reference', referenceId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Reference>>(`/references/${referenceId}`);
      return res.data;
    },
  });

  // Fetch collections this reference belongs to
  // We'll get all collections and filter by checking each — or use a dedicated endpoint if available
  const collectionsQuery = useQuery({
    queryKey: ['reference-collections', referenceId],
    queryFn: async () => {
      // The API supports filtering references by collection_id but not the reverse directly.
      // We fetch all collections and then check which contain this reference.
      const res = await api.get<ApiResponse<Collection[]>>('/collections');
      const allCollections = res.data.data;
      const memberCollections: Collection[] = [];
      for (const col of allCollections) {
        try {
          const detailRes = await api.get<ApiResponse<{ references: Reference[] }>>(
            `/collections/${col.id}`,
          );
          const refs = detailRes.data.data.references ?? [];
          if (refs.some((r) => r.id === referenceId)) {
            memberCollections.push(col);
          }
        } catch {
          // skip errors on individual collections
        }
      }
      return memberCollections;
    },
  });

  // Archive mutation
  const archiveMutation = useMutation({
    mutationFn: async () => {
      await api.delete(`/references/${referenceId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['references'] });
      navigate('/references');
    },
  });

  // Remove from collection mutation
  const removeFromCollectionMutation = useMutation({
    mutationFn: async (collectionId: string) => {
      await api.delete(`/collections/${collectionId}/references/${referenceId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reference-collections', referenceId] });
    },
  });

  const ref = refQuery.data?.data;
  const memberCollections = collectionsQuery.data ?? [];

  // Loading state
  if (refQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-4 w-32 rounded bg-gray-200" />
          <div className="h-8 w-96 rounded bg-gray-200" />
          <div className="h-4 w-64 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  // Error state
  if (refQuery.error || !ref) {
    return (
      <div className="space-y-4">
        <Link to="/references" className="text-sm font-medium text-blue-600 hover:text-blue-800">
          &larr; Back to References
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load reference. It may not exist or the API may be unavailable.
          </p>
        </div>
      </div>
    );
  }

  const typeColors = TYPE_BADGE_COLORS[ref.reference_type] ?? TYPE_BADGE_COLORS.other;
  const typeLabel = ref.reference_type === 'protocol_ref' ? 'protocol' : ref.reference_type;

  return (
    <div className="space-y-6">
      {/* Back link */}
      <Link to="/references" className="text-sm font-medium text-blue-600 hover:text-blue-800">
        &larr; Back to References
      </Link>

      {/* Header card */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${typeColors}`}>
                {typeLabel}
              </span>
              {ref.is_archived && (
                <span className="inline-flex items-center rounded-full bg-gray-100 px-3 py-1 text-sm font-medium text-gray-600">
                  Archived
                </span>
              )}
            </div>
            <h1 className="mt-2 text-2xl font-bold text-gray-900">{ref.title}</h1>
            {ref.authors && (
              <p className="mt-1 text-sm text-gray-600">{ref.authors}</p>
            )}
          </div>
          <div className="flex shrink-0 gap-2">
            <Link
              to={`/references/${referenceId}/edit`}
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Edit
            </Link>
            <button
              onClick={() => {
                if (confirm('Archive this reference?')) {
                  archiveMutation.mutate();
                }
              }}
              disabled={archiveMutation.isPending}
              className="rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
            >
              {archiveMutation.isPending ? 'Archiving...' : 'Delete'}
            </button>
          </div>
        </div>

        {/* Key info grid */}
        <div className="mt-4 grid grid-cols-2 gap-4 border-t border-gray-100 pt-4 sm:grid-cols-4">
          {ref.year && (
            <div>
              <p className="text-xs font-medium text-gray-500">Year</p>
              <p className="mt-0.5 text-sm text-gray-900">{ref.year}</p>
            </div>
          )}
          {ref.journal && (
            <div>
              <p className="text-xs font-medium text-gray-500">Journal</p>
              <p className="mt-0.5 text-sm text-gray-900">{ref.journal}</p>
            </div>
          )}
          {ref.doi && (
            <div>
              <p className="text-xs font-medium text-gray-500">DOI</p>
              <a
                href={`https://doi.org/${ref.doi}`}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-0.5 block text-sm text-blue-600 hover:underline"
              >
                {ref.doi}
              </a>
            </div>
          )}
          {ref.pubmed_id && (
            <div>
              <p className="text-xs font-medium text-gray-500">PubMed</p>
              <a
                href={`https://pubmed.ncbi.nlm.nih.gov/${ref.pubmed_id}`}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-0.5 block text-sm text-blue-600 hover:underline"
              >
                {ref.pubmed_id}
              </a>
            </div>
          )}
          {ref.url && (
            <div>
              <p className="text-xs font-medium text-gray-500">URL</p>
              <a
                href={ref.url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-0.5 block text-sm text-blue-600 hover:underline truncate"
              >
                {ref.url}
              </a>
            </div>
          )}
        </div>

        {/* Tags */}
        {ref.tags.length > 0 && (
          <div className="mt-4 border-t border-gray-100 pt-4">
            <p className="text-xs font-medium text-gray-500 mb-2">Tags</p>
            <div className="flex flex-wrap gap-1.5">
              {ref.tags.map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Abstract */}
      {ref.abstract && (
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="mb-3 text-lg font-semibold text-gray-900">Abstract</h2>
          <div className="text-sm leading-relaxed text-gray-700">
            <MarkdownView value={ref.abstract} />
          </div>
        </div>
      )}

      {/* Notes */}
      {ref.notes && (
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="mb-3 text-lg font-semibold text-gray-900">Notes</h2>
          <div className="text-sm leading-relaxed text-gray-700">
            <MarkdownView value={ref.notes} />
          </div>
        </div>
      )}

      <LinkedTasksPanel entityType="reference" entityId={referenceId} />

      <BacklinksPanel type="reference" id={referenceId} />

      {/* Collections */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-semibold text-gray-900">Collections</h2>
          <button
            onClick={() => setShowCollectionModal(true)}
            className="rounded-lg border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            + Add to Collection
          </button>
        </div>
        {collectionsQuery.isLoading ? (
          <p className="text-sm text-gray-400">Loading...</p>
        ) : memberCollections.length === 0 ? (
          <p className="text-sm text-gray-400">Not in any collections.</p>
        ) : (
          <div className="space-y-2">
            {memberCollections.map((col) => (
              <div
                key={col.id}
                className="flex items-center justify-between rounded-lg border border-gray-100 px-4 py-2"
              >
                <Link
                  to={`/collections/${col.id}`}
                  className="text-sm font-medium text-blue-600 hover:underline"
                >
                  {col.name}
                </Link>
                <button
                  onClick={() => removeFromCollectionMutation.mutate(col.id)}
                  disabled={removeFromCollectionMutation.isPending}
                  className="text-xs text-red-500 hover:text-red-700 disabled:opacity-50"
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Collection modal */}
      {showCollectionModal && (
        <AddToCollectionModal
          referenceId={referenceId}
          currentCollectionIds={memberCollections.map((c) => c.id)}
          onClose={() => setShowCollectionModal(false)}
        />
      )}
    </div>
  );
}
