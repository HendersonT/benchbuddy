import { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Reference, ReferenceCreate, ReferenceUpdate } from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const REFERENCE_TYPES = [
  { value: 'paper', label: 'Paper' },
  { value: 'grant', label: 'Grant' },
  { value: 'thesis', label: 'Thesis' },
  { value: 'protocol_ref', label: 'Protocol Reference' },
  { value: 'other', label: 'Other' },
];

// ---------------------------------------------------------------------------
// ReferenceForm page (create + edit)
// ---------------------------------------------------------------------------

export default function ReferenceForm() {
  const { id } = useParams<{ id: string }>();
  const isEditing = !!id;
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [title, setTitle] = useState('');
  const [authors, setAuthors] = useState('');
  const [year, setYear] = useState('');
  const [journal, setJournal] = useState('');
  const [doi, setDoi] = useState('');
  const [pubmedId, setPubmedId] = useState('');
  const [abstract, setAbstract] = useState('');
  const [referenceType, setReferenceType] = useState('paper');
  const [url, setUrl] = useState('');
  const [notes, setNotes] = useState('');
  const [tagInput, setTagInput] = useState('');
  const [tags, setTags] = useState<string[]>([]);

  // Fetch existing reference if editing
  const refQuery = useQuery({
    queryKey: ['reference', id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Reference>>(`/references/${id}`);
      return res.data;
    },
    enabled: isEditing,
  });

  // Populate form when editing
  useEffect(() => {
    if (refQuery.data?.data) {
      const ref = refQuery.data.data;
      setTitle(ref.title);
      setAuthors(ref.authors);
      setYear(ref.year?.toString() ?? '');
      setJournal(ref.journal);
      setDoi(ref.doi);
      setPubmedId(ref.pubmed_id);
      setAbstract(ref.abstract);
      setReferenceType(ref.reference_type);
      setUrl(ref.url);
      setNotes(ref.notes);
      setTags(ref.tags);
    }
  }, [refQuery.data]);

  // Create mutation
  const createMutation = useMutation({
    mutationFn: async (body: ReferenceCreate) => {
      const res = await api.post<ApiResponse<Reference>>('/references', body);
      return res.data;
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['references'] });
      navigate(`/references/${data.data.id}`);
    },
  });

  // Update mutation
  const updateMutation = useMutation({
    mutationFn: async (body: ReferenceUpdate) => {
      const res = await api.patch<ApiResponse<Reference>>(`/references/${id}`, body);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['references'] });
      queryClient.invalidateQueries({ queryKey: ['reference', id] });
      navigate(`/references/${id}`);
    },
  });

  const isPending = createMutation.isPending || updateMutation.isPending;
  const error = createMutation.error || updateMutation.error;

  function handleAddTag(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      const tag = tagInput.trim().replace(/,/g, '');
      if (tag && !tags.includes(tag)) {
        setTags([...tags, tag]);
      }
      setTagInput('');
    }
  }

  function handleRemoveTag(tag: string) {
    setTags(tags.filter((t) => t !== tag));
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const yearNum = year ? parseInt(year, 10) : null;

    const body = {
      title,
      authors,
      year: yearNum,
      journal,
      doi,
      pubmed_id: pubmedId,
      abstract: abstract,
      reference_type: referenceType,
      url,
      notes,
      tags,
    };

    if (isEditing) {
      updateMutation.mutate(body);
    } else {
      createMutation.mutate(body as ReferenceCreate);
    }
  }

  // Loading for edit mode
  if (isEditing && refQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-4 w-32 rounded bg-gray-200" />
          <div className="h-8 w-64 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-3xl">
      {/* Back link */}
      <Link
        to={isEditing ? `/references/${id}` : '/references'}
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; {isEditing ? 'Back to Reference' : 'Back to References'}
      </Link>

      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          {isEditing ? 'Edit Reference' : 'Add Reference'}
        </h1>
        <p className="text-sm text-gray-500">
          {isEditing ? 'Update the reference details below.' : 'Fill in the reference details below.'}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm space-y-4">
          {/* Title */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Title *</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Reference title"
            />
          </div>

          {/* Authors */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Authors</label>
            <input
              type="text"
              value={authors}
              onChange={(e) => setAuthors(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="e.g., Smith J, Doe A, Lee B"
            />
          </div>

          {/* Year + Type row */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Year</label>
              <input
                type="number"
                min="1900"
                max="2100"
                value={year}
                onChange={(e) => setYear(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g., 2024"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Type</label>
              <select
                value={referenceType}
                onChange={(e) => setReferenceType(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              >
                {REFERENCE_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>{t.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Journal</label>
              <input
                type="text"
                value={journal}
                onChange={(e) => setJournal(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g., Nature"
              />
            </div>
          </div>

          {/* DOI + PubMed row */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">DOI</label>
              <input
                type="text"
                value={doi}
                onChange={(e) => setDoi(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g., 10.1038/s41586-024-07234-5"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">PubMed ID</label>
              <input
                type="text"
                value={pubmedId}
                onChange={(e) => setPubmedId(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
                placeholder="e.g., 38123456"
              />
            </div>
          </div>

          {/* URL */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">URL</label>
            <input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="https://..."
            />
          </div>

          {/* Abstract */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Abstract</label>
            <RichMarkdownEditor
              value={abstract}
              onChange={setAbstract}
              minHeight={140}
              placeholder="Paper abstract or summary… type [[ to link to a lab entity"
            />
          </div>

          {/* Notes */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Notes</label>
            <RichMarkdownEditor
              value={notes}
              onChange={setNotes}
              minHeight={120}
              placeholder="Your notes and annotations… type [[ to link to a lab entity"
            />
          </div>

          {/* Tags */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Tags</label>
            <div className="flex flex-wrap gap-1.5 mb-2">
              {tags.map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700"
                >
                  {tag}
                  <button
                    type="button"
                    onClick={() => handleRemoveTag(tag)}
                    className="hover:text-blue-900"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
            <input
              type="text"
              value={tagInput}
              onChange={(e) => setTagInput(e.target.value)}
              onKeyDown={handleAddTag}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Type a tag and press Enter"
            />
            <p className="mt-1 text-xs text-gray-400">Press Enter or comma to add a tag</p>
          </div>
        </div>

        {/* Error */}
        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4">
            <p className="text-sm font-medium text-red-800">
              Failed to save reference. Please check your input and try again.
            </p>
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-3">
          <button
            type="submit"
            disabled={isPending}
            className="rounded-lg bg-blue-600 px-6 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none disabled:opacity-50"
          >
            {isPending ? 'Saving...' : isEditing ? 'Update Reference' : 'Create Reference'}
          </button>
          <Link
            to={isEditing ? `/references/${id}` : '/references'}
            className="rounded-lg border border-gray-300 bg-white px-6 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
