import { useState } from "react";
import type { TaskComment } from "../../types/tasks";
import { useAddTaskComment } from "../../api/tasks";
import { MarkdownView } from "../common/MarkdownView";
import { RichMarkdownEditor } from "../common/RichMarkdownEditor";

interface Props {
  taskId: string;
  comments: TaskComment[];
}

export default function TaskComments({ taskId, comments }: Props) {
  const [body, setBody] = useState("");
  const add = useAddTaskComment(taskId);
  return (
    <div className="flex flex-col gap-3">
      {comments.map((c) => (
        <div key={c.id} className="rounded border p-2 bg-gray-50">
          <div className="text-xs text-gray-500 mb-1">
            {new Date(c.created_at).toLocaleString()}
          </div>
          <MarkdownView value={c.body} />
        </div>
      ))}
      <RichMarkdownEditor
        value={body}
        placeholder="Add a comment (supports markdown, [[wiki-links]])…"
        onChange={setBody}
        minHeight={120}
      />
      <button
        onClick={() => {
          if (body.trim()) {
            add.mutate(body, {
              onSuccess: () => setBody(""),
            });
          }
        }}
        className="self-end rounded bg-blue-600 px-3 py-1 text-white text-sm hover:bg-blue-700 disabled:opacity-50"
        disabled={!body.trim() || add.isPending}
      >
        Comment
      </button>
    </div>
  );
}
