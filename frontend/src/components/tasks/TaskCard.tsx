import { Link } from "react-router-dom";
import type { TaskSummary } from "../../types/tasks";

interface Props {
  task: TaskSummary;
}

function priorityDot(p: number) {
  const colors: Record<number, string> = {
    1: "bg-gray-300",
    2: "bg-blue-300",
    3: "bg-yellow-400",
    4: "bg-orange-500",
    5: "bg-red-600",
  };
  return (
    <span
      className={`inline-block w-2 h-2 rounded-full shrink-0 ${colors[p] ?? colors[3]}`}
    />
  );
}

function formatDue(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export default function TaskCard({ task }: Props) {
  const overdue =
    task.due_date != null &&
    new Date(task.due_date) < new Date() &&
    task.status !== "done" &&
    task.status !== "cancelled";

  return (
    <Link
      to={`/tasks/${task.id}`}
      className="block rounded border border-gray-200 bg-white p-2 shadow-sm hover:shadow-md transition-shadow"
    >
      <div className="flex items-start justify-between gap-1 text-sm">
        <span className="font-medium leading-snug line-clamp-2">{task.title}</span>
        {priorityDot(task.priority)}
      </div>
      <div className="mt-1 flex items-center gap-2 text-xs text-gray-500">
        {task.due_date && (
          <span className={overdue ? "text-red-600 font-medium" : ""}>
            {formatDue(task.due_date)}
          </span>
        )}
        {task.attachment_count > 0 && (
          <span>📎 {task.attachment_count}</span>
        )}
        {task.comment_count > 0 && (
          <span>💬 {task.comment_count}</span>
        )}
        {task.has_subtasks && <span>↳</span>}
      </div>
    </Link>
  );
}
