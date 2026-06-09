import { useState } from "react";
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import type { DragEndEvent, DragStartEvent } from "@dnd-kit/core";
import type { BoardView } from "../../types/tasks";
import { useChangeTaskStatus } from "../../api/tasks";
import KanbanColumn from "./KanbanColumn";
import TaskCard from "./TaskCard";

interface Props {
  view: BoardView;
}

export default function KanbanBoard({ view }: Props) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
  );
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const change = useChangeTaskStatus();

  const handleDragStart = (e: DragStartEvent) => {
    setActiveTaskId(String(e.active.id));
  };

  const handleDragEnd = (e: DragEndEvent) => {
    setActiveTaskId(null);
    if (!e.over) return;

    const targetCol = view.columns.find(
      (c) => c.id === e.over!.id || c.tasks.some((t) => t.id === e.over!.id),
    );
    if (!targetCol) return;

    const taskId = String(e.active.id);
    const currentCol = view.columns.find((c) =>
      c.tasks.some((t) => t.id === taskId),
    );

    if (currentCol?.semantic_status === targetCol.semantic_status) return;

    change.mutate({ id: taskId, status: targetCol.semantic_status });
  };

  const active = view.columns
    .flatMap((c) => c.tasks)
    .find((t) => t.id === activeTaskId);

  return (
    <DndContext
      sensors={sensors}
      onDragStart={handleDragStart}
      onDragEnd={handleDragEnd}
    >
      <div className="flex gap-3 overflow-x-auto p-3">
        {view.columns.map((col) => (
          <KanbanColumn key={col.id} column={col} />
        ))}
      </div>
      <DragOverlay>
        {active && (
          <div className="w-72 rotate-1 shadow-lg">
            <TaskCard task={active} />
          </div>
        )}
      </DragOverlay>
    </DndContext>
  );
}
