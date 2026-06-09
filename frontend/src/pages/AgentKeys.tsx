import { useState } from 'react';
import { Navigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../hooks/useAuth';
import api from '../api/client';

interface AgentKeyRow {
  id: string;
  name: string;
  prefix: string;
  created_by: string | null;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
  revoked_by: string | null;
  is_active: boolean;
}

interface MintedAgentKey extends AgentKeyRow {
  key: string;
}

function StatusBadge({ active }: { active: boolean }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
        active ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-600'
      }`}
    >
      {active ? 'Active' : 'Revoked'}
    </span>
  );
}

function formatDate(value: string | null): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleString();
}

export default function AgentKeys() {
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();

  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState('');
  const [mintedKey, setMintedKey] = useState<MintedAgentKey | null>(null);
  const [copied, setCopied] = useState(false);
  const [revokeId, setRevokeId] = useState<string | null>(null);

  const isAdmin = currentUser?.role === 'admin';

  const query = useQuery({
    queryKey: ['agent-keys'],
    queryFn: async () => {
      const res = await api.get<{ data: AgentKeyRow[] }>('/agent-keys');
      return res.data.data;
    },
    enabled: isAdmin,
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const res = await api.post<{ data: MintedAgentKey }>('/agent-keys', {
        name: newName,
      });
      return res.data.data;
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['agent-keys'] });
      setShowCreate(false);
      setNewName('');
      setCopied(false);
      setMintedKey(data);
    },
  });

  const revokeMutation = useMutation({
    mutationFn: async (id: string) => {
      await api.post(`/agent-keys/${id}/revoke`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['agent-keys'] });
      setRevokeId(null);
    },
  });

  const keys = query.data ?? [];

  if (!isAdmin) {
    return <Navigate to="/" replace />;
  }

  async function copyKey() {
    if (!mintedKey) return;
    try {
      await navigator.clipboard.writeText(mintedKey.key);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard unavailable (insecure context / permissions) — the user can
      // still select the text manually from the reveal box.
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Agent API Keys</h1>
          <p className="text-sm text-gray-500">
            Per-agent credentials for programmatic access (Claude Code, n8n, etc.)
          </p>
        </div>
        <button
          onClick={() => {
            setShowCreate(!showCreate);
            setNewName('');
          }}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          Mint Key
        </button>
      </div>

      {/* One-time reveal of the freshly minted key */}
      {mintedKey && (
        <div className="rounded-lg border-2 border-amber-300 bg-amber-50 p-4 shadow-sm space-y-3">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h3 className="text-sm font-bold text-amber-900">
                New key for “{mintedKey.name}” — copy it now
              </h3>
              <p className="text-sm text-amber-800">
                This is the only time you will see this key. Store it securely;
                it cannot be retrieved again.
              </p>
            </div>
            <button
              onClick={() => setMintedKey(null)}
              className="shrink-0 rounded-lg border border-amber-400 px-3 py-1.5 text-sm font-medium text-amber-900 hover:bg-amber-100"
            >
              Dismiss
            </button>
          </div>
          <div className="flex items-stretch gap-2">
            <code className="flex-1 overflow-x-auto rounded-lg border border-amber-300 bg-white px-3 py-2 font-mono text-sm text-gray-900">
              {mintedKey.key}
            </code>
            <button
              onClick={copyKey}
              className="shrink-0 rounded-lg bg-amber-600 px-4 py-2 text-sm font-medium text-white hover:bg-amber-700"
            >
              {copied ? 'Copied!' : 'Copy'}
            </button>
          </div>
        </div>
      )}

      {/* Mint form */}
      {showCreate && (
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm space-y-3">
          <h3 className="text-sm font-medium text-gray-900">Mint Agent Key</h3>
          <input
            type="text"
            placeholder="Key name (e.g. Claude Code prod)"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
          <div className="flex gap-2">
            <button
              onClick={() => createMutation.mutate()}
              disabled={!newName.trim() || createMutation.isPending}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {createMutation.isPending ? 'Minting...' : 'Mint'}
            </button>
            <button
              onClick={() => setShowCreate(false)}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
          </div>
          {createMutation.error && (
            <p className="text-sm text-red-600">Failed to mint key. Try again.</p>
          )}
        </div>
      )}

      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">Unable to fetch agent keys.</p>
        </div>
      )}

      {/* Keys table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Name</th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Prefix</th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Created</th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Last used</th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Status</th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {query.isLoading && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-sm text-gray-500">Loading...</td>
              </tr>
            )}
            {!query.isLoading && keys.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-sm text-gray-500">No agent keys yet.</td>
              </tr>
            )}
            {keys.map((k) => (
              <tr key={k.id} className={`hover:bg-gray-50 ${k.is_active ? '' : 'opacity-60'}`}>
                <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-gray-900">{k.name}</td>
                <td className="whitespace-nowrap px-4 py-3 font-mono text-sm text-gray-600">
                  bb_agent_{k.prefix}…
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">{formatDate(k.created_at)}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">{formatDate(k.last_used_at)}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm"><StatusBadge active={k.is_active} /></td>
                <td className="whitespace-nowrap px-4 py-3 text-sm">
                  {k.is_active && (
                    <button
                      onClick={() => setRevokeId(k.id)}
                      className="text-red-600 hover:text-red-800 text-xs font-medium"
                    >
                      Revoke
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Revoke confirmation */}
      {revokeId && (
        <div className="rounded-lg border border-red-200 bg-white p-4 shadow-sm space-y-3">
          <h3 className="text-sm font-medium text-gray-900">Revoke Agent Key</h3>
          <p className="text-sm text-gray-600">
            Revoking immediately rejects any request using this key. This cannot be undone.
          </p>
          <div className="flex gap-2">
            <button
              onClick={() => revokeMutation.mutate(revokeId)}
              disabled={revokeMutation.isPending}
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
            >
              {revokeMutation.isPending ? 'Revoking...' : 'Revoke'}
            </button>
            <button
              onClick={() => setRevokeId(null)}
              className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
