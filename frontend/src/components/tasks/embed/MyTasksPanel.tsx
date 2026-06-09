import { Link } from "react-router-dom";
import { useMyTaskSummary } from "../../../api/tasks";
import type { TaskSummary } from "../../../types/tasks";

function Group({ title, tasks, color }: { title: string; tasks: TaskSummary[]; color: string }) {
  if (tasks.length === 0) return null;
  return (
    <div>
      <h4 className={`text-xs uppercase font-semibold ${color} mb-1`}>{title}</h4>
      <ul className="space-y-1 text-sm">
        {tasks.map((t) => (
          <li key={t.id}>
            <Link to={`/tasks/${t.id}`} className="hover:underline">{t.title}</Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function MyTasksPanel() {
  const { data } = useMyTaskSummary();
  if (!data) return null;
  const s = data.data;
  return (
    <section className="rounded border p-3">
      <h3 className="font-semibold text-sm mb-2">My Tasks</h3>
      <div className="space-y-3">
        <Group title="Overdue" tasks={s.overdue} color="text-red-600" />
        <Group title="Due today" tasks={s.due_today} color="text-orange-600" />
        <Group title="In progress" tasks={s.in_progress} color="text-blue-600" />
        <Group title="This week" tasks={s.this_week} color="text-gray-600" />
      </div>
      {s.overdue.length === 0 &&
        s.due_today.length === 0 &&
        s.in_progress.length === 0 &&
        s.this_week.length === 0 && <p className="text-sm text-gray-500">All clear.</p>}
    </section>
  );
}
