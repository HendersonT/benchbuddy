import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';

interface StorageDonutProps {
  usedBytes: number;
  freeBytes: number;
}

function fmtBytes(n: number): string {
  if (n >= 1e12) return `${(n / 1e12).toFixed(1)} TB`;
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)} GB`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)} MB`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)} kB`;
  return `${n} B`;
}

export default function StorageDonut({ usedBytes, freeBytes }: StorageDonutProps) {
  const total = usedBytes + freeBytes;
  const pct = total > 0 ? Math.round((usedBytes / total) * 100) : 0;
  const data = [
    { name: 'Used', value: usedBytes },
    { name: 'Free', value: freeBytes },
  ];
  return (
    <div className="relative" style={{ width: '100%', height: 200 }}>
      <ResponsiveContainer>
        <PieChart>
          <Pie data={data} cx="50%" cy="50%" innerRadius={60} outerRadius={80}
               paddingAngle={2} dataKey="value">
            <Cell fill="#2563eb" />
            <Cell fill="#e5e7eb" />
          </Pie>
          <Tooltip formatter={(v) => fmtBytes(Number(v))} />
        </PieChart>
      </ResponsiveContainer>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
        <div className="text-2xl font-semibold text-gray-900">{pct}%</div>
        <div className="text-xs text-gray-500">used</div>
      </div>
    </div>
  );
}
