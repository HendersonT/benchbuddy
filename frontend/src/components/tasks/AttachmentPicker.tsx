import { useState } from "react";
import api, { wikiApi } from "../../api/client";
import { urlForEntity } from "../../utils/entityRoutes";
import type { TaskAttachment } from "../../types/tasks";

interface Props {
  taskId: string;
  attachments: TaskAttachment[];
}

interface WikiResult {
  type: string;
  id: string;
  name: string;
}

export default function AttachmentPicker({ taskId, attachments }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<WikiResult[]>([]);

  const search = async (q: string) => {
    if (!q) return setResults([]);
    try {
      const r = await wikiApi.suggest(q, 8);
      setResults(r.data.data || []);
    } catch {
      setResults([]);
    }
  };

  const attach = async (type: string, entity_id: string) => {
    try {
      await api.post(`/tasks/${taskId}/attachments`, { entity_type: type, entity_id });
      window.location.reload();
    } catch {
      // ignore
    }
  };

  const detach = async (attachmentId: string) => {
    try {
      await api.delete(`/tasks/${taskId}/attachments/${attachmentId}`);
      window.location.reload();
    } catch {
      // ignore
    }
  };

  return (
    <div>
      <ul className="flex flex-wrap gap-1 mb-1">
        {attachments.map((a) => {
          const route = urlForEntity(a.entity_type, a.entity_id);
          return (
            <li key={a.id} className="text-xs bg-purple-100 rounded px-2 py-1">
              {route ? (
                <a href={route} className="hover:underline">
                  {a.entity_type}: {a.entity_id.slice(0, 8)}…
                </a>
              ) : (
                <span>{a.entity_type}: {a.entity_id.slice(0, 8)}…</span>
              )}
              <button onClick={() => detach(a.id)} className="ml-1 text-red-600">×</button>
            </li>
          );
        })}
      </ul>
      <input
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          search(e.target.value);
        }}
        placeholder="+ Attach to project, protocol, …"
        className="border rounded px-2 py-1 text-sm"
      />
      {results.length > 0 && (
        <ul className="border rounded mt-1 bg-white shadow text-sm">
          {results.map((r) => (
            <li
              key={`${r.type}-${r.id}`}
              onClick={() => {
                attach(r.type, r.id);
                setQuery("");
                setResults([]);
              }}
              className="px-2 py-1 hover:bg-gray-100 cursor-pointer"
            >
              <span className="text-gray-500">[{r.type}]</span> {r.name}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
