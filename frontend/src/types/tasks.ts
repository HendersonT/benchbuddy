export type TaskStatus =
  | "backlog"
  | "todo"
  | "in_progress"
  | "blocked"
  | "done"
  | "cancelled";

export const CANONICAL_STATUSES: TaskStatus[] = [
  "backlog",
  "todo",
  "in_progress",
  "blocked",
  "done",
  "cancelled",
];

export type RecurrenceKind =
  | "none"
  | "daily"
  | "weekly"
  | "biweekly"
  | "monthly"
  | "custom_days";

export interface TaskSummary {
  id: string;
  title: string;
  status: TaskStatus;
  priority: number;
  due_date: string | null;
  completed_at: string | null;
  parent_task_id: string | null;
  sort_order: number;
  tags: string[];
  assignee_ids: string[];
  attachment_count: number;
  comment_count: number;
  has_subtasks: boolean;
}

export interface TaskAttachment {
  id: string;
  entity_type: string;
  entity_id: string;
  attached_at: string;
}

export interface TaskAssignee {
  user_id: string;
  assigned_at: string;
}

export interface TaskComment {
  id: string;
  task_id: string;
  author_id: string;
  body: string;
  created_at: string;
  updated_at: string;
}

export interface TaskDetail extends TaskSummary {
  description: string;
  start_date: string | null;
  recurrence_kind: RecurrenceKind;
  recurrence_interval_days: number | null;
  recurrence_until: string | null;
  rotation_user_ids: string[];
  current_rotation_index: number;
  is_archived: boolean;
  spawned_from_task_id: string | null;
  last_completed_at: string | null;
  last_completed_by: string | null;
  attachments: TaskAttachment[];
  assignees: TaskAssignee[];
  sub_tasks: TaskSummary[];
  recent_comments: TaskComment[];
  created_at: string;
  updated_at: string;
}

export interface BoardColumn {
  id: string;
  board_id: string;
  name: string;
  semantic_status: TaskStatus;
  sort_order: number;
  wip_limit: number | null;
}

export interface Board {
  id: string;
  name: string;
  slug: string | null;
  description: string;
  owner_id: string | null;
  filter_json: Record<string, unknown>;
  is_archived: boolean;
  columns: BoardColumn[];
}

export interface BoardViewColumn extends BoardColumn {
  tasks: TaskSummary[];
}

export interface BoardView {
  board: Board;
  columns: BoardViewColumn[];
}

export interface MyTaskSummary {
  due_today: TaskSummary[];
  overdue: TaskSummary[];
  in_progress: TaskSummary[];
  this_week: TaskSummary[];
}
