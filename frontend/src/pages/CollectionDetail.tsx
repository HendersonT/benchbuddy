import { useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Reference, Collection, CollectionUpdate } from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';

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
// Add Reference Modal
// ---------------------------------------------------------------------------

function AddReferenceModal({
  collectionId,
  existingRefIds,
  onClose,
}: {
  collectionId: string;
  existingRefIds: string[];
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');

  const searchQuery = useQuery({
    queryKey: ['references-search-for-collection', search],
    queryFn: async () => {
      const params: Record<string, string> = { limit: '20' };
      if (search) params.search = search;
      const res = await api.get<ApiResponse<Reference[]>>('/references', { params });
      return res.data;
    },
    enabled: search.length > 0,
  });

  const addMutation = useMutation({
    mutationFn: async (referenceId: string) => {
      await api.post(`/collections/${collectionId}/references`, {
        reference_id: referenceId,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['collection-detail', collectionId] });
      onClose();
    },
  });

  const results = searchQuery.data?.data ?? [];
  const available = results.filter((r) => !existingRefIds.includes(r.id));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30">
      <div className="w-full max-w-lg rounded-lg border border-gray-200 bg-white p-6 shadow-lg">
        <h3 className="mb-4 text-lg font-semibold text-gray-900">Add Reference</h3>
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          placeholder="Search references by title, author..."
          autoFocus
        />
        <div className="mt-3 max-h-60 overflow-y-auto space-y-1">
          {search.length === 0 ? (
            <p className="text-sm text-gray-400 py-4 text-center">Type to search references</p>
          ) : searchQuery.isLoading ? (
            <p className="text-sm text-gray-400 py-4 text-center">Searching...</p>
          ) : available.length === 0 ? (
            <p className="text-sm text-gray-400 py-4 text-center">
              {results.length === 0 ? 'No references found.' : 'All matching references are already in this collection.'}
            </p>
          ) : (
            available.map((ref) => (
              <button
                key={ref.id}
                onClick={() => addMutation.mutate(ref.id)}
                disabled={addMutation.isPending}
                className="w-full rounded-lg border border-gray-200 px-4 py-3 text-left text-sm hover:bg-gray-50 transition-colors disabled:opacity-50"
              >
                <span className="font-medium text-gray-900">{ref.title}</span>
                {ref.authors && (
                  <span className="block text-xs text-gray-500 mt-0.5">
                    {ref.authors} {ref.year ? `(${ref.year})` : ''}
                  </span>
                )}
              </button>
            ))
          )}
        </div>
        {addMutation.error && (
          <p className="mt-2 text-sm text-red-600">Failed to add reference.</p>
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
// Edit Collection inline form
// ---------------------------------------------------------------------------

function EditCollectionForm({
  collection,
  onClose,
}: {
  collection: Collection;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(collection.name);
  const [description, setDescription] = useState(collection.description);

  const updateMutation = useMutation({
    mutationFn: async (body: CollectionUpdate) => {
      const res = await api.patch<ApiResponse<Collection>>(
        `/collections/${collection.id}`,
        body,
      );
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['collection-detail', collection.id] });
      queryClient.invalidateQueries({ queryKey: ['collections'] });
      onClose();
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    updateMutation.mutate({ name: name.trim(), description: description.trim() });
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-lg border border-blue-200 bg-blue-50 p-4 space-y-3">
      <div>
        <label className="mb-1 block text-xs font-medium text-gray-700">Name</label>
        <input
          type="text"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        />
      </div>
      <div>
        <label className="mb-1 block text-xs font-medium text-gray-700">Description</label>
        <RichMarkdownEditor
          value={description}
          onChange={setDescription}
          minHeight={100}
          placeholder="Description… type [[ to link to a lab entity"
        />
      </div>
      {updateMutation.error && <p className="text-sm text-red-600">Failed to update.</p>}
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={updateMutation.isPending}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {updateMutation.isPending ? 'Saving...' : 'Save'}
        </button>
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          Cancel
        </button>
      </div>
    </form>
  );
}

// ---------------------------------------------------------------------------
// CollectionDetail page
// ---------------------------------------------------------------------------

export default function CollectionDetail() {
  const { id } = useParams<{ id: string }>();
  const collectionId = id!;
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [showAddRefModal, setShowAddRefModal] = useState(false);
  const [showEditForm, setShowEditForm] = useState(false);

  // Fetch collection detail + references
  const detailQuery = useQuery({
    queryKey: ['collection-detail', collectionId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<{ collection: Collection; references: Reference[] }>>(
        `/collections/${collectionId}`,
      );
      return res.data;
    },
  });

  // Archive mutation
  const archiveMutation = useMutation({
    mutationFn: async () => {
      await api.delete(`/collections/${collectionId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['collections'] });
      navigate('/collections');
    },
  });

  // Remove reference from collection
  const removeRefMutation = useMutation({
    mutationFn: async (referenceId: string) => {
      await api.delete(`/collections/${collectionId}/references/${referenceId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['collection-detail', collectionId] });
    },
  });

  const collection = detailQuery.data?.data?.collection;
  const references = detailQuery.data?.data?.references ?? [];

  // Loading
  if (detailQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-4 w-32 rounded bg-gray-200" />
          <div className="h-8 w-64 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  // Error
  if (detailQuery.error || !collection) {
    return (
      <div className="space-y-4">
        <Link to="/collections" className="text-sm font-medium text-blue-600 hover:text-blue-800">
          &larr; Back to Collections
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load collection.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Back link */}
      <Link to="/collections" className="text-sm font-medium text-blue-600 hover:text-blue-800">
        &larr; Back to Collections
      </Link>

      {/* Header */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{collection.name}</h1>
            {collection.description && (
              <div className="mt-1 text-sm text-gray-500">
                <MarkdownView value={collection.description} />
              </div>
            )}
          </div>
          <div className="flex shrink-0 gap-2">
            <button
              onClick={() => setShowEditForm(!showEditForm)}
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Edit
            </button>
            <button
              onClick={() => {
                if (confirm('Archive this collection?')) {
                  archiveMutation.mutate();
                }
              }}
              disabled={archiveMutation.isPending}
              className="rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
            >
              Delete
            </button>
          </div>
        </div>
      </div>

      {/* Edit form */}
      {showEditForm && (
        <EditCollectionForm collection={collection} onClose={() => setShowEditForm(false)} />
      )}

      <BacklinksPanel type="collection" id={collectionId} />

      {/* References in collection */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-semibold text-gray-900">
            References ({references.length})
          </h2>
          <button
            onClick={() => setShowAddRefModal(true)}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            Add Reference
          </button>
        </div>

        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
          {references.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <p className="text-sm text-gray-500">No references in this collection.</p>
              <p className="mt-1 text-xs text-gray-400">
                Add references to organize them here.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Title</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Authors</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Year</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Type</th>
                    <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {references.map((ref) => {
                    const typeColors = TYPE_BADGE_COLORS[ref.reference_type] ?? TYPE_BADGE_COLORS.other;
                    const typeLabel = ref.reference_type === 'protocol_ref' ? 'protocol' : ref.reference_type;
                    return (
                      <tr key={ref.id} className="hover:bg-gray-50">
                        <td className="px-4 py-3 text-sm font-medium">
                          <Link
                            to={`/references/${ref.id}`}
                            className="text-blue-600 hover:underline"
                          >
                            <span className="line-clamp-1">{ref.title}</span>
                          </Link>
                        </td>
                        <td className="px-4 py-3 text-sm text-gray-500 max-w-[200px]">
                          <span className="line-clamp-1">{ref.authors || '--'}</span>
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                          {ref.year ?? '--'}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-sm">
                          <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${typeColors}`}>
                            {typeLabel}
                          </span>
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-sm">
                          <button
                            onClick={() => removeRefMutation.mutate(ref.id)}
                            disabled={removeRefMutation.isPending}
                            className="text-red-500 hover:text-red-700 text-xs disabled:opacity-50"
                          >
                            Remove
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Add reference modal */}
      {showAddRefModal && (
        <AddReferenceModal
          collectionId={collectionId}
          existingRefIds={references.map((r) => r.id)}
          onClose={() => setShowAddRefModal(false)}
        />
      )}
    </div>
  );
}
