import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Equipment, MaintenanceLog } from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';
import LinkedTasksPanel from '../components/tasks/embed/LinkedTasksPanel';

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    operational: 'bg-green-100 text-green-800',
    needs_maintenance: 'bg-amber-100 text-amber-800',
    out_of_service: 'bg-red-100 text-red-800',
    decommissioned: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[status] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {status.replace(/_/g, ' ')}
    </span>
  );
}

function formatDate(iso: string | null): string {
  if (!iso) return '--';
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

function MaintenanceTypeBadge({ type }: { type: string }) {
  const styles: Record<string, string> = {
    preventive: 'bg-blue-100 text-blue-800',
    corrective: 'bg-red-100 text-red-800',
    calibration: 'bg-purple-100 text-purple-800',
    certification: 'bg-green-100 text-green-800',
  };
  const cls = styles[type] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {type}
    </span>
  );
}

function LogMaintenanceForm({
  equipmentId,
  onClose,
}: {
  equipmentId: string;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [maintenanceType, setMaintenanceType] = useState('preventive');
  const [description, setDescription] = useState('');
  const [performedBy, setPerformedBy] = useState('');
  const [notes, setNotes] = useState('');

  const mutation = useMutation({
    mutationFn: async (body: {
      maintenance_type: string;
      description: string;
      performed_by: string;
      notes: string;
    }) => {
      const res = await api.post(
        `/equipment/${equipmentId}/maintenance`,
        body,
      );
      return res.data;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['equipment-maintenance', equipmentId],
      });
      onClose();
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!description.trim() || !performedBy.trim()) return;
    mutation.mutate({
      maintenance_type: maintenanceType,
      description: description.trim(),
      performed_by: performedBy.trim(),
      notes: notes.trim(),
    });
  }

  return (
    <div className="rounded-lg border border-blue-200 bg-blue-50 p-4">
      <h4 className="mb-3 text-sm font-semibold text-gray-900">
        Log Maintenance
      </h4>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Type
            </label>
            <select
              value={maintenanceType}
              onChange={(e) => setMaintenanceType(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            >
              <option value="preventive">Preventive</option>
              <option value="corrective">Corrective</option>
              <option value="calibration">Calibration</option>
              <option value="certification">Certification</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-700">
              Performed By *
            </label>
            <input
              type="text"
              required
              value={performedBy}
              onChange={(e) => setPerformedBy(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
          </div>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-gray-700">
            Description *
          </label>
          <textarea
            required
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={2}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-gray-700">
            Notes
          </label>
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
        </div>
        <div className="flex gap-2">
          <button
            type="submit"
            disabled={mutation.isPending}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {mutation.isPending ? 'Saving...' : 'Log Maintenance'}
          </button>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Cancel
          </button>
        </div>
        {mutation.error && (
          <p className="text-sm text-red-600">Failed to log maintenance.</p>
        )}
      </form>
    </div>
  );
}

export default function EquipmentDetail() {
  const { id } = useParams<{ id: string }>();
  const equipmentId = id!;
  const queryClient = useQueryClient();
  const [showMaintenanceForm, setShowMaintenanceForm] = useState(false);
  const [editingNotes, setEditingNotes] = useState(false);
  const [pendingNotes, setPendingNotes] = useState('');

  const notesMutation = useMutation({
    mutationFn: async (body: { notes: string }) => {
      await api.patch(`/equipment/${equipmentId}`, body);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['equipment-detail', equipmentId] });
      queryClient.invalidateQueries({
        queryKey: ['wiki-backlinks', 'equipment', equipmentId],
      });
      setEditingNotes(false);
    },
  });

  const eqQuery = useQuery({
    queryKey: ['equipment-detail', equipmentId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Equipment>>(
        `/equipment/${equipmentId}`,
      );
      return res.data;
    },
  });

  const maintenanceQuery = useQuery({
    queryKey: ['equipment-maintenance', equipmentId],
    queryFn: async () => {
      const res = await api.get<ApiResponse<MaintenanceLog[]>>(
        `/equipment/${equipmentId}/maintenance`,
      );
      return res.data;
    },
  });

  const eq = eqQuery.data?.data;
  const logs = maintenanceQuery.data?.data ?? [];

  if (eqQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse space-y-3">
          <div className="h-6 w-32 rounded bg-gray-200" />
          <div className="h-8 w-64 rounded bg-gray-200" />
        </div>
      </div>
    );
  }

  if (eqQuery.error || !eq) {
    return (
      <div className="space-y-4">
        <Link
          to="/equipment"
          className="text-sm font-medium text-blue-600 hover:text-blue-800"
        >
          &larr; Back to Equipment
        </Link>
        <div className="rounded-lg border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-medium text-red-800">
            Unable to load equipment details.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link
        to="/equipment"
        className="text-sm font-medium text-blue-600 hover:text-blue-800"
      >
        &larr; Back to Equipment
      </Link>

      {/* Header */}
      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <StatusBadge status={eq.status} />
            <h1 className="mt-2 text-2xl font-bold text-gray-900">
              {eq.name}
            </h1>
          </div>
          {!showMaintenanceForm && (
            <button
              onClick={() => setShowMaintenanceForm(true)}
              className="shrink-0 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
              Log Maintenance
            </button>
          )}
        </div>

        <div className="mt-4 grid grid-cols-2 gap-4 border-t border-gray-100 pt-4 sm:grid-cols-4">
          <div>
            <p className="text-xs font-medium text-gray-500">Model</p>
            <p className="mt-0.5 text-sm text-gray-900">{eq.model}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Manufacturer</p>
            <p className="mt-0.5 text-sm text-gray-900">{eq.manufacturer}</p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Serial Number</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {eq.serial_number ?? '--'}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Cert. Expiry</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(eq.certification_expiry)}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Warranty</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(eq.warranty_expiry)}
            </p>
          </div>
          <div>
            <p className="text-xs font-medium text-gray-500">Purchase Date</p>
            <p className="mt-0.5 text-sm text-gray-900">
              {formatDate(eq.purchase_date)}
            </p>
          </div>
          {eq.notes && !editingNotes && (
            <div className="col-span-2 sm:col-span-4">
              <p className="text-xs font-medium text-gray-500">Notes</p>
              <div className="mt-0.5 text-sm text-gray-900">
                <MarkdownView value={eq.notes} />
              </div>
            </div>
          )}
        </div>

        <div className="mt-4 border-t border-gray-100 pt-4">
          {editingNotes ? (
            <div className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-gray-700">
                  Notes
                </label>
                <RichMarkdownEditor
                  value={pendingNotes}
                  onChange={setPendingNotes}
                  minHeight={100}
                  placeholder="Notes… type [[ to link to a lab entity"
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    notesMutation.mutate({ notes: pendingNotes })
                  }
                  disabled={notesMutation.isPending}
                  className="rounded-lg bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {notesMutation.isPending ? 'Saving…' : 'Save'}
                </button>
                <button
                  type="button"
                  onClick={() => setEditingNotes(false)}
                  disabled={notesMutation.isPending}
                  className="rounded-lg border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => {
                setPendingNotes(eq.notes || '');
                setEditingNotes(true);
              }}
              className="text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              Edit notes
            </button>
          )}
        </div>
      </div>

      {showMaintenanceForm && (
        <LogMaintenanceForm
          equipmentId={equipmentId}
          onClose={() => setShowMaintenanceForm(false)}
        />
      )}

      <LinkedTasksPanel entityType="equipment" entityId={equipmentId} />

      <BacklinksPanel type="equipment" id={equipmentId} />

      {/* Maintenance History */}
      <div>
        <h2 className="mb-3 text-lg font-semibold text-gray-900">
          Maintenance History
        </h2>
        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
          {maintenanceQuery.isLoading ? (
            <div className="p-4 text-center text-sm text-gray-400">
              Loading...
            </div>
          ) : logs.length === 0 ? (
            <div className="p-8 text-center text-sm text-gray-400">
              No maintenance records yet.
            </div>
          ) : (
            <div className="divide-y divide-gray-100">
              {logs.map((log) => (
                <div key={log.id} className="px-4 py-3">
                  <div className="flex items-center gap-2">
                    <MaintenanceTypeBadge type={log.maintenance_type} />
                    <span className="text-sm font-medium text-gray-900">
                      {log.description}
                    </span>
                  </div>
                  <div className="mt-1 flex gap-3 text-xs text-gray-400">
                    <span>by {log.performed_by}</span>
                    <span>{formatDate(log.performed_at)}</span>
                    {log.cost != null && <span>${log.cost.toFixed(2)}</span>}
                    {log.next_due && <span>Next due: {formatDate(log.next_due)}</span>}
                  </div>
                  {log.notes && (
                    <p className="mt-1 text-xs text-gray-500">{log.notes}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
