import { useSearchParams } from "react-router-dom";

const STATUSES = ["backlog", "todo", "in_progress", "blocked", "done"];

export default function TaskFilters() {
  const [params, setParams] = useSearchParams();
  const update = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next);
  };
  return (
    <div className="flex flex-wrap gap-2 p-2 border-b bg-white text-sm">
      <input
        type="search"
        placeholder="search title…"
        defaultValue={params.get("search") || ""}
        onBlur={(e) => update("search", e.target.value)}
        className="border rounded px-2 py-1"
      />
      <select
        value={params.get("priority_min") || ""}
        onChange={(e) => update("priority_min", e.target.value)}
        className="border rounded px-2 py-1"
      >
        <option value="">priority ≥ any</option>
        {[1, 2, 3, 4, 5].map((p) => (
          <option key={p} value={p}>
            priority ≥ {p}
          </option>
        ))}
      </select>
      <select
        multiple
        value={params.getAll("status")}
        onChange={(e) =>
          setParams((prev) => {
            const next = new URLSearchParams(prev);
            next.delete("status");
            Array.from(e.target.selectedOptions).forEach((o) =>
              next.append("status", o.value),
            );
            return next;
          })
        }
        className="border rounded px-2 py-1"
      >
        {STATUSES.map((s) => (
          <option key={s} value={s}>
            {s}
          </option>
        ))}
      </select>
    </div>
  );
}
