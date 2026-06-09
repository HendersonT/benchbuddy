import { Link } from "react-router-dom";
import type { TaskSummary } from "../../types/tasks";

interface Props {
  task: TaskSummary;
}

export default function TaskChip({ task }: Props) {
  const overdue =
    task.due_date != null &&
    new Date(task.due_date) < new Date() &&
    task.status !== "done";
  return (
    <Link
      to={`/tasks/${task.id}`}
      className={`block text-xs rounded px-1 py-0.5 truncate hover:underline ${
        overdue ? "bg-red-100 text-red-800" : "bg-green-100 text-green-800"
      }`}
      title={task.title}
    >
      ☑ {task.title}
    </Link>
  );
}
