import type { SortState } from '../../hooks/useSortableTable';

interface SortHeaderProps<K extends string> {
  sortKey: K;
  sort: SortState<K>;
  onToggle: (key: K) => void;
  children: React.ReactNode;
  className?: string;
}

export default function SortHeader<K extends string>({
  sortKey,
  sort,
  onToggle,
  children,
  className,
}: SortHeaderProps<K>) {
  const active = sort.key === sortKey;
  const arrow = !active ? '↕' : sort.direction === 'asc' ? '↑' : '↓';
  const baseClass =
    className ??
    'px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500';

  return (
    <th
      onClick={() => onToggle(sortKey)}
      className={`${baseClass} cursor-pointer select-none hover:bg-gray-100`}
      title="Click to sort"
    >
      <span className="inline-flex items-center gap-1">
        {children}
        <span
          className={`text-[10px] ${active ? 'text-gray-700' : 'text-gray-400'}`}
        >
          {arrow}
        </span>
      </span>
    </th>
  );
}
