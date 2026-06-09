import axios from 'axios';

const api = axios.create({
  baseURL: '/api/v1',
  withCredentials: true, // F-02-06: send/receive cookies on every request
});

// ---------------------------------------------------------------------------
// Read a cookie value from document.cookie.
// ---------------------------------------------------------------------------
function getCookie(name: string): string | null {
  const prefix = `${name}=`;
  for (const part of document.cookie.split(';')) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

// ---------------------------------------------------------------------------
// Request interceptors:
//   1. CSRF echo: on non-GET/HEAD, read bb_csrf cookie and set X-CSRF-Token.
//   2. Dev escape hatch: X-API-Key from localStorage if present.
// ---------------------------------------------------------------------------
api.interceptors.request.use((config) => {
  const method = (config.method || 'get').toLowerCase();
  if (method !== 'get' && method !== 'head') {
    const csrf = getCookie('bb_csrf');
    if (csrf) {
      config.headers = config.headers || {};
      (config.headers as Record<string, string>)['X-CSRF-Token'] = csrf;
    }
  }
  // Dev-only escape hatch — see README. NOT part of user auth.
  const apiKey = localStorage.getItem('api_key');
  if (apiKey) {
    config.headers = config.headers || {};
    (config.headers as Record<string, string>)['X-API-Key'] = apiKey;
  }
  return config;
});

// ---------------------------------------------------------------------------
// 401 response interceptor — attempt token refresh via cookie, then redirect.
// ---------------------------------------------------------------------------
type PendingRequest = {
  resolve: () => void;
  reject: (err: unknown) => void;
};

let isRefreshing = false;
let pendingQueue: PendingRequest[] = [];

function flushQueue(err: unknown) {
  pendingQueue.forEach(({ resolve, reject }) => {
    if (err) reject(err);
    else resolve();
  });
  pendingQueue = [];
}

function redirectToLogin() {
  if (!window.location.pathname.startsWith('/login')) {
    window.location.href = '/login';
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    const axiosError = error as {
      config?: { _retry?: boolean; url?: string };
      response?: { status?: number };
    };
    const config = axiosError.config;
    const status = axiosError.response?.status;

    // Only handle 401s on non-auth endpoints.
    if (
      status !== 401 ||
      !config ||
      config._retry ||
      config.url?.startsWith('/auth/')
    ) {
      return Promise.reject(error);
    }

    if (isRefreshing) {
      return new Promise<void>((resolve, reject) => {
        pendingQueue.push({ resolve, reject });
      })
        .then(() => api(config as Parameters<typeof api>[0]))
        .catch(() => Promise.reject(error));
    }

    config._retry = true;
    isRefreshing = true;

    try {
      // Browser carries the bb_refresh cookie automatically; no body needed.
      await api.post('/auth/refresh');
      flushQueue(null);
      return api(config as Parameters<typeof api>[0]);
    } catch (refreshErr) {
      flushQueue(refreshErr);
      redirectToLogin();
      return Promise.reject(refreshErr);
    } finally {
      isRefreshing = false;
    }
  },
);

export default api;

// Types
export interface ApiResponse<T> {
  data: T;
  meta: {
    total?: number;
    cursor?: string | null;
    has_more: boolean;
    page?: number;
    page_size?: number;
  };
  errors: Array<{ code: string; message: string }>;
}

export interface Part {
  id: string;
  ipn: string;
  name: string;
  description: string;
  category_id: string | null;
  units: string;
  cas_number: string | null;
  reorder_threshold: number;
  notes: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface StockItem {
  id: string;
  part_id: string;
  quantity: number;
  lot_number: string | null;
  expiry_date: string | null;
  location_id: string | null;
  status: string;
  notes: string;
  created_at: string;
}

export interface Transaction {
  id: string;
  stock_item_id: string;
  transaction_type: string;
  quantity: number;
  reason: string;
  experiment_id: string | null;
  performed_by: string;
  created_at: string;
}

export interface Category {
  id: string;
  name: string;
  parent_id: string | null;
  description: string;
}

export interface CategoryWithCount extends Category {
  part_count: number;
}

export interface Location {
  id: string;
  name: string;
  location_type: string;
  parent_id: string | null;
  row: number | null;
  col: number | null;
  temperature: string | null;
  description: string;
}

export interface Supplier {
  id: string;
  name: string;
  description: string;
  website: string;
  phone: string;
  address: string;
  is_archived: boolean;
  created_at: string;
}

export interface PurchaseOrder {
  id: string;
  supplier_id: string;
  reference: string;
  order_date: string | null;
  status: string;
  notes: string;
  created_at: string;
  // Aggregates over the PO's lines (populated by the list endpoint).
  // total serializes as a JSON string (Pydantic v2 Decimal behavior).
  total: string | null;
  line_count: number | null;
}

export const purchaseOrdersApi = {
  list: (params?: {
    supplier_id?: string;
    status?: string;
    search?: string;
    cursor?: string;
    limit?: number;
  }) => api.get<ApiResponse<PurchaseOrder[]>>('/purchase-orders', { params }),
};

export interface SupplierPart {
  id: string;
  part_id: string;
  supplier_id: string;
  sku: string;
  manufacturer: string;
  mpn: string;
  price: number;
  pack_size: string;
  note: string;
}

export interface POLine {
  id: string;
  purchase_order_id: string;
  part_id: string;
  quantity: number;
  price: number;
  received: number;
  notes: string;
  // Enrichment from the parts catalog (populated by the PO detail endpoint).
  part_name: string | null;
  part_ipn: string | null;
}

export interface RecentTransaction {
  id: string;
  stock_item_id: string;
  transaction_type: string;
  quantity: number;
  reason: string;
  performed_by: string;
  created_at: string;
  part_name: string;
  part_ipn: string;
}

export interface LowStockPart {
  id: string;
  ipn: string;
  name: string;
  units: string;
  reorder_threshold: number;
  current_stock: number;
}

export interface DashboardSummary {
  total_parts: number;
  total_stock_items: number;
  pending_po_count: number;
  recent_transactions: RecentTransaction[];
  low_stock_parts: LowStockPart[];
}

// ---------------------------------------------------------------------------
// Experiment
// ---------------------------------------------------------------------------

export interface Experiment {
  id: string;
  title: string;
  date: string;
  experimenter: string;
  protocol_version_id: string | null;
  project_id: string | null;
  status: string;
  notes: string;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface ExperimentMaterial {
  id: string;
  experiment_id: string;
  part_id: string;
  stock_item_id: string | null;
  planned_quantity: number;
  actual_quantity: number;
  unit: string;
  lot_number: string | null;
  notes: string;
  created_at: string;
}

export interface ExperimentResult {
  id: string;
  experiment_id: string;
  result_type: string;
  title: string;
  description: string;
  file_path: string | null;
  data: Record<string, unknown> | null;
  created_at: string;
}

// ---------------------------------------------------------------------------
// Protocol
// ---------------------------------------------------------------------------

export interface Protocol {
  id: string;
  name: string;
  description: string;
  category: string;
  author: string;
  is_archived: boolean;
  current_version: number;
  created_at: string;
  updated_at: string;
}

export interface ProtocolVersion {
  id: string;
  protocol_id: string;
  version: number;
  changelog: string;
  created_by: string;
  created_at: string;
}

export interface ProtocolStep {
  id: string;
  protocol_version_id: string;
  step_order: number;
  title: string;
  description: string;
  duration_minutes: number | null;
  warnings: string;
  expected_materials: Record<string, unknown>[];
  expected_equipment: string[];
}

export interface ProtocolDetail {
  protocol: Protocol;
  version: ProtocolVersion;
  steps: ProtocolStep[];
}

// ---------------------------------------------------------------------------
// Chore
// ---------------------------------------------------------------------------

export interface Chore {
  id: string;
  name: string;
  description: string;
  category: string;
  frequency: string;
  custom_interval_days: number | null;
  rotation: string[];
  current_assignee_index: number;
  is_active: boolean;
  last_completed_at: string | null;
  last_completed_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChoreCompletion {
  id: string;
  chore_id: string;
  completed_by: string;
  completed_at: string;
  notes: string;
}

export interface ChoreDashboard {
  due: Chore[];
  upcoming: Chore[];
}

// ---------------------------------------------------------------------------
// Equipment
// ---------------------------------------------------------------------------

export interface Equipment {
  id: string;
  name: string;
  model: string;
  serial_number: string | null;
  manufacturer: string;
  location_id: string | null;
  status: string;
  purchase_date: string | null;
  warranty_expiry: string | null;
  certification_expiry: string | null;
  notes: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface MaintenanceLog {
  id: string;
  equipment_id: string;
  maintenance_type: string;
  description: string;
  performed_by: string;
  performed_at: string;
  next_due: string | null;
  cost: number | null;
  notes: string;
  created_at: string;
}

// ---------------------------------------------------------------------------
// Plasmid
// ---------------------------------------------------------------------------

export interface Plasmid {
  id: string;
  name: string;
  description: string;
  backbone: string;
  resistance: string;
  insert_description: string;
  creator: string;
  size_bp: number | null;
  genbank_filename: string | null;
  location_id: string | null;
  is_archived: boolean;
  tags: string[];
  lab_id: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface Primer {
  id: string;
  name: string;
  sequence: string;
  description: string;
  melting_temp: number | null;
  plasmid_id: string | null;
  direction: string | null;
  purpose: string;
  created_at: string;
}

// ---------------------------------------------------------------------------
// Project
// ---------------------------------------------------------------------------

export interface Project {
  id: string;
  name: string;
  description: string;
  status: string;
  pi: string;
  start_date: string | null;
  target_end_date: string | null;
  actual_end_date: string | null;
  notes: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface Milestone {
  id: string;
  project_id: string;
  title: string;
  description: string;
  status: string;
  due_date: string | null;
  completed_date: string | null;
  sort_order: number;
  dependencies: string[];
  assigned_to: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

// ---------------------------------------------------------------------------
// Budget / Spending
// ---------------------------------------------------------------------------

export interface FundingSource {
  id: string;
  name: string;
  total_amount: number;
  start_date: string | null;
  end_date: string | null;
  status: string;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface BudgetAllocation {
  id: string;
  funding_source_id: string;
  category: string;
  amount: number;
  period: string;
  created_at: string;
  updated_at: string;
}

export interface SpendingSummary {
  group_id: string;
  group_name: string;
  total: number;
}

export interface BurnRate {
  part_id: string;
  trailing_days: number;
  total_consumed: number;
  burn_rate_per_day: number;
  current_stock: number;
  projected_stockout_date: string | null;
}

// Shape matches the flat JSON emitted by GET /api/v1/reorder-suggestions
// (backend/src/api/v1/budget.py serialises the Part into top-level fields).
export interface ReorderSuggestion {
  part_id: string;
  ipn: string;
  name: string;
  units: string;
  reorder_threshold: number;
  current_stock: number;
  burn_rate_per_day: number;
  projected_stockout_date: string | null;
}

// ---------------------------------------------------------------------------
// Onboarding
// ---------------------------------------------------------------------------

export interface OnboardingChecklist {
  id: string;
  name: string;
  role: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface ChecklistItem {
  id: string;
  checklist_id: string;
  title: string;
  description: string;
  category: string;
  order_index: number;
  estimated_minutes: number;
  required: boolean;
  created_at: string;
}

export interface OnboardingAssignment {
  id: string;
  checklist_id: string;
  user_id: string;
  assigned_by: string;
  assigned_at: string;
  due_date: string | null;
  completed_at: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface AssignmentProgress {
  id: string;
  assignment_id: string;
  item_id: string;
  completed_at: string | null;
  completed_by: string | null;
  notes: string;
  verified_by: string | null;
}

export interface ChecklistDetail {
  checklist: OnboardingChecklist;
  items: ChecklistItem[];
}

export interface AssignmentDetail {
  assignment: OnboardingAssignment;
  progress: AssignmentProgress[];
}

// ---------------------------------------------------------------------------
// Ordering
// ---------------------------------------------------------------------------

export interface OrderRequest {
  id: string;
  requester_id: string;
  requester_name: string | null;
  part_id: string | null;
  description: string;
  quantity: number;
  justification: string;
  urgency: string;
  status: string;
  purchase_order_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface OrderComment {
  id: string;
  request_id: string;
  user_id: string;
  comment: string;
  created_at: string;
}

export interface UrgentQuota {
  limit: number;
  used: number;
  remaining: number;
  resets_on: string; // ISO date (first of next calendar month)
}

export const orderingApi = {
  urgentQuota: () =>
    api.get<ApiResponse<UrgentQuota>>('/ordering/urgent-quota'),
};

// ---------------------------------------------------------------------------
// Notifications
// ---------------------------------------------------------------------------

export interface Notification {
  id: string;
  user_id: string;
  type: 'order_status' | 'chore_reminder' | 'experiment_milestone' | 'low_stock' | 'system';
  title: string;
  message: string;
  channel: 'in_app' | 'telegram' | 'sms';
  related_entity_type: 'order_request' | 'chore' | 'experiment' | 'part' | null;
  related_entity_id: string | null;
  sent_at: string;
  read_at: string | null;
  is_read: boolean;
  created_at: string;
}

export interface NotificationPreference {
  user_id: string;
  preferences: Record<string, Record<string, boolean>>;
  quiet_hours_start: string | null;  // "HH:MM"
  quiet_hours_end: string | null;    // "HH:MM"
}

// API helper functions
export const notificationsApi = {
  list: (params?: { unread_only?: boolean; type?: string; limit?: number; cursor?: string }) =>
    api.get<ApiResponse<Notification[]>>('/notifications', { params }),

  unreadCount: () =>
    api.get<ApiResponse<{ count: number }>>('/notifications/unread-count'),

  markRead: (id: string) =>
    api.patch<ApiResponse<Notification>>(`/notifications/${id}/read`),

  markAllRead: () =>
    api.post<ApiResponse<{ marked_read: number }>>('/notifications/mark-all-read'),

  getPreferences: () =>
    api.get<ApiResponse<NotificationPreference>>('/notifications/preferences'),

  updatePreferences: (data: {
    preferences?: Record<string, Record<string, boolean>>;
    quiet_hours_start?: string | null;
    quiet_hours_end?: string | null;
  }) =>
    api.patch<ApiResponse<NotificationPreference>>('/notifications/preferences', data),

  createTest: (data: { type?: string; title?: string; message?: string }) =>
    api.post<ApiResponse<Notification>>('/notifications/test', data),
};

// ---------------------------------------------------------------------------
// Telegram bot binding
// ---------------------------------------------------------------------------

export interface TelegramStatus {
  bound: boolean;
  bot_username: string | null;
  bot_link: string | null;
}

export interface TelegramBindCode {
  code: string;
  expires_at: string;
  deeplink: string | null;
}

export const telegramApi = {
  status: () =>
    api.get<ApiResponse<TelegramStatus>>('/notifications/telegram/status'),
  createBindCode: () =>
    api.post<ApiResponse<TelegramBindCode>>('/notifications/telegram/bind-code'),
  unbind: () =>
    api.post('/notifications/telegram/unbind'),
};

// ---------------------------------------------------------------------------
// Sprint 3: Reference Manager types
// ---------------------------------------------------------------------------

export interface Reference {
  id: string;
  title: string;
  authors: string;
  year: number | null;
  journal: string;
  doi: string;
  pubmed_id: string;
  abstract: string;
  reference_type: string; // paper, grant, thesis, protocol_ref, other
  url: string;
  notes: string;
  tags: string[];
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface ReferenceCreate {
  title: string;
  authors?: string;
  year?: number | null;
  journal?: string;
  doi?: string;
  pubmed_id?: string;
  abstract?: string;
  reference_type?: string;
  url?: string;
  notes?: string;
  tags?: string[];
}

export interface ReferenceUpdate {
  title?: string;
  authors?: string;
  year?: number | null;
  journal?: string;
  doi?: string;
  pubmed_id?: string;
  abstract?: string;
  reference_type?: string;
  url?: string;
  notes?: string;
  tags?: string[];
}

export interface Collection {
  id: string;
  name: string;
  description: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  reference_count: number;
}

export interface CollectionCreate {
  name: string;
  description?: string;
}

export interface CollectionUpdate {
  name?: string;
  description?: string;
}

// ---------------------------------------------------------------------------
// Sprint 3: File Management types
// ---------------------------------------------------------------------------

export interface LabFile {
  id: string;
  filename: string;
  storage_path: string;
  file_size: number;
  mime_type: string;
  description: string;
  folder_id: string | null;
  tags: string[];
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface FileUpdate {
  description?: string;
  tags?: string[];
}

export interface Folder {
  id: string;
  name: string;
  parent_id: string | null;
  description: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface FolderCreate {
  name: string;
  parent_id?: string | null;
  description?: string;
}

export interface FolderUpdate {
  name?: string;
  description?: string;
}

export interface FolderContents {
  folder: Folder;
  subfolders: Folder[];
  files: LabFile[];
  breadcrumbs: Folder[];
}

// ---------------------------------------------------------------------------
// Sprint 4: Lab Journal types
// ---------------------------------------------------------------------------

export interface JournalEntryResponse {
  id: string;
  author_id: string;
  author_name: string;
  date: string;
  title: string;
  content: string;
  tags: string[];
  status: string;
  project_id: string | null;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

export interface JournalEntryCreate {
  title: string;
  content: string;
  date?: string;
  project_id?: string | null;
  tags?: string[];
  status?: string;
}

export interface JournalEntryUpdate {
  title?: string;
  content?: string;
  date?: string;
  project_id?: string | null;
  tags?: string[];
  status?: string;
}

export interface JournalLinkResponse {
  id: string;
  journal_entry_id: string;
  entity_type: string;
  entity_id: string;
  label: string;
  created_at: string;
}

export interface JournalLinkCreate {
  entity_type: string;
  entity_id: string;
  label?: string;
}

export interface DailyActivityResponse {
  chore_completions: Array<{
    id: string;
    chore_name: string;
    completed_by: string;
    completed_at: string;
    notes: string;
  }>;
  experiments: Array<{
    id: string;
    title: string;
    experimenter: string;
    status: string;
    date: string;
  }>;
}

export interface JournalEntryDetailResponse extends JournalEntryResponse {
  links: JournalLinkResponse[];
  auto_activity: DailyActivityResponse;
}

// Journal API helpers
export const journalApi = {
  list: (params?: {
    author_id?: string;
    date_from?: string;
    date_to?: string;
    project_id?: string;
    status?: string;
    search?: string;
    tags?: string;
    cursor?: string;
    limit?: number;
  }) => api.get<ApiResponse<JournalEntryResponse[]>>('/journal', { params }),

  get: (id: string) =>
    api.get<ApiResponse<JournalEntryDetailResponse>>(`/journal/${id}`),

  create: (data: JournalEntryCreate) =>
    api.post<ApiResponse<JournalEntryResponse>>('/journal', data),

  update: (id: string, data: JournalEntryUpdate) =>
    api.patch<ApiResponse<JournalEntryResponse>>(`/journal/${id}`, data),

  archive: (id: string) =>
    api.delete<ApiResponse<JournalEntryResponse>>(`/journal/${id}`),

  addLink: (entryId: string, data: JournalLinkCreate) =>
    api.post<ApiResponse<JournalLinkResponse>>(`/journal/${entryId}/links`, data),

  removeLink: (entryId: string, linkId: string) =>
    api.delete(`/journal/${entryId}/links/${linkId}`),

  dailyActivity: (params: { date: string; author_id: string }) =>
    api.get<ApiResponse<DailyActivityResponse>>('/journal/daily-activity', { params }),
};


// ---------------------------------------------------------------------------
// Wiki / [[link]] resolver
// ---------------------------------------------------------------------------

export interface WikiSuggestion {
  type: string;
  id: string;
  name: string;
  subtitle: string;
}

export interface WikiBacklink {
  source_type: string;
  source_id: string;
  source_name: string;
  target_text: string;
}

export const wikiApi = {
  suggest: (q: string, limit = 10) =>
    api.get<ApiResponse<WikiSuggestion[]>>('/wiki/suggestions', {
      params: { q, limit },
    }),
  resolve: (text: string) =>
    api.get<ApiResponse<WikiSuggestion | null>>('/wiki/resolve', {
      params: { text },
    }),
  backlinks: (type: string, id: string) =>
    api.get<ApiResponse<WikiBacklink[]>>(`/wiki/backlinks/${type}/${id}`),
};

// ---------------------------------------------------------------------------
// Calendar
// ---------------------------------------------------------------------------

export type CalendarSource =
  | 'native'
  | 'chore'
  | 'milestone'
  | 'experiment'
  | 'equipment_cert'
  | 'equipment_warranty';

export interface CalendarOccurrence {
  id: string;
  title: string;
  start_at: string;
  end_at: string | null;
  all_day: boolean;
  event_type: string;
  source: CalendarSource;
  source_id: string | null;
  tags: string[];
  owner: string;
  attendees: string[];
  description: string;
  project_id: string | null;
  experiment_id: string | null;
  milestone_id: string | null;
  location_id: string | null;
  is_cancelled: boolean;
}

export interface CalendarEvent {
  id: string;
  title: string;
  description: string;
  notes: string;
  start_at: string;
  end_at: string | null;
  all_day: boolean;
  event_type: string;
  tags: string[];
  owner: string;
  attendees: string[];
  project_id: string | null;
  experiment_id: string | null;
  milestone_id: string | null;
  location_id: string | null;
  is_cancelled: boolean;
  created_at: string;
  updated_at: string;
}

export interface CalendarEventInput {
  title: string;
  start_at: string;
  end_at?: string | null;
  all_day?: boolean;
  event_type?: string;
  description?: string;
  notes?: string;
  tags?: string[];
  owner?: string;
  attendees?: string[];
  project_id?: string | null;
  experiment_id?: string | null;
  milestone_id?: string | null;
  location_id?: string | null;
  is_cancelled?: boolean;
}

export interface CalendarFilters {
  start?: string;
  end?: string;
  types?: string;
  sources?: string;
  tags?: string;
  owners?: string;
  include_cancelled?: boolean;
}

export const calendarApi = {
  listOccurrences: (params: CalendarFilters) =>
    api.get<ApiResponse<CalendarOccurrence[]>>('/calendar/events', { params }),
  getEvent: (id: string) =>
    api.get<ApiResponse<CalendarEvent>>(`/calendar/events/${id}`),
  createEvent: (data: CalendarEventInput) =>
    api.post<ApiResponse<CalendarEvent>>('/calendar/events', data),
  updateEvent: (id: string, data: Partial<CalendarEventInput>) =>
    api.patch<ApiResponse<CalendarEvent>>(`/calendar/events/${id}`, data),
  deleteEvent: (id: string) => api.delete(`/calendar/events/${id}`),
  listTags: () => api.get<ApiResponse<string[]>>('/calendar/tags'),
};

// ---------------------------------------------------------------------------
// Admin · System monitoring
// ---------------------------------------------------------------------------

export interface HostMetricsOut {
  cpu_percent: number | null;
  load_1: number | null;
  mem_total_bytes: number | null;
  mem_used_bytes: number | null;
  mem_cached_bytes: number | null;
  swap_used_bytes: number | null;
  disk_total_bytes: number | null;
  disk_used_bytes: number | null;
}

export interface ContainerMetricsOut {
  container_name: string;
  cpu_percent: number | null;
  mem_used_bytes: number | null;
  mem_limit_bytes: number | null;
}

export interface StorageBreakdownOut {
  buckets: Record<string, number>;
}

export interface TableSizeOut {
  name: string;
  size_bytes: number;
  row_estimate: number;
}

export interface AdminSystemLive {
  sampled_at: string;
  host: HostMetricsOut;
  containers: ContainerMetricsOut[];
  storage: StorageBreakdownOut;
  top_tables: TableSizeOut[];
}

export interface AdminSystemHistory {
  window: string;
  interval_seconds: number;
  series: { name: string; points: [string, number | null][] }[];
}

export interface AdminSystemStorage {
  disk_total_bytes: number;
  disk_used_bytes: number;
  disk_free_bytes: number;
  breakdown: StorageBreakdownOut;
  top_tables: TableSizeOut[];
}

export interface AdminSystemStatus {
  running: boolean;
  last_sample_at: string | null;
  sample_count: number;
  retention_days: number;
  reader_errors: Record<string, string>;
}
