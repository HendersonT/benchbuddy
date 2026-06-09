import { useParams, useNavigate } from "react-router-dom";
import { useBoardView } from "../api/tasks";
import { useQueryClient } from "@tanstack/react-query";
import BoardColumnEditor from "../components/tasks/BoardColumnEditor";

export default function BoardSettings() {
  const { boardId } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { data } = useBoardView(boardId);

  if (!boardId || !data) return null;
  const board = data.data.board;

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
      <div className="bg-white rounded shadow-lg w-full max-w-2xl">
        <div className="p-3 border-b flex justify-between items-center">
          <h2 className="text-lg font-semibold">{board.name} — settings</h2>
          <button onClick={() => navigate(-1)} className="text-gray-500 text-xl leading-none px-1">
            ×
          </button>
        </div>
        <div className="p-4 space-y-4">
          <section>
            <h3 className="font-semibold mb-2">Columns</h3>
            <BoardColumnEditor
              boardId={board.id}
              columns={board.columns}
              onChanged={() => qc.invalidateQueries({ queryKey: ["board-view", boardId] })}
            />
          </section>
        </div>
      </div>
    </div>
  );
}
