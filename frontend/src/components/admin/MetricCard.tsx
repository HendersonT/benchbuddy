import React from 'react';

interface MetricCardProps {
  title: string;
  value: React.ReactNode;
  subValue?: React.ReactNode;
  tone?: 'default' | 'good' | 'warn' | 'bad';
}

const toneClass: Record<NonNullable<MetricCardProps['tone']>, string> = {
  default: 'border-gray-200',
  good: 'border-green-300',
  warn: 'border-amber-300',
  bad: 'border-red-300',
};

export default function MetricCard({ title, value, subValue, tone = 'default' }: MetricCardProps) {
  return (
    <div className={`rounded-lg border bg-white px-4 py-3 shadow-sm ${toneClass[tone]}`}>
      <div className="text-xs font-medium uppercase tracking-wide text-gray-500">{title}</div>
      <div className="mt-1 text-2xl font-semibold text-gray-900">{value}</div>
      {subValue !== undefined && (
        <div className="mt-1 text-xs text-gray-600">{subValue}</div>
      )}
    </div>
  );
}
