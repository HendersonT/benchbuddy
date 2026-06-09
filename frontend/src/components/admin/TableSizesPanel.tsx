import type { TableSizeOut } from '../../api/client';

interface TableSizesPanelProps {
  tables: TableSizeOut[];
}

function fmtBytes(n: number): string {
  if (n >= 1e12) return `${(n / 1e12).toFixed(1)} TB`;
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)} GB`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)} MB`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)} kB`;
  return `${n} B`;
}

export default function TableSizesPanel({ tables }: TableSizesPanelProps) {
  if (tables.length === 0) {
    return <div className="text-sm text-gray-500">No tables reported.</div>;
  }
  return (
    <table className="w-full text-sm">
      <thead className="border-b border-gray-200 text-xs uppercase tracking-wide text-gray-500">
        <tr>
          <th className="py-2 text-left font-medium">Table</th>
          <th className="py-2 text-right font-medium">Size</th>
          <th className="py-2 text-right font-medium">Rows (est)</th>
        </tr>
      </thead>
      <tbody>
        {tables.map((t) => (
          <tr key={t.name} className="border-b border-gray-100">
            <td className="py-1.5 font-mono text-gray-800">{t.name}</td>
            <td className="py-1.5 text-right font-mono text-gray-900">{fmtBytes(t.size_bytes)}</td>
            <td className="py-1.5 text-right font-mono text-gray-700">{t.row_estimate.toLocaleString()}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
