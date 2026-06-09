import { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import api from '../api/client';
import type {
  ApiResponse,
  JournalEntryCreate,
  JournalEntryUpdate,
  JournalLinkResponse,
  Project,
  Experiment,
  Protocol,
  Reference,
} from '../api/client';
import { journalApi } from '../api/client';
import { useAuth } from '../hooks/useAuth';

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function todayISO(): string {
  const d = new Date();
  return d.toISOString().split('T')[0];
}

const ENTITY_TYPES = [
  { value: 'experiment', label: 'Experiment' },
  { value: 'project', label: 'Project' },
  { value: 'protocol', label: 'Protocol' },
  { value: 'reference', label: 'Reference' },
];

const ENTITY_BADGE: Record<string, string> = {
  experiment: 'bg-blue-100 text-blue-700',
  project: 'bg-purple-100 text-purple-700',
  protocol: 'bg-amber-100 text-amber-700',
  reference: 'bg-green-100 text-green-700',
};

interface SearchResult {
  id: string;
  label: string;
}

// ---------------------------------------------------------------------------
// Entity Linker sub-component
// ---------------------------------------------------------------------------

function EntityLinker({
  links,
  onAdd,
  onRemove,
}: {
  links: JournalLinkResponse[];
  onAdd: (entityType: string, entityId: string, label: string) => void;
  onRemove: (linkId: string) => void;
}) {
  const [entityType, setEntityType] = useState('experiment');
  const [searchText, setSearchText] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [searching, setSearching] = useState(false);

  async function doSearch() {
    if (!searchText.trim()) {
      setResults([]);
      return;
    }
    setSearching(true);
    try {
      let items: SearchResult[] = [];
      const params = { search: searchText.trim(), limit: '10' };

      if (entityType === 'experiment') {
        const res = await api.get<ApiResponse<Experiment[]>>('/experiments', { params });
        items = (res.data.data ?? []).map((e) => ({ id: e.id, label: e.title }));
      } else if (entityType === 'project') {
        const res = await api.get<ApiResponse<Project[]>>('/projects', { params });
        items = (res.data.data ?? []).map((p) => ({ id: p.id, label: p.name }));
      } else if (entityType === 'protocol') {
        const res = await api.get<ApiResponse<Protocol[]>>('/protocols', { params });
        items = (res.data.data ?? []).map((p) => ({ id: p.id, label: p.name }));
      } else if (entityType === 'reference') {
        const res = await api.get<ApiResponse<Reference[]>>('/references', { params });
        items = (res.data.data ?? []).map((r) => ({ id: r.id, label: r.title }));
      }
      setResults(items);
    } catch {
      setResults([]);
    } finally {
      setSearching(false);
    }
  }

  function handleSearchKeyDown(e: React.KeyboardEvent) {
    if (e.key === 'Enter') {
      e.preventDefault();
      doSearch();
    }
  }

  function handleSelect(item: SearchResult) {
    onAdd(entityType, item.id, item.label);
    setSearchText('');
    setResults([]);
  }

  return (
    <div>
      <label className="mb-1 block text-sm font-medium text-gray-700">Linked Entities</label>

      {/* Existing links */}
      {links.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mb-3">
          {links.map((link) => {
            const badgeColor = ENTITY_BADGE[link.entity_type] ?? 'bg-gray-100 text-gray-600';
            return (
              <span
                key={link.id}
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${badgeColor}`}
              >
                {link.entity_type}: {link.label || link.entity_id}
                <button
                  type="button"
                  onClick={() => onRemove(link.id)}
                  className="hover:opacity-70"
                >
                  ×
                </button>
              </span>
            );
          })}
        </div>
      )}

      {/* Add link row */}
      <div className="flex gap-2 items-end flex-wrap">
        <select
          value={entityType}
          onChange={(e) => { setEntityType(e.target.value); setResults([]); setSearchText(''); }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
        >
          {ENTITY_TYPES.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </select>
        <input
          type="text"
          placeholder={`Search ${entityType}s...`}
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          onKeyDown={handleSearchKeyDown}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none flex-1 min-w-[200px]"
        />
        <button
          type="button"
          onClick={doSearch}
          disabled={searching}
          className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
        >
          {searching ? 'Searching...' : 'Search'}
        </button>
      </div>

      {/* Search results */}
      {results.length > 0 && (
        <div className="mt-2 rounded-lg border border-gray-200 bg-white max-h-48 overflow-y-auto shadow-sm">
          {results.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => handleSelect(item)}
              className="w-full px-4 py-2 text-left text-sm hover:bg-gray-50 border-b border-gray-100 last:border-b-0"
            >
              <span className="font-medium text-gray-900">{item.label}</span>
              <span className="ml-2 text-xs text-gray-400">{item.id.slice(0, 8)}…</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// JournalForm page (create + edit)
// ---------------------------------------------------------------------------

export default function JournalForm() {
  const { id } = useParams<{ id: string }>();
  const isEditing = !!id;
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user } = useAuth();

  // Form state
  const [title, setTitle] = useState('');
  const [date, setDate] = useState(todayISO());
  const [projectId, setProjectId] = useState('');
  const [status, setStatus] = useState('draft');
  const [tagInput, setTagInput] = useState('');
  const [tags, setTags] = useState<string[]>([]);
  const [content, setContent] = useState('');
  const [links, setLinks] = useState<JournalLinkResponse[]>([]);

  // Pending link adds/removes (for edit mode)
  const [pendingLinkAdds, setPendingLinkAdds] = useState<Array<{ entity_type: string; entity_id: string; label: string }>>([]);
  const [pendingLinkRemoves, setPendingLinkRemoves] = useState<string[]>([]);

  // Temp ID counter for optimistic new links
  const [tempIdCounter, setTempIdCounter] = useState(0);

  // Fetch existing entry if editing
  const detailQuery = useQuery({
    queryKey: ['journal-entry', id],
    queryFn: async () => {
      const res = await journalApi.get(id!);
      return res.data;
    },
    enabled: isEditing,
  });

  // Populate form when editing
  useEffect(() => {
    if (detailQuery.data?.data) {
      const entry = detailQuery.data.data;
      setTitle(entry.title);
      setDate(entry.date);
      setProjectId(entry.project_id ?? '');
      setStatus(entry.status);
      setTags(entry.tags);
      setContent(entry.content);
      setLinks(entry.links);
    }
  }, [detailQuery.data]);

  // Fetch projects for dropdown
  const projectsQuery = useQuery({
    queryKey: ['projects'],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Project[]>>('/projects');
      return res.data;
    },
  });
  const projects = projectsQuery.data?.data ?? [];

  // Fetch daily activity for the selected date
  const activityQuery = useQuery({
    queryKey: ['daily-activity', date, user?.id],
    queryFn: async () => {
      const res = await journalApi.dailyActivity({ date, author_id: user!.id });
      return res.data;
    },
    enabled: !!date && !!user?.id,
  });
  const activity = activityQuery.data?.data;

  // Create mutation
  const createMutation = useMutation({
    mutationFn: async (body: JournalEntryCreate) => {
      const res = await journalApi.create(body);
      return res.data;
    },
    onSuccess: async (data) => {
      const entryId = data.data.id;
      // Add any pending links
      for (const link of pendingLinkAdds) {
        try {
          await journalApi.addLink(entryId, {
            entity_type: link.entity_type,
            entity_id: link.entity_id,
            label: link.label,
          });
        } catch {
          // best effort
        }
      }
      queryClient.invalidateQueries({ queryKey: ['journal-entries'] });
      navigate(`/journal/${entryId}`);
    },
  });

  // Update mutation
  const updateMutation = useMutation({
    mutationFn: async (body: JournalEntryUpdate) => {
      const res = await journalApi.update(id!, body);
      return res.data;
    },
    onSuccess: async () => {
      // Process link changes
      for (const linkId of pendingLinkRemoves) {
        try {
          await journalApi.removeLink(id!, linkId);
        } catch {
          // best effort
        }
      }
      for (const link of pendingLinkAdds) {
        try {
          await journalApi.addLink(id!, {
            entity_type: link.entity_type,
            entity_id: link.entity_id,
            label: link.label,
          });
        } catch {
          // best effort
        }
      }
      queryClient.invalidateQueries({ queryKey: ['journal-entries'] });
      queryClient.invalidateQueries({ queryKey: ['journal-entry', id] });
      navigate(`/journal/${id}`);
    },
  });

  const isPending = createMutation.isPending || updateMutation.isPending;
  const error = createMutation.error || updateMutation.error;

  // Tag handling
  function handleAddTag(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      const tag = tagInput.trim().replace(/,/g, '');
      if (tag && !tags.includes(tag)) {
        setTags([...tags, tag]);
      }
      setTagInput('');
    }
  }

  function handleRemoveTag(tag: string) {
    setTags(tags.filter((t) => t !== tag));
  }

  // Link management (optimistic UI)
  function handleAddLink(entityType: string, entityId: string, label: string) {
    // Check for duplicates
    const isDuplicate =
      links.some((l) => l.entity_type === entityType && l.entity_id === entityId) ||
      pendingLinkAdds.some((l) => l.entity_type === entityType && l.entity_id === entityId);
    if (isDuplicate) return;

    // Add to pending adds
    setPendingLinkAdds([...pendingLinkAdds, { entity_type: entityType, entity_id: entityId, label }]);

    // Add optimistic link to UI
    const tempId = `temp-${tempIdCounter}`;
    setTempIdCounter(tempIdCounter + 1);
    setLinks([
      ...links,
      {
        id: tempId,
        journal_entry_id: id ?? '',
        entity_type: entityType,
        entity_id: entityId,
        label,
        created_at: new Date().toISOString(),
      },
    ]);
  }

  function handleRemoveLink(linkId: string) {
    // If it's a temp link, just remove from pending adds
    if (linkId.startsWith('temp-')) {
      const link = links.find((l) => l.id === linkId);
      if (link) {
        setPendingLinkAdds(
          pendingLinkAdds.filter(
            (a) => !(a.entity_type === link.entity_type && a.entity_id === link.entity_id),
          ),
        );
      }
    } else {
      // Real link — mark for removal
      setPendingLinkRemoves([...pendingLinkRemoves, linkId]);
    }
    setLinks(links.filter((l) => l.id !== linkId));
  }

  // Submit
  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    const body = {
      title,
      content,
      date,
      project_id: projectId || null,
      tags,
      status,
    };

    if (isEditing) {
      updateMutation.mutate(body);
    } else {
      createMutation.mutate(body as JournalEntryCreate);
    }
  }

  // Loading for edit mode
  if (isEditing && detailQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-4 w-32 rounded bg-gray-200" />
          <div className="h-8 w-64 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-3xl">
      {/* Back link */}
      <Link
        to={isEditing ? `/journal/${id}` : '/journal'}
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; {isEditing ? 'Back to Entry' : 'Back to Journal'}
      </Link>

      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          {isEditing ? 'Edit Journal Entry' : 'New Journal Entry'}
        </h1>
        <p className="text-sm text-gray-500">
          {isEditing ? 'Update the journal entry below.' : 'Record your lab work for the day.'}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm space-y-4">
          {/* Title */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Title *</label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="e.g., CAR-T viability assay — plate 3"
            />
          </div>

          {/* Date + Status + Project row */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Date</label>
              <input
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Status</label>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              >
                <option value="draft">Draft</option>
                <option value="published">Published</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">Project</label>
              <select
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              >
                <option value="">None</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
          </div>

          {/* Tags */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Tags</label>
            <div className="flex flex-wrap gap-1.5 mb-2">
              {tags.map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700"
                >
                  {tag}
                  <button
                    type="button"
                    onClick={() => handleRemoveTag(tag)}
                    className="hover:text-blue-900"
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
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
              placeholder="Type a tag and press Enter"
            />
            <p className="mt-1 text-xs text-gray-400">Press Enter or comma to add a tag</p>
          </div>

          {/* Content — live WYSIWYG markdown editor with [[wiki-links]] */}
          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700">Content *</label>
            <RichMarkdownEditor
              value={content}
              onChange={setContent}
              minHeight={420}
              placeholder="Write your lab notes here. Type [[ to link to a plasmid, protocol, person, etc."
            />
            <p className="mt-1 text-xs text-gray-400">
              Supports markdown. Type <code className="bg-gray-100 px-1 rounded">[[</code>{' '}
              to link to another lab entity.
            </p>
          </div>
        </div>

        {/* Entity Links */}
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <EntityLinker
            links={links}
            onAdd={handleAddLink}
            onRemove={handleRemoveLink}
          />
        </div>

        {/* Auto-Activity Preview */}
        {activity && (activity.chore_completions.length > 0 || activity.experiments.length > 0) && (
          <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
            <h3 className="text-sm font-semibold text-gray-900 mb-2">
              Auto-Detected Activity for {date}
            </h3>
            {activity.chore_completions.length > 0 && (
              <div className="mb-3">
                <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-1">
                  Chores Completed
                </p>
                {activity.chore_completions.map((c) => (
                  <p key={c.id} className="text-sm text-gray-600">
                    • {c.chore_name} — {c.completed_by}
                  </p>
                ))}
              </div>
            )}
            {activity.experiments.length > 0 && (
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-1">
                  Experiments
                </p>
                {activity.experiments.map((exp) => (
                  <p key={exp.id} className="text-sm text-gray-600">
                    • {exp.title} ({exp.status}) — {exp.experimenter}
                  </p>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4">
            <p className="text-sm font-medium text-red-800">
              Failed to save journal entry. Please check your input and try again.
            </p>
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-3">
          <button
            type="submit"
            disabled={isPending}
            className="rounded-lg bg-blue-600 px-6 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none disabled:opacity-50"
          >
            {isPending ? 'Saving...' : isEditing ? 'Update Entry' : 'Create Entry'}
          </button>
          <Link
            to={isEditing ? `/journal/${id}` : '/journal'}
            className="rounded-lg border border-gray-300 bg-white px-6 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Cancel
          </Link>
        </div>
      </form>
    </div>
  );
}
