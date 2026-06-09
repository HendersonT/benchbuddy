import { useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, LabFile, FileUpdate, Folder } from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  const size = bytes / Math.pow(1024, i);
  return `${size.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function isImageMime(mimeType: string): boolean {
  return /^image\/(jpeg|jpg|png|gif|webp|tiff|svg)/.test(mimeType);
}

function isPdfMime(mimeType: string): boolean {
  return mimeType === 'application/pdf';
}

function getFileIcon(mimeType: string): string {
  if (mimeType.startsWith('image/')) return '🖼️';
  if (mimeType === 'application/pdf') return '📄';
  if (mimeType.startsWith('text/')) return '📝';
  if (mimeType.includes('spreadsheet') || mimeType.includes('excel')) return '📊';
  if (mimeType.includes('word') || mimeType.includes('document')) return '📃';
  if (mimeType === 'chemical/x-genbank') return '🧬';
  if (mimeType === 'application/vnd.isac.fcs') return '🔬';
  return '📎';
}

// ---------------------------------------------------------------------------
// Move to Folder modal
// ---------------------------------------------------------------------------

function MoveToFolderModal({
  fileId,
  currentFolderId,
  onClose,
}: {
  fileId: string;
  currentFolderId: string | null;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();

  const foldersQuery = useQuery({
    queryKey: ['all-folders'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Folder[]>>('/folders');
      return res.data;
    },
  });

  const moveMutation = useMutation({
    mutationFn: async (folderId: string | null) => {
      await api.post(`/files/${fileId}/move`, { folder_id: folderId });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['file', fileId] });
      queryClient.invalidateQueries({ queryKey: ['files'] });
      queryClient.invalidateQueries({ queryKey: ['folder-contents'] });
      onClose();
    },
  });

  const folders = foldersQuery.data?.data ?? [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30">
      <div className="w-full max-w-md rounded-lg border border-gray-200 bg-white p-6 shadow-lg">
        <h3 className="mb-4 text-lg font-semibold text-gray-900">Move to Folder</h3>
        <div className="space-y-1 max-h-60 overflow-y-auto">
          <button
            onClick={() => moveMutation.mutate(null)}
            disabled={moveMutation.isPending || currentFolderId === null}
            className={`w-full rounded-lg border px-4 py-3 text-left text-sm transition-colors disabled:opacity-50 ${
              currentFolderId === null
                ? 'border-blue-300 bg-blue-50 text-blue-700'
                : 'border-gray-200 hover:bg-gray-50'
            }`}
          >
            🏠 Root (no folder)
          </button>
          {foldersQuery.isLoading ? (
            <p className="text-sm text-gray-400 py-2 text-center">Loading...</p>
          ) : (
            folders.map((folder) => (
              <button
                key={folder.id}
                onClick={() => moveMutation.mutate(folder.id)}
                disabled={moveMutation.isPending || currentFolderId === folder.id}
                className={`w-full rounded-lg border px-4 py-3 text-left text-sm transition-colors disabled:opacity-50 ${
                  currentFolderId === folder.id
                    ? 'border-blue-300 bg-blue-50 text-blue-700'
                    : 'border-gray-200 hover:bg-gray-50'
                }`}
              >
                📁 {folder.name}
                {currentFolderId === folder.id && (
                  <span className="ml-2 text-xs text-blue-500">(current)</span>
                )}
              </button>
            ))
          )}
        </div>
        {moveMutation.error && (
          <p className="mt-2 text-sm text-red-600">Failed to move file.</p>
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
// Edit Metadata Form
// ---------------------------------------------------------------------------

function EditMetadataForm({
  file,
  onClose,
}: {
  file: LabFile;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [description, setDescription] = useState(file.description);
  const [tagInput, setTagInput] = useState('');
  const [tags, setTags] = useState<string[]>(file.tags);

  const updateMutation = useMutation({
    mutationFn: async (body: FileUpdate) => {
      const res = await api.patch<ApiResponse<LabFile>>(`/files/${file.id}`, body);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['file', file.id] });
      onClose();
    },
  });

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

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    updateMutation.mutate({ description, tags });
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-lg border border-blue-200 bg-blue-50 p-4 space-y-3">
      <h3 className="text-sm font-semibold text-gray-900">Edit Metadata</h3>
      <div>
        <label className="mb-1 block text-xs font-medium text-gray-700">Description</label>
        <RichMarkdownEditor
          value={description}
          onChange={setDescription}
          minHeight={140}
          placeholder="Describe this file. Type [[ to link entities."
        />
      </div>
      <div>
        <label className="mb-1 block text-xs font-medium text-gray-700">Tags</label>
        <div className="flex flex-wrap gap-1 mb-1">
          {tags.map((tag) => (
            <span
              key={tag}
              className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-2 py-0.5 text-xs text-blue-700"
            >
              {tag}
              <button type="button" onClick={() => setTags(tags.filter((t) => t !== tag))} className="hover:text-blue-900">×</button>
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
// FileDetail page
// ---------------------------------------------------------------------------

export default function FileDetail() {
  const { id } = useParams<{ id: string }>();
  const fileId = id!;
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [showEditForm, setShowEditForm] = useState(false);
  const [showMoveModal, setShowMoveModal] = useState(false);

  // Fetch file
  const fileQuery = useQuery({
    queryKey: ['file', fileId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<LabFile>>(`/files/${fileId}`);
      return res.data;
    },
  });

  // Archive mutation
  const archiveMutation = useMutation({
    mutationFn: async () => {
      await api.delete(`/files/${fileId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['files'] });
      queryClient.invalidateQueries({ queryKey: ['folder-contents'] });
      navigate('/files');
    },
  });

  const file = fileQuery.data?.data;

  // Loading
  if (fileQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-4 w-32 rounded bg-gray-200" />
          <div className="h-8 w-64 rounded bg-gray-200" />
          <div className="h-48 w-full rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  // Error
  if (fileQuery.error || !file) {
    return (
      <div className="space-y-4">
        <Link to="/files" className="text-sm font-medium text-blue-600 hover:text-blue-800">
          &larr; Back to Files
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load file. It may not exist or the API may be unavailable.
          </p>
        </div>
      </div>
    );
  }

  const downloadUrl = `/api/v1/files/${fileId}/download`;

  return (
    <div className="space-y-6">
      {/* Back link */}
      <Link to="/files" className="text-sm font-medium text-blue-600 hover:text-blue-800">
        &larr; Back to Files
      </Link>

      {/* Header card */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <span className="text-2xl">{getFileIcon(file.mime_type)}</span>
              <h1 className="text-2xl font-bold text-gray-900 truncate">{file.filename}</h1>
            </div>
            {file.description && (
              <div className="mt-2 text-sm text-gray-700">
                <MarkdownView value={file.description} />
              </div>
            )}
          </div>
          <div className="flex shrink-0 gap-2">
            <a
              href={downloadUrl}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
              download
            >
              Download
            </a>
            <button
              onClick={() => setShowEditForm(!showEditForm)}
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Edit
            </button>
            <button
              onClick={() => setShowMoveModal(true)}
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Move
            </button>
            <button
              onClick={() => {
                if (confirm('Archive this file?')) {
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

        {/* Metadata grid */}
        <div className="mt-4 grid grid-cols-2 gap-4 border-t border-gray-100 pt-4 sm:grid-cols-4">
          <div>
            <p className="text-xs font-medium text-gray-500">Size</p>
            <p className="mt-0.5 text-sm text-gray-900">{formatFileSize(file.file_size)}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">MIME Type</p>
            <p className="mt-0.5 text-sm text-gray-900">{file.mime_type}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Uploaded</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {new Date(file.created_at).toLocaleDateString()} {new Date(file.created_at).toLocaleTimeString()}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Last Modified</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {new Date(file.updated_at).toLocaleDateString()} {new Date(file.updated_at).toLocaleTimeString()}
            </p>
          </div>
        </div>

        {/* Tags */}
        {file.tags.length > 0 && (
          <div className="mt-4 border-t border-gray-100 pt-4">
            <p className="text-xs font-medium text-gray-500 mb-2">Tags</p>
            <div className="flex flex-wrap gap-1.5">
              {file.tags.map((tag) => (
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

      {/* Edit form */}
      {showEditForm && (
        <EditMetadataForm file={file} onClose={() => setShowEditForm(false)} />
      )}

      {/* Preview */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <h2 className="mb-4 text-lg font-semibold text-gray-900">Preview</h2>
        {isImageMime(file.mime_type) ? (
          <div className="flex items-center justify-center rounded-lg bg-gray-50 p-4">
            <img
              src={downloadUrl}
              alt={file.filename}
              className="max-h-[600px] max-w-full object-contain rounded"
            />
          </div>
        ) : isPdfMime(file.mime_type) ? (
          <iframe
            src={downloadUrl}
            title={file.filename}
            className="w-full h-[600px] rounded-lg border border-gray-200"
          />
        ) : (
          <div className="flex flex-col items-center justify-center rounded-lg bg-gray-50 py-16">
            <span className="text-5xl mb-3">{getFileIcon(file.mime_type)}</span>
            <p className="text-sm font-medium text-gray-900">{file.filename}</p>
            <p className="text-xs text-gray-500 mt-1">
              Preview not available for this file type
            </p>
            <a
              href={downloadUrl}
              download
              className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              Download File
            </a>
          </div>
        )}
      </div>

      <BacklinksPanel type="file" id={fileId} />

      {/* Move modal */}
      {showMoveModal && (
        <MoveToFolderModal
          fileId={fileId}
          currentFolderId={file.folder_id}
          onClose={() => setShowMoveModal(false)}
        />
      )}
    </div>
  );
}
