import { useMemo, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import FullCalendar from '@fullcalendar/react';
import dayGridPlugin from '@fullcalendar/daygrid';
import timeGridPlugin from '@fullcalendar/timegrid';
import listPlugin from '@fullcalendar/list';
import interactionPlugin from '@fullcalendar/interaction';
import type { DateSelectArg, EventClickArg } from '@fullcalendar/core';

import {
  calendarApi,
  type CalendarEventInput,
  type CalendarOccurrence,
  type CalendarSource,
} from '../api/client';
import { urlForEntity } from '../utils/entityRoutes';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { useTasksDueBetween } from '../api/tasks';
import type { TaskSummary } from '../types/tasks';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const NATIVE_TYPES = [
  { value: 'meeting', label: 'Meeting' },
  { value: 'vacation', label: 'Vacation' },
  { value: 'experiment_planned', label: 'Experiment (planned)' },
  { value: 'training', label: 'Training' },
  { value: 'conference', label: 'Conference' },
  { value: 'maintenance_planned', label: 'Maintenance (planned)' },
  { value: 'general', label: 'General' },
];

const SOURCE_FILTERS: { value: CalendarSource; label: string }[] = [
  { value: 'native', label: 'Scheduled events' },
  { value: 'chore', label: 'Chores' },
  { value: 'milestone', label: 'Milestones' },
  { value: 'experiment', label: 'Experiments' },
  { value: 'equipment_cert', label: 'Equipment certs' },
  { value: 'equipment_warranty', label: 'Equipment warranties' },
];

// Per-source colour for the calendar tile.
const SOURCE_COLOURS: Record<CalendarSource, { bg: string; border: string }> = {
  native: { bg: '#2563eb', border: '#1d4ed8' },
  chore: { bg: '#a16207', border: '#854d0e' },
  milestone: { bg: '#059669', border: '#047857' },
  experiment: { bg: '#7c3aed', border: '#6d28d9' },
  equipment_cert: { bg: '#dc2626', border: '#b91c1c' },
  equipment_warranty: { bg: '#ea580c', border: '#c2410c' },
};

// Per-native-type tint when source === 'native'.
const NATIVE_TYPE_COLOURS: Record<string, { bg: string; border: string }> = {
  vacation: { bg: '#0891b2', border: '#0e7490' },
  meeting: { bg: '#2563eb', border: '#1d4ed8' },
  experiment_planned: { bg: '#7c3aed', border: '#6d28d9' },
  training: { bg: '#16a34a', border: '#15803d' },
  conference: { bg: '#db2777', border: '#be185d' },
  maintenance_planned: { bg: '#ea580c', border: '#c2410c' },
  general: { bg: '#475569', border: '#334155' },
};

function colourFor(o: CalendarOccurrence): { bg: string; border: string } {
  if (o.source === 'native') {
    return NATIVE_TYPE_COLOURS[o.event_type] ?? SOURCE_COLOURS.native;
  }
  return SOURCE_COLOURS[o.source];
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export default function Calendar() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const focusedEventId = searchParams.get('event');

  const calendarRef = useRef<FullCalendar | null>(null);

  // Filters — kept in state so the user can toggle without re-querying the URL.
  const [enabledSources, setEnabledSources] = useState<Set<CalendarSource>>(
    new Set(SOURCE_FILTERS.map((s) => s.value)),
  );
  const [enabledTypes, setEnabledTypes] = useState<Set<string>>(new Set());
  const [activeTag, setActiveTag] = useState<string>('');
  const [activeOwner, setActiveOwner] = useState<string>('');

  // Visible window — FullCalendar drives this via `datesSet`.
  const [visibleRange, setVisibleRange] = useState<{ start: string; end: string } | null>(null);

  // Form state — open the modal for creating a new event or editing an existing one.
  const [editorOpen, setEditorOpen] = useState(false);
  const [editorMode, setEditorMode] = useState<'create' | 'edit'>('create');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState<CalendarEventInput>(emptyDraft());

  // ------------------------------------------------------------------
  // Queries
  // ------------------------------------------------------------------

  const tagsQuery = useQuery({
    queryKey: ['calendar', 'tags'],
    queryFn: async () => (await calendarApi.listTags()).data.data,
    staleTime: 60_000,
  });

  const occurrencesQuery = useQuery({
    queryKey: [
      'calendar',
      'occurrences',
      visibleRange,
      Array.from(enabledSources).sort().join(','),
      Array.from(enabledTypes).sort().join(','),
      activeTag,
      activeOwner,
    ],
    enabled: visibleRange !== null,
    queryFn: async () => {
      const res = await calendarApi.listOccurrences({
        start: visibleRange?.start,
        end: visibleRange?.end,
        sources: Array.from(enabledSources).join(',') || undefined,
        types: enabledTypes.size ? Array.from(enabledTypes).join(',') : undefined,
        tags: activeTag || undefined,
        owners: activeOwner || undefined,
      });
      return res.data.data;
    },
  });

  // Tasks due within the visible calendar range.
  const tasksQuery = useTasksDueBetween(
    visibleRange?.start ?? '',
    visibleRange?.end ?? '',
  );

  // ------------------------------------------------------------------
  // Mutations
  // ------------------------------------------------------------------

  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: ['calendar'] });

  const createMutation = useMutation({
    mutationFn: (data: CalendarEventInput) => calendarApi.createEvent(data),
    onSuccess: () => {
      invalidate();
      closeEditor();
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<CalendarEventInput> }) =>
      calendarApi.updateEvent(id, data),
    onSuccess: () => {
      invalidate();
      closeEditor();
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => calendarApi.deleteEvent(id),
    onSuccess: () => {
      invalidate();
      closeEditor();
    },
  });

  // ------------------------------------------------------------------
  // FullCalendar event mapping
  // ------------------------------------------------------------------

  const fcEvents = useMemo(() => {
    const list = occurrencesQuery.data ?? [];
    const occurrenceEvents = list.map((o) => {
      const colour = colourFor(o);
      return {
        id: o.id,
        title: o.title,
        start: o.start_at,
        end: o.end_at ?? undefined,
        allDay: o.all_day,
        backgroundColor: colour.bg,
        borderColor: colour.border,
        extendedProps: { ...o, _isTask: false },
      };
    });

    // Task due-date chips — rendered as all-day events on the due date.
    const tasks: TaskSummary[] = tasksQuery.data?.data ?? [];
    const taskEvents = tasks
      .filter((t) => t.due_date != null && t.status !== 'done' && t.status !== 'cancelled')
      .map((t) => {
        const overdue = new Date(t.due_date!) < new Date();
        return {
          id: `task-${t.id}`,
          title: `☑ ${t.title}`,
          start: t.due_date!,
          allDay: true,
          backgroundColor: overdue ? '#dc2626' : '#16a34a',
          borderColor: overdue ? '#b91c1c' : '#15803d',
          extendedProps: { _isTask: true, _taskId: t.id },
        };
      });

    return [...occurrenceEvents, ...taskEvents];
  }, [occurrencesQuery.data, tasksQuery.data]);

  // ------------------------------------------------------------------
  // Event handlers
  // ------------------------------------------------------------------

  function openCreate(start?: Date, end?: Date, allDay = false) {
    setEditorMode('create');
    setEditingId(null);
    setDraft({
      ...emptyDraft(),
      all_day: allDay,
      start_at: (start ?? new Date()).toISOString(),
      end_at: end ? end.toISOString() : null,
    });
    setEditorOpen(true);
  }

  async function openEdit(eventId: string) {
    try {
      const res = await calendarApi.getEvent(eventId);
      const e = res.data.data;
      setEditorMode('edit');
      setEditingId(e.id);
      setDraft({
        title: e.title,
        start_at: e.start_at,
        end_at: e.end_at,
        all_day: e.all_day,
        event_type: e.event_type,
        description: e.description,
        notes: e.notes,
        tags: e.tags,
        owner: e.owner,
        attendees: e.attendees,
        project_id: e.project_id,
        experiment_id: e.experiment_id,
        milestone_id: e.milestone_id,
        location_id: e.location_id,
        is_cancelled: e.is_cancelled,
      });
      setEditorOpen(true);
    } catch (err) {
      console.error('Failed to load event', err);
    }
  }

  function closeEditor() {
    setEditorOpen(false);
    setEditingId(null);
  }

  function handleSelect(arg: DateSelectArg) {
    openCreate(arg.start, arg.end, arg.allDay);
  }

  function handleEventClick(arg: EventClickArg) {
    // Task chip — navigate to task detail.
    if (arg.event.extendedProps._isTask) {
      navigate(`/tasks/${arg.event.extendedProps._taskId}`);
      return;
    }

    const occ = arg.event.extendedProps as CalendarOccurrence;
    if (occ.source === 'native') {
      openEdit(occ.id);
      return;
    }
    // Derived occurrence — navigate to source entity if we can.
    const typeMap: Record<CalendarSource, string | null> = {
      native: null,
      chore: 'chore',
      milestone: null, // The project route is more useful than a direct milestone link.
      experiment: 'experiment',
      equipment_cert: 'equipment',
      equipment_warranty: 'equipment',
    };
    const entityType = typeMap[occ.source];
    if (occ.source === 'milestone' && occ.project_id) {
      navigate(`/projects/${occ.project_id}`);
      return;
    }
    if (entityType && occ.source_id) {
      const url = urlForEntity(entityType, occ.source_id);
      if (url) navigate(url);
    }
  }

  function toggleSet<T>(set: Set<T>, value: T): Set<T> {
    const next = new Set(set);
    if (next.has(value)) next.delete(value);
    else next.add(value);
    return next;
  }

  // ------------------------------------------------------------------
  // Render
  // ------------------------------------------------------------------

  return (
    <div className="flex h-full">
      {/* Filter rail */}
      <aside className="w-64 shrink-0 border-r border-gray-200 bg-white p-4 overflow-y-auto">
        <h2 className="mb-3 text-sm font-semibold text-gray-800">Filters</h2>

        <FilterSection title="Sources">
          {SOURCE_FILTERS.map((s) => (
            <label key={s.value} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={enabledSources.has(s.value)}
                onChange={() => setEnabledSources((prev) => toggleSet(prev, s.value))}
              />
              <span
                className="inline-block h-3 w-3 rounded"
                style={{ background: SOURCE_COLOURS[s.value].bg }}
              />
              <span className="text-gray-700">{s.label}</span>
            </label>
          ))}
        </FilterSection>

        <FilterSection title="Event types">
          {NATIVE_TYPES.map((t) => (
            <label key={t.value} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={enabledTypes.has(t.value)}
                onChange={() => setEnabledTypes((prev) => toggleSet(prev, t.value))}
              />
              <span className="text-gray-700">{t.label}</span>
            </label>
          ))}
          <p className="mt-1 text-xs text-gray-400">
            {enabledTypes.size === 0
              ? 'No type filter (showing all)'
              : `Showing ${enabledTypes.size} type(s)`}
          </p>
        </FilterSection>

        <FilterSection title="Tag">
          <select
            value={activeTag}
            onChange={(e) => setActiveTag(e.target.value)}
            className="w-full rounded border border-gray-300 px-2 py-1 text-sm"
          >
            <option value="">All tags</option>
            {(tagsQuery.data ?? []).map((tag) => (
              <option key={tag} value={tag}>
                {tag}
              </option>
            ))}
          </select>
        </FilterSection>

        <FilterSection title="Owner / attendee">
          <input
            type="text"
            value={activeOwner}
            onChange={(e) => setActiveOwner(e.target.value)}
            className="w-full rounded border border-gray-300 px-2 py-1 text-sm"
            placeholder="Filter by person…"
          />
        </FilterSection>
      </aside>

      {/* Calendar grid */}
      <div className="flex-1 overflow-hidden p-4">
        <div className="mb-3 flex items-center justify-between">
          <h1 className="text-xl font-bold text-gray-900">Lab calendar</h1>
          <button
            type="button"
            onClick={() => openCreate()}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            + New event
          </button>
        </div>

        <div className="rounded-lg border border-gray-200 bg-white p-3">
          <FullCalendar
            ref={calendarRef}
            plugins={[dayGridPlugin, timeGridPlugin, listPlugin, interactionPlugin]}
            initialView="dayGridMonth"
            headerToolbar={{
              left: 'prev,next today',
              center: 'title',
              right: 'dayGridMonth,timeGridWeek,timeGridDay,listWeek',
            }}
            height="calc(100vh - 180px)"
            selectable
            select={handleSelect}
            eventClick={handleEventClick}
            events={fcEvents}
            datesSet={(arg) =>
              setVisibleRange({
                start: arg.start.toISOString(),
                end: arg.end.toISOString(),
              })
            }
            nowIndicator
          />
        </div>

        {occurrencesQuery.isLoading && (
          <p className="mt-2 text-xs text-gray-500">Loading events…</p>
        )}
        {occurrencesQuery.isError && (
          <p className="mt-2 text-xs text-red-600">Failed to load events.</p>
        )}
      </div>

      {/* Editor modal */}
      {editorOpen && (
        <EventEditorModal
          mode={editorMode}
          initial={draft}
          onChange={setDraft}
          onClose={closeEditor}
          onSave={() => {
            if (editorMode === 'create') {
              createMutation.mutate(draft);
            } else if (editingId) {
              updateMutation.mutate({ id: editingId, data: draft });
            }
          }}
          onDelete={
            editorMode === 'edit' && editingId
              ? () => {
                  if (confirm('Delete this event?')) {
                    deleteMutation.mutate(editingId);
                  }
                }
              : undefined
          }
          saving={createMutation.isPending || updateMutation.isPending}
          shouldFocus={focusedEventId === editingId}
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function emptyDraft(): CalendarEventInput {
  const now = new Date();
  return {
    title: '',
    start_at: now.toISOString(),
    end_at: null,
    all_day: false,
    event_type: 'general',
    description: '',
    notes: '',
    tags: [],
    owner: '',
    attendees: [],
    project_id: null,
    experiment_id: null,
    milestone_id: null,
    location_id: null,
    is_cancelled: false,
  };
}

function FilterSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mb-4">
      <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-gray-400">
        {title}
      </h3>
      <div className="flex flex-col gap-1.5">{children}</div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Event editor modal
// ---------------------------------------------------------------------------

function toLocalInput(value: string | null | undefined): string {
  if (!value) return '';
  const d = new Date(value);
  const tzOffsetMin = d.getTimezoneOffset();
  const local = new Date(d.getTime() - tzOffsetMin * 60_000);
  return local.toISOString().slice(0, 16);
}

function fromLocalInput(value: string): string | null {
  if (!value) return null;
  return new Date(value).toISOString();
}

interface EventEditorModalProps {
  mode: 'create' | 'edit';
  initial: CalendarEventInput;
  onChange: (next: CalendarEventInput) => void;
  onClose: () => void;
  onSave: () => void;
  onDelete?: () => void;
  saving: boolean;
  shouldFocus: boolean;
}

function EventEditorModal({
  mode,
  initial,
  onChange,
  onClose,
  onSave,
  onDelete,
  saving,
}: EventEditorModalProps) {
  const [tagInput, setTagInput] = useState('');

  function update<K extends keyof CalendarEventInput>(key: K, value: CalendarEventInput[K]) {
    onChange({ ...initial, [key]: value });
  }

  function handleAddTag(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key !== 'Enter' && e.key !== ',') return;
    e.preventDefault();
    const t = tagInput.trim();
    if (!t) return;
    if ((initial.tags ?? []).includes(t)) {
      setTagInput('');
      return;
    }
    update('tags', [...(initial.tags ?? []), t]);
    setTagInput('');
  }

  function removeTag(t: string) {
    update('tags', (initial.tags ?? []).filter((x) => x !== t));
  }

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-4">
      <div className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-lg bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-gray-200 p-4">
          <h2 className="text-lg font-semibold text-gray-900">
            {mode === 'create' ? 'New event' : 'Edit event'}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="text-2xl leading-none text-gray-400 hover:text-gray-600"
          >
            ×
          </button>
        </div>

        <div className="space-y-4 p-4">
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Title *</label>
            <input
              type="text"
              value={initial.title}
              onChange={(e) => update('title', e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              autoFocus
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Type</label>
              <select
                value={initial.event_type}
                onChange={(e) => update('event_type', e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              >
                {NATIVE_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex items-end">
              <label className="flex items-center gap-2 text-sm text-gray-700">
                <input
                  type="checkbox"
                  checked={initial.all_day ?? false}
                  onChange={(e) => update('all_day', e.target.checked)}
                />
                All day
              </label>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Start *</label>
              <input
                type="datetime-local"
                value={toLocalInput(initial.start_at)}
                onChange={(e) => update('start_at', fromLocalInput(e.target.value) ?? '')}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">End</label>
              <input
                type="datetime-local"
                value={toLocalInput(initial.end_at)}
                onChange={(e) => update('end_at', fromLocalInput(e.target.value))}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Owner</label>
              <input
                type="text"
                value={initial.owner ?? ''}
                onChange={(e) => update('owner', e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                placeholder="Defaults to you"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">
                Attendees
              </label>
              <input
                type="text"
                value={(initial.attendees ?? []).join(', ')}
                onChange={(e) =>
                  update(
                    'attendees',
                    e.target.value
                      .split(',')
                      .map((s) => s.trim())
                      .filter(Boolean),
                  )
                }
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
                placeholder="Comma-separated names"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Tags</label>
            <div className="mb-1 flex flex-wrap gap-1">
              {(initial.tags ?? []).map((t) => (
                <span
                  key={t}
                  className="inline-flex items-center gap-1 rounded bg-blue-100 px-2 py-0.5 text-xs text-blue-700"
                >
                  {t}
                  <button
                    type="button"
                    onClick={() => removeTag(t)}
                    className="leading-none text-blue-500 hover:text-blue-800"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
            <input
              type="text"
              value={tagInput}
              onChange={(e) => setTagInput(e.target.value)}
              onKeyDown={handleAddTag}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
              placeholder="Type a tag and press Enter"
            />
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">
              Description
            </label>
            <RichMarkdownEditor
              value={initial.description ?? ''}
              onChange={(md) => update('description', md)}
              minHeight={140}
              placeholder="Type [[ to link to a plasmid, protocol, person, etc."
            />
          </div>

          {mode === 'edit' && (
            <label className="flex items-center gap-2 text-sm text-gray-700">
              <input
                type="checkbox"
                checked={initial.is_cancelled ?? false}
                onChange={(e) => update('is_cancelled', e.target.checked)}
              />
              Cancelled
            </label>
          )}
        </div>

        <div className="flex items-center justify-between gap-2 border-t border-gray-200 bg-gray-50 p-3">
          <div>
            {onDelete && (
              <button
                type="button"
                onClick={onDelete}
                disabled={saving}
                className="rounded-lg border border-red-300 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
              >
                Delete
              </button>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-100"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={onSave}
              disabled={saving || !initial.title || !initial.start_at}
              className="rounded-lg bg-blue-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {saving ? 'Saving…' : mode === 'create' ? 'Create' : 'Save'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
