import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import api from '../api/client';
import type {
  ApiResponse,
  SpendingSummary,
  ReorderSuggestion,
  FundingSource,
  BudgetAllocation,
} from '../api/client';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const CHART_COLORS = [
  '#3B82F6',
  '#10B981',
  '#F59E0B',
  '#EF4444',
  '#8B5CF6',
  '#EC4899',
];

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatCurrency(value: number): string {
  return '$' + value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function formatCurrencyShort(value: number): string {
  if (value >= 1_000_000) return '$' + (value / 1_000_000).toFixed(1) + 'M';
  if (value >= 1_000) return '$' + (value / 1_000).toFixed(1) + 'k';
  return '$' + value.toFixed(0);
}

function formatDate(iso: string | null): string {
  if (!iso) return '--';
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    active: 'bg-green-100 text-green-800',
    exhausted: 'bg-red-100 text-red-800',
    expired: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[status] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {status}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Data fetching hooks
// ---------------------------------------------------------------------------

function useSpendingByCategory(periodStart?: string, periodEnd?: string) {
  return useQuery({
    queryKey: ['spending', 'category', periodStart, periodEnd],
    queryFn: async () => {
      const params: Record<string, string> = { group_by: 'category' };
      if (periodStart) params.period_start = periodStart;
      if (periodEnd) params.period_end = periodEnd;
      const res = await api.get<ApiResponse<SpendingSummary[]>>(
        '/spending/summary',
        { params },
      );
      return res.data;
    },
  });
}

function useSpendingByMonth(periodStart?: string, periodEnd?: string) {
  return useQuery({
    queryKey: ['spending', 'month', periodStart, periodEnd],
    queryFn: async () => {
      const params: Record<string, string> = { group_by: 'month' };
      if (periodStart) params.period_start = periodStart;
      if (periodEnd) params.period_end = periodEnd;
      const res = await api.get<ApiResponse<Record<string, unknown>[]>>(
        '/spending/summary',
        { params },
      );
      // Transform {month, total} → {group_name, total} with formatted month label
      const items = (res.data?.data ?? []).map((item) => ({
        group_id: String(item.month ?? ''),
        group_name: item.month
          ? new Date(String(item.month)).toLocaleDateString('en-US', { month: 'short', year: '2-digit' })
          : '--',
        total: Number(item.total ?? 0),
      }));
      return { data: items, meta: res.data?.meta, errors: res.data?.errors };
    },
  });
}

function useSpendingBySupplier(periodStart?: string, periodEnd?: string) {
  return useQuery({
    queryKey: ['spending', 'supplier', periodStart, periodEnd],
    queryFn: async () => {
      const params: Record<string, string> = { group_by: 'supplier' };
      if (periodStart) params.period_start = periodStart;
      if (periodEnd) params.period_end = periodEnd;
      const res = await api.get<ApiResponse<SpendingSummary[]>>(
        '/spending/summary',
        { params },
      );
      return res.data;
    },
  });
}

function useReorderSuggestions() {
  return useQuery({
    queryKey: ['reorder-suggestions'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ReorderSuggestion[]>>(
        '/reorder-suggestions',
      );
      return res.data;
    },
  });
}

function useFundingSources() {
  return useQuery({
    queryKey: ['funding-sources'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<FundingSource[]>>(
        '/funding-sources',
      );
      return res.data;
    },
  });
}

function useFundingSourceAllocations(sourceId: string | null) {
  return useQuery({
    queryKey: ['funding-source-allocations', sourceId],
    queryFn: async () => {
      if (!sourceId) return { data: [], meta: { has_more: false }, errors: [] };
      const res = await api.get<ApiResponse<BudgetAllocation[]>>(
        `/funding-sources/${sourceId}/allocations`,
      );
      return res.data;
    },
    enabled: !!sourceId,
  });
}

// ---------------------------------------------------------------------------
// Chart section components
// ---------------------------------------------------------------------------

function ChartCard({
  title,
  subtitle,
  children,
  isLoading,
  isEmpty,
  emptyMessage,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  isLoading: boolean;
  isEmpty: boolean;
  emptyMessage?: string;
}) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
      <div className="border-b border-gray-200 px-5 py-4">
        <h2 className="text-lg font-semibold text-gray-900">{title}</h2>
        {subtitle && <p className="text-sm text-gray-500">{subtitle}</p>}
      </div>
      <div className="p-5">
        {isLoading ? (
          <div className="flex h-64 items-center justify-center text-sm text-gray-400">
            Loading...
          </div>
        ) : isEmpty ? (
          <div className="flex h-64 items-center justify-center text-sm text-gray-400">
            {emptyMessage ?? 'No data available.'}
          </div>
        ) : (
          children
        )}
      </div>
    </div>
  );
}

