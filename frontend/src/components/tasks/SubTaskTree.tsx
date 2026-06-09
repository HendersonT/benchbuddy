import { Link } from "react-router-dom";
import { useState } from "react";
import { useTasks, useCreateTask } from "../../api/tasks";
import type { TaskSummary } from "../../types/tasks";

interface Props {
  parentId: string;
  subTasks: TaskSummary[];
}

export default function SubTaskTree({ parentId, subTasks }: Props) {
  const [addingTitle, setAddingTitle] = useState("");
  const create = useCreateTask();
  return (
    <div className="space-y-1">
      {subTasks.map((t) => (
        <SubTaskNode key={t.id} task={t} />
      ))}
      <div className="flex gap-2">
        <input
          value={addingTitle}
          onChange={(e) => setAddingTitle(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && addingTitle.trim()) {
              create.mutate({ title: addingTitle, parent_task_id: parentId });
              setAddingTitle("");
            }
          }}
          placeholder="+ Add sub-task"
          className="border rounded px-2 py-1 text-sm flex-1"
        />
        <button
          onClick={() => {
            if (addingTitle.trim()) {
              create.mutate({ title: addingTitle, parent_task_id: parentId });
              setAddingTitle("");
            }
          }}
          className="text-sm text-blue-600"
        >
          Add
        </button>
      </div>
    </div>
  );
}

function SubTaskNode({ task }: { task: TaskSummary }) {
  const [expanded, setExpanded] = useState(false);
  const children = useTasks({ parent_id: expanded ? task.id : undefined });
  const subRows: TaskSummary[] = expanded ? (children.data?.data || []) : [];
  return (
    <div>
      <div className="flex items-center gap-2 text-sm">
        {task.has_subtasks && (
          <button onClick={() => setExpanded((x) => !x)} className="w-4">
            {expanded ? "▾" : "▸"}
          </button>
        )}
        <Link to={`/tasks/${task.id}`} className="hover:underline">
          {task.title}
        </Link>
        <span className="text-xs text-gray-500">[{task.status}]</span>
      </div>
      {expanded && (
        <div className="ml-5">
          {subRows.map((c) => (
            <SubTaskNode key={c.id} task={c} />
          ))}
        </div>
      )}
    </div>
  );
}
