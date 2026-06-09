import { useEffect, useRef, useState } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { journalApi } from '../api/client';
import type { JournalEntryUpdate } from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { BacklinksPanel } from '../components/common/BacklinksPanel';
import LinkedTasksPanel from '../components/tasks/embed/LinkedTasksPanel';

type SaveStatus = 'idle' | 'saving' | 'saved' | 'error';
const AUTOSAVE_DELAY_MS = 1000;

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const STATUS_BADGE: Record<string, string> = {
  draft: 'bg-yellow-100 text-yellow-700',
  published: 'bg-green-100 text-green-700',
};

const ENTITY_ROUTE: Record<string, string> = {
  experiment: '/experiments',
  project: '/projects',
  protocol: '/protocols',
  reference: '/references',
  file: '/files',
  chore_completion: '/chores',
};

const ENTITY_BADGE: Record<string, string> = {
  experiment: 'bg-blue-100 text-blue-700',
  project: 'bg-purple-100 text-purple-700',
  protocol: 'bg-amber-100 text-amber-700',
  reference: 'bg-green-100 text-green-700',
  file: 'bg-gray-100 text-gray-600',
  chore_completion: 'bg-pink-100 text-pink-700',
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatDate(iso: string): string {
  return new Date(iso + 'T00:00:00').toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  });
}

function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  });
}

// ---------------------------------------------------------------------------
// Save status indicator
// ---------------------------------------------------------------------------

function SaveIndicator({ status }: { status: SaveStatus }) {
  if (status === 'idle') return null;
  const config: Record<Exclude<SaveStatus, 'idle'>, { text: string; className: string }> = {
    saving: { text: 'Saving…', className: 'text-gray-400' },
    saved: { text: 'Saved', className: 'text-green-600' },
    error: { text: 'Save failed', className: 'text-red-600' },
  };
  const { text, className } = config[status];
  return <span className={`text-xs font-medium ${className}`}>{text}</span>;
}

// ---------------------------------------------------------------------------
// JournalEntry detail page
// ---------------------------------------------------------------------------

