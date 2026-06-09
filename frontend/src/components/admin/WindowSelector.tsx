
export type HistoryWindow = '1h' | '24h' | '7d';

interface WindowSelectorProps {
  value: HistoryWindow;
  onChange: (w: HistoryWindow) => void;
}

const options: HistoryWindow[] = ['1h', '24h', '7d'];

export default function WindowSelector({ value, onChange }: WindowSelectorProps) {
  return (
    <div className="inline-flex rounded-md border border-gray-300 bg-white">
      {options.map((opt, i) => (
        <button
          key={opt}
          onClick={() => onChange(opt)}
          className={`px-3 py-1 text-sm transition ${
            value === opt
              ? 'bg-blue-600 text-white'
              : 'text-gray-700 hover:bg-gray-100'
          } ${i === 0 ? 'rounded-l-md' : ''} ${i === options.length - 1 ? 'rounded-r-md' : ''}`}
        >
          {opt}
        </button>
      ))}
    </div>
  );
}
