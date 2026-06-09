import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, CategoryWithCount, Part } from '../api/client';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

interface TreeNode extends CategoryWithCount {
  children: TreeNode[];
}

function buildTree(cats: CategoryWithCount[]): TreeNode[] {
  const map = new Map<string, TreeNode>();
  for (const c of cats) {
    map.set(c.id, { ...c, children: [] });
  }
  const roots: TreeNode[] = [];
  for (const node of map.values()) {
    if (node.parent_id && map.has(node.parent_id)) {
      map.get(node.parent_id)!.children.push(node);
    } else {
      roots.push(node);
    }
  }
  return roots;
}

// ---------------------------------------------------------------------------
// Category Row (recursive)
// ---------------------------------------------------------------------------

function CategoryRow({
  node,
  depth,
  allCategories,
  onSelect,
  selectedId,
}: {
  node: TreeNode;
  depth: number;
  allCategories: CategoryWithCount[];
  onSelect: (id: string) => void;
  selectedId: string | null;
}) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState(node.name);
  const [mergeOpen, setMergeOpen] = useState(false);
  const [mergeTarget, setMergeTarget] = useState('');

  const renameMutation = useMutation({
    mutationFn: (name: string) =>
      api.patch<ApiResponse<unknown>>(`/categories/${node.id}`, { name }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categories-with-counts'] });
      setEditing(false);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => api.delete(`/categories/${node.id}`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categories-with-counts'] });
    },
  });

  const mergeMutation = useMutation({
    mutationFn: (targetId: string) =>
      api.post(`/categories/${node.id}/merge`, { target_category_id: targetId }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categories-with-counts'] });
      setMergeOpen(false);
    },
  });

  const isSelected = selectedId === node.id;

  return (
    <>
      <tr
        className={`border-b border-gray-100 hover:bg-gray-50 cursor-pointer ${isSelected ? 'bg-blue-50' : ''}`}
        onClick={() => onSelect(node.id)}
      >
        <td className="px-4 py-2 text-sm text-gray-900">
          <span style={{ paddingLeft: `${depth * 1.5}rem` }}>
            {editing ? (
              <form
                className="inline-flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  renameMutation.mutate(editName);
                }}
                onClick={(e) => e.stopPropagation()}
              >
                <input
                  className="border border-gray-300 rounded px-2 py-0.5 text-sm"
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  autoFocus
                  onBlur={() => {
                    if (editName !== node.name) renameMutation.mutate(editName);
                    else setEditing(false);
                  }}
                />
              </form>
            ) : (
              <span
                onDoubleClick={(e) => {
                  e.stopPropagation();
                  setEditing(true);
                  setEditName(node.name);
                }}
              >
                {node.name}
              </span>
            )}
          </span>
        </td>
        <td className="px-4 py-2 text-sm text-gray-500 text-right">
          <span className="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-700">
            {node.part_count}
          </span>
        </td>
        <td className="px-4 py-2 text-sm text-right" onClick={(e) => e.stopPropagation()}>
          <div className="flex gap-1 justify-end">
            <button
              onClick={() => { setEditing(true); setEditName(node.name); }}
              className="px-2 py-1 text-xs text-blue-600 hover:bg-blue-50 rounded"
              title="Rename"
            >
              Rename
            </button>
            <button
              onClick={() => setMergeOpen(!mergeOpen)}
              className="px-2 py-1 text-xs text-yellow-700 hover:bg-yellow-50 rounded"
              title="Merge into another category"
            >
              Merge
            </button>
            {node.part_count === 0 && (
              <button
                onClick={() => {
                  if (confirm(`Delete category "${node.name}"?`)) {
                    deleteMutation.mutate();
                  }
                }}
                className="px-2 py-1 text-xs text-red-600 hover:bg-red-50 rounded"
                title="Delete (empty category only)"
              >
                Delete
              </button>
            )}
          </div>
        </td>
      </tr>
      {mergeOpen && (
        <tr className="bg-yellow-50" onClick={(e) => e.stopPropagation()}>
          <td colSpan={3} className="px-4 py-2">
            <div className="flex items-center gap-2" style={{ paddingLeft: `${depth * 1.5 + 1}rem` }}>
              <span className="text-xs text-gray-600">Merge into:</span>
              <select
                className="border border-gray-300 rounded px-2 py-1 text-sm"
                value={mergeTarget}
                onChange={(e) => setMergeTarget(e.target.value)}
              >
                <option value="">Select target…</option>
                {allCategories
                  .filter((c) => c.id !== node.id)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
              </select>
              <button
                disabled={!mergeTarget || mergeMutation.isPending}
                onClick={() => mergeMutation.mutate(mergeTarget)}
                className="px-2 py-1 text-xs bg-yellow-600 text-white rounded hover:bg-yellow-700 disabled:opacity-50"
              >
                {mergeMutation.isPending ? 'Merging…' : 'Confirm'}
              </button>
              <button
                onClick={() => setMergeOpen(false)}
                className="px-2 py-1 text-xs text-gray-500 hover:bg-gray-100 rounded"
              >
                Cancel
              </button>
            </div>
          </td>
        </tr>
      )}
      {node.children.map((child) => (
        <CategoryRow
          key={child.id}
          node={child}
          depth={depth + 1}
          allCategories={allCategories}
          onSelect={onSelect}
          selectedId={selectedId}
        />
      ))}
    </>
  );
}

// ---------------------------------------------------------------------------
// Parts Panel
// ---------------------------------------------------------------------------

