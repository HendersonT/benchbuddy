import { useState, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, LabFile, Folder, FolderContents, FolderCreate } from '../api/client';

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

function isImageMime(mimeType: string): boolean {
  return mimeType.startsWith('image/');
}

// Friendly short label for the type column. Maps known MIMEs to a clean
// name, then falls back to the file extension, then the raw mime slug.
const MIME_LABELS: Record<string, string> = {
  'chemical/x-genbank': 'GenBank',
  'application/vnd.isac.fcs': 'FCS',
  'text/x-fasta': 'FASTA',
  'text/x-fastq': 'FASTQ',
  'chemical/x-ab1': 'AB1 trace',
  'application/pdf': 'PDF',
  'application/octet-stream': 'binary',
};

function getFileTypeLabel(mimeType: string, filename: string): string {
  if (MIME_LABELS[mimeType]) return MIME_LABELS[mimeType];
  if (mimeType.startsWith('image/')) return mimeType.slice(6).toUpperCase();
  if (mimeType.startsWith('text/')) return 'text';
  const ext = filename.split('.').pop();
  if (ext && ext.length <= 8 && ext !== filename) return ext.toLowerCase();
  return mimeType.split('/').pop() || mimeType;
}

// ---------------------------------------------------------------------------
// Folder Tree Component
// ---------------------------------------------------------------------------