export default function JournalEntry() {
  const { id } = useParams<{ id: string }>();
  const entryId = id!;
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  // Fetch entry detail
  const detailQuery = useQuery({
    queryKey: ['journal-entry', entryId],
    queryFn: async () => {
      const res = await journalApi.get(entryId);
      return res.data;
    },
  });

  // Archive mutation
  const archiveMutation = useMutation({
    mutationFn: async () => {
      await journalApi.archive(entryId);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['journal-entries'] });
      navigate('/journal');
    },
  });

  const detail = detailQuery.data?.data;
  const entry = detail;

  // --- Inline editing + debounced autosave -------------------------------
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [saveStatus, setSaveStatus] = useState<SaveStatus>('idle');

  // Seed local editing state from the loaded entry exactly once.
  const seededRef = useRef(false);
  useEffect(() => {
    if (!seededRef.current && entry) {
      setTitle(entry.title);
      setContent(entry.content);
      seededRef.current = true;
    }
  }, [entry]);

  // Debounce timer + a flag so autosave never fires on initial load.
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const dirtyRef = useRef(false);

  function save(patch: JournalEntryUpdate) {
    setSaveStatus('saving');
    journalApi
      .update(entryId, patch)
      .then(() => {
        setSaveStatus('saved');
        // Keep list/detail caches coherent without clobbering local edits.
        queryClient.invalidateQueries({ queryKey: ['journal-entries'] });
        queryClient.invalidateQueries({ queryKey: ['journal-entry', entryId] });
      })
      .catch(() => {
        setSaveStatus('error');
      });
  }

  function scheduleSave(patch: JournalEntryUpdate) {
    // Coalesce rapid edits: clear any pending timer first.
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => save(patch), AUTOSAVE_DELAY_MS);
  }

  // Schedule an autosave whenever title/content change after the first edit.
  useEffect(() => {
    if (!seededRef.current) return;
    if (!dirtyRef.current) return; // skip the initial seeding render
    scheduleSave({ title, content });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [title, content]);

  // Flush any pending save on unmount.
  useEffect(() => {
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
    };
  }, []);

  function handleTitleChange(next: string) {
    dirtyRef.current = true;
    setTitle(next);
  }

  function handleContentChange(next: string) {
    dirtyRef.current = true;
    setContent(next);
  }
  const links = detail?.links ?? [];
  const autoActivity = detail?.auto_activity;

  // Group links by entity_type
  const linksByType: Record<string, typeof links> = {};
  links.forEach((link) => {
    if (!linksByType[link.entity_type]) linksByType[link.entity_type] = [];
    linksByType[link.entity_type].push(link);
  });

  // Loading state
  if (detailQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-4 w-32 rounded bg-gray-200" />
          <div className="h-8 w-96 rounded bg-gray-200" />
          <div className="h-4 w-64 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  // Error state
  if (detailQuery.error || !entry) {
    return (
      <div className="space-y-4">
        <Link to="/journal" className="text-sm font-medium text-blue-600 hover:text-blue-800">
          &larr; Back to Journal
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load journal entry. It may not exist or the API may be unavailable.
          </p>
        </div>
      </div>
    );
  }

  const statusColors = STATUS_BADGE[entry.status] ?? 'bg-gray-100 text-gray-600';

  return (
    <div className="space-y-6">
      {/* Back link */}
      <Link to="/journal" className="text-sm font-medium text-blue-600 hover:text-blue-800">
        &larr; Back to Journal
      </Link>

      {/* Header card */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <span
                className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${statusColors}`}
              >
                {entry.status}
              </span>
              {entry.is_archived && (
                <span className="inline-flex items-center rounded-full bg-gray-100 px-3 py-1 text-sm font-medium text-gray-600">
                  Archived
                </span>
              )}
            </div>
            <input
              type="text"
              value={title}
              onChange={(e) => handleTitleChange(e.target.value)}
              placeholder="Untitled entry"
              className="mt-2 w-full rounded-lg border border-transparent bg-transparent text-2xl font-bold text-gray-900 hover:border-gray-200 focus:border-blue-400 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-400"
            />
            <div className="mt-1 flex items-center gap-3 text-sm text-gray-500">
              <span>{entry.author_name}</span>
              <span>·</span>
              <span>{formatDate(entry.date)}</span>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-3">
            <SaveIndicator status={saveStatus} />
            <button
              onClick={() => {
                if (confirm('Archive this journal entry?')) {
                  archiveMutation.mutate();
                }
              }}
              disabled={archiveMutation.isPending}
              className="rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 disabled:opacity-50"
            >
              {archiveMutation.isPending ? 'Archiving...' : 'Archive'}
            </button>
          </div>
        </div>

        {/* Project link */}
        {entry.project_id && (
          <div className="mt-3 border-t border-gray-100 pt-3">
            <p className="text-xs font-medium text-gray-500">Project</p>
            <Link
              to={`/projects/${entry.project_id}`}
              className="mt-0.5 text-sm text-blue-600 hover:underline"
            >
              View Project →
            </Link>
          </div>
        )}

        {/* Tags */}
        {entry.tags.length > 0 && (
          <div className="mt-3 border-t border-gray-100 pt-3">
            <p className="text-xs font-medium text-gray-500 mb-2">Tags</p>
            <div className="flex flex-wrap gap-1.5">
              {entry.tags.map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Content (inline editable, autosaved) */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <h2 className="mb-3 text-lg font-semibold text-gray-900">Content</h2>
        <RichMarkdownEditor
          value={content}
          onChange={handleContentChange}
          placeholder="Write…  type [[ to link to a lab entity"
        />
      </div>

      <LinkedTasksPanel entityType="journal" entityId={entryId} />

      {/* Backlinks (entries that mention this journal entry via [[wiki-link]]) */}
      <BacklinksPanel type="journal" id={entryId} />


      {/* Linked Entities */}
      {links.length > 0 && (
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="mb-3 text-lg font-semibold text-gray-900">Linked Entities</h2>
          <div className="space-y-4">
            {Object.entries(linksByType).map(([entityType, typeLinks]) => (
              <div key={entityType}>
                <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-2">
                  {entityType.replace('_', ' ')}s
                </p>
                <div className="space-y-1">
                  {typeLinks.map((link) => {
                    const route = ENTITY_ROUTE[link.entity_type];
                    const badgeColor = ENTITY_BADGE[link.entity_type] ?? 'bg-gray-100 text-gray-600';
                    return (
                      <div key={link.id} className="flex items-center gap-2">
                        <span
                          className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium capitalize ${badgeColor}`}
                        >
                          {link.entity_type.replace('_', ' ')}
                        </span>
                        {route && link.entity_type !== 'chore_completion' ? (
                          <Link
                            to={`${route}/${link.entity_id}`}
                            className="text-sm text-blue-600 hover:underline"
                          >
                            {link.label || link.entity_id}
                          </Link>
                        ) : (
                          <span className="text-sm text-gray-700">
                            {link.label || link.entity_id}
                          </span>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Auto-Activity */}
      {autoActivity && (autoActivity.chore_completions.length > 0 || autoActivity.experiments.length > 0) && (
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <h2 className="mb-3 text-lg font-semibold text-gray-900">Activity on This Date</h2>

          {autoActivity.chore_completions.length > 0 && (
            <div className="mb-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-2">
                Chores Completed
              </p>
              <div className="space-y-1">
                {autoActivity.chore_completions.map((c) => (
                  <div key={c.id} className="flex items-center gap-2 text-sm">
                    <span className="inline-flex items-center rounded-full bg-pink-100 px-2 py-0.5 text-xs font-medium text-pink-700">
                      chore
                    </span>
                    <span className="text-gray-700">{c.chore_name}</span>
                    <span className="text-gray-400">— {c.completed_by}</span>
                    <span className="text-gray-400 text-xs">{formatTime(c.completed_at)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {autoActivity.experiments.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-2">
                Experiments
              </p>
              <div className="space-y-1">
                {autoActivity.experiments.map((exp) => (
                  <div key={exp.id} className="flex items-center gap-2 text-sm">
                    <span className="inline-flex items-center rounded-full bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-700">
                      {exp.status}
                    </span>
                    <Link
                      to={`/experiments/${exp.id}`}
                      className="text-blue-600 hover:underline"
                    >
                      {exp.title}
                    </Link>
                    <span className="text-gray-400">— {exp.experimenter}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
