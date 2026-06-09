import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { wikiApi } from '../../api/client';
import { urlForEntity } from '../../utils/entityRoutes';

const TYPE_BADGE: Record<string, string> = {
  experiment: 'bg-blue-100 text-blue-700',
  project: 'bg-purple-100 text-purple-700',
  protocol: 'bg-amber-100 text-amber-700',
  reference: 'bg-green-100 text-green-700',
  file: 'bg-gray-100 text-gray-600',
  journal: 'bg-indigo-100 text-indigo-700',
  plasmid: 'bg-emerald-100 text-emerald-700',
  part: 'bg-cyan-100 text-cyan-700',
  primer: 'bg-teal-100 text-teal-700',
  equipment: 'bg-orange-100 text-orange-700',
  person: 'bg-pink-100 text-pink-700',
  supplier: 'bg-yellow-100 text-yellow-700',
  location: 'bg-stone-100 text-stone-700',
  collection: 'bg-lime-100 text-lime-700',
  order: 'bg-rose-100 text-rose-700',
  purchase_order: 'bg-fuchsia-100 text-fuchsia-700',
  chore: 'bg-sky-100 text-sky-700',
  checklist: 'bg-violet-100 text-violet-700',
};

export interface BacklinksPanelProps {
  type: string;
  id: string;
  title?: string;
}

export function BacklinksPanel({ type, id, title }: BacklinksPanelProps) {
  const { data, isLoading } = useQuery({
    queryKey: ['wiki-backlinks', type, id],
    queryFn: async () => (await wikiApi.backlinks(type, id)).data.data,
  });

  if (isLoading) return null;
  const rows = data ?? [];
  if (rows.length === 0) return null;

  return (
    <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
      <h2 className="mb-3 text-lg font-semibold text-gray-900">
        {title ?? 'Linked from'}
      </h2>
      <ul className="space-y-1">
        {rows.map((row) => {
          const href = urlForEntity(row.source_type, row.source_id);
          const badge = TYPE_BADGE[row.source_type] ?? 'bg-gray-100 text-gray-600';
          const inner = (
            <>
              <span
                className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium capitalize ${badge}`}
              >
                {row.source_type}
              </span>
              <span className="text-sm text-gray-800">{row.source_name}</span>
            </>
          );
          return (
            <li
              key={`${row.source_type}-${row.source_id}`}
              className="flex items-center gap-2"
            >
              {href ? (
                <Link to={href} className="flex items-center gap-2 hover:underline">
                  {inner}
                </Link>
              ) : (
                inner
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
