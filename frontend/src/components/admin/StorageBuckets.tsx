
interface StorageBucketsProps {
  buckets: Record<string, number>;
}

function fmtBytes(n: number): string {
  if (n >= 1e12) return `${(n / 1e12).toFixed(1)} TB`;
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)} GB`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)} MB`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)} kB`;
  return `${n} B`;
}

export default function StorageBuckets({ buckets }: StorageBucketsProps) {
  const entries = Object.entries(buckets).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) {
    return <div className="text-sm text-gray-500">No buckets reported.</div>;
  }
  const max = entries[0][1] || 1;
  return (
    <div className="space-y-2">
      {entries.map(([name, size]) => {
        const pct = Math.max(2, (size / max) * 100);
        return (
          <div key={name}>
            <div className="flex items-baseline justify-between text-sm">
              <span className="text-gray-700">{name}</span>
              <span className="font-mono text-gray-900">{fmtBytes(size)}</span>
            </div>
            <div className="h-2 w-full rounded bg-gray-100">
              <div className="h-full rounded bg-blue-500" style={{ width: `${pct}%` }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}
