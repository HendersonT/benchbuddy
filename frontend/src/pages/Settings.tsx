import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import api from '../api/client';

// ---------------------------------------------------------------------------
// Change Password Form
// ---------------------------------------------------------------------------

function ChangePasswordForm() {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [status, setStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle');
  const [errorMsg, setErrorMsg] = useState('');

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg('');

    if (newPassword.length < 8) {
      setErrorMsg('New password must be at least 8 characters.');
      setStatus('error');
      return;
    }

    if (newPassword !== confirmPassword) {
      setErrorMsg('New passwords do not match.');
      setStatus('error');
      return;
    }

    setStatus('loading');
    try {
      await api.post('/auth/change-password', {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setStatus('success');
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err: unknown) {
      setStatus('error');
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      setErrorMsg(
        axiosErr?.response?.data?.detail || 'Failed to change password.'
      );
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4 max-w-md">
      <div>
        <label htmlFor="current-pw" className="block text-sm font-medium text-gray-700 mb-1">
          Current Password
        </label>
        <input
          id="current-pw"
          type="password"
          autoComplete="current-password"
          required
          value={currentPassword}
          onChange={(e) => setCurrentPassword(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
        />
      </div>

      <div>
        <label htmlFor="new-pw" className="block text-sm font-medium text-gray-700 mb-1">
          New Password
        </label>
        <input
          id="new-pw"
          type="password"
          autoComplete="new-password"
          required
          value={newPassword}
          onChange={(e) => setNewPassword(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
        />
        <p className="mt-1 text-xs text-gray-500">Minimum 8 characters</p>
      </div>

      <div>
        <label htmlFor="confirm-pw" className="block text-sm font-medium text-gray-700 mb-1">
          Confirm New Password
        </label>
        <input
          id="confirm-pw"
          type="password"
          autoComplete="new-password"
          required
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
        />
      </div>

      {status === 'error' && (
        <div className="p-3 bg-red-50 text-red-700 text-sm rounded-lg">{errorMsg}</div>
      )}

      {status === 'success' && (
        <div className="p-3 bg-green-50 text-green-700 text-sm rounded-lg">
          Password changed successfully.
        </div>
      )}

      <button
        type="submit"
        disabled={status === 'loading'}
        className="px-4 py-2 bg-blue-600 text-white text-sm font-medium rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {status === 'loading' ? 'Changing…' : 'Change Password'}
      </button>
    </form>
  );
}

// ---------------------------------------------------------------------------
// Settings Page
// ---------------------------------------------------------------------------

function roleBadgeClass(role: string): string {
  switch (role) {
    case 'admin':
      return 'bg-purple-100 text-purple-800';
    case 'lab_manager':
      return 'bg-blue-100 text-blue-800';
    case 'lab_member':
      return 'bg-green-100 text-green-800';
    default:
      return 'bg-gray-100 text-gray-700';
  }
}

export default function Settings() {
  const { user } = useAuth();

  if (!user) return null;

  return (
    <div className="p-6 max-w-2xl">
      <h1 className="text-2xl font-bold text-gray-800 mb-8">Settings</h1>

      {/* Profile section */}
      <section className="mb-10">
        <h2 className="text-lg font-semibold text-gray-700 mb-4">Profile</h2>
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <span className="block text-xs font-medium text-gray-500 uppercase tracking-wider mb-1">Name</span>
              <span className="text-sm text-gray-900">{user.display_name || '—'}</span>
            </div>
            <div>
              <span className="block text-xs font-medium text-gray-500 uppercase tracking-wider mb-1">Email</span>
              <span className="text-sm text-gray-900">{user.email}</span>
            </div>
            <div>
              <span className="block text-xs font-medium text-gray-500 uppercase tracking-wider mb-1">Role</span>
              <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${roleBadgeClass(user.role)}`}>
                {user.role.replace(/_/g, ' ')}
              </span>
            </div>
            <div>
              <span className="block text-xs font-medium text-gray-500 uppercase tracking-wider mb-1">Account ID</span>
              <span className="text-sm text-gray-500 font-mono">{user.id.slice(0, 8)}…</span>
            </div>
          </div>
        </div>
      </section>

      {/* Notifications section */}
      <section className="mb-10">
        <h2 className="text-lg font-semibold text-gray-700 mb-4">Notifications</h2>
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <Link
            to="/settings/notifications"
            className="inline-flex items-center gap-2 text-sm font-medium text-blue-600 hover:text-blue-800"
          >
            Notification Preferences
            <span className="text-gray-400">&rarr;</span>
          </Link>
          <p className="mt-1 text-xs text-gray-500">
            Choose which events alert you in-app or via Telegram, and set quiet hours.
          </p>
        </div>
      </section>

      {/* Administration section */}
      <section className="mb-10">
        <h2 className="text-lg font-semibold text-gray-700 mb-4">Administration</h2>
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <Link
            to="/settings/categories"
            className="inline-flex items-center gap-2 text-sm font-medium text-blue-600 hover:text-blue-800"
          >
            Manage Categories
            <span className="text-gray-400">&rarr;</span>
          </Link>
          <p className="mt-1 text-xs text-gray-500">
            Rename, delete, merge, and reorganize inventory categories.
          </p>
          {user.role === 'admin' && (
            <div className="mt-4 pt-4 border-t border-gray-100">
              <Link
                to="/settings/users"
                className="inline-flex items-center gap-2 text-sm font-medium text-blue-600 hover:text-blue-800"
              >
                Manage Users
                <span className="text-gray-400">&rarr;</span>
              </Link>
              <p className="mt-1 text-xs text-gray-500">
                Create, edit, and manage lab member accounts and roles.
              </p>
            </div>
          )}
        </div>
      </section>

      {/* Change Password section */}
      <section>
        <h2 className="text-lg font-semibold text-gray-700 mb-4">Change Password</h2>
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <ChangePasswordForm />
        </div>
      </section>
    </div>
  );
}
