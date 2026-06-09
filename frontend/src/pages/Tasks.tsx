import { useParams } from "react-router-dom";
import { useBoardView, useBoards } from "../api/tasks";
import KanbanBoard from "../components/tasks/KanbanBoard";
import BoardSelector from "../components/tasks/BoardSelector";
import TaskFilters from "../components/tasks/TaskFilters";

export default function Tasks() {
  const { boardId: param } = useParams();
  const { data: boards } = useBoards();
  // resolve param: could be slug or UUID; backend accepts both
  const activeBoardId =
    param ||
    boards?.data.find((b) => b.slug === "default")?.id ||
    boards?.data?.[0]?.id;
  const { data, isLoading } = useBoardView(activeBoardId);

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center gap-3 p-2 border-b bg-white">
        <h1 className="text-lg font-semibold">Tasks</h1>
        <BoardSelector current={param} />
        <a
          href={`/tasks/boards/${activeBoardId}/settings`}
          className="ml-auto text-sm text-blue-600 hover:underline"
        >
          ⚙ Settings
        </a>
      </div>
      <TaskFilters />
      {isLoading && <div className="p-3 text-gray-500">Loading…</div>}
      {data && <KanbanBoard view={data.data} />}
      {!isLoading && !data && (
        <div className="p-3 text-gray-500">No board selected.</div>
      )}
    </div>
  );
}