function SpendingByCategoryChart({ data }: { data: SpendingSummary[] }) {
  const [showLabels, setShowLabels] = useState(true);
  const [topN, setTopN] = useState(10);

  // Sort by total descending, take top N, group the rest as "Other"
  const sorted = [...data].sort((a, b) => b.total - a.total);
  const visible = sorted.slice(0, topN);
  const otherTotal = sorted.slice(topN).reduce((sum, item) => sum + item.total, 0);
  const chartData =
    otherTotal > 0
      ? [...visible, { group_id: 'other', group_name: 'Other', total: otherTotal }]
      : visible;

  return (
    <div>
      {/* Controls */}
      <div className="mb-3 flex flex-wrap items-center gap-4 text-sm">
        <label className="flex items-center gap-1.5 text-gray-600">
          <input
            type="checkbox"
            checked={showLabels}
            onChange={(e) => setShowLabels(e.target.checked)}
            className="rounded border-gray-300"
          />
          Show labels
        </label>
        <label className="flex items-center gap-1.5 text-gray-600">
          Show top
          <select
            value={topN}
            onChange={(e) => setTopN(Number(e.target.value))}
            className="rounded border-gray-300 px-2 py-1 text-sm"
          >
            <option value={5}>5</option>
            <option value={10}>10</option>
            <option value={15}>15</option>
            <option value={25}>All ({data.length})</option>
          </select>
          categories
        </label>
      </div>

      <div className="h-80">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              dataKey="total"
              nameKey="group_name"
              cx="50%"
              cy="50%"
              outerRadius={110}
              label={
                showLabels
                  ? (props) => {
                      // eslint-disable-next-line @typescript-eslint/no-explicit-any
                      const p = props as any;
                      const name = String(p.group_name ?? p.name ?? '');
                      const value = Number(p.total ?? p.value ?? 0);
                      // Truncate long category names
                      const shortName = name.length > 20 ? name.slice(0, 18) + '…' : name;
                      return `${shortName}: ${formatCurrencyShort(value)}`;
                    }
                  : false
              }
            >
              {chartData.map((_entry, index) => (
                <Cell
                  key={`cell-${index}`}
                  fill={CHART_COLORS[index % CHART_COLORS.length]}
                />
              ))}
            </Pie>
            <Tooltip
              formatter={(value) => formatCurrency(Number(value))}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function SpendingByMonthChart({ data }: { data: SpendingSummary[] }) {
  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="group_name" tick={{ fontSize: 12 }} />
          <YAxis
            tickFormatter={(val: number) => formatCurrencyShort(val)}
            tick={{ fontSize: 12 }}
          />
          <Tooltip formatter={(value) => formatCurrency(Number(value))} />
          <Line
            type="monotone"
            dataKey="total"
            name="Spending"
            stroke="#3B82F6"
            strokeWidth={2}
            dot={{ r: 4, fill: '#3B82F6' }}
            activeDot={{ r: 6 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function TopSuppliersChart({ data }: { data: SpendingSummary[] }) {
  // Take top 10 by total, sorted descending
  const sorted = [...data]
    .sort((a, b) => b.total - a.total)
    .slice(0, 10);

  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={sorted}
          layout="vertical"
          margin={{ top: 5, right: 20, left: 10, bottom: 5 }}
        >
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis
            type="number"
            tickFormatter={(val: number) => formatCurrencyShort(val)}
            tick={{ fontSize: 12 }}
          />
          <YAxis
            type="category"
            dataKey="group_name"
            width={140}
            tick={{ fontSize: 11 }}
          />
          <Tooltip formatter={(value) => formatCurrency(Number(value))} />
          <Bar dataKey="total" name="Total Spend" fill="#3B82F6" radius={[0, 4, 4, 0]}>
            {sorted.map((_entry, index) => (
              <Cell
                key={`cell-${index}`}
                fill={CHART_COLORS[index % CHART_COLORS.length]}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Reorder Suggestions Table
// ---------------------------------------------------------------------------

function ReorderSuggestionsTable({
  data,
  isLoading,
}: {
  data: ReorderSuggestion[];
  isLoading: boolean;
}) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
      <div className="border-b border-gray-200 px-5 py-4">
        <h2 className="text-lg font-semibold text-gray-900">
          Reorder Suggestions
        </h2>
        <p className="text-sm text-gray-500">
          Parts below reorder threshold with burn rate analysis
        </p>
      </div>
      <div className="overflow-x-auto">
        {isLoading ? (
          <div className="px-5 py-12 text-center text-sm text-gray-400">
            Loading...
          </div>
        ) : data.length === 0 ? (
          <div className="px-5 py-12 text-center text-sm text-gray-400">
            No parts currently need reordering.
          </div>
        ) : (
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-5 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">
                  Part
                </th>
                <th className="px-5 py-3 text-right text-xs font-medium uppercase tracking-wider text-gray-500">
                  Current Stock
                </th>
                <th className="px-5 py-3 text-right text-xs font-medium uppercase tracking-wider text-gray-500">
                  Threshold
                </th>
                <th className="px-5 py-3 text-right text-xs font-medium uppercase tracking-wider text-gray-500">
                  Burn Rate
                </th>
                <th className="px-5 py-3 text-right text-xs font-medium uppercase tracking-wider text-gray-500">
                  Projected Stockout
                </th>
                <th className="px-5 py-3 text-right text-xs font-medium uppercase tracking-wider text-gray-500">
                  Action
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 bg-white">
              {data.map((item) => (
                <tr key={item.part_id} className="hover:bg-gray-50">
                  <td className="whitespace-nowrap px-5 py-3">
                    <div>
                      <p className="text-sm font-medium text-gray-900">
                        {item.name}
                      </p>
                      <p className="text-xs text-gray-500">{item.ipn}</p>
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-5 py-3 text-right">
                    <span
                      className={`text-sm font-medium ${
                        item.current_stock <= 0
                          ? 'text-red-600'
                          : item.current_stock < item.reorder_threshold
                            ? 'text-amber-600'
                            : 'text-gray-900'
                      }`}
                    >
                      {item.current_stock} {item.units}
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-5 py-3 text-right text-sm text-gray-500">
                    {item.reorder_threshold} {item.units}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3 text-right text-sm text-gray-500">
                    {item.burn_rate_per_day > 0
                      ? `${item.burn_rate_per_day.toFixed(2)} / day`
                      : '--'}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3 text-right">
                    {item.projected_stockout_date ? (
                      <span
                        className={`text-sm font-medium ${
                          new Date(item.projected_stockout_date) <= new Date()
                            ? 'text-red-600'
                            : 'text-amber-600'
                        }`}
                      >
                        {formatDate(item.projected_stockout_date)}
                      </span>
                    ) : (
                      <span className="text-sm text-gray-400">--</span>
                    )}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3 text-right">
                    <Link
                      to={`/inventory/${item.part_id}`}
                      className="text-sm font-medium text-blue-600 hover:text-blue-800"
                    >
                      View Part
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Funding Sources Section
// ---------------------------------------------------------------------------

function FundingSourceCard({ source }: { source: FundingSource }) {
  const allocationsQuery = useFundingSourceAllocations(source.id);
  const allocations = allocationsQuery.data?.data ?? [];
  const totalAllocated = allocations.reduce((sum, a) => sum + a.amount, 0);
  const percentAllocated =
    source.total_amount > 0
      ? Math.min((totalAllocated / source.total_amount) * 100, 100)
      : 0;

  return (
    <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between">
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-sm font-semibold text-gray-900">
            {source.name}
          </h3>
          <p className="mt-1 text-xs text-gray-500">
            {formatDate(source.start_date)} &ndash;{' '}
            {formatDate(source.end_date)}
          </p>
        </div>
        <StatusBadge status={source.status} />
      </div>

      <div className="mt-4">
        <div className="flex items-baseline justify-between">
          <span className="text-2xl font-bold text-gray-900">
            {formatCurrency(source.total_amount)}
          </span>
          <span className="text-xs text-gray-500">
            {formatCurrency(totalAllocated)} allocated
          </span>
        </div>

        {/* Progress bar */}
        <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-gray-100">
          <div
            className={`h-full rounded-full transition-all ${
              percentAllocated >= 90
                ? 'bg-red-500'
                : percentAllocated >= 70
                  ? 'bg-amber-500'
                  : 'bg-blue-500'
            }`}
            style={{ width: `${percentAllocated}%` }}
          />
        </div>
        <p className="mt-1 text-right text-xs text-gray-400">
          {percentAllocated.toFixed(0)}% allocated
        </p>
      </div>

      {allocations.length > 0 && (
        <div className="mt-3 space-y-1 border-t border-gray-100 pt-3">
          {allocations.map((alloc) => (
            <div
              key={alloc.id}
              className="flex items-center justify-between text-xs"
            >
              <span className="text-gray-600">{alloc.category}</span>
              <span className="font-medium text-gray-900">
                {formatCurrency(alloc.amount)}
              </span>
            </div>
          ))}
        </div>
      )}

      {source.notes && (
        <p className="mt-3 truncate text-xs text-gray-400">{source.notes}</p>
      )}
    </div>
  );
}

function FundingSourcesSection({
  data,
  isLoading,
}: {
  data: FundingSource[];
  isLoading: boolean;
}) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
      <div className="border-b border-gray-200 px-5 py-4">
        <h2 className="text-lg font-semibold text-gray-900">
          Funding Sources
        </h2>
        <p className="text-sm text-gray-500">
          Grants and budget tracking
        </p>
      </div>
      <div className="p-5">
        {isLoading ? (
          <div className="flex h-32 items-center justify-center text-sm text-gray-400">
            Loading...
          </div>
        ) : data.length === 0 ? (
          <div className="flex h-32 items-center justify-center text-sm text-gray-400">
            No funding sources configured.
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
            {data.map((source) => (
              <FundingSourceCard key={source.id} source={source} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Summary stat cards
// ---------------------------------------------------------------------------

function SpendingSummaryStats({
  categoryData,
  supplierData,
  isLoading,
}: {
  categoryData: SpendingSummary[];
  supplierData: SpendingSummary[];
  isLoading: boolean;
}) {
  const totalSpend = categoryData.reduce((sum, item) => sum + item.total, 0);
  const categoryCount = categoryData.length;
  const supplierCount = supplierData.length;

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
      <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
        <p className="text-sm font-medium text-gray-500">Total Spending</p>
        <p className="mt-1 text-2xl font-semibold text-gray-900">
          {isLoading ? '--' : formatCurrency(totalSpend)}
        </p>
      </div>
      <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
        <p className="text-sm font-medium text-gray-500">Categories</p>
        <p className="mt-1 text-2xl font-semibold text-gray-900">
          {isLoading ? '--' : categoryCount}
        </p>
      </div>
      <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
        <p className="text-sm font-medium text-gray-500">Active Suppliers</p>
        <p className="mt-1 text-2xl font-semibold text-gray-900">
          {isLoading ? '--' : supplierCount}
        </p>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Date range filter
// ---------------------------------------------------------------------------

function DateRangeFilter({
  periodStart,
  periodEnd,
  onStartChange,
  onEndChange,
}: {
  periodStart: string;
  periodEnd: string;
  onStartChange: (val: string) => void;
  onEndChange: (val: string) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <label className="text-sm font-medium text-gray-700">Date Range:</label>
      <input
        type="date"
        value={periodStart}
        onChange={(e) => onStartChange(e.target.value)}
        className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
      />
      <span className="text-sm text-gray-400">to</span>
      <input
        type="date"
        value={periodEnd}
        onChange={(e) => onEndChange(e.target.value)}
        className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
      />
      {(periodStart || periodEnd) && (
        <button
          onClick={() => {
            onStartChange('');
            onEndChange('');
          }}
          className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-50"
        >
          Clear
        </button>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function SpendingDashboard() {
  const [periodStart, setPeriodStart] = useState('');
  const [periodEnd, setPeriodEnd] = useState('');

  const startParam = periodStart || undefined;
  const endParam = periodEnd || undefined;

  const categoryQuery = useSpendingByCategory(startParam, endParam);
  const monthQuery = useSpendingByMonth(startParam, endParam);
  const supplierQuery = useSpendingBySupplier(startParam, endParam);
  const reorderQuery = useReorderSuggestions();
  const fundingQuery = useFundingSources();

  const categoryData = categoryQuery.data?.data ?? [];
  const monthData = monthQuery.data?.data ?? [];
  const supplierData = supplierQuery.data?.data ?? [];
  const reorderData = reorderQuery.data?.data ?? [];
  const fundingData = fundingQuery.data?.data ?? [];

  const chartsLoading =
    categoryQuery.isLoading || monthQuery.isLoading || supplierQuery.isLoading;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">
            Spending Dashboard
          </h1>
          <p className="text-sm text-gray-500">
            Lab spending analytics, budget tracking, and reorder suggestions
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="rounded-lg border border-gray-200 bg-white px-5 py-3 shadow-sm">
        <DateRangeFilter
          periodStart={periodStart}
          periodEnd={periodEnd}
          onStartChange={setPeriodStart}
          onEndChange={setPeriodEnd}
        />
      </div>

      {/* Error banner */}
      {(categoryQuery.error || monthQuery.error || supplierQuery.error) && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Some spending data could not be loaded. Charts may show partial
            results.
          </p>
        </div>
      )}

      {/* Summary Stats */}
      <SpendingSummaryStats
        categoryData={categoryData}
        supplierData={supplierData}
        isLoading={chartsLoading}
      />

      {/* Charts grid: 2 columns on large screens */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Spending by Category */}
        <ChartCard
          title="Spending by Category"
          subtitle="Breakdown across purchase categories"
          isLoading={categoryQuery.isLoading}
          isEmpty={categoryData.length === 0}
          emptyMessage="No category spending data for the selected period."
        >
          <SpendingByCategoryChart data={categoryData} />
        </ChartCard>

        {/* Spending by Month */}
        <ChartCard
          title="Monthly Spending Trend"
          subtitle="Spending over time"
          isLoading={monthQuery.isLoading}
          isEmpty={monthData.length === 0}
          emptyMessage="No monthly spending data for the selected period."
        >
          <SpendingByMonthChart data={monthData} />
        </ChartCard>
      </div>

      {/* Top Suppliers - full width */}
      <ChartCard
        title="Top Suppliers by Spend"
        subtitle="Top 10 suppliers ranked by total purchase order value"
        isLoading={supplierQuery.isLoading}
        isEmpty={supplierData.length === 0}
        emptyMessage="No supplier spending data for the selected period."
      >
        <TopSuppliersChart data={supplierData} />
      </ChartCard>

      {/* Reorder Suggestions */}
      <ReorderSuggestionsTable
        data={reorderData}
        isLoading={reorderQuery.isLoading}
      />

      {/* Funding Sources */}
      <FundingSourcesSection
        data={fundingData}
        isLoading={fundingQuery.isLoading}
      />
    </div>
  );
}
