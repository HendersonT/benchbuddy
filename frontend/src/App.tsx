import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from './hooks/useAuth';
import Layout from './components/common/Layout';
import LoginPage from './pages/LoginPage';
import Dashboard from './pages/Dashboard';
import InventoryBrowser from './pages/InventoryBrowser';
import PartDetail from './pages/PartDetail';
import Suppliers from './pages/Suppliers';
import PurchaseOrders from './pages/PurchaseOrders';
import Locations from './pages/Locations';
import Experiments from './pages/Experiments';
import ExperimentDetail from './pages/ExperimentDetail';
import NewExperiment from './pages/NewExperiment';
import Protocols from './pages/Protocols';
import ProtocolDetail from './pages/ProtocolDetail';
import ProtocolEditor from './pages/ProtocolEditor';
import EquipmentRegistry from './pages/EquipmentRegistry';
import EquipmentDetail from './pages/EquipmentDetail';
import PlasmidRegistry from './pages/PlasmidRegistry';
import PlasmidDetail from './pages/PlasmidDetail';
import FreezerMap from './pages/FreezerMap';
import PrimerRegistry from './pages/PrimerRegistry';
import PrimerDetail from './pages/PrimerDetail';
import Projects from './pages/Projects';
import ProjectDetail from './pages/ProjectDetail';
import NewProject from './pages/NewProject';
import Scanner from './pages/Scanner';
import Settings from './pages/Settings';
import CategoryManager from './pages/CategoryManager';
import SpendingDashboard from './pages/SpendingDashboard';
import OnboardingTemplates from './pages/OnboardingTemplates';
import OnboardingDetail from './pages/OnboardingDetail';
import MyOnboarding from './pages/MyOnboarding';
import OrderRequests from './pages/OrderRequests';
import NewOrderRequest from './pages/NewOrderRequest';
import OrderRequestDetail from './pages/OrderRequestDetail';
import Notifications from './pages/Notifications';
import NotificationPreferences from './pages/NotificationPreferences';
import UserManagement from './pages/UserManagement';
import AgentKeys from './pages/AgentKeys';
import References from './pages/References';
import ReferenceDetail from './pages/ReferenceDetail';
import ReferenceForm from './pages/ReferenceForm';
import Collections from './pages/Collections';
import CollectionDetail from './pages/CollectionDetail';
import FileBrowser from './pages/FileBrowser';
import FileDetail from './pages/FileDetail';
import Journal from './pages/Journal';
import JournalEntry from './pages/JournalEntry';
import JournalForm from './pages/JournalForm';
import Calendar from './pages/Calendar';
import AdminSystem from './pages/AdminSystem';
import Tasks from './pages/Tasks';
import TaskDetail from './pages/TaskDetail';
import BoardSettings from './pages/BoardSettings';

const queryClient = new QueryClient();

// ---------------------------------------------------------------------------
// ProtectedRoute — redirects to /login if not authenticated
// ---------------------------------------------------------------------------

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex h-screen items-center justify-center bg-gray-50">
        <svg
          className="h-8 w-8 animate-spin text-blue-600"
          xmlns="http://www.w3.org/2000/svg"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
          />
        </svg>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
}

// ---------------------------------------------------------------------------
// App
// ---------------------------------------------------------------------------

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            {/* Public */}
            <Route path="/login" element={<LoginPage />} />

            {/* Protected — all wrapped in Layout */}
            <Route
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route path="/" element={<Dashboard />} />
              <Route path="/inventory" element={<InventoryBrowser />} />
              <Route path="/inventory/:id" element={<PartDetail />} />
              <Route path="/suppliers" element={<Suppliers />} />
              <Route path="/purchase-orders" element={<PurchaseOrders />} />
              <Route path="/locations" element={<Locations />} />
              <Route path="/experiments" element={<Experiments />} />
              <Route path="/experiments/new" element={<NewExperiment />} />
              <Route path="/experiments/:id" element={<ExperimentDetail />} />
              <Route path="/protocols" element={<Protocols />} />
              <Route path="/protocols/new" element={<ProtocolEditor />} />
              <Route path="/protocols/:id" element={<ProtocolDetail />} />
              <Route path="/protocols/:id/edit" element={<ProtocolEditor />} />
              {/* Deploy 2: chores migrated to the Lab Chores task board.
                  Legacy routes redirect so old bookmarks never 404. */}
              <Route path="/chores" element={<Navigate to="/tasks/boards/lab-chores" replace />} />
              <Route path="/chores/new" element={<Navigate to="/tasks/boards/lab-chores" replace />} />
              <Route path="/chores/:id/edit" element={<Navigate to="/tasks/boards/lab-chores" replace />} />
              <Route path="/chores/:id" element={<Navigate to="/tasks/boards/lab-chores" replace />} />
              <Route path="/equipment" element={<EquipmentRegistry />} />
              <Route path="/equipment/:id" element={<EquipmentDetail />} />
              <Route path="/plasmids" element={<PlasmidRegistry />} />
              <Route path="/plasmids/:id" element={<PlasmidDetail />} />
              <Route path="/primers" element={<PrimerRegistry />} />
              <Route path="/primers/:id" element={<PrimerDetail />} />
              <Route path="/freezer-map" element={<FreezerMap />} />
              <Route path="/projects" element={<Projects />} />
              <Route path="/projects/new" element={<NewProject />} />
              <Route path="/projects/:id" element={<ProjectDetail />} />
              <Route path="/spending" element={<SpendingDashboard />} />
              <Route path="/scanner" element={<Scanner />} />
              <Route path="/onboarding" element={<OnboardingTemplates />} />
              <Route path="/onboarding/my" element={<MyOnboarding />} />
              <Route path="/onboarding/:id" element={<OnboardingDetail />} />
              <Route path="/orders" element={<OrderRequests />} />
              <Route path="/orders/new" element={<NewOrderRequest />} />
              <Route path="/orders/:id" element={<OrderRequestDetail />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/settings/categories" element={<CategoryManager />} />
              <Route path="/settings/users" element={<UserManagement />} />
              <Route path="/settings/agent-keys" element={<AgentKeys />} />
              <Route path="/admin/system" element={<AdminSystem />} />
              <Route path="/notifications" element={<Notifications />} />
              <Route path="/settings/notifications" element={<NotificationPreferences />} />
              {/* Sprint 3: References & Files */}
              <Route path="/references" element={<References />} />
              <Route path="/references/new" element={<ReferenceForm />} />
              <Route path="/references/:id" element={<ReferenceDetail />} />
              <Route path="/references/:id/edit" element={<ReferenceForm />} />
              <Route path="/collections" element={<Collections />} />
              <Route path="/collections/:id" element={<CollectionDetail />} />
              <Route path="/files" element={<FileBrowser />} />
              <Route path="/files/:id" element={<FileDetail />} />
              {/* Sprint 4: Lab Journal */}
              <Route path="/journal" element={<Journal />} />
              <Route path="/journal/new" element={<JournalForm />} />
              <Route path="/journal/:id" element={<JournalEntry />} />
              <Route path="/journal/:id/edit" element={<JournalForm />} />
              {/* Lab calendar */}
              <Route path="/calendar" element={<Calendar />} />
              {/* Task tracking */}
              <Route path="/tasks" element={<Tasks />} />
              <Route path="/tasks/boards/:boardId" element={<Tasks />} />
              <Route path="/tasks/boards/:boardId/settings" element={<BoardSettings />} />
              <Route path="/tasks/:taskId" element={<TaskDetail />} />
            </Route>
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
