import { useState } from "react";
import { useTask, useUpdateTask } from "../../api/tasks";
import SubTaskTree from "./SubTaskTree";
import TaskComments from "./TaskComments";
import AssigneePicker from "./AssigneePicker";
import AttachmentPicker from "./AttachmentPicker";
import { CANONICAL_STATUSES } from "../../types/tasks";
import { RichMarkdownEditor } from "../common/RichMarkdownEditor";
import { MarkdownView } from "../common/MarkdownView";
import { BacklinksPanel } from "../common/BacklinksPanel";

interface Props {
  taskId: string;
}

export default function TaskDetailPanel({ taskId }: Props) {
  const { data, isLoading } = useTask(taskId);
  const update = useUpdateTask();
  const [editingDescription, setEditingDescription] = useState(false);
  const [descValue, setDescValue] = useState<string | null>(null);

  if (isLoading) return <div className="p-4 text-gray-500">Loading…</div>;
  if (!data) return <div className="p-4 text-red-500">Not found.</div>;
  const task = data.data;

  // Initialise local description state on first render (after data loads)
  const currentDesc = descValue !== null ? descValue : (task.description ?? "");

  const handleDescriptionBlur = () => {
    if (currentDesc !== task.description) {
      update.mutate({ id: task.id, body: { description: currentDesc } });
    }
    setEditingDescription(false);
  };

  return (
    <div className="flex flex-col gap-4 p-4">
      <input
        defaultValue={task.title}
        onBlur={(e) =>
          e.target.value !== task.title &&
          update.mutate({ id: task.id, body: { title: e.target.value } })
        }
        className="text-xl font-semibold border-b focus:outline-none focus:border-blue-500 w-full"
      />

      <div className="flex flex-wrap items-center gap-2 text-sm">
        <select
          value={task.status}
          onChange={(e) => update.mutate({ id: task.id, body: { status: e.target.value } })}
          className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          {CANONICAL_STATUSES.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select
          value={task.priority}
          onChange={(e) =>
            update.mutate({ id: task.id, body: { priority: Number(e.target.value) } })
          }
          className="border rounded px-2 py-1"
        >
          {[1, 2, 3, 4, 5].map((p) => (
            <option key={p} value={p}>P{p}</option>
          ))}
        </select>
        <input
          type="datetime-local"
          defaultValue={task.due_date ? task.due_date.slice(0, 16) : ""}
          onBlur={(e) =>
            update.mutate({
              id: task.id,
              body: { due_date: e.target.value ? new Date(e.target.value).toISOString() : null },
            })
          }
          className="border rounded px-2 py-1"
        />
      </div>

      <section>
        <h3 className="text-sm font-semibold mb-1">Description</h3>
        {editingDescription ? (
          <div>
            <RichMarkdownEditor
              value={currentDesc}
              onChange={(v) => setDescValue(v)}
              minHeight={180}
              autoFocus
            />
            <div className="flex gap-2 mt-2">
              <button
                onClick={handleDescriptionBlur}
                className="text-sm rounded bg-blue-600 text-white px-3 py-1 hover:bg-blue-700"
              >
                Save
              </button>
              <button
                onClick={() => {
                  setDescValue(task.description ?? "");
                  setEditingDescription(false);
                }}
                className="text-sm rounded border px-3 py-1 hover:bg-gray-50"
              >
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <div
            onClick={() => {
              setDescValue(task.description ?? "");
              setEditingDescription(true);
            }}
            className="cursor-text min-h-[40px] rounded border border-transparent hover:border-gray-200 p-1"
          >
            {task.description?.trim() ? (
              <MarkdownView value={task.description} />
            ) : (
              <span className="text-gray-400 italic text-sm">Click to add description…</span>
            )}
          </div>
        )}
      </section>

      <section>
        <h3 className="text-sm font-semibold mb-1">Assignees</h3>
        <AssigneePicker taskId={task.id} assignees={task.assignees} />
      </section>

      <section>
        <h3 className="text-sm font-semibold mb-1">Attached to</h3>
        <AttachmentPicker taskId={task.id} attachments={task.attachments} />
      </section>

      <section>
        <h3 className="text-sm font-semibold mb-1">Sub-tasks</h3>
        <SubTaskTree parentId={task.id} subTasks={task.sub_tasks} />
      </section>

      <section>
        <h3 className="text-sm font-semibold mb-1">Comments</h3>
        <TaskComments taskId={task.id} comments={task.recent_comments} />
      </section>

      <BacklinksPanel type="task" id={task.id} />
    </div>
  );
}
