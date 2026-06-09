import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Location, StockItem } from '../api/client';

function TemperatureBadge({ temp }: { temp: string | null }) {
  if (!temp) return null;
  const styles: Record<string, string> = {
    RT: 'bg-gray-100 text-gray-800',
    '4C': 'bg-blue-100 text-blue-800',
    '-20C': 'bg-indigo-100 text-indigo-800',
    '-80C': 'bg-purple-100 text-purple-800',
    LN2: 'bg-cyan-100 text-cyan-800',
  };
  const cls = styles[temp] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${cls}`}
    >
      {temp}
    </span>
  );
}

export default function FreezerMap() {
  const [selectedLocationId, setSelectedLocationId] = useState<string | null>(
    null,
  );

  // Load all locations
  const locationsQuery = useQuery({
    queryKey: ['locations-tree'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Location[]>>('/locations');
      return res.data;
    },
  });

  // Load contents of selected location
  const contentsQuery = useQuery({
    queryKey: ['location-contents', selectedLocationId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<StockItem[]>>(
        `/locations/${selectedLocationId}`,
      );
      return res.data;
    },
    enabled: !!selectedLocationId,
  });

  // Load grid if available
  const gridQuery = useQuery({
    queryKey: ['location-grid', selectedLocationId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<(StockItem | null)[][]>>(
        `/locations/${selectedLocationId}/grid`,
      );
      return res.data;
    },
    enabled: !!selectedLocationId,
  });

  const locations = locationsQuery.data?.data ?? [];
  const grid = gridQuery.data?.data;
  const contents = contentsQuery.data?.data;

  // Find freezer-type locations (freezer, box)
  const freezerLocations = locations.filter(
    (l) =>
      l.location_type === 'freezer' ||
      l.location_type === 'box' ||
      l.location_type === 'rack' ||
      l.location_type === 'shelf',
  );

  const selectedLocation = locations.find((l) => l.id === selectedLocationId);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Freezer Map</h1>
        <p className="text-sm text-gray-500">
          Visual grid view of freezer and box locations
        </p>
      </div>

      {/* Location selector */}
      <div>
        <label className="mb-1 block text-sm font-medium text-gray-700">
          Select Location
        </label>
        <select
          value={selectedLocationId ?? ''}
          onChange={(e) =>
            setSelectedLocationId(e.target.value || null)
          }
          className="max-w-sm rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          <option value="">-- Select a location --</option>
          {freezerLocations.map((loc) => (
            <option key={loc.id} value={loc.id}>
              {loc.name} ({loc.location_type})
              {loc.temperature ? ` [${loc.temperature}]` : ''}
            </option>
          ))}
        </select>
      </div>

      {locationsQuery.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Unable to fetch locations.
          </p>
        </div>
      )}

      {/* Selected location info */}
      {selectedLocation && (
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-semibold text-gray-900">
              {selectedLocation.name}
            </h2>
            <TemperatureBadge temp={selectedLocation.temperature} />
            <span className="text-xs text-gray-400">
              {selectedLocation.location_type}
            </span>
          </div>
          {selectedLocation.description && (
            <p className="mt-1 text-sm text-gray-500">
              {selectedLocation.description}
            </p>
          )}
        </div>
      )}

      {/* Grid view */}
      {selectedLocationId && grid && grid.length > 0 && (
        <div>
          <h3 className="mb-2 text-sm font-semibold text-gray-900">
            Grid View
          </h3>
          <div className="overflow-x-auto">
            <div className="inline-block rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
              {grid.map((row, rowIdx) => (
                <div key={rowIdx} className="flex gap-1">
                  {row.map((cell, colIdx) => (
                    <div
                      key={colIdx}
                      className={`flex h-14 w-14 items-center justify-center rounded border text-xs ${
                        cell
                          ? 'border-blue-300 bg-blue-50 text-blue-700 cursor-pointer hover:bg-blue-100'
                          : 'border-gray-200 bg-gray-50 text-gray-300'
                      }`}
                      title={
                        cell
                          ? `Qty: ${cell.quantity}${cell.lot_number ? ` | Lot: ${cell.lot_number}` : ''}`
                          : `Empty (${rowIdx + 1},${colIdx + 1})`
                      }
                    >
                      {cell ? (
                        <span className="truncate px-1 font-medium">
                          {cell.id.slice(0, 4)}
                        </span>
                      ) : (
                        <span>
                          {rowIdx + 1},{colIdx + 1}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Contents list fallback */}
      {selectedLocationId && contents && (
        <div>
          <h3 className="mb-2 text-sm font-semibold text-gray-900">
            Contents
          </h3>
          {contentsQuery.isLoading ? (
            <div className="py-4 text-center text-sm text-gray-400">
              Loading...
            </div>
          ) : Array.isArray(contents) && contents.length === 0 ? (
            <div className="rounded-lg border border-gray-200 bg-white p-8 text-center text-sm text-gray-400 shadow-sm">
              This location is empty.
            </div>
          ) : Array.isArray(contents) ? (
            <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
              <div className="divide-y divide-gray-100">
                {contents.map((item: StockItem) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between px-4 py-3 hover:bg-gray-50"
                  >
                    <div>
                      <p className="text-sm font-medium text-gray-900">
                        {item.id.slice(0, 8)}...
                      </p>
                      <p className="text-xs text-gray-400">
                        {item.lot_number ? `Lot: ${item.lot_number}` : 'No lot'}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-sm text-gray-900">
                        Qty: {item.quantity}
                      </p>
                      <span
                        className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
                          item.status === 'in_stock'
                            ? 'bg-green-100 text-green-800'
                            : item.status === 'expired'
                              ? 'bg-red-100 text-red-800'
                              : 'bg-gray-100 text-gray-800'
                        }`}
                      >
                        {item.status}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      )}

      {!selectedLocationId && (
        <div className="py-12 text-center text-sm text-gray-400">
          Select a location to view its contents.
        </div>
      )}
    </div>
  );
}
