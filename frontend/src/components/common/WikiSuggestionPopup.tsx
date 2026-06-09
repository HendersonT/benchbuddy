import { forwardRef, useEffect, useImperativeHandle, useState } from 'react';
import type { WikiLinkSuggestionItem } from './WikiLinkExtension';

export interface WikiSuggestionPopupRef {
  onKeyDown: (event: KeyboardEvent) => boolean;
}

export interface WikiSuggestionPopupProps {
  items: WikiLinkSuggestionItem[];
  command: (item: WikiLinkSuggestionItem) => void;
  query: string;
}

export const WikiSuggestionPopup = forwardRef<
  WikiSuggestionPopupRef,
  WikiSuggestionPopupProps
>(({ items, command, query }, ref) => {
  const [selected, setSelected] = useState(0);

  useEffect(() => setSelected(0), [items]);

  const choose = (idx: number) => {
    const item = items[idx];
    if (item) command(item);
  };

  useImperativeHandle(ref, () => ({
    onKeyDown: (event: KeyboardEvent) => {
      if (event.key === 'ArrowUp') {
        setSelected((s) => (s + items.length - 1) % Math.max(items.length, 1));
        return true;
      }
      if (event.key === 'ArrowDown') {
        setSelected((s) => (s + 1) % Math.max(items.length, 1));
        return true;
      }
      if (event.key === 'Enter' || event.key === 'Tab') {
        if (items.length > 0) {
          choose(selected);
          return true;
        }
      }
      return false;
    },
  }));

  if (items.length === 0) {
    return (
      <div className="rounded-md border border-gray-200 bg-white shadow-md text-sm px-3 py-2 text-gray-500">
        No matches for <span className="font-mono">{query}</span> — press
        Escape to type free text.
      </div>
    );
  }

  return (
    <div className="rounded-md border border-gray-200 bg-white shadow-md text-sm overflow-hidden max-h-64 overflow-y-auto min-w-[220px]">
      {items.map((item, idx) => (
        <button
          key={`${item.type}-${item.id}`}
          type="button"
          onMouseDown={(e) => {
            e.preventDefault();
            choose(idx);
          }}
          onMouseEnter={() => setSelected(idx)}
          className={`flex w-full items-baseline gap-2 px-3 py-2 text-left transition-colors ${
            idx === selected ? 'bg-blue-50' : 'bg-white hover:bg-gray-50'
          }`}
        >
          <span className="font-medium text-gray-900 truncate">
            {item.name}
          </span>
          <span className="ml-auto pl-2 text-xs uppercase tracking-wide text-gray-400 shrink-0">
            {item.type}
          </span>
          {item.subtitle && (
            <span className="text-xs text-gray-500 truncate">
              {item.subtitle}
            </span>
          )}
        </button>
      ))}
    </div>
  );
});

WikiSuggestionPopup.displayName = 'WikiSuggestionPopup';