function FolderTreeNode({
  folder,
  selectedFolderId,
  level,
  onSelect,
}: {
  folder: Folder;
  selectedFolderId: string | null;
  level: number;
  onSelect: (id: string | null) => void;
}) {
  const [isExpanded, setIsExpanded] = useState(false);

  // Fetch subfolders when expanded
  const subfoldersQuery = useQuery({
    queryKey: ['subfolders', folder.id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Folder[]>>('/folders', {
        params: { parent_id: folder.id },
      });
      return res.data;
    },
    enabled: isExpanded,
  });

  const subfolders = subfoldersQuery.data?.data ?? [];
  const isSelected = selectedFolderId === folder.id;

  return (
    <div>
      <div
        className={`flex items-center gap-1 px-2 py-1.5 rounded-md cursor-pointer text-sm transition-colors ${
          isSelected ? 'bg-blue-50 text-blue-700 font-medium' : 'text-gray-700 hover:bg-gray-100'
        }`}
        style={{ paddingLeft: `${level * 16 + 8}px` }}
        onClick={() => {
          onSelect(folder.id);
          if (!isExpanded) setIsExpanded(true);
        }}
      >
        <button
          onClick={(e) => {
            e.stopPropagation();
            setIsExpanded(!isExpanded);
          }}
          className="w-4 h-4 flex items-center justify-center text-gray-400 hover:text-gray-600"
        >
          <span className={`inline-block text-xs transition-transform ${isExpanded ? 'rotate-90' : ''}`}>
            ▶
          </span>
        </button>
        <span className="text-sm">📁</span>
        <span className="truncate">{folder.name}</span>
      </div>
      {isExpanded && subfolders.map((sub) => (
        <FolderTreeNode
          key={sub.id}
          folder={sub}
          selectedFolderId={selectedFolderId}
          level={level + 1}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}

function FolderTree({
  selectedFolderId,
  onSelect,
}: {
  selectedFolderId: string | null;
  onSelect: (id: string | null) => void;
}) {
  // Fetch root folders
  const rootFoldersQuery = useQuery({
    queryKey: ['subfolders', null],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Folder[]>>('/folders');
      return res.data;
    },
  });

  const rootFolders = rootFoldersQuery.data?.data ?? [];

  return (
    <div className="w-56 shrink-0 border-r border-gray-200 bg-white overflow-y-auto">
      <div className="p-3 border-b border-gray-200">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-gray-500">Folders</h3>
      </div>
      <div className="p-2">
        <div
          className={`flex items-center gap-2 px-2 py-1.5 rounded-md cursor-pointer text-sm transition-colors ${
            selectedFolderId === null ? 'bg-blue-50 text-blue-700 font-medium' : 'text-gray-700 hover:bg-gray-100'
          }`}
          onClick={() => onSelect(null)}
        >
          <span className="text-sm">🏠</span>
          <span>All Files</span>
        </div>
        {rootFoldersQuery.isLoading ? (
          <p className="text-xs text-gray-400 px-2 py-2">Loading...</p>
        ) : (
          rootFolders.map((folder) => (
            <FolderTreeNode
              key={folder.id}
              folder={folder}
              selectedFolderId={selectedFolderId}
              level={0}
              onSelect={onSelect}
            />
          ))
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Create Folder Modal
// ---------------------------------------------------------------------------

function CreateFolderModal({
  parentId,
  onClose,
}: {
  parentId: string | null;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');

  const createMutation = useMutation({
    mutationFn: async (body: FolderCreate) => {
      const res = await api.post<ApiResponse<Folder>>('/folders', body);
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['subfolders'] });
      queryClient.invalidateQueries({ queryKey: ['folder-contents'] });
      onClose();
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    createMutation.mutate({
      name: name.trim(),
      parent_id: parentId,
      description: description.trim(),
    });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30">
      <div className="w-full max-w-md rounded-lg border border-gray-200 bg-white p-6 shadow-lg">
        <h3 className="mb-4 text-lg font-semibold text-gray-900">Create Folder</h3>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Name *</label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Folder name"
              autoFocus
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Description</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Optional"
            />
          </div>
          {createMutation.error && (
            <p className="text-sm text-red-600">Failed to create folder.</p>
          )}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {createMutation.isPending ? 'Creating...' : 'Create'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// File Upload Zone
// ---------------------------------------------------------------------------

function FileUploadZone({
  folderId,
  onClose,
}: {
  folderId: string | null;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [description, setDescription] = useState('');
  const [tagInput, setTagInput] = useState('');
  const [tags, setTags] = useState<string[]>([]);
  const [oversizeError, setOversizeError] = useState<string | null>(null);

  const configQuery = useQuery({
    queryKey: ['files-config'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<{ max_upload_size: number }>>(
        '/files/config',
      );
      return res.data.data;
    },
    staleTime: 60 * 60 * 1000,
  });
  const maxUploadSize = configQuery.data?.max_upload_size ?? null;
  const isTooBig =
    maxUploadSize !== null && selectedFile !== null && selectedFile.size > maxUploadSize;

  const uploadMutation = useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append('file', file);
      if (folderId) formData.append('folder_id', folderId);
      if (description) formData.append('description', description);
      if (tags.length > 0) formData.append('tags', JSON.stringify(tags));
      const res = await api.post('/files/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['files'] });
      queryClient.invalidateQueries({ queryKey: ['folder-contents'] });
      onClose();
    },
  });

  function maybeAccept(file: File): void {
    if (maxUploadSize !== null && file.size > maxUploadSize) {
      setOversizeError(
        `"${file.name}" is ${formatFileSize(file.size)}; the limit is ${formatFileSize(maxUploadSize)}.`,
      );
    } else {
      setOversizeError(null);
    }
    setSelectedFile(file);
  }

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) maybeAccept(file);
  }

  function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) maybeAccept(file);
  }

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
    if (!selectedFile || isTooBig) return;
    uploadMutation.mutate(selectedFile);
  }

  return (
    <div className="rounded-lg border border-blue-200 bg-blue-50 p-4">
      <h3 className="mb-3 text-sm font-semibold text-gray-900">Upload File</h3>
      <form onSubmit={handleSubmit} className="space-y-3">
        {/* Drop zone */}
        <div
          onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`flex flex-col items-center justify-center rounded-lg border-2 border-dashed p-6 cursor-pointer transition-colors ${
            isDragging
              ? 'border-blue-400 bg-blue-100'
              : 'border-gray-300 hover:border-gray-400 hover:bg-gray-50'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            onChange={handleFileSelect}
          />
          {selectedFile ? (
            <div className="text-center">
              <p className="text-sm font-medium text-gray-900">{selectedFile.name}</p>
              <p className={`text-xs ${isTooBig ? 'text-red-600' : 'text-gray-500'}`}>
                {formatFileSize(selectedFile.size)}
              </p>
            </div>
          ) : (
            <>
              <p className="text-sm text-gray-500">Drag & drop a file here, or click to browse</p>
              <p className="text-xs text-gray-400 mt-1">
                {maxUploadSize !== null
                  ? `Maximum file size: ${formatFileSize(maxUploadSize)}`
                  : 'Loading limit…'}
              </p>
            </>
          )}
        </div>

        {/* Description */}
        <div>
          <label className="mb-1 block text-xs font-medium text-gray-700">Description</label>
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            placeholder="Optional description"
          />
        </div>

        {/* Tags */}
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

        {oversizeError && (
          <p className="text-sm text-red-600">{oversizeError}</p>
        )}
        {uploadMutation.error && !oversizeError && (
          <p className="text-sm text-red-600">
            {(() => {
              const err = uploadMutation.error as { response?: { status?: number } };
              if (err?.response?.status === 413) {
                return maxUploadSize !== null
                  ? `Upload rejected: file exceeds the ${formatFileSize(maxUploadSize)} limit.`
                  : 'Upload rejected: file exceeds the server limit.';
              }
              return 'Upload failed. Please try again.';
            })()}
          </p>
        )}

        <div className="flex gap-2">
          <button
            type="submit"
            disabled={!selectedFile || isTooBig || uploadMutation.isPending}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {uploadMutation.isPending ? 'Uploading...' : 'Upload'}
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
    </div>
  );
}

// ---------------------------------------------------------------------------
// Breadcrumbs
// ---------------------------------------------------------------------------

function Breadcrumbs({
  breadcrumbs,
  onNavigate,
}: {
  breadcrumbs: Folder[];
  onNavigate: (folderId: string | null) => void;
}) {
  return (
    <nav className="flex items-center gap-1 text-sm">
      <button
        onClick={() => onNavigate(null)}
        className="text-blue-600 hover:underline"
      >
        Root
      </button>
      {breadcrumbs.map((folder) => (
        <span key={folder.id} className="flex items-center gap-1">
          <span className="text-gray-400">/</span>
          <button
            onClick={() => onNavigate(folder.id)}
            className="text-blue-600 hover:underline"
          >
            {folder.name}
          </button>
        </span>
      ))}
    </nav>
  );
}

// ---------------------------------------------------------------------------
// FileBrowser page
// ---------------------------------------------------------------------------

export default function FileBrowser() {
  const navigate = useNavigate();
  const [selectedFolderId, setSelectedFolderId] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<'list' | 'grid'>('list');
  const [showUpload, setShowUpload] = useState(false);
  const [showCreateFolder, setShowCreateFolder] = useState(false);
  const [searchInput, setSearchInput] = useState('');
  const [activeSearch, setActiveSearch] = useState('');

  // Fetch folder contents (when folder is selected)
  const folderContentsQuery = useQuery({
    queryKey: ['folder-contents', selectedFolderId],
    queryFn: async () => {
      if (selectedFolderId) {
        const res = await api.get<ApiResponse<FolderContents>>(
          `/folders/${selectedFolderId}`,
        );
        return res.data;
      }
      // Root level: fetch root folders + root files
      const [foldersRes, filesRes] = await Promise.all([
        api.get<ApiResponse<Folder[]>>('/folders'),
        api.get<ApiResponse<LabFile[]>>('/files', { params: { limit: '100' } }),
      ]);
      return {
        data: {
          folder: null as unknown as Folder,
          subfolders: foldersRes.data.data,
          files: filesRes.data.data.filter((f) => !f.folder_id),
          breadcrumbs: [],
        },
        meta: { has_more: false },
        errors: [],
      } as ApiResponse<FolderContents>;
    },
  });

  // Search files
  const searchQuery = useQuery({
    queryKey: ['files-search', activeSearch],
    queryFn: async () => {
      const params: Record<string, string> = { limit: '100' };
      if (activeSearch) params.search = activeSearch;
      const res = await api.get<ApiResponse<LabFile[]>>('/files', { params });
      return res.data;
    },
    enabled: !!activeSearch,
  });

  const contents = folderContentsQuery.data?.data;
  const subfolders = contents?.subfolders ?? [];
  const files = activeSearch ? (searchQuery.data?.data ?? []) : (contents?.files ?? []);
  const breadcrumbs = contents?.breadcrumbs ?? [];

  const handleSearch = useCallback((e: React.FormEvent) => {
    e.preventDefault();
    setActiveSearch(searchInput.trim());
  }, [searchInput]);

  const handleFolderNavigate = useCallback((folderId: string | null) => {
    setSelectedFolderId(folderId);
    setActiveSearch('');
    setSearchInput('');
  }, []);

  const isLoading = folderContentsQuery.isLoading || (activeSearch && searchQuery.isLoading);

  return (
    <div className="flex h-full gap-0">
      {/* Folder tree sidebar */}
      <FolderTree selectedFolderId={selectedFolderId} onSelect={handleFolderNavigate} />

      {/* Main content */}
      <div className="flex flex-1 flex-col gap-4 overflow-auto p-6">
        {/* Header */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Files</h1>
            <p className="text-sm text-gray-500">Lab file storage and management</p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => setShowCreateFolder(true)}
              className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              New Folder
            </button>
            <button
              onClick={() => setShowUpload(!showUpload)}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              Upload File
            </button>
          </div>
        </div>

        {/* Search + View toggle */}
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="text"
              placeholder="Search files..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
            <button
              type="submit"
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              Search
            </button>
          </form>
          <div className="flex gap-1 rounded-lg border border-gray-200 p-0.5">
            <button
              onClick={() => setViewMode('list')}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                viewMode === 'list' ? 'bg-blue-50 text-blue-700' : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              List
            </button>
            <button
              onClick={() => setViewMode('grid')}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                viewMode === 'grid' ? 'bg-blue-50 text-blue-700' : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              Grid
            </button>
          </div>
        </div>

        {/* Active search filter */}
        {activeSearch && (
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-3 py-1 text-xs font-medium text-blue-700">
              Search: {activeSearch}
              <button onClick={() => { setSearchInput(''); setActiveSearch(''); }} className="ml-1 hover:text-blue-900">×</button>
            </span>
          </div>
        )}

        {/* Breadcrumbs */}
        {!activeSearch && selectedFolderId && (
          <Breadcrumbs breadcrumbs={breadcrumbs} onNavigate={handleFolderNavigate} />
        )}

        {/* Upload zone */}
        {showUpload && (
          <FileUploadZone folderId={selectedFolderId} onClose={() => setShowUpload(false)} />
        )}

        {/* Content area */}
        {isLoading ? (
          <div className="text-center py-12 text-sm text-gray-400">Loading...</div>
        ) : viewMode === 'list' ? (
          /* List view */
          <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
            {!activeSearch && subfolders.length === 0 && files.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-center">
                <p className="text-sm text-gray-500">This folder is empty.</p>
                <p className="mt-1 text-xs text-gray-400">Upload a file or create a subfolder.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-gray-200">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Name</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Type</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Size</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Modified</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">Tags</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {/* Subfolders */}
                    {!activeSearch && subfolders.map((folder) => (
                      <tr
                        key={`folder-${folder.id}`}
                        onClick={() => handleFolderNavigate(folder.id)}
                        className="cursor-pointer transition-colors hover:bg-gray-50"
                      >
                        <td className="px-4 py-3 text-sm font-medium text-gray-900">
                          <div className="flex items-center gap-2">
                            <span>📁</span>
                            <span>{folder.name}</span>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-sm text-gray-500">Folder</td>
                        <td className="px-4 py-3 text-sm text-gray-400">--</td>
                        <td className="px-4 py-3 text-sm text-gray-400">
                          {new Date(folder.updated_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3 text-sm text-gray-400">--</td>
                      </tr>
                    ))}
                    {/* Files */}
                    {files.map((file) => (
                      <tr
                        key={`file-${file.id}`}
                        onClick={() => navigate(`/files/${file.id}`)}
                        className="cursor-pointer transition-colors hover:bg-gray-50"
                      >
                        <td className="px-4 py-3 text-sm font-medium text-gray-900">
                          <div className="flex items-center gap-2">
                            <span>{getFileIcon(file.mime_type)}</span>
                            <span className="truncate max-w-xs">{file.filename}</span>
                          </div>
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                          {getFileTypeLabel(file.mime_type, file.filename)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                          {formatFileSize(file.file_size)}
                        </td>
                        <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-400">
                          {new Date(file.updated_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3 text-sm">
                          <div className="flex flex-wrap gap-1">
                            {file.tags.slice(0, 2).map((tag) => (
                              <span
                                key={tag}
                                className="inline-flex items-center rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600"
                              >
                                {tag}
                              </span>
                            ))}
                            {file.tags.length > 2 && (
                              <span className="text-xs text-gray-400">+{file.tags.length - 2}</span>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        ) : (
          /* Grid view */
          <div>
            {!activeSearch && subfolders.length === 0 && files.length === 0 ? (
              <div className="rounded-lg border border-gray-200 bg-white flex flex-col items-center justify-center py-16 text-center">
                <p className="text-sm text-gray-500">This folder is empty.</p>
                <p className="mt-1 text-xs text-gray-400">Upload a file or create a subfolder.</p>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
                {/* Folder cards */}
                {!activeSearch && subfolders.map((folder) => (
                  <div
                    key={`folder-${folder.id}`}
                    onClick={() => handleFolderNavigate(folder.id)}
                    className="cursor-pointer rounded-lg border border-gray-200 bg-white p-4 text-center hover:bg-gray-50 hover:border-gray-300 transition-colors"
                  >
                    <div className="text-3xl mb-2">📁</div>
                    <p className="text-sm font-medium text-gray-900 truncate">{folder.name}</p>
                  </div>
                ))}
                {/* File cards */}
                {files.map((file) => (
                  <div
                    key={`file-${file.id}`}
                    onClick={() => navigate(`/files/${file.id}`)}
                    className="cursor-pointer rounded-lg border border-gray-200 bg-white p-4 text-center hover:bg-gray-50 hover:border-gray-300 transition-colors"
                  >
                    {isImageMime(file.mime_type) ? (
                      <div className="w-full h-20 mb-2 flex items-center justify-center overflow-hidden rounded bg-gray-50">
                        <img
                          src={`/api/v1/files/${file.id}/download`}
                          alt={file.filename}
                          className="max-h-full max-w-full object-contain"
                        />
                      </div>
                    ) : (
                      <div className="text-3xl mb-2">{getFileIcon(file.mime_type)}</div>
                    )}
                    <p className="text-sm font-medium text-gray-900 truncate">{file.filename}</p>
                    <p className="text-xs text-gray-400">{formatFileSize(file.file_size)}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Summary */}
        {!isLoading && (
          <p className="text-xs text-gray-400">
            {!activeSearch && subfolders.length > 0 && `${subfolders.length} folder${subfolders.length !== 1 ? 's' : ''}, `}
            {files.length} file{files.length !== 1 ? 's' : ''}
          </p>
        )}
      </div>

      {/* Create folder modal */}
      {showCreateFolder && (
        <CreateFolderModal parentId={selectedFolderId} onClose={() => setShowCreateFolder(false)} />
      )}
    </div>
  );
}