function PartsPanel({ categoryId }: { categoryId: string }) {
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ['category-parts', categoryId],
    queryFn: () =>
      api.get<ApiResponse<Part[]>>(`/categories/${categoryId}/parts`).then((r) => r.data.data),
  });

  const { data: allCats } = useQuery({
    queryKey: ['categories-with-counts'],
    queryFn: () =>
      api.get<ApiResponse<CategoryWithCount[]>>('/categories/with-counts').then((r) => r.data.data),
  });

  const reassignMutation = useMutation({
    mutationFn: ({ partId, newCatId }: { partId: string; newCatId: string }) =>
      api.patch(`/parts/${partId}`, { category_id: newCatId }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['category-parts', categoryId] });
      queryClient.invalidateQueries({ queryKey: ['categories-with-counts'] });
    },
  });

  if (isLoading) return <div className="p-4 text-sm text-gray-500">Loading parts…</div>;
  if (!data || data.length === 0)
    return <div className="p-4 text-sm text-gray-500">No parts in this category.</div>;

  return (
    <div className="border-t border-gray-200">
      <table className="min-w-full">
        <thead>
          <tr className="bg-gray-50">
            <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">IPN</th>
            <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Name</th>
            <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Reassign</th>
          </tr>
        </thead>
        <tbody>
          {data.map((part) => (
            <tr key={part.id} className="border-b border-gray-100">
              <td className="px-4 py-2 text-sm font-mono text-gray-600">{part.ipn}</td>
              <td className="px-4 py-2 text-sm text-gray-900">{part.name}</td>
              <td className="px-4 py-2 text-sm">
                <select
                  className="border border-gray-300 rounded px-2 py-1 text-xs"
                  value={part.category_id || ''}
                  onChange={(e) => {
                    if (e.target.value && e.target.value !== part.category_id) {
                      reassignMutation.mutate({ partId: part.id, newCatId: e.target.value });
                    }
                  }}
                >
                  {allCats?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Create Category Form
// ---------------------------------------------------------------------------

function CreateCategoryForm({ categories }: { categories: CategoryWithCount[] }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState('');
  const [parentId, setParentId] = useState('');
  const [description, setDescription] = useState('');

  const createMutation = useMutation({
    mutationFn: (data: { name: string; parent_id: string | null; description: string }) =>
      api.post('/categories', data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['categories-with-counts'] });
      setName('');
      setParentId('');
      setDescription('');
    },
  });

  return (
    <form
      className="flex items-end gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (!name.trim()) return;
        createMutation.mutate({
          name: name.trim(),
          parent_id: parentId || null,
          description,
        });
      }}
    >
      <div>
        <label className="block text-xs font-medium text-gray-500 mb-1">Name</label>
        <input
          className="border border-gray-300 rounded-lg px-3 py-2 text-sm w-48"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Category name"
          required
        />
      </div>
      <div>
        <label className="block text-xs font-medium text-gray-500 mb-1">Parent</label>
        <select
          className="border border-gray-300 rounded-lg px-3 py-2 text-sm"
          value={parentId}
          onChange={(e) => setParentId(e.target.value)}
        >
          <option value="">(None — top level)</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label className="block text-xs font-medium text-gray-500 mb-1">Description</label>
        <input
          className="border border-gray-300 rounded-lg px-3 py-2 text-sm w-48"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Optional"
        />
      </div>
      <button
        type="submit"
        disabled={createMutation.isPending}
        className="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50"
      >
        {createMutation.isPending ? 'Creating…' : 'Add Category'}
      </button>
    </form>
  );
}

// ---------------------------------------------------------------------------
// Main Page
// ---------------------------------------------------------------------------

export default function CategoryManager() {
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const { data: categories, isLoading } = useQuery({
    queryKey: ['categories-with-counts'],
    queryFn: () =>
      api.get<ApiResponse<CategoryWithCount[]>>('/categories/with-counts').then((r) => r.data.data),
  });

  if (isLoading) {
    return (
      <div className="p-6">
        <h1 className="text-2xl font-bold text-gray-800 mb-6">Manage Categories</h1>
        <p className="text-gray-500">Loading…</p>
      </div>
    );
  }

  const cats = categories ?? [];
  const tree = buildTree(cats);

  return (
    <div className="p-6 max-w-4xl">
      <h1 className="text-2xl font-bold text-gray-800 mb-6">Manage Categories</h1>

      {/* Create form */}
      <div className="bg-white rounded-lg border border-gray-200 p-4 mb-6">
        <h2 className="text-sm font-semibold text-gray-700 mb-3">Create Category</h2>
        <CreateCategoryForm categories={cats} />
      </div>

      {/* Category tree */}
      <div className="bg-white rounded-lg border border-gray-200 overflow-hidden mb-6">
        <table className="min-w-full">
          <thead>
            <tr className="bg-gray-50 border-b border-gray-200">
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                Category
              </th>
              <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                Parts
              </th>
              <th className="px-4 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                Actions
              </th>
            </tr>
          </thead>
          <tbody>
            {tree.length === 0 ? (
              <tr>
                <td colSpan={3} className="px-4 py-8 text-center text-sm text-gray-500">
                  No categories yet. Create one above.
                </td>
              </tr>
            ) : (
              tree.map((node) => (
                <CategoryRow
                  key={node.id}
                  node={node}
                  depth={0}
                  allCategories={cats}
                  onSelect={setSelectedId}
                  selectedId={selectedId}
                />
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Parts panel for selected category */}
      {selectedId && (
        <div className="bg-white rounded-lg border border-gray-200 overflow-hidden">
          <div className="px-4 py-3 bg-gray-50 border-b border-gray-200">
            <h2 className="text-sm font-semibold text-gray-700">
              Parts in: {cats.find((c) => c.id === selectedId)?.name}
            </h2>
          </div>
          <PartsPanel categoryId={selectedId} />
        </div>
      )}
    </div>
  );
}
