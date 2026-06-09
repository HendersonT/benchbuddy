import { useParams, Link } from "react-router-dom";
import TaskDetailPanel from "../components/tasks/TaskDetailPanel";

export default function TaskDetail() {
  const { taskId } = useParams();
  return (
    <div className="max-w-4xl mx-auto">
      <div className="p-3 border-b text-sm">
        <Link to="/tasks" className="text-blue-600 hover:underline">← All tasks</Link>
      </div>
      {taskId && <TaskDetailPanel taskId={taskId} />}
    </div>
  );
}
