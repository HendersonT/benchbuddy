import { useState } from "react";
import { Link } from "react-router-dom";
import { useTasksAttachedTo, useCreateTask } from "../../../api/tasks";

interface Props {
  entityType: string;
  entityId: string;
}

export default function LinkedTasksPanel({ entityType, entityId }: Props) {
  const { data, refetch } = useTasksAttachedTo(entityType, entityId);
  const createTask = useCreateTask();
  const [adding, setAdding] = useState(false);
  const [newTitle, setNewTitle] = useState("");

  const create = async () => {
    if (!newTitle.trim()) return;
    await createTask.mutateAsync({
      title: newTitle,
      attachments: [{ entity_type: entityType, entity_id: entityId }],
    });
    setNewTitle("");
    setAdding(false);
    refetch();
  };

  const tasks = data?.data ?? [];

  return (
    <section className="rounded border border-gray-200 bg-white p-3 my-3 shadow-sm">
      <h3 className="font-semibold text-sm mb-2 text-gray-800">Tasks</h3>
      <ul className="space-y-1 text-sm">
        {tasks.map((t) => (
          <li key={t.id}>
            <Link to={`/tasks/${t.id}`} className="text-blue-600 hover:underline">
              {t.title}
            </Link>
            <span className="text-xs text-gray-500 ml-2">[{t.status}]</span>
          </li>
        ))}
        {tasks.length === 0 && (
          <li className="text-gray-400 text-sm">No tasks attached.</li>
        )}
      </ul>
      {adding ? (
        <div className="flex gap-2 mt-2">
          <input
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && create()}
            className="border rounded px-2 py-1 text-sm flex-1 focus:outline-none focus:ring-1 focus:ring-blue-400"
            placeholder="Task title"
            autoFocus
          />
          <button
            onClick={create}
            disabled={createTask.isPending}
            className="text-blue-600 text-sm hover:underline disabled:opacity-50"
          >
            Add
          </button>
          <button
            onClick={() => { setAdding(false); setNewTitle(""); }}
            className="text-gray-500 text-sm hover:underline"
          >
            Cancel
          </button>
        </div>
      ) : (
        <button
          onClick={() => setAdding(true)}
          className="text-sm text-blue-600 mt-2 hover:underline"
        >
          + Attach a task
        </button>
      )}
    </section>
  );
}
