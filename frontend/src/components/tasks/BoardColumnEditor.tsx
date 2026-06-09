import { useState } from "react";
import api from "../../api/client";
import type { BoardColumn } from "../../types/tasks";
import { CANONICAL_STATUSES } from "../../types/tasks";

interface Props {
  boardId: string;
  columns: BoardColumn[];
  onChanged: () => void;
}

export default function BoardColumnEditor({ boardId, columns, onChanged }: Props) {
  const [adding, setAdding] = useState(false);
  const [newName, setNewName] = useState("");
  const [newSemantic, setNewSemantic] = useState("backlog");

  const usedSemantics = new Set(columns.map((c) => c.semantic_status));
  const available = CANONICAL_STATUSES.filter((s) => !usedSemantics.has(s));

  const update = async (id: string, body: Record<string, unknown>) => {
    await api.patch(`/boards/${boardId}/columns/${id}`, body);
    onChanged();
  };

  const remove = async (id: string) => {
    await api.delete(`/boards/${boardId}/columns/${id}`);
    onChanged();
  };

  const add = async () => {
    if (!newName || !newSemantic) return;
    await api.post(`/boards/${boardId}/columns`, {
      name: newName,
      semantic_status: newSemantic,
      sort_order: columns.length,
    });
    setAdding(false);
    setNewName("");
    onChanged();
  };

  return (
    <div className="space-y-2">
      {columns
        .slice()
        .sort((a, b) => a.sort_order - b.sort_order)
        .map((c) => (
          <div key={c.id} className="flex gap-2 items-center">
            <input
              defaultValue={c.name}
              onBlur={(e) => e.target.value !== c.name && update(c.id, { name: e.target.value })}
              className="border rounded px-2 py-1 text-sm flex-1"
            />
            <span className="text-xs text-gray-500">→ {c.semantic_status}</span>
            <input
              type="number"
              defaultValue={c.wip_limit ?? ""}
              placeholder="WIP"
              onBlur={(e) =>
                update(c.id, { wip_limit: e.target.value ? Number(e.target.value) : null })
              }
              className="border rounded px-1 py-1 text-sm w-16"
            />
            <button onClick={() => remove(c.id)} className="text-red-600 text-sm">
              ×
            </button>
          </div>
        ))}
      {adding ? (
        <div className="flex gap-2">
          <input
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Column name"
            className="border rounded px-2 py-1 text-sm"
          />
          <select
            value={newSemantic}
            onChange={(e) => setNewSemantic(e.target.value)}
            className="border rounded px-2 py-1 text-sm"
          >
            {available.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <button onClick={add} className="text-blue-600 text-sm">Save</button>
          <button onClick={() => setAdding(false)} className="text-gray-500 text-sm">Cancel</button>
        </div>
      ) : (
        <button
          onClick={() => setAdding(true)}
          disabled={available.length === 0}
          className="text-sm text-blue-600 disabled:text-gray-400 disabled:cursor-not-allowed"
        >
          + Add column
        </button>
      )}
      {available.length === 0 && !adding && (
        <p className="text-xs text-gray-400">All semantic statuses are already in use.</p>
      )}
    </div>
  );
}
