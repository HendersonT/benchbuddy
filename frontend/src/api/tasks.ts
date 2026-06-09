import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import api from "./client";
import type { ApiResponse } from "./client";
import type {
  Board,
  BoardView,
  MyTaskSummary,
  TaskDetail,
  TaskSummary,
} from "../types/tasks";

const get = <T,>(url: string, params?: Record<string, string>) =>
  api.get<ApiResponse<T>>(url, { params }).then((r) => r.data);

export function useTasks(filters: Record<string, string | undefined> = {}) {
  const params: Record<string, string> = {};
  Object.entries(filters).forEach(([k, v]) => {
    if (v != null && v !== "") params[k] = v;
  });
  return useQuery({
    queryKey: ["tasks", filters],
    queryFn: () => get<TaskSummary[]>("/tasks", params),
  });
}

export function useTask(id: string | undefined) {
  return useQuery({
    queryKey: ["task", id],
    enabled: !!id,
    queryFn: () => get<TaskDetail>(`/tasks/${id}`),
  });
}

export function useBoardView(boardId: string | undefined) {
  return useQuery({
    queryKey: ["board-view", boardId],
    enabled: !!boardId,
    queryFn: () => get<BoardView>(`/boards/${boardId}/view`),
    staleTime: 10_000,
  });
}

export function useBoards() {
  return useQuery({
    queryKey: ["boards"],
    queryFn: () => get<Board[]>("/boards"),
  });
}

export function useMyTaskSummary() {
  return useQuery({
    queryKey: ["tasks", "my-summary"],
    queryFn: () => get<MyTaskSummary>("/tasks/my-summary"),
  });
}

export function useTasksAttachedTo(
  entityType: string,
  entityId: string | undefined,
) {
  return useQuery({
    queryKey: ["tasks", "attached", entityType, entityId],
    enabled: !!entityId,
    queryFn: () =>
      get<TaskSummary[]>(`/tasks/attached/${entityType}/${entityId}`),
  });
}

export function useTasksDueBetween(from: string, to: string) {
  return useQuery({
    queryKey: ["tasks", "due-between", from, to],
    queryFn: () =>
      get<TaskSummary[]>("/tasks/due-between", {
        from,
        to,
      }),
  });
}

export function useChangeTaskStatus() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, status }: { id: string; status: string }) => {
      const r = await api.post<ApiResponse<TaskDetail>>(
        `/tasks/${id}/status`,
        { status },
      );
      return r.data;
    },
    onMutate: async ({ id, status }) => {
      // Optimistic update across all cached board views
      await qc.cancelQueries({ queryKey: ["board-view"] });
      const previous = qc.getQueriesData<ApiResponse<BoardView>>({
        queryKey: ["board-view"],
      });
      previous.forEach(([key, value]) => {
        if (!value) return;
        const cols = value.data.columns.map((col) => {
          let tasks = col.tasks.filter((t) => t.id !== id);
          if (col.semantic_status === status) {
            const moved = previous
              .flatMap(([, v]) => v?.data.columns.flatMap((c) => c.tasks) || [])
              .find((t) => t.id === id);
            if (moved) tasks = [...tasks, { ...moved, status: status as TaskSummary["status"] }];
          }
          return { ...col, tasks };
        });
        qc.setQueryData(key, {
          ...value,
          data: { ...value.data, columns: cols },
        });
      });
      return { previous };
    },
    onError: (_err, _vars, ctx) => {
      ctx?.previous.forEach(([key, value]) => qc.setQueryData(key, value));
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ["board-view"] }),
  });
}

export function useCreateTask() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: Record<string, unknown>) => {
      const r = await api.post<ApiResponse<TaskDetail>>("/tasks", body);
      return r.data;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["tasks"] });
      qc.invalidateQueries({ queryKey: ["board-view"] });
    },
  });
}

export function useUpdateTask() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({
      id,
      body,
    }: {
      id: string;
      body: Record<string, unknown>;
    }) => {
      const r = await api.patch<ApiResponse<TaskDetail>>(`/tasks/${id}`, body);
      return r.data;
    },
    onSuccess: (_data, vars) => {
      qc.invalidateQueries({ queryKey: ["task", vars.id] });
      qc.invalidateQueries({ queryKey: ["board-view"] });
      qc.invalidateQueries({ queryKey: ["tasks"] });
    },
  });
}

export function useAddTaskComment(taskId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: string) => {
      const r = await api.post(`/tasks/${taskId}/comments`, { body });
      return r.data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["task", taskId] }),
  });
}
