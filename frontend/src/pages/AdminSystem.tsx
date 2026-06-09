import { useState } from 'react';
import { Navigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type {
  AdminSystemLive,
  AdminSystemHistory,
  AdminSystemStorage,
  AdminSystemStatus,
} from '../api/client';
import { useAuth } from '../hooks/useAuth';
import MetricCard from '../components/admin/MetricCard';
import TimeSeriesChart from '../components/admin/TimeSeriesChart';
import StorageDonut from '../components/admin/StorageDonut';
import StorageBuckets from '../components/admin/StorageBuckets';
import TableSizesPanel from '../components/admin/TableSizesPanel';
import WindowSelector from '../components/admin/WindowSelector';
import type { HistoryWindow } from '../components/admin/WindowSelector';

function fmtBytes(n: number | null | undefined): string {
  if (n == null) return '—';
  if (n >= 1e12) return `${(n / 1e12).toFixed(1)} TB`;
  if (n >= 1e9) return `${(n / 1e9).toFixed(1)} GB`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)} MB`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)} kB`;
  return `${n} B`;
}

function fmtPct(n: number | null | undefined): string {
  if (n == null) return '—';
  return `${n.toFixed(1)}%`;
}

export default function AdminSystem() {
  const { user } = useAuth();
  const [window, setWindow] = useState<HistoryWindow>('24h');

  const live = useQuery<{ data: AdminSystemLive }>({
    queryKey: ['admin-system-live'],
    queryFn: () => api.get('/admin/system/live').then((r) => r.data),
    refetchInterval: 15_000,
    enabled: user?.role === 'admin',
  });

  const cpuHistory = useQuery<{ data: AdminSystemHistory }>({
    queryKey: ['admin-system-history', 'cpu', window],
    queryFn: () => api.get(`/admin/system/history?window=${window}&metric=cpu`).then((r) => r.data),
    refetchInterval: 60_000,
    enabled: user?.role === 'admin',
  });

  const containerHistory = useQuery<{ data: AdminSystemHistory }>({
    queryKey: ['admin-system-history', 'containers', window],
    queryFn: () => api.get(`/admin/system/history?window=${window}&metric=containers`).then((r) => r.data),
    refetchInterval: 60_000,
    enabled: user?.role === 'admin',
  });

  const storage = useQuery<{ data: AdminSystemStorage }>({
    queryKey: ['admin-system-storage'],
    queryFn: () => api.get('/admin/system/storage').then((r) => r.data),
    refetchInterval: 60_000,
    enabled: user?.role === 'admin',
  });

  const status = useQuery<{ data: AdminSystemStatus }>({
    queryKey: ['admin-system-status'],
    queryFn: () => api.get('/admin/system/status').then((r) => r.data),
    refetchInterval: 60_000,
    enabled: user?.role === 'admin',
  });

  if (!user || user.role !== 'admin') {
    return <Navigate to="/" replace />;
  }

  const liveData = live.data?.data;
  const storageData = storage.data?.data;
  const statusData = status.data?.data;

  const memTotal = liveData?.host.mem_total_bytes ?? 0;
  const memUsed = liveData?.host.mem_used_bytes ?? 0;
  const memPct = memTotal > 0 ? (memUsed / memTotal) * 100 : null;

  const diskPct = storageData && storageData.disk_total_bytes > 0
    ? (storageData.disk_used_bytes / storageData.disk_total_bytes) * 100
    : null;

  const samplerTone = statusData?.running ? 'good' : 'bad';
  const samplerErrors = statusData ? Object.entries(statusData.reader_errors) : [];

  return (
    <div className="mx-auto max-w-5xl space-y-6 py-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-gray-900">Admin · System</h1>
        <div className="flex items-center gap-3">
          <WindowSelector value={window} onChange={setWindow} />
          <button
            onClick={() => {
              live.refetch(); cpuHistory.refetch(); containerHistory.refetch();
              storage.refetch(); status.refetch();
            }}
            className="rounded-md border border-gray-300 bg-white px-3 py-1 text-sm hover:bg-gray-50"
          >
            Refresh
          </button>
        </div>
      </div>

      {samplerErrors.length > 0 && (
        <div className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <div className="font-medium">Some metrics are unavailable:</div>
          <ul className="mt-1 list-disc pl-5">
            {samplerErrors.map(([r, msg]) => <li key={r}><span className="font-mono">{r}</span>: {msg}</li>)}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="CPU"
          value={fmtPct(liveData?.host.cpu_percent ?? null)}
          subValue={`load ${liveData?.host.load_1?.toFixed(2) ?? '—'}`}
        />
        <MetricCard
          title="RAM"
          value={`${fmtBytes(memUsed)} / ${fmtBytes(memTotal)}`}
          subValue={memPct != null ? `${memPct.toFixed(0)}%` : '—'}
        />
        <MetricCard
          title="Disk"
          value={
            storageData
              ? `${fmtBytes(storageData.disk_used_bytes)} / ${fmtBytes(storageData.disk_total_bytes)}`
              : '—'
          }
          subValue={diskPct != null ? `${diskPct.toFixed(0)}%` : '—'}
        />
        <MetricCard
          title="Sampler"
          value={statusData?.running ? 'OK' : 'Stopped'}
          subValue={
            statusData?.last_sample_at
              ? `last ${new Date(statusData.last_sample_at).toLocaleTimeString()}`
              : 'no samples yet'
          }
          tone={samplerTone}
        />
      </div>

      <section className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <h2 className="mb-2 text-sm font-semibold text-gray-700">CPU over time (%)</h2>
        <TimeSeriesChart
          series={cpuHistory.data?.data.series ?? []}
          yFormat={(v) => `${v.toFixed(0)}%`}
        />
      </section>

      <section className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <h2 className="mb-2 text-sm font-semibold text-gray-700">Per-container CPU over time (%)</h2>
        <TimeSeriesChart
          series={containerHistory.data?.data.series ?? []}
          variant="stacked-area"
          yFormat={(v) => `${v.toFixed(0)}%`}
        />
      </section>

      <section className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold text-gray-700">Storage</h2>
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div>
            <StorageDonut
              usedBytes={storageData?.disk_used_bytes ?? 0}
              freeBytes={storageData?.disk_free_bytes ?? 0}
            />
          </div>
          <div>
            <StorageBuckets buckets={(() => {
              const buckets = { ...(storageData?.breakdown.buckets ?? {}) };
              if (storageData) {
                const known = Object.values(buckets).reduce((a, b) => a + b, 0);
                const other = Math.max(0, storageData.disk_used_bytes - known);
                if (other > 0) buckets['other (system, logs, etc.)'] = other;
              }
              return buckets;
            })()} />
          </div>
        </div>
      </section>

      <section className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold text-gray-700">Top DB tables by size</h2>
        <TableSizesPanel tables={storageData?.top_tables ?? []} />
      </section>
    </div>
  );
}
