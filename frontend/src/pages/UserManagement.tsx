import { useState } from 'react';
import { Navigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../hooks/useAuth';
import api from '../api/client';
import { useSortableTable } from '../hooks/useSortableTable';
import SortHeader from '../components/common/SortHeader';

interface UserRow {
  id: string;
  email: string;
  name: string;
  role: string;
  is_active: boolean;
}

function RoleBadge({ role }: { role: string }) {
  const styles: Record<string, string> = {
    admin: 'bg-purple-100 text-purple-800',
    lab_member: 'bg-green-100 text-green-800',
    read_only: 'bg-gray-100 text-gray-700',
    agent: 'bg-blue-100 text-blue-800',
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${styles[role] ?? 'bg-gray-100 text-gray-800'}`}>
      {role.replace('_', ' ')}
    </span>
  );
}

export default function UserManagement() {
  const { user: currentUser } = useAuth();
  const queryClient = useQueryClient();

  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newRole, setNewRole] = useState('lab_member');

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState('');
  const [editEmail, setEditEmail] = useState('');
  const [editRole, setEditRole] = useState('');

  const [resetId, setResetId] = useState<string | null>(null);
  const [resetPassword, setResetPassword] = useState('');
  const [resetMsg, setResetMsg] = useState('');

  const isAdmin = currentUser?.role === 'admin';

  const query = useQuery({
    queryKey: ['users'],
    queryFn: async () => {
      const res = await api.get<{ data: UserRow[] }>('/users');
      return res.data.data;
    },
    enabled: isAdmin,
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      await api.post('/users', {
        name: newName,
        email: newEmail,
        password: newPassword,
        role: newRole,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] });
      setShowCreate(false);
      setNewName('');
      setNewEmail('');
      setNewPassword('');
      setNewRole('lab_member');
    },
  });

  const updateMutation = useMutation({
    mutationFn: async (userId: string) => {
      await api.patch(`/users/${userId}`, {
        name: editName,
        email: editEmail,
        role: editRole,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] });
      setEditingId(null);
    },
  });

  const toggleActiveMutation = useMutation({
    mutationFn: async ({ userId, isActive }: { userId: string; isActive: boolean }) => {
      await api.patch(`/users/${userId}`, { is_active: isActive });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] });
    },
  });

  const resetMutation = useMutation({
    mutationFn: async (userId: string) => {
      await api.post(`/users/${userId}/reset-password`, { new_password: resetPassword });
    },
    onSuccess: () => {
      setResetMsg('Password reset successfully.');
      setResetPassword('');
      setTimeout(() => {
        setResetId(null);
        setResetMsg('');
      }, 2000);
    },
  });

  const users = query.data ?? [];

  const { sortedRows, sort, toggleSort } = useSortableTable<
    UserRow,
    'name' | 'email' | 'role' | 'active'
  >(users, {
    name: (u) => u.name,
    email: (u) => u.email,
    role: (u) => u.role,
    active: (u) => (u.is_active ? 1 : 0),
  });

  if (!isAdmin) {
    return <Navigate to="/" replace />;
  }

  function startEdit(u: UserRow) {
    setEditingId(u.id);
    setEditName(u.name);
    setEditEmail(u.email);
    setEditRole(u.role);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">User Management</h1>
          <p className="text-sm text-gray-500">Manage lab member accounts</p>
        </div>
        <button
          onClick={() => setShowCreate(!showCreate)}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          Add User
        </button>
      </div>

      {/* Create form */}
      {showCreate && (
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm space-y-3">
          <h3 className="text-sm font-medium text-gray-900">New User</h3>
          <div className="grid grid-cols-2 gap-3">
            <input type="text" placeholder="Full name" value={newName} onChange={(e) => setNewName(e.target.value)} className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none" />
            <input type="email" placeholder="Email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none" />
            <input type="password" placeholder="Password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none" />
            <select value={newRole} onChange={(e) => setNewRole(e.target.value)} className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none">
              <option value="lab_member">Lab Member</option>
              <option value="admin">Admin</option>
              <option value="read_only">Read Only</option>
            </select>
          </div>
          <div className="flex gap-2">
            <button onClick={() => createMutation.mutate()} disabled={!newName || !newEmail || !newPassword || createMutation.isPending} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50">
              {createMutation.isPending ? 'Creating...' : 'Create'}
            </button>
            <button onClick={() => setShowCreate(false)} className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50">Cancel</button>
          </div>
        </div>
      )}

      {query.error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">Unable to fetch users.</p>
        </div>
      )}

      {/* Users table */}
      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <SortHeader sortKey="name" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Name</SortHeader>
              <SortHeader sortKey="email" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Email</SortHeader>
              <SortHeader sortKey="role" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Role</SortHeader>
              <SortHeader sortKey="active" sort={sort} onToggle={toggleSort} className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Active</SortHeader>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-gray-500">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {query.isLoading && (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-sm text-gray-500">Loading...</td></tr>
            )}
            {!query.isLoading && users.length === 0 && (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-sm text-gray-500">No users found.</td></tr>
            )}
            {sortedRows.map((u) => (
              <tr key={u.id} className="hover:bg-gray-50">
                <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-gray-900">{u.name}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-600">{u.email}</td>
                <td className="whitespace-nowrap px-4 py-3 text-sm"><RoleBadge role={u.role} /></td>
                <td className="whitespace-nowrap px-4 py-3 text-sm">
                  <button
                    onClick={() => toggleActiveMutation.mutate({ userId: u.id, isActive: !u.is_active })}
                    className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors ${u.is_active ? 'bg-blue-600' : 'bg-gray-300'}`}
                  >
                    <span className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${u.is_active ? 'translate-x-4' : 'translate-x-0.5'}`} />
                  </button>
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-sm space-x-2">
                  <button onClick={() => startEdit(u)} className="text-blue-600 hover:text-blue-800 text-xs font-medium">Edit</button>
                  <button onClick={() => { setResetId(u.id); setResetPassword(''); setResetMsg(''); }} className="text-amber-600 hover:text-amber-800 text-xs font-medium">Reset PW</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Edit modal */}
      {editingId && (
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm space-y-3">
          <h3 className="text-sm font-medium text-gray-900">Edit User</h3>
          <div className="grid grid-cols-3 gap-3">
            <input type="text" value={editName} onChange={(e) => setEditName(e.target.value)} placeholder="Name" className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none" />
            <input type="email" value={editEmail} onChange={(e) => setEditEmail(e.target.value)} placeholder="Email" className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none" />
            <select value={editRole} onChange={(e) => setEditRole(e.target.value)} className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none">
              <option value="lab_member">Lab Member</option>
              <option value="admin">Admin</option>
              <option value="read_only">Read Only</option>
            </select>
          </div>
          <div className="flex gap-2">
            <button onClick={() => updateMutation.mutate(editingId)} disabled={updateMutation.isPending} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50">
              {updateMutation.isPending ? 'Saving...' : 'Save'}
            </button>
            <button onClick={() => setEditingId(null)} className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50">Cancel</button>
          </div>
        </div>
      )}

      {/* Reset password modal */}
      {resetId && (
        <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm space-y-3">
          <h3 className="text-sm font-medium text-gray-900">Reset User Password</h3>
          {resetMsg ? (
            <div className="rounded-lg border border-green-200 bg-green-50 px-4 py-3">
              <p className="text-sm text-green-700">{resetMsg}</p>
            </div>
          ) : (
            <>
              <input type="password" value={resetPassword} onChange={(e) => setResetPassword(e.target.value)} placeholder="New password" className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none" />
              <div className="flex gap-2">
                <button onClick={() => resetMutation.mutate(resetId)} disabled={!resetPassword || resetMutation.isPending} className="rounded-lg bg-amber-600 px-4 py-2 text-sm font-medium text-white hover:bg-amber-700 disabled:opacity-50">
                  {resetMutation.isPending ? 'Resetting...' : 'Reset Password'}
                </button>
                <button onClick={() => setResetId(null)} className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50">Cancel</button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
