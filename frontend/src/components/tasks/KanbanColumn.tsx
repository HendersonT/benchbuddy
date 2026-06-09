import { useDroppable } from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import type { BoardViewColumn } from "../../types/tasks";
import SortableTaskCard from "./SortableTaskCard";

interface Props {
  column: BoardViewColumn;
}

export default function KanbanColumn({ column }: Props) {
  const { setNodeRef, isOver } = useDroppable({
    id: column.id,
    data: { semanticStatus: column.semantic_status, columnId: column.id },
  });

  const wipExceeded =
    column.wip_limit != null && column.tasks.length > column.wip_limit;

  return (
    <div
      ref={setNodeRef}
      className={`flex w-72 shrink-0 flex-col rounded-lg bg-gray-50 border border-gray-200 ${
        isOver ? "ring-2 ring-blue-300" : ""
      }`}
    >
      <div className="flex items-center justify-between px-3 py-2 border-b border-gray-200 text-sm font-semibold">
        <span className="truncate">{column.name}</span>
        <span className={`ml-2 shrink-0 ${wipExceeded ? "text-red-600 font-bold" : "text-gray-500"}`}>
          {column.tasks.length}
          {column.wip_limit != null && ` / ${column.wip_limit}`}
        </span>
      </div>
      <SortableContext
        items={column.tasks.map((t) => t.id)}
        strategy={verticalListSortingStrategy}
      >
        <div className="flex flex-col gap-2 p-2 overflow-y-auto max-h-[calc(100vh-220px)]">
          {column.tasks.map((task) => (
            <SortableTaskCard key={task.id} task={task} />
          ))}
        </div>
      </SortableContext>
    </div>
  );
}
