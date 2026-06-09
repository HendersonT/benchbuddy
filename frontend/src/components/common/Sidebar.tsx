import { NavLink } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';

type NavItem = { path: string; label: string; icon: string; adminOnly?: boolean };
type NavSection = { title: string; items: NavItem[] };

const navSections: NavSection[] = [
  {
    title: 'Dashboard',
    items: [
      { path: '/', label: 'Dashboard', icon: 'D' },
      { path: '/calendar', label: 'Calendar', icon: 'C' },
      { path: '/tasks', label: 'Tasks', icon: '✓' },
    ],
  },
  {
    title: 'Inventory',
    items: [
      { path: '/inventory', label: 'Inventory', icon: 'I' },
      { path: '/suppliers', label: 'Suppliers', icon: 'S' },
      { path: '/purchase-orders', label: 'Purchase Orders', icon: 'P' },
      { path: '/orders', label: 'Order Requests', icon: 'O' },
      { path: '/locations', label: 'Locations', icon: 'L' },
      { path: '/freezer-map', label: 'Freezer Map', icon: 'F' },
    ],
  },
  {
    title: 'Lab Work',
    items: [
      { path: '/experiments', label: 'Experiments', icon: 'E' },
      { path: '/protocols', label: 'Protocols', icon: 'R' },
      { path: '/plasmids', label: 'Plasmids', icon: 'M' },
      { path: '/primers', label: 'Primers', icon: 'N' },
      { path: '/journal', label: 'Lab Journal', icon: 'J' },
    ],
  },
  {
    title: 'Knowledge',
    items: [
      { path: '/references', label: 'References', icon: 'R' },
      { path: '/files', label: 'Files', icon: 'F' },
    ],
  },
  {
    title: 'Operations',
    items: [
      { path: '/tasks/boards/lab-chores', label: 'Lab Chores', icon: 'C' },
      { path: '/equipment', label: 'Equipment', icon: 'Q' },
      { path: '/onboarding', label: 'Onboarding', icon: 'B' },
      { path: '/projects', label: 'Projects', icon: 'J' },
    ],
  },
  {
    title: 'Admin',
    items: [
      { path: '/spending', label: 'Spending', icon: '$' },
      { path: '/scanner', label: 'Scanner', icon: 'X' },
      { path: '/settings/users', label: 'Users', icon: 'U', adminOnly: true },
      { path: '/settings/agent-keys', label: 'Agent Keys', icon: 'K', adminOnly: true },
      { path: '/admin/system', label: 'System', icon: 'S', adminOnly: true },
    ],
  },
];

function NavItemLink({ item }: { item: NavItem }) {
  return (
    <NavLink
      to={item.path}
      end={item.path === '/'}
      className={({ isActive }) =>
        `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
          isActive
            ? 'bg-blue-50 text-blue-700'
            : 'text-gray-600 hover:bg-gray-100'
        }`
      }
    >
      <span className="w-6 h-6 rounded bg-gray-200 flex items-center justify-center text-xs font-bold text-gray-600">
        {item.icon}
      </span>
      {item.label}
    </NavLink>
  );
}

export default function Sidebar() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  return (
    <aside className="w-64 bg-white border-r border-gray-200 flex flex-col">
      <div className="p-4 border-b border-gray-200">
        <h1 className="text-xl font-bold text-gray-800">BenchBuddy</h1>
        <p className="text-sm text-gray-500">Lab Management</p>
      </div>
      <nav className="flex-1 overflow-y-auto p-2">
        {navSections.map((section) => {
          const visibleItems = section.items.filter(
            (item) => !item.adminOnly || isAdmin,
          );
          if (visibleItems.length === 0) return null;
          return (
            <div key={section.title} className="mb-2">
              <p className="px-3 py-1 text-xs font-bold uppercase tracking-wider text-gray-400">
                {section.title}
              </p>
              {visibleItems.map((item) => (
                <NavItemLink key={item.path} item={item} />
              ))}
            </div>
          );
        })}
      </nav>
      <div className="border-t border-gray-200 p-2">
        <NavItemLink item={{ path: '/settings', label: 'Settings', icon: '\u2699' }} />
      </div>
    </aside>
  );
}
