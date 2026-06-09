import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import api from '../../api/client';
import type { ApiResponse, Category } from '../../api/client';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface CategoryNode extends Category {
  children: CategoryNode[];
}

interface CategorySidebarProps {
  selectedCategoryId: string | null;
  onSelectCategory: (categoryId: string | null) => void;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Build a tree from a flat list of categories using parent_id. */
function buildTree(categories: Category[]): CategoryNode[] {
  const map = new Map<string, CategoryNode>();
  const roots: CategoryNode[] = [];

  // Create nodes
  for (const cat of categories) {
    map.set(cat.id, { ...cat, children: [] });
  }

  // Link children to parents
  for (const node of map.values()) {
    if (node.parent_id && map.has(node.parent_id)) {
      map.get(node.parent_id)!.children.push(node);
    } else {
      roots.push(node);
    }
  }

  // Sort children alphabetically at each level
  function sortChildren(nodes: CategoryNode[]) {
    nodes.sort((a, b) => a.name.localeCompare(b.name));
    for (const n of nodes) {
      sortChildren(n.children);
    }
  }
  sortChildren(roots);

  return roots;
}

// ---------------------------------------------------------------------------
// Tree item component
// ---------------------------------------------------------------------------

function TreeItem({
  node,
  depth,
  selectedId,
  onSelect,
}: {
  node: CategoryNode;
  depth: number;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const hasChildren = node.children.length > 0;
  const isSelected = selectedId === node.id;

  return (
    <div>
      <div
        className={`flex w-full items-center gap-1 rounded px-2 py-1.5 text-left text-sm transition-colors ${
          isSelected
            ? 'bg-blue-50 font-medium text-blue-700'
            : 'text-gray-700 hover:bg-gray-100'
        }`}
        style={{ paddingLeft: `${depth * 16 + 8}px` }}
      >
        {/* Expand/collapse toggle */}
        {hasChildren ? (
          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            className="flex h-4 w-4 shrink-0 items-center justify-center text-gray-400 hover:text-gray-600"
          >
            {expanded ? '\u25BE' : '\u25B8'}
          </button>
        ) : (
          <span className="h-4 w-4 shrink-0" />
        )}
        <button
          type="button"
          onClick={() => onSelect(node.id)}
          className="truncate text-left"
        >
          {node.name}
        </button>
      </div>
      {expanded &&
        node.children.map((child) => (
          <TreeItem
            key={child.id}
            node={child}
            depth={depth + 1}
            selectedId={selectedId}
            onSelect={onSelect}
          />
        ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// CategorySidebar component
// ---------------------------------------------------------------------------

export default function CategorySidebar({
  selectedCategoryId,
  onSelectCategory,
}: CategorySidebarProps) {
  const categoriesQuery = useQuery({
    queryKey: ['categories'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Category[]>>('/categories');
      return res.data;
    },
  });

  const categories = categoriesQuery.data?.data ?? [];
  const tree = buildTree(categories);
  const isLoading = categoriesQuery.isLoading;

  return (
    <div className="flex h-[calc(100vh-6rem)] w-56 shrink-0 flex-col rounded-lg border border-gray-200 bg-white">
      <div className="border-b border-gray-200 px-4 py-3">
        <h2 className="text-sm font-semibold text-gray-900">Categories</h2>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        {/* "All" option */}
        <button
          onClick={() => onSelectCategory(null)}
          className={`mb-1 flex w-full items-center rounded px-2 py-1.5 text-left text-sm transition-colors ${
            selectedCategoryId === null
              ? 'bg-blue-50 font-medium text-blue-700'
              : 'text-gray-700 hover:bg-gray-100'
          }`}
        >
          <span className="h-4 w-4 shrink-0" />
          <span>All Categories</span>
        </button>

        {isLoading ? (
          <div className="px-2 py-4 text-center text-xs text-gray-400">
            Loading...
          </div>
        ) : categories.length === 0 ? (
          <div className="px-2 py-4 text-center text-xs text-gray-400">
            No categories found.
          </div>
        ) : (
          tree.map((node) => (
            <TreeItem
              key={node.id}
              node={node}
              depth={0}
              selectedId={selectedCategoryId}
              onSelect={onSelectCategory}
            />
          ))
        )}
      </div>
    </div>
  );
}
