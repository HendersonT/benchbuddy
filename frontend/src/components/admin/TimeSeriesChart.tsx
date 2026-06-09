import { useMemo } from 'react';
import {
  LineChart,
  Line,
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';

interface Series {
  name: string;
  points: [string, number | null][];
}

interface TimeSeriesChartProps {
  series: Series[];
  yFormat?: (v: number) => string;
  variant?: 'line' | 'stacked-area';
  height?: number;
}

const COLORS = ['#2563eb', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4'];

export default function TimeSeriesChart({
  series,
  yFormat,
  variant = 'line',
  height = 240,
}: TimeSeriesChartProps) {
  const data = useMemo(() => {
    const byTime = new Map<string, Record<string, number | null | string>>();
    for (const s of series) {
      for (const [t, v] of s.points) {
        const row = byTime.get(t) ?? { t };
        row[s.name] = v;
        byTime.set(t, row);
      }
    }
    return Array.from(byTime.values()).sort((a, b) =>
      String(a.t).localeCompare(String(b.t))
    );
  }, [series]);

  const ChartCmp = variant === 'stacked-area' ? AreaChart : LineChart;

  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center rounded-md border border-dashed border-gray-200 bg-gray-50 text-sm text-gray-500"
           style={{ height }}>
        Collecting data — chart will populate as samples accumulate.
      </div>
    );
  }

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <ChartCmp data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
          <XAxis
            dataKey="t"
            tick={{ fontSize: 11, fill: '#6b7280' }}
            tickFormatter={(t) => new Date(t).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          />
          <YAxis
            tick={{ fontSize: 11, fill: '#6b7280' }}
            tickFormatter={yFormat ?? ((v) => String(v))}
          />
          <Tooltip
            labelFormatter={(t) => new Date(String(t)).toLocaleString()}
            formatter={(v) => (yFormat ? yFormat(Number(v)) : v)}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          {series.map((s, i) =>
            variant === 'stacked-area' ? (
              <Area
                key={s.name}
                type="monotone"
                dataKey={s.name}
                stackId="1"
                stroke={COLORS[i % COLORS.length]}
                fill={COLORS[i % COLORS.length]}
                fillOpacity={0.5}
              />
            ) : (
              <Line
                key={s.name}
                type="monotone"
                dataKey={s.name}
                stroke={COLORS[i % COLORS.length]}
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            )
          )}
        </ChartCmp>
      </ResponsiveContainer>
    </div>
  );
}
