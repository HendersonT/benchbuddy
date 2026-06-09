import type { ExperimentMaterial } from '../../api/client';

export default function MaterialsTable({
  materials,
  isLoading,
}: {
  materials: ExperimentMaterial[];
  isLoading: boolean;
}) {
  if (isLoading) {
    return (
      <div className="py-4 text-center text-sm text-gray-400">Loading...</div>
    );
  }

  if (materials.length === 0) {
    return (
      <div className="py-4 text-center text-sm text-gray-400">
        No materials recorded for this experiment.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-gray-200">
        <thead className="bg-gray-50">
          <tr>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Part ID
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Planned
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Actual
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Unit
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Lot
            </th>
            <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
              Notes
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-100">
          {materials.map((mat) => {
            const deviation =
              mat.planned_quantity > 0 && mat.actual_quantity > 0
                ? Math.abs(mat.actual_quantity - mat.planned_quantity) /
                  mat.planned_quantity
                : 0;
            const hasDeviation = deviation > 0.1;

            return (
              <tr key={mat.id}>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-blue-600">
                  {mat.part_id.slice(0, 8)}...
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-900">
                  {mat.planned_quantity}
                </td>
                <td
                  className={`whitespace-nowrap px-4 py-3 text-sm font-medium ${
                    hasDeviation ? 'text-amber-600' : 'text-gray-900'
                  }`}
                >
                  {mat.actual_quantity}
                  {hasDeviation && ' *'}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                  {mat.unit}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                  {mat.lot_number ?? '--'}
                </td>
                <td className="px-4 py-3 text-sm text-gray-500">
                  {mat.notes || '--'}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
