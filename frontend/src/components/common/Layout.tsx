import { Outlet, useNavigate } from 'react-router-dom';
import Sidebar from './Sidebar';
import NotificationBell from './NotificationBell';
import DemoBanner from './DemoBanner';
import { useAuth } from '../../hooks/useAuth';
import { useNotificationWebSocket } from '../../hooks/useNotificationWebSocket';

// ---------------------------------------------------------------------------
// Role badge colours
// ---------------------------------------------------------------------------

function roleBadgeClass(role: string): string {
  switch (role) {
    case 'admin':
      return 'bg-purple-100 text-purple-800';
    case 'lab_manager':
      return 'bg-blue-100 text-blue-800';
    case 'lab_member':
      return 'bg-green-100 text-green-800';
    case 'readonly':
      return 'bg-gray-100 text-gray-600';
    default:
      return 'bg-gray-100 text-gray-700';
  }
}

function roleLabel(role: string): string {
  return role.replace(/_/g, ' ');
}

// ---------------------------------------------------------------------------
// TopBar
// ---------------------------------------------------------------------------

function TopBar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  if (!user) return null;

  return (
    <header className="flex h-12 shrink-0 items-center justify-end gap-3 border-b border-gray-200 bg-white px-6">
      {/* Notification bell */}
      <NotificationBell />

      {/* Divider */}
      <span className="text-gray-300">|</span>

      {/* Role badge */}
      <span
        className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${roleBadgeClass(user.role)}`}
      >
        {roleLabel(user.role)}
      </span>

      {/* User name */}
      <span className="text-sm font-medium text-gray-700">
        {user.display_name || user.email}
      </span>

      {/* Divider */}
      <span className="text-gray-300">|</span>

      {/* Settings */}
      <button
        onClick={() => navigate('/settings')}
        className="text-sm font-medium text-gray-500 hover:text-blue-600 focus:outline-none"
        type="button"
      >
        Settings
      </button>

      {/* Divider */}
      <span className="text-gray-300">|</span>

      {/* Logout */}
      <button
        onClick={logout}
        className="text-sm font-medium text-gray-500 hover:text-red-600 focus:outline-none"
        type="button"
      >
        Sign out
      </button>
    </header>
  );
}

// ---------------------------------------------------------------------------
// Layout
// ---------------------------------------------------------------------------

export default function Layout() {
  // Connect to WebSocket for real-time notifications; falls back to polling on disconnect
  useNotificationWebSocket();

  return (
    <div className="flex h-screen flex-col bg-gray-50">
      <DemoBanner />
      <div className="flex flex-1 overflow-hidden">
        <Sidebar />
        <div className="flex flex-1 flex-col overflow-hidden">
          <TopBar />
          <main className="flex-1 overflow-auto p-6">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  );
}
