import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Location, StockItem } from '../api/client';
import { useSortableTable } from '../hooks/useSortableTable';
import SortHeader from '../components/common/SortHeader';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface LocationNode extends Location {
  children: LocationNode[];
}

interface LocationContents {
  location: Location;
  contents: StockItem[];
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Build a tree from a flat list of locations using parent_id. */
function buildTree(locations: Location[]): LocationNode[] {
  const map = new Map<string, LocationNode>();
  const roots: LocationNode[] = [];

  // Create nodes
  for (const loc of locations) {
    map.set(loc.id, { ...loc, children: [] });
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
  function sortChildren(nodes: LocationNode[]) {
    nodes.sort((a, b) => a.name.localeCompare(b.name));
    for (const n of nodes) {
      sortChildren(n.children);
    }
  }
  sortChildren(roots);

  return roots;
}

/** Human-readable label for location type. */
function typeLabel(locationType: string): string {
  const labels: Record<string, string> = {
    room: 'Room',
    freezer: 'Freezer',
    shelf: 'Shelf',
    rack: 'Rack',
    box: 'Box',
    position: 'Position',
    building: 'Building',
    fridge: 'Fridge',
    cabinet: 'Cabinet',
  };
  return labels[locationType] ?? locationType;
}

/** Tailwind color classes for temperature badges. */
function temperatureStyle(temp: string): string {
  if (temp === 'LN2') return 'bg-indigo-100 text-indigo-800';
  if (temp === '-80C') return 'bg-purple-100 text-purple-800';
  if (temp === '-20C') return 'bg-blue-100 text-blue-800';
  if (temp === '4C') return 'bg-cyan-100 text-cyan-800';
  if (temp === 'RT') return 'bg-gray-100 text-gray-700';
  return 'bg-gray-100 text-gray-700';
}

/** Tailwind color classes for stock status badges. */
function statusStyle(status: string): string {
  const styles: Record<string, string> = {
    in_stock: 'bg-green-100 text-green-800',
    low: 'bg-amber-100 text-amber-800',
    expired: 'bg-red-100 text-red-800',
    depleted: 'bg-gray-100 text-gray-500',
  };
  return styles[status] ?? 'bg-gray-100 text-gray-800';
}

/** Truncate a UUID to the first 8 characters. */
function truncateId(id: string): string {
  return id.length > 8 ? id.slice(0, 8) + '...' : id;
}

/** Format an ISO date string for display. */
function formatDate(iso: string | null): string {
  if (!iso) return '--';
  const d = new Date(iso);
  return d.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

// ---------------------------------------------------------------------------
// Tree item component
// ---------------------------------------------------------------------------

function LocationTreeItem({
  node,
  depth,
  selectedId,
  onSelect,
}: {
  node: LocationNode;
  depth: number;
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const [expanded, setExpanded] = useState(depth === 0);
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
          className="flex min-w-0 flex-1 items-center gap-2 text-left"
        >
          <span className="truncate">{node.name}</span>
          <span className="shrink-0 text-xs text-gray-400">
            {typeLabel(node.location_type)}
          </span>
          {node.temperature && (
            <span
              className={`shrink-0 rounded-full px-1.5 py-0.5 text-xs font-medium ${temperatureStyle(node.temperature)}`}
            >
              {node.temperature}
            </span>
          )}
        </button>
      </div>
      {expanded &&
        node.children.map((child) => (
          <LocationTreeItem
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
// Contents panel component
// ---------------------------------------------------------------------------

function ContentsPanel({ locationId }: { locationId: string }) {
  const queryClient = useQueryClient();
  const [editingDescription, setEditingDescription] = useState(false);
  const [pendingDescription, setPendingDescription] = useState('');

  const descMutation = useMutation({
    mutationFn: async (body: { description: string }) => {
      await api.patch(`/locations/${locationId}`, body);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['location-contents', locationId] });
      queryClient.invalidateQueries({ queryKey: ['locations'] });
      queryClient.invalidateQueries({
        queryKey: ['wiki-backlinks', 'location', locationId],
      });
      setEditingDescription(false);
    },
  });

  const contentsQuery = useQuery({
    queryKey: ['location-contents', locationId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<LocationContents>>(
        `/locations/${locationId}`,
      );
      return res.data;
    },
  });

  const isLoading = contentsQuery.isLoading;
  const hasError = contentsQuery.error;
  const location = contentsQuery.data?.data?.location;
  const contents = contentsQuery.data?.data?.contents ?? [];

  const { sortedRows, sort, toggleSort } = useSortableTable<
    StockItem,
    'part' | 'quantity' | 'lot' | 'status' | 'expiry'
  >(contents, {
    part: (i) => i.part_id,
    quantity: (i) => i.quantity,
    lot: (i) => i.lot_number ?? '',
    status: (i) => i.status,
    expiry: (i) => (i.expiry_date ? new Date(i.expiry_date).getTime() : 0),
  });

  return (
    <div className="flex flex-1 flex-col overflow-auto">
      {/* Location header */}
      <div className="border-b border-gray-200 bg-white px-6 py-4">
        {isLoading ? (
          <div className="h-6 w-48 animate-pulse rounded bg-gray-200" />
        ) : location ? (
          <div>
            <div className="flex items-center gap-3">
              <h2 className="text-lg font-semibold text-gray-900">
                {location.name}
              </h2>
              <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-600">
                {typeLabel(location.location_type)}
              </span>
              {location.temperature && (
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${temperatureStyle(location.temperature)}`}
                >
                  {location.temperature}
                </span>
              )}
            </div>
            {location.description && !editingDescription && (
              <div className="mt-1 text-sm text-gray-500">
                <MarkdownView value={location.description} />
              </div>
            )}
            {editingDescription ? (
              <div className="mt-2 space-y-2">
                <RichMarkdownEditor
                  value={pendingDescription}
                  onChange={setPendingDescription}
                  minHeight={100}
                  placeholder="Description… type [[ to link to a lab entity"
                />
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      descMutation.mutate({ description: pendingDescription })
                    }
                    disabled={descMutation.isPending}
                    className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                  >
                    {descMutation.isPending ? 'Saving…' : 'Save'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingDescription(false)}
                    disabled={descMutation.isPending}
                    className="rounded-lg border border-gray-300 px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-50"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => {
                  setPendingDescription(location.description || '');
                  setEditingDescription(true);
                }}
                className="mt-2 text-xs font-medium text-blue-600 hover:text-blue-800"
              >
                Edit description
              </button>
            )}
          </div>
        ) : null}
      </div>

      {/* Error banner */}
      {hasError && (
        <div className="m-4 rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch location contents. Make sure the API is running and
            you are authenticated.
          </p>
        </div>
      )}

      <div className="px-6 pt-4">
        <BacklinksPanel type="location" id={locationId} />
      </div>

      {/* Stock items table */}
      <div className="flex-1 overflow-auto p-6">
        <h3 className="mb-3 text-sm font-semibold text-gray-900">
          Contents{!isLoading && ` (${contents.length})`}
        </h3>
        {isLoading ? (
          <div className="py-8 text-center text-sm text-gray-400">
            Loading contents...
          </div>
        ) : contents.length === 0 ? (
          <div className="py-8 text-center text-sm text-gray-400">
            No stock items at this location.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-gray-200">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <SortHeader sortKey="part" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Part ID</SortHeader>
                  <SortHeader sortKey="quantity" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Quantity</SortHeader>
                  <SortHeader sortKey="lot" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Lot #</SortHeader>
                  <SortHeader sortKey="status" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Status</SortHeader>
                  <SortHeader sortKey="expiry" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Expiry</SortHeader>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 bg-white">
                {sortedRows.map((item) => (
                  <tr
                    key={item.id}
                    className="hover:bg-gray-50"
                  >
                    <td className="whitespace-nowrap px-4 py-3 text-sm font-mono text-gray-600">
                      {truncateId(item.part_id)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-900">
                      {item.quantity}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                      {item.lot_number ?? '--'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm">
                      <span
                        className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${statusStyle(item.status)}`}
                      >
                        {item.status.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">
                      {formatDate(item.expiry_date)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Locations page
// ---------------------------------------------------------------------------

export default function Locations() {
  const [selectedLocationId, setSelectedLocationId] = useState<string | null>(
    null,
  );

  const locationsQuery = useQuery({
    queryKey: ['locations'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Location[]>>('/locations');
      return res.data;
    },
  });

  const locations = locationsQuery.data?.data ?? [];
  const tree = buildTree(locations);
  const isLoading = locationsQuery.isLoading;
  const hasError = locationsQuery.error;

  return (
    <div className="flex h-full gap-0">
      {/* Location tree sidebar */}
      <div className="flex h-full w-72 shrink-0 flex-col border-r border-gray-200 bg-white">
        <div className="border-b border-gray-200 px-4 py-3">
          <h2 className="text-sm font-semibold text-gray-900">Locations</h2>
          <p className="text-xs text-gray-500">
            {!isLoading && `${locations.length} locations`}
          </p>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {isLoading ? (
            <div className="px-2 py-4 text-center text-xs text-gray-400">
              Loading...
            </div>
          ) : hasError ? (
            <div className="px-2 py-4 text-center text-xs text-amber-600">
              Unable to load locations. Check API connection.
            </div>
          ) : locations.length === 0 ? (
            <div className="px-2 py-4 text-center text-xs text-gray-400">
              No locations found.
            </div>
          ) : (
            tree.map((node) => (
              <LocationTreeItem
                key={node.id}
                node={node}
                depth={0}
                selectedId={selectedLocationId}
                onSelect={setSelectedLocationId}
              />
            ))
          )}
        </div>
      </div>

      {/* Contents panel */}
      <div className="flex flex-1 flex-col overflow-auto">
        {selectedLocationId ? (
          <ContentsPanel locationId={selectedLocationId} />
        ) : (
          <div className="flex flex-1 items-center justify-center">
            <div className="text-center">
              <p className="text-sm text-gray-500">
                Select a location from the tree to view its contents.
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
