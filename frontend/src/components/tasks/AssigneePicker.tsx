import { useState } from "react";
import api from "../../api/client";
import type { TaskAssignee } from "../../types/tasks";

interface Props {
  taskId: string;
  assignees: TaskAssignee[];
}

interface User {
  id: string;
  username: string;
  name: string;
}

export default function AssigneePicker({ taskId, assignees }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<User[]>([]);

  const search = async (q: string) => {
    if (!q) return setResults([]);
    try {
      const r = await api.get<{ data: User[] }>("/users", { params: { search: q } });
      setResults((r.data.data || []).slice(0, 5));
    } catch {
      setResults([]);
    }
  };

  const add = async (userId: string) => {
    try {
      await api.post(`/tasks/${taskId}/assignees`, { user_id: userId });
      window.location.reload();
    } catch {
      // ignore
    }
  };

  const remove = async (userId: string) => {
    try {
      await api.delete(`/tasks/${taskId}/assignees/${userId}`);
      window.location.reload();
    } catch {
      // ignore
    }
  };

  return (
    <div>
      <div className="flex flex-wrap gap-1 mb-1">
        {assignees.map((a) => (
          <span key={a.user_id} className="text-xs bg-blue-100 rounded px-2 py-1">
            {a.user_id.slice(0, 8)}…
            <button onClick={() => remove(a.user_id)} className="ml-1 text-red-600">×</button>
          </span>
        ))}
      </div>
      <input
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          search(e.target.value);
        }}
        placeholder="+ Assign user"
        className="border rounded px-2 py-1 text-sm"
      />
      {results.length > 0 && (
        <ul className="border rounded mt-1 bg-white shadow text-sm">
          {results.map((u) => (
            <li
              key={u.id}
              onClick={() => {
                add(u.id);
                setQuery("");
                setResults([]);
              }}
              className="px-2 py-1 hover:bg-gray-100 cursor-pointer"
            >
              {u.name} (@{u.username})
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
