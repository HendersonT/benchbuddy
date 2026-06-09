import { useBoards } from "../../api/tasks";

interface Props {
  current: string | undefined;
}

export default function BoardSelector({ current }: Props) {
  const { data } = useBoards();
  const boards = data?.data || [];
  return (
    <select
      value={current || ""}
      onChange={(e) => {
        if (e.target.value) window.location.href = `/tasks/boards/${e.target.value}`;
      }}
      className="rounded border px-2 py-1 text-sm"
    >
      <option value="">— Select board —</option>
      {boards.map((b) => (
        <option key={b.id} value={b.slug || b.id}>
          {b.name}
        </option>
      ))}
    </select>
  );
}
